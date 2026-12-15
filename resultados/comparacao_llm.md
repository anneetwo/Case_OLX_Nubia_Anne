# Gemini x regras nos 200 pedidos do treino

Rodada real com a API do Gemini (Google AI Studio, camada gratuita), em 15/12/2026, gerada por
`scripts/comparar_llm.py`.

- Modelo: gemini-3.5-flash-lite | pedidos: 200 | falhas: 0 (as que bateram no limite de requisições foram refeitas)
- Latência média: 3,4 s por pedido
- Tokens por pedido: 243 de entrada e 65 de saída
- Custo estimado com o Gemini em todos os 8.000 pedidos do mês: US$ 1,89
- Concordância com as regras: fornecedor 100%, valor 100%, valor aproximado 100%, folha 100%, data 93,5% e mês 93,5%
- Agente decidindo só com a leitura do Gemini: acerto da ação 100% | ação + protocolo 100% | envios indevidos 0

As diferenças em data e mês são 13 pedidos em que o Gemini devolveu só o mês, sem o dia ("15 de julho" virou só
julho). As decisões continuaram certas porque o valor bastava para achar o pagamento.

O que essa rodada mudou no código:

- Achou um erro meu: a limpeza que esconde números longos antes de mandar o texto para a API também escondia datas
  no formato 2026-08-14. Corrigi `preparar_para_llm` e coloquei um teste para isso.
- Na primeira rodada, o Gemini estragou o acento de dois nomes ("Construções" voltou quebrado) e a Selma escalou
  esses dois pedidos em vez de perguntar. Não houve envio errado. Passei a pedir temperatura 0, e com isso os dois
  saíram certos.

Conclusão: o Gemini lê os pedidos tão bem quanto as regras, mas é mais lento (3,4 s contra milésimos de segundo) e
varia de uma chamada para outra. Por isso ele continua como rede de segurança, só para o que as regras não entendem,
e a decisão continua nas regras.
