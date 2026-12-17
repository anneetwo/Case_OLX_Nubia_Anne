"""Compara as decisões do agente com o gabarito dos 200 pedidos de treino."""

import pandas as pd


def protocolo_confere(linha):
    """`linha` é um pedido já cruzado com o gabarito (colunas do agente e as mesmas com sufixo _gab).
    Em pedir_informacao o gabarito às vezes lista candidatos (truncados com "...") e às vezes não;
    o que importa ali é a ação. Em enviar e escalar o protocolo tem que ser o mesmo."""
    if linha["acao_gab"] == "pedir_informacao":
        return True
    protocolo_gabarito = (
        linha["protocolo_gab"] if pd.notna(linha["protocolo_gab"]) else ""
    )
    return str(linha["protocolo"] or "") == str(protocolo_gabarito)


def validar_ids(dados, nome: str) -> None:
    ids = dados["id_pedido"]
    if (
        ids.isna().any()
        or ids.astype(str).str.strip().eq("").any()
        or not ids.is_unique
    ):
        raise ValueError(f"{nome}: IDs vazios ou duplicados")


def avaliar(decisoes, gabarito):
    validar_ids(gabarito, "gabarito")
    validar_ids(decisoes, "decisões")
    faltantes = set(gabarito["id_pedido"]) - set(decisoes["id_pedido"])
    if faltantes:
        raise ValueError(f"{len(faltantes)} pedidos do gabarito sem decisão")
    comparado = gabarito.merge(
        decisoes, on="id_pedido", suffixes=("_gab", ""), validate="one_to_one"
    )
    comparado["ok_acao"] = comparado["acao"] == comparado["acao_gab"]
    comparado["ok_protocolo"] = comparado.apply(protocolo_confere, axis=1)
    comparado["ok"] = comparado["ok_acao"] & comparado["ok_protocolo"]
    # erro grave: enviar quando o certo não era enviar aquele protocolo
    comparado["envio_indevido"] = (comparado["acao"] == "enviar") & ~comparado["ok"]
    por_acao = comparado.groupby("acao_gab").agg(
        pedidos=("ok", "size"), acertos=("ok", "sum")
    )
    por_acao["acuracia"] = por_acao["acertos"] / por_acao["pedidos"]
    return {
        "merge": comparado,
        "acerto_acao": comparado["ok_acao"].mean(),
        "acerto_completo": comparado["ok"].mean(),
        "envios_indevidos": int(comparado["envio_indevido"].sum()),
        "por_acao": por_acao,
        "confusao": pd.crosstab(
            comparado["acao_gab"],
            comparado["acao"],
            rownames=["gabarito"],
            colnames=["agente"],
        ),
    }


def relatorio_md(av, decisoes):
    comparado = av["merge"]
    linhas = [
        "# Avaliação no conjunto de treino (200 pedidos)",
        "",
        f"- Acerto da ação: **{av['acerto_acao']:.1%}**",
        f"- Acerto da ação e do protocolo: **{av['acerto_completo']:.1%}**",
        f"- Envios indevidos (erro mais grave da política): **{av['envios_indevidos']}**",
        "",
        "## Por tipo de ação (gabarito)",
        "",
        av["por_acao"]
        .assign(acuracia=av["por_acao"]["acuracia"].map("{:.1%}".format))
        .to_markdown(),
        "",
        "## Matriz de confusão",
        "",
        av["confusao"].to_markdown(),
        "",
        "## Erros",
        "",
    ]
    erros = comparado[~comparado["ok"]]
    if erros.empty:
        linhas.append("Nenhum erro no treino.")
    else:
        linhas.append(
            erros[
                [
                    "id_pedido",
                    "acao_gab",
                    "acao",
                    "protocolo_gab",
                    "protocolo",
                    "motivo_gab",
                ]
            ].to_markdown(index=False)
        )
    linhas += [
        "",
        "## Distribuição das ações nos 8.000 pedidos",
        "",
        decisoes["acao"]
        .value_counts()
        .rename("pedidos")
        .to_frame()
        .assign(
            proporcao=lambda t: (t["pedidos"] / t["pedidos"].sum()).map("{:.1%}".format)
        )
        .to_markdown(),
        "",
        "## Motivos nos 8.000 pedidos",
        "",
        decisoes["motivo"].value_counts().rename("pedidos").to_frame().to_markdown(),
        "",
        f"Envios marcados para alguém conferir antes: {int((decisoes['revisar'] & decisoes['acao'].eq('enviar')).sum())}",
        "",
        (
            "Um cuidado: ajustei as regras olhando esses 200 pedidos, então o acerto aqui é otimista. "
            "A distribuição das ações deve ser comparada ao treino, "
            "mas não prova que todas as decisões estão certas."
        ),
    ]
    return "\n".join(linhas) + "\n"
