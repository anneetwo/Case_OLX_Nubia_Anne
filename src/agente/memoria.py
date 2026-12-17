"""Persistência local do pedido pendente, sem mensagens brutas ou comprovantes."""

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from src.agente.tipos import Campos, campos_vazios


def chave_conversa(canal: str, identidade: str, sessao: str) -> str:
    if not identidade.strip() or not sessao.strip():
        raise ValueError("A memória exige identidade e sessão não vazias.")
    dados = json.dumps([canal, identidade, sessao], ensure_ascii=False)
    return hashlib.sha256(dados.encode()).hexdigest()


class MemoriaSQLite:
    """Uma linha por sessão pendente; acesso sequencial no protótipo local."""

    def __init__(self, caminho: str | Path):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.caminho)) as banco, banco:
            banco.execute(
                """CREATE TABLE IF NOT EXISTS pendentes (
                    chave TEXT PRIMARY KEY, campos TEXT NOT NULL,
                    revisar INTEGER NOT NULL, atualizado TEXT NOT NULL
                )"""
            )

    def carregar(self, chave: str) -> tuple[Campos | None, bool]:
        with closing(sqlite3.connect(self.caminho)) as banco:
            linha = banco.execute(
                "SELECT campos, revisar FROM pendentes WHERE chave = ?", (chave,)
            ).fetchone()
        if linha is None:
            return None, False
        campos = campos_vazios()
        campos.update(json.loads(linha[0]))
        if isinstance(campos["data"], str):
            campos["data"] = date.fromisoformat(campos["data"])
        return campos, bool(linha[1])

    def salvar(self, chave: str, campos: Campos | None, revisar: bool) -> None:
        with closing(sqlite3.connect(self.caminho)) as banco, banco:
            if campos is None:
                banco.execute("DELETE FROM pendentes WHERE chave = ?", (chave,))
                return
            dados = json.dumps(campos, default=lambda valor: valor.isoformat())
            banco.execute(
                """INSERT INTO pendentes VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(chave) DO UPDATE SET campos=excluded.campos,
                   revisar=excluded.revisar, atualizado=excluded.atualizado""",
                (chave, dados, int(revisar)),
            )
