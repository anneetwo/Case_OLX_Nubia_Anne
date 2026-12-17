from datetime import date

import pytest

from src.agente.conversa import Conversa
from src.agente.decisao import Agente
from src.agente.memoria import MemoriaSQLite, chave_conversa
from src.agente.tipos import campos_vazios


def test_retoma_apos_reinicio_e_limpa_apos_conclusao(
    pagamentos, cadastro_xlsx, tmp_path
):
    caminho = tmp_path / "memoria.sqlite3"
    opcoes = {"canal": "csv", "email": "ana@x.example", "sessao": "ticket-1"}
    primeira = Conversa(
        Agente(pagamentos, cadastro_xlsx), memoria=MemoriaSQLite(caminho), **opcoes
    )
    assert (
        primeira.enviar(
            "Preciso do comprovante da Vanguarda Tecnologia Ltda de março.",
            quando="2026-11-10",
        )["acao"]
        == "pedir_informacao"
    )
    retomada = Conversa(
        Agente(pagamentos, cadastro_xlsx), memoria=MemoriaSQLite(caminho), **opcoes
    )
    decisao = retomada.enviar("Foi o de 1.500,00.", quando="2026-11-10")
    assert decisao["acao"] == "enviar"
    assert decisao["protocolo"] == "PAG-2026-000001"
    assert retomada.memoria.carregar(retomada.chave) == (None, False)


def test_sessoes_e_identidades_isoladas(tmp_path):
    memoria = MemoriaSQLite(tmp_path / "memoria.sqlite3")
    campos = campos_vazios()
    campos["data"] = date(2026, 3, 10)
    chave = chave_conversa("csv", "ana@x.example", "ticket-1")
    memoria.salvar(chave, campos, True)
    assert memoria.carregar(chave) == (campos, True)
    assert memoria.carregar(chave_conversa("csv", "bia@x.example", "ticket-1")) == (
        None,
        False,
    )
    assert memoria.carregar(chave_conversa("csv", "ana@x.example", "ticket-2")) == (
        None,
        False,
    )
    assert memoria.carregar(chave_conversa("slack", "ana@x.example", "ticket-1")) == (
        None,
        False,
    )
    campos["valor"] = 1500
    memoria.salvar(chave, campos, False)
    assert memoria.carregar(chave) == (campos, False)


@pytest.mark.parametrize("identidade,sessao", [("", "a"), ("ana", "")])
def test_nao_aceita_memoria_sem_identidade_ou_sessao(identidade, sessao):
    with pytest.raises(ValueError):
        chave_conversa("csv", identidade, sessao)
