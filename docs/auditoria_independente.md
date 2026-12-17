# Auditoria independente das previsões

## Objetivo

Os 200 pedidos com gabarito foram usados no ajuste das regras e, portanto, não servem como validação independente. Este procedimento usa uma amostra dos 7.800 pedidos restantes e mantém as previsões ocultas durante a adjudicação humana.

A auditoria mede concordância com a decisão humana sobre a política e a base original. Ela não substitui uma revisão de segurança ou uma avaliação em produção.

## 1. Gerar a amostra cega

Execute o pipeline com a base privada, sem chamadas externas:

```bash
set OLX_LLM=nenhum
python executar.py --saida resultados_revisao
python scripts/auditoria_independente.py preparar --base dados/base_candidato --predicoes resultados_revisao/predicoes_detalhado.csv --saida auditoria --n 300 --seed 20261217
```

No PowerShell, use `$env:OLX_LLM="nenhum"` em vez de `set`.

O padrão seleciona 300 pedidos, com alocação equilibrada entre as três ações previstas. A semente fixa torna a seleção reproduzível. O script exclui os 200 IDs do treino e exige exatamente 7.800 previsões fora do treino.

São criados:

- `auditoria/auditoria_cega.csv`: formulário com canal, data e texto do pedido, sem a ação ou o protocolo previstos;
- `auditoria/chave_restrita.csv`: associação dos IDs de auditoria aos IDs reais e às previsões. Não entregue este arquivo à pessoa revisora antes de fechar o formulário.

## 2. Adjudicar sem olhar a previsão

A pessoa revisora deve consultar a política do desafio, o cadastro de solicitantes, os centros de custo e os comprovantes originais. Para cada pedido, preencher:

- `acao_esperada`: `enviar`, `pedir_informacao` ou `escalar`;
- `protocolo_esperado`: obrigatório para `enviar`; em `escalar`, preencher se um pagamento foi identificado e deixar vazio quando não houver protocolo; deixar vazio para `pedir_informacao`;
- `justificativa_revisor`: regra aplicada e evidência consultada.

Não consultar a chave restrita nem o CSV de previsões durante esta etapa. Se houver dúvida ou falta de evidência para autorizar, a política deve prevalecer: não presumir autorização.

Salve o formulário preenchido como `auditoria/auditoria_cega_preenchida.csv`. Preserve o arquivo original sem previsões para manter a trilha da auditoria.

## 3. Comparar somente depois de fechar os rótulos

Depois que a adjudicação estiver concluída:

```bash
python scripts/auditoria_independente.py comparar --revisao auditoria/auditoria_cega_preenchida.csv --chave auditoria/chave_restrita.csv --saida auditoria/relatorio.md
```

O relatório calcula:

- acurácia da ação;
- acurácia completa (ação e protocolo; para `pedir_informacao`, o protocolo não é comparado);
- matriz de confusão;
- quantidade de envios indevidos, incluindo envio quando a ação humana não é `enviar` ou quando o protocolo enviado diverge.

## 4. Como divulgar

Informar sempre o tamanho da amostra, a semente, a distribuição por ação prevista, os resultados e as limitações. A amostra é estratificada pela ação prevista, não é uma amostra aleatória simples da população; portanto, a acurácia agregada não deve ser apresentada como estimativa populacional sem ponderação apropriada.

A revisão humana também precisa ser independente e documentada. Se mais de uma pessoa revisar, medir concordância entre revisores e resolver divergências antes de abrir a chave.

**Status atual:** o procedimento e os scripts estão implementados, mas a amostra ainda precisa ser gerada com a base privada e adjudicada. Nenhum resultado de validação independente é afirmado neste repositório até essa etapa ser concluída.

## Privacidade

A base do desafio, o formulário preenchido e a chave restrita devem permanecer fora do GitHub. Compartilhe o formulário sem previsões apenas com revisores autorizados. A chave restrita deve ficar acessível somente a quem fará a comparação após o encerramento da revisão.
