"""Memória de conversa da Selma.

Sem memória, cada mensagem é um pedido novo: se a Selma pergunta "qual a data?" e a pessoa responde
"foi em 10/03", a resposta não sabe de qual fornecedor se trata. A `Conversa` guarda duas coisas
entre uma mensagem e outra:

- os campos que a pessoa já informou (fornecedor, data, valor...), enquanto a Selma está esperando uma
  resposta dela. Quando a Selma envia ou escala, o assunto acabou e a próxima mensagem é um pedido novo;
- o histórico de mensagens com o LLM (formato do Pydantic AI), para o modelo também ver o que já foi dito.

Aqui uma classe faz sentido: ela carrega estado que muda ao longo da conversa e tem comportamento.

    conversa = Conversa(agente, canal="slack", slack="U123")
    conversa.enviar("preciso do comprovante da Vanguarda Tecnologia de março")   # -> pedir_informacao
    conversa.enviar("foi o de R$ 1.500,00")                                       # -> enviar

Persistência (https://pydantic.dev/docs/ai/core-concepts/message-history/ e .../persistence/): a memória
existe só enquanto o objeto `Conversa` existe. Para a conversa sobreviver entre uma mensagem do Slack e
outra (processos diferentes), `estado()` devolve um dicionário só com tipos de JSON, e
`Conversa.restaurar(agente, estado)` monta a conversa de volta. O histórico do LLM é convertido com o
`ModelMessagesTypeAdapter` do Pydantic AI, que é o formato que a documentação recomenda guardar.
Onde guardar (arquivo, banco, um `ConversationStore` do pydantic-ai-harness) fica fora deste projeto.
"""

from datetime import date

import pandas as pd
from pydantic_ai.messages import ModelMessagesTypeAdapter


def campos_para_json(campos):
    """A data vira texto ISO; o resto dos campos já é tipo de JSON."""
    if campos is None:
        return None
    return {nome: valor.isoformat() if isinstance(valor, date) else valor for nome, valor in campos.items()}


def campos_de_json(campos):
    if campos is None:
        return None
    data = campos.get("data")
    return {**campos, "data": date.fromisoformat(data) if data else None}


class Conversa:
    def __init__(self, agente, canal="slack", email=None, slack=None):
        self.agente = agente
        self.canal = canal
        self.email = email
        self.slack = slack
        self.campos_em_aberto = None  # o que a pessoa já disse e ainda está valendo
        self.historico_llm = []  # mensagens trocadas com o LLM (Pydantic AI)
        self.decisoes = []  # decisões desta sessão
        self.mensagens = 0  # mensagens já recebidas, contando as de antes de restaurar

    def enviar(self, texto, quando=None):
        """Manda uma mensagem da pessoa para a Selma e devolve a decisão."""
        pedido = {
            "id_pedido": f"CONVERSA-{self.mensagens + 1}",
            "canal": self.canal,
            "data_pedido": pd.Timestamp(quando) if quando else pd.Timestamp.now(),
            "email": self.email,
            "slack": self.slack,
            "nome_informado": "",
            "texto": texto,
        }
        decisao = self.agente.decidir(
            pedido, campos_anteriores=self.campos_em_aberto, historico_llm=self.historico_llm
        )
        self.historico_llm += decisao.get("mensagens_llm", [])
        esperando_resposta = decisao.get("acao") == "pedir_informacao"
        self.campos_em_aberto = decisao.get("info") if esperando_resposta else None
        self.decisoes.append(decisao)
        self.mensagens += 1
        return decisao

    def estado(self):
        """O que precisa ser guardado para continuar a conversa depois, só com tipos de JSON."""
        return {
            "canal": self.canal,
            "email": self.email,
            "slack": self.slack,
            "mensagens": self.mensagens,
            "campos_em_aberto": campos_para_json(self.campos_em_aberto),
            "historico_llm": ModelMessagesTypeAdapter.dump_python(self.historico_llm, mode="json"),
        }

    @classmethod
    def restaurar(cls, agente, estado):
        """Monta de volta uma conversa guardada com `estado()`."""
        conversa = cls(agente, canal=estado["canal"], email=estado["email"], slack=estado["slack"])
        conversa.campos_em_aberto = campos_de_json(estado["campos_em_aberto"])
        conversa.historico_llm = ModelMessagesTypeAdapter.validate_python(estado["historico_llm"])
        conversa.mensagens = estado["mensagens"]
        return conversa
