# Parâmetros da Selma: o que o case pede e o que está previsto

Juntei num arquivo só, `src/agente/parametros.py`, todos os valores que controlam o agente. Assim, se a política
mudar (por exemplo, outra área passar a poder receber a folha), é só trocar um valor nesse arquivo, sem mexer na
lógica. Abaixo explico cada parâmetro, de onde ele veio e o que acontece se for mudado.

## As 3 ações e as 6 regras

| O que o case pede | Como o agente faz | Onde está |
|---|---|---|
| Enviar o comprovante quando há um único pagamento e a pessoa pode receber | Envia e escreve uma resposta curta com fornecedor, data e valor | `decisao.py`, `resposta.py` |
| Pedir informação quando o pedido não basta para achar o pagamento | Pergunta exatamente o que falta: data, valor ou os dois | `decisao.py` |
| Escalar quando não há comprovante ou a pessoa não tem permissão | Avisa que o financeiro vai responder | `decisao.py` |
| Regra 1: folha só para RH e Finanças | `CC_FOLHA = "CC-RH-02"` e `AREAS_FOLHA = ("RH", "Finanças")` | `parametros.py` |
| Regra 2: só a área dona do centro de custo recebe | A área dona vem da planilha `centros_de_custo.xlsx`. Sem centro de custo no comprovante, uso o padrão do fornecedor | `decisao.py`, `consolidacao.py` |
| Regra 3: mais de um pagamento possível, perguntar antes | Cópias consistentes são agrupadas por protocolo e a segunda via prevalece. Divergências materiais entre valor, CNPJ ou favorecido bloqueiam o envio e exigem confirmação. Protocolos distintos continuam gerando pergunta. | `consolidacao.py`, `decisao.py` |
| Regra 4: no máximo os 4 últimos dígitos da conta, sem código de barras | `DIGITOS_CONTA = 4`. Boleto não mostra nada | `parametros.py`, `resposta.py` |
| Regra 5: sem comprovante, escalar | Nunca aproximo um pagamento que não bate | `decisao.py` |
| Regra 6: sem informação mínima, perguntar | Pergunto data ou valor | `decisao.py` |
| Resposta de até 5 linhas | `MAX_LINHAS_RESPOSTA = 5` | `parametros.py` |

A área de quem pede vem sempre do cadastro de solicitantes (pelo e-mail ou pelo ID do Slack), nunca do que a
pessoa escreve no pedido. Quem não está no cadastro é escalado.

## Parâmetros que eu escolhi

Esses o case não define. Escolhi os valores e conferi nos 200 pedidos do treino.

| Parâmetro | Valor | Para que serve | Se aumentar | Se diminuir |
|---|---|---|---|---|
| `CORTE_FUZZY` | 88 | Nota mínima para aceitar um nome com erro de digitação ("Vaguarda" = "Vanguarda") | Mais pedidos vão para escalar por não achar o fornecedor | Mais risco de confundir fornecedores |
| `CORTE_PALAVRA` | 75 | Compara palavra por palavra, para "Oásis Comércio" não virar "Cais Comércio" | Mais rígido com erro de digitação | Volta o risco de trocar fornecedor |
| `TOLERANCIA_VALOR` | R$ 0,01 | Diferença máxima para dizer que o valor bate | Pode juntar pagamentos diferentes | Arredondamentos deixam de bater |
| `TOLERANCIA_MIL` | 0,0501 mil | Para "uns R$ 8,2 mil", aceita de R$ 8.149,90 a R$ 8.250,10 | Mais candidatos, mais perguntas | Valores arredondados deixam de bater |

Todo envio em que o nome do fornecedor foi reconhecido por aproximação sai marcado para revisão humana
(`revisar = True`). Nos 8.000 pedidos isso aconteceu 432 vezes.

## Travas de segurança

| Parâmetro | Valor | Para que serve |
|---|---|---|
| `MAX_TEXTO_LLM` | 1.000 caracteres | Limite do texto do pedido que pode ir para o Gemini |
| `MAX_NOME` | 80 caracteres | Limite do nome de fornecedor que volta na resposta |
| `MAX_TURNOS_LLM` | 5 turnos | Turnos da conversa que o LLM revê; troca de assunto descarta o histórico |

## O que muda sem mexer em código

Essas configurações ficam em variáveis de ambiente. Nenhuma chave fica no código nem no repositório.

| Variável | Padrão | Para que serve |
|---|---|---|
| `GEMINI_API_KEY` | vazia | Liga o Gemini como rede de segurança. Sem ela, o agente roda só com regras |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Troca o modelo do Gemini |
| `OLX_LLM` | automático | `ollama` usa um modelo local, `nenhum` desliga o LLM |
| `OLX_LLM_MODEL` | `qwen2.5:3b` | Modelo do Ollama |
| `OLX_LLM_URL` | `http://localhost:11434/v1` | Endereço do Ollama (a interface compatível com OpenAI, que o Pydantic AI usa) |

Na linha de comando, `python executar.py --base <pasta> --saida <pasta>` muda onde fica a base e onde saem os
resultados.

## O que o agente decidiu nos 8.000 pedidos

| Motivo | Pedidos | Ação |
|---|---|---|
| Pagamento único, solicitante da área dona | 3.700 | enviar |
| Folha pedida por RH ou Finanças | 300 | enviar |
| Mais de um pagamento possível | 1.998 | pedir informação |
| Solicitante de outra área (regra 2) | 1.000 | escalar |
| Nenhum comprovante encontrado (regra 5) | 802 | escalar |
| Folha pedida por outra área (regra 1) | 200 | escalar |

## O que eu recomendo antes de mudar um parâmetro

1. Mudar só um valor por vez, em `src/agente/parametros.py`.
2. Rodar `python -m pytest testes` e `python executar.py`.
3. Olhar a linha "envios indevidos" do treino. Ela tem que continuar em 0.
4. Comparar o novo `predicoes.csv` com o anterior e conferir na mão uma amostra do que mudou.


## Nota da revisão

A extração usa o ano da solicitação quando não explícito e inclui o ano no filtro de mês; datas inválidas pedem confirmação. O ano 2026 da consolidação é específico da base do desafio.


### Tratamento de vias com divergência

A segunda via prevalece quando os registros são cópias consistentes do mesmo pagamento.
A consolidação verifica divergências materiais entre arquivos com o mesmo protocolo: valores,
CNPJs ou nomes de favorecido diferentes. Nesses casos, marca `duplicidade_conflitante`;
a Selma não escolhe um arquivo nem libera o envio. O pedido fica em `pedir_informacao`,
com revisão obrigatória. A comparação normaliza CNPJ e nome antes de verificar divergências.
A quantidade de conflitos na base privada ainda precisa ser medida e revisada antes de implantação.
