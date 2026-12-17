"""Parâmetros do agente, num lugar só.

Tudo o que alguém do financeiro pode querer ajustar sem mexer na lógica fica aqui. Cada valor diz de
onde veio: da política do case, de uma decisão minha conferida no treino, ou de uma trava de segurança.
O que pode mudar sem mexer em código (chave e modelo do LLM) vem de variáveis de ambiente, em `llm.py`.
A explicação completa, com o que o case pede e o que está previsto, está em `docs/parametros.md`.
"""

# --- Política de atendimento (vem do case; mudar aqui muda a política) --------------------------
CC_FOLHA = "CC-RH-02"  # regra 1: centro de custo da folha de pagamento
AREAS_FOLHA = ("RH", "Finanças")  # regra 1: únicas áreas que podem receber a folha
DIGITOS_CONTA = 4  # regra 4: no máximo os 4 últimos dígitos da conta
MAX_LINHAS_RESPOSTA = 5  # formato da resposta: até 5 linhas

# --- Como o agente acha o pagamento (minhas escolhas, conferidas nos 200 pedidos do treino) -----
CORTE_FUZZY = (
    88  # nota mínima (0-100) para aceitar um nome de fornecedor com erro de digitação
)
CORTE_PALAVRA = 75  # nota mínima palavra a palavra, para "Oásis" não virar "Cais"
TOLERANCIA_VALOR = 0.01  # diferença máxima, em reais, para dizer que o valor bate
TOLERANCIA_MIL = 0.0501  # "uns R$ 8,2 mil": aceita de R$ 8.149,90 a R$ 8.250,10

# --- Travas de segurança --------------------------------------------------------------------------
MAX_TEXTO_LLM = 1000  # caracteres do pedido que podem ir para o LLM
MAX_NOME = 80  # tamanho máximo do nome de fornecedor que volta na resposta
MAX_TURNOS_LLM = 5  # turnos da conversa que o LLM revê; mais que isso só gasta tokens
