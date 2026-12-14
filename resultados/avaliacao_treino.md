# Avaliação no conjunto de treino (200 pedidos)

- Acerto da ação: **100.0%**
- Acerto da ação e do protocolo: **100.0%**
- Envios indevidos (erro mais grave da política): **0**

## Por tipo de ação (gabarito)

| acao_gab         |   pedidos |   acertos | acuracia   |
|:-----------------|----------:|----------:|:-----------|
| enviar           |       100 |       100 | 100.0%     |
| escalar          |        50 |        50 | 100.0%     |
| pedir_informacao |        50 |        50 | 100.0%     |

## Matriz de confusão

| gabarito         |   enviar |   escalar |   pedir_informacao |
|:-----------------|---------:|----------:|-------------------:|
| enviar           |      100 |         0 |                  0 |
| escalar          |        0 |        50 |                  0 |
| pedir_informacao |        0 |         0 |                 50 |

## Erros

Nenhum erro no treino.

## Distribuição das ações nos 8.000 pedidos

| acao             |   pedidos | proporcao   |
|:-----------------|----------:|:------------|
| enviar           |      4000 | 50.0%       |
| escalar          |      2002 | 25.0%       |
| pedir_informacao |      1998 | 25.0%       |

## Motivos nos 8.000 pedidos

| motivo              |   pedidos |
|:--------------------|----------:|
| unico_area_dona     |      3700 |
| varios_pagamentos   |      1998 |
| area_sem_permissao  |      1000 |
| sem_comprovante     |       802 |
| folha_autorizada    |       300 |
| folha_sem_permissao |       200 |

Pedidos marcados para revisão humana antes do envio: **432**

**Atenção:** as regras foram ajustadas olhando o treino, então 100% aqui é otimista. A distribuição parecida entre treino e os 8.000 pedidos é um sinal de consistência, não uma prova de acerto.
