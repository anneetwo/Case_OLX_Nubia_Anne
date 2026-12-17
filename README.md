# Selma: o agente de comprovantes do case OLX

[![testes](https://github.com/anneetwo/Case_OLX_Nubia_Anne/actions/workflows/testes.yml/badge.svg)](https://github.com/anneetwo/Case_OLX_Nubia_Anne/actions/workflows/testes.yml)

A Selma ajuda o Financeiro a atender pedidos de comprovantes de pagamento. Ela procura o pagamento em uma base de **147.206 registros únicos**, aplica as seis regras de atendimento e prepara um rascunho. A decisão pode ser **enviar o comprovante**, **pedir mais informações** ou **encaminhar o caso ao Financeiro**.

## Apresentação e protótipo

[**Abrir a apresentação da banca no Canva**](https://canva.link/g8jwb0ftr3t8wh8) · [Ver as sete telas](telas_atualizadas/) · [Consultar os resultados](#resultados)

O mapa mostra o piloto proposto para uma área durante 30 dias. Na homologação, uma pessoa do Financeiro confere cada resposta antes de liberá-la para uma caixa de teste. As telas são estáticas e usam dados fictícios. O código deste repositório gera decisões e rascunhos em CSV, sem enviar mensagens.

[![Fluxo da homologação desde o pedido até a aprovação humana e o registro da decisão](telas_atualizadas/00_mapa_do_fluxo.svg)](telas_atualizadas/00_mapa_do_fluxo.svg)

| Tela | O que observar |
|---|---|
| [00 · Mapa do fluxo](telas_atualizadas/00_mapa_do_fluxo.svg) | Como o pedido passa pela Selma e chega ao analista. |
| [01 · Fila de revisão](telas_atualizadas/01_fila_de_revisao.svg) | Como o Financeiro identifica os pedidos que aguardam revisão. |
| [02 · Detalhe do pedido](telas_atualizadas/02_detalhe_do_pedido.svg) | O que o analista confere antes de aprovar ou editar um rascunho. |
| [03 · Caso escalado](telas_atualizadas/03_caso_escalado.svg) | Quando o Financeiro precisa assumir o atendimento e registrar o motivo. |
| [04 · Testes de homologação](telas_atualizadas/04_testes_de_homologacao.svg) | Quais cenários de decisão e segurança precisam passar antes do piloto. |
| [05 · Painel do piloto](telas_atualizadas/05_painel_do_piloto.svg) | Como acompanhar a concordância com o analista, os envios indevidos e o tempo de resposta. |
| [06 · Visão de quem pede](telas_atualizadas/06_visao_de_quem_pede.svg) | Como a Selma pede um dado que falta e retoma a conversa no Slack. |

## O problema

As áreas da empresa pedem ao financeiro comprovantes de pagamentos que já foram feitos. Hoje:

- os pedidos chegam por três canais (planilha, Slack e e-mail), escritos do jeito de cada pessoa;
- os comprovantes estão espalhados em 175 arquivos (XML, TXT e Excel), que vieram de sistemas diferentes e têm erros:
  datas impossíveis, valores negativos, linhas desalinhadas, arquivos quebrados e pagamentos duplicados;
- nem todo mundo pode ver todo comprovante: a folha de pagamento só vai para RH e Finanças, e cada centro de custo
  só vai para a área dona dele.

## A solução

```
175 arquivos ──► tratamento (pipeline) ──► base única de pagamentos
                                                   │
pedido (CSV, Slack, e-mail) ──► extração ──► busca do pagamento ──► regras da política ──► resposta rascunho
                                   │                                       │
                         Gemini, só se as regras                trava final antes de
                         não entenderem o texto                 qualquer envio
```

1. **Tratamento dos dados** (`src/tratamento/`): lê os três formatos, recupera o que dá dos arquivos quebrados e
   junta tudo numa base só, com um protocolo por pagamento.
2. **Extração** (`src/agente/extracao.py`): tira do texto o fornecedor, a data ou o mês, o valor e se é folha.
3. **Decisão** (`src/agente/decisao.py`): acha os pagamentos candidatos e aplica as regras. A decisão é só regra,
   sem IA, porque quem pode receber o quê precisa ser previsível e auditável.
4. **Resposta** (`src/agente/resposta.py`): frases prontas, com a conta mascarada (só os 4 últimos dígitos).
5. **Gemini como rede de segurança** (`src/agente/llm.py`, com Pydantic AI): só lê o texto quando as regras não
   entendem o pedido. Nunca decide.
6. **Memória de conversa** (`src/agente/conversa.py`): quando a Selma pergunta a data ou o valor, a resposta da
   pessoa completa o pedido anterior. SQLite permite retomar o pedido pendente após reiniciar o programa.

## Resultados

> Resultados revalidados em 17/12/2026 com a base do desafio, sem chamadas ao Gemini. Os dois CSVs e o relatório de treino reproduziram exatamente os arquivos publicados. A comparação com a API e as premissas de custo são históricas.

| Indicador | Resultado |
|---|---|
| Registros lidos | 149.947 |
| Pagamentos únicos depois do tratamento | 147.206 |
| Acerto no treino (200 pedidos com gabarito), ação e protocolo | 100% |
| Envios indevidos no treino (200 pedidos) | 0 |
| Pedidos sem gabarito respondidos (`predicoes.csv`) | 7.800: 3.900 envios, 1.952 escalados e 1.948 pedidos de informação |
| Tempo para rodar tudo | 44 segundos na execução de revisão em Linux, sem custo de API |
| Comparação histórica: Gemini lendo os 200 pedidos do treino no lugar das regras | 100% de acerto, 0 envios indevidos, cerca de US$ 1,89 por mês para 8.000 pedidos |

### Impacto mensal estimado

Dos 8.000 pedidos, **5.998 (cerca de 75%)** receberam uma decisão sem escalonamento. Esse grupo inclui 4.000 indicações de envio e 1.998 pedidos de informação. Entre as indicações de envio, 436 exigem revisão humana.

| Cenário médio para 8.000 pedidos | Atendimento manual | Com a Selma | Economia estimada |
|---|---:|---:|---:|
| Trabalho do Financeiro | 667 h | 174 h | **493 h** |
| Custo mensal | R$ 33.730 | R$ 10.182 | **R$ 23.548** |

A projeção considera cinco minutos por pedido manual. Com a Selma, a equipe dedicaria cinco minutos a cada um dos 2.002 casos escalados e um minuto a cada uma das 436 revisões. Essa conta pressupõe revisão por risco em produção. Durante a homologação, a equipe revisaria todas as respostas.

Veja as [premissas de custo e os cenários de 3, 5 e 8 minutos](docs/custo.md), a [avaliação no treino](resultados/avaliacao_treino.md) e a [comparação com o Gemini](resultados/comparacao_llm.md).

## Validação e confiabilidade dos resultados

Os 200 pedidos com gabarito foram utilizados para ajustar as regras. O acerto de 100% e a ausência de autorizações indevidas nessa avaliação não comprovam o desempenho em novos pedidos.

Os 7.800 IDs da entrega foram conferidos contra a base original, com exclusão dos 200 IDs de treino; não há IDs duplicados nem rascunhos vazios, e nenhum rascunho excede cinco linhas. Na base completa, os 4.000 envios previstos tiveram o centro de custo e a área do solicitante conferidos contra o cadastro, sem divergências de permissão para os pagamentos selecionados; os 436 envios sujeitos à revisão estão bloqueados para envio automático. Essa conferência não verifica se o pagamento selecionado é o pagamento que o solicitante pretendia receber.

A validação independente é uma próxima etapa: selecionar uma amostra dos 7.800 pedidos sem gabarito, definir as respostas esperadas consultando a base original e a política de atendimento, sem consultar as previsões, e comparar ação, protocolo e autorização. Registrar a acurácia, os erros por ação e as autorizações indevidas. Essa etapa ainda não foi realizada.

## Como instalar e executar

### 1. Windows (sem precisar instalar o Git)

1. Instale o [Python 3.12](https://www.python.org/downloads/), marcando **Add Python to PATH**.
2. Abra o [repositório](https://github.com/anneetwo/Case_OLX_Nubia_Anne), clique em **Code > Download ZIP** e extraia o arquivo.
3. Abra a pasta que contém `executar.py`. Na barra de endereço do Explorador de Arquivos, digite `cmd` e pressione Enter.
4. Execute os comandos abaixo, um por vez:

```cmd
python --version
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

### 2. Preparar a base privada

Extraia o arquivo `base_candidato.zip` fornecido no desafio dentro da pasta `dados/`. Confirme que existe o arquivo `dados/base_candidato/centros_de_custo.xlsx`. A base não está no GitHub por exigência do desafio. Caso esteja em outro local, utilize a opção `--base` com o caminho correspondente.

### 3. Executar a Selma

No mesmo Prompt de Comando:

```cmd
set OLX_LLM=nenhum
python executar.py --saida resultados_revisao
```

A execução não precisa de chave de API. Abra a pasta `resultados_revisao` para consultar `predicoes.csv`, `predicoes_detalhado.csv` e `avaliacao_treino.md`. Os CSVs podem ser abertos no Excel. O tempo de execução depende do computador.

### 4. Google Colab

1. Acesse [Google Colab](https://colab.research.google.com/).
2. Baixe o notebook desejado da pasta [notebooks/](notebooks/).
3. No Colab, selecione **Arquivo > Fazer upload de notebook** e abra o arquivo baixado.
4. Siga as instruções do notebook e execute as células em ordem.
5. Utilize a base privada apenas se houver autorização para processamento nesse ambiente. Baixe os resultados antes de encerrar a sessão.

### 5. Testes e cobertura de código

No Windows, com o ambiente virtual ativo:

```cmd
python -m pip install -r requirements-dev.txt
set OLX_LLM=nenhum
ruff check .
ruff format --check .
complexipy
python -m pytest
mypy src --ignore-missing-imports
```

O `ruff` confere lint e formatação, com complexidade (C90), exceção genérica (BLE), bugbear (B) e pylint (PL) ligados no `pyproject.toml`. O `complexipy` falha se alguma função passar de 15 de complexidade cognitiva, a mesma métrica do SonarLint. O `pytest` roda 306 testes e falha se a cobertura de linhas e ramos ficar abaixo de 95% (98,67% na execução local de 17/12/2026, com os 306 testes aprovados). O GitHub roda as cinco checagens a cada push. A cobertura indica quanto código foi exercitado, mas não garante, isoladamente, a qualidade da solução. Sem a base privada, os testes de integração que dependem dela são pulados. Os resultados podem variar conforme o ambiente. O comando de cobertura requer `pytest-cov` instalado.

### 6. Gemini (opcional)

Gere uma chave no [Google AI Studio](https://aistudio.google.com/apikey). No Prompt de Comando:

```cmd
set OLX_LLM=
set GEMINI_API_KEY=sua-chave
python executar.py --saida resultados_gemini
```

Nunca publique a chave. O Gemini é usado para interpretação, não para autorizar pagamentos. As chamadas estão sujeitas aos limites e custos do provedor.

### 7. Solução de problemas

- Python não reconhecido: confira a instalação e a opção PATH; reabra o terminal.
- `executar.py` não encontrado: confira se o terminal está na pasta do projeto.
- Biblioteca ausente: reinstale as dependências.
- Base não encontrada: confira a estrutura da pasta `dados/`.

Este guia revisado ainda não foi integralmente testado em Windows e Colab.

### Exemplo: conversa com memória

```python
from src.agente.conversa import Conversa
from src.agente.decisao import Agente
from src.tratamento.consolidacao import consolidar

pagamentos, _, _ = consolidar("dados/base_candidato")
agente = Agente(pagamentos, "dados/base_candidato/centros_de_custo.xlsx")
conversa = Conversa(agente, canal="slack", slack="U123")

# nomes e valores de exemplo: troque "U123" por um id_slack da aba solicitantes
# de centros_de_custo.xlsx; um solicitante fora do cadastro é escalado
conversa.enviar("Preciso do comprovante da Vanguarda Tecnologia de março")   # pede a data ou o valor
conversa.enviar("Foi o de R$ 1.500,00")   # completa o pedido; envia se o pagamento existir, senão escala
```

### Como testar a memória persistente

Com as dependências de desenvolvimento instaladas, execute:

```bash
python -m pytest testes/test_memoria.py -v --no-cov
```

O teste abre um banco SQLite temporário, pede um comprovante, cria outra instância da Selma e
retoma a conversa com o valor que faltava. Também confirma que sessões diferentes não se misturam.

Para habilitar no seu próprio código, passe uma instância de `MemoriaSQLite("saidas/memoria.sqlite3")`
e um identificador de sessão à classe `Conversa`. Use o mesmo canal, solicitante e sessão após a reinicialização.
A memória salva somente os campos estruturados pendentes e a necessidade de revisão, não o histórico bruto do LLM.
Após concluir ou escalar, exclui o contexto pendente. É uma simulação local, sem autenticação real ou concorrência;
o banco não deve ser compartilhado ou publicado.

## Engenharia

- **Testes:** 306 testes automatizados, cobrindo os leitores, o tratamento, as 6 regras, a memória de conversa, a
  segurança, cada bloqueio da trava final e dois testes de integração na base real. Eles rodam no GitHub Actions a cada push.
- **Tipos:** a decisão e os campos do pedido têm o formato declarado em `src/agente/tipos.py`, conferido pelo `mypy`.
- **Tratamento como pipeline:** etapas pequenas encadeadas com `.pipe()`, sem estado global. As métricas de qualidade
  ficam em funções separadas.
- **Segurança:** uma trava final refaz as regras 1, 2 e 4 antes de cada envio e barra qualquer resposta com conta, código de barras, CPF ou CNPJ, inclusive formatados com pontos. O texto enviado ao modelo exclui os metadados do solicitante e passa por mascaramento de e-mails, números longos e CPF/CNPJ; texto livre pode conter outros dados pessoais. O histórico enviado ao modelo guarda no máximo 5 turnos e é apagado quando a pessoa muda de assunto. A chave da API só existe como variável de ambiente.
- **Parâmetros num lugar só:** tudo o que dá para ajustar sem mexer na lógica está em `src/agente/parametros.py`.

## Organização das pastas

```
dados/              onde a base deve ser colocada (fora do Git)
src/tratamento/     leitura e limpeza dos comprovantes (pipeline em consolidacao.py)
src/agente/         pedidos, extração, decisão, conversa, resposta, segurança e tipos
src/texto.py        funções de texto usadas pelos dois domínios
src/cadastro.py     leitura de centros_de_custo.xlsx, usada pelos dois domínios
telas_atualizadas/  sete telas do protótipo em SVG
testes/             testes automatizados
resultados/         predicoes.csv, avaliação no treino e comparação com o Gemini
docs/               arquitetura, parâmetros, qualidade dos dados, segurança, uso de IA e custo
notebooks/          notebooks do Colab
scripts/            comparação entre Gemini e regras, simulação de custo
executar.py         roda tudo de uma vez
```

## Onde está cada entrega

| Entrega | Arquivo |
|---|---|
| Apresentação e telas do protótipo | [Guia da demonstração](#apresentação-e-protótipo) |
| Predições dos 7.800 pedidos | [resultados/predicoes.csv](resultados/predicoes.csv) |
| Decisões de arquitetura e onde entra a pessoa | [docs/arquitetura.md](docs/arquitetura.md) |
| Relatório de qualidade dos dados | [docs/qualidade_dados.md](docs/qualidade_dados.md) |
| Testes | [testes/](testes/) |
| Uso de IA | [docs/uso_ia.md](docs/uso_ia.md) |
| Parâmetros (o que o case pede e o que está previsto) | [docs/parametros.md](docs/parametros.md) |
| Segurança (envio indevido, vazamento, prompt injection e chave da API) | [docs/seguranca.md](docs/seguranca.md) |
| Custo e tempo de espera, antes e depois da Selma | [docs/custo.md](docs/custo.md) |

O `predicoes.csv` tem as mesmas colunas do CSV de treino: `id_pedido`, `acao`, `protocolo`, `arquivo`,
`justificativa` e `resposta_rascunho`. Quando a ação é pedir informação e o pedido trouxe o mês, a coluna
`protocolo` lista os candidatos separados por `|`, como no treino.

## Limitações e próximos passos

- A Selma deixa a resposta pronta, mas não envia pelo Slack ou por e-mail.
- A base tem os registros dos pagamentos, mas não os PDFs, então o comprovante em si não é anexado.
- A memória em SQLite é opcional e não está ligada a um canal de verdade. O `executar.py`
  processa os pedidos da base um a um, como eles vêm no case.
- Valores que parecem estar em centavos só são marcados para revisão, não corrigidos sozinhos.
- Próximo passo de produto: a minha expectativa é que a Selma mande os casos para um canal de Slack dos
  responsáveis no financeiro, com o rascunho da resposta e o motivo (escalado, revisar antes de enviar), para uma
  pessoa aprovar ou assumir. Isso ainda não está feito.
- Outro próximo passo: montar uma base com os PDFs dos comprovantes, ligada pelo protocolo, para a Selma já anexar o
  documento na resposta em vez de só citar os dados do pagamento.
- Próximos passos de engenharia: guardar as datas como data e salvar em Parquet, trocar o `apply` linha a linha do
  tratamento por um `merge`, e ampliar o tratamento da base para múltiplos anos.

## Revisão de confiabilidade

- Datas de pedidos sem ano explícito usam o ano da solicitação; mês/ano e datas inválidas são tratados separadamente. A consolidação da base do case continua limitada a 2026.
- Centros de custo carregam a origem da evidência. Frequência, cadastro aproximado ou ausência de informação não autorizam envio.
- O indicador interno `envio_automatico_permitido` só pode ser verdadeiro depois da trava de segurança e sem pendência de revisão; não executa nenhum envio.
- A memória tem escopo de pedido em aberto e é limpa ao concluir/escalar ou ao mudar de assunto. Uma revisão pendente permanece no segundo turno.
- Fornecedor citado por uma palavra só ("da Tecnologia") pode virar envio previsto, mas sempre com revisão, nunca automático.
- O CSV de entrega mantém as seis colunas do contrato do treino; o detalhado contém também as colunas de diagnóstico. O pipeline verifica IDs únicos, cobertura e quantidade antes da exportação.
- Para avaliar a revisão com os dados privados, rode `python executar.py --saida resultados_revisao` para reproduzir a avaliação sem sobrescrever os resultados anteriores (use `OLX_LLM=nenhum` para desativar chamadas externas).
- Qualidade de código: nenhuma função passa de 15 de complexidade cognitiva, não há `except Exception`, e a cobertura mínima de 95% é exigida no CI. Os comandos estão na seção "Testes e cobertura de código".
