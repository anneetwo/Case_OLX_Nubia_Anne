import math
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from src.tratamento.normalizacao import (
    ano_com_quatro_digitos,
    celula_vazia,
    mask_conta,
    norm_cnpj,
    norm_protocolo,
    parse_data,
    parse_valor,
    parse_via,
    separador_decimal_para_ponto,
    valor_com_sinal,
)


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
    assert parse_data(46054) == "2026-02-01"  # serial do Excel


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


# ---------------------------------------------------------------- bordas de parse_data
# Cada formato tem o seu leitor (`_de_iso`, `_de_dia_mes_ano`, `_de_mes_por_extenso`, `_de_serial_excel`),
# então dá para testar um formato de cada vez, inclusive o que acontece quando ele quase bate.


@pytest.mark.parametrize(
    "vazio", [None, "", "  ", "nan", "NaN", "None", "NaT", float("nan"), np.nan, pd.NaT, True, False]
)
def test_celula_vazia_nao_e_data(vazio):
    assert parse_data(vazio) is None


def test_celula_vazia_nao_confunde_zero_com_vazio():
    assert celula_vazia(None) and celula_vazia(math.nan) and not celula_vazia(0)


def test_data_que_ja_vem_como_data():
    assert parse_data(datetime(2026, 3, 10, 15, 30)) == "2026-03-10"
    assert parse_data(pd.Timestamp("2026-03-10")) == "2026-03-10"


@pytest.mark.parametrize(
    ("serial", "esperado"),
    [
        (46054, "2026-02-01"),
        ("46054", "2026-02-01"),
        ("46054.0", "2026-02-01"),  # o Excel às vezes grava como float
        (43831, "2020-01-01"),  # primeiro dia aceito
        (47848, "2030-12-31"),  # último dia aceito
    ],
)
def test_serial_do_excel(serial, esperado):
    assert parse_data(serial) == esperado


@pytest.mark.parametrize("serial", [43830, 47849, "46054.5", 1234, 123456])
def test_serial_fora_da_faixa_ou_formato_nao_vira_data(serial):
    # 43830 = 31/12/2019 e 47849 = 01/01/2031: fora de 2020-2030 é mais provável ser outro número;
    # meio dia, 4 e 6 dígitos não são serial
    assert parse_data(serial) is None


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("2026-3-5", "2026-03-05"),
        ("2026-03-10T14:00:00", "2026-03-10"),  # só o começo precisa ser data
        ("5/3/2026", "2026-03-05"),
        ("05/03/26", "2026-03-05"),
        ("31/12/99", "2099-12-31"),  # ano de 2 dígitos é sempre 20xx
        ("01/01/00", "2000-01-01"),
        ("29/02/2028", "2028-02-29"),  # ano bissexto
    ],
)
def test_formatos_numericos(texto, esperado):
    assert parse_data(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("10-mar-2026", "2026-03-10"),
        ("10-março-2026", "2026-03-10"),  # com acento
        ("10/MARÇO/26", "2026-03-10"),  # maiúsculo, com barra e ano de 2 dígitos
        ("1-marco-2026", "2026-03-01"),  # sem acento
        ("7-Fevereiro-2026", "2026-02-07"),
        ("25/dez/26", "2026-12-25"),
    ],
)
def test_mes_por_extenso_em_portugues(texto, esperado):
    assert parse_data(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    [
        "2026-02-30",  # dia que não existe
        "2026-13-01",  # mês 13
        "29/02/2026",  # 2026 não é bissexto
        "00/01/2026",  # dia zero
        "31-abr-2026",  # abril tem 30 dias
        "10-march-2026",  # mês em inglês
        "10 de março de 2026",
        "março/2026",
        "ontem",
        "10/03",  # sem ano
        "1/1/2",  # ano de 1 dígito
    ],
)
def test_datas_que_nao_sao_lidas(texto):
    assert parse_data(texto) is None


@pytest.mark.parametrize(("ano", "esperado"), [("26", 2026), ("2026", 2026), ("99", 2099), ("100", 100)])
def test_ano_com_quatro_digitos(ano, esperado):
    assert ano_com_quatro_digitos(ano) == esperado


# ---------------------------------------------------------------- bordas de valor


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("1.234,56", "1234.56"),
        ("1,234.56", "1234.56"),
        ("1234,56", "1234.56"),
        ("1234.56", "1234.56"),
        ("1.234.567,89", "1234567.89"),
    ],
)
def test_separador_decimal(texto, esperado):
    assert separador_decimal_para_ponto(texto) == esperado


@pytest.mark.parametrize("lixo", [None, True, "", "nan", "inf", "-inf", "R$", "abc", float("nan")])
def test_valor_que_nao_e_numero(lixo):
    assert valor_com_sinal(lixo) is None


def test_valor_inteiro_e_arredondamento():
    assert valor_com_sinal(10) == 10.0
    assert valor_com_sinal("1.234,567") == 1234.57  # duas casas
    assert valor_com_sinal(" R$  1 234,50 ") == 1234.5


def test_mascara_conta_curta_e_vazia():
    assert mask_conta("12") == "conta ocultada"
    assert mask_conta("") == "Boleto bancário (código de barras omitido)"
    assert mask_conta("1" * 21) == "Boleto bancário (código de barras omitido)"


def test_protocolo_vazio_ou_fora_do_padrao():
    assert norm_protocolo(None) == "" and norm_protocolo("nan") == ""
    assert norm_protocolo("abc-123") == "ABC-123"
