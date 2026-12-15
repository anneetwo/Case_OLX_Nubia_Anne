"""Monta a resposta rascunho para quem pediu o comprovante.

Regras que a resposta segue:
- no máximo 5 linhas, em português, num tom de colega de trabalho;
- quando envia, cita fornecedor, data e valor;
- nunca mostra a conta inteira (só os 4 últimos dígitos) nem o código de barras do boleto (regra 4);
- quando pergunta ou escala, não mostra nada do pagamento, porque ainda não sei se a pessoa pode ver.
"""
import re

import pandas as pd

from .parametros import DIGITOS_CONTA, MAX_LINHAS_RESPOSTA
from .seguranca import limpar_texto_pedido
from .texto import NOME_MES, strip_accents

O_QUE_FALTA = {"data ou valor": "a data ou o valor", "valor": "o valor", "data": "a data"}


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
    """'341/0597/14725-1' vira 'PIX, conta final 7251'. Boleto não mostra nada do código de barras."""
    if forma == "Boleto":
        return "boleto"
    digitos = re.sub(r"\D", "", str(conta or ""))
    if len(digitos) >= DIGITOS_CONTA:
        return f"{forma}, conta final {digitos[-DIGITOS_CONTA:]}"
    return forma


def primeiro_nome(nome):
    return str(nome).split()[0] if nome else ""


def rascunho(d):
    nome = primeiro_nome(d.get("solicitante"))
    oi = f"Oi, {nome}!" if nome else "Oi!"
    acao, motivo = d["acao"], d.get("motivo")

    if acao == "enviar":
        pg = d["pagamento"]
        forma = forma_pagamento(pg["forma"], pg["conta"])
        fornecedor = str(pg["fav_canonico"]).rstrip(".")
        valor = formatar_valor(pg["valor"])
        quanto = f"no valor de {valor}" if valor else "(o valor não aparece no nosso registro)"
        linhas = [
            f"{oi} Segue o comprovante do pagamento para a {fornecedor}.",
            f"Foi feito em {formatar_data(pg['data'])}, {quanto} ({destino_mascarado(pg['conta'], forma)}).",
            f"Protocolo {pg['protocolo']}.",
            "Qualquer coisa, é só me chamar.",
        ]
    elif acao == "pedir_informacao":
        info = d.get("info") or {}
        if motivo == "sem_identificacao":
            linhas = [f"{oi} Para eu achar o comprovante, preciso de um pouco mais de informação.",
                      "Você me passa o nome do fornecedor, a data e o valor do pagamento?"]
        else:
            if info.get("folha"):
                quem = "a folha"
            elif d.get("fornecedor_txt"):
                quem = f"a {limpar_texto_pedido(d['fornecedor_txt'])}"
            else:
                quem = "esse fornecedor"
            quando = ""
            if info.get("mes"):
                quando = f" em {NOME_MES[info['mes']]}"
            elif info.get("data"):
                quando = f" em {formatar_data(info['data'])}"
            linhas = [f"{oi} Achei {d['n_candidatos']} pagamentos para {quem}{quando}.",
                      f"Você consegue me passar {O_QUE_FALTA[d['falta']]} do que você precisa? "
                      "Assim eu te mando o comprovante certo."]
    else:
        if motivo == "sem_comprovante":
            linhas = [f"{oi} Procurei aqui e não encontrei nenhum comprovante que bata com o seu pedido.",
                      "Passei para o pessoal do financeiro dar uma olhada, e eles te respondem em breve."]
        else:
            linhas = [f"{oi} Esse comprovante precisa passar pelo financeiro antes de ser enviado.",
                      "Já encaminhei para eles, e logo alguém te retorna."]
    assert len(linhas) <= MAX_LINHAS_RESPOSTA
    return "\n".join(linhas)
