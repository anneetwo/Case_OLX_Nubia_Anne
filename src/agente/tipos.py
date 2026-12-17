"""Formato dos dados que circulam no agente.

São `TypedDict`: continuam sendo dicionários comuns (nada muda na execução nem no CSV), mas cada chave tem
nome e tipo declarados. Um editor ou o `mypy` avisam quando alguém escreve uma chave errada, como
`decisao["acoa"]`, em vez do erro aparecer só rodando.
"""

from datetime import date
from typing import Any, Literal, TypedDict

Acao = Literal["enviar", "pedir_informacao", "escalar"]
Origem = Literal["regras", "llm"]


class Campos(TypedDict):
    """O que foi entendido do texto do pedido (por regras ou pelo LLM)."""

    folha: bool
    valor: float | None
    valor_aprox: float | None  # "uns R$ 8,2 mil" -> 8.2
    data: date | None
    mes: int | None
    ano: int | None
    data_invalida: bool
    valor_invalido: bool
    fornecedor_txt: str | None
    relativa: str | None  # "ontem"


class CamposLidos(TypedDict, total=False):
    """Campos parciais que passaram pela validação do extrator."""

    folha: bool
    valor: float | None
    valor_aprox: float | None
    data: date | None
    mes: int | None
    ano: int | None
    fornecedor_txt: str | None
    data_invalida: bool
    valor_invalido: bool


def campos_vazios() -> Campos:
    return {
        "folha": False,
        "valor": None,
        "valor_aprox": None,
        "data": None,
        "mes": None,
        "ano": None,
        "data_invalida": False,
        "valor_invalido": False,
        "fornecedor_txt": None,
        "relativa": None,
    }


class Decisao(TypedDict, total=False):
    """A resposta da Selma a um pedido. As colunas do predicoes.csv saem daqui."""

    # sempre presentes
    id_pedido: str
    canal: str
    solicitante: str | None
    area: str | None
    fornecedor_txt: str | None
    match_fornecedor: str  # exato, sem_sufixo, apelido, aproximado, folha...
    extracao: Origem
    info: Campos
    acao: Acao
    motivo: str
    justificativa: str
    protocolo: str  # um protocolo, ou vários separados por " | " quando pergunta
    arquivo: str
    pagamento: Any  # a linha (pd.Series) do pagamento escolhido, ou None
    n_candidatos: int
    revisar: bool
    envio_automatico_permitido: bool  # indicador interno; não é execução do envio
    resposta_rascunho: str
    mensagens_llm: list[Any]  # mensagens do Pydantic AI, para a memória da conversa
    # só em alguns casos
    falta: str  # pedir_informacao: o que perguntar
    filtros: list[str]  # quais filtros sobraram candidatos (data, mes, valor...)
    candidatos: Any  # DataFrame com os candidatos, quando há mais de um
