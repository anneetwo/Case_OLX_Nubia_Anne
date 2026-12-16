"""Extração por regras: do texto livre do pedido saem fornecedor, data (ou mês), valor e folha.

A extração não decide nada; ela só devolve os campos. A decisão fica em `decisao.py`.
"""

import re
from datetime import datetime, timedelta

from ..texto import MESES, strip_accents
from .tipos import Campos, campos_vazios

RE_VALOR_MIL = re.compile(r"(?:R\$\s*)?(\d+(?:,\d)?)\s*mil\b", re.I)
RE_VALOR = re.compile(r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})+,\d{2}|\d+,\d{2})")
RE_ISO = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
RE_DMA = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
RE_D_DE_MES = re.compile(r"\b(\d{1,2}) de (" + "|".join(MESES) + r")\b")
# "(?<!/)": em "10/03/2026" o "03/2026" não é mês/ano, é o fim de uma data completa
RE_MES_ANO = re.compile(r"(?<!/)\b(\d{1,2})/(20\d{2})\b")
RE_MES = re.compile(r"\b(?:de|em|a|referente a)\s+(" + "|".join(MESES) + r")\b")

MESES_ALT = "|".join(MESES).replace("marco", "mar[cç]o")
TERMINA = (
    r"(?=\s*(?:\(|,|\?|!|\.\s|\.$|$| do \d| de \d| de (?:"
    + MESES_ALT
    + r")\b| de 20\d\d| que saiu| paga em| pago em| referente| feito em| no valor| foi em| e[,\s]))"
)
RE_FORN = re.compile(
    r"(?:do fornecedor|para a|para o|pra|para|da|do)\s+(?!folha\b)([A-ZÀ-Ú][^?!(]*?)" + TERMINA
)


ANO_REF = 2026


def _data(ano, mes, dia):
    try:
        return datetime(ano, mes, dia).date()
    except ValueError:
        return None


def extrair_valor(texto):
    """(valor exato, valor aproximado em mil). 'uns R$ 8,2 mil' -> (None, 8.2); 'R$ 1.500,00' -> (1500.0, None)."""
    achado = RE_VALOR_MIL.search(texto)
    if achado:
        return None, float(achado.group(1).replace(",", "."))
    achado = RE_VALOR.search(texto)
    if achado:
        return float(achado.group(1).replace(".", "").replace(",", ".")), None
    return None, None


def _iso(achado):
    return {"data": _data(int(achado.group(1)), int(achado.group(2)), int(achado.group(3)))}


def _dia_de_mes(achado):
    return {"data": _data(ANO_REF, MESES[achado.group(2)], int(achado.group(1)))}


def _mes_ano(achado):
    return {"mes": int(achado.group(1))}


def _dia_mes_ano(achado):
    ano = achado.group(3)
    ano = ANO_REF if not ano else int(ano) + (2000 if len(ano) == 2 else 0)  # noqa: PLR2004 (ano com 2 dígitos)
    return {"data": _data(ano, int(achado.group(2)), int(achado.group(1)))}


# A ordem importa: o primeiro formato que aparece no texto decide. O texto sem acento é usado
# nos formatos com nome de mês ("10 de março").
FORMATOS_DE_DATA = (
    (RE_ISO, False, _iso),  # 2026-03-10
    (RE_D_DE_MES, True, _dia_de_mes),  # 10 de março
    (RE_MES_ANO, False, _mes_ano),  # 03/2026
    (RE_DMA, False, _dia_mes_ano),  # 10/03, 10/03/26, 10/03/2026
)


def _data_pelo_formato(texto, minusculo):
    for formato, sem_acento, ler in FORMATOS_DE_DATA:
        achado = formato.search(minusculo if sem_acento else texto)
        if achado:
            return ler(achado)
    return {}


def extrair_quando(texto, minusculo, data_pedido):
    """{'data': ..., 'mes': ..., 'relativa': ...} com só as chaves que o texto informa."""
    if re.search(r"\bontem\b", minusculo):
        return {"data": (data_pedido - timedelta(days=1)).date(), "relativa": "ontem"}
    quando = _data_pelo_formato(texto, minusculo)
    if quando.get("data") is None and quando.get("mes") is None:
        achado = RE_MES.search(minusculo)  # "de março", "em março"
        if achado:
            quando["mes"] = MESES[achado.group(1)]
    return quando


def extrair_fornecedor(texto):
    achado = RE_FORN.search(texto)
    return achado.group(1).strip().rstrip(".") if achado else None


def extrair(texto: str, data_pedido) -> Campos:
    """Devolve um dicionário com folha, valor, valor_aprox, data, mes, fornecedor_txt e relativa."""
    texto = " ".join(str(texto).split())
    minusculo = strip_accents(texto).lower()
    info: Campos = campos_vazios()
    info["folha"] = bool(re.search(r"\bfolha\b", minusculo))
    info["valor"], info["valor_aprox"] = extrair_valor(texto)
    info.update(extrair_quando(texto, minusculo, data_pedido))  # type: ignore[typeddict-item]
    if not info["folha"]:
        info["fornecedor_txt"] = extrair_fornecedor(texto)
    return info
