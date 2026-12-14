"""Resposta rascunho ao solicitante (até 5 linhas, português, cordial e objetiva).

Regra 4: nunca mostra a conta de destino completa (no máximo os 4 últimos dígitos) e omite o
código de barras de boleto. As respostas de `escalar` e `pedir_informacao` não revelam dados de
pagamento, porque nessa hora ainda não está confirmado que o solicitante pode vê-los.
"""
import re

import pandas as pd

from .texto import NOME_MES, strip_accents


ARTIGO = {"data ou valor": "a data ou o valor", "valor": "o valor", "data": "a data"}


def formatar_valor(v):
    if v is None or pd.isna(v):
        return None
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def formatar_data(d):
    return pd.to_datetime(d).strftime("%d/%m/%Y")


def forma_pagamento(forma, conta):
    f = strip_accents(str(forma or "")).lower()
    if "bol" in f or str(conta).upper().startswith("BOL"):
        return "Boleto"
    if "pix" in f:
        return "PIX"
    if "ted" in f:
        return "TED"
    return "Transferência"


def destino_mascarado(conta, forma):
    """'341/0597/14725-1' -> 'conta final 7251'; boleto -> código de barras omitido."""
    conta = str(conta or "").strip()
    if forma == "Boleto":
        return "código de barras omitido"
    digitos = re.sub(r"\D", "", conta)
    if len(digitos) >= 4:
        return f"conta final {digitos[-4:]}"
    return "dados bancários não exibidos"


def primeiro_nome(nome):
    return str(nome).split()[0] if nome else ""


def rascunho(d):
    ola = f"Olá, {primeiro_nome(d.get('solicitante'))}!".replace(", !", "!")
    acao, motivo = d["acao"], d.get("motivo")

    if acao == "enviar":
        pg = d["pagamento"]
        forma = forma_pagamento(pg["forma"], pg["conta"])
        valor = formatar_valor(pg["valor"]) or "não consta no registro"
        linhas = [
            f"{ola} Segue o comprovante do pagamento a {str(pg['fav_canonico']).rstrip('.')}.",
            f"Data: {formatar_data(pg['data'])} | Valor: {valor}",
            f"Forma: {forma} ({destino_mascarado(pg['conta'], forma)}) | Protocolo: {pg['protocolo']}",
            "Qualquer dúvida, estamos à disposição.",
        ]
    elif acao == "pedir_informacao":
        info = d.get("info") or {}
        quem = "a folha de pagamento" if info.get("folha") else (d.get("fornecedor_txt") or "o fornecedor citado")
        periodo = ""
        if info.get("mes"):
            periodo = f" em {NOME_MES[info['mes']]}"
        elif info.get("data"):
            periodo = f" em {formatar_data(info['data'])}"
        if motivo == "sem_identificacao":
            linhas = [f"{ola} Para localizar o comprovante, preciso de mais detalhes.",
                      "Pode me informar o fornecedor, a data e o valor do pagamento?"]
        else:
            linhas = [f"{ola} Encontrei {d['n_candidatos']} pagamentos para {quem}{periodo}.",
                      f"Para enviar o comprovante certo, pode me informar {ARTIGO[d['falta']]} do pagamento?"]
    else:
        if motivo == "sem_comprovante":
            linhas = [f"{ola} Não localizei nos nossos arquivos um comprovante que corresponda ao seu pedido.",
                      "Encaminhei para o time financeiro, que vai retornar com você em breve."]
        else:
            linhas = [f"{ola} Seu pedido precisa de uma análise do time financeiro antes do envio.",
                      "Já encaminhei e eles vão retornar com você em breve."]
    assert len(linhas) <= 5
    return "\n".join(linhas)
