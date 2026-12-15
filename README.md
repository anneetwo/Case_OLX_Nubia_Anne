# Selma: o agente de comprovantes do case OLX

Esse é o meu case para a OLX. O problema: as áreas da empresa pedem ao financeiro comprovantes de pagamentos que
já foram feitos, e os pedidos chegam por planilha, Slack e e-mail, escritos do jeito de cada um. Os comprovantes
estão espalhados em 175 arquivos (XML, TXT e Excel) que vieram de sistemas diferentes e têm vários erros.

O que eu fiz foi juntar e limpar esses arquivos numa base só e montar a **Selma**, uma agente que lê cada pedido e decide uma
de três coisas: enviar o comprovante, pedir mais informação ou passar o caso para alguém do financeiro (escalar).
Ele segue as 6 regras da política de atendimento.

## Como ficou

- Li 149.947 registros e cheguei a 147.206 pagamentos diferentes.
- Nos 200 pedidos que vieram com resposta (o treino), o agente acertou a ação e o protocolo em todos. Nenhum
  comprovante foi enviado para quem não podia receber, que é o erro mais grave da política.
- Os 8.000 pedidos rodam em mais ou menos 80 segundos, sem gastar nada com API.
- Nos 7.800 pedidos sem resposta: 3.900 envios, 1.952 escalados e 1.948 pedidos de informação.

Preciso ser honesta sobre uma coisa: ajustei as regras olhando o treino, então esse 100% é otimista. Escrevi mais
sobre isso em [resultados/avaliacao_treino.md](resultados/avaliacao_treino.md).

## Como rodar

Precisa de Python 3.10 ou mais novo.

```bash
git clone https://github.com/anneetwo/Case_OLX_N-bia_Anne.git && cd Case_OLX_N-bia_Anne
python -m venv .venv
source .venv/bin/activate          # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### A base de dados

A base do case **não está no repositório**, porque o case pede para não publicar. Ela é o arquivo
`base_candidato.zip` que vem junto com o enunciado do case. Se você está revisando e não recebeu o arquivo, me peça
que eu mando por fora (não por um link público).

Com o zip em mãos, descompacte dentro da pasta `dados/`:

```bash
unzip base_candidato.zip -d dados/
ls dados/base_candidato/centros_de_custo.xlsx   # tem que existir
```

Mais detalhes em [dados/LEIA-ME.md](dados/LEIA-ME.md). Sem a base dá para rodar os testes: só o teste de
integração, que usa a base real, é pulado.

```bash
python executar.py          # limpa os dados, roda o agente e gera resultados/predicoes.csv
python -m pytest testes     # roda os testes
```

Se preferir o Google Colab, os notebooks da pasta [notebooks/](notebooks/) fazem tudo passo a passo.

### Gemini (rede de segurança)

Sem configurar nada, a Selma funciona só com regras, e foi assim que gerei as predições. Com uma chave do
[Google AI Studio](https://aistudio.google.com/apikey), o Gemini entra quando as regras não entendem um pedido.
Rodei de verdade nos 200 pedidos do treino: lendo os pedidos com o Gemini, a Selma acertou 100%, sem nenhum envio
indevido, a uns US$ 1,89 por mês se ele lesse todos os 8.000 pedidos. Detalhes em
[resultados/comparacao_llm.md](resultados/comparacao_llm.md).

```bash
export GEMINI_API_KEY="sua-chave"
python executar.py
python scripts/comparar_llm.py     # compara o Gemini com as regras nos 200 pedidos do treino
```

A chave fica só no ambiente. Ela nunca entra no código nem no Git. A chamada ao Gemini é feita com o
[Pydantic AI](https://ai.pydantic.dev/), que valida a resposta do modelo e guarda o histórico da conversa.

### Conversa com memória

Quando a Selma pergunta a data ou o valor, a resposta da pessoa completa o pedido anterior:

```python
from src.agente.conversa import Conversa
from src.agente.decisao import Agente

agente = Agente(pagamentos, "dados/base_candidato/centros_de_custo.xlsx")   # pagamentos: saída de consolidar()
conversa = Conversa(agente, canal="slack", slack="U123")
conversa.enviar("Preciso do comprovante da Vanguarda Tecnologia de março")   # pede a data ou o valor
conversa.enviar("Foi o de R$ 1.500,00")                                       # agora acha e envia
```

## Organização das pastas

```
dados/              onde a base deve ser colocada (fora do Git)
src/tratamento/     leitura e limpeza dos comprovantes (pipeline em consolidacao.py)
src/agente/         leitura dos pedidos, extração, decisão, conversa e resposta (parâmetros em parametros.py)
src/texto.py        funções de texto usadas pelos dois domínios
src/cadastro.py     leitura de centros_de_custo.xlsx, usada pelos dois domínios
testes/             testes automatizados
resultados/         predicoes.csv e a avaliação no treino
docs/               arquitetura, parâmetros, qualidade dos dados, segurança, uso de IA e custo
notebooks/          notebooks do Colab
scripts/            comparação entre Gemini e regras, simulação de custo
executar.py         roda tudo de uma vez
```

## Onde está cada entrega

- Decisões de arquitetura e onde entra a pessoa: [docs/arquitetura.md](docs/arquitetura.md)
- Testes: [testes/](testes/)
- Relatório de qualidade dos dados: [docs/qualidade_dados.md](docs/qualidade_dados.md)
- Predições dos 7.800 pedidos: [resultados/predicoes.csv](resultados/predicoes.csv)
- Uso de IA: [docs/uso_ia.md](docs/uso_ia.md)
- Parâmetros do agente (o que o case pede e o que está previsto): [docs/parametros.md](docs/parametros.md)
- Segurança (envio indevido, vazamento, prompt injection e chave da API): [docs/seguranca.md](docs/seguranca.md)
- Custo e tempo de espera, antes e depois do agente: [docs/custo.md](docs/custo.md)

O `predicoes.csv` tem as mesmas colunas do CSV de treino: `id_pedido`, `acao`, `protocolo`, `arquivo`,
`justificativa` e `resposta_rascunho`. Quando a ação é pedir informação e o pedido trouxe o mês, a coluna
`protocolo` lista os candidatos separados por `|`, como no treino.

## O que ficou de fora

- Enviar as respostas de verdade pelo Slack ou por e-mail. O agente só deixa o rascunho pronto.
- Anexar o PDF do comprovante. A base tem os registros, mas não os documentos.
- Ligar a conversa a um canal de verdade. A memória existe (`Conversa`), mas o `executar.py` processa os pedidos da
  base um a um, como eles vêm no case.
- Corrigir sozinho os valores que parecem estar em centavos. Eu só marquei esses casos para alguém revisar.
