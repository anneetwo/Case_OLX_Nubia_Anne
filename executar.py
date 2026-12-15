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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.join("dados", "base_candidato"))
    ap.add_argument("--saida", default="resultados")
    args = ap.parse_args()
    if not os.path.exists(os.path.join(args.base, "centros_de_custo.xlsx")):
        sys.exit(f"Base não encontrada em '{args.base}'. Veja dados/LEIA-ME.md.")
    inter = os.path.join(args.saida, "intermediarios")

    t0 = time.time()
    print("1/4 Tratando os comprovantes...")
    pag, _, qa = consolidar(args.base, saidas=inter)
    print(f"    {qa['registros_lidos']} registros lidos -> {len(pag)} pagamentos únicos")

    print("2/4 Lendo os pedidos...")
    pedidos = ler_pedidos(args.base)
    print(f"    {len(pedidos)} pedidos ({pedidos['canal'].value_counts().to_dict()})")

    print("3/4 Rodando o agente...")
    llm = criar_llm()
    modo = os.getenv("OLX_LLM_MODO", "reserva")
    agente = Agente(pag, os.path.join(args.base, "centros_de_custo.xlsx"), llm=llm, modo_llm=modo)
    dec = pd.DataFrame(agente.processar(pedidos))
    if llm:
        print(f"    LLM: {type(llm).__name__} ({llm.modelo}), modo {modo}, chamadas: {llm.chamadas}")

    print("4/4 Avaliando e salvando...")
    gab = pd.read_csv(os.path.join(args.base, "treino", "respostas_treino.csv"))
    av = avaliar(dec, gab)
    with open(os.path.join(args.saida, "avaliacao_treino.md"), "w", encoding="utf-8") as f:
        f.write(relatorio_md(av, dec))

    detalhe_cols = COLUNAS_ENTREGA + ["canal", "area", "fornecedor_txt", "match_fornecedor",
                                      "extracao", "n_candidatos", "motivo", "revisar"]
    csv_seguro(dec[detalhe_cols]).to_csv(os.path.join(args.saida, "predicoes_detalhado.csv"), index=False)
    entrega = dec[~dec["id_pedido"].isin(gab["id_pedido"])][COLUNAS_ENTREGA]
    csv_seguro(entrega.sort_values("id_pedido")).to_csv(os.path.join(args.saida, "predicoes.csv"), index=False)

    print(f"    treino: acerto da ação {av['acerto_acao']:.1%} | ação + protocolo {av['acerto_completo']:.1%} "
          f"| envios indevidos {av['envios_indevidos']}")
    print(f"    travas de segurança acionadas: {(dec['motivo'] == 'trava_seguranca').sum()}")
    print(f"    predicoes.csv: {len(entrega)} pedidos -> {entrega['acao'].value_counts().to_dict()}")
    print(f"Pronto em {time.time() - t0:.0f}s.")


if __name__ == "__main__":
    main()
