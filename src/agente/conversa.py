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
import pandas as pd


class Conversa:
    def __init__(self, agente, canal="slack", email=None, slack=None):
        self.agente = agente
        self.canal = canal
        self.email = email
        self.slack = slack
        self.campos_em_aberto = None     # o que a pessoa já disse e ainda está valendo
        self.historico_llm = []          # mensagens trocadas com o LLM (Pydantic AI)
        self.decisoes = []

    def enviar(self, texto, quando=None):
        """Manda uma mensagem da pessoa para a Selma e devolve a decisão."""
        pedido = {"id_pedido": f"CONVERSA-{len(self.decisoes) + 1}", "canal": self.canal,
                  "data_pedido": pd.Timestamp(quando) if quando else pd.Timestamp.now(),
                  "email": self.email, "slack": self.slack, "nome_informado": "", "texto": texto}
        decisao = self.agente.decidir(pedido, campos_anteriores=self.campos_em_aberto,
                                      historico_llm=self.historico_llm)
        self.historico_llm += decisao.get("mensagens_llm", [])
        esperando_resposta = decisao.get("acao") == "pedir_informacao"
        self.campos_em_aberto = decisao.get("info") if esperando_resposta else None
        self.decisoes.append(decisao)
        return decisao
