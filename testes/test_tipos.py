"""A decisão e os campos seguem o formato declarado em src/agente/tipos.py."""

from conftest import pedido

from src.agente.decisao import Agente
from src.agente.extracao import extrair
from src.agente.tipos import Campos, Decisao


def test_extracao_devolve_exatamente_as_chaves_de_campos():
    campos = extrair(
        "comprovante da Vanguarda Tecnologia Ltda de março, 1.500,00",
        pedido("")["data_pedido"],
    )
    assert set(campos) == set(Campos.__annotations__)


def test_decisao_so_usa_chaves_declaradas(pagamentos, cadastro_xlsx):
    agente = Agente(pagamentos, cadastro_xlsx)
    textos = [
        "Preciso do comprovante da Vanguarda Tecnologia Ltda (1.500,00).",  # enviar
        "Preciso do comprovante da Vanguarda Tecnologia Ltda de março.",  # pedir_informacao
        "Preciso do comprovante da Oásis Comércio de abril.",
    ]  # escalar
    for texto in textos:
        decisao = agente.decidir(pedido(texto))
        assert set(decisao) <= set(Decisao.__annotations__), set(decisao) - set(
            Decisao.__annotations__
        )
