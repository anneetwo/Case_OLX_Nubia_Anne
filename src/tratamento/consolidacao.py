"""Da leitura bruta até a base única de pagamentos, como um pipeline de funções pequenas.

    registros brutos
      -> manter_com_protocolo         tira o que não tem protocolo
      -> deduplicar                   um protocolo = um pagamento; a 2ª via vence (regra 3)
      -> corrigir_datas               data ruim vira a data dos protocolos vizinhos
      -> marcar_valores               marca valor ausente ou que parece estar em centavos
      -> resolver_fornecedor_e_cc     fornecedor do cadastro e centro de custo
      -> marcar_datas_suspeitas       marca a data original que estava fora do ano
      -> conferir                     para tudo se sobrou algo errado

Cada etapa recebe um DataFrame e devolve outro, sem mexer em variável de fora. As métricas do
relatório de qualidade ficam separadas, nas funções `medir_*`, que só olham a entrada e a saída das etapas.
"""

import os
import re
from difflib import get_close_matches

import numpy as np
import pandas as pd

from .. import cadastro
from ..texto import norm_cnpj, norm_text
from . import leitores

ANO = 2026
PROTOCOLO_VALIDO = r"^PAG-\d{4}-\d{6}$"
CAMPOS_DE_TEXTO = ["favorecido", "cnpj", "cc", "forma", "conta"]
COLUNAS = [
    "protocolo",
    "data",
    "valor",
    "favorecido",
    "cnpj",
    "cc",
    "forma",
    "conta",
    "via",
    "arquivo",
    "cc_norm",
    "cc_resolvido",
    "cc_origem",
    "cnpj_canonico",
    "fav_canonico",
    "fav_norm",
    "data_suspeita",
    "data_original",
    "data_corrigida",
    "data_incerta",
    "valor_negativo",
    "valor_ausente",
    "valor_suspeito",
]


# ---------------------------------------------------------------- etapas do pipeline


def tem_protocolo(registros):
    return registros["protocolo"].str.match(PROTOCOLO_VALIDO)


def manter_com_protocolo(registros):
    return registros[tem_protocolo(registros)].copy()


def separar_sem_protocolo(registros):
    """O que fica de fora do pipeline, com o motivo, para o relatório de descartados."""
    descartados = registros[~tem_protocolo(registros)].copy()
    descartados["motivo"] = "sem protocolo"
    return descartados


def deduplicar(registros):
    """Regra 3 da política: mesmo protocolo = mesmo pagamento; vale a 2ª via.
    Campo vazio na via que venceu é completado com o que as outras cópias têm."""
    ordenados = registros.sort_values(
        by=["protocolo", "via", "arquivo"], ascending=[True, False, True]
    )
    vencedor = ordenados.drop_duplicates(subset=["protocolo"], keep="first").set_index(
        "protocolo"
    )
    vazio_vira_nulo = {campo: {"": np.nan} for campo in CAMPOS_DE_TEXTO}
    pagamentos = (
        ordenados.replace(vazio_vira_nulo).groupby("protocolo", sort=True).first()
    )
    for campo in CAMPOS_DE_TEXTO:
        pagamentos[campo] = pagamentos[campo].fillna("")
    pagamentos["arquivo"] = vencedor["arquivo"]
    pagamentos["via"] = vencedor["via"]
    pagamentos["valor_negativo"] = ordenados.groupby("protocolo")[
        "valor_negativo"
    ].any()
    return pagamentos.reset_index()


def corrigir_datas(pagamentos, ano=ANO):
    """O protocolo segue a ordem das datas: data ruim vira a data dos protocolos vizinhos."""
    pagamentos = pagamentos.sort_values("protocolo").reset_index(drop=True)
    pagamentos["data_original"] = pagamentos["data"]
    datas = pd.to_datetime(pagamentos["data"], errors="coerce")
    precisa_corrigir = datas.isna() | (datas.dt.year != ano)
    datas_boas = datas.where(~precisa_corrigir)
    anterior, seguinte = datas_boas.ffill(), datas_boas.bfill()
    pagamentos["data_corrigida"] = precisa_corrigir & (
        anterior.notna() | seguinte.notna()
    )
    pagamentos["data_incerta"] = precisa_corrigir & (anterior != seguinte)
    datas = datas.where(~precisa_corrigir, anterior.fillna(seguinte))
    pagamentos["data"] = datas.dt.strftime("%Y-%m-%d")
    return pagamentos


def marcar_valores(pagamentos):
    """Marca valor ausente e valor que parece estar em centavos (50x a mediana do fornecedor e sem centavos).
    Só marca: quem decide se corrige é uma pessoa."""
    pagamentos = pagamentos.copy()
    pagamentos["valor_ausente"] = pagamentos["valor"].isna()
    fornecedor = pagamentos["cnpj"].str.lstrip("0")
    mediana = pagamentos.groupby(fornecedor)["valor"].transform("median")
    pagamentos["valor_suspeito"] = (pagamentos["valor"] >= 50 * mediana) & (
        pagamentos["valor"] % 1 == 0
    )
    return pagamentos


def normalizar_cc(cc_bruto, ccs_validos):
    """'CCJUR02', 'JUR-02' ou 'cc-jur-02' viram 'CC-JUR-02'. Fora do cadastro vira ''."""
    so_letras_e_numeros = re.sub(r"[^A-Z0-9]", "", str(cc_bruto or "").strip().upper())
    partes = re.match(r"^(?:CC)?([A-Z]{2,3})(\d{2})$", so_letras_e_numeros)
    if partes and f"CC-{partes.group(1)}-{partes.group(2)}" in ccs_validos:
        return f"CC-{partes.group(1)}-{partes.group(2)}"
    limpo = str(cc_bruto or "").strip().upper()
    if limpo in ccs_validos:
        return limpo
    if f"CC-{limpo}" in ccs_validos:
        return f"CC-{limpo}"
    return ""


def resolver_fornecedor_e_cc(pagamentos, planilhas):
    """Acha o fornecedor no cadastro (por CNPJ, nome exato ou nome parecido) e decide o centro de custo:
    CC do comprovante > CC padrão do fornecedor > CC mais frequente daquele CNPJ."""
    area_por_cc = cadastro.area_por_centro_de_custo(planilhas["centros_de_custo"])
    por_cnpj = cadastro.fornecedores_por_cnpj(planilhas["fornecedores"])
    por_nome = cadastro.fornecedores_por_nome(planilhas["fornecedores"])
    nomes_do_cadastro = list(por_nome)
    ccs_validos = set(area_por_cc)

    pagamentos = pagamentos.copy()
    pagamentos["cc_norm"] = pagamentos["cc"].apply(
        lambda cc: normalizar_cc(cc, ccs_validos)
    )
    pagamentos["_chave_cnpj"] = pagamentos["cnpj"].apply(
        lambda cnpj: norm_cnpj(cnpj).lstrip("0")
    )
    com_cc = pagamentos[
        (pagamentos["cc_norm"] != "") & (pagamentos["_chave_cnpj"] != "")
    ]
    cc_mais_comum = (
        com_cc.groupby("_chave_cnpj")["cc_norm"]
        .agg(lambda ccs: ccs.mode().iloc[0])
        .to_dict()
    )
    parecidos = {}  # nome digitado -> fornecedor do cadastro (evita repetir a busca)

    def achar_no_cadastro(chave_cnpj, nome):
        if chave_cnpj in por_cnpj:
            return por_cnpj[chave_cnpj]
        if nome in por_nome:
            return por_nome[nome]
        if not nome:
            return None
        if nome not in parecidos:
            achado = get_close_matches(nome, nomes_do_cadastro, n=1, cutoff=0.88)
            parecidos[nome] = por_nome.get(achado[0]) if achado else None
        return parecidos[nome]

    def resolver_linha(linha):
        favorecido = str(linha["favorecido"] or "").strip()
        fornecedor = achar_no_cadastro(linha["_chave_cnpj"], norm_text(favorecido))
        if linha["cc_norm"]:
            cc = linha["cc_norm"]
            origem = "comprovante"
        elif fornecedor:
            cc = fornecedor[2]
            origem = (
                "cadastro"
                if (
                    linha["_chave_cnpj"] in por_cnpj
                    or norm_text(favorecido) in por_nome
                )
                else "cadastro_aproximado"
            )
        else:
            cc = cc_mais_comum.get(linha["_chave_cnpj"], "")
            origem = "frequencia" if cc else "desconhecido"
        razao_social, cnpj = (
            (fornecedor[0], fornecedor[1])
            if fornecedor
            else (favorecido, norm_cnpj(linha["cnpj"]))
        )
        return pd.Series([cc, origem, cnpj, razao_social, norm_text(razao_social)])

    novas = ["cc_resolvido", "cc_origem", "cnpj_canonico", "fav_canonico", "fav_norm"]
    pagamentos[novas] = pagamentos.apply(resolver_linha, axis=1)
    return pagamentos.drop(columns="_chave_cnpj")


def marcar_datas_suspeitas(pagamentos, ano=ANO):
    pagamentos = pagamentos.copy()
    original = pd.to_datetime(pagamentos["data_original"], errors="coerce")
    pagamentos["data_suspeita"] = original.dt.year != ano
    return pagamentos


def conferir(pagamentos, ccs_validos, ano=ANO):
    """Não muda nada: só para o pipeline se algo que não pode acontecer aconteceu."""
    datas = pd.to_datetime(pagamentos["data"], errors="coerce")
    if not pagamentos["protocolo"].is_unique:
        raise ValueError("protocolo duplicado depois da deduplicação")
    cc_conhecidos = pagamentos["cc_resolvido"].ne("")
    if not pagamentos.loc[cc_conhecidos, "cc_resolvido"].isin(ccs_validos).all():
        raise ValueError("CC fora do cadastro")
    if not pagamentos["valor"].dropna().gt(0).all():
        raise ValueError("valor não positivo")
    if not (datas.dt.year == ano).all():
        raise ValueError("sobrou data fora do ano")
    return pagamentos


# ---------------------------------------------------------------- métricas de qualidade


def medir_registros_brutos(registros):
    return {
        "registros_lidos": len(registros),
        "sem_protocolo": int((~tem_protocolo(registros)).sum()),
        "data_invalida_bruta": int(registros["data"].isna().sum()),
        "valor_invalido_ou_zerado_bruto": int(registros["valor"].isna().sum()),
        "valor_negativo_bruto": int(registros["valor_negativo"].sum()),
    }


def medir_duplicatas(com_protocolo, deduplicados):
    """Conflito = o mesmo protocolo aparece com valores ou CNPJs diferentes."""
    por_protocolo = (
        com_protocolo.dropna(subset=["valor"])
        .groupby("protocolo")
        .agg(
            n_valor=("valor", "nunique"),
            n_cnpj=("cnpj", lambda cnpjs: cnpjs[cnpjs != ""].nunique()),
        )
    )
    com_conflito = (por_protocolo["n_valor"] > 1) | (por_protocolo["n_cnpj"] > 1)
    return {
        "duplicatas_com_conflito": int(com_conflito.sum()),
        "duplicados_removidos": len(com_protocolo) - len(deduplicados),
    }


def medir_correcoes(pagamentos, ano=ANO):
    original = pd.to_datetime(pagamentos["data_original"], errors="coerce").dt.year
    return {
        "data_corrigida_por_protocolo": int(pagamentos["data_corrigida"].sum()),
        "data_corrigida_incerta": int(pagamentos["data_incerta"].sum()),
        "valor_negativo_corrigido": int(pagamentos["valor_negativo"].sum()),
        "valor_ausente": int(pagamentos["valor_ausente"].sum()),
        "valor_suspeito_centavos": int(pagamentos["valor_suspeito"].sum()),
        "datas_originais_fora_de_2026": int(
            (original.notna() & (original != ano)).sum()
        ),
        "pagamentos_unicos": len(pagamentos),
    }


# ---------------------------------------------------------------- juntando tudo


def consolidar(base_dir, saidas=None):
    """Roda o tratamento completo. Devolve (pagamentos, descartados, qualidade)."""
    planilhas = cadastro.ler_cadastro(os.path.join(base_dir, "centros_de_custo.xlsx"))
    ccs_validos = set(cadastro.area_por_centro_de_custo(planilhas["centros_de_custo"]))
    registros, contagens_leitura = leitores.ler_todos(base_dir)

    com_protocolo = manter_com_protocolo(registros)
    deduplicados = deduplicar(com_protocolo)
    pagamentos = (
        deduplicados.pipe(corrigir_datas)
        .pipe(marcar_valores)
        .pipe(resolver_fornecedor_e_cc, planilhas)
        .pipe(marcar_datas_suspeitas)
        .pipe(conferir, ccs_validos)
    )[COLUNAS]
    descartados = separar_sem_protocolo(registros)

    qualidade = {
        **contagens_leitura,
        **medir_registros_brutos(registros),
        **medir_duplicatas(com_protocolo, deduplicados),
        **medir_correcoes(pagamentos),
    }
    if saidas:
        salvar(pagamentos, descartados, qualidade, saidas)
    return pagamentos, descartados, qualidade


def salvar(pagamentos, descartados, qualidade, pasta):
    os.makedirs(pasta, exist_ok=True)
    pagamentos.to_pickle(os.path.join(pasta, "pagamentos_consolidados.pkl"))
    pagamentos.to_csv(os.path.join(pasta, "pagamentos_consolidados.csv"), index=False)
    descartados.to_csv(os.path.join(pasta, "registros_descartados.csv"), index=False)
    numeros = {
        nome: valor for nome, valor in qualidade.items() if not isinstance(valor, list)
    }
    pd.Series(numeros, name="ocorrencias").to_csv(os.path.join(pasta, "qa_resumo.csv"))
