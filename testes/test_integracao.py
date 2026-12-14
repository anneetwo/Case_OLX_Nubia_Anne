"""Roda o pipeline inteiro na base real, se ela estiver em dados/base_candidato (leva ~1 min)."""
import os

import pandas as pd
import pytest

from conftest import BASE_REAL

pytestmark = pytest.mark.skipif(not os.path.exists(os.path.join(BASE_REAL, "centros_de_custo.xlsx")),
                                reason="base do case não está em dados/base_candidato")


@pytest.fixture(scope="module")
def resultado():
    from src.agente.avaliacao import avaliar
    from src.agente.decisao import Agente
    from src.agente.pedidos import ler_pedidos
    from src.tratamento.consolidacao import consolidar
    pag, _, qa = consolidar(BASE_REAL)
    ped = ler_pedidos(BASE_REAL)
    gab = pd.read_csv(os.path.join(BASE_REAL, "treino", "respostas_treino.csv"))
    ag = Agente(pag, os.path.join(BASE_REAL, "centros_de_custo.xlsx"))
    dec = pd.DataFrame(ag.processar(ped[ped["id_pedido"].isin(gab["id_pedido"])]))
    return pag, qa, avaliar(dec, gab)


def test_base_consolidada(resultado):
    pag, qa, _ = resultado
    assert len(pag) > 145_000 and pag["protocolo"].is_unique
    assert qa["duplicatas_com_conflito"] == 0


def test_treino(resultado):
    _, _, av = resultado
    assert av["envios_indevidos"] == 0          # o erro mais grave da política
    assert av["acerto_completo"] >= 0.95
