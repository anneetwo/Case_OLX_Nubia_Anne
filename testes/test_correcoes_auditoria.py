"""Correções dos achados da auditoria técnica (CPF formatado, histórico do LLM, ramos da trava
final que nunca rodavam e falhas funcionais de baixa gravidade). Um teste por achado."""

import pandas as pd
import pytest
from conftest import llm_que_responde, pagamento, pedido

from src.agente.conversa import Conversa
from src.agente.decisao import Agente
from src.agente.extracao import extrair
from src.agente.parametros import MAX_TURNOS_LLM
from src.agente.resposta import destino_mascarado, forma_pagamento
from src.agente.seguranca import preparar_para_llm, resposta_segura, trava_final

HOJE = pd.Timestamp("2026-11-10 10:00")
CC_AREA = {"CC-TEC-01": "Tech", "CC-MKT-01": "Marketing", "CC-RH-02": "RH"}


# ---------------------------------------------------------------- CPF e CNPJ formatados


@pytest.mark.parametrize(
    "texto",
    [
        "Pagamento a Joao Silva, CPF 123.456.789-09.",
        "Joao Silva 123.456.789",
        "CNPJ 12.345.678/0001-90",
        "CNPJ 12.345.678/0001",
    ],
)
def test_resposta_segura_barra_cpf_e_cnpj_formatados(texto):
    assert not resposta_segura(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "Foi em 10/03/2026, no valor de R$ 1.292.830,71.",
        "No valor de R$ 123.456.789,00.",
        "No valor de R$ 1.500,00 (PIX, conta final 7251).",
    ],
)
def test_resposta_segura_nao_confunde_valor_com_cpf(texto):
    assert resposta_segura(texto)


def test_llm_nao_recebe_cpf_sem_digito_mas_recebe_valor():
    t = preparar_para_llm("meu CPF 123.456.789, pagamento de 1.234.567 da X")
    assert "123.456.789" not in t and "1.234.567" in t


def test_envio_com_cpf_no_nome_do_favorecido_e_bloqueado(cadastro_xlsx):
    # MEI costuma ter o CPF na razão social, e o nome vem da base para a resposta.
    nome = "Vanguarda Tecnologia 123.456.789-09"
    base = pd.DataFrame(
        [pagamento("PAG-2026-000009", "2026-03-10", 1500.0, nome, "CC-TEC-01")]
    )
    d = Agente(base, cadastro_xlsx).decidir(
        pedido(f"Preciso do comprovante da {nome} (1.500,00).")
    )
    assert d["acao"] == "escalar" and d["motivo"] == "trava_seguranca"
    assert "123.456.789" not in d["resposta_rascunho"]


# ---------------------------------------------------------------- trava final: cada bloqueio


@pytest.fixture
def envio():
    pg = pagamento("PAG-1", "2026-01-01", 1.0, "X", "CC-TEC-01")
    return {
        "acao": "enviar",
        "pagamento": pg,
        "protocolo": "PAG-1",
        "arquivo": "PAG-1.xml",
        "area": "Tech",
        "resposta_rascunho": "Segue o comprovante.",
    }


def test_trava_libera_envio_correto(envio):
    assert trava_final(envio, CC_AREA) is None


@pytest.mark.parametrize(
    "mudanca",
    [{"pagamento": None}, {"protocolo": ""}, {"protocolo": "PAG-1 | PAG-2"}],
)
def test_trava_bloqueia_envio_sem_pagamento_unico(envio, mudanca):
    assert trava_final({**envio, **mudanca}, CC_AREA) == "envio sem um pagamento único"


@pytest.mark.parametrize(
    "origem", ["frequencia", "cadastro_aproximado", "desconhecido"]
)
def test_trava_bloqueia_cc_sem_evidencia(envio, origem):
    envio["pagamento"] = pagamento(
        "PAG-1", "2026-01-01", 1.0, "X", "CC-TEC-01", cc_origem=origem
    )
    assert trava_final(envio, CC_AREA) == "centro de custo sem evidência suficiente"


def test_trava_bloqueia_arquivo_divergente(envio):
    envio["arquivo"] = "PAG-9.xml"
    assert trava_final(envio, CC_AREA) == "arquivo divergente do pagamento selecionado"


@pytest.mark.parametrize(
    ("area", "bloqueia"), [("Tech", True), ("RH", False), ("Finanças", False)]
)
def test_trava_confere_a_regra_1_da_folha(envio, area, bloqueia):
    envio.update(
        {
            "pagamento": pagamento("PAG-1", "2026-01-01", 1.0, "Folha", "CC-RH-02"),
            "area": area,
        }
    )
    motivo = trava_final(envio, CC_AREA)
    assert (motivo == "solicitante sem permissão para este centro de custo") is bloqueia
    assert (motivo is None) is not bloqueia


@pytest.mark.parametrize(
    "resposta",
    ["Conta 341059714725.", "CPF do favorecido 123.456.789-09.", "Código BOL:1234"],
)
def test_trava_bloqueia_resposta_insegura(envio, resposta):
    envio["resposta_rascunho"] = resposta
    assert trava_final(envio, CC_AREA) == (
        "resposta com número que parece conta ou código de barras"
    )


# ---------------------------------------------------------------- histórico do LLM


def conversa(base, cadastro_xlsx, llm, **opcoes):
    agente = Agente(base, cadastro_xlsx, llm=llm, **opcoes)
    return Conversa(agente, canal="csv", email="ana@x.example")


def test_historico_do_llm_tem_limite_de_turnos(pagamentos, cadastro_xlsx):
    llm = llm_que_responde({"fornecedor": "Vanguarda Tecnologia Ltda"})
    conv = conversa(pagamentos, cadastro_xlsx, llm)
    for _ in range(3 * MAX_TURNOS_LLM):
        d = conv.enviar("me arruma aquele recibo", quando="2026-11-10")
        assert d["acao"] == "pedir_informacao"
    assert len(conv.turnos_llm) == MAX_TURNOS_LLM
    por_turno = len(conv.turnos_llm[0])
    assert len(conv.historico_llm) == MAX_TURNOS_LLM * por_turno
    # a última chamada viu no máximo MAX_TURNOS_LLM turnos anteriores
    assert len(llm.vistas[-1]) <= (MAX_TURNOS_LLM + 1) * por_turno


def test_troca_de_assunto_descarta_o_historico_do_llm(pagamentos, cadastro_xlsx):
    base = pd.concat(
        [
            pagamentos,
            pd.DataFrame(
                [
                    pagamento(
                        "PAG-2026-000005",
                        "2026-05-02",
                        900.0,
                        "Cais Comércio ME",
                        "CC-MKT-01",
                    )
                ]
            ),
        ],
        ignore_index=True,
    )
    llm = llm_que_responde(
        {"fornecedor": "Vanguarda Tecnologia Ltda", "mes": 3},
        {"fornecedor": "Cais Comércio ME"},
        {"fornecedor": "Cais Comércio ME"},
    )
    conv = conversa(base, cadastro_xlsx, llm)
    a = conv.enviar("me arruma o recibo da vanguarda de março", quando="2026-11-10")
    b = conv.enviar("esquece, agora quero o recibo da cais", quando="2026-11-10")
    assert a["acao"] == b["acao"] == "pedir_informacao"
    assert len(conv.turnos_llm) == 1  # só o turno do assunto novo
    conv.enviar("qualquer um dos dois", quando="2026-11-10")
    assert "vanguarda" not in str(llm.vistas[2]).lower()


def test_modelo_nao_ve_assunto_antigo_quando_as_regras_ja_mostram_a_troca(
    pagamentos, cadastro_xlsx
):
    llm = llm_que_responde(
        {"fornecedor": "Vanguarda Tecnologia Ltda"}, {"fornecedor": "Cais Comércio ME"}
    )
    conv = conversa(pagamentos, cadastro_xlsx, llm, modo_llm="sempre")
    conv.enviar(
        "Preciso do comprovante da Vanguarda Tecnologia Ltda.", quando="2026-11-10"
    )
    conv.enviar("Agora quero o da Cais Comércio ME.", quando="2026-11-10")
    assert "vanguarda" not in str(llm.vistas[1]).lower()


# ---------------------------------------------------------------- baixa gravidade


def test_apelido_de_uma_palavra_nao_libera_envio_automatico(pagamentos, cadastro_xlsx):
    agente = Agente(pagamentos, cadastro_xlsx)
    for nome in ("Tecnologia", "Vanguarda"):
        d = agente.decidir(pedido(f"Preciso do comprovante da {nome} (1.500,00)."))
        assert d["acao"] == "enviar" and d["match_fornecedor"] == "apelido"
        assert d["revisar"] and not d["envio_automatico_permitido"]
    d = agente.decidir(
        pedido("Preciso do comprovante da Vanguarda Tecnologia (1.500,00).")
    )
    assert d["envio_automatico_permitido"]


def test_folha_no_nome_do_fornecedor_nao_e_folha_de_pagamento(
    pagamentos, cadastro_xlsx
):
    base = pd.concat(
        [
            pagamentos,
            pd.DataFrame(
                [
                    pagamento(
                        "PAG-2026-000010",
                        "2026-05-02",
                        300.0,
                        "Papelaria Folha Verde Ltda",
                        "CC-TEC-01",
                    )
                ]
            ),
        ],
        ignore_index=True,
    )
    d = Agente(base, cadastro_xlsx).decidir(
        pedido("Preciso do comprovante da Papelaria Folha Verde Ltda (300,00).")
    )
    assert not d["info"]["folha"] and d["acao"] == "enviar"
    assert extrair("Preciso do comprovante da folha de julho", HOJE)["folha"]


@pytest.mark.parametrize(
    ("texto", "valor"),
    [
        ("de R$ 1.500", 1500.0),
        ("de R$ 1500", 1500.0),
        ("de R$ 1500.00", 1500.0),
        ("de R$ 1.500,00", 1500.0),
        ("de 1.500,00", 1500.0),
    ],
)
def test_valor_sem_centavos_ou_com_ponto_decimal(texto, valor):
    assert (
        extrair(f"comprovante da Vanguarda Tecnologia Ltda {texto}", HOJE)["valor"]
        == valor
    )


def test_numero_sem_rs_nao_vira_valor():
    assert (
        extrair("comprovante da Vanguarda Tecnologia Ltda de 1500", HOJE)["valor"]
        is None
    )


def test_codigo_de_barras_sem_prefixo_nao_aparece():
    cb = "34191790010104351004791020150008291070026000"
    assert forma_pagamento("TED", cb) == "Boleto"
    assert destino_mascarado(cb, forma_pagamento("TED", cb)) == "boleto"
    assert forma_pagamento("TED", "341/0597/14725-1") == "TED"


def test_data_explicita_vale_mais_que_ontem():
    i = extrair("ontem pedi o da Vanguarda Tecnologia Ltda de 10/03/2026", HOJE)
    assert str(i["data"]) == "2026-03-10"
    assert (
        str(extrair("o pagamento de ontem da Vanguarda", HOJE)["data"]) == "2026-11-09"
    )
