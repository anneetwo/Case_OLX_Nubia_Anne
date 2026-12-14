"""Utilitários de texto compartilhados pelo agente."""
import re
import unicodedata

MESES = {"janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
         "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}
NOME_MES = {1: "janeiro", 2: "fevereiro", 3: "março", 4: "abril", 5: "maio", 6: "junho", 7: "julho",
            8: "agosto", 9: "setembro", 10: "outubro", 11: "novembro", 12: "dezembro"}


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn")


def norm_text(s):
    s = strip_accents(str(s)).upper().strip()
    s = re.sub(r"[^A-Z0-9\s&]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sem_sufixo(n):
    """'BRISA SISTEMAS LTDA' -> 'BRISA SISTEMAS' (tira Ltda/ME/EPP/S.A. do fim)."""
    return re.sub(r"\s+(LTDA|ME|EPP|S A|SA)$", "", n).strip()
