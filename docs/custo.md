# Custo e tempo

Esta documentação separa três coisas: o gasto efetivo no exercício, as estimativas de infraestrutura/API para produção e a simulação de esforço operacional. **Economias e tempos projetados são estimativas baseadas nas premissas abaixo, não resultados já medidos em produção.**


## 1. Gasto efetivo no exercício

Nada com API. As predições foram geradas só com regras. A rodada real com o Gemini nos 200 pedidos do treino
(cerca de 350 chamadas, contando as refeitas) usou a camada gratuita do Google AI Studio. O Claude, que usei como assistente, já estava na minha assinatura, e o Colab e o GitHub são gratuitos.

## 2. Estimativa de custo em produção

Os 8.000 pedidos da base são de 2 a 27 de novembro de 2026, então considerei 8.000 pedidos por mês.

Rodar tudo (ler os 175 arquivos, limpar 150 mil registros e responder 8.000 pedidos) leva uns 80 segundos num
computador comum. Numa máquina pequena de nuvem, rodando de hora em hora, isso dá poucos reais por mês.

Para o Gemini, olhei os preços oficiais em dezembro de 2026, por milhão de tokens. O `gemini-3.5-flash-lite` cobra
US$ 0,30 na entrada e US$ 2,50 na saída. O `gemini-3.8-flash` cobra US$ 0,75 e US$ 3,75 até 31/12/2026 e
passa para US$ 1,50 e US$ 7,50 em 2027. Na rodada real com o Gemini, cada pedido gastou em média 243 tokens de
entrada e 65 de saída, segundo a própria API (`usageMetadata`).

| Situação | Pedidos que passam pelo Gemini por mês | Flash-Lite | Flash (preço de 2027) |
|---|---|---|---|
| Como está hoje: Gemini só quando as regras não entendem (zero na base; conto 5% por segurança) | 400 | US$ 0,09 | US$ 0,34 |
| Gemini em todos os pedidos | 8.000 | US$ 1,88 | US$ 6,82 |

Mesmo no pior caso, fica abaixo de R$ 50 por mês, contando o dólar a R$ 6 (uns R$ 41). Nas contas abaixo mantive
R$ 43, a estimativa que eu tinha feito antes da rodada real, porque ela fica um pouco acima do medido. O gasto com IA é muito pequeno perto do
tempo que as pessoas gastam hoje.

## 3. Tempo de espera de quem solicita

Esta é a parte que mais muda para quem está do outro lado. Pensei em alguém de Marketing, de Tech ou de qualquer
outra área que precisa de um comprovante: hoje a pessoa manda o pedido e espera alguém do financeiro ter tempo
de procurar. Com o agente, a maior parte das respostas sai na hora.

### Premissas (em horas úteis, 1 dia útil = 8 horas)

| Premissa | Hoje | Com o agente |
|---|---|---|
| Até alguém olhar o pedido | 1 dia útil na fila do financeiro | até 1 hora, porque o agente roda de hora em hora |
| Envio que o agente marca para revisão | não existe | mais 4 horas, alguém confere no mesmo dia |
| Pedido que precisa de mais informação | fila, a pessoa responde em 2 horas, fila de novo | o agente pergunta na hora, a pessoa responde em 2 horas, o agente responde |
| Pedido escalado | fila mais 1 dia útil de análise | igual a hoje. Considerei que não melhora, para não exagerar |

Os tempos de fila e de análise são estimativas minhas. A quantidade de cada tipo de pedido vem do resultado do
agente na base inteira (`resultados/predicoes_detalhado.csv`).

### Por tipo de resposta

| Tipo de resposta | Pedidos | Hoje | Com o agente |
|---|---|---|---|
| Envio direto | 3.564 | 1 dia útil | até 1 hora |
| Envio com revisão | 436 | 1 dia útil | 5 horas |
| Pede mais informação | 1.998 | 2,2 dias úteis | 4 horas |
| Escalado | 2.002 | 2 dias úteis | 2 dias úteis |

### Por área de quem pede

| Área | Pedidos | Espera média hoje | Com o agente | Respondidos em menos de 1 dia útil, hoje | Com o agente |
|---|---|---|---|---|---|
| Comercial | 1.216 | 1,6 dia útil | 5,8 h | 0% | 75% |
| Facilities | 927 | 1,6 dia útil | 5,8 h | 0% | 75% |
| Finanças | 170 | 1,1 dia útil | 3,2 h | 0% | 85% |
| Jurídico | 1.002 | 1,6 dia útil | 5,7 h | 0% | 75% |
| Marketing | 1.362 | 1,6 dia útil | 5,9 h | 0% | 74% |
| Produtos | 970 | 1,6 dia útil | 5,9 h | 0% | 75% |
| RH | 1.091 | 1,5 dia útil | 5,2 h | 0% | 78% |
| Tech | 1.262 | 1,6 dia útil | 6 h | 0% | 73% |
| **Todas** | **8.000** | **1,6 dia útil** | **5,7 h** | **0%** | **75%** |

Em resumo: hoje a pessoa espera, em média, um dia e meio de trabalho. Com o agente, 3 em cada 4 pedidos são
resolvidos no mesmo dia, e quase metade (os envios diretos) em até 1 hora. A média com o agente ainda fica em
quase 6 horas só por causa dos escalados, que continuam com uma pessoa de propósito.

O "0%" de hoje vem da premissa de 1 dia útil de fila. Se o financeiro hoje responde mais rápido que isso, dá para
trocar o valor no topo do `scripts/simular_custo.py` e rodar de novo.

## 4. Comparação do trabalho manual com o agente

Fiz uma simulação simples para comparar o processo de hoje, em que alguém do financeiro atende cada pedido, com o
processo usando o agente. Dá para refazer as contas com outras premissas:

```
python scripts/simular_custo.py                      # premissas abaixo
python scripts/simular_custo.py --salario 6000 --pedidos 10000
```

### Premissas

| Premissa | Valor | De onde tirei |
|---|---|---|
| Pedidos por mês | 8.000 | A base do case tem 8.000 pedidos entre 2 e 27/11/2026 |
| Tempo de um pedido feito na mão | 3, 5 ou 8 minutos (três cenários) | Estimativa minha: ler o pedido, achar o pagamento em 175 arquivos, ver se a pessoa pode receber, mascarar a conta e responder |
| Salário de um analista financeiro pleno | R$ 5.000 por mês | Média do Glassdoor citada pela [Toexceed (out/2026)](https://toexceed.com.br/blog/2026/10/05/analista-financeiro-pleno-salario-funcoes-e-quanto-ganha-no-brasil/) |
| Custo total para a empresa | 1,7 × o salário | Encargos CLT e benefícios em empresa do Lucro Presumido ou Real, segundo o [Valor Final](https://valorfinal.com.br/guia/custo-funcionario) |
| Horas trabalhadas por mês | 168 | 21 dias úteis de 8 horas |
| Custo da hora do analista | cerca de R$ 51 | R$ 5.000 × 1,7 ÷ 168 |
| Pedidos que continuam com uma pessoa | 2.002 escalados | Resultado do agente na base inteira. A política manda escalar esses casos |
| Envios marcados para revisão | 436, a 1 minuto cada | Resultado do agente (fornecedor aproximado, data corrigida, valor suspeito ou Gemini) |
| Manutenção do agente | 16 horas por mês a R$ 80/h | Estimativa minha: acompanhar os números, ajustar regras e cadastros |
| API do Gemini | R$ 43 por mês | Pior caso da tabela acima (Flash, preço de 2027, em todos os pedidos) com dólar a R$ 6 |
| Nuvem | R$ 50 por mês | Máquina pequena rodando de hora em hora |
| Construção do agente | 80 horas a R$ 80/h, cerca de R$ 6.400, uma vez só | Estimativa minha |

Com isso, o agente tem um custo fixo de cerca de R$ 1.373 por mês (manutenção R$ 1.280, API R$ 43 e nuvem R$ 50).

### Tempo

| Cenário | Minutos por pedido | Horas na mão | Horas com agente | Horas economizadas | Pessoas liberadas |
|---|---|---|---|---|---|
| Rápido | 3 | 400 h | 107 h | 293 h (73%) | 1,7 |
| Médio | 5 | 667 h | 174 h | 493 h (74%) | 2,9 |
| Lento | 8 | 1.067 h | 274 h | 792 h (74%) | 4,7 |

Com o agente, as horas que sobram são dos pedidos escalados e das revisões. Os outros 5.562 pedidos (envios sem revisão e pedidos de mais informação) podem ter o rascunho preparado automaticamente.

### Dinheiro

| Cenário | Custo na mão por mês | Custo com agente por mês | Economia por mês | Economia por ano | A construção se paga em |
|---|---|---|---|---|---|
| Rápido | R$ 20.238 | R$ 6.805 | R$ 13.433 | R$ 161.192 | 14 dias |
| Médio | R$ 33.730 | R$ 10.182 | R$ 23.548 | R$ 282.580 | 8 dias |
| Lento | R$ 53.968 | R$ 15.246 | R$ 38.722 | R$ 464.662 | 5 dias |

### O que eu tiro disso

- Em qualquer cenário o agente corta cerca de três quartos do trabalho manual. No cenário médio são quase
  500 horas por mês, o trabalho de umas 3 pessoas, que podem cuidar dos casos difíceis em vez de procurar arquivo.
- A API é a menor parte da conta. O que mais pesa no custo do agente são as pessoas que continuam atendendo os
  escalados, e isso é de propósito, porque a política pede um humano nesses casos.
- Mesmo dobrando a manutenção ou o custo da API, a economia continua acima de R$ 10 mil por mês.
- Tem um ganho que não entra na conta: o agente responde na hora, segue as 6 regras sempre do mesmo jeito e não
  esquece de mascarar a conta. Na mão, com 8.000 pedidos, erro de política acaba acontecendo.
- Os números são estimativas. O jeito certo de confirmar é medir por umas semanas quanto tempo o time leva hoje
  por pedido e rodar o script com esse valor.

## 5. Possíveis otimizações em produção

1. Continuar usando regras primeiro e o Gemini só quando precisar.
2. Guardar a resposta do Gemini para textos repetidos, para não perguntar duas vezes.
3. Usar a API em lote do Gemini quando for reprocessar muita coisa, que custa menos.
4. Com dados reais, usar a camada paga ou um modelo próprio, porque na gratuita o Google pode usar os dados.
5. No primeiro mês, acompanhar quantos pedidos caem no Gemini e quantos envios marcados as pessoas alteram, e ajustar a partir disso.


## Nota da revisão

A revisão de 16/12/2026 confirmou 2.002 escalados e 436 envios sujeitos à revisão em 8.000 pedidos. As tabelas foram recalculadas com as mesmas premissas de tempo e custo; não representam economia já realizada. Os preços e medições anteriores da API são históricos e não foram revalidados nesta rodada.
