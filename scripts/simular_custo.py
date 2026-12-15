"""Simula o custo de atender os pedidos de comprovante na mão e com o agente.

Todas as premissas ficam no topo do arquivo e também podem ser trocadas pela linha de comando.
Exemplo: python scripts/simular_custo.py --salario 6000 --pedidos 10000

Os números de pedidos escalados e de revisões vêm do resultado do agente na base inteira
(8.000 pedidos): 2.002 escalados e 432 envios marcados para revisão.
"""

import argparse

# Volume (base do case: 8.000 pedidos entre 2 e 27/11/2026)
PEDIDOS_MES = 8000
ESCALADOS = 2002          # continuam com uma pessoa, como a política pede
REVISOES = 432            # envios que o agente marca para alguém conferir
MIN_REVISAO = 1.0         # minutos para conferir um envio marcado

# Pessoa do financeiro (analista financeiro pleno)
SALARIO = 5000.0          # R$/mês, média do Glassdoor citada pela Toexceed (out/2026)
FATOR_ENCARGOS = 1.7      # salário + encargos CLT + benefícios (Lucro Presumido/Real)
HORAS_MES = 168           # 21 dias úteis × 8 h

# Quanto tempo leva um pedido feito na mão, em três cenários
CENARIOS = {"rápido": 3.0, "médio": 5.0, "lento": 8.0}

# Custos do agente
HORAS_MANUTENCAO = 16     # h/mês para acompanhar, ajustar regras e cadastros
CUSTO_HORA_DEV = 80.0     # R$/h de quem mantém o agente
API_USD = 7.20            # pior caso: Gemini Flash (preço 2027) em todos os 8.000 pedidos
DOLAR = 6.0
INFRA = 50.0              # R$/mês, máquina pequena de nuvem

# Construção (custo único)
HORAS_CONSTRUCAO = 80


def simular(a):
    custo_hora = a.salario * a.fator / a.horas_mes
    fixo_agente = a.manutencao * a.custo_dev + a.api_usd * a.dolar + a.infra
    escalados = round(a.pedidos * ESCALADOS / PEDIDOS_MES)
    revisoes = round(a.pedidos * REVISOES / PEDIDOS_MES)
    linhas = []
    for nome, minutos in CENARIOS.items():
        h_manual = a.pedidos * minutos / 60
        h_agente = escalados * minutos / 60 + revisoes * a.min_revisao / 60
        r_manual = h_manual * custo_hora
        r_agente = h_agente * custo_hora + fixo_agente
        economia = r_manual - r_agente
        linhas.append({
            "cenario": nome, "minutos": minutos,
            "h_manual": h_manual, "h_agente": h_agente, "h_economia": h_manual - h_agente,
            "pessoas": (h_manual - h_agente) / a.horas_mes,
            "r_manual": r_manual, "r_agente": r_agente, "r_economia": economia,
            "payback_meses": a.construcao * a.custo_dev / economia if economia > 0 else float("inf"),
        })
    return custo_hora, fixo_agente, escalados, revisoes, linhas


def reais(v):
    return "R$ " + f"{v:,.0f}".replace(",", ".")


def horas(v):
    return f"{v:,.0f} h".replace(",", ".")


def decimal(v):
    return f"{v:.1f}".replace(".", ",")


def prazo(meses):
    if meses < 1:
        return f"{meses * 30:.0f} dias"
    return f"{decimal(meses)} meses"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pedidos", type=int, default=PEDIDOS_MES)
    p.add_argument("--salario", type=float, default=SALARIO)
    p.add_argument("--fator", type=float, default=FATOR_ENCARGOS)
    p.add_argument("--horas-mes", type=float, default=HORAS_MES)
    p.add_argument("--min-revisao", type=float, default=MIN_REVISAO)
    p.add_argument("--manutencao", type=float, default=HORAS_MANUTENCAO)
    p.add_argument("--custo-dev", type=float, default=CUSTO_HORA_DEV)
    p.add_argument("--api-usd", type=float, default=API_USD)
    p.add_argument("--dolar", type=float, default=DOLAR)
    p.add_argument("--infra", type=float, default=INFRA)
    p.add_argument("--construcao", type=float, default=HORAS_CONSTRUCAO)
    a = p.parse_args()

    custo_hora, fixo, esc, rev, linhas = simular(a)
    print(f"Custo da hora do analista: {reais(custo_hora)} "
          f"({reais(a.salario)} × {decimal(a.fator)} ÷ {a.horas_mes:.0f} h)")
    print(f"Custo fixo do agente por mês: {reais(fixo)} "
          f"(manutenção {reais(a.manutencao * a.custo_dev)} + API {reais(a.api_usd * a.dolar)} + nuvem {reais(a.infra)})")
    print(f"Pedidos: {a.pedidos} por mês, {esc} escalados, {rev} revisões\n")

    print("| Cenário | Min. por pedido | Horas na mão | Horas com agente | Horas economizadas | Pessoas liberadas |")
    print("|---|---|---|---|---|---|")
    for l in linhas:
        print(f"| {l['cenario']} | {l['minutos']:.0f} | {horas(l['h_manual'])} | {horas(l['h_agente'])} | "
              f"{horas(l['h_economia'])} ({l['h_economia'] / l['h_manual']:.0%}) | {decimal(l['pessoas'])} |")
    print()
    print("| Cenário | Custo na mão / mês | Custo com agente / mês | Economia / mês | Economia / ano | Construção se paga em |")
    print("|---|---|---|---|---|---|")
    for l in linhas:
        print(f"| {l['cenario']} | {reais(l['r_manual'])} | {reais(l['r_agente'])} | {reais(l['r_economia'])} | "
              f"{reais(l['r_economia'] * 12)} | {prazo(l['payback_meses'])} |")


if __name__ == "__main__":
    main()
