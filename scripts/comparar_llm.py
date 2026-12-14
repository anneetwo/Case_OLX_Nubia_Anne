"""Compara a extração do Gemini com a das regras nos 200 pedidos de treino.

Serve para o registro de uso de IA: mostra, com número, se vale a pena trocar regras por LLM.
Precisa de GEMINI_API_KEY no ambiente. São 200 chamadas; o intervalo padrão de 6 s respeita
o limite de requisições por minuto da camada gratuita (~10 por minuto). Leva uns 20 minutos.

    GEMINI_API_KEY=... python scripts/comparar_llm.py
"""
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.agente.extracao import extrair            # noqa: E402
from src.agente.llm import ExtratorGemini           # noqa: E402
from src.agente.pedidos import ler_pedidos          # noqa: E402
from src.agente.texto import norm_text              # noqa: E402

BASE = os.path.join("dados", "base_candidato")
CAMPOS = ["fornecedor_txt", "data", "mes", "valor", "valor_aprox", "folha"]


def main(intervalo=6.0):
    chave = os.getenv("GEMINI_API_KEY")
    if not chave:
        sys.exit("Defina GEMINI_API_KEY (crie a chave no Google AI Studio).")
    llm = ExtratorGemini(chave)
    gab = pd.read_csv(os.path.join(BASE, "treino", "respostas_treino.csv"))
    ped = ler_pedidos(BASE)
    ped = ped[ped["id_pedido"].isin(gab["id_pedido"])]

    linhas = []
    for _, p in ped.iterrows():
        regras = extrair(p["texto"], p["data_pedido"])
        t0 = time.time()
        g = llm.extrair(p["texto"], p["data_pedido"]) or {}
        lat = time.time() - t0
        linha = {"id_pedido": p["id_pedido"], "latencia_s": round(lat, 2), "falhou": not g}
        for c in CAMPOS:
            a, b = regras.get(c), g.get(c)
            if c == "fornecedor_txt":
                a, b = norm_text(a or ""), norm_text(b or "")
            if c == "folha":
                a, b = bool(a), bool(b)
            linha[f"igual_{c}"] = a == b
        linhas.append(linha)
        time.sleep(intervalo)

    df = pd.DataFrame(linhas)
    os.makedirs("resultados", exist_ok=True)
    df.to_csv(os.path.join("resultados", "comparacao_llm.csv"), index=False)
    print(f"Modelo: {llm.modelo} | chamadas: {llm.chamadas} | falhas: {int(df['falhou'].sum())}")
    print(f"Latência média: {df['latencia_s'].mean():.2f}s")
    for c in CAMPOS:
        print(f"Concordância em {c}: {df[f'igual_{c}'].mean():.1%}")


if __name__ == "__main__":
    main()
