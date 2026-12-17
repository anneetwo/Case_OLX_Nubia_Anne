"""Extração por regras: do texto livre do pedido saem fornecedor, data (ou mês), valor e folha.

A extração não decide nada; ela só devolve os campos. A decisão fica em `decisao.py`.
"""

import re
from datetime import date, datetime, timedelta
from math import isfinite
from typing import TypedDict

from ..texto import MESES, strip_accents
from .tipos import Campos, campos_vazios

RE_VALOR_MIL = re.compile(r"(?:R\$\s*)?(\d+(?:,\d)?)\s*mil\b", re.IGNORECASE)
RE_VALOR = re.compile(r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})+,\d{2}|\d+,\d{2})")
RE_ISO = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
RE_DMA = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
RE_D_DE_MES = re.compile(
    r"\b(\d{1,2}) de (" + "|".join(MESES) + r")(?: de (20\d{2}))?\b"
)
RE_MES_ANO = re.compile(r"(?<![\d/])(\d{1,2})/(20\d{2})\b")
RE_MES = re.compile(
    r"\b(?:de|em|a|referente a)\s+(" + "|".join(MESES) + r")(?: de (20\d{2}))?\b"
)

MESES_ALT = "|".join(MESES).replace("marco", "mar[cç]o")
TERMINA = (
    r"(?=\s*(?:\(|,|\?|!|\.\s|\.$|$| do \d| de \d| de (?:"
    + MESES_ALT
    + r")\b| de 20\d\d| que saiu| paga em| pago em| referente| feito em| no valor| foi em| e[,\s]))"
)
RE_FORN = re.compile(
    r"(?:do fornecedor|para a|para o|pra|para|da|do)\s+(?!folha\b)([A-ZÀ-Ú][^?!(]*?)"
    + TERMINA
)


def extrair(texto: str, data_pedido) -> Campos:
    """Devolve um dicionário com folha, valor, valor_aprox, data, mes, fornecedor_txt e relativa."""
    texto = " ".join(str(texto).split())
    minusculo = strip_accents(texto).lower()
    info: Campos = campos_vazios()
    info["folha"] = bool(re.search(r"\bfolha\b", minusculo))

    info.update(extrair_valor(texto))
    info.update(extrair_data(minusculo, data_pedido))

    if not info["folha"]:
        achado = RE_FORN.search(texto)
        if achado:
            info["fornecedor_txt"] = achado.group(1).strip().rstrip(".")
    return info


class CamposValor(TypedDict, total=False):
    valor: float | None
    valor_aprox: float | None
    valor_invalido: bool


class CamposData(TypedDict, total=False):
    data: date | None
    mes: int | None
    ano: int | None
    relativa: str | None
    data_invalida: bool


def extrair_valor(texto: str) -> CamposValor:
    """Extrai valor sem aceitar zero, negativo ou infinito como valores válidos."""
    mil = RE_VALOR_MIL.search(texto)
    match = mil or RE_VALOR.search(texto)
    if not match:
        return {}
    prefixo = texto[: match.start()].rstrip()
    bruto = match.group(1).replace(".", "").replace(",", ".")
    valor = float(bruto)
    if not isfinite(valor) or valor <= 0 or re.search(r"-\s*(?:R\$\s*)?$", prefixo):
        return {"valor_invalido": True}
    return {"valor_aprox": valor} if mil else {"valor": valor}


def extrair_data(texto: str, data_pedido) -> CamposData:
    """Datas sem ano usam o ano do pedido; data explícita inválida nunca vira ausência."""
    ano_ref = data_pedido.year
    if re.search(r"\bontem\b", texto):
        anterior = data_pedido - timedelta(days=1)
        return {
            "data": date(anterior.year, anterior.month, anterior.day),
            "relativa": "ontem",
        }
    if m := RE_ISO.search(texto):
        data = _data(int(m[1]), int(m[2]), int(m[3]))
    elif m := RE_D_DE_MES.search(texto):
        data = _data(int(m[3] or ano_ref), MESES[m[2]], int(m[1]))
    elif m := RE_MES_ANO.search(texto):
        mes = int(m[1])
        return (
            {"mes": mes, "ano": int(m[2])}
            if 1 <= mes <= 12
            else {"data_invalida": True}
        )
    elif m := RE_DMA.search(texto):
        ano = int(m[3]) + (2000 if len(m[3]) == 2 else 0) if m[3] else ano_ref
        data = _data(ano, int(m[2]), int(m[1]))
    elif m := RE_MES.search(texto):
        return {"mes": MESES[m[1]], "ano": int(m[2] or ano_ref)}
    else:
        return {}
    return {"data": data} if data else {"data_invalida": True}


def _data(ano: int, mes: int, dia: int) -> date | None:
    try:
        return datetime(ano, mes, dia).date()
    except ValueError:
        return None
