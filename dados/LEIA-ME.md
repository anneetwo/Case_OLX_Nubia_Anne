# Onde colocar a base

A base do case **não** vai para o repositório. Descompacte o `base_candidato.zip` aqui, para ficar assim:

```
dados/
  base_candidato/
    centros_de_custo.xlsx
    politica_atendimento.md
    dicionario_layouts.md
    comprovantes/{xml,txt,excel}/
    pedidos/{pedidos.csv, slack_export.json, emails/}
    treino/respostas_treino.csv
```

Se a base estiver em outro lugar: `python executar.py --base /caminho/para/base_candidato`.
