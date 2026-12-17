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
import json
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.agente.avaliacao import avaliar
from src.agente.decisao import Agente
from src.agente.extracao import extrair
from src.agente.llm import ExtratorLLM, modelo_gemini
from src.agente.pedidos import ler_pedidos
from src.texto import norm_text
from src.tratamento.consolidacao import consolidar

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


def _para_json(g):
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in g.items()}


def _de_json(g):
    from datetime import date

    return {
        k: (date.fromisoformat(v) if k == "data" and isinstance(v, str) else v)
        for k, v in g.items()
    }


CAMINHO_CACHE = os.path.join("resultados", "comparacao_llm_leituras.json")
ESPERA_LIMITE_S = 30  # espera depois de bater no limite de requisições
PEDIDOS_POR_MES = 8000


def carregar_cache(caminho=CAMINHO_CACHE):
    """O que o Gemini já leu fica salvo; se a rodada cair no meio, ela recomeça de onde parou."""
    if not os.path.exists(caminho):
        return {}
    with open(caminho, encoding="utf-8") as arquivo:
        return json.load(arquivo)


def salvar_cache(cache, caminho=CAMINHO_CACHE):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(cache, arquivo, ensure_ascii=False)


def chamar_gemini(llm, pedido):
    """(leitura, latência em s, tokens [entrada, saída]). Se falhar, espera e tenta mais uma vez."""
    entrada, saida = llm.tokens_entrada, llm.tokens_saida
    inicio = time.time()
    leitura, _ = llm.extrair(pedido["texto"], pedido["data_pedido"])
    if leitura is None:
        time.sleep(ESPERA_LIMITE_S)
        inicio = time.time()
        leitura, _ = llm.extrair(pedido["texto"], pedido["data_pedido"])
    tokens = [llm.tokens_entrada - entrada, llm.tokens_saida - saida]
    return leitura or {}, time.time() - inicio, tokens


def leitura_do_pedido(llm, pedido, cache, intervalo):
    """(leitura, latência): do cache se já foi lida; senão chama a API. Falha não vai para o cache."""
    pid = pedido["id_pedido"]
    if pid in cache:
        return _de_json(cache[pid]["leitura"]), cache[pid]["latencia_s"]
    leitura, latencia, tokens = chamar_gemini(llm, pedido)
    if leitura:
        cache[pid] = {
            "leitura": _para_json(leitura),
            "latencia_s": round(latencia, 2),
            "tokens": tokens,
        }
        salvar_cache(cache)
    time.sleep(intervalo)
    return leitura, latencia


def comparavel(campo, valor):
    """Fornecedor é comparado normalizado; folha como booleano."""
    if campo == "fornecedor_txt":
        return norm_text(valor or "")
    if campo == "folha":
        return bool(valor)
    return valor


def comparar_campos(regras, leitura):
    return {
        f"igual_{c}": comparavel(c, regras.get(c)) == comparavel(c, leitura.get(c))
        for c in CAMPOS
    }


def avaliar_com_leituras(pedidos, gabarito, leituras):
    """Roda o agente com a leitura do Gemini no lugar das regras (modo "sempre")."""
    pagamentos, _, _ = consolidar(BASE)
    agente = Agente(
        pagamentos,
        os.path.join(BASE, "centros_de_custo.xlsx"),
        llm=Gravado(leituras),
        modo_llm="sempre",
    )
    return avaliar(pd.DataFrame(agente.processar(pedidos)), gabarito)


def custo_mensal(cache, ids, modelo):
    """(tokens de entrada por pedido, tokens de saída por pedido, custo em US$ para 8.000 pedidos)."""
    lidos = [cache[i] for i in ids if i in cache]
    n = max(len(lidos), 1)
    entrada = sum(v["tokens"][0] for v in lidos) / n
    saida = sum(v["tokens"][1] for v in lidos) / n
    preco_entrada, preco_saida = PRECO.get(modelo, PRECO["gemini-3.5-flash-lite"])
    return (
        entrada,
        saida,
        PEDIDOS_POR_MES * (entrada * preco_entrada + saida * preco_saida) / 1e6,
    )


def montar_resumo(llm, comparacao, avaliacao, cache):
    entrada, saida, custo = custo_mensal(cache, comparacao["id_pedido"], llm.modelo)
    return [
        f"Modelo: {llm.modelo} | pedidos: {len(comparacao)} | chamadas nesta rodada: {llm.chamadas} "
        f"| falhas: {int(comparacao['falhou'].sum())}",
        f"Latência média: {comparacao['latencia_s'].mean():.2f}s",
        f"Tokens por pedido: {entrada:.0f} de entrada e {saida:.0f} de saída",
        f"Custo estimado com o Gemini em todos os 8.000 pedidos do mês: US$ {custo:.2f}",
        *[
            f"Concordância com as regras em {c}: {comparacao[f'igual_{c}'].mean():.1%}"
            for c in CAMPOS
        ],
        f"Agente com a leitura do Gemini: acerto da ação {avaliacao['acerto_acao']:.1%} | "
        f"ação + protocolo {avaliacao['acerto_completo']:.1%} | envios indevidos {avaliacao['envios_indevidos']}",
    ]


def salvar_resultados(comparacao, avaliacao, resumo):
    os.makedirs("resultados", exist_ok=True)
    erros = avaliacao["merge"][~avaliacao["merge"]["ok"]]
    comparacao.to_csv(os.path.join("resultados", "comparacao_llm.csv"), index=False)
    erros[["id_pedido", "acao_gab", "acao", "protocolo_gab", "protocolo"]].to_csv(
        os.path.join("resultados", "comparacao_llm_erros.csv"), index=False
    )
    with open(
        os.path.join("resultados", "comparacao_llm.md"), "w", encoding="utf-8"
    ) as f:
        f.write(
            "# Gemini x regras nos 200 pedidos do treino\n\n"
            + "\n".join(f"- {r}" for r in resumo)
            + "\n"
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--intervalo", type=float, default=6.0, help="segundos entre chamadas"
    )
    args = ap.parse_args()
    chave = os.getenv("GEMINI_API_KEY")
    if not chave:
        sys.exit("Defina GEMINI_API_KEY (crie a chave no Google AI Studio).")
    llm = ExtratorLLM(modelo_gemini(chave), configuracoes={"temperature": 0})
    gabarito = pd.read_csv(os.path.join(BASE, "treino", "respostas_treino.csv"))
    pedidos = ler_pedidos(BASE)
    pedidos = pedidos[pedidos["id_pedido"].isin(gabarito["id_pedido"])]
    cache = carregar_cache()

    linhas, leituras = [], {}
    for _, pedido in pedidos.iterrows():
        leitura, latencia = leitura_do_pedido(llm, pedido, cache, args.intervalo)
        leituras[pedido["texto"]] = leitura
        linhas.append(
            {
                "id_pedido": pedido["id_pedido"],
                "latencia_s": round(latencia, 2),
                "falhou": not leitura,
                **comparar_campos(
                    extrair(pedido["texto"], pedido["data_pedido"]), leitura
                ),
            }
        )

    print("Rodando o agente com a leitura do Gemini...")
    avaliacao = avaliar_com_leituras(pedidos, gabarito, leituras)
    comparacao = pd.DataFrame(linhas)
    resumo = montar_resumo(llm, comparacao, avaliacao, cache)
    salvar_resultados(comparacao, avaliacao, resumo)
    print("\n".join(resumo))


if __name__ == "__main__":
    main()
