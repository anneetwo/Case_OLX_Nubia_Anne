"""Prepara e compara uma auditoria cega das previsões fora do conjunto de treino.

Uso:
  python scripts/auditoria_independente.py preparar --base dados/base_candidato
      --predicoes resultados_revisao/predicoes_detalhado.csv --saida auditoria --n 300
  python scripts/auditoria_independente.py comparar
      --revisao auditoria/auditoria_cega_preenchida.csv
      --chave auditoria/chave_restrita.csv --saida auditoria/relatorio.md

A base privada e os arquivos de auditoria devem permanecer locais e fora do Git.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ACOES = ("enviar", "escalar", "pedir_informacao")
PEDIDOS_TOTAIS = 8000
PEDIDOS_TREINO = 200
PEDIDOS_SEM_GABARITO = PEDIDOS_TOTAIS - PEDIDOS_TREINO
MIN_AMOSTRA = len(ACOES)
COLUNAS_REVISAO = [
    "audit_id",
    "canal",
    "data_pedido",
    "texto",
    "acao_esperada",
    "protocolo_esperado",
    "justificativa_revisor",
]


def carregar_dados_auditoria(base: str, predicoes_path: str) -> pd.DataFrame:
    """Carrega pedidos, remove o treino e associa as previsões sem duplicar IDs."""
    from src.agente.pedidos import ler_pedidos

    base_path = Path(base)
    pedidos = ler_pedidos(str(base_path))
    gabarito = pd.read_csv(base_path / "treino" / "respostas_treino.csv")
    previsoes = pd.read_csv(predicoes_path)
    if (
        pedidos["id_pedido"].duplicated().any()
        or previsoes["id_pedido"].duplicated().any()
    ):
        raise ValueError("Há IDs de pedido duplicados; auditoria cancelada.")
    if len(previsoes) != PEDIDOS_TOTAIS:
        raise ValueError(
            f"Esperadas {PEDIDOS_TOTAIS:,} previsões; recebidas {len(previsoes)}."
        )
    fora_treino = pedidos[~pedidos["id_pedido"].isin(gabarito["id_pedido"])]
    dados = fora_treino.merge(
        previsoes[["id_pedido", "acao", "protocolo", "motivo"]],
        on="id_pedido",
        how="inner",
        validate="one_to_one",
    )
    if len(dados) != PEDIDOS_SEM_GABARITO:
        raise ValueError(
            f"Esperados {PEDIDOS_SEM_GABARITO:,} pedidos fora do treino; "
            f"encontrados {len(dados)}."
        )
    return dados


def amostrar_estratificado(dados: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    """Seleciona quantidades equilibradas por ação prevista, com semente reproduzível."""
    if n < MIN_AMOSTRA or n > len(dados):
        raise ValueError(
            f"O tamanho da amostra deve ser entre {MIN_AMOSTRA} e {len(dados)}."
        )
    base_por_acao, sobra = divmod(n, len(ACOES))
    alocacao = {
        acao: base_por_acao + (1 if i < sobra else 0) for i, acao in enumerate(ACOES)
    }
    partes = []
    for i, acao in enumerate(ACOES):
        grupo = dados[dados["acao"] == acao]
        quantidade = alocacao[acao]
        if len(grupo) < quantidade:
            raise ValueError(
                f"Não há pedidos suficientes para '{acao}': "
                f"necessários {quantidade}, disponíveis {len(grupo)}."
            )
        partes.append(grupo.sample(n=quantidade, random_state=seed + i))
    return pd.concat(partes).sample(frac=1, random_state=seed).reset_index(drop=True)


def salvar_arquivos_auditoria(amostra: pd.DataFrame, pasta_saida: str) -> dict:
    """Grava formulário cego e chave com previsões em arquivos separados."""
    pasta = Path(pasta_saida)
    pasta.mkdir(parents=True, exist_ok=True)
    amostra = amostra.copy()
    amostra["audit_id"] = [f"AUD-{i:04d}" for i in range(1, len(amostra) + 1)]
    formulario = amostra[["audit_id", "canal", "data_pedido", "texto"]].copy()
    formulario["acao_esperada"] = ""
    formulario["protocolo_esperado"] = ""
    formulario["justificativa_revisor"] = ""
    chave = amostra[["audit_id", "id_pedido", "acao", "protocolo", "motivo"]].rename(
        columns={
            "acao": "acao_prevista",
            "protocolo": "protocolo_previsto",
            "motivo": "motivo_previsto",
        }
    )
    formulario[COLUNAS_REVISAO].to_csv(pasta / "auditoria_cega.csv", index=False)
    chave.to_csv(pasta / "chave_restrita.csv", index=False)
    return {
        "formulario": str(pasta / "auditoria_cega.csv"),
        "chave_restrita": str(pasta / "chave_restrita.csv"),
    }


def preparar_amostra(
    base: str, predicoes_path: str, saida: str, n: int = 300, seed: int = 20261217
):
    """Cria amostra estratificada e separa formulário cego da chave de previsões."""
    dados = carregar_dados_auditoria(base, predicoes_path)
    amostra = amostrar_estratificado(dados, n, seed)
    arquivos = salvar_arquivos_auditoria(amostra, saida)
    return {
        "amostra": len(amostra),
        "por_acao_prevista": amostra["acao"].value_counts().to_dict(),
        "seed": seed,
        **arquivos,
    }


def validar_revisao(revisao: pd.DataFrame, chave: pd.DataFrame) -> pd.DataFrame:
    """Valida adjudicação completa e associa os rótulos à chave somente após a revisão."""
    obrigatorias = {"audit_id", "acao_esperada", "protocolo_esperado"}
    if not obrigatorias.issubset(revisao.columns):
        raise ValueError(
            "O formulário não contém as colunas de adjudicação necessárias."
        )
    if revisao["audit_id"].duplicated().any() or chave["audit_id"].duplicated().any():
        raise ValueError("Há audit_id duplicado; comparação cancelada.")
    revisao["acao_esperada"] = revisao["acao_esperada"].str.strip()
    if revisao["acao_esperada"].eq("").any():
        raise ValueError("Preencha a ação esperada em todas as linhas.")
    if not revisao["acao_esperada"].isin(ACOES).all():
        raise ValueError(
            f"Ação esperada deve ser uma destas opções: {', '.join(ACOES)}."
        )
    precisa_protocolo = revisao["acao_esperada"].eq("enviar")
    if revisao.loc[precisa_protocolo, "protocolo_esperado"].str.strip().eq("").any():
        raise ValueError("Informe o protocolo esperado para toda decisão enviar.")
    comparado = revisao.merge(chave, on="audit_id", how="inner", validate="one_to_one")
    if len(comparado) != len(revisao) or len(comparado) != len(chave):
        raise ValueError("Formulário e chave restrita não correspondem integralmente.")
    return comparado


def calcular_metricas(comparado: pd.DataFrame) -> dict:
    """Calcula acertos, confusão e envios indevidos segundo o critério do treino."""
    esperado = comparado["acao_esperada"]
    previsto = comparado["acao_prevista"]
    protocolo_esperado = comparado["protocolo_esperado"].str.strip()
    protocolo_previsto = comparado["protocolo_previsto"].str.strip()
    compara_protocolo = esperado.eq("enviar") | (
        esperado.eq("escalar") & protocolo_esperado.ne("")
    )
    comparado["ok_acao"] = esperado.eq(previsto)
    comparado["ok_protocolo"] = (~compara_protocolo) | protocolo_esperado.eq(
        protocolo_previsto
    )
    comparado["ok_completo"] = comparado["ok_acao"] & comparado["ok_protocolo"]
    comparado["envio_indevido"] = previsto.eq("enviar") & (
        esperado.ne("enviar") | protocolo_esperado.ne(protocolo_previsto)
    )
    matriz = pd.crosstab(esperado, previsto).reindex(
        index=ACOES, columns=ACOES, fill_value=0
    )
    por_acao = comparado.groupby("acao_esperada")["ok_completo"].agg(["count", "mean"])
    return {
        "pedidos": len(comparado),
        "acuracia_acao": float(comparado["ok_acao"].mean()),
        "acuracia_completa": float(comparado["ok_completo"].mean()),
        "envios_indevidos": int(comparado["envio_indevido"].sum()),
        "matriz": matriz,
        "por_acao": por_acao,
        "erros": comparado[~comparado["ok_completo"]],
    }


def escrever_relatorio(metricas: dict, saida: str) -> None:
    """Salva relatório Markdown com métricas e divergências."""
    por_acao = (
        metricas["por_acao"]
        .assign(acuracia=metricas["por_acao"]["mean"].map("{:.1%}".format))
        .drop(columns="mean")
        .rename(columns={"count": "pedidos"})
    )
    linhas = [
        "# Resultado da auditoria independente",
        "",
        f"- Pedidos adjudicados: **{metricas['pedidos']}**",
        f"- Acurácia da ação: **{metricas['acuracia_acao']:.1%}**",
        f"- Acurácia completa (ação e protocolo): **{metricas['acuracia_completa']:.1%}**",
        f"- Envios indevidos: **{metricas['envios_indevidos']}**",
        "",
        "## Acurácia completa por ação esperada",
        "",
        por_acao.to_markdown(),
        "",
        "## Matriz de confusão",
        "",
        metricas["matriz"].to_markdown(),
        "",
        "## Divergências",
        "",
    ]
    erros = metricas["erros"]
    if erros.empty:
        linhas.append("Nenhuma divergência nesta amostra.")
    else:
        linhas.append(
            erros[
                [
                    "audit_id",
                    "acao_esperada",
                    "acao_prevista",
                    "protocolo_esperado",
                    "protocolo_previsto",
                    "justificativa_revisor",
                ]
            ].to_markdown(index=False)
        )
    destino = Path(saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def comparar_auditoria(revisao_path: str, chave_path: str, saida: str):
    """Compara os rótulos humanos fechados com as previsões mantidas em arquivo separado."""
    revisao = pd.read_csv(revisao_path, dtype=str).fillna("")
    chave = pd.read_csv(chave_path, dtype=str).fillna("")
    comparado = validar_revisao(revisao, chave)
    metricas = calcular_metricas(comparado)
    escrever_relatorio(metricas, saida)
    return {
        chave: valor
        for chave, valor in metricas.items()
        if chave
        in {"pedidos", "acuracia_acao", "acuracia_completa", "envios_indevidos"}
    } | {"relatorio": saida}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)
    preparar = sub.add_parser("preparar", help="gera formulário cego e chave separada")
    preparar.add_argument("--base", required=True)
    preparar.add_argument("--predicoes", required=True)
    preparar.add_argument("--saida", default="auditoria")
    preparar.add_argument("--n", type=int, default=300)
    preparar.add_argument("--seed", type=int, default=20261217)
    comparar = sub.add_parser("comparar", help="compara revisão humana com previsões")
    comparar.add_argument("--revisao", required=True)
    comparar.add_argument("--chave", required=True)
    comparar.add_argument("--saida", default="auditoria/relatorio.md")
    args = parser.parse_args()
    if args.comando == "preparar":
        resultado = preparar_amostra(
            args.base, args.predicoes, args.saida, args.n, args.seed
        )
    else:
        resultado = comparar_auditoria(args.revisao, args.chave, args.saida)
    for chave, valor in resultado.items():
        print(f"{chave}: {valor}")


if __name__ == "__main__":
    main()
