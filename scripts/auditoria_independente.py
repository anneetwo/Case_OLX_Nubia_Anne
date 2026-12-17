"""Prepara e compara uma auditoria cega das previsões fora do conjunto de treino.

Uso:
  python scripts/auditoria_independente.py preparar --base dados/base_candidato --predicoes resultados_revisao/predicoes_detalhado.csv --saida auditoria --n 300
  python scripts/auditoria_independente.py comparar --revisao auditoria/auditoria_cega_preenchida.csv --chave auditoria/chave_restrita.csv --saida auditoria/relatorio.md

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
COLUNAS_REVISAO = [
    "audit_id",
    "canal",
    "data_pedido",
    "texto",
    "acao_esperada",
    "protocolo_esperado",
    "justificativa_revisor",
]


def preparar_amostra(base: str, predicoes_path: str, saida: str, n: int = 300, seed: int = 20261217):
    """Cria uma amostra estratificada e separa formulário cego da chave de previsões."""
    from src.agente.pedidos import ler_pedidos

    base_path = Path(base)
    pasta_saida = Path(saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    pedidos = ler_pedidos(str(base_path))
    gabarito_treino = pd.read_csv(base_path / "treino" / "respostas_treino.csv")
    previsoes = pd.read_csv(predicoes_path)

    if pedidos["id_pedido"].duplicated().any() or previsoes["id_pedido"].duplicated().any():
        raise ValueError("Há IDs de pedido duplicados; auditoria cancelada.")
    if len(previsoes) != 8000:
        raise ValueError(f"Esperadas 8.000 previsões; recebidas {len(previsoes)}.")

    fora_treino = pedidos[~pedidos["id_pedido"].isin(gabarito_treino["id_pedido"])]
    dados = fora_treino.merge(
        previsoes[["id_pedido", "acao", "protocolo", "motivo"]],
        on="id_pedido",
        how="inner",
        validate="one_to_one",
    )
    if len(dados) != 7800:
        raise ValueError(f"Esperados 7.800 pedidos fora do treino; encontrados {len(dados)}.")
    if n < 3 or n > len(dados):
        raise ValueError("O tamanho da amostra deve ser entre 3 e 7.800.")

    por_acao = dados["acao"].value_counts()
    base_por_acao, sobra = divmod(n, len(ACOES))
    alocacao = {
        acao: base_por_acao + (1 if i < sobra else 0)
        for i, acao in enumerate(ACOES)
    }
    partes = []
    for i, acao in enumerate(ACOES):
        grupo = dados[dados["acao"] == acao]
        quantidade = alocacao[acao]
        if len(grupo) < quantidade:
            raise ValueError(
                f"Não há pedidos suficientes para estratificar '{acao}': "
                f"necessários {quantidade}, disponíveis {len(grupo)}."
            )
        partes.append(grupo.sample(n=quantidade, random_state=seed + i))

    amostra = pd.concat(partes).sample(frac=1, random_state=seed).reset_index(drop=True)
    amostra["audit_id"] = [f"AUD-{i:04d}" for i in range(1, len(amostra) + 1)]

    formulario = amostra[["audit_id", "canal", "data_pedido", "texto"]].copy()
    formulario["acao_esperada"] = ""
    formulario["protocolo_esperado"] = ""
    formulario["justificativa_revisor"] = ""
    formulario = formulario[COLUNAS_REVISAO]
    chave = amostra[["audit_id", "id_pedido", "acao", "protocolo", "motivo"]].rename(
        columns={
            "acao": "acao_prevista",
            "protocolo": "protocolo_previsto",
            "motivo": "motivo_previsto",
        }
    )

    formulario.to_csv(pasta_saida / "auditoria_cega.csv", index=False)
    chave.to_csv(pasta_saida / "chave_restrita.csv", index=False)
    return {
        "amostra": len(amostra),
        "por_acao_prevista": amostra["acao"].value_counts().to_dict(),
        "formulario": str(pasta_saida / "auditoria_cega.csv"),
        "chave_restrita": str(pasta_saida / "chave_restrita.csv"),
        "seed": seed,
    }


def comparar_auditoria(revisao_path: str, chave_path: str, saida: str):
    """Compara os rótulos humanos já fechados com as previsões mantidas em arquivo separado."""
    revisao = pd.read_csv(revisao_path, dtype=str).fillna("")
    chave = pd.read_csv(chave_path, dtype=str).fillna("")
    obrigatorias = {"audit_id", "acao_esperada", "protocolo_esperado"}
    if not obrigatorias.issubset(revisao.columns):
        raise ValueError("O formulário não contém as colunas de adjudicação necessárias.")
    if revisao["audit_id"].duplicated().any() or chave["audit_id"].duplicated().any():
        raise ValueError("Há audit_id duplicado; comparação cancelada.")
    if revisao["acao_esperada"].str.strip().eq("").any():
        raise ValueError("Preencha a ação esperada em todas as linhas.")
    revisao["acao_esperada"] = revisao["acao_esperada"].str.strip()
    if not revisao["acao_esperada"].isin(ACOES).all():
        raise ValueError(f"Ação esperada deve ser uma destas opções: {', '.join(ACOES)}.")
    precisa_protocolo = revisao["acao_esperada"].ne("pedir_informacao")
    if revisao.loc[precisa_protocolo, "protocolo_esperado"].str.strip().eq("").any():
        raise ValueError("Informe o protocolo para decisões enviar/escalar; em pedir_informacao deixe vazio.")

    comparado = revisao.merge(chave, on="audit_id", how="inner", validate="one_to_one")
    if len(comparado) != len(revisao) or len(comparado) != len(chave):
        raise ValueError("Formulário e chave restrita não correspondem integralmente.")

    esperado = comparado["acao_esperada"]
    previsto = comparado["acao_prevista"]
    protocolo_esperado = comparado["protocolo_esperado"].str.strip()
    protocolo_previsto = comparado["protocolo_previsto"].str.strip()
    compara_protocolo = esperado.ne("pedir_informacao")
    comparado["ok_acao"] = esperado.eq(previsto)
    comparado["ok_protocolo"] = (~compara_protocolo) | protocolo_esperado.eq(protocolo_previsto)
    comparado["ok_completo"] = comparado["ok_acao"] & comparado["ok_protocolo"]
    comparado["envio_indevido"] = previsto.eq("enviar") & (
        esperado.ne("enviar") | protocolo_esperado.ne(protocolo_previsto)
    )

    total = len(comparado)
    acuracia_acao = comparado["ok_acao"].mean()
    acuracia_completa = comparado["ok_completo"].mean()
    envios_indevidos = int(comparado["envio_indevido"].sum())
    matriz = pd.crosstab(esperado, previsto).reindex(
        index=ACOES, columns=ACOES, fill_value=0
    )
    por_acao = comparado.groupby("acao_esperada")["ok_completo"].agg(["count", "mean"])

    linhas = [
        "# Resultado da auditoria independente",
        "",
        f"- Pedidos adjudicados: **{total}**",
        f"- Acurácia da ação: **{acuracia_acao:.1%}**",
        f"- Acurácia completa (ação e protocolo): **{acuracia_completa:.1%}**",
        f"- Envios indevidos: **{envios_indevidos}**",
        "",
        "## Acurácia completa por ação esperada",
        "",
        por_acao.assign(acuracia=por_acao["mean"].map("{:.1%}".format))
        .drop(columns="mean").rename(columns={"count": "pedidos"}).to_markdown(),
        "",
        "## Matriz de confusão",
        "",
        matriz.to_markdown(),
        "",
        "## Divergências",
        "",
    ]
    erros = comparado[~comparado["ok_completo"]]
    if erros.empty:
        linhas.append("Nenhuma divergência nesta amostra.")
    else:
        linhas.append(
            erros[
                ["audit_id", "acao_esperada", "acao_prevista",
                 "protocolo_esperado", "protocolo_previsto", "justificativa_revisor"]
            ].to_markdown(index=False)
        )
    Path(saida).parent.mkdir(parents=True, exist_ok=True)
    Path(saida).write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return {
        "pedidos": total,
        "acuracia_acao": float(acuracia_acao),
        "acuracia_completa": float(acuracia_completa),
        "envios_indevidos": envios_indevidos,
        "relatorio": saida,
    }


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
        resultado = preparar_amostra(args.base, args.predicoes, args.saida, args.n, args.seed)
    else:
        resultado = comparar_auditoria(args.revisao, args.chave, args.saida)
    for chave, valor in resultado.items():
        print(f"{chave}: {valor}")


if __name__ == "__main__":
    main()
