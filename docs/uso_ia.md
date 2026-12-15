# Como usei IA

## Ferramentas

- **Claude (Anthropic)**, numa conversa: revisou meu notebook de dados e me ajudou a escrever o agente, os testes e
  estes documentos. Não teve custo extra, porque já estava na minha assinatura.
- **Gemini (Google)**, pela API: é a parte opcional do agente (`src/agente/llm.py`) e o script que compara o Gemini
  com as regras (`scripts/comparar_llm.py`). Usa a camada gratuita.
- **Google Colab**, para rodar os notebooks.
- **Canva**, para os slides da banca. O Claude montou a primeira versão e eu revisei.

Usei o Claude para fazer as mudanças no código e para rodar os testes. Muitas vezes eu pedia por voz, e ele
executava, rodava os 44 testes e o processo inteiro e me mostrava os números. Eu não aceitei nenhuma mudança sem
ver que os testes passavam e que o resultado no treino continuava em 100%, com 0 envios indevidos.

## Quanto gastei com IA no exercício

| Ferramenta | Para quê | Gasto |
|---|---|---|
| Claude | Revisar o notebook, montar o agente, os testes e a documentação | R$ 0,00 a mais (já estava na minha assinatura) |
| API do Gemini | Rede de segurança do agente e script de comparação | R$ 0,00 (camada gratuita do Google AI Studio) |
| Google Colab e GitHub | Rodar os notebooks e guardar o código | R$ 0,00 |
| **Total** | | **R$ 0,00** |

As predições entregues foram geradas só com regras, sem nenhuma chamada de API. Em produção, o gasto com a API
fica em até uns R$ 43 por mês no pior caso (Gemini em todos os 8.000 pedidos). As contas estão em
[custo.md](custo.md).

## Tempo

| Etapa | Tempo |
|---|---|
| Rodar tudo (ler 175 arquivos, limpar 150 mil registros e responder 8.000 pedidos) | uns 80 segundos |
| Rodar os 44 testes | uns 65 segundos |

O trabalho com IA aconteceu em dois dias, 14 e 15 de dezembro de 2026. A etapa de dados eu já tinha feito antes,
sozinha.

| Etapa | Quando |
|---|---|
| Revisão do notebook de dados com o Claude | 14/12, à tarde |
| Agente, testes, predições e documentação | 14/12, à tarde |
| Simulação de custo e tempo, segurança e registro de uso de IA | 14/12, à noite |
| Slides, animação de antes e depois e piloto ao vivo | 14/12, à noite |
| Parâmetros num arquivo só, notebooks renumerados e publicação no GitHub | 15/12, de manhã |

## Como foi o trabalho

1. Fiz sozinha a primeira etapa, a leitura e a limpeza dos dados, no notebook 01.
2. Pedi ao Claude para revisar essa etapa e comparar com o gabarito de treino.
3. Depois pedi para ele montar o agente e me explicar cada passo, e fui revisando as decisões.
4. Antes de aceitar qualquer coisa, rodei os testes e o processo inteiro para conferir os números.

## O que eu pedi (resumido)

- "Vê se está tudo certo na primeira etapa do meu notebook, para depois a gente fazer o agente."
- "Você olhou bem o que o case pede?"
- "O case fornece API ou eu vou ter que pagar?"
- "Quero o melhor. Faça e me explique direitinho, passo a passo."
- "Lembrando que eu tenho Gemini Pro."
- "Quero que fique mais humano, sem cara de inteligência artificial e sem nenhum erro."

## O que aceitei e o que recusei

| Sugestão | O que decidi | Por quê |
|---|---|---|
| Parar de descartar registros com data ou valor inválido | Aceitei | Eram 3.635 pagamentos reais, e 3 deles aparecem como resposta no gabarito |
| Corrigir datas usando os protocolos vizinhos | Aceitei, depois de conferir | Em 142.997 pagamentos com data certa, nenhum protocolo maior tem data anterior a um menor |
| Corrigir sozinho os valores que parecem estar em centavos | Recusei | Não dá para ter certeza. Ficou só a marcação para alguém revisar |
| Deixar a IA decidir a ação de cada pedido | Recusei | Quem pode receber o quê precisa ser decidido sempre do mesmo jeito, e enviar para a pessoa errada é o erro mais grave |
| Deixar a IA escrever a resposta | Recusei | Com frases prontas eu garanto que a conta nunca aparece inteira |
| Usar o Gemini só quando as regras não entendem o pedido | Aceitei | Custa quase nada e protege contra jeitos novos de escrever |
| Aceitar qualquer nome de fornecedor parecido | Recusei, depois de testar | "Oásis Comércio", que não existe, virava "Cais Comércio" |
| Mostrar as datas e os valores das opções quando o agente pergunta | Recusei | Ainda não se sabe se a pessoa pode ver esses pagamentos |
| Colunas do `predicoes.csv` em letra minúscula | Aceitei | A página escreve com maiúscula, mas pede para seguir o CSV de treino, que é minúsculo |
| Deixar o Gemini ver o pedido inteiro, com e-mail e números | Recusei | Vai só o texto, sem dados de quem pediu e com conta e CPF trocados por marcadores |
| Confiar só nas regras para não enviar errado | Pedi uma trava a mais | Uma conferência final separada refaz as regras 1, 2 e 4 antes de cada envio. Detalhes em [seguranca.md](seguranca.md) |
| Respostas mais formais, tipo "Segue o comprovante. Qualquer dúvida, estamos à disposição." | Pedi para mudar | Achei com cara de robô. Agora elas soam como um colega do financeiro respondendo |

## Erros da IA que os testes pegaram

- Um teste esperava que o número 46054 do Excel fosse 30/01/2026. O certo é 01/02/2026, e corrigi o teste.
- Numa versão, quando o Gemini lia o pedido e o agente decidia enviar, a marcação de "revisar antes" sumia. O teste
  `test_llm_so_entra_quando_as_regras_nao_acham_nada` pegou, e o código foi corrigido.

## O que eu recomendo para quem for usar IA num trabalho assim

- Deixar a IA ajudar a escrever o código, mas nunca decidir sozinha quem pode receber um comprovante.
- Pedir testes junto com cada mudança e rodar tudo de novo antes de aceitar.
- Conferir os números na mão, numa amostra, e desconfiar de resultado perfeito.
- Nunca colar chave de API no código. Usar variável de ambiente ou os Secrets do Colab.
- Mandar para fora (para a API) só o mínimo, sem nome, e-mail ou número de conta.

## O que conferi na mão

- Os números do relatório de qualidade, rodando tudo de novo.
- O resultado no treino (`resultados/avaliacao_treino.md`) e uma amostra das respostas.
- Que nenhuma resposta mostra a conta inteira ou o código de barras (há um teste só para isso).
