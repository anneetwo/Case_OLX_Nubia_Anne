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
# Só com "R$" na frente, para não confundir com data ou protocolo:
RE_VALOR_PONTO_DECIMAL = re.compile(r"R\$\s*(\d+\.\d{2})(?![\d.,])")  # R$ 1500.00
RE_VALOR_SEM_CENTAVOS = re.compile(
    r"R\$\s*(\d{1,3}(?:\.\d{3})+|\d+)(?![\d.,])"  # R$ 1.500 ou R$ 1500
)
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
    fornecedor = extrair_fornecedor(texto)
    info["folha"] = pede_folha(minusculo, fornecedor)

    info.update(extrair_valor(texto))
    info.update(extrair_data(minusculo, data_pedido))

    if not info["folha"]:
        info["fornecedor_txt"] = fornecedor
    return info


def pede_folha(minusculo: str, fornecedor: str | None) -> bool:
    """Pede a "folha" fora do nome do fornecedor (a "Papelaria Folha Verde" não é folha)."""
    if fornecedor:
        nome = strip_accents(fornecedor).lower()
        minusculo = minusculo.replace(nome, " ")
    return bool(re.search(r"\bfolha\b", minusculo))


def extrair_fornecedor(texto: str) -> str | None:
    achado = RE_FORN.search(texto)
    return achado.group(1).strip().rstrip(".") if achado else None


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
    if match:
        bruto = match.group(1).replace(".", "").replace(",", ".")
    elif match := RE_VALOR_PONTO_DECIMAL.search(texto):
        bruto = match.group(1)
    elif match := RE_VALOR_SEM_CENTAVOS.search(texto):
        bruto = match.group(1).replace(".", "")
    else:
        return {}
    prefixo = texto[: match.start()].rstrip()
    valor = float(bruto)
    if not isfinite(valor) or valor <= 0 or re.search(r"-\s*(?:R\$\s*)?$", prefixo):
        return {"valor_invalido": True}
    return {"valor_aprox": valor} if mil else {"valor": valor}


def _data_ou_invalida(data: date | None) -> CamposData:
    """Data explícita que não existe (31/02) vira `data_invalida`, nunca ausência."""
    return {"data": data} if data else {"data_invalida": True}


def _de_iso(m, ano_ref) -> CamposData:  # 2026-03-10
    return _data_ou_invalida(_data(int(m[1]), int(m[2]), int(m[3])))


def _de_dia_de_mes(m, ano_ref) -> CamposData:  # 10 de março (de 2026)
    return _data_ou_invalida(_data(int(m[3] or ano_ref), MESES[m[2]], int(m[1])))


def _de_mes_ano(m, ano_ref) -> CamposData:  # 03/2026
    mes = int(m[1])
    return (
        {"mes": mes, "ano": int(m[2])}
        if mes in range(1, 13)
        else {"data_invalida": True}
    )


def _ano(texto, ano_ref) -> int:
    """'26' -> 2026; '2026' -> 2026; sem ano -> ano do pedido."""
    if not texto:
        return ano_ref
    return int(texto) + (2000 if len(texto) == 2 else 0)  # noqa: PLR2004 (ano com 2 dígitos)


def _de_dia_mes_ano(m, ano_ref) -> CamposData:  # 10/03, 10/03/26, 10/03/2026
    return _data_ou_invalida(_data(_ano(m[3], ano_ref), int(m[2]), int(m[1])))


def _de_mes(m, ano_ref) -> CamposData:  # de março (de 2026)
    return {"mes": MESES[m[1]], "ano": int(m[2] or ano_ref)}


# A ordem importa: o primeiro formato que aparece no texto decide.
FORMATOS_DE_DATA = (
    (RE_ISO, _de_iso),
    (RE_D_DE_MES, _de_dia_de_mes),
    (RE_MES_ANO, _de_mes_ano),
    (RE_DMA, _de_dia_mes_ano),
    (RE_MES, _de_mes),
)


def extrair_data(texto: str, data_pedido) -> CamposData:
    """Datas sem ano usam o ano do pedido; data explícita inválida nunca vira ausência.
    Data explícita vale mais que "ontem" ("ontem pedi o de 10/03" é o de 10/03)."""
    for formato, ler in FORMATOS_DE_DATA:
        achado = formato.search(texto)
        if achado:
            return ler(achado, data_pedido.year)
    if re.search(r"\bontem\b", texto):
        anterior = data_pedido - timedelta(days=1)
        return {
            "data": date(anterior.year, anterior.month, anterior.day),
            "relativa": "ontem",
        }
    return {}


def _data(ano: int, mes: int, dia: int) -> date | None:
    try:
        return datetime(ano, mes, dia).date()
    except ValueError:
        return None
