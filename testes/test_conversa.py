"""A Selma lembra do que a pessoa já disse na mesma conversa."""

from conftest import llm_que_responde

from src.agente.conversa import Conversa
from src.agente.decisao import Agente, juntar_com_memoria

ANA = {"canal": "csv", "email": "ana@x.example"}


def test_segunda_mensagem_completa_a_primeira(pagamentos, cadastro_xlsx):
    conversa = Conversa(Agente(pagamentos, cadastro_xlsx), **ANA)
    primeira = conversa.enviar(
        "Preciso do comprovante da Vanguarda Tecnologia Ltda de março.", quando="2026-11-10"
    )
    assert primeira["acao"] == "pedir_informacao"  # há 2 pagamentos em março
    segunda = conversa.enviar("Foi o de 1.500,00.", quando="2026-11-10")
    assert segunda["acao"] == "enviar" and segunda["protocolo"] == "PAG-2026-000001"


def test_sem_conversa_a_mesma_mensagem_nao_basta(pagamentos, cadastro_xlsx):
    conversa = Conversa(Agente(pagamentos, cadastro_xlsx), **ANA)
    sozinha = conversa.enviar("Foi o de 1.500,00.", quando="2026-11-10")
    assert sozinha["acao"] == "pedir_informacao" and sozinha["motivo"] == "sem_identificacao"


def test_depois_de_concluir_a_proxima_mensagem_e_pedido_novo(pagamentos, cadastro_xlsx):
    conversa = Conversa(Agente(pagamentos, cadastro_xlsx), **ANA)
    assert (
        conversa.enviar("Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00).")["acao"] == "enviar"
    )
    assert conversa.campos_em_aberto is None
    assert conversa.enviar("E o de 2.500,00?")["motivo"] == "sem_identificacao"


def test_data_nova_substitui_o_mes():
    antes = {
        "folha": False,
        "fornecedor_txt": "X",
        "mes": 3,
        "data": None,
        "valor": None,
        "valor_aprox": 8.2,
        "relativa": None,
    }
    agora = {
        "folha": False,
        "fornecedor_txt": None,
        "mes": None,
        "data": "2026-03-10",
        "valor": 1500.0,
        "valor_aprox": None,
        "relativa": None,
    }
    juntos = juntar_com_memoria(agora, antes)
    assert juntos["fornecedor_txt"] == "X" and juntos["data"] == "2026-03-10" and juntos["mes"] is None
    assert juntos["valor"] == 1500.0 and juntos["valor_aprox"] is None


def test_llm_recebe_o_historico_da_conversa(pagamentos, cadastro_xlsx):
    # duas mensagens que as regras não entendem: o LLM é chamado nas duas
    llm = llm_que_responde(
        {"fornecedor": "Vanguarda Tecnologia Ltda", "mes": 3},
        {"fornecedor": "Vanguarda Tecnologia Ltda", "valor": 2500.0},
    )
    conversa = Conversa(Agente(pagamentos, cadastro_xlsx, llm=llm), **ANA)
    primeira = conversa.enviar(
        "oi, me arruma aquele comprovante da vanguarda tecnologia ltda de março", quando="2026-11-10"
    )
    assert primeira["acao"] == "pedir_informacao" and llm.chamadas == 1
    segunda = conversa.enviar("era uns dois mil e quinhentos", quando="2026-11-10")
    assert llm.chamadas == 2
    # na segunda chamada o modelo viu a primeira mensagem da pessoa
    vistas_na_segunda = str(llm.vistas[1])
    assert "vanguarda tecnologia ltda de março" in vistas_na_segunda
    assert segunda["acao"] == "enviar" and segunda["protocolo"] == "PAG-2026-000002" and segunda["revisar"]


def test_llm_fora_do_ar_nao_derruba_o_agente(pagamentos, cadastro_xlsx):
    from pydantic_ai.models.function import FunctionModel

    from src.agente.llm import ExtratorLLM

    def quebrado(mensagens, info):
        raise ConnectionError("sem rede")

    agente = Agente(pagamentos, cadastro_xlsx, llm=ExtratorLLM(FunctionModel(quebrado), nome="quebrado"))
    decisao = Conversa(agente, **ANA).enviar("me manda aquilo lá")
    assert decisao["extracao"] == "regras" and decisao["acao"] == "pedir_informacao"


def test_conversa_guardada_e_restaurada_continua_de_onde_parou(pagamentos, cadastro_xlsx):
    """A conversa sobrevive entre dois processos: o estado vira JSON e volta (doc de persistence do Pydantic AI)."""
    import json

    agente = Agente(pagamentos, cadastro_xlsx)
    conversa = Conversa(agente, **ANA)
    conversa.enviar("Preciso do comprovante da Vanguarda Tecnologia Ltda de 2026-03-10?", quando="2026-11-10")
    assert conversa.campos_em_aberto is None  # um pagamento só nesse dia: já enviou
    conversa.enviar("Preciso do comprovante da Vanguarda Tecnologia Ltda de março.", quando="2026-11-10")
    guardado = json.dumps(conversa.estado())  # o que iria para um arquivo ou banco

    retomada = Conversa.restaurar(agente, json.loads(guardado))
    assert retomada.campos_em_aberto == conversa.campos_em_aberto
    decisao = retomada.enviar("o de 1.500,00", quando="2026-11-10")
    assert decisao["id_pedido"] == "CONVERSA-3" and decisao["protocolo"] == "PAG-2026-000001"


def test_historico_do_llm_sobrevive_a_persistencia(pagamentos, cadastro_xlsx):
    import json

    llm = llm_que_responde(
        {"fornecedor": "Vanguarda Tecnologia Ltda", "mes": 3},
        {"fornecedor": "Vanguarda Tecnologia Ltda", "valor": 2500.0},
    )
    agente = Agente(pagamentos, cadastro_xlsx, llm=llm)
    conversa = Conversa(agente, **ANA)
    conversa.enviar(
        "oi, me arruma aquele comprovante da vanguarda tecnologia ltda de março", quando="2026-11-10"
    )
    retomada = Conversa.restaurar(agente, json.loads(json.dumps(conversa.estado())))
    assert retomada.historico_llm == conversa.historico_llm
    segunda = retomada.enviar("era uns dois mil e quinhentos", quando="2026-11-10")
    assert "vanguarda tecnologia ltda de março" in str(llm.vistas[1])
    assert segunda["protocolo"] == "PAG-2026-000002"


def test_conversa_sem_assunto_em_aberto_guarda_nada():
    from src.agente.conversa import campos_de_json, campos_para_json

    assert campos_para_json(None) is None and campos_de_json(None) is None
    assert campos_de_json({"data": None, "mes": 3}) == {"data": None, "mes": 3}
    from datetime import date

    campos = {"data": date(2026, 3, 10), "valor": 1500.0, "folha": False}
    assert campos_para_json(campos)["data"] == "2026-03-10"
    assert campos_de_json(campos_para_json(campos)) == campos
