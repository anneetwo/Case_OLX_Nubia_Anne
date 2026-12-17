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
"""

from uuid import uuid4

import pandas as pd

from src.agente.memoria import MemoriaSQLite, chave_conversa


class Conversa:
    def __init__(
        self,
        agente,
        canal="slack",
        email=None,
        slack=None,
        *,
        memoria: MemoriaSQLite | None = None,
        sessao: str | None = None,
    ):
        self.agente = agente
        self.canal = canal
        self.email = email
        self.slack = slack
        self.campos_em_aberto = None  # o que a pessoa já disse e ainda está valendo
        self.historico_llm: list[object] = []  # histórico do LLM em RAM
        self.decisoes: list[object] = []
        self.revisao_em_aberto = False
        self.memoria = memoria
        self.chave = None
        if memoria is not None:
            identidade = slack if canal == "slack" else (email or "").lower()
            self.chave = chave_conversa(canal, identidade or "", sessao or "")
            self.campos_em_aberto, self.revisao_em_aberto = memoria.carregar(self.chave)

    def enviar(self, texto, quando=None):
        """Manda uma mensagem da pessoa para a Selma e devolve a decisão."""
        pedido = {
            "id_pedido": f"CONVERSA-{uuid4().hex}",
            "canal": self.canal,
            "data_pedido": pd.Timestamp(quando) if quando else pd.Timestamp.now(),
            "email": self.email,
            "slack": self.slack,
            "nome_informado": "",
            "texto": texto,
        }
        decisao = self.agente.decidir(
            pedido,
            campos_anteriores=self.campos_em_aberto,
            historico_llm=self.historico_llm,
            revisao_anterior=self.revisao_em_aberto,
        )
        self.historico_llm += decisao.get("mensagens_llm", [])
        esperando_resposta = decisao.get("acao") == "pedir_informacao"
        self.campos_em_aberto = decisao.get("info") if esperando_resposta else None
        self.revisao_em_aberto = bool(esperando_resposta and decisao.get("revisar"))
        if not esperando_resposta:
            self.historico_llm.clear()
        if self.memoria is not None and self.chave is not None:
            self.memoria.salvar(
                self.chave, self.campos_em_aberto, self.revisao_em_aberto
            )
        self.decisoes.append(decisao)
        return decisao
