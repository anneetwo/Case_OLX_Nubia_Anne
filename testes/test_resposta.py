import re

from conftest import pedido

from src.agente.decisao import Agente
from src.agente.llm import campos_validos


def test_regra_4_nunca_mostra_conta_completa_nem_codigo_de_barras(
    pagamentos, cadastro_xlsx
):
    ag = Agente(pagamentos, cadastro_xlsx)
    d1 = ag.decidir(
        pedido("Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00).")
    )
    assert "conta final 7251" in d1["resposta_rascunho"]
    assert (
        "14725" not in d1["resposta_rascunho"] and "0597" not in d1["resposta_rascunho"]
    )
    d2 = ag.decidir(
        pedido(
            "Preciso do comprovante da Cais Comércio ME (8.200,00).",
            quem="bia@x.example",
        )
    )
    assert d2["acao"] == "enviar"
    assert (
        not re.search(r"\d{10,}", d2["resposta_rascunho"])
        and "boleto" in d2["resposta_rascunho"]
    )


def test_resposta_tem_ate_5_linhas_e_cita_fornecedor_data_valor(
    pagamentos, cadastro_xlsx
):
    d = Agente(pagamentos, cadastro_xlsx).decidir(
        pedido("Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00).")
    )
    r = d["resposta_rascunho"]
    assert len(r.splitlines()) <= 5
    assert "Vanguarda Tecnologia Ltda" in r and "10/03/2026" in r and "R$ 1.500,00" in r


def test_escalar_nao_vaza_dados_do_pagamento(pagamentos, cadastro_xlsx):
    d = Agente(pagamentos, cadastro_xlsx).decidir(
        pedido(
            "Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00).",
            quem="bia@x.example",
        )
    )
    assert d["acao"] == "escalar"
    assert "Financeiro vai analisar o pedido e retornar" in d["resposta_rascunho"]
    assert (
        "1.500" not in d["resposta_rascunho"] and "PAG-" not in d["resposta_rascunho"]
    )


def test_validacao_da_saida_do_llm():
    assert campos_validos(
        {"fornecedor": "X Ltda", "data": "2026-02-30", "valor": -5}
    ) == {"fornecedor_txt": "X Ltda"}
    assert campos_validos({"valor_aprox_mil": 8.2, "mes": 13}) == {"valor_aprox": 8.2}
