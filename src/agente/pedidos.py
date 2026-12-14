"""Leitura dos 8.000 pedidos (CSV, Slack JSON e e-mails .eml) num formato único."""
import glob
import json
import os
import re
import email
from email import policy as email_policy
from email.utils import parsedate_to_datetime, parseaddr

import pandas as pd

from .texto import strip_accents

def ler_pedidos(base_dir):
    rows = []
    csv = pd.read_csv(os.path.join(base_dir, "pedidos", "pedidos.csv"))
    for _, r in csv.iterrows():
        rows.append({"id_pedido": r["id_pedido"], "canal": "csv",
                     "data_pedido": pd.to_datetime(r["data_hora"]), "email": str(r["email"]).lower(),
                     "slack": None, "nome_informado": r["solicitante"], "texto": r["texto"]})
    with open(os.path.join(base_dir, "pedidos", "slack_export.json"), encoding="utf-8") as f:
        sl = json.load(f)
    for m in sl["messages"]:
        rows.append({"id_pedido": m["pedido_id"], "canal": "slack",
                     "data_pedido": pd.to_datetime(float(m["ts"]), unit="s") - pd.Timedelta(hours=3),
                     "email": None, "slack": m.get("user"), "nome_informado": m.get("user_name"),
                     "texto": m["text"]})
    for p in sorted(glob.glob(os.path.join(base_dir, "pedidos", "emails", "*.eml"))):
        with open(p, "rb") as f:
            msg = email.message_from_binary_file(f, policy=email_policy.default)
        corpo = msg.get_body(preferencelist=("plain",)).get_content()
        linhas = [l.strip() for l in corpo.splitlines() if l.strip()]
        # o pedido é a linha depois da saudação; assinatura (nome/área) fica de fora
        miolo = [l for l in linhas if not re.match(r"^(ol[aá]|obrigad|att|abs)", strip_accents(l).lower())]
        nome, addr = parseaddr(msg["From"])
        rows.append({"id_pedido": os.path.basename(p)[:-4], "canal": "email",
                     "data_pedido": parsedate_to_datetime(msg["Date"]).replace(tzinfo=None),
                     "email": addr.lower(), "slack": None, "nome_informado": nome,
                     "texto": miolo[0] if miolo else corpo})
    return pd.DataFrame(rows)


