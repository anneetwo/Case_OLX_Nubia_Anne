from src.tratamento.normalizacao import (mask_conta, norm_cnpj, norm_protocolo, parse_data, parse_valor,
                                         parse_via, valor_com_sinal)


def test_valor_formatos_br_e_us():
    assert parse_valor("R$ 1.234,56") == 1234.56
    assert parse_valor("1,234.56") == 1234.56
    assert parse_valor("4622,27") == 4622.27
    assert parse_valor(5941.69) == 5941.69


def test_valor_zero_negativo_e_lixo_viram_nulo():
    assert parse_valor("0,00") is None
    assert parse_valor("-4.464,02") is None
    assert parse_valor("valor") is None
    assert valor_com_sinal("R$ -3.068,48") == -3068.48


def test_datas_em_varios_formatos():
    assert parse_data("2026-01-07") == "2026-01-07"
    assert parse_data("20/07/26") == "2026-07-20"
    assert parse_data("07-jan-2026") == "2026-01-07"
    assert parse_data("09-set-2026") == "2026-09-09"
    assert parse_data(46054) == "2026-02-01"           # serial do Excel


def test_datas_impossiveis_viram_nulo():
    assert parse_data("24/13/2026") is None
    assert parse_data("30/02/26") is None
    assert parse_data("09-xxx-2026") is None


def test_protocolo_cnpj_via():
    assert norm_protocolo("PAG2026139293") == "PAG-2026-139293"
    assert norm_protocolo(" pag-2026-000001 ") == "PAG-2026-000001"
    assert norm_cnpj("99.300.655/0001-00") == "99300655000100"
    assert parse_via("2ª via") == 2 and parse_via("1") == 1 and parse_via(None) == 1


def test_mascara_conta_regra_4():
    assert mask_conta("341/0597/14725-1") == "conta final 7251"
    assert "omitido" in mask_conta("BOL:27321216251602049680340661525918481134145421638")
