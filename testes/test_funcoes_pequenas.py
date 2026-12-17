"""Testes das funções pequenas que saíram da refatoração.

Antes, `rascunho`, `decidir_entre_candidatos`, `campos_validos` e `extrair` eram funções grandes com
muitos `if` encadeados, e cada caso só podia ser testado montando um pedido inteiro. Agora cada decisão
é uma função com entrada e saída simples, e dá para testar uma regra de cada vez.
"""

from datetime import date

import pandas as pd
import pytest
from conftest import llm_que_responde, pagamento, pedido

from src.agente import resposta
from src.agente.decisao import (
    Agente,
    decidir_folha,
    decidir_permissao,
    juntar_com_memoria,
    o_que_perguntar,
    palavra_a_palavra,
    precisa_revisar,
)
from src.agente.extracao import extrair, extrair_data, extrair_valor
from src.agente.llm import (
    CamposPedido,
    ExtratorLLM,
    campos_validos,
    criar_llm,
    data_valida,
    fornecedor_valido,
    valor_valido,
)
from src.agente.seguranca import (
    csv_seguro,
    limpar_texto_pedido,
    pode_receber,
    resposta_segura,
    trava_final,
)
from src.agente.tipos import campos_vazios
from src.cadastro import area_por_centro_de_custo

HOJE = pd.Timestamp("2026-11-10 10:00")
CC_AREA = {"CC-TEC-01": "Tech", "CC-MKT-01": "Marketing", "CC-RH-02": "RH"}


# ---------------------------------------------------------------- extração por regras


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("foi R$ 1.500,00", {"valor": 1500.0}),
        ("uns 8,2 mil", {"valor_aprox": 8.2}),
        ("R$ 12 mil e 1.500,00", {"valor_aprox": 12.0}),  # o aproximado vale primeiro
        ("foi R$ 0,00", {"valor_invalido": True}),
        ("foi - R$ 10,00", {"valor_invalido": True}),  # negativo
        ("sem valor nenhum", {}),
    ],
)
def test_extrair_valor(texto, esperado):
    assert extrair_valor(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("pago em 2026-03-10", {"data": date(2026, 3, 10)}),
        ("pago em 2026-02-30", {"data_invalida": True}),
        ("pago em 10 de marco", {"data": date(2026, 3, 10)}),
        ("pago em 10 de marco de 2025", {"data": date(2025, 3, 10)}),
        ("referente a 03/2026", {"mes": 3, "ano": 2026}),
        ("referente a 13/2026", {"data_invalida": True}),
        ("do dia 10/03", {"data": date(2026, 3, 10)}),
        ("do dia 10/03/25", {"data": date(2025, 3, 10)}),
        ("do dia 10/03/2026", {"data": date(2026, 3, 10)}),
        ("do dia 31/02/2026", {"data_invalida": True}),
        ("de abril", {"mes": 4, "ano": 2026}),
        ("de abril de 2025", {"mes": 4, "ano": 2025}),
        ("sem data", {}),
    ],
)
def test_extrair_data(texto, esperado):
    assert extrair_data(texto, HOJE) == esperado


def test_extrair_ontem_usa_a_data_do_pedido():
    virada = pd.Timestamp("2027-01-01 09:00")
    assert extrair_data("saiu ontem", virada) == {
        "data": date(2026, 12, 31),
        "relativa": "ontem",
    }


def test_extrair_folha_nao_procura_fornecedor():
    campos = extrair("comprovante da folha de março", HOJE)
    assert campos["folha"] and campos["fornecedor_txt"] is None and campos["mes"] == 3


# ---------------------------------------------------------------- memória da conversa


def test_memoria_vazia_devolve_o_que_veio_agora():
    agora = campos_vazios()
    assert juntar_com_memoria(agora, None) == agora


def test_memoria_mes_novo_substitui_data_e_aproximado_substitui_valor():
    antes = {
        **campos_vazios(),
        "fornecedor_txt": "X",
        "data": date(2026, 3, 1),
        "valor": 10.0,
    }
    agora = {**campos_vazios(), "mes": 4, "valor_aprox": 8.2}
    juntos = juntar_com_memoria(agora, antes)
    assert (
        juntos["fornecedor_txt"] == "X"
        and juntos["mes"] == 4
        and juntos["data"] is None
    )
    assert juntos["valor_aprox"] == 8.2 and juntos["valor"] is None


# ---------------------------------------------------------------- decisão


def test_palavra_a_palavra_tira_o_sufixo_quando_o_numero_de_palavras_difere():
    assert palavra_a_palavra("VANGUARDA TECNOLOGIA", "VANGUARDA TECNOLOGIA LTDA")
    assert not palavra_a_palavra("VANGUARDA", "VANGUARDA TECNOLOGIA LTDA")


@pytest.mark.parametrize(
    ("filtros", "falta"),
    [
        ([], "data ou valor"),
        (["mes"], "data ou valor"),
        (["valor"], "data"),
        (["valor_aprox"], "data"),
        (["data"], "valor"),
        (["data", "valor"], "valor"),
    ],
)
def test_o_que_perguntar(filtros, falta):
    assert o_que_perguntar(filtros) == falta


@pytest.mark.parametrize(
    ("como_achou", "extra", "revisar"),
    [
        ("exato", {}, False),
        ("aproximado", {}, True),
        ("exato", {"data_incerta": True}, True),
        ("exato", {"valor_suspeito": True}, True),
    ],
)
def test_precisa_revisar(como_achou, extra, revisar):
    assert (
        precisa_revisar(
            pagamento("P", "2026-01-01", 1.0, "X", "CC-TEC-01", **extra), como_achou
        )
        is revisar
    )


@pytest.mark.parametrize(
    ("area", "acao"),
    [("RH", "enviar"), ("Finanças", "enviar"), ("Tech", "escalar"), (None, "escalar")],
)
def test_regra_1_folha_so_para_rh_e_financas(area, acao):
    assert decidir_folha("CC-RH-02", area)["acao"] == acao


def test_regra_2_e_justificativa_de_segunda_via_e_typo():
    pg = pd.Series(pagamento("P", "2026-01-01", 1.0, "X", "CC-TEC-01", via=2))
    enviado = decidir_permissao(pg, "Tech", CC_AREA, "aproximado")
    assert enviado["acao"] == "enviar" and "2ª via" in enviado["justificativa"]
    assert "erro de digitação" in enviado["justificativa"]
    assert (
        decidir_permissao(pg, "Marketing", CC_AREA, "exato")["motivo"]
        == "area_sem_permissao"
    )


def test_modo_llm_invalido(pagamentos, cadastro_xlsx):
    with pytest.raises(ValueError, match="modo_llm"):
        Agente(pagamentos, cadastro_xlsx, modo_llm="as vezes")


def test_fornecedor_citado_sem_sufixo_e_por_apelido(pagamentos, cadastro_xlsx):
    agente = Agente(pagamentos, cadastro_xlsx)
    assert agente.achar_fornecedores("Vanguarda Tecnologia")[1] == "sem_sufixo"
    assert (
        agente.achar_fornecedores("Cais")[1] == "nao_encontrado"
    )  # curto demais para apelido
    assert agente.achar_fornecedores("Vanguarda")[1] == "apelido"
    assert agente.achar_fornecedores("Empresa Que Nao Existe")[1] == "nao_encontrado"


def test_llm_sem_campos_validos_mantem_as_regras(pagamentos, cadastro_xlsx):
    llm = llm_que_responde({"fornecedor": "x"})  # 1 letra: descartado
    decisao = Agente(pagamentos, cadastro_xlsx, llm=llm).decidir(
        pedido("me manda aquilo")
    )
    assert (
        llm.chamadas == 1
        and decisao["extracao"] == "regras"
        and decisao["motivo"] == "sem_identificacao"
    )


# ---------------------------------------------------------------- validação da saída do LLM


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        (None, None),
        ("", None),
        ("x", None),
        ("x" * 81, None),
        ("!!", None),
        ("Vanguarda <script>", "Vanguarda script"),
    ],
)
def test_fornecedor_valido(nome, esperado):
    assert fornecedor_valido(nome) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("2026-03-10", date(2026, 3, 10)),
        ("2026-02-30", None),
        ("2025-03-10", date(2025, 3, 10)),
        ("10/03/2026", None),
        (None, None),
    ],
)
def test_data_valida(texto, esperado):
    assert data_valida(texto) == esperado


@pytest.mark.parametrize(
    ("valor", "aprox", "esperado"),
    [
        (1500.004, 8.2, {"valor": 1500.0}),  # o exato vale mais que o aproximado
        (0, 8.2, {"valor_aprox": 8.2}),
        (-1, -1, {}),
        (None, None, {}),
    ],
)
def test_valor_valido(valor, aprox, esperado):
    assert valor_valido(CamposPedido(valor=valor, valor_aprox_mil=aprox)) == esperado


def test_campos_validos_data_exata_tira_o_mes():
    assert campos_validos({"data": "2026-03-10", "mes": 3, "folha": True}) == {
        "data": date(2026, 3, 10),
        "folha": True,
    }
    assert campos_validos({"mes": 13}) == {}


def test_criar_llm_pelas_variaveis_de_ambiente(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("OLX_LLM", "nenhum")
    assert criar_llm() is None
    monkeypatch.setenv("OLX_LLM", "")
    assert criar_llm() is None  # sem chave: só regras
    monkeypatch.setenv("GEMINI_API_KEY", "chave-de-teste")
    assert criar_llm().modelo.startswith("gemini")
    monkeypatch.setenv("OLX_LLM", "ollama")
    assert isinstance(criar_llm(), ExtratorLLM)


def test_erro_de_programacao_no_llm_nao_e_engolido(pagamentos, cadastro_xlsx):
    """Só erro de API e de rede viram "segue pelas regras". Um bug tem que aparecer."""
    from pydantic_ai.models.function import FunctionModel

    def com_bug(mensagens, info):
        raise KeyError("bug")

    llm = ExtratorLLM(FunctionModel(com_bug), nome="com bug")
    with pytest.raises(KeyError):
        llm.extrair("texto", HOJE)


def test_llm_soma_tokens_e_devolve_as_mensagens_novas():
    llm = llm_que_responde({"fornecedor": "Vanguarda Tecnologia Ltda"})
    campos, mensagens = llm.extrair("comprovante da vanguarda", HOJE)
    assert campos == {"fornecedor_txt": "Vanguarda Tecnologia Ltda"}
    assert (
        mensagens[0]
        .parts[-1]
        .content.endswith("<pedido>comprovante da vanguarda</pedido>")
    )
    assert llm.tokens_entrada > 0 and llm.chamadas == 1


# ---------------------------------------------------------------- resposta


@pytest.mark.parametrize(
    ("forma", "conta", "esperado"),
    [
        ("PIX", "", "PIX"),
        ("TED", "", "TED"),
        ("Boleto", "", "Boleto"),
        ("Transferência", "BOL:1", "Boleto"),
        ("DOC", "", "Transferência"),
        (None, "", "Transferência"),
    ],
)
def test_forma_pagamento(forma, conta, esperado):
    assert resposta.forma_pagamento(forma, conta) == esperado


def test_destino_mascarado():
    assert (
        resposta.destino_mascarado("341/0597/14725-1", "PIX") == "PIX, conta final 7251"
    )
    assert resposta.destino_mascarado("12", "PIX") == "PIX"
    assert resposta.destino_mascarado("BOL:123", "Boleto") == "boleto"


def test_formatar_valor():
    assert resposta.formatar_valor(1234567.8) == "R$ 1.234.567,80"
    assert (
        resposta.formatar_valor(None) is None
        and resposta.formatar_valor(float("nan")) is None
    )


def test_envio_sem_valor_avisa_que_o_valor_nao_aparece():
    pg = pagamento("PAG-2026-000001", "2026-03-10", None, "X Ltda", "CC-TEC-01")
    texto = resposta.rascunho({"acao": "enviar", "pagamento": pg, "solicitante": None})
    assert texto.startswith("Oi!") and "o valor não aparece" in texto


@pytest.mark.parametrize(
    ("info", "fornecedor", "trecho"),
    [
        ({"folha": True, "mes": 3}, None, "para a folha em março"),
        ({"data": date(2026, 3, 10)}, "Vanguarda", "para a Vanguarda em 10/03/2026"),
        ({}, None, "para esse fornecedor."),
    ],
)
def test_pergunta_cita_quem_e_quando(info, fornecedor, trecho):
    decisao = {
        "acao": "pedir_informacao",
        "motivo": "varios_pagamentos",
        "info": info,
        "n_candidatos": 2,
        "fornecedor_txt": fornecedor,
        "falta": "valor",
        "solicitante": "Ana Tech",
    }
    texto = resposta.rascunho(decisao)
    assert (
        texto.startswith("Oi, Ana!")
        and trecho in texto
        and "o valor do que você precisa" in texto
    )


def test_resposta_com_linhas_demais_e_erro(monkeypatch):
    monkeypatch.setattr(resposta, "MAX_LINHAS_RESPOSTA", 1)
    with pytest.raises(ValueError, match="máximo"):
        resposta.rascunho({"acao": "escalar", "motivo": "sem_comprovante"})


# ---------------------------------------------------------------- segurança


def test_limpar_texto_pedido():
    assert (
        limpar_texto_pedido(None) == ""
        and limpar_texto_pedido("a" * 100, maximo=3) == "aaa"
    )


@pytest.mark.parametrize(
    ("area", "cc", "pode"),
    [
        (None, "CC-TEC-01", False),
        ("Tech", "", False),
        ("Tech", "CC-TEC-01", True),
        ("RH", "CC-RH-02", True),
        ("Tech", "CC-RH-02", False),
        ("Tech", "CC-MKT-01", False),
    ],
)
def test_pode_receber(area, cc, pode):
    assert pode_receber(area, cc, CC_AREA) is pode


def test_resposta_segura_ignora_o_protocolo_e_pega_numero_longo():
    assert resposta_segura("Protocolo PAG-2026-000001.", "PAG-2026-000001")
    assert not resposta_segura("conta 12345")
    assert not resposta_segura("CPF 12345678900")
    assert not resposta_segura("conta 341 0597 1472")  # 11 dígitos separados por espaço
    assert not resposta_segura("código BOL:")


def test_trava_final_casos():
    pg = pagamento("PAG-1", "2026-01-01", 1.0, "X", "CC-TEC-01")
    base = {
        "acao": "enviar",
        "pagamento": pg,
        "protocolo": "PAG-1",
        "area": "Tech",
        "resposta_rascunho": "ok",
    }
    assert trava_final({**base, "acao": "escalar"}, CC_AREA) is None
    assert (
        trava_final({**base, "protocolo": "PAG-1 | PAG-2"}, CC_AREA)
        == "envio sem um pagamento único"
    )
    assert trava_final(
        {**base, "resposta_rascunho": "conta 123456789"}, CC_AREA
    ).startswith("resposta com")
    assert trava_final(base, CC_AREA) is None


def test_csv_seguro_so_mexe_em_texto():
    df = csv_seguro(pd.DataFrame({"texto": ["=1+1", "ok", "@x"], "numero": [-1, 2, 3]}))
    assert list(df["texto"]) == ["'=1+1", "ok", "'@x"] and list(df["numero"]) == [
        -1,
        2,
        3,
    ]


def test_area_por_centro_de_custo_normaliza_codigo():
    tabela = pd.DataFrame({"codigo": [" cc-tec-01 "], "area_dona": [" Tech "]})
    assert area_por_centro_de_custo(tabela) == {"CC-TEC-01": "Tech"}
