# Qualidade dos dados

Este relatório descreve o que foi lido, o que foi consolidado, quais inconsistências foram encontradas e como cada tipo de problema foi tratado. A prioridade foi preservar pagamentos recuperáveis e **não inventar valores ou datas quando não havia evidência suficiente**.


Esses números saem do arquivo `resultados/intermediarios/qa_resumo.csv`, que é gerado toda vez que rodo `python executar.py`.

## 1. Resultado da leitura e consolidação

Li 149.947 registros nas três origens (o enunciado fala em 150.000). Descartei 900 que não tinham protocolo e juntei
1.841 cópias e segundas vias. Fiquei com 147.206 pagamentos diferentes.

Também ficaram de fora 68 linhas de TXT tão estragadas que não sobrou nem o protocolo. Elas aparecem no resumo
como `txt_linhas_perdidas`.

## 2. Problemas encontrados e tratamentos aplicados

| Problema | Onde | Quantos | O que fiz |
|---|---|---|---|
| Dois layouts de XML misturados no mesmo arquivo | XML | 26.482 no v1 e 20.011 no v2 | O leitor reconhece o layout de cada registro |
| `&` sem escape e caracteres estranhos | XML | 3 arquivos | Corrijo o texto e leio de novo |
| XML quebrado (tag errada ou arquivo cortado) | XML | 7 arquivos | Leio os blocos por regex e recupero 3.497 registros |
| `&amp;` sobrando no nome do fornecedor | XML | algumas dezenas | Converto para `&` |
| Três layouts de TXT (ponto e vírgula, barra vertical e largura fixa) | TXT | 20, 15 e 15 arquivos | Descubro o layout pela primeira linha |
| Arquivo em Latin-1 em vez de UTF-8 | TXT | 8 arquivos | Tento UTF-8 e, se falhar, Latin-1 |
| Separador faltando, como `R$ 4.101,12Cobalto...` | TXT | cerca de 90 linhas | Leio a linha por regex, campo a campo (93 linhas recuperadas assim, contando as de largura fixa) |
| Barra vertical a mais, que empurra as colunas | TXT | 68 linhas | Tiro o campo vazio a mais |
| Linha de largura fixa cortada ou desalinhada | TXT | algumas dezenas | Leio por regex quando o protocolo aparece; as outras são as 68 perdidas |
| Linha de total no fim do arquivo | TXT e Excel | 30 | Ignoro, porque não é pagamento |
| Cabeçalho em linhas diferentes e colunas com nomes e ordens diferentes | Excel | 49 abas | Procuro o cabeçalho nas 10 primeiras linhas usando uma lista de nomes possíveis |
| Abas auxiliares (`aux`) | Excel | 9 abas | Ignoro |
| Data como número do Excel | Excel | 15.232 | Converto para data |
| Datas escritas de vários jeitos (`07-jan-2026`, `20/07/26`, `2026-01-07`) | todas | muitas | Aceito todos os formatos |
| Data impossível (`24/13/2026`, `30/02/26`) ou vazia | todas | 1.823 registros | Uso a data dos protocolos vizinhos; em 21 casos os vizinhos não concordavam e marquei como incerta |
| Ano digitado errado (2016, 2027, 2062) | todas | 430 pagamentos | Mesma correção pelos vizinhos; ficam marcados em `data_suspeita` |
| Valor negativo | todas | 446 pagamentos | Uso o valor sem o sinal e marco em `valor_negativo` |
| Valor zerado ou vazio | todas | 1.484 registros | Completo com outra cópia do mesmo protocolo quando existe; 1.450 pagamentos continuam sem valor, mas ficam na base |
| Valor que parece estar em centavos (`1394026,00` para um fornecedor que costuma receber uns R$ 14 mil) | todas | 325 | Só marquei em `valor_suspeito`, porque pode ser um pagamento grande de verdade |
| Registro sem protocolo | todas | 900 | Descarto, porque sem protocolo não tenho o que devolver |
| Mesmo protocolo em vários arquivos | todas | 1.841 | Fico com a 2ª via, como a política manda, e completo o que estiver vazio com as outras cópias. Nenhuma cópia tinha valor ou CNPJ diferente |
| Centro de custo vazio, mal escrito (`CCJUR02`) ou que não existe (`CC-MKT-92`) | todas | 3.056 pagamentos | Arrumo o formato; se mesmo assim não existir, uso o centro de custo padrão do fornecedor |
| Nome do fornecedor com erro de digitação (`Enenharia`) ou CNPJ sem os zeros da frente | todas | 2.725 nomes diferentes do cadastro | Acho o fornecedor pelo CNPJ, depois pelo nome e depois por nome parecido |
| Fornecedor que não está no cadastro | todas | 925 pagamentos | Uso o centro de custo que mais aparece para aquele CNPJ |

## 3. Inconsistências mantidas para revisão

- 325 valores que podem estar em centavos.
- 21 datas corrigidas em que os protocolos vizinhos tinham datas diferentes (usei a do anterior).
- 1.450 pagamentos sem valor. Eles continuam na base, e o agente ainda consegue achá-los pelo fornecedor e pela data.

## 4. Verificações automáticas de consistência

- Depois de juntar as cópias, cada protocolo aparece uma vez só.
- O centro de custo e sua origem são registrados; evidências frágeis ou desconhecidas não autorizam envio.
- Todas as datas são de 2026.
- O gabarito de treino cita 238 protocolos, e 235 estão na base. Os outros três (PAG-2026-070713, PAG-2026-130957 e
  PAG-2026-134454) não aparecem em nenhum arquivo. Nos 130 casos em que o gabarito diz o arquivo, o arquivo que eu
  escolhi é o mesmo.


## 5. Observações da revisão

A coluna cc_origem distingue comprovante, cadastro, cadastro aproximado, frequência e desconhecido. Os dois últimos tipos de inferência frágil (frequência e cadastro aproximado) e a origem desconhecida exigem escalonamento. O resumo de qualidade foi regenerado com a base original e confirmou 149.947 registros lidos e 147.206 pagamentos únicos.
