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
| Simulação de custo e tempo, segurança e registro do uso de IA
