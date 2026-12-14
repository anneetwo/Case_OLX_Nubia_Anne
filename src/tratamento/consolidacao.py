"""Da leitura bruta até a base única de pagamentos.

Etapas (mesma ordem do notebook 03):
1. descarta só o que não tem protocolo;
2. deduplica por protocolo (2ª via vence) completando campos vazios com as outras cópias;
3. corrige data pelo protocolo vizinho e marca valores negativos, ausentes ou suspeitos;
4. resolve fornecedor e centro de custo (CC do comprovante > CC padrão do fornecedor > CC mais frequente).
"""
import os
import re
from difflib import get_close_matches

import numpy as np
import pandas as pd

from . import leitores
from .leitores import qa
from .normalizacao import norm_cnpj, norm_text

COLUNAS = ["protocolo", "data", "valor", "favorecido", "cnpj", "cc", "forma", "conta", "via", "arquivo",
           "cc_norm", "cc_resolvido", "cnpj_canonico", "fav_canonico", "fav_norm", "data_suspeita",
           "data_original", "data_corrigida", "data_incerta", "valor_negativo", "valor_ausente",
           "valor_suspeito"]


class Cadastros:
    """As três abas de centros_de_custo.xlsx em forma de dicionários de consulta."""

    def __init__(self, path):
        xl = pd.ExcelFile(path)
        self.df_cc = xl.parse("centros_de_custo")
        self.df_forn = xl.parse("fornecedores")
        self.df_sol = xl.parse("solicitantes")
        self.cc_to_area = dict(zip(self.df_cc["codigo"].astype(str).str.strip().str.upper(),
                                   self.df_cc["area_dona"].astype(str).str.strip()))
        self.valid_ccs = set(self.cc_to_area)
        self.forn_norm_to_info = {
            norm_text(r["razao_social"]): (str(r["razao_social"]).strip(), norm_cnpj(r["cnpj"]),
                                           str(r["centro_custo_padrao"]).strip().upper())
            for _, r in self.df_forn.iterrows()
        }
        self.forn_por_cnpj = {
            norm_cnpj(r["cnpj"]).lstrip("0"): (str(r["razao_social"]).strip(), norm_cnpj(r["cnpj"]),
                                               str(r["centro_custo_padrao"]).strip().upper())
            for _, r in self.df_forn.iterrows() if norm_cnpj(r["cnpj"]).lstrip("0")
        }


def normalizar_cc(cc_bruto, valid_ccs):
    s = re.sub(r"[^A-Z0-9]", "", str(cc_bruto or "").strip().upper())
    m = re.match(r"^(?:CC)?([A-Z]{2,3})(\d{2})$", s)          # CCJUR02 / JUR02 -> CC-JUR-02
    if m and f"CC-{m.group(1)}-{m.group(2)}" in valid_ccs:
        return f"CC-{m.group(1)}-{m.group(2)}"
    limpo = str(cc_bruto or "").strip().upper()
    if limpo in valid_ccs:
        return limpo
    if f"CC-{limpo}" in valid_ccs:
        return f"CC-{limpo}"
    return ""


def descartar_sem_protocolo(df_all):
    sem_protocolo = ~df_all["protocolo"].str.match(r"^PAG-\d{4}-\d{6}$")
    qa["sem_protocolo"] = int(sem_protocolo.sum())
    qa["data_invalida_bruta"] = int(df_all["data"].isna().sum())
    qa["valor_invalido_ou_zerado_bruto"] = int(df_all["valor"].isna().sum())
    qa["valor_negativo_bruto"] = int(df_all["valor_negativo"].sum())
    descartados = df_all[sem_protocolo].copy()
    descartados["motivo"] = "sem protocolo"
    return df_all[~sem_protocolo].copy(), descartados


def deduplicar(df):
    """Regra 3 da política: mesmo protocolo = mesmo pagamento; vale a 2ª via."""
    antes = len(df)
    df = df.sort_values(by=["protocolo", "via", "arquivo"], ascending=[True, False, True])
    conflitos = df.dropna(subset=["valor"]).groupby("protocolo").agg(
        n_valor=("valor", "nunique"), n_cnpj=("cnpj", lambda s: s[s != ""].nunique()))
    qa["duplicatas_com_conflito"] = int(((conflitos["n_valor"] > 1) | (conflitos["n_cnpj"] > 1)).sum())

    vencedor = df.drop_duplicates(subset=["protocolo"], keep="first").set_index("protocolo")
    texto_cols = ["favorecido", "cnpj", "cc", "forma", "conta"]
    completo = df.replace({c: {"": np.nan} for c in texto_cols}).groupby("protocolo", sort=True).first()
    for c in texto_cols:
        completo[c] = completo[c].fillna("")
    completo["arquivo"] = vencedor["arquivo"]
    completo["via"] = vencedor["via"]
    completo["valor_negativo"] = df.groupby("protocolo")["valor_negativo"].any()
    out = completo.reset_index()
    qa["duplicados_removidos"] = antes - len(out)
    return out


def corrigir_data_e_valor(df, ano=2026):
    """O protocolo segue a ordem das datas: data ruim vira a data dos protocolos vizinhos."""
    df = df.sort_values("protocolo").reset_index(drop=True)
    df["data_original"] = df["data"]
    dt = pd.to_datetime(df["data"], errors="coerce")
    precisa = dt.isna() | (dt.dt.year != ano)
    ref = dt.where(~precisa)
    anterior, seguinte = ref.ffill(), ref.bfill()
    df["data_corrigida"] = precisa & (anterior.notna() | seguinte.notna())
    df["data_incerta"] = precisa & (anterior != seguinte)
    dt = dt.where(~precisa, anterior.fillna(seguinte))
    df["data"] = dt.dt.strftime("%Y-%m-%d")
    qa["data_corrigida_por_protocolo"] = int(df["data_corrigida"].sum())
    qa["data_corrigida_incerta"] = int(df["data_incerta"].sum())

    df["valor_ausente"] = df["valor"].isna()
    chave = df["cnpj"].str.lstrip("0")
    mediana = df.groupby(chave)["valor"].transform("median")
    df["valor_suspeito"] = (df["valor"] >= 50 * mediana) & (df["valor"] % 1 == 0)
    qa["valor_negativo_corrigido"] = int(df["valor_negativo"].sum())
    qa["valor_ausente"] = int(df["valor_ausente"].sum())
    qa["valor_suspeito_centavos"] = int(df["valor_suspeito"].sum())
    return df


def resolver_fornecedor_e_cc(df, cad):
    df = df.copy()
    df["cc_norm"] = df["cc"].apply(lambda x: normalizar_cc(x, cad.valid_ccs))
    df["_cnpj_key"] = df["cnpj"].apply(lambda x: norm_cnpj(x).lstrip("0"))
    com_cc = df[(df["cc_norm"] != "") & (df["_cnpj_key"] != "")]
    cc_mais_comum = com_cc.groupby("_cnpj_key")["cc_norm"].agg(lambda s: s.mode().iloc[0]).to_dict()
    nomes_cadastro = list(cad.forn_norm_to_info)
    cache = {}

    def resolver(row):
        cnpj_full = norm_cnpj(row["cnpj"])
        cnpj_key = row["_cnpj_key"]
        fav = str(row["favorecido"] or "").strip()
        fav_n = norm_text(fav)
        info = None
        if cnpj_key in cad.forn_por_cnpj:
            info = cad.forn_por_cnpj[cnpj_key]
        elif fav_n in cad.forn_norm_to_info:
            info = cad.forn_norm_to_info[fav_n]
        elif fav_n:
            if fav_n not in cache:
                parecido = get_close_matches(fav_n, nomes_cadastro, n=1, cutoff=0.88)
                cache[fav_n] = cad.forn_norm_to_info[parecido[0]] if parecido else None
            info = cache[fav_n]
        if row["cc_norm"]:
            cc_final = row["cc_norm"]
        elif info:
            cc_final = info[2]
        else:
            cc_final = cc_mais_comum.get(cnpj_key, "")
        cnpj_final = info[1] if info else cnpj_full
        fav_final = info[0] if info else fav
        return pd.Series([cc_final, cnpj_final, fav_final, norm_text(fav_final)])

    df[["cc_resolvido", "cnpj_canonico", "fav_canonico", "fav_norm"]] = df.apply(resolver, axis=1)
    return df.drop(columns="_cnpj_key")


def conferir(df, cad, ano=2026):
    df["data_dt"] = pd.to_datetime(df["data"], errors="coerce")
    original = pd.to_datetime(df["data_original"], errors="coerce")
    df["data_suspeita"] = original.dt.year != ano
    qa["datas_originais_fora_de_2026"] = int((original.dt.year.notna() & (original.dt.year != ano)).sum())
    assert df["protocolo"].is_unique, "protocolo duplicado depois da deduplicação"
    assert (df["cc_resolvido"] != "").all(), "ficou pagamento sem centro de custo"
    assert df["cc_resolvido"].isin(cad.valid_ccs).all(), "CC fora do cadastro"
    assert df["valor"].dropna().gt(0).all(), "valor não positivo"
    assert (df["data_dt"].dt.year == ano).all(), "sobrou data fora do ano"
    return df


def consolidar(base_dir, saidas=None):
    """Roda o tratamento completo. Devolve (pagamentos, descartados, qa)."""
    cad = Cadastros(os.path.join(base_dir, "centros_de_custo.xlsx"))
    df_all = leitores.ler_todos(base_dir)
    qa["registros_lidos"] = len(df_all)
    df, descartados = descartar_sem_protocolo(df_all)
    df = deduplicar(df)
    df = corrigir_data_e_valor(df)
    df = resolver_fornecedor_e_cc(df, cad)
    df = conferir(df, cad)
    qa["pagamentos_unicos"] = len(df)
    pag = df[COLUNAS].copy()
    if saidas:
        os.makedirs(saidas, exist_ok=True)
        pag.to_pickle(os.path.join(saidas, "pagamentos_consolidados.pkl"))
        pag.to_csv(os.path.join(saidas, "pagamentos_consolidados.csv"), index=False)
        descartados.to_csv(os.path.join(saidas, "registros_descartados.csv"), index=False)
        pd.Series({k: v for k, v in qa.items() if not isinstance(v, list)},
                  name="ocorrencias").to_csv(os.path.join(saidas, "qa_resumo.csv"))
    return pag, descartados, dict(qa)
