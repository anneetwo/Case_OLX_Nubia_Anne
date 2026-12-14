# Decisões de arquitetura

## Visão geral

```
 comprovantes (XML, TXT, Excel)            pedidos (CSV, Slack, e-mail)
            │                                         │
   1. Tratamento de dados                    3. Leitura dos pedidos
   leitores → descarte → deduplicação        um formato único + área do solicitante
   → correção de data → centro de custo      (pelo cadastro, nunca pelo texto)
            │                                         │
   2. Base única de pagamentos ─────────────► 4. Extração (regras; LLM só como reserva)
      147.206 pagamentos                              │
                                             5. Decisão (determinística, 6 regras)
                                                      │
                                             6. Resposta rascunho (modelos de texto, conta mascarada)
                                                      │
                                   enviar ──── pedir_informacao ──── escalar → pessoa do financeiro
```

## Componentes e por que cada um existe

| Componente | O que faz | Por que assim |
|---|---|---|
| `leitores.py` | Um leitor por formato, todos devolvendo o mesmo registro | Os arquivos fogem do layout. Cada leitor tem um plano B (XML quebrado lido por regex, linha de TXT fora do padrão lida por regex) para não perder pagamento em silêncio. Tudo que acontece é contado no `qa`. |
| `consolidacao.py` | Descarta só registros sem protocolo; junta cópias; corrige datas | Descartar por data ou valor ruim fazia sumir 3.635 pagamentos reais, e o agente escalaria "sem comprovante" quando o certo era enviar. O protocolo segue a ordem das datas, então ele serve de referência para corrigir a data. |
| `pedidos.py` | Junta os 3 canais | O canal muda só o envelope; o que importa é quem pediu e o texto. |
| `extracao.py` | Regras (expressões regulares) | Os pedidos seguem poucos modelos de frase. Regras são grátis, instantâneas, reproduzíveis e acertam 100% no treino. |
| `decisao.py` | Acha candidatos e aplica a política | A decisão precisa ser auditável e igual toda vez. Por isso ela nunca fica com o LLM. |
| `resposta.py` | Modelos de texto | Garante a regra 4 por construção (conta mascarada, sem código de barras) e o limite de 5 linhas. |
| `llm.py` | Gemini ou Ollama, opcional | Rede de segurança para frases que as regras não entendem. Só extrai campos, que são validados. |

## Alternativas descartadas

| Alternativa | Por que não |
|---|---|
| Mandar cada pedido inteiro para um LLM decidir a ação | Mais caro e lento, não reproduzível, e um erro de permissão (enviar para quem não pode) é o erro mais grave da política. Regras de permissão não podem depender de um modelo probabilístico. |
| LLM escrevendo a resposta ao solicitante | Risco de vazar conta completa ou inventar dado. Modelos de texto cumprem a regra 4 sempre. |
| Busca semântica (embeddings) para achar o fornecedor | Os nomes diferem por erro de digitação, não por sinônimo. Similaridade de texto (`rapidfuzz`) resolve com custo zero. |
| Descartar registros com data ou valor inválidos | Perdia 3.635 pagamentos, 3 deles candidatos no gabarito. |
| Aceitar qualquer nome parecido (só nota geral ≥ 88) | "Oásis Comércio" (fornecedor que não existe) chegava a casar com "Cais Comércio". Agora o nome tem que ser parecido palavra por palavra. |

## Pontos de intervenção humana (human-in-the-loop)

1. **Toda ação `escalar` vai para uma pessoa do financeiro.** São 25% dos pedidos: sem comprovante (regra 5), área sem
   permissão (regra 2) e folha pedida por quem não é de RH ou Finanças (regra 1). A resposta ao solicitante não revela
   nenhum dado do pagamento nesses casos.
2. **Envios marcados com `revisar = True` passam por um humano antes de sair** (432 dos 8.000, coluna em
   `predicoes_detalhado.csv`). Isso acontece quando:
   - o nome do fornecedor foi reconhecido apesar de erro de digitação;
   - a data do pagamento foi corrigida pelo protocolo e os vizinhos discordavam (`data_incerta`);
   - o valor do registro parece estar em centavos (`valor_suspeito`);
   - a extração veio do LLM.
3. **Em `pedir_informacao` o agente não lista as datas e os valores dos candidatos.** Ele ainda não sabe se o
   solicitante tem permissão para ver aqueles pagamentos, então só pergunta o que falta.
4. **Dados duvidosos ficam marcados, não corrigidos às cegas.** Os 325 valores suspeitos e as 21 datas incertas
   aparecem no relatório de qualidade para o financeiro revisar na origem.

## Segurança e privacidade

- A área do solicitante vem sempre do cadastro (e-mail ou ID do Slack). O que a pessoa escreve na assinatura não conta.
- Solicitante fora do cadastro é escalado.
- Nenhuma chave de API no código; o Gemini lê `GEMINI_API_KEY` do ambiente.
- Na camada gratuita do Gemini, o Google pode usar os dados para melhorar produtos. Aqui os dados são fictícios.
  Em produção, com dados reais de pagamento, usar a camada paga (que não usa os dados) ou o modelo local.
