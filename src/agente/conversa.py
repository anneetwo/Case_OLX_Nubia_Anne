"""Memória de conversa da Selma.

Sem memória, cada mensagem é um pedido novo: se a Selma pergunta "qual a data?" e a pessoa responde
"foi em 10/03", a resposta não sabe de qual fornecedor se trata. A `Conversa` guarda duas coisas
entre uma mensagem e outra:

- os campos que a pessoa já informou (fornecedor, data, valor...), enquanto a Selma está esperando uma
  resposta dela. Quando a Selma envia ou escala, o assunto acabou e a próxima mensagem é um pedido novo;
- o histórico de mensagens com o LLM (formato do Pydantic AI), para o modelo também ver o que já foi dito.
  Ele é guardado por turno e só os últimos `MAX_TURNOS_LLM` turnos vão para o modelo. Quando a pessoa
  muda de assunto (outro fornecedor, ou folha no lugar de fornecedor), o histórico antigo é descartado,
  como já acontece com os campos.

Aqui uma classe faz sentido: ela carrega estado que muda ao longo da conversa e tem comportamento.

    conversa = Conversa(agente, canal="slack", slack="U123")
    conversa.enviar("preciso do comprovante da Vanguarda Tecnologia de março")   # -> pedir_informacao
    conversa.enviar("foi o de R$ 1.500,00")                                       # -> enviar
"""

from uuid import uuid4

import pandas as pd

from src.agente.decisao import mudou_de_assunto
from src.agente.memoria import MemoriaSQLite, chave_conversa
from src.agente.parametros import MAX_TURNOS_LLM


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
        self.turnos_llm: list[list[object]] = []  # mensagens do LLM em RAM, por turno
        self.decisoes: list[object] = []
        self.revisao_em_aberto = False
        self.memoria = memoria
        self.chave = None
        if memoria is not None:
            identidade = slack if canal == "slack" else (email or "").lower()
            self.chave = chave_conversa(canal, identidade or "", sessao or "")
            self.campos_em_aberto, self.revisao_em_aberto = memoria.carregar(self.chave)

    @property
    def historico_llm(self) -> list[object]:
        """Mensagens dos últimos turnos, na ordem. Corta por turno, nunca no meio de um, para
        não separar uma chamada de ferramenta da resposta dela."""
        return [m for turno in self.turnos_llm[-MAX_TURNOS_LLM:] for m in turno]

    def guardar_turno_llm(self, decisao, campos_anteriores):
        """Troca de assunto descarta o histórico antigo; o turno novo entra no lugar."""
        if campos_anteriores and mudou_de_assunto(
            decisao.get("info") or {}, campos_anteriores
        ):
            self.turnos_llm.clear()
        if decisao.get("mensagens_llm"):
            self.turnos_llm.append(list(decisao["mensagens_llm"]))
        del self.turnos_llm[:-MAX_TURNOS_LLM]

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
        campos_anteriores = self.campos_em_aberto
        self.guardar_turno_llm(decisao, campos_anteriores)
        esperando_resposta = decisao.get("acao") == "pedir_informacao"
        self.campos_em_aberto = decisao.get("info") if esperando_resposta else None
        self.revisao_em_aberto = bool(esperando_resposta and decisao.get("revisar"))
        if not esperando_resposta:
            self.turnos_llm.clear()
        if self.memoria is not None and self.chave is not None:
            self.memoria.salvar(
                self.chave, self.campos_em_aberto, self.revisao_em_aberto
            )
        self.decisoes.append(decisao)
        return decisao
