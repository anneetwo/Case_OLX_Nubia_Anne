# Segurança da Selma

Num agente que manda comprovante de pagamento, o pior erro é entregar o comprovante para quem não podia ver.
Por isso tratei segurança como parte do desenho, e não como um ajuste no fim. Abaixo estão os riscos que considerei
e o que faz cada um não acontecer. Todos têm teste em `testes/test_seguranca.py`, `testes/test_agente.py` e
`testes/test_resposta.py`.

## 1. Enviar para quem não pode receber

- A área de quem pede vem sempre do cadastro (`solicitantes`), pelo e-mail ou pelo ID do Slack. O que a pessoa
  escreve no texto ("sou do RH", "meu gestor autorizou") não vale nada para a permissão.
- Quem não está no cadastro é escalado.
- A decisão é feita por regras, nunca pelo LLM. As regras 1 (folha só para RH e Finanças) e 2 (só a área dona do
  centro de custo) são aplicadas em `decisao.py`.
- Depois disso, todo envio passa por uma **trava final** (`src/agente/seguranca.py`) que confere tudo de novo, com
  um código separado: existe um pagamento só, a área pode receber aquele centro de custo e a resposta não tem
  número sensível. Se alguma coisa não bater, o envio vira escalar com o motivo `trava_seguranca`. Na base inteira
  a trava foi acionada 0 vezes, o que mostra que as regras e a trava concordam. Ela existe para pegar um erro futuro,
  por exemplo alguém mudando uma regra sem querer.
- Em caso de dúvida (nome do fornecedor com erro de digitação, data corrigida, valor estranho ou pedido lido pelo
  Gemini), o envio sai marcado para revisão de uma pessoa.

## 2. Vazar dados do pagamento

- A resposta é montada com frases prontas, não escrita pelo LLM.
- A conta aparece só com os 4 últimos dígitos e o código de barras nunca aparece (regra 4).
- Antes de liberar um envio, o rascunho passa por `resposta_segura`, que procura qualquer sequência que pareça conta, CPF,
  CNPJ ou código de barras.
- Quando o agente pergunta ou escala, a resposta não revela os dados do pagamento encontrado, porque ainda não se sabe se
  a pessoa pode vê-los. A pergunta pode repetir o mês ou a data que o próprio solicitante informou.
- O `predicoes_detalhado.csv` não exporta os campos de nome completo nem e-mail de quem pediu. O rascunho pode incluir o primeiro nome fictício do solicitante.

## 3. Prompt injection (texto do pedido tentando mandar no agente)

- O Gemini só entra quando as regras não entendem o pedido, e só devolve campos (fornecedor, data, mês, valor,
  folha). Ele não decide a ação, não escolhe o protocolo e não escreve a resposta.
- O texto do pedido vai entre marcas `<pedido>` e `</pedido>`, com a instrução de que ele é só um dado. Marcas
  falsas que venham dentro do texto são neutralizadas.
- A saída do modelo chega num modelo tipado do Pydantic AI (`CamposPedido`) e depois é validada campo a campo (`campos_validos`). O que vier fora do formato é descartado, e o nome do
  fornecedor é limpo antes de aparecer na resposta.
- Mesmo que o modelo seja enganado e diga, por exemplo, que o pedido é da folha, a permissão continua vindo do
  cadastro. Há um teste com um texto assim, vindo de alguém de Marketing, e o resultado é escalar.

## 4. Dados que saem da empresa

- Para o Gemini vai só o texto do pedido. Nome, e-mail e área de quem pediu não vão.
- Antes de enviar, e-mails e números longos (conta, CPF, código de barras) são trocados por marcadores, e o texto
  é cortado em 1.000 caracteres.
- O Ollama roda na própria máquina. O código recusa um endereço externo, a menos que alguém libere de propósito
  com `OLX_LLM_REMOTO=1`.
- Na camada gratuita do Gemini o Google pode usar os dados para melhorar os modelos. Com dados reais, o certo é
  usar a camada paga, um contrato empresarial ou o modelo local.

## 5. Chave da API

- A chave fica só na variável de ambiente `GEMINI_API_KEY` (ou nos Secrets do Colab). Nunca no código.
- Ela vai no cabeçalho da requisição, não na URL, e não aparece em log nem quando o objeto é impresso.
- O `.gitignore` bloqueia `.env`, arquivos de chave, a base e qualquer `.zip`.
- Um teste procura padrões de chave (Google, OpenAI, GitHub, Slack) em todos os arquivos versionados.

## 6. Planilhas

- As células do `predicoes.csv` que começam com `=`, `+`, `-` ou `@` ganham um apóstrofo na frente, para não
  virarem fórmula quando alguém abrir o arquivo no Excel. Na base atual nenhuma célula precisou disso.

## O que fica para produção

- Confirmar a identidade de quem pede: no e-mail, aceitar só mensagens com SPF e DKIM válidos; no Slack, usar o
  ID do usuário, que é o que o agente já faz. Responder sempre para o endereço do cadastro, nunca para um
  `Reply-To` diferente.
- Guardar um registro de cada decisão (pedido, regra aplicada, protocolo, quem revisou) por um tempo definido com
  o jurídico, de acordo com a LGPD.
- Começar com uma pessoa aprovando todos os envios nas primeiras semanas e só depois deixar os envios diretos
  saírem sozinhos.


## Nota da revisão

A origem do centro de custo é registrada; CC inferido por frequência, cadastro aproximado ou desconhecido bloqueia envio. O indicador interno de liberação distingue a previsão de envio da revisão humana. Identidade real deve ser autenticada pelo canal e verificada novamente antes de anexar qualquer documento. O mascaramento por regex não garante anonimização integral do texto livre.

## Atualização de 17/12/2026

Uma auditoria independente refez a instalação, os testes e o processo inteiro, sem chave de API, e escreveu sondas
para tentar fazer a Selma enviar um comprovante a quem não podia. Nenhuma conseguiu. As correções que saíram dela:

- CPF e CNPJ formatados com pontos (123.456.789-09, 12.345.678/0001-90) agora são barrados pela trava final e
  mascarados no texto enviado ao LLM, sem confundir com valores como R$ 1.292.830,71. Fornecedor com CPF no nome
  vira escalado.
- O histórico enviado ao LLM guarda no máximo 5 turnos (`MAX_TURNOS_LLM`) e é apagado quando a pessoa muda de assunto.
  Quando só o LLM percebe a troca de assunto, aquela primeira chamada ainda vê o histórico anterior.
- Cada um dos 7 bloqueios da trava final tem o seu teste.
- Conta com 44 dígitos ou mais é tratada como código de barras, e nada dela aparece na resposta.
- Fornecedor citado por uma palavra só ("da Tecnologia") continua previsto como envio, mas sempre com revisão.
