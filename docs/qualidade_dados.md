# Relatório de qualidade de dados

Números da última execução (`resultados/intermediarios/qa_resumo.csv`, gerado por `python executar.py`).

## Resumo

| Etapa | Registros |
|---|---|
| Lidos das 3 origens | 149.947 (o enunciado fala em 150.000) |
| Descartados por não ter protocolo | 900 |
| Cópias e 2ª vias juntadas | 1.841 |
| **Pagamentos únicos na base final** | **147.206** |

Ficaram de fora 68 linhas de TXT tão danificadas que nem o protocolo sobrou. Elas estão contadas no `qa`
(`txt_linhas_perdidas`).

## Defeitos encontrados e tratamento

| # | Defeito | Onde | Quantidade | Tratamento | Resultado |
|---|---|---|---|---|---|
| 1 | Dois layouts de XML no mesmo arquivo | XML | 26.482 v1, 20.011 v2 | Leitor detecta o layout por elemento | Lido |
| 2 | `&` sem escape e caracteres de controle | XML | 3 arquivos | Escapa e tenta de novo | Lido |
| 3 | XML quebrado (tag errada, arquivo cortado) | XML | 7 arquivos | Plano C: extrai os blocos por regex | 3.497 registros recuperados |
| 4 | `&amp;` dentro do nome no XML lido por regex | XML | dezenas | `html.unescape` | Corrigido |
| 5 | Três layouts de TXT (`;`, barra vertical e largura fixa) | TXT | 20 / 15 / 15 arquivos | Layout detectado pela 1ª linha | Lido |
| 6 | Codificação Latin-1 | TXT | 8 arquivos | Tenta UTF-8 e cai para Latin-1 | Lido |
| 7 | Separador faltando (`R$ 4.101,12Cobalto...`) | TXT | ~90 linhas | Leitura por regex que acha cada campo pelo formato | 93 linhas recuperadas |
| 8 | Barra vertical a mais, deslocando as colunas | TXT | 68 linhas | Remove o campo vazio extra | Recuperadas |
| 9 | Linha de largura fixa cortada ou desalinhada | TXT | dezenas | Regex; só aceita se achar o protocolo | Parte recuperada; 68 linhas sem protocolo perdidas |
| 10 | Linhas `TOTAL` de rodapé | TXT e Excel | 30 | Ignoradas de propósito | Não entram como registro |
| 11 | Cabeçalho em linha variável, nomes e ordem de colunas diferentes | Excel | 49 abas | Procura o cabeçalho nas 10 primeiras linhas com um mapa de sinônimos | Lido |
| 12 | Abas auxiliares (`aux`) | Excel | 9 abas | Ignoradas | Não são pagamento |
| 13 | Data como número serial do Excel | Excel | 15.232 | Convertida | Lido |
| 14 | Datas em formatos variados (`07-jan-2026`, `20/07/26`, ISO) | todas | — | `parse_data` aceita todos | Lido |
| 15 | Data impossível (`24/13/2026`, `30/02/26`) ou vazia | todas | 1.823 registros brutos | Data dos protocolos vizinhos (o protocolo segue a ordem das datas) | Corrigida; 21 marcadas como incertas |
| 16 | Ano digitado errado (2016, 2027, 2062) | todas | 431 pagamentos | Mesma correção pelo protocolo | Corrigida e marcada (`data_suspeita`) |
| 17 | Valor negativo | todas | 453 brutos / 446 pagamentos | Valor absoluto | Corrigido e marcado (`valor_negativo`) |
| 18 | Valor zerado ou vazio | todas | 1.484 brutos | Completado com outra cópia quando existe | 1.450 pagamentos seguem sem valor (`valor_ausente`) e continuam na base |
| 19 | Valor que parece estar em centavos (`1394026,00` para fornecedor que recebe ~R$ 14 mil) | todas | 325 | Só sinalizado: inteiro e 50 vezes acima da mediana do fornecedor | Marcado (`valor_suspeito`), revisão humana |
| 20 | Registro sem protocolo | todas | 900 | Descartado (sem protocolo não há o que devolver) | `registros_descartados.csv` |
| 21 | Mesmo protocolo em vários arquivos (cópia ou 2ª via) | todas | 1.841 | Regra 3: vale a 2ª via; campos vazios completados pelas cópias | Nenhuma cópia com valor ou CNPJ divergente |
| 22 | Centro de custo vazio, mal escrito (`CCJUR02`) ou inexistente (`CC-MKT-92`) | todas | 3.056 pagamentos | Normaliza; se não existir, usa o CC padrão do fornecedor (regra 2) | Todos os pagamentos com CC válido |
| 23 | Nome do favorecido com erro (`Enenharia`) ou CNPJ com zeros a menos | todas | 2.725 nomes diferentes do cadastro | Fornecedor achado por CNPJ, depois nome, depois nome parecido (≥ 0,88) | Nome oficial em `fav_canonico` |
| 24 | Fornecedor fora do cadastro | todas | 925 pagamentos | CC mais frequente daquele CNPJ nos próprios comprovantes | Resolvido |

## O que foi sinalizado e não corrigido

- `valor_suspeito` (325): pode ser erro de centavos, mas também pode ser um pagamento grande de verdade.
- `data_incerta` (21): os protocolos vizinhos tinham datas diferentes; foi usada a do anterior.
- `valor_ausente` (1.450): o pagamento existe, mas o valor não. O agente ainda acha esse pagamento por fornecedor e data.

## Conferências automáticas

- Protocolo único depois da deduplicação; todo pagamento com centro de custo válido; todas as datas em 2026.
- Dos 238 protocolos citados no gabarito de treino, 235 estão na base, e os 130 casos com
  arquivo no gabarito batem com o arquivo escolhido (regra da 2ª via). Três protocolos do gabarito
  (PAG-2026-070713, PAG-2026-130957, PAG-2026-134454) não aparecem em nenhum arquivo da base.
