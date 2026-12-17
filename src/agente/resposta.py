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


def forma_pagamento(forma, conta):
    forma_sem_acento = strip_accents(str(forma or "")).lower()
    if "bol" in forma_sem_acento or str(conta).upper().startswith("BOL"):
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


def rascunho(decisao: Decisao) -> str:
    nome = primeiro_nome(decisao.get("solicitante"))
    oi = f"Oi, {nome}!" if nome else "Oi!"
    acao, motivo = decisao["acao"], decisao.get("motivo")

    if acao == "enviar":
        pagamento = decisao["pagamento"]
        forma = forma_pagamento(pagamento["forma"], pagamento["conta"])
        fornecedor = str(pagamento["fav_canonico"]).rstrip(".")
        valor = formatar_valor(pagamento["valor"])
        quanto = (
            f"no valor de {valor}"
            if valor
            else "(o valor não aparece no nosso registro)"
        )
        linhas = [
            f"{oi} Segue o comprovante do pagamento para a {fornecedor}.",
            f"Foi feito em {formatar_data(pagamento['data'])}, {quanto} ({destino_mascarado(pagamento['conta'], forma)}).",
            f"Protocolo {pagamento['protocolo']}.",
            "Qualquer coisa, é só me chamar.",
        ]
    elif acao == "pedir_informacao":
        info: Campos | dict = decisao.get("info") or {}
        if motivo == "campo_invalido":
            linhas = [
                f"{oi} Não consegui validar {O_QUE_FALTA.get(decisao.get('falta', ''), 'a data ou o valor')}.",
                "Você pode confirmar essa informação?",
            ]
        elif motivo == "sem_identificacao":
            linhas = [
                f"{oi} Para eu achar o comprovante, preciso de um pouco mais de informação.",
                "Você me passa o nome do fornecedor, a data e o valor do pagamento?",
            ]
        else:
            if info.get("folha"):
                quem = "a folha"
            elif decisao.get("fornecedor_txt"):
                quem = f"a {limpar_texto_pedido(decisao['fornecedor_txt'])}"
            else:
                quem = "esse fornecedor"
            quando = ""
            mes, data = info.get("mes"), info.get("data")
            if mes:
                quando = f" em {NOME_MES[mes]}"
            elif data:
                quando = f" em {formatar_data(data)}"
            linhas = [
                f"{oi} Preciso confirmar o pagamento para {quem}{quando}.",
                (
                    f"Você consegue me passar {O_QUE_FALTA.get(decisao.get('falta', ''), 'a data ou o valor')} do que você precisa? "
                    "Assim eu te mando o comprovante certo."
                ),
            ]
    else:
        if motivo == "sem_comprovante":
            linhas = [
                f"{oi} Procurei aqui e não encontrei nenhum comprovante que bata com o seu pedido.",
                "O Financeiro vai analisar o pedido e retornar assim que possível.",
            ]
        else:
            linhas = [
                f"{oi} Esse comprovante precisa passar pelo financeiro antes de ser enviado.",
                "O Financeiro vai analisar o pedido e retornar assim que possível.",
            ]
    assert len(linhas) <= MAX_LINHAS_RESPOSTA
    return "\n".join(linhas)
