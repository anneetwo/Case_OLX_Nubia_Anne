# Arquitetura da Selma

Este documento apresenta o fluxo de ponta a ponta, a responsabilidade de cada componente e os pontos em que uma pessoa precisa participar. A separação central é: **as regras determinísticas identificam, autorizam e decidem; o LLM apenas ajuda a interpretar pedidos quando necessário**.


## 1. Fluxo de um pedido

```
comprovantes (XML, TXT, Excel)               pedidos (CSV, Slack, e-mail)
          |                                            |
  limpeza e junção dos arquivos                leitura num formato só
          |                                    (a área de quem pediu vem do cadastro)
  base única: 147.206 pagamentos                       |
          |                                    entender o texto (regras)
          +-------------------------------->           |
                                               achar o pagamento e aplicar as 6 regras
                                                       |
                                               escrever a resposta
                                                       |
                                 enviar     pedir informação     escalar (vai para o financeiro)
```

## 2. Componentes e decisões de arquitetura

**Leitura dos arquivos (`src/tratamento/leitores.py`).** Fiz um leitor para cada formato, e todos devolvem o
registro no mesmo formato. Como os arquivos não seguem o layout direito, cada leitor tem um plano B: XML quebrado
é lido por regex, e linha de TXT fora do padrão também. Tudo o que acontece na leitura fica contado, e esses números
viraram o relatório de qualidade dos dados.

**Limpeza (`src/tratamento/consolidacao.py`).** No começo eu descartava qualquer registro com data ou valor
inválido. Na revisão vi que isso apagava 3.635 pagamentos que existem de verdade, e o agente acabaria dizendo
"não achei" para pedidos que tinham resposta. Agora só descarto o que não tem protocolo. Também descobri que o
número do protocolo acompanha a ordem das datas, então uso os protocolos vizinhos para corrigir datas erradas.

**Entender o texto (`src/agente/extracao.py`).** Os pedidos seguem poucos jeitos de escrever ("pagamento de R$ X
para a Y, feito em Z", "da Y de março", "uns R$ 8,2 mil"...). Por isso usei regras (expressões regulares) em vez de
IA: é de graça, é rápido e dá sempre o mesmo resultado.

**Decisão (`src/agente/decisao.py`).** Essa parte é só regra, sem IA nenhuma. Se nenhum pagamento bate, o pedido é
escalado. Se mais de um bate, o agente pergunta a data ou o valor. Se só um bate, ele confere se é folha (só RH e
Finanças podem receber) e se a pessoa é da área dona do centro de custo. A decisão sobre quem pode ver o quê
precisa ser previsível e fácil de auditar.

**Resposta (`src/agente/resposta.py`).** Usei frases prontas, com os dados encaixados. Assim tenho certeza de que a
conta aparece só com os 4 últimos dígitos e o código de barras nunca aparece.

**Gemini (`src/agente/llm.py`).** Entra só quando as regras não conseguem achar nem o fornecedor nem a palavra
"folha". Ele devolve os campos, eu valido, e a decisão continua nas regras. Na base do case isso não acontece
nenhuma vez, mas no dia a dia as pessoas escrevem de jeitos novos. A chamada ao modelo é feita com o
[Pydantic AI](https://ai.pydantic.dev/): ele valida a saída num modelo tipado (`CamposPedido`), conta os tokens,
guarda o histórico de mensagens e deixa trocar de provedor (Gemini ou Ollama) sem mexer no resto.

**Memória de conversa (`src/agente/conversa.py`).** Quando a Selma pergunta a data ou o valor, a resposta da pessoa
completa o pedido anterior: a `Conversa` guarda os campos já informados e o histórico de mensagens com o LLM.
A opção SQLite salva os campos estruturados e a exigência de revisão por sessão e identidade; o histórico bruto do LLM permanece apenas em RAM. Depois que a Selma envia ou escala, o contexto pendente é excluído e a próxima mensagem é um pedido novo. O `executar.py` continua processando
cada pedido da base como avulso, porque é assim que eles vêm no case.

**Organização das pastas.** `src/tratamento` e `src/agente` são dois domínios que não importam nada um do outro. O que
os dois usam (funções de texto e a leitura do cadastro) fica na pasta de cima: `src/texto.py` e `src/cadastro.py`.

## 3. Alternativas avaliadas e descartadas

- **Deixar a IA decidir cada pedido.** Sairia mais caro e mais lento, e o resultado poderia mudar de uma vez para
  outra. Mandar comprovante para quem não pode é o erro mais grave, então não quis deixar isso nas mãos de um modelo.
- **Deixar a IA escrever a resposta.** Ela poderia mostrar a conta inteira ou inventar algum dado.
- **Busca semântica para achar o fornecedor.** Os nomes erram por digitação, não por sinônimo. Comparar a
  semelhança das letras resolve, e de graça.
- **Aceitar qualquer nome parecido.** Testei e vi que "Oásis Comércio", que não existe, virava "Cais Comércio". Agora
  o nome precisa ser parecido palavra por palavra.

## 4. Pontos de intervenção humana

1. Tudo o que é escalado vai para o financeiro: pedido sem comprovante, pessoa de outra área e folha pedida por
   quem não é de RH ou Finanças. É mais ou menos um quarto dos pedidos. Nesses casos, a resposta não mostra nada do pagamento.
2. Alguns envios saem marcados para alguém conferir antes (coluna `revisar` em `predicoes_detalhado.csv`, 436 dos
   8.000): quando o nome do fornecedor tinha erro de digitação, quando a data foi corrigida, quando o valor é ausente ou suspeito, quando o centro de custo veio do cadastro
   ou quando quem leu o pedido foi o Gemini.
3. Quando o agente pergunta a data ou o valor, ele não lista as opções, porque ainda não sabe se a pessoa pode vê-las.
4. Os dados duvidosos não são corrigidos no chute. Ficam marcados para o financeiro olhar na origem.

## 5. Controles de segurança

- A área de quem pede sempre vem do cadastro. O que a pessoa escreve na assinatura não vale.
- Quem não está no cadastro tem o pedido escalado.
- Todo envio passa por uma trava final, com código separado, que confere de novo as regras 1, 2 e 4. Se algo não
  bater, vira escalar.
- Nenhuma chave de API no código.
- Na camada gratuita do Gemini, o Google pode usar o que é enviado para melhorar os produtos dele. No case os dados
  são fictícios, então tudo bem. Com dados reais, eu usaria a camada paga ou um modelo rodando na própria empresa.
- Os detalhes, incluindo prompt injection e o que vai para fora da empresa, estão em [seguranca.md](seguranca.md).


## 6. Limites e observações para produção

O Pydantic AI estrutura a extração, não autoriza pagamentos. A memória em RAM separa os campos do pedido em aberto do histórico das chamadas ao modelo, limpa o contexto após uma conclusão e preserva a exigência de revisão. SQLite permite retomar o contexto em execução sequencial local. Autenticação do canal, expiração, criptografia e concorrência ficam para integração real.
