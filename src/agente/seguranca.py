"""Travas de segurança do agente.

Ficam separadas da decisão de propósito. Mesmo que alguém mude uma regra em `decisao.py`, ou que
o texto do pedido tente enganar o agente, estas funções conferem tudo de novo antes de sair qualquer coisa:

- `trava_final`: refaz as checagens das regras 1, 2 e 4 em cima do resultado. Se algo não bater,
  o envio vira escalar e vai para uma pessoa.
- `resposta_segura`: procura na resposta qualquer número que pareça conta, CPF/CNPJ ou código de barras.
- `limpar_texto_pedido`: limpa o pedaço do texto do pedido que volta na resposta (nome do fornecedor).
- `preparar_para_llm`: o que vai para o Gemini é só o texto do pedido, com números longos e e-mails
  trocados por marcadores e com tamanho limitado.
- `csv_seguro`: impede que uma célula vire fórmula quando alguém abre o CSV no Excel.
"""

import re

import pandas as pd

from .parametros import AREAS_FOLHA, CC_FOLHA, MAX_NOME, MAX_TEXTO_LLM
from .tipos import Decisao

MIN_DIGITOS_DOCUMENTO = 9  # 9 dígitos ou mais seguidos parecem conta, CPF ou CNPJ

# CPF (123.456.789-09 ou só 123.456.789) e CNPJ (12.345.678/0001-90) formatados com pontos.
# Valor em reais não casa: "1.292.830,71" começa com 1 dígito e "123.456.789,00" tem centavos.
RE_CPF = re.compile(r"(?<![\d.])\d{3}\.\d{3}\.\d{3}(?:-\d{2})?(?![\d.]|,\d)")
RE_CNPJ = re.compile(r"(?<![\d.])\d{2}\.\d{3}\.\d{3}/\d{4}")


def tem_documento_formatado(texto) -> bool:
    return bool(RE_CPF.search(texto) or RE_CNPJ.search(texto))


def limpar_texto_pedido(s, maximo=MAX_NOME):
    """Deixa só letras, números, espaço e pontuação comum. Corta no tamanho máximo."""
    if not s:
        return ""
    s = re.sub(r"[^\w\s&.,'/()-]", " ", str(s))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:maximo].strip()


def preparar_para_llm(texto):
    """Antes de mandar para fora: tira e-mails e números longos (conta, CPF, código de barras)."""
    t = str(texto or "")[:MAX_TEXTO_LLM]
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[e-mail]", t)
    t = re.sub(
        r"\d[\d\s./-]{7,}\d",
        lambda m: m.group(0) if _eh_valor_ou_data(m.group(0)) else "[número]",
        t,
    )
    return t


def _eh_valor_ou_data(trecho):
    t = trecho.strip()
    if tem_documento_formatado(t):
        return False
    return bool(
        re.fullmatch(r"\d{1,3}(\.\d{3})+", t)
        or re.fullmatch(r"\d{1,2}/\d{1,2}(/\d{2,4})?", t)
        or re.fullmatch(r"20\d{2}-\d{2}-\d{2}", t)
    )


def resposta_segura(texto, protocolo=""):
    """False se a resposta tiver algo que pareça conta inteira, CPF/CNPJ ou código de barras (regra 4)."""
    t = str(texto or "")
    for p in str(protocolo or "").split("|"):
        if p.strip():
            t = t.replace(p.strip(), "")
    if re.search(r"\d{5,}", t) or tem_documento_formatado(t):
        return False
    for trecho in re.findall(r"\d[\d/\s-]*\d", t):
        if len(re.sub(r"\D", "", trecho)) >= MIN_DIGITOS_DOCUMENTO:
            return False
    return "BOL" not in t.upper().replace("BOLETO", "")


def pode_receber(area, cc, cc_area):
    """Regras 1 e 2, escritas de novo de forma independente."""
    if not area or not cc:
        return False
    if cc == CC_FOLHA:
        return area in AREAS_FOLHA
    return cc_area.get(cc) == area


def protocolo_unico(out: Decisao) -> bool:
    protocolo = out.get("protocolo")
    return bool(protocolo) and "|" not in str(protocolo)


def cc_com_evidencia(pg) -> bool:
    """CC adivinhado (por frequência ou nome parecido) não autoriza envio."""
    padrao = (
        "comprovante" if pg.get("cc_norm") == pg["cc_resolvido"] else "desconhecido"
    )
    return pg.get("cc_origem", padrao) not in ORIGENS_SEM_EVIDENCIA


def arquivo_confere(out: Decisao, pg) -> bool:
    return not out.get("arquivo") or str(out["arquivo"]) == str(pg["arquivo"])


ORIGENS_SEM_EVIDENCIA = ("frequencia", "cadastro_aproximado", "desconhecido")

# Cada checagem: (função que devolve True se está certo, motivo do bloqueio).
# A primeira que falhar bloqueia o envio.
CHECAGENS = (
    (
        lambda out, pg, cc_area: cc_com_evidencia(pg),
        "centro de custo sem evidência suficiente",
    ),
    (
        lambda out, pg, cc_area: str(out.get("protocolo")) == str(pg["protocolo"]),
        "protocolo divergente do pagamento selecionado",
    ),
    (
        lambda out, pg, cc_area: arquivo_confere(out, pg),
        "arquivo divergente do pagamento selecionado",
    ),
    (
        lambda out, pg, cc_area: pode_receber(
            out.get("area"), pg["cc_resolvido"], cc_area
        ),
        "solicitante sem permissão para este centro de custo",
    ),
    (
        lambda out, pg, cc_area: resposta_segura(
            out.get("resposta_rascunho"), out.get("protocolo")
        ),
        "resposta com número que parece conta ou código de barras",
    ),
)


def trava_final(out: Decisao, cc_area: dict[str, str]) -> str | None:
    """Última conferência antes de um envio. Devolve o motivo do bloqueio, ou None se
    está tudo certo."""
    if out.get("acao") != "enviar":
        return None
    pg = out.get("pagamento")
    if pg is None or not protocolo_unico(out):
        return "envio sem um pagamento único"
    for confere, motivo in CHECAGENS:
        if not confere(out, pg, cc_area):
            return motivo
    return None


def csv_seguro(df):
    """Células que começam com = + - @ viram texto (evita fórmula ao abrir no Excel)."""
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_object_dtype(df[c]) or pd.api.types.is_string_dtype(df[c]):
            df[c] = df[c].map(
                lambda v: (
                    "'" + v
                    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r")
                    else v
                )
            )
    return df
