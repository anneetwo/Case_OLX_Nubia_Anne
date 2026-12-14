"""Funções de normalização de campos (protocolo, data, valor, CNPJ, texto) e máscara de conta (regra 4)."""
import re
import unicodedata
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

MESES_PT = {
    "jan": 1, "janeiro": 1, "fev": 2, "fevereiro": 2, "mar": 3, "marco": 3, "março": 3,
    "abr": 4, "abril": 4, "mai": 5, "maio": 5, "jun": 6, "junho": 6,
    "jul": 7, "julho": 7, "ago": 8, "agosto": 8, "set": 9, "setembro": 9,
    "out": 10, "outubro": 10, "nov": 11, "novembro": 11, "dez": 12, "dezembro": 12,
}


def strip_accents(s):
    if not isinstance(s, str):
        return ""
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm_text(s):
    s = strip_accents(str(s)).upper().strip()
    s = re.sub(r"[^A-Z0-9\s&]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_cnpj(s):
    digits = re.sub(r"\D", "", str(s or ""))
    return digits.zfill(14) if digits else ""


def norm_protocolo(p):
    if p is None or str(p).strip().lower() in ("nan", "none", ""):
        return ""
    p = str(p).strip().upper()
    m = re.match(r"^PAG-?(\d{4})-?(\d{6})$", p)
    return f"PAG-{m.group(1)}-{m.group(2)}" if m else p


def valor_com_sinal(v):
    # lê o número como está, inclusive negativo; None se não for número
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if np.isnan(v) else round(float(v), 2)
    s = str(v).strip().replace("R$", "").replace(" ", "")
    if not s or s.lower() in ("nan", "none"):
        return None
    if "," in s and "." in s:
        # o separador que aparece por último é o decimal
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def parse_valor(v):
    # zero, negativo ou ilegível vira nulo (o negativo é tratado à parte em novo_registro)
    val = valor_com_sinal(v)
    return val if val is not None and val > 0 else None


def parse_data(d):
    if d is None or isinstance(d, bool) or (isinstance(d, float) and np.isnan(d)):
        return None
    if isinstance(d, (datetime, pd.Timestamp)):
        return d.strftime("%Y-%m-%d")
    s = str(d).strip()
    if not s or s.lower() in ("nan", "none", "nat"):
        return None

    # serial do Excel (ex.: 46054)
    if re.match(r"^\d{5}(\.0)?$", s):
        try:
            dt = datetime(1899, 12, 30) + timedelta(days=int(float(s)))
            if 2020 <= dt.year <= 2030:
                return dt.strftime("%Y-%m-%d")
        except Exception:
            pass

    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).strftime("%Y-%m-%d")
        except ValueError:
            return None

    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$", s)
    if m:
        ano = int(m.group(3)) + (2000 if int(m.group(3)) < 100 else 0)
        try:
            return datetime(ano, int(m.group(2)), int(m.group(1))).strftime("%Y-%m-%d")
        except ValueError:
            return None

    m = re.match(r"^(\d{1,2})[-/]([a-zA-ZçÇ]+)[-/](\d{2,4})$", s)
    if m:
        mes = MESES_PT.get(strip_accents(m.group(2)).lower())
        ano = int(m.group(3)) + (2000 if int(m.group(3)) < 100 else 0)
        if mes:
            try:
                return datetime(ano, mes, int(m.group(1))).strftime("%Y-%m-%d")
            except ValueError:
                return None
    return None


def parse_via(v):
    return 2 if "2" in str(v or "1").strip().lower() else 1


def mask_conta(conta_str):
    # regra 4 da política: no máximo os 4 últimos dígitos; boleto sem código de barras
    s = str(conta_str or "").strip()
    digits = re.sub(r"\D", "", s)
    if not s or s.upper().startswith("BOL") or len(digits) > 20:
        return "Boleto bancário (código de barras omitido)"
    return f"conta final {digits[-4:]}" if len(digits) >= 4 else "conta ocultada"
