# Estimativa de custo

## Custo do exercício

| Item | Custo |
|---|---|
| APIs de LLM para gerar as predições | **R$ 0,00**. As predições foram geradas só com regras. |
| Gemini para a comparação opcional (200 chamadas) | R$ 0,00 na camada gratuita do Google AI Studio |
| Claude (assistente de código) | R$ 0,00 adicional, coberto pela assinatura que já existia |
| Google Colab e GitHub | R$ 0,00 |

## Projeção em produção

**Volume.** Os 8.000 pedidos da base têm datas de 2 a 27 de novembro de 2026. A premissa é de **8.000 pedidos por mês**.

**Processamento.** O pipeline inteiro (ler 175 arquivos, tratar 150 mil registros e decidir 8.000 pedidos) leva cerca
de 80 segundos numa máquina comum. Rodando a cada hora numa máquina pequena de nuvem, o custo fica em poucos reais por mês.

**LLM.** Preços oficiais do Gemini por 1 milhão de tokens, consultados em dezembro de 2026: `gemini-3.5-flash-lite` cobra
US$ 0,30 na entrada e US$ 2,50 na saída; `gemini-3.8-flash` cobra US$ 0,75 e US$ 3,75 até 31/12/2026 e US$ 1,50 e
US$ 7,50 a partir de 2027. Cada extração usa cerca de 300 tokens de entrada e 60 de saída.

| Cenário | Chamadas por mês | Flash-Lite | Flash (preço de 2027) |
|---|---|---|---|
| Como está: LLM só quando as regras não entendem (0% na base do case; 5% como folga) | 400 | US$ 0,10 | US$ 0,36 |
| LLM em todos os pedidos | 8.000 | US$ 1,92 | US$ 7,20 |

Mesmo no pior cenário, são menos de R$ 50 por mês (com câmbio de R$ 6 por dólar). **O custo de LLM é irrelevante perto do
custo do tempo das pessoas**, que é onde está o ganho.

## Tempo das pessoas (onde está o valor)

Premissas: uma pessoa do financeiro leva **5 minutos** por pedido feito à mão (achar o arquivo certo entre 175, conferir
permissão, responder) e **1 minuto** para revisar um envio marcado.

| | Hoje, à mão | Com o agente |
|---|---|---|
| Pedidos tratados por pessoas | 8.000 × 5 min = **667 h/mês** | 2.002 escalados × 5 min = 167 h |
| Revisão de envios marcados | — | 432 × 1 min = 7 h |
| Total | **667 h/mês** | **174 h/mês** |

Economia estimada de **cerca de 490 horas por mês (74%)**, o equivalente a uns 3 analistas em tempo integral. Os
escalados continuam com as pessoas porque é o que a política manda.

## Otimizações para produção

1. Regras primeiro, LLM só como reserva (já é assim).
2. Guardar em cache as extrações de textos repetidos.
3. Usar a API em lote do Gemini para reprocessamentos, que custa menos que a chamada normal.
4. Com dados reais, usar a camada paga ou um modelo local: na camada gratuita o Google pode usar os dados enviados.
5. Medir no primeiro mês quantos pedidos caem no LLM e quantos envios marcados os revisores alteram, para recalibrar.
