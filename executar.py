"""Roda o case do começo ao fim.

    python executar.py                      # usa dados/base_candidato
    python executar.py --base /outro/lugar  # se a base estiver em outra pasta
    GEMINI_API_KEY=... python executar.py   # liga a extração por LLM (Gemini) como rede de segurança
    OLX_LLM=ollama python executar.py       # alternativa: LLM local, custo zero
    OLX_LLM_MODO=sempre ...                 # o LLM lê todos os pedidos (só para medir; são 8.000 chamadas)

Saídas em resultados/:
    predicoes.csv              7.800 pedidos sem gabarito (entrega do case)
    predicoes_detalhado.csv    os 8.000 pedidos, com colunas de diagnóstico
    avaliacao_treino.md        acurácia nos 200 pedidos com gabarito
    intermediarios/            base consolidada e resumo de qualidade (não vão para o Git)
"""

import argparse
import os
import sys
import time

import pandas as pd

from src.agente.avaliacao import avaliar, relatorio_md
from src.agente.decisao import Agente
from src.agente.llm import criar_llm
from src.agente.pedidos import ler_pedidos
from src.agente.seguranca import csv_seguro
from src.tratamento.consolidacao import consolidar

COLUNAS_ENTREGA = ["id_pedido", "acao", "protocolo", "arquivo", "justificativa", "resposta_rascunho"]
COLUNAS_DIAGNOSTICO = [
    "canal",
    "area",
    "fornecedor_txt",
    "match_fornecedor",
    "extracao",
    "n_candidatos",
    "motivo",
    "revisar",
]


def ler_argumentos():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=os.path.join("dados", "base_candidato"))
    parser.add_argument("--saida", default="resultados")
    args = parser.parse_args()
    if not os.path.exists(os.path.join(args.base, "centros_de_custo.xlsx")):
        sys.exit(f"Base não encontrada em '{args.base}'. Veja dados/LEIA-ME.md.")
    return args


def rodar_agente(pagamentos, pedidos, base):
    llm = criar_llm()
    modo = os.getenv("OLX_LLM_MODO", "reserva")
    agente = Agente(pagamentos, os.path.join(base, "centros_de_custo.xlsx"), llm=llm, modo_llm=modo)
    decisoes = pd.DataFrame(agente.processar(pedidos))
    if llm:
        print(f"    LLM: {type(llm).__name__} ({llm.modelo}), modo {modo}, chamadas: {llm.chamadas}")
    return decisoes


def salvar_saidas(decisoes, gabarito, avaliacao, pasta):
    """Grava a avaliação, o CSV detalhado (8.000 pedidos) e o de entrega (sem os do treino)."""
    with open(os.path.join(pasta, "avaliacao_treino.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write(relatorio_md(avaliacao, decisoes))
    detalhado = decisoes[[*COLUNAS_ENTREGA, *COLUNAS_DIAGNOSTICO]]
    csv_seguro(detalhado).to_csv(os.path.join(pasta, "predicoes_detalhado.csv"), index=False)
    entrega = decisoes[~decisoes["id_pedido"].isin(gabarito["id_pedido"])][COLUNAS_ENTREGA]
    csv_seguro(entrega.sort_values("id_pedido")).to_csv(os.path.join(pasta, "predicoes.csv"), index=False)
    return entrega


def main():
    args = ler_argumentos()
    inicio = time.time()
    print("1/4 Tratando os comprovantes...")
    pagamentos, _, qualidade = consolidar(args.base, saidas=os.path.join(args.saida, "intermediarios"))
    print(f"    {qualidade['registros_lidos']} registros lidos -> {len(pagamentos)} pagamentos únicos")

    print("2/4 Lendo os pedidos...")
    pedidos = ler_pedidos(args.base)
    print(f"    {len(pedidos)} pedidos ({pedidos['canal'].value_counts().to_dict()})")

    print("3/4 Rodando o agente...")
    decisoes = rodar_agente(pagamentos, pedidos, args.base)

    print("4/4 Avaliando e salvando...")
    gabarito = pd.read_csv(os.path.join(args.base, "treino", "respostas_treino.csv"))
    avaliacao = avaliar(decisoes, gabarito)
    entrega = salvar_saidas(decisoes, gabarito, avaliacao, args.saida)
    print(
        f"    treino: acerto da ação {avaliacao['acerto_acao']:.1%} | "
        f"ação + protocolo {avaliacao['acerto_completo']:.1%} | envios indevidos {avaliacao['envios_indevidos']}"
    )
    print(f"    travas de segurança acionadas: {(decisoes['motivo'] == 'trava_seguranca').sum()}")
    print(f"    predicoes.csv: {len(entrega)} pedidos -> {entrega['acao'].value_counts().to_dict()}")
    print(f"Pronto em {time.time() - inicio:.0f}s.")


if __name__ == "__main__":
    main()
