# Como usei IA como revisora das minhas hipóteses e testes

Este documento registra como utilizei ferramentas de inteligência artificial durante o desenvolvimento do Projeto Selma: quais tarefas foram apoiadas por IA, quais sugestões aceitei ou recusei, quais problemas foram identificados e como validei cada mudança.

A IA foi utilizada como ferramenta de apoio ao desenvolvimento e à revisão. As decisões sobre regras de negócio, permissões, segurança e resultados permaneceram sob minha responsabilidade.

## 1. Ferramentas utilizadas

- **Claude (Anthropic):** em uma conversa, revisou meu notebook de dados e a primeira versão do agente, que eu já havia escrito. Ajudou a melhorar o código, incluindo refatoração, memória de conversa, testes, CI e documentação. Não houve custo adicional, pois o acesso já estava incluído na minha assinatura.
- **Gemini (Google):** utilizado pela API, com minha chave do Google AI Studio. É a rede de segurança da Selma (`src/agente/llm.py`) e foi executado na comparação com os 200 pedidos do treino (`scripts/comparar_llm.py`). A utilização ocorreu pela camada gratuita. Os resultados estão em [resultados/comparacao_llm.md](../resultados/comparacao_llm.md).
- **ChatGPT (OpenAI):** utilizado posteriormente como apoio à revisão estática, refatoração, elaboração de testes de regressão, configuração do Ruff, validação de tipos e conferência dos itens do enunciado.
- **Google Colab:** utilizado para executar os notebooks.
- **GitHub:** utilizado para versionamento, organização do código e integração contínua.

Utilizei o Claude para revisar e melhorar o código e executar os testes. Muitas vezes, fazia os pedidos por voz, acompanhava a execução e analisava os resultados apresentados. As primeiras rodadas tinham 45 testes; posteriormente, a suíte foi ampliada.

Não aceitei mudanças sem verificar se os testes passavam e se o resultado no conjunto de treino permanecia em 100% de acerto, sem envios indevidos.

## 2. Custos de utilização

| Ferramenta | Utilização | Custo incremental no exercício |
|---|---|---:|
| Claude | Revisão do notebook e do agente, melhorias no código, testes e documentação | R$ 0,00 (já incluído na assinatura) |
| API do Gemini | Rede de segurança da Selma e comparação real nos 200 pedidos de treino, com cerca de 350 chamadas | R$ 0,00 (camada gratuita do Google AI Studio) |
| Google Colab e GitHub | Execução dos notebooks e versionamento do código | R$ 0,00 |
| **Total** | | **R$ 0,00** |

As predições entregues foram geradas exclusivamente pelas regras determinísticas, sem chamadas à API.

O Gemini foi executado separadamente na comparação com o conjunto de treino. Nessa avaliação, foram utilizados, em média, 243 tokens de entrada e 65 de saída por pedido.

Em uma estimativa de produção, o custo da API poderia chegar a aproximadamente R$ 43 por mês no pior cenário considerado, com o Gemini sendo acionado em todos os 8.000 pedidos. Os cálculos e premissas estão em [custo.md](custo.md).

## 3. Cronologia do trabalho

A primeira etapa de leitura e limpeza dos dados foi desenvolvida por mim, antes da utilização de IA. O trabalho de revisão e evolução com ferramentas de IA ocorreu principalmente entre 14 e 17 de dezembro de 2026.

| Etapa | Quando |
|---|---|
| Revisão do notebook de dados com o Claude | 14/12, à tarde |
| Revisão do agente, testes, predições e documentação | 14/12, à tarde |
| Simulação de custo e tempo, segurança e registro do uso de IA | 14/12, à noite |
| Animação de antes e depois e piloto ao vivo | 14/12, à noite |
| Parâmetros em um arquivo único, notebooks renumerados e publicação no GitHub | 15/12, de manhã |
| API do Gemini ligada e execução nos 200 pedidos do treino | 15/12, à tarde |
| Refatoração revisada com o Claude: Pydantic AI, memória de conversa, pipeline de dados e nomes | 15/12, à tarde |
| CI, tipagem e substituição do contador global | 16/12, de madrugada |
| Revisão final da entrega e conferência dos itens do enunciado | 17/12 |

## 4. Como conduzi o desenvolvimento com IA

Meu processo foi dividido em etapas:

1. Fiz sozinha a primeira etapa: leitura, análise e limpeza dos dados no notebook 01 do Google Colab.
2. Escrevi a primeira versão do agente.
3. Pedi ao Claude para revisar as duas partes, comparar os resultados com o gabarito de treino e explicar cada sugestão.
4. Analisei as recomendações e decidi o que fazia sentido implementar.
5. Antes de aceitar mudanças, executei os testes e o processo completo para conferir os resultados.
6. Depois, revisei a engenharia do código com o Claude. Fiz a refatoração em uma branch separada e só integrei ao `main` depois de verificar que o `predicoes.csv` permanecia idêntico.

### Exemplos de pedidos que fiz

- "Vê se está tudo certo na primeira etapa do meu notebook, para depois a gente fazer o agente."
- "Você olhou bem o que o case pede?"
- "O case fornece API ou eu vou ter que pagar?"
- "Quero o melhor. Faça e me explique direitinho, passo a passo."
- "Lembrando que eu tenho Gemini Pro."
- "Quero que fique mais humano, sem cara de inteligência artificial e sem nenhum erro."

## 5. Sugestões aceitas e recusadas

Uma parte importante do processo foi avaliar criticamente as sugestões da IA. Nem toda recomendação foi implementada.

| Sugestão | Decisão | Justificativa |
|---|---|---|
| Parar de descartar registros com data ou valor inválido | Aceitei | Eram 3.635 pagamentos reais, e 3 deles aparecem como resposta no gabarito. |
| Corrigir datas usando os protocolos vizinhos | Aceitei, depois de conferir | Em 142.997 pagamentos com data certa, nenhum protocolo maior tinha data anterior a um menor. |
| Corrigir automaticamente valores que parecem estar em centavos | Recusei | Não havia certeza suficiente. Mantive apenas a marcação para revisão humana. |
| Deixar a IA decidir a ação de cada pedido | Recusei | As permissões precisam ser previsíveis. Enviar para a pessoa errada é o erro mais grave. |
| Deixar a IA escrever livremente a resposta | Recusei | Com frases controladas, consigo garantir que a conta nunca apareça inteira. |
| Usar Gemini somente quando as regras não entendem o pedido | Aceitei | O custo é baixo e a solução ajuda a interpretar formas diferentes de escrever. |
| Aceitar qualquer nome de fornecedor parecido | Recusei, depois de testar | "Oásis Comércio", que não existe, era interpretado como "Cais Comércio". |
| Mostrar datas e valores das opções quando o agente pergunta | Recusei | Ainda não se sabe se a pessoa tem permissão para visualizar esses pagamentos. |
| Usar colunas do `predicoes.csv` em letras minúsculas | Aceitei | A página apresenta os nomes com maiúsculas, mas solicita seguir o CSV de treino, que utiliza minúsculas. |
| Deixar o Gemini receber o pedido inteiro, incluindo e-mail e números | Recusei | A API recebe somente o texto necessário, sem dados de identificação e com conta e CPF substituídos por marcadores. |
| Confiar somente nas regras para evitar envios indevidos | Pedi uma trava adicional | Uma conferência final independente refaz as regras 1, 2 e 4 antes de cada envio. Detalhes em [seguranca.md](seguranca.md). |
| Utilizar Pydantic AI e adicionar memória à conversa | Aceitei | Reduz código manual e permite que uma segunda mensagem complete a primeira. |
| Deixar o framework decidir a ação de cada pedido | Recusei | A decisão sobre permissões precisa continuar previsível e determinística. |
| Usar respostas mais formais, como "Segue o comprovante. Qualquer dúvida, estamos à disposição." | Pedi para mudar | Achei que soavam artificiais. Preferi respostas mais naturais, como as de um colega do financeiro. |

## 6. Revisão de engenharia e evolução do código

Com o agente funcionando, revisei o código com o Claude para identificar melhorias de engenharia de software. A refatoração foi realizada em uma branch separada, com um Pull Request explicando as alterações.

| O que precisava melhorar | O que foi feito |
|---|---|
| A chamada à API do Gemini era feita manualmente, com biblioteca de requisição. | A chamada passou a utilizar Pydantic AI, que valida a resposta em um modelo tipado, contabiliza tokens e facilita a troca de provedor. |
| A segunda mensagem não lembrava da primeira. | Criei `Conversa` (`src/agente/conversa.py`). Quando a Selma pergunta data ou valor, a resposta completa o pedido anterior e o Gemini recebe o histórico. |
| A classe `Cadastros` era apenas um agrupamento de dados. | Foi substituída por funções em `src/cadastro.py`. Permaneceram como classes os componentes que realmente guardam estado. |
| O tratamento de dados precisava funcionar como um pipeline. | `consolidar` passou a utilizar uma sequência de funções menores conectadas com `.pipe()`. |
| `descartar_sem_protocolo` executava mais de uma responsabilidade. | O descarte e as métricas de qualidade foram separados em funções com responsabilidades específicas. |
| Variáveis como `r` dificultavam a leitura. | Os nomes curtos foram substituídos por nomes completos, como `linha`, `registro`, `pagamento` e `decisao`. O `.get()` passou a ser usado quando uma chave poderia não existir. |
| A organização do `src` poderia refletir melhor os domínios. | `tratamento` e `agente` permaneceram como domínios. Funções compartilhadas foram organizadas em `src/texto.py` e `src/cadastro.py`. |
| Quem clonasse o repositório não sabia como obter a base. | O README passou a explicar a origem da base e onde colocá-la. Os dados continuam fora do Git, conforme solicitado no case. |

### Como validei a refatoração

Antes de aceitar as mudanças, conferi:

- `predicoes.csv`;
- `predicoes_detalhado.csv`;
- avaliação no conjunto de treino;
- resultado dos testes automatizados.

Os arquivos de predição e a avaliação permaneceram idênticos, byte a byte, e os 53 testes daquela etapa passaram, incluindo 8 novos testes relacionados à memória e ao pipeline.

Também validei a memória com um pedido real da base:

> "Podem enviar o comprovante da Pioneira Sistemas ME referente a junho?"

A Selma encontrou quatro pagamentos e pediu uma informação adicional. Quando recebeu a resposta:

> "Foi o de 9.783,66"

a segunda mensagem completou o pedido anterior e a Selma enviou o comprovante correto.

### Segunda rodada de melhorias

Antes da banca, solicitei mais três ajustes de engenharia:

- O GitHub passou a executar os testes e a checagem de tipos a cada push, por meio de CI.
- Os leitores de arquivos deixaram de depender de um contador global e passaram a devolver suas próprias contagens.
- A decisão e os campos do pedido ganharam tipos declarados em `src/agente/tipos.py`.

As predições continuaram idênticas.

O que não aceitei foi deixar o framework decidir a ação. O Pydantic AI interpreta o texto do pedido, mas a autorização para receber cada comprovante continua sendo determinada pelas regras.

## 7. Erros encontrados durante as revisões

### 7.1. Erro na refatoração

Durante a troca de nomes de variáveis, uma substituição automática transformou:

```python
linha.rstrip("\r\n")
```

em:

```python
linha.rstrip("\registro\n")
```

Isso poderia retirar letras do final das linhas dos arquivos TXT.

Na base do case, nenhuma linha terminava com essas letras. Por isso, os números permaneceram iguais e os testes não identificaram o problema. Corrigi o erro durante a conferência final.

Esse caso reforçou a importância de revisar o código alterado, mesmo quando todos os testes passam.

### 7.2. Erros encontrados na rodada real com Gemini

- A limpeza que escondia números longos antes de enviar o texto para a API também escondia datas no formato `2026-08-14`. O Gemini recebia `[número]` no lugar da data. Corrigi o tratamento e acrescentei um teste.
- Em uma chamada, o Gemini devolveu um nome com acentuação corrompida e a Selma escalou o pedido em vez de fazer uma pergunta. Não houve envio errado, mas passei a utilizar temperatura 0 para reduzir a variação das respostas.

### 7.3. Erros da IA identificados pelos testes

- Um teste esperava que o número serial 46054 do Excel correspondesse a 30/01/2026. A data correta era 01/02/2026. Corrigi o teste.
- Em uma versão, quando o Gemini interpretava o pedido e o agente decidia enviar, a marcação de "revisar antes" desaparecia. O teste `test_llm_so_entra_quando_as_regras_nao_acham_nada` identificou o problema e o código foi corrigido.

## 8. Revisões finais, qualidade e resultados

### 8.1. Revisão de engenharia e segurança — 16/12/2026

Utilizei o ChatGPT como apoio à revisão estática, refatoração de funções, elaboração de testes de regressão, configuração do Ruff, validação de tipos e atualização da documentação.

A base do desafio foi utilizada localmente para executar testes de integração e regenerar as predições, sem alterar o gabarito ou publicar a base.

Nessa etapa, a revisão passou nos 74 testes e manteve 100% de acerto nos 200 pedidos de treino, sem envios indevidos nesse conjunto. Não foram realizadas chamadas reais ao Gemini nessa rodada.

Em uma etapa posterior, foi acrescentada memória persistente local com SQLite e quatro testes de regressão de memória. A validação daquela versão registrou:

- 78 testes aprovados;
- 94,35% de cobertura de linhas em `src`.

Esses números representam uma versão específica do projeto. A cobertura mede a execução do código pelos testes, não garante a qualidade de todos os resultados nem representa desempenho em produção.

### 8.2. Revisão final da entrega — 17/12/2026

Utilizei o ChatGPT para conferir os oito itens do enunciado, executar o projeto com a base fictícia e comparar os arquivos de entrega com os publicados.

O pedido principal foi finalizar somente o que o case solicitava, sem criar entregas extras.

Foram aceitas correções de documentação e verificações de consistência dos IDs, ações, rascunhos e permissões.

Não foram alteradas as regras de negócio nem utilizados gabaritos externos. Também não foram realizadas chamadas à API do Gemini nessa rodada, portanto o custo incremental de API foi de R$ 0,00.

Mantive a distinção entre a acurácia medida no conjunto de treino e o desempenho ainda desconhecido nos 7.800 pedidos sem gabarito oficial.

## 9. O que conferi manualmente

Além dos testes automatizados e das revisões feitas com IA, realizei conferências manuais em diferentes etapas do desenvolvimento. Meu objetivo era verificar se os resultados faziam sentido, se as regras estavam sendo respeitadas e se nenhuma alteração introduzia problemas silenciosos.

### Dados e tratamento

- Conferi os resultados da leitura e consolidação dos arquivos, comparando as quantidades de registros antes e depois do tratamento.
- Analisei os registros descartados, preservados e marcados para revisão.
- Conferi casos de pagamentos com datas ou valores inválidos, evitando corrigir automaticamente informações sem evidência suficiente.
- Verifiquei a coerência das datas dos protocolos e a relação entre os registros.
- Revisei exemplos de dados tratados para identificar problemas de acentuação, formatação, datas e valores.
- Conferi se os dados originais não haviam sido alterados indevidamente.

### Regras de negócio e decisões da Selma

- Conferi manualmente exemplos de pedidos e as decisões produzidas pelo agente.
- Verifiquei se o comprovante selecionado correspondia ao fornecedor, período e valor solicitados.
- Analisei situações em que a Selma deveria enviar, perguntar, preparar um rascunho ou encaminhar o pedido para revisão humana.
- Testei situações ambíguas, nomes de fornecedores parecidos e pedidos com informações incompletas.
- Conferi se a resposta de uma segunda mensagem complementava o pedido anterior, sem perder o contexto.
- Verifiquei se a interpretação do Gemini não poderia substituir ou contornar as regras determinísticas.

### Segurança e privacidade

- Conferi se as respostas não exibiam a conta bancária completa nem o código de barras.
- Verifiquei quais informações eram enviadas à API do Gemini e se dados pessoais e bancários eram mascarados.
- Analisei situações em que o agente deveria interromper o envio e solicitar revisão.
- Conferi se a marcação de "revisar antes" permanecia presente depois da interpretação do LLM.
- Verifiquei se a autorização para enviar um comprovante continuava dependendo das regras, e não de uma decisão livre da IA.

### Código, testes e reprodutibilidade

- Revisei trechos alterados durante a refatoração, inclusive substituições automáticas de nomes de variáveis.
- Comparei os arquivos `predicoes.csv` e `predicoes_detalhado.csv` antes e depois das mudanças.
- Conferi se as predições e os resultados do treino permaneciam idênticos após as refatorações.
- Executei novamente o processo completo para verificar se os números dos relatórios eram reproduzíveis.
- Analisei os erros encontrados pelos testes e conferi as correções no código.
- Verifiquei a configuração de CI, a checagem de tipos e a execução dos testes no GitHub.

### Entrega e documentação

- Conferi os oito itens solicitados no enunciado do case.
- Comparei os arquivos publicados no GitHub com os arquivos preparados para entrega.
- Revisei os IDs, as ações, os rascunhos e as permissões documentadas.
- Conferi se a base de dados do desafio não havia sido publicada no repositório.
- Revisei os valores, métricas, custos e limitações apresentados na documentação.
- Mantive explícito que os 100% de acerto correspondem aos 200 pedidos com gabarito, e não aos 7.800 pedidos sem resposta oficial.

Essas conferências foram complementares aos testes automatizados. Não considerei uma alteração validada apenas porque a IA a recomendou ou porque os testes passaram: também procurei entender o que havia mudado e verificar se o comportamento continuava correto.

## 10. Aprendizados e recomendações

A experiência reforçou alguns cuidados que considero fundamentais para utilizar IA no desenvolvimento de sistemas que lidam com informações financeiras:

1. **A IA pode ajudar a escrever e revisar código, mas não deve decidir sozinha quem tem permissão para receber um comprovante.**
2. **Cada mudança precisa ser acompanhada de testes.** Não basta aceitar uma sugestão porque o código parece melhor.
3. **Os resultados precisam ser conferidos.** É importante verificar uma amostra manualmente e desconfiar de resultados perfeitos.
4. **Chaves de API nunca devem ser colocadas diretamente no código.** Devem ser utilizadas variáveis de ambiente ou Secrets do Colab.
5. **A API deve receber somente os dados necessários.** Informações como nome, e-mail e números de conta não devem ser enviados sem necessidade.
6. **A validação humana continua indispensável.** Testes aprovados não substituem a análise das decisões de negócio e dos riscos.

No Projeto Selma, a IA contribuiu para acelerar revisões, encontrar problemas, melhorar a organização do código e ampliar os testes. Mas as decisões sobre permissões, segurança, critérios de negócio e aceitação das alterações permaneceram sob minha responsabilidade.

O principal aprendizado foi que utilizar IA de forma produtiva não significa aceitar tudo o que ela propõe. Significa saber perguntar, avaliar, testar, rejeitar quando necessário e comprovar que a solução continua funcionando.
