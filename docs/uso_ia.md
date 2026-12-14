# Registro do uso de IA

## Ferramentas

| Ferramenta | Para quê | Custo |
|---|---|---|
| Claude (Anthropic), em conversa | Revisar o notebook de dados, propor e escrever o agente, os testes e os documentos | Assinatura que eu já tinha (R$ 0 adicional) |
| Gemini (Google), via API | Extração opcional no agente (`src/agente/llm.py`) e comparação com as regras (`scripts/comparar_llm.py`) | Camada gratuita do Google AI Studio |
| Google Colab | Rodar os notebooks | Gratuito |

> Anne: complete esta tabela com o que mais você usou (por exemplo, o app do Gemini Pro para tirar dúvidas).

## Como trabalhei

1. Fiz sozinha a primeira etapa (leitura e limpeza dos dados) no notebook 03.
2. Pedi ao Claude uma revisão crítica dessa etapa, conferindo contra o gabarito de treino.
3. Pedi o agente da segunda etapa, explicado passo a passo, e revisei cada decisão.
4. Rodei os testes e o pipeline completo para conferir os números antes de aceitar.

## Principais prompts (resumidos)

- "Vê se está tudo certo na primeira etapa do meu notebook, para depois fazermos o agente."
- "Você olhou bem o que o case pede?" (pedi a lista de todos os entregáveis e critérios)
- "O case fornece API ou eu vou ter que custear?"
- "Quero o melhor. Faça e me explique direitinho passo a passo." (agente, testes, documentos e apresentação)
- "Lembrando que eu tenho Gemini Pro." (troca do LLM local pelo Gemini)

## O que foi aceito, ajustado ou rejeitado

| Sugestão ou resultado da IA | Decisão | Por quê |
|---|---|---|
| Parar de descartar registros com data ou valor inválidos (3.635 pagamentos reais) | Aceito | Conferido: 3 deles são candidatos no gabarito. |
| Corrigir datas pelo protocolo vizinho | Aceito depois de conferir | Verificado que em 142.997 pagamentos com data válida nenhum protocolo maior tem data anterior. |
| Corrigir automaticamente os valores que parecem estar em centavos | Rejeitado | Não dá para ter certeza; ficou só a marcação e a revisão humana. |
| Usar um LLM para decidir a ação de cada pedido | Rejeitado | Permissão (regras 1 e 2) tem que ser determinística e auditável; enviar para quem não pode é o erro mais grave. |
| Usar o LLM para escrever a resposta | Rejeitado | Modelos de texto garantem a regra 4 (conta mascarada) e as 5 linhas. |
| LLM só como reserva na extração, com saída validada e revisão humana | Aceito | Custo quase zero e protege contra frases novas. |
| Aceitar nome de fornecedor parecido só pela nota geral (≥ 88) | Rejeitado depois de testar | Fornecedor inexistente "Oásis Comércio" casava com "Cais Comércio". Passou a exigir semelhança palavra por palavra. |
| Mostrar ao solicitante as datas e os valores dos candidatos ao pedir informação | Rejeitado | Ainda não se sabe se a pessoa pode ver esses pagamentos. |
| Colunas do `predicoes.csv` em minúsculas | Aceito | A página do case escreve com maiúscula, mas manda seguir o CSV de treino, que é minúsculo. |

## Erros da IA que os testes pegaram

- Um teste da IA esperava que o serial do Excel 46054 fosse 30/01/2026; o certo é 01/02/2026. O teste foi corrigido.
- Na primeira versão, a marca de revisão humana dos pedidos extraídos pelo LLM era apagada quando o pedido virava
  `enviar`. O teste `test_llm_so_entra_quando_as_regras_nao_acham_nada` pegou, e o código foi corrigido.

## O que eu revisei manualmente

- Os números do relatório de qualidade de dados, rodando o pipeline de novo.
- A acurácia no treino (`resultados/avaliacao_treino.md`) e uma amostra das respostas rascunho.
- Que nenhuma resposta mostra conta completa ou código de barras (teste `test_regra_4...`).
