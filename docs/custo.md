# Custo

## Quanto gastei no exercício

Nada com API. As predições foram geradas só com regras. A comparação com o Gemini usa a camada gratuita do
Google AI Studio. O Claude, que usei como assistente, já estava na minha assinatura, e o Colab e o GitHub são gratuitos.

## Quanto custaria em produção

Os 8.000 pedidos da base são de 2 a 27 de novembro de 2026, então considerei 8.000 pedidos por mês.

Rodar tudo (ler os 175 arquivos, limpar 150 mil registros e responder 8.000 pedidos) leva uns 80 segundos num
computador comum. Numa máquina pequena de nuvem, rodando de hora em hora, isso dá poucos reais por mês.

Para o Gemini, olhei os preços oficiais em dezembro de 2026, por milhão de tokens. O `gemini-3.5-flash-lite` cobra
US$ 0,30 na entrada e US$ 2,50 na saída. O `gemini-3.8-flash` cobra US$ 0,75 e US$ 3,75 até 31/12/2026 e
passa para US$ 1,50 e US$ 7,50 em 2027. Cada pedido gasta uns 300 tokens de entrada e 60 de saída.

| Situação | Pedidos que passam pelo Gemini por mês | Flash-Lite | Flash (preço de 2027) |
|---|---|---|---|
| Como está hoje: Gemini só quando as regras não entendem (zero na base; conto 5% por segurança) | 400 | US$ 0,10 | US$ 0,36 |
| Gemini em todos os pedidos | 8.000 | US$ 1,92 | US$ 7,20 |

Mesmo no pior caso, fica abaixo de R$ 50 por mês, contando o dólar a R$ 6. O gasto com IA é muito pequeno perto do
tempo que as pessoas gastam hoje.

## O ganho de tempo

Considerei que alguém do financeiro leva 5 minutos para atender um pedido na mão (achar o arquivo certo, ver se a
pessoa pode receber e responder) e 1 minuto para conferir um envio marcado para revisão.

- Hoje: 8.000 pedidos × 5 minutos = cerca de 667 horas por mês.
- Com o agente: 2.002 pedidos escalados × 5 minutos = 167 horas, mais 432 revisões × 1 minuto = 7 horas.
  No total, cerca de 174 horas por mês.

A economia fica em torno de 490 horas por mês, ou 74%. É mais ou menos o trabalho de 3 pessoas em tempo integral.
Os pedidos escalados continuam com o financeiro, porque é isso que a política pede.

## Como deixar mais barato em produção

1. Continuar usando regras primeiro e o Gemini só quando precisar.
2. Guardar a resposta do Gemini para textos repetidos, para não perguntar duas vezes.
3. Usar a API em lote do Gemini quando for reprocessar muita coisa, que custa menos.
4. Com dados reais, usar a camada paga ou um modelo próprio, porque na gratuita o Google pode usar os dados.
5. No primeiro mês, acompanhar quantos pedidos caem no Gemini e quantos envios marcados as pessoas alteram, e ajustar a partir disso.
