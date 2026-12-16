# Selma: o agente de comprovantes do case OLX

[![testes](https://github.com/anneetwo/Case_OLX_N-bia_Anne/actions/workflows/testes.yml/badge.svg)](https://github.com/anneetwo/Case_OLX_N-bia_Anne/actions/workflows/testes.yml)

A Selma é uma agente que atende os pedidos de comprovante de pagamento que chegam ao financeiro. Ela lê o pedido,
acha o pagamento certo numa base de 147 mil comprovantes e decide entre **enviar**, **pedir mais informação** ou
**escalar** para uma pessoa, sempre seguindo as 6 regras da política de atendimento.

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
   pessoa completa o pedido anterior.

## Resultados

| | |
|---|---|
| Registros lidos | 149.947 |
| Pagamentos únicos depois do tratamento | 147.206 |
| Acerto no treino (200 pedidos com gabarito), ação e protocolo | 100% |
| Envios para quem não podia receber | 0 |
| Pedidos sem gabarito respondidos (`predicoes.csv`) | 7.800: 3.900 envios, 1.952 escalados e 1.948 pedidos de informação |
| Tempo para rodar tudo | cerca de 60 segundos, sem custo de API |
| Gemini lendo os 200 pedidos do treino no lugar das regras | 100% de acerto, 0 envios indevidos, cerca de US$ 1,89 por mês para 8.000 pedidos |
| Trabalho na mão hoje, cenário médio | 667 horas por mês (8.000 pedidos × 5 minutos), cerca de 4 pessoas a 168 h por mês |
| Trabalho que sobra com a Selma | 174 horas por mês (2.002 escalados a 5 minutos e 432 revisões a 1 minuto), uma economia de 493 horas |

Um cuidado: ajustei as regras olhando o treino, então o 100% é otimista. A distribuição das ações nos 8.000 pedidos
ficou igual à do treino, o que é um bom sinal, mas não prova que todas as decisões estão certas. As horas são
estimativas: os 5 minutos por pedido são uma suposição minha, e as premissas completas, com os cenários de 3 e 8
minutos, estão em [docs/custo.md](docs/custo.md). Mais em
[resultados/avaliacao_treino.md](resultados/avaliacao_treino.md) e
[resultados/comparacao_llm.md](resultados/comparacao_llm.md).

## Como rodar

**1. Baixe o código e instale as dependências** (Python 3.10 ou mais novo):

```bash
git clone https://github.com/anneetwo/Case_OLX_N-bia_Anne.git
cd Case_OLX_N-bia_Anne
python -m venv .venv
source .venv/bin/activate          # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**2. Coloque a base de dados.** A base **não está no repositório**, porque o case pede para não publicar. Ela é o
arquivo `base_candidato.zip` que vem com o enunciado. Se você está revisando e não recebeu o arquivo, me peça que eu
mando por fora, não por link público.

```bash
unzip base_candidato.zip -d dados/
ls dados/base_candidato/centros_de_custo.xlsx      # tem que existir
```

Se a base estiver em outro lugar, use `python executar.py --base /caminho/para/base_candidato`.

**3. Rode tudo:**

```bash
python executar.py
```

Isso limpa os dados, roda a Selma nos 8.000 pedidos e grava em `resultados/` o `predicoes.csv`, o
`predicoes_detalhado.csv` e a `avaliacao_treino.md`.

**4. Rode os testes e as checagens de qualidade:**

```bash
pip install -r requirements-dev.txt
ruff check .            # lint
ruff format --check .   # formatação
complexipy              # complexidade cognitiva de cada função (máximo 15)
python -m pytest        # testes, com cobertura mínima de 95%
mypy src --ignore-missing-imports
```

Sem a base, os testes rodam com dados de exemplo e só os 2 de integração, que precisam da base real, são pulados.
O GitHub roda as cinco checagens a cada push; se uma falhar, o build fica vermelho.

**5. (Opcional) Ligue o Gemini.** Sem chave, a Selma funciona só com regras, e foi assim que as predições foram
geradas. Com uma chave gratuita do [Google AI Studio](https://aistudio.google.com/apikey):

```bash
export GEMINI_API_KEY="sua-chave"        # fica só no ambiente, nunca no código nem no Git
python executar.py
python scripts/comparar_llm.py           # compara o Gemini com as regras nos 200 pedidos do treino
```

Se preferir o Google Colab, os notebooks da pasta [notebooks/](notebooks/) fazem tudo passo a passo.

### Exemplo: conversa com memória

```python
from src.agente.conversa import Conversa
from src.agente.decisao import Agente
from src.tratamento.consolidacao import consolidar

pagamentos, _, _ = consolidar("dados/base_candidato")
agente = Agente(pagamentos, "dados/base_candidato/centros_de_custo.xlsx")
conversa = Conversa(agente, canal="slack", slack="U123")

# nomes de exemplo
conversa.enviar("Preciso do comprovante da Vanguarda Tecnologia de março")   # pede a data ou o valor
conversa.enviar("Foi o de R$ 1.500,00")                                       # agora acha e envia
```

## Engenharia

- **Testes:** 244 testes automatizados, com 99% de cobertura de linhas e ramos (o CI exige pelo menos 95%).
  Cobrem cada formato de data e de valor, os leitores, o pipeline inteiro numa base pequena criada no teste,
  as 6 regras, a memória de conversa (inclusive guardar e restaurar) e a segurança.
- **Funções pequenas:** nenhuma função passa de 15 de complexidade cognitiva (a métrica do SonarLint), conferido
  pelo `complexipy` no CI. Formatos de data, layouts de TXT e tipos de resposta viraram tabelas de funções
  pequenas, cada uma testável sozinha.
- **Lint e formatação:** `ruff` com as regras padrão mais complexidade (C90), exceção genérica (BLE), bugbear (B),
  pylint (PL) e outras, configuradas em `pyproject.toml`. Nenhum `except Exception`.
- **Tipos:** a decisão e os campos do pedido têm o formato declarado em `src/agente/tipos.py`, conferido pelo `mypy`.
- **Tratamento como pipeline:** etapas pequenas encadeadas com `.pipe()`, sem estado global. As métricas de qualidade
  ficam em funções separadas.
- **Segurança:** uma trava final refaz as regras 1, 2 e 4 antes de cada envio. O texto que vai para o Gemini não
  leva nome, e-mail nem número de conta. A chave da API só existe como variável de ambiente.
- **Parâmetros num lugar só:** tudo o que dá para ajustar sem mexer na lógica está em `src/agente/parametros.py`.

## Organização das pastas

```
dados/              onde a base deve ser colocada (fora do Git)
src/tratamento/     leitura e limpeza dos comprovantes (pipeline em consolidacao.py)
src/agente/         pedidos, extração, decisão, conversa, resposta, segurança e tipos
src/texto.py        funções de texto usadas pelos dois domínios
src/cadastro.py     leitura de centros_de_custo.xlsx, usada pelos dois domínios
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
- A memória de conversa existe (`Conversa`), mas ainda não está ligada a um canal de verdade. O `executar.py`
  processa os pedidos da base um a um, como eles vêm no case.
- Valores que parecem estar em centavos só são marcados para revisão, não corrigidos sozinhos.
- Próximo passo de produto: a minha expectativa é que a Selma mande os casos para um canal de Slack dos
  responsáveis no financeiro, com o rascunho da resposta e o motivo (escalado, revisar antes de enviar), para uma
  pessoa aprovar ou assumir. Isso ainda não está feito.
- Outro próximo passo: montar uma base com os PDFs dos comprovantes, ligada pelo protocolo, para a Selma já anexar o
  documento na resposta em vez de só citar os dados do pagamento.
- Próximos passos de engenharia: guardar as datas como data e salvar em Parquet, trocar o `apply` linha a linha do
  tratamento por um `merge`, e deixar o ano de referência como parâmetro.
