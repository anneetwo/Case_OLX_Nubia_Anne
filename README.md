# Case OLX: agente para pedidos de comprovante de pagamento

Áreas internas pedem ao financeiro comprovantes de pagamentos já feitos. Os pedidos chegam por CSV, Slack e
e-mail, em texto livre. Este projeto lê 150 mil registros de comprovantes espalhados em 175 arquivos
(XML, TXT e Excel), limpa e unifica a base, e decide para cada um dos 8.000 pedidos se o agente deve
**enviar** o comprovante, **pedir informação** ou **escalar** para uma pessoa do financeiro, seguindo as 6 regras
da política de atendimento.

## Resultado

| | |
|---|---|
| Pagamentos únicos na base tratada | 147.206 (de 149.947 registros lidos) |
| Acerto no treino (200 pedidos com gabarito), ação e protocolo | 100% |
| Envios indevidos no treino (o erro mais grave) | 0 |
| Pedidos processados | 8.000 em cerca de 80 s, sem custo de API |
| Ações nos 7.800 sem gabarito | 3.900 enviar, 1.952 escalar, 1.948 pedir informação |

O acerto de 100% é otimista, porque as regras foram ajustadas olhando o treino. Detalhes e ressalvas em
[`resultados/avaliacao_treino.md`](resultados/avaliacao_treino.md).

## Como rodar do zero

Precisa de Python 3.10 ou mais novo.

```bash
git clone <este repositório> && cd case-olx
python -m venv .venv && source .venv/bin/activate      # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Coloque a base.** A base do case não está no repositório (regra do case). Descompacte o
`base_candidato.zip` dentro de `dados/`, de modo que exista `dados/base_candidato/centros_de_custo.xlsx`.
Veja [`dados/LEIA-ME.md`](dados/LEIA-ME.md).

```bash
python executar.py          # trata os dados, roda o agente e gera resultados/predicoes.csv
python -m pytest testes     # 33 testes; o de integração roda só se a base estiver em dados/
```

**LLM (opcional).** Sem configuração nenhuma, o agente roda só com regras, e assim foram geradas as
predições. Para ligar o Gemini como rede de segurança da extração, crie uma chave grátis no
[Google AI Studio](https://aistudio.google.com/apikey) e rode:

```bash
export GEMINI_API_KEY="sua-chave"        # nunca coloque a chave no código nem no Git
python executar.py
python scripts/comparar_llm.py           # compara Gemini x regras nos 200 pedidos de treino
```

No Google Colab, os notebooks em [`notebooks/`](notebooks/) fazem o mesmo passo a passo, com explicações.

## O que tem em cada pasta

```
dados/                  onde a base deve ser colocada (não versionada)
src/tratamento/         leitura e limpeza dos comprovantes
    normalizacao.py       protocolo, data, valor, CNPJ e máscara de conta
    leitores.py           XML (2 layouts + arquivos quebrados), TXT (3 layouts), Excel
    consolidacao.py       descarte, deduplicação (2ª via), correção de data, centro de custo
src/agente/             o agente
    pedidos.py            lê CSV, Slack e .eml num formato único
    extracao.py           tira fornecedor, data, mês, valor e "folha" do texto
    decisao.py            acha o pagamento e aplica as 6 regras
    resposta.py           resposta rascunho (até 5 linhas, conta mascarada)
    llm.py                extração por Gemini ou Ollama, opcional e validada
    avaliacao.py          compara com o gabarito
testes/                 testes automatizados (pytest)
resultados/             predicoes.csv, predicoes_detalhado.csv e avaliacao_treino.md
docs/                   arquitetura, qualidade de dados, uso de IA, custo e apresentação
notebooks/              notebooks do Colab (exploração dos dados e agente passo a passo)
scripts/                utilitários (comparação Gemini x regras)
executar.py             roda tudo
```

## Entregáveis do case

| Item pedido | Onde está |
|---|---|
| README | este arquivo |
| Organização de pastas | acima |
| Decisões de arquitetura e pontos de intervenção humana | [`docs/arquitetura.md`](docs/arquitetura.md) |
| Testes automatizados | [`testes/`](testes/) |
| Relatório de qualidade de dados | [`docs/qualidade_dados.md`](docs/qualidade_dados.md) |
| `predicoes.csv` dos 7.800 pedidos | [`resultados/predicoes.csv`](resultados/predicoes.csv) |
| Registro do uso de IA | [`docs/uso_ia.md`](docs/uso_ia.md) |
| Estimativa de custo | [`docs/custo.md`](docs/custo.md) |

O `predicoes.csv` usa as colunas do gabarito de treino: `id_pedido, acao, protocolo, arquivo,
justificativa, resposta_rascunho`. Em `pedir_informacao`, a coluna `protocolo` lista os candidatos separados
por `|` quando o pedido trouxe mês ou data, como no gabarito.

## O que ficou fora do escopo

- Envio real das respostas (Slack, e-mail). O agente gera rascunhos; enviar fica para a integração em produção.
- Anexar o PDF do comprovante. A base só tem os registros, não os documentos.
- Conversa de várias mensagens: quando o agente pergunta data ou valor, a resposta do solicitante entraria
  como um novo pedido.
- Correção automática dos valores que parecem estar em centavos: eles são só sinalizados (ver relatório de dados).
