"""Compara o Gemini com as regras nos 200 pedidos de treino, com chamadas reais à API.

Mede duas coisas:
1. Extração: em quantos pedidos o Gemini lê os mesmos campos que as regras (fornecedor, data, mês, valor...).
2. Decisão: se o Gemini lesse todos os pedidos no lugar das regras (modo "sempre"), quantas ações e
   protocolos o agente acertaria no gabarito e quantos envios indevidos teria. A decisão continua nas regras;
   só a leitura do texto muda.

Também soma os tokens que a API informa, para calcular o custo real por pedido.
Precisa de GEMINI_API_KEY no ambiente. São 200 chamadas; o intervalo padrão de 6 s respeita o limite da
camada gratuita (~10 por minuto). Leva uns 20 minutos.

    GEMINI_API_KEY=... python scripts/comparar_llm.py
    GEMINI_API_KEY=... python scripts/comparar_llm.py --intervalo 1   # camada paga
"""
import argparse
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.agente.avaliacao import avaliar             # noqa: E402
from src.agente.decisao import Agente                 # noqa: E402
from src.agente.extracao import extrair               # noqa: E402
from src.agente.llm import ExtratorLLM, modelo_gemini  # noqa: E402
from src.agente.pedidos import ler_pedidos            # noqa: E402
from src.texto import norm_text                # noqa: E402
from src.tratamento.consolidacao import consolidar    # noqa: E402

BASE = os.path.join("dados", "base_candidato")
CAMPOS = ["fornecedor_txt", "data", "mes", "valor", "valor_aprox", "folha"]
# preços por milhão de tokens (US$), Google AI Studio, dezembro de 2026
PRECO = {"gemini-3.5-flash-lite": (0.30, 2.50), "gemini-3.8-flash": (1.50, 7.50)}


class Gravado:
    """Devolve a leitura que o Gemini já fez, para não chamar a API duas vezes."""
    def __init__(self, leituras):
        self.leituras = leituras
        self.chamadas = 0

    def extrair(self, texto, data_pedido, historico=()):
        self.chamadas += 1
        return self.leituras.get(texto), []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--intervalo", type=float, default=6.0, help="segundos entre chamadas")
    args = ap.parse_args()
    chave = os.getenv("GEMINI_API_KEY")
    if not chave:
        sys.exit("Defina GEMINI_API_KEY (crie a chave no Google AI Studio).")
    llm = ExtratorLLM(modelo_gemini(chave))
    gab = pd.read_csv(os.path.join(BASE, "treino", "respostas_treino.csv"))
    ped = ler_pedidos(BASE)
    ped = ped[ped["id_pedido"].isin(gab["id_pedido"])]

    linhas, leituras = [], {}
    for _, pedido in ped.iterrows():
        pelas_regras = extrair(pedido["texto"], pedido["data_pedido"])
        inicio = time.time()
        pelo_gemini, _ = llm.extrair(pedido["texto"], pedido["data_pedido"])
        if pelo_gemini is None:             # limite de requisições: espera e tenta mais uma vez
            time.sleep(30)
            pelo_gemini, _ = llm.extrair(pedido["texto"], pedido["data_pedido"])
        latencia = time.time() - inicio
        pelo_gemini = pelo_gemini or {}
        leituras[pedido["texto"]] = pelo_gemini
        linha = {"id_pedido": pedido["id_pedido"], "latencia_s": round(latencia, 2), "falhou": not pelo_gemini}
        for campo in CAMPOS:
            regra, gemini = pelas_regras.get(campo), pelo_gemini.get(campo)
            if campo == "fornecedor_txt":
                regra, gemini = norm_text(regra or ""), norm_text(gemini or "")
            if campo == "folha":
                regra, gemini = bool(regra), bool(gemini)
            linha[f"igual_{campo}"] = regra == gemini
        linhas.append(linha)
        time.sleep(args.intervalo)

    print("Rodando o agente com a leitura do Gemini...")
    pag, _, _ = consolidar(BASE)
    ag = Agente(pag, os.path.join(BASE, "centros_de_custo.xlsx"), llm=Gravado(leituras), modo_llm="sempre")
    dec = pd.DataFrame(ag.processar(ped))
    av = avaliar(dec, gab)
    erros = av["merge"][~av["merge"]["ok"]][["id_pedido", "acao_gab", "acao", "protocolo_gab", "protocolo"]]

    df = pd.DataFrame(linhas)
    os.makedirs("resultados", exist_ok=True)
    df.to_csv(os.path.join("resultados", "comparacao_llm.csv"), index=False)
    erros.to_csv(os.path.join("resultados", "comparacao_llm_erros.csv"), index=False)

    n = len(df)
    ent, sai = llm.tokens_entrada / n, llm.tokens_saida / n
    pe, ps = PRECO.get(llm.modelo, PRECO["gemini-3.5-flash-lite"])
    custo_mes = 8000 * (ent * pe + sai * ps) / 1e6
    resumo = [
        f"Modelo: {llm.modelo} | pedidos: {n} | chamadas: {llm.chamadas} | falhas: {int(df['falhou'].sum())}",
        f"Latência média: {df['latencia_s'].mean():.2f}s",
        f"Tokens por pedido: {ent:.0f} de entrada e {sai:.0f} de saída",
        f"Custo estimado com o Gemini em todos os 8.000 pedidos do mês: US$ {custo_mes:.2f}",
    ] + [f"Concordância com as regras em {c}: {df[f'igual_{c}'].mean():.1%}" for c in CAMPOS] + [
        f"Agente com a leitura do Gemini: acerto da ação {av['acerto_acao']:.1%} | "
        f"ação + protocolo {av['acerto_completo']:.1%} | envios indevidos {av['envios_indevidos']}",
    ]
    with open(os.path.join("resultados", "comparacao_llm.md"), "w", encoding="utf-8") as f:
        f.write("# Gemini x regras nos 200 pedidos do treino\n\n" + "\n".join(f"- {r}" for r in resumo) + "\n")
    print("\n".join(resumo))


if __name__ == "__main__":
    main()
