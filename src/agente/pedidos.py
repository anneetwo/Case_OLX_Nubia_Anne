"""Leitura dos 8.000 pedidos (CSV, Slack JSON e e-mails .eml) num formato único."""

import email
import glob
import json
import os
import re
from email import policy as email_policy
from email.utils import parseaddr, parsedate_to_datetime

import pandas as pd

from ..texto import strip_accents


def ler_csv(base_dir):
    planilha = pd.read_csv(os.path.join(base_dir, "pedidos", "pedidos.csv"))
    return [
        {
            "id_pedido": linha["id_pedido"],
            "canal": "csv",
            "data_pedido": pd.to_datetime(linha["data_hora"]),
            "email": str(linha["email"]).lower(),
            "slack": None,
            "nome_informado": linha["solicitante"],
            "texto": linha["texto"],
        }
        for _, linha in planilha.iterrows()
    ]


def ler_slack(base_dir):
    with open(
        os.path.join(base_dir, "pedidos", "slack_export.json"), encoding="utf-8"
    ) as arquivo:
        exportacao = json.load(arquivo)
    # o horário do Slack vem em UTC; o resto da base está no horário de Brasília
    return [
        {
            "id_pedido": mensagem["pedido_id"],
            "canal": "slack",
            "data_pedido": pd.to_datetime(float(mensagem["ts"]), unit="s")
            - pd.Timedelta(hours=3),
            "email": None,
            "slack": mensagem.get("user"),
            "nome_informado": mensagem.get("user_name"),
            "texto": mensagem["text"],
        }
        for mensagem in exportacao["messages"]
    ]


def ler_email(caminho):
    with open(caminho, "rb") as arquivo:
        mensagem = email.message_from_binary_file(arquivo, policy=email_policy.default)
    corpo = mensagem.get_body(preferencelist=("plain",)).get_content()
    linhas = [linha.strip() for linha in corpo.splitlines() if linha.strip()]
    # o pedido é a linha depois da saudação; assinatura (nome/área) fica de fora
    miolo = [
        linha
        for linha in linhas
        if not re.match(r"^(ol[aá]|obrigad|att|abs)", strip_accents(linha).lower())
    ]
    nome, endereco = parseaddr(mensagem["From"])
    return {
        "id_pedido": os.path.basename(caminho)[:-4],
        "canal": "email",
        "data_pedido": parsedate_to_datetime(mensagem["Date"]).replace(tzinfo=None),
        "email": endereco.lower(),
        "slack": None,
        "nome_informado": nome,
        "texto": miolo[0] if miolo else corpo,
    }


def ler_emails(base_dir):
    return [
        ler_email(caminho)
        for caminho in sorted(
            glob.glob(os.path.join(base_dir, "pedidos", "emails", "*.eml"))
        )
    ]


def ler_pedidos(base_dir):
    """Os três canais num DataFrame só, sempre com as mesmas colunas."""
    return pd.DataFrame(ler_csv(base_dir) + ler_slack(base_dir) + ler_emails(base_dir))
