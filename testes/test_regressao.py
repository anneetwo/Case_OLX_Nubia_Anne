"""Cenários não usados para ajustar as regras da base do case."""

from datetime import date

import pandas as pd
import pytest
from conftest import llm_que_responde, pagamento, pedido

from src.agente.avaliacao import avaliar
from src.agente.conversa import Conversa
from src.agente.decisao import Agente, juntar_com_memoria
from src.agente.extracao import extrair
from src.agente.tipos import campos_vazios


@pytest.mark.parametrize(
    "texto,esperado",
    [
        ("Pagamento de 10 de março", date(2027, 3, 10)),
        ("Pagamento de 10 de março de 2025", date(2025, 3, 10)),
        ("Pagamento de 10/03/2025", date(2025, 3, 10)),
    ],
)
def test_ano_da_data(texto, esperado):
    assert extrair(texto, pd.Timestamp("2027-04-01"))["data"] == esperado


def test_mes_filtra_ano(pagamentos, cadastro_xlsx):
    outro = pagamento(
        "PAG-2027-000001", "2027-03-10", 1500, "Vanguarda Tecnologia Ltda", "CC-TEC-01"
    )
    base = pd.concat([pagamentos, pd.DataFrame([outro])], ignore_index=True)
    agente = Agente(base, cadastro_xlsx)
    out = agente.decidir(
        pedido(
            "Comprovante da Vanguarda Tecnologia Ltda de 03/2027?", data="2027-04-01"
        )
    )
    assert out["protocolo"] == "PAG-2027-000001"
    assert out["acao"] == "enviar"


@pytest.mark.parametrize("texto", ["31/02/2026", "13/2026", "R$ 0,00", "R$ -1.500,00"])
def test_campo_invalido_nao_vira_envio(pagamentos, cadastro_xlsx, texto):
    out = Agente(pagamentos, cadastro_xlsx).decidir(
        pedido(f"Comprovante da Cais Comércio ME ({texto})", quem="bia@x.example")
    )
    assert out["acao"] == "pedir_informacao"
    assert not out["envio_automatico_permitido"]


@pytest.mark.parametrize(
    "origem", ["frequencia", "cadastro_aproximado", "desconhecido"]
)
def test_cc_inferido_nao_autoriza(pagamentos, cadastro_xlsx, origem):
    pagamentos["cc_origem"] = origem
    out = Agente(pagamentos, cadastro_xlsx).decidir(
        pedido("Comprovante da Vanguarda Tecnologia Ltda (1.500,00).")
    )
    assert out["acao"] == "escalar"
    assert not out["envio_automatico_permitido"]


def test_revisao_da_primeira_mensagem_permanece(pagamentos, cadastro_xlsx):
    llm = llm_que_responde({"fornecedor": "Vanguarda Tecnologia Ltda", "mes": 3})
    conversa = Conversa(
        Agente(pagamentos, cadastro_xlsx, llm=llm), canal="csv", email="ana@x.example"
    )
    primeira = conversa.enviar("me arruma o recibo da vanguarda", quando="2026-11-10")
    assert primeira["revisar"]
    conversa.agente.llm = None
    segunda = conversa.enviar("Foi o de 1.500,00.", quando="2026-11-10")
    assert segunda["acao"] == "enviar"
    assert segunda["revisar"] and not segunda["envio_automatico_permitido"]
    assert conversa.historico_llm == []


def test_troca_de_assunto_descarta_campos_antigos():
    anterior = campos_vazios()
    anterior.update({"folha": True, "valor": 1500.0, "mes": 3, "ano": 2026})
    novo = campos_vazios()
    novo["fornecedor_txt"] = "Outro fornecedor"
    assert juntar_com_memoria(novo, anterior) == novo


def test_avaliacao_nao_ignora_pedidos_ausentes():
    gabarito = pd.DataFrame(
        {"id_pedido": ["1", "2"], "acao": ["enviar", "escalar"], "protocolo": ["A", ""]}
    )
    with pytest.raises(ValueError, match="sem decisão"):
        avaliar(gabarito.iloc[:1], gabarito)


def test_avaliacao_rejeita_ids_duplicados():
    gabarito = pd.DataFrame(
        {"id_pedido": ["1"], "acao": ["enviar"], "protocolo": ["A"]}
    )
    with pytest.raises(ValueError, match="duplicados"):
        avaliar(pd.concat([gabarito, gabarito]), gabarito)


def test_solicitante_desconhecido_nao_chama_modelo(pagamentos, cadastro_xlsx):
    llm = llm_que_responde({"fornecedor": "Vanguarda Tecnologia Ltda", "valor": 1500.0})
    out = Agente(pagamentos, cadastro_xlsx, llm=llm).decidir(
        pedido("me arruma aquele recibo", quem="intruso@x.example")
    )
    assert out["acao"] == "escalar"
    assert llm.chamadas == 0


def test_modelo_com_data_invalida_nao_envia(pagamentos, cadastro_xlsx):
    llm = llm_que_responde(
        {
            "fornecedor": "Vanguarda Tecnologia Ltda",
            "valor": 1500.0,
            "data": "2026-02-31",
        }
    )
    out = Agente(pagamentos, cadastro_xlsx, llm=llm).decidir(
        pedido("me arruma aquele recibo")
    )
    assert out["acao"] == "pedir_informacao"
    assert not out["envio_automatico_permitido"]


def test_trava_confere_protocolo_do_pagamento(pagamentos):
    from src.agente.seguranca import trava_final

    out = {
        "acao": "enviar",
        "area": "Tech",
        "pagamento": pagamentos.iloc[0],
        "protocolo": "PAG-2026-999999",
        "resposta_rascunho": "Oi!",
    }
    assert (
        trava_final(out, {"CC-TEC-01": "Tech"})
        == "protocolo divergente do pagamento selecionado"
    )
