"""Funções de normalização de campos (protocolo, data, valor, CNPJ, texto) e máscara de conta (regra 4)."""

import re
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from ..texto import norm_cnpj, norm_text, strip_accents  # noqa: F401 (usadas também por quem importa daqui)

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


def valor_com_sinal(valor):
    # lê o número como está, inclusive negativo; None se não for número
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return None if np.isnan(valor) else round(float(valor), 2)
    texto = str(valor).strip().replace("R$", "").replace(" ", "")
    if not texto or texto.lower() in ("nan", "none"):
        return None
    if "," in texto and "." in texto:
        # o separador que aparece por último é o decimal
        texto = (
            texto.replace(".", "").replace(",", ".")
            if texto.rfind(",") > texto.rfind(".")
            else texto.replace(",", "")
        )
    elif "," in texto:
        texto = texto.replace(",", ".")
    try:
        return round(float(texto), 2)
    except ValueError:
        return None


def parse_valor(bruto):
    # zero, negativo ou ilegível vira nulo (o negativo é tratado à parte em novo_registro)
    valor = valor_com_sinal(bruto)
    return valor if valor is not None and valor > 0 else None


def parse_data(bruto):
    if (
        bruto is None
        or isinstance(bruto, bool)
        or (isinstance(bruto, float) and np.isnan(bruto))
    ):
        return None
    if isinstance(bruto, (datetime, pd.Timestamp)):
        return bruto.strftime("%Y-%m-%d")
    texto = str(bruto).strip()
    if not texto or texto.lower() in ("nan", "none", "nat"):
        return None

    # serial do Excel (ex.: 46054)
    if re.match(r"^\d{5}(\.0)?$", texto):
        try:
            data = datetime(1899, 12, 30) + timedelta(days=int(float(texto)))
            if 2020 <= data.year <= 2030:
                return data.strftime("%Y-%m-%d")
        except (ValueError, TypeError, OverflowError):
            pass  # tenta os formatos seguintes

    partes = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", texto)
    if partes:
        try:
            return datetime(
                int(partes.group(1)), int(partes.group(2)), int(partes.group(3))
            ).strftime("%Y-%m-%d")
        except ValueError:
            return None

    partes = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$", texto)
    if partes:
        ano = int(partes.group(3)) + (2000 if int(partes.group(3)) < 100 else 0)
        try:
            return datetime(ano, int(partes.group(2)), int(partes.group(1))).strftime(
                "%Y-%m-%d"
            )
        except ValueError:
            return None

    partes = re.match(r"^(\d{1,2})[-/]([a-zA-ZçÇ]+)[-/](\d{2,4})$", texto)
    if partes:
        mes = MESES_PT.get(strip_accents(partes.group(2)).lower())
        ano = int(partes.group(3)) + (2000 if int(partes.group(3)) < 100 else 0)
        if mes:
            try:
                return datetime(ano, mes, int(partes.group(1))).strftime("%Y-%m-%d")
            except ValueError:
                return None
    return None


def parse_via(via):
    return 2 if "2" in str(via or "1").strip().lower() else 1


def mask_conta(conta_str):
    # regra 4 da política: no máximo os 4 últimos dígitos; boleto sem código de barras
    texto = str(conta_str or "").strip()
    digits = re.sub(r"\D", "", texto)
    if not texto or texto.upper().startswith("BOL") or len(digits) > 20:
        return "Boleto bancário (código de barras omitido)"
    return f"conta final {digits[-4:]}" if len(digits) >= 4 else "conta ocultada"
