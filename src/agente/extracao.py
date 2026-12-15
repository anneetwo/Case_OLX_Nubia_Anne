"""Extração por regras: do texto livre do pedido saem fornecedor, data (ou mês), valor e folha.

A extração não decide nada; ela só devolve os campos. A decisão fica em `decisao.py`.
"""
import re
from datetime import datetime, timedelta

from ..texto import MESES, strip_accents

RE_VALOR_MIL = re.compile(r"(?:R\$\s*)?(\d+(?:,\d)?)\s*mil\b", re.I)
RE_VALOR = re.compile(r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})+,\d{2}|\d+,\d{2})")
RE_ISO = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
RE_DMA = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
RE_D_DE_MES = re.compile(r"\b(\d{1,2}) de (" + "|".join(MESES) + r")\b")
RE_MES_ANO = re.compile(r"\b(\d{1,2})/(20\d{2})\b")
RE_MES = re.compile(r"\b(?:de|em|a|referente a)\s+(" + "|".join(MESES) + r")\b")

MESES_ALT = "|".join(MESES).replace("marco", "mar[cç]o")
TERMINA = (r"(?=\s*(?:\(|,|\?|!|\.\s|\.$|$| do \d| de \d| de (?:" + MESES_ALT +
           r")\b| de 20\d\d| que saiu| paga em| pago em| referente| feito em| no valor| foi em| e[,\s]))")
RE_FORN = re.compile(r"(?:do fornecedor|para a|para o|pra|para|da|do)\s+(?!folha\b)([A-ZÀ-Ú][^?!(]*?)" + TERMINA)


def extrair(texto, data_pedido):
    """Devolve um dicionário com folha, valor, valor_aprox, data, mes, fornecedor_txt e relativa."""
    texto = " ".join(str(texto).split())
    minusculo = strip_accents(texto).lower()
    info = {"folha": bool(re.search(r"\bfolha\b", minusculo)), "valor": None, "valor_aprox": None,
            "data": None, "mes": None, "fornecedor_txt": None, "relativa": None}

    achado = RE_VALOR_MIL.search(texto)
    if achado:
        info["valor_aprox"] = float(achado.group(1).replace(",", "."))
    else:
        achado = RE_VALOR.search(texto)
        if achado:
            info["valor"] = float(achado.group(1).replace(".", "").replace(",", "."))

    ano_ref = 2026
    if re.search(r"\bontem\b", minusculo):
        info["data"] = (data_pedido - timedelta(days=1)).date()
        info["relativa"] = "ontem"
    elif (achado := RE_ISO.search(texto)):
        info["data"] = _data(int(achado.group(1)), int(achado.group(2)), int(achado.group(3)))
    elif (achado := RE_D_DE_MES.search(minusculo)):
        info["data"] = _data(ano_ref, MESES[achado.group(2)], int(achado.group(1)))
    elif (achado := RE_MES_ANO.search(texto)):
        info["mes"] = int(achado.group(1))
    elif (achado := RE_DMA.search(texto)):
        ano = achado.group(3)
        ano = ano_ref if not ano else int(ano) + (2000 if len(ano) == 2 else 0)
        info["data"] = _data(ano, int(achado.group(2)), int(achado.group(1)))
    if info["data"] is None and info["mes"] is None and (achado := RE_MES.search(minusculo)):
        info["mes"] = MESES[achado.group(1)]

    if not info["folha"]:
        achado = RE_FORN.search(texto)
        if achado:
            info["fornecedor_txt"] = achado.group(1).strip().rstrip(".")
    return info


def _data(ano, mes, dia):
    try:
        return datetime(ano, mes, dia).date()
    except ValueError:
        return None


