"""Funções de normalização de campos (protocolo, data, valor, CNPJ, texto) e máscara de conta (regra 4)."""

import math
import re
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from ..texto import (  # noqa: F401 (usadas também por quem importa daqui)
    norm_cnpj,
    norm_text,
    strip_accents,
)

MESES_PT = {
    "jan": 1,
    "janeiro": 1,
    "fev": 2,
    "fevereiro": 2,
    "mar": 3,
    "marco": 3,
    "março": 3,
    "abr": 4,
    "abril": 4,
    "mai": 5,
    "maio": 5,
    "jun": 6,
    "junho": 6,
    "jul": 7,
    "julho": 7,
    "ago": 8,
    "agosto": 8,
    "set": 9,
    "setembro": 9,
    "out": 10,
    "outubro": 10,
    "nov": 11,
    "novembro": 11,
    "dez": 12,
    "dezembro": 12,
}


def norm_protocolo(protocolo):
    if protocolo is None or str(protocolo).strip().lower() in ("nan", "none", ""):
        return ""
    protocolo = str(protocolo).strip().upper()
    partes = re.match(r"^PAG-?(\d{4})-?(\d{6})$", protocolo)
    return f"PAG-{partes.group(1)}-{partes.group(2)}" if partes else protocolo


def separador_decimal_para_ponto(texto):
    """'1.234,56' e '1,234.56' -> '1234.56'. Com os dois separadores, o que aparece por último é o decimal."""
    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            return texto.replace(".", "").replace(",", ".")
        return texto.replace(",", "")
    return texto.replace(",", ".")


def valor_com_sinal(valor):
    """Lê o número como está, inclusive negativo; None se não for número."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return None if np.isnan(valor) else round(float(valor), 2)
    texto = str(valor).strip().replace("R$", "").replace(" ", "")
    try:
        numero = float(separador_decimal_para_ponto(texto))
    except ValueError:
        return None
    return (
        round(numero, 2) if math.isfinite(numero) else None
    )  # "nan" e "inf" não são valor


def parse_valor(bruto):
    # zero, negativo ou ilegível vira nulo (o negativo é tratado à parte em novo_registro)
    valor = valor_com_sinal(bruto)
    return valor if valor is not None and valor > 0 else None


EXCEL_DIA_ZERO = datetime(1899, 12, 30)  # o serial 1 do Excel é 31/12/1899
ANOS_SERIAL_ACEITOS = range(
    2020, 2031
)  # serial fora disso é mais provável ser outro número
RE_SERIAL_EXCEL = re.compile(r"^\d{5}(\.0)?$")
RE_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})")
RE_DIA_MES_ANO = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$")
RE_DIA_MES_POR_EXTENSO = re.compile(r"^(\d{1,2})[-/]([a-zA-ZçÇ]+)[-/](\d{2,4})$")
TEXTOS_VAZIOS = ("", "nan", "none", "nat")


def _iso(ano, mes, dia):
    """'AAAA-MM-DD', ou None se a data não existe (31/02, mês 13...)."""
    try:
        return datetime(ano, mes, dia).strftime("%Y-%m-%d")
    except ValueError:
        return None


def ano_com_quatro_digitos(ano):
    """'26' -> 2026; '2026' -> 2026."""
    ano = int(ano)
    return ano + 2000 if ano < 100 else ano  # noqa: PLR2004 (100 = anos de 2 dígitos)


def _de_serial_excel(texto):
    """'46054' -> '2026-02-01'. Só aceita serial que cai entre 2020 e 2030."""
    if not RE_SERIAL_EXCEL.match(texto):
        return None
    data = EXCEL_DIA_ZERO + timedelta(days=int(float(texto)))
    return data.strftime("%Y-%m-%d") if data.year in ANOS_SERIAL_ACEITOS else None


def _de_iso(partes):
    ano, mes, dia = partes.groups()
    return _iso(int(ano), int(mes), int(dia))


def _de_dia_mes_ano(partes):
    dia, mes, ano = partes.groups()
    return _iso(ano_com_quatro_digitos(ano), int(mes), int(dia))


def _de_mes_por_extenso(partes):
    dia, nome_mes, ano = partes.groups()
    mes = MESES_PT.get(strip_accents(nome_mes).lower())
    return _iso(ano_com_quatro_digitos(ano), mes, int(dia)) if mes else None


# Cada formato de data tem o seu leitor; o primeiro formato que reconhece o texto decide.
FORMATOS_DE_DATA = (
    (RE_ISO, _de_iso),  # 2026-03-10
    (RE_DIA_MES_ANO, _de_dia_mes_ano),  # 10/03/2026 ou 10/03/26
    (RE_DIA_MES_POR_EXTENSO, _de_mes_por_extenso),  # 10-mar-2026 ou 10/março/26
)


def celula_vazia(bruto):
    """None, NaN, NaT e booleanos não são data."""
    return (
        bruto is None
        or bruto is pd.NaT
        or isinstance(bruto, bool)
        or (isinstance(bruto, float) and np.isnan(bruto))
    )


def parse_data(bruto):
    """Qualquer data dos comprovantes -> 'AAAA-MM-DD'; None se não der para ler."""
    if celula_vazia(bruto):
        return None
    if isinstance(bruto, (datetime, pd.Timestamp)):
        return bruto.strftime("%Y-%m-%d")
    texto = str(bruto).strip()
    if texto.lower() in TEXTOS_VAZIOS:
        return None
    return _de_serial_excel(texto) or _de_texto(texto)


def _de_texto(texto):
    for formato, ler in FORMATOS_DE_DATA:
        partes = formato.match(texto)
        if partes:
            return ler(partes)
    return None


def parse_via(via):
    return 2 if "2" in str(via or "1").strip().lower() else 1


MAX_DIGITOS_CONTA = 20  # mais que isso é código de barras, não conta
DIGITOS_FINAIS = 4  # regra 4: só os 4 últimos dígitos


def mask_conta(conta_str):
    # regra 4 da política: no máximo os 4 últimos dígitos; boleto sem código de barras
    texto = str(conta_str or "").strip()
    digits = re.sub(r"\D", "", texto)
    if not texto or texto.upper().startswith("BOL") or len(digits) > MAX_DIGITOS_CONTA:
        return "Boleto bancário (código de barras omitido)"
    return (
        f"conta final {digits[-DIGITOS_FINAIS:]}"
        if len(digits) >= DIGITOS_FINAIS
        else "conta ocultada"
    )
