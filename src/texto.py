"""Funções de texto usadas tanto no tratamento dos comprovantes quanto no agente.

Ficam aqui, na pasta de cima, para que `tratamento` e `agente` não precisem importar nada um do outro.
"""

import re
import unicodedata

# número do mês -> nome, para escrever a resposta ("Achei 2 pagamentos em março")
NOME_MES = {
    1: "janeiro",
    2: "fevereiro",
    3: "março",
    4: "abril",
    5: "maio",
    6: "junho",
    7: "julho",
    8: "agosto",
    9: "setembro",
    10: "outubro",
    11: "novembro",
    12: "dezembro",
}


def strip_accents(texto):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", str(texto))
        if unicodedata.category(c) != "Mn"
    )


# o caminho de volta, para ler o pedido ("de março" -> 3). Sem acento, porque o texto é comparado sem acento.
MESES = {strip_accents(nome): numero for numero, nome in NOME_MES.items()}


def norm_text(texto):
    texto = strip_accents(str(texto)).upper().strip()
    texto = re.sub(r"[^A-Z0-9\s&]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def norm_cnpj(valor):
    digitos = re.sub(r"\D", "", str(valor or ""))
    return digitos.zfill(14) if digitos else ""


def sem_sufixo(nome):
    """'BRISA SISTEMAS LTDA' -> 'BRISA SISTEMAS' (tira Ltda/ME/EPP/S.A. do fim)."""
    return re.sub(r"\s+(LTDA|ME|EPP|S A|SA)$", "", nome).strip()
