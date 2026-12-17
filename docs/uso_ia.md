# Como usei IA

## Ferramentas

- **Claude (Anthropic)**, numa conversa: revisou o meu notebook de dados e a primeira versão do agente, que eu já
  tinha escrito, e me ajudou a melhorar o código: refatoração, memória de conversa, testes, CI e estes documentos.
  Não teve custo extra, porque já estava na minha assinatura.
- **Gemini (Google)**, pela API, com a minha chave do Google AI Studio: é a rede de segurança da Selma
  (`src/agente/llm.py`) e rodou de verdade nos 200 pedidos do treino (`scripts/comparar_llm.py`). Usa a camada
  gratuita. Os números estão em [resultados/comparacao_llm.md](../resultados/comparacao_llm.md).
- **Google Colab**, para rodar os notebooks.

Usei o Claude para revisar e melhorar o código e para rodar os testes. Muitas vezes eu pedia por voz, e ele
executava, rodava os testes (45 no começo, 56 em 15/12 e 306 em 17/12) e o processo inteiro e me mostrava os números. Eu não aceitei nenhuma mudança sem
ver que os testes passavam e que o resultado no treino continuava em 100%, com 0 envios indevidos.

## Quanto gastei com IA no exercício

| Ferramenta | Para quê | Gasto |
|---|---|---|
| Claude | Revisar o notebook e o agente, melhorar o código, os testes e a documentação | R$ 0,00 a mais (já estava na minha assinatura) |
| API do Gemini | Rede de segurança da Selma e rodada real nos 200 pedidos do treino (cerca de 350 chamadas) | R$ 0,00 (camada gratuita do Google AI Studio) |
| Google Colab e GitHub | Rodar os notebooks e guardar o código | R$ 0,00 |
| **Total** | | **R$ 0,00** |

As predições entregues foram geradas só com regras, sem nenhuma chamada de API. A API do Gemini rodou de verdade
na comparação com o treino: lendo os 200 pedidos, a Selma acertou 100% e não fez nenhum envio indevido, com 243
tokens de entrada e 65 de saída por pedido. Em produção, o gasto com a API
fica em até uns R$ 43 por mês no pior caso (Gemini em todos os 8.000 pedidos). As contas estão em
[custo.md](custo.md).

## Tempo

| Etapa | Tempo |
|---|---|
| Rodar tudo (ler 175 arquivos, limpar 150 mil registros e responder 8.000 pedidos) | uns 80 segundos |
| Rodar os 56 testes (15/12) | uns 55 segundos |

O trabalho com IA aconteceu em dois dias, 14 e 15 de dezembro de 2026. A etapa de dados eu já tinha feito antes,
sozinha.

| Etapa | Quando |
|---|---|
| Revisão do notebook de dados com o Claude | 14/12, à tarde |
| Revisão do agente, testes, predições e documentação | 14/12, à tarde |
| Simulação de custo e tempo, segurança e registro de uso de IA | 14/12, à noite |
| Animação de antes e depois e piloto ao vivo | 14/12, à noite |
| Parâmetros num arquivo só, notebooks renumerados e publicação no GitHub | 15/12, de manhã |
| API do Gemini ligada de verdade e rodada nos 200 pedidos do treino | 15/12, à tarde |
| Refatoração revisada com o Claude: Pydantic AI, memória de conversa, pipeline de dados e nomes | 15/12, à tarde |
| CI, tipos e fim do contador global | 16/12, de madrugada |

## Como foi o trabalho

1. Fiz sozinha a primeira etapa, a leitura e a limpeza dos dados, no notebook 01 do Colab.
2. Escrevi a primeira versão do agente.
3. Pedi ao Claude para revisar as duas partes, comparar com o gabarito de treino e me explicar cada sugestão, e fui
   decidindo o que aceitar.
4. Antes de aceitar qualquer coisa, rodei os testes e o processo inteiro para conferir os números.
5. Depois revisei o código com o Claude olhando para engenharia de software, fiz a refatoração numa branch
   separada e só juntei no main depois de ver que o `predicoes.csv` continuava idêntico.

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
| Usar um framework (Pydantic AI) para o LLM e dar memória à conversa | Aceitei | Menos código feito na mão, e a segunda mensagem completa a primeira |
| Deixar o framework decidir a ação de cada pedido | Recusei | Pelo mesmo motivo de antes: a permissão tem que ser previsível |
| Respostas mais formais, tipo "Segue o comprovante. Qualquer dúvida, estamos à disposição." | Pedi para mudar | Achei com cara de robô. Agora elas soam como um colega do financeiro respondendo |

## Revisão de engenharia e o que mudou

Com o agente funcionando, revisei o código com o Claude procurando o que melhorar em engenharia de software. A
refatoração foi feita numa branch separada, com um PR explicando o que mudou.

| O que eu quis melhorar | O que foi feito |
|---|---|
| A chamada à API do Gemini era feita na mão, com a biblioteca de requisição | A chamada passou a ser feita pelo Pydantic AI, que valida a resposta num modelo tipado, conta os tokens e deixa trocar de provedor numa linha |
| Se eu mando dois pedidos seguidos, a segunda resposta não lembra da primeira | Criei a `Conversa` (`src/agente/conversa.py`). Quando a Selma pergunta a data ou o valor, a resposta da pessoa completa o pedido anterior, e o Gemini recebe o histórico da conversa |
| A classe `Cadastros` era só um "saco de dados", sem comportamento | Virou funções em `src/cadastro.py`. Só ficou como classe o que guarda estado de verdade (o agente, a conversa e o extrator do LLM) |
| O tratamento de dados deveria ser um pipeline: lê o df, passa para o tratamento A, depois para o B | `consolidar` virou uma sequência de funções pequenas ligadas com `.pipe()` |
| `descartar_sem_protocolo` não fazia só descarte | O descarte e as métricas de qualidade viraram funções separadas, cada uma com um nome que diz o que faz |
| Variáveis como `r` são difíceis de ler, e em dicionário é melhor usar `.get()` | Os nomes curtos viraram nomes completos (`linha`, `registro`, `pagamento`, `decisao`), e o `.get()` entrou onde a chave pode faltar |
| O `src` poderia ser organizado por domínios, sem compartilhar coisas entre eles | `tratamento` e `agente` já eram domínios. O que os dois usavam subiu para a pasta de cima (`src/texto.py` e `src/cadastro.py`) |
| Quem clonasse o repositório não sabia como conseguir a base | O README explica de onde vem a base e onde colocar. A base continua fora do Git, porque o case pede para não publicar |

O que eu conferi antes de aceitar: o `predicoes.csv`, o `predicoes_detalhado.csv` e a avaliação no treino saíram
idênticos, byte a byte, e os 53 testes da época passaram, 8 deles novos, para a memória e para o pipeline.

Conferi a memória com um pedido real da base: "Podem enviar o comprovante da Pioneira Sistemas ME referente a
junho?" fez a Selma achar 4 pagamentos e perguntar; a resposta "Foi o de 9.783,66" completou o pedido anterior, e
ela enviou o comprovante certo.

Depois, numa segunda rodada antes da banca, pedi três ajustes de engenharia: o GitHub passou a rodar os testes e a
checagem de tipos a cada push (CI), os leitores de arquivo deixaram de usar um contador global e passaram a devolver
as próprias contagens, e a decisão e os campos do pedido ganharam tipos declarados (`src/agente/tipos.py`).
As predições continuaram idênticas.

O que eu não aceitei: deixar o framework decidir a ação. O Pydantic AI só lê o texto do pedido. Quem pode receber
qual comprovante continua nas regras, como antes.

## Erro que peguei conferindo a refatoração

- Na troca de nomes de variável, uma substituição automática transformou `linha.rstrip("\r\n")` em
  `linha.rstrip("\registro\n")`, o que tiraria letras do fim das linhas dos TXT. Na base do case nenhuma linha
  terminava com essas letras, por isso os números não mudaram e os testes não pegaram. Corrigi na conferência final.

## Erros que a rodada real com o Gemini pegou

- A limpeza que esconde números longos antes de mandar o texto para a API também escondia datas no formato
  2026-08-14, e o Gemini recebia "[número]" no lugar da data. Corrigi e coloquei um teste.
- Numa chamada, o Gemini devolveu um nome com o acento quebrado e a Selma escalou o pedido em vez de perguntar.
  Não foi envio errado, mas passei a pedir temperatura 0 para as respostas variarem menos.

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


## Revisão de engenharia e segurança — 16/12/2026

Uso de IA generativa (ChatGPT) como suporte à revisão estática, refatoração de funções, elaboração de testes de regressão, configuração do Ruff, validação de tipos e atualização da documentação. A base do desafio foi utilizada localmente para executar os testes de integração e regenerar as predições, sem alterar o gabarito nem publicar a base. A revisão passou nos 74 testes e manteve 100% de acerto nos 200 pedidos de treino, sem envios indevidos nesse conjunto. Não foram realizadas chamadas reais ao Gemini nesta rodada.

A etapa seguinte acrescentou memória persistente local com SQLite e quatro testes de regressão de memória. A validação anterior dessa versão registrou 78 testes aprovados e 94,35% de cobertura de linhas em `src`. Esses números medem cobertura de código, não garantem a qualidade de todos os resultados nem representam desempenho em produção.

## Revisão final da entrega — 17/12/2026

Ferramenta: ChatGPT, para conferir os oito itens do enunciado, executar o projeto com a base fictícia e comparar os arquivos de entrega com os publicados. Pedido principal: finalizar apenas o que o case solicita, sem criar entregas extras. Foram aceitas correções de documentação e verificações de consistência dos IDs, ações, rascunhos e permissões. Não foram alteradas as regras nem usados os gabaritos externos; não foram realizadas chamadas à API do Gemini, de modo que o custo incremental de API foi R$ 0,00. Mantive a distinção entre a acurácia medida no treino e o desempenho ainda desconhecido nos 7.800 pedidos sem gabarito oficial.

## Qualidade de código e auditoria — 17/12/2026

Com o mesmo processo descrito em "Como foi o trabalho", as funções mais complexas foram quebradas em funções pequenas
(a maior complexidade cognitiva caiu de 40 para 10), o CI passou a conferir ruff, complexipy, cobertura mínima de 95%
e mypy, e os testes foram de 78 para 306, com 98,7% de cobertura de linhas e ramos. Uma auditoria independente
refez tudo do zero e apontou 2 pontos de gravidade média e 6 de baixa, todos corrigidos (detalhes em
[seguranca.md](seguranca.md)). Cada mudança só foi aceita com os testes passando, o treino em 100% e o
`predicoes.csv` com as mesmas decisões. Não houve chamadas ao Gemini nesta rodada.

Os materiais da apresentação, com o anexo de 17/12 na documentação, estão em [materiais/](../materiais/LEIA-ME.md).
