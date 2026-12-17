"""Simula o custo de atender os pedidos de comprovante na mão e com o agente, e quanto tempo
quem pede (Marketing, Tech, RH...) espera pelo comprovante antes e depois do agente.

Todas as premissas ficam no topo do arquivo e também podem ser trocadas pela linha de comando.
Exemplo: python scripts/simular_custo.py --salario 6000 --pedidos 10000

Os números de pedidos escalados e de revisões vêm do resultado do agente na base inteira
(8.000 pedidos): 2.002 escalados e 436 envios marcados para revisão.
"""

import argparse

# Volume (base do case: 8.000 pedidos entre 2 e 27/11/2026)
PEDIDOS_MES = 8000
ESCALADOS = 2002  # continuam com uma pessoa, como a política pede
REVISOES = 436  # envios que o agente marca para alguém conferir
MIN_REVISAO = 1.0  # minutos para conferir um envio marcado

# Pessoa do financeiro (analista financeiro pleno)
SALARIO = 5000.0  # R$/mês, média do Glassdoor citada pela Toexceed (out/2026)
FATOR_ENCARGOS = 1.7  # salário + encargos CLT + benefícios (Lucro Presumido/Real)
HORAS_MES = 168  # 21 dias úteis x 8 h

# Quanto tempo leva um pedido feito na mão, em três cenários
CENARIOS = {"rápido": 3.0, "médio": 5.0, "lento": 8.0}

# Custos do agente
HORAS_MANUTENCAO = 16  # h/mês para acompanhar, ajustar regras e cadastros
CUSTO_HORA_DEV = 80.0  # R$/h de quem mantém o agente
API_USD = 7.20  # pior caso: Gemini Flash (preço 2027) em todos os 8.000 pedidos
DOLAR = 6.0
INFRA = 50.0  # R$/mês, máquina pequena de nuvem

# Espera de quem pede, em horas úteis (1 dia útil = 8 h). Estimativas minhas, ajustáveis.
FILA_FINANCEIRO = 8.0  # hoje: até alguém do financeiro pegar o pedido (1 dia útil)
ANALISE_ESCALADO = 8.0  # análise de um caso escalado depois que sai da fila
RESPOSTA_SOLICITANTE = 2.0  # quanto quem pediu demora para responder uma pergunta
CICLO_AGENTE = 1.0  # o agente roda de hora em hora
REVISAO_HUMANA = 4.0  # envio marcado para revisão: alguém confere no mesmo dia
DETALHADO = "resultados/predicoes_detalhado.csv"
HORAS_DIA_UTIL = 8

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
        linhas.append(
            {
                "cenario": nome,
                "minutos": minutos,
                "h_manual": h_manual,
                "h_agente": h_agente,
                "h_economia": h_manual - h_agente,
                "pessoas": (h_manual - h_agente) / a.horas_mes,
                "r_manual": r_manual,
                "r_agente": r_agente,
                "r_economia": economia,
                "payback_meses": a.construcao * a.custo_dev / economia
                if economia > 0
                else float("inf"),
            }
        )
    return custo_hora, fixo_agente, escalados, revisoes, linhas


def espera_horas(acao, revisar, com_agente):
    """Horas úteis entre o pedido e a resposta final para quem pediu."""
    if not com_agente:
        if acao == "enviar":
            return FILA_FINANCEIRO
        if acao == "pedir_informacao":
            return FILA_FINANCEIRO + RESPOSTA_SOLICITANTE + FILA_FINANCEIRO
        return FILA_FINANCEIRO + ANALISE_ESCALADO
    if acao == "enviar":
        return CICLO_AGENTE + (REVISAO_HUMANA if revisar else 0)
    if acao == "pedir_informacao":
        return CICLO_AGENTE + RESPOSTA_SOLICITANTE + CICLO_AGENTE
    return (
        FILA_FINANCEIRO + ANALISE_ESCALADO
    )  # escalado: considerei que não melhora, para não exagerar


def simular_espera(caminho=DETALHADO):
    import pandas as pd

    d = pd.read_csv(caminho, usecols=["area", "acao", "revisar"])
    d["revisar"] = d["revisar"].astype(str).str.lower().eq("true")
    d["antes"] = [
        espera_horas(a, r, False) for a, r in zip(d["acao"], d["revisar"], strict=True)
    ]
    d["depois"] = [
        espera_horas(a, r, True) for a, r in zip(d["acao"], d["revisar"], strict=True)
    ]
    d["mesmo_dia_antes"] = d["antes"] < HORAS_DIA_UTIL
    d["mesmo_dia_depois"] = d["depois"] < HORAS_DIA_UTIL
    por_area = d.groupby("area")[
        ["antes", "depois", "mesmo_dia_antes", "mesmo_dia_depois"]
    ].mean()
    por_area["pedidos"] = d.groupby("area").size()
    total = d[["antes", "depois", "mesmo_dia_antes", "mesmo_dia_depois"]].mean()
    por_acao = (
        d.assign(tipo=d["acao"] + d["revisar"].map({True: " (com revisão)", False: ""}))
        .groupby("tipo")[["antes", "depois"]]
        .agg(["mean", "size"])
    )
    return por_area, total, por_acao


def tempo_legivel(h):
    if h < HORAS_DIA_UTIL:
        return f"{decimal(h)} h".replace(",0 h", " h")
    return f"{decimal(h / HORAS_DIA_UTIL)} dias úteis".replace(
        ",0 dias", " dias"
    ).replace("1 dias úteis", "1 dia útil")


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


def ler_premissas():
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
    return p.parse_args()


def imprimir_custos(a, custo_hora, fixo, esc, rev, linhas):
    print(
        f"Custo da hora do analista: {reais(custo_hora)} "
        f"({reais(a.salario)} x {decimal(a.fator)} ÷ {a.horas_mes:.0f} h)"
    )
    print(
        f"Custo fixo do agente por mês: {reais(fixo)} "
        f"(manutenção {reais(a.manutencao * a.custo_dev)} + API {reais(a.api_usd * a.dolar)} + nuvem {reais(a.infra)})"
    )
    print(f"Pedidos: {a.pedidos} por mês, {esc} escalados, {rev} revisões\n")
    print(
        "| Cenário | Min. por pedido | Horas na mão | Horas com agente | Horas economizadas | Pessoas liberadas |"
    )
    print("|---|---|---|---|---|---|")
    for c in linhas:
        print(
            f"| {c['cenario']} | {c['minutos']:.0f} | {horas(c['h_manual'])} | {horas(c['h_agente'])} | "
            f"{horas(c['h_economia'])} ({c['h_economia'] / c['h_manual']:.0%}) | {decimal(c['pessoas'])} |"
        )
    print()
    print(
        "| Cenário | Custo na mão / mês | Custo com agente / mês | Economia / mês | Economia / ano | Construção se paga em |"
    )
    print("|---|---|---|---|---|---|")
    for c in linhas:
        print(
            f"| {c['cenario']} | {reais(c['r_manual'])} | {reais(c['r_agente'])} | {reais(c['r_economia'])} | "
            f"{reais(c['r_economia'] * 12)} | {prazo(c['payback_meses'])} |"
        )


def imprimir_espera(por_area, total, por_acao):
    print("\nEspera de quem pede, por tipo de resposta (horas úteis)\n")
    print("| Tipo de resposta | Pedidos | Hoje | Com agente |")
    print("|---|---|---|---|")
    for tipo, t in por_acao.iterrows():
        print(
            f"| {tipo} | {int(t[('antes', 'size')])} | {tempo_legivel(t[('antes', 'mean')])} | "
            f"{tempo_legivel(t[('depois', 'mean')])} |"
        )
    print("\nEspera média por área de quem pede\n")
    print(
        "| Área | Pedidos | Hoje | Com agente | Respondidos em menos de 1 dia útil, hoje | Com agente |"
    )
    print("|---|---|---|---|---|---|")
    for area, t in por_area.iterrows():
        print(
            f"| {area} | {int(t['pedidos'])} | {tempo_legivel(t['antes'])} | {tempo_legivel(t['depois'])} | "
            f"{t['mesmo_dia_antes']:.0%} | {t['mesmo_dia_depois']:.0%} |"
        )
    print(
        f"| Todas | {int(por_area['pedidos'].sum())} | {tempo_legivel(total['antes'])} | {tempo_legivel(total['depois'])} | "
        f"{total['mesmo_dia_antes']:.0%} | {total['mesmo_dia_depois']:.0%} |"
    )


def main():
    premissas = ler_premissas()
    imprimir_custos(premissas, *simular(premissas))
    try:
        espera = simular_espera()
    except FileNotFoundError:
        print(
            f"\n(Para a parte de espera, rode antes o executar.py para gerar {DETALHADO}.)"
        )
        return
    imprimir_espera(*espera)


if __name__ == "__main__":
    main()
