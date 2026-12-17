from datetime import date

import pandas as pd
from conftest import llm_que_responde, pedido

from src.agente.decisao import Agente, palavra_a_palavra
from src.agente.extracao import extrair

HOJE = pd.Timestamp("2026-11-10 10:00")


def test_extrai_valor_exato_e_data():
    i = extrair(
        "Oi, preciso do comprovante do pagamento de R$ 1.170,99 para a Costa & Ribeiro ME, feito em 1 de janeiro.",
        HOJE,
    )
    assert i["valor"] == 1170.99 and i["data"] == date(2026, 1, 1)
    assert i["fornecedor_txt"] == "Costa & Ribeiro ME"


def test_extrai_valor_aproximado_em_mil():
    i = extrair(
        "Podem mandar o comprovante da Pama Engenharia ME paga em 13 de maio? Foi cerca de R$ 8,2 mil.",
        HOJE,
    )
    assert (
        i["valor_aprox"] == 8.2
        and i["data"] == date(2026, 5, 13)
        and i["fornecedor_txt"] == "Pama Engenharia ME"
    )


def test_extrai_mes_folha_e_ontem():
    assert extrair("comprovante da Delta Construções Ltda de março.", HOJE)["mes"] == 3
    assert (
        extrair("comprovante da Delta Construções Ltda de março.", HOJE)[
            "fornecedor_txt"
        ]
        == "Delta Construções Ltda"
    )
    f = extrair(
        "Podem enviar o comprovante da folha de pagamento de 09/2026? Valor 1.254.723,42.",
        HOJE,
    )
    assert f["folha"] and f["mes"] == 9 and f["valor"] == 1254723.42
    assert extrair("pagamento da X Ltda que saiu ontem.", HOJE)["data"] == date(
        2026, 11, 9
    )


def test_typo_aceito_so_palavra_a_palavra():
    assert palavra_a_palavra("VAGUARDA TECNOLOGIA LTDA", "VANGUARDA TECNOLOGIA LTDA")
    assert not palavra_a_palavra("OASIS COMERCIO", "CAIS COMERCIO")


def decide(pagamentos, cadastro_xlsx, texto, quem="ana@x.example", **kw):
    return Agente(pagamentos, cadastro_xlsx, **kw).decidir(pedido(texto, quem))


def test_envia_pagamento_unico_para_area_dona(pagamentos, cadastro_xlsx):
    d = decide(
        pagamentos,
        cadastro_xlsx,
        "Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00) para a prestação de contas.",
    )
    assert d["acao"] == "enviar" and d["protocolo"] == "PAG-2026-000001"


def test_typo_no_nome_ainda_envia_mas_pede_revisao(pagamentos, cadastro_xlsx):
    d = decide(
        pagamentos,
        cadastro_xlsx,
        "Preciso do comprovante do pagamento da Vaguarda Tecnologia Ltda, de 2026-03-10, uns R$ 1,5 mil.",
    )
    assert d["acao"] == "enviar" and d["revisar"]


def test_regra_2_area_errada_escala(pagamentos, cadastro_xlsx):
    d = decide(
        pagamentos,
        cadastro_xlsx,
        "Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00).",
        quem="bia@x.example",
    )
    assert d["acao"] == "escalar" and d["motivo"] == "area_sem_permissao"
    assert (
        d["protocolo"] == "PAG-2026-000001"
    )  # o gabarito mantém o protocolo identificado


def test_regra_1_folha(pagamentos, cadastro_xlsx):
    t = "Oi, preciso do comprovante do pagamento da folha de julho, no valor de 1.292.830,71."
    assert (
        decide(pagamentos, cadastro_xlsx, t, quem="caio@x.example")["acao"] == "enviar"
    )  # RH
    d = decide(pagamentos, cadastro_xlsx, t, quem="ana@x.example")  # Tech
    assert d["acao"] == "escalar" and d["motivo"] == "folha_sem_permissao"


def test_regras_3_e_6_varios_pagamentos_pergunta(pagamentos, cadastro_xlsx):
    d = decide(
        pagamentos,
        cadastro_xlsx,
        "Preciso do comprovante do pagamento da Vanguarda Tecnologia Ltda de março.",
    )
    assert d["acao"] == "pedir_informacao" and d["falta"] == "data ou valor"
    assert d["protocolo"] == "PAG-2026-000001 | PAG-2026-000002"
    s = decide(
        pagamentos,
        cadastro_xlsx,
        "Podem me mandar o comprovante da Vanguarda Tecnologia Ltda?",
    )
    assert (
        s["acao"] == "pedir_informacao"
        and s["protocolo"] == ""
        and s["falta"] == "data ou valor"
    )


def test_regra_5_sem_comprovante_escala(pagamentos, cadastro_xlsx):
    d = decide(
        pagamentos,
        cadastro_xlsx,
        "Preciso do comprovante do pagamento da Vanguarda Tecnologia Ltda de junho, no valor de 999,99.",
    )
    assert d["acao"] == "escalar" and d["motivo"] == "sem_comprovante"
    f = decide(
        pagamentos,
        cadastro_xlsx,
        "Podem enviar o comprovante do pagamento para a Oásis Comércio? Foi em abril.",
        quem="bia@x.example",
    )
    assert f["acao"] == "escalar"  # não vira "Cais Comércio" por engano


def test_solicitante_desconhecido_escala(pagamentos, cadastro_xlsx):
    d = decide(
        pagamentos,
        cadastro_xlsx,
        "Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00).",
        quem="intruso@x.example",
    )
    assert d["acao"] == "escalar"


def test_llm_so_entra_quando_as_regras_nao_acham_nada(pagamentos, cadastro_xlsx):
    llm = llm_que_responde({"fornecedor": "Vanguarda Tecnologia Ltda", "valor": 1500.0})
    ag = Agente(pagamentos, cadastro_xlsx, llm=llm)
    normal = ag.decidir(
        pedido("Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00).")
    )
    assert llm.chamadas == 0 and normal["extracao"] == "regras"
    estranho = ag.decidir(
        pedido(
            "me manda aquele comprovante dos 1.500,00 que pagamos pra vanguarda tecnologia ltda"
        )
    )
    assert llm.chamadas == 1 and estranho["extracao"] == "llm"
    assert (
        estranho["acao"] == "enviar" and estranho["revisar"]
    )  # decisão continua nas regras; humano revisa


def test_modo_sempre_usa_so_a_leitura_do_llm(pagamentos, cadastro_xlsx):
    llm = llm_que_responde({"fornecedor": "Vanguarda Tecnologia Ltda", "valor": 1500.0})
    ag = Agente(pagamentos, cadastro_xlsx, llm=llm, modo_llm="sempre")
    # o texto cita outro valor, mas no modo "sempre" vale só o que o LLM leu (Vanguarda, 1.500,00)
    d = ag.decidir(
        pedido("Preciso do comprovante da Vanguarda Tecnologia Ltda (2.500,00).")
    )
    assert llm.chamadas == 1 and d["extracao"] == "llm"
    assert (
        d["acao"] == "enviar" and d["protocolo"] == "PAG-2026-000001" and d["revisar"]
    )


def test_copia_conflitante_do_mesmo_protocolo_escala(pagamentos, cadastro_xlsx):
    base = pagamentos.copy()
    base["duplicata_conflito"] = False
    base.loc[base.index[0], "duplicata_conflito"] = True
    agente = Agente(base, cadastro_xlsx)
    decisao = agente.decidir(
        pedido(
            "Preciso do comprovante da Vanguarda Tecnologia Ltda "
            "(1.500,00) para a prestação de contas."
        )
    )
    assert decisao["acao"] == "escalar"
    assert decisao["motivo"] == "duplicata_conflitante"
    assert decisao["revisar"] is True
    assert "divergentes" in decisao["justificativa"]
