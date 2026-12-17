"""Monta a resposta rascunho para quem pediu o comprovante.

Regras que a resposta segue:
- no máximo 5 linhas, em português, num tom de colega de trabalho;
- quando envia, cita fornecedor, data e valor;
- nunca mostra a conta inteira (só os 4 últimos dígitos) nem o código de barras do boleto (regra 4);
- quando pergunta ou escala, não mostra nada do pagamento, porque ainda não sei se a pessoa pode ver.
"""

import re

import pandas as pd

from ..texto import NOME_MES, strip_accents
from .parametros import DIGITOS_CONTA, MAX_LINHAS_RESPOSTA
from .seguranca import limpar_texto_pedido
from .tipos import Campos, Decisao

O_QUE_FALTA = {
    "data ou valor": "a data ou o valor",
    "valor": "o valor",
    "data": "a data",
}


def formatar_valor(valor):
    if valor is None or pd.isna(valor):
        return None
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def formatar_data(data):
    return pd.to_datetime(data).strftime("%d/%m/%Y")


MIN_DIGITOS_CODIGO_BARRAS = 44  # código de barras tem 44 dígitos; linha digitável, 47


def eh_codigo_de_barras(conta) -> bool:
    """Conta que começa com BOL ou tem 44 dígitos ou mais é código de barras (regra 4)."""
    digitos = re.sub(r"\D", "", str(conta or ""))
    return (
        str(conta).upper().startswith("BOL")
        or len(digitos) >= MIN_DIGITOS_CODIGO_BARRAS
    )


def forma_pagamento(forma, conta):
    forma_sem_acento = strip_accents(str(forma or "")).lower()
    if "bol" in forma_sem_acento or eh_codigo_de_barras(conta):
        return "Boleto"
    if "pix" in forma_sem_acento:
        return "PIX"
    if "ted" in forma_sem_acento:
        return "TED"
    return "Transferência"


def destino_mascarado(conta, forma):
    """'341/0597/14725-1' vira 'PIX, conta final 7251'. Boleto não mostra nada do código de barras."""
    if forma == "Boleto":
        return "boleto"
    digitos = re.sub(r"\D", "", str(conta or ""))
    if len(digitos) >= DIGITOS_CONTA:
        return f"{forma}, conta final {digitos[-DIGITOS_CONTA:]}"
    return forma


def primeiro_nome(nome):
    return str(nome).split()[0] if nome else ""


def linhas_envio(decisao: Decisao, oi):
    pagamento = decisao["pagamento"]
    forma = forma_pagamento(pagamento["forma"], pagamento["conta"])
    fornecedor = str(pagamento["fav_canonico"]).rstrip(".")
    valor = formatar_valor(pagamento["valor"])
    quanto = (
        f"no valor de {valor}" if valor else "(o valor não aparece no nosso registro)"
    )
    destino = destino_mascarado(pagamento["conta"], forma)
    return [
        f"{oi} Segue o comprovante do pagamento para a {fornecedor}.",
        f"Foi feito em {formatar_data(pagamento['data'])}, {quanto} ({destino}).",
        f"Protocolo {pagamento['protocolo']}.",
        "Qualquer coisa, é só me chamar.",
    ]


def de_quem(decisao: Decisao, info):
    """'a folha', 'a <fornecedor citado>' ou 'esse fornecedor'."""
    if info.get("folha"):
        return "a folha"
    if decisao.get("fornecedor_txt"):
        return f"a {limpar_texto_pedido(decisao['fornecedor_txt'])}"
    return "esse fornecedor"


def de_quando(info):
    """' em março', ' em 10/03/2026' ou ''."""
    if info.get("mes"):
        return f" em {NOME_MES[info['mes']]}"
    if info.get("data"):
        return f" em {formatar_data(info['data'])}"
    return ""


def linhas_pergunta(decisao: Decisao, oi):
    falta = O_QUE_FALTA.get(decisao.get("falta", ""), "a data ou o valor")
    motivo = decisao.get("motivo")
    if motivo == "campo_invalido":
        return [
            f"{oi} Não consegui validar {falta}.",
            "Você pode confirmar essa informação?",
        ]
    if motivo == "sem_identificacao":
        return [
            f"{oi} Para eu achar o comprovante, preciso de um pouco mais de informação.",
            "Você me passa o nome do fornecedor, a data e o valor do pagamento?",
        ]
    info: Campos | dict = decisao.get("info") or {}
    return [
        f"{oi} Preciso confirmar o pagamento para {de_quem(decisao, info)}{de_quando(info)}.",
        f"Você consegue me passar {falta} do que você precisa? "
        "Assim eu te mando o comprovante certo.",
    ]


def linhas_escalar(decisao: Decisao, oi):
    if decisao.get("motivo") == "sem_comprovante":
        primeira = "Procurei aqui e não encontrei nenhum comprovante que bata com o seu pedido."
    else:
        primeira = (
            "Esse comprovante precisa passar pelo financeiro antes de ser enviado."
        )
    return [
        f"{oi} {primeira}",
        "O Financeiro vai analisar o pedido e retornar assim que possível.",
    ]


RESPOSTA_POR_ACAO = {
    "enviar": linhas_envio,
    "pedir_informacao": linhas_pergunta,
    "escalar": linhas_escalar,
}


def rascunho(decisao: Decisao) -> str:
    nome = primeiro_nome(decisao.get("solicitante"))
    oi = f"Oi, {nome}!" if nome else "Oi!"
    linhas = RESPOSTA_POR_ACAO.get(decisao["acao"], linhas_escalar)(decisao, oi)
    if len(linhas) > MAX_LINHAS_RESPOSTA:
        raise ValueError(
            f"resposta com {len(linhas)} linhas; o máximo é {MAX_LINHAS_RESPOSTA}"
        )
    return "\n".join(linhas)
