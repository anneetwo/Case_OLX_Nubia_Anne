# Como usei IA

## Ferramentas

- **Claude (Anthropic)**, numa conversa: revisou meu notebook de dados e me ajudou a escrever o agente, os testes e
  estes documentos. Não teve custo extra, porque já estava na minha assinatura.
- **Gemini (Google)**, pela API: é a parte opcional do agente (`src/agente/llm.py`) e o script que compara o Gemini
  com as regras (`scripts/comparar_llm.py`). Usa a camada gratuita.
- **Google Colab**, para rodar os notebooks.

> Anne: acrescentar aqui o que mais você usou por conta própria, por exemplo o app do Gemini Pro para tirar dúvidas.

## Como foi o trabalho

1. Fiz sozinha a primeira etapa, a leitura e a limpeza dos dados, no notebook 03.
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
| Respostas mais formais, tipo "Segue o comprovante. Qualquer dúvida, estamos à disposição." | Pedi para mudar | Achei com cara de robô. Agora elas soam como um colega do financeiro respondendo |

## Erros da IA que os testes pegaram

- Um teste esperava que o número 46054 do Excel fosse 30/01/2026. O certo é 01/02/2026, e corrigi o teste.
- Numa versão, quando o Gemini lia o pedido e o agente decidia enviar, a marcação de "revisar antes" sumia. O teste
  `test_llm_so_entra_quando_as_regras_nao_acham_nada` pegou, e o código foi corrigido.

## O que conferi na mão

- Os números do relatório de qualidade, rodando tudo de novo.
- O resultado no treino (`resultados/avaliacao_treino.md`) e uma amostra das respostas.
- Que nenhuma resposta mostra a conta inteira ou o código de barras (há um teste só para isso).
