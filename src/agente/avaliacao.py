"""Compara as decisões do agente com o gabarito dos 200 pedidos de treino."""
import pandas as pd


def _protocolo_ok(r):
    # em pedir_informacao o gabarito às vezes lista candidatos (truncados com "...") e às vezes não;
    # o que importa ali é a ação. Em enviar e escalar o protocolo tem que ser o mesmo.
    if r["acao_gab"] == "pedir_informacao":
        return True
    return str(r["protocolo"] or "") == str(r["protocolo_gab"] if pd.notna(r["protocolo_gab"]) else "")


def avaliar(dec, gab):
    m = gab.merge(dec, on="id_pedido", suffixes=("_gab", ""))
    m["ok_acao"] = m["acao"] == m["acao_gab"]
    m["ok_protocolo"] = m.apply(_protocolo_ok, axis=1)
    m["ok"] = m["ok_acao"] & m["ok_protocolo"]
    # erro grave: enviar quando o certo não era enviar aquele protocolo
    m["envio_indevido"] = (m["acao"] == "enviar") & ~m["ok"]
    por_acao = m.groupby("acao_gab").agg(pedidos=("ok", "size"), acertos=("ok", "sum"))
    por_acao["acuracia"] = por_acao["acertos"] / por_acao["pedidos"]
    return {"merge": m, "acerto_acao": m["ok_acao"].mean(), "acerto_completo": m["ok"].mean(),
            "envios_indevidos": int(m["envio_indevido"].sum()), "por_acao": por_acao,
            "confusao": pd.crosstab(m["acao_gab"], m["acao"], rownames=["gabarito"], colnames=["agente"])}


def relatorio_md(av, dec):
    m = av["merge"]
    linhas = [
        "# Avaliação no conjunto de treino (200 pedidos)", "",
        f"- Acerto da ação: **{av['acerto_acao']:.1%}**",
        f"- Acerto da ação e do protocolo: **{av['acerto_completo']:.1%}**",
        f"- Envios indevidos (erro mais grave da política): **{av['envios_indevidos']}**", "",
        "## Por tipo de ação (gabarito)", "",
        av["por_acao"].assign(acuracia=av["por_acao"]["acuracia"].map("{:.1%}".format)).to_markdown(), "",
        "## Matriz de confusão", "", av["confusao"].to_markdown(), "",
        "## Erros", "",
    ]
    erros = m[~m["ok"]]
    if erros.empty:
        linhas.append("Nenhum erro no treino.")
    else:
        linhas.append(erros[["id_pedido", "acao_gab", "acao", "protocolo_gab", "protocolo", "motivo_gab"]]
                      .to_markdown(index=False))
    linhas += ["", "## Distribuição das ações nos 8.000 pedidos", "",
               dec["acao"].value_counts().rename("pedidos").to_frame().assign(
                   proporcao=lambda t: (t["pedidos"] / t["pedidos"].sum()).map("{:.1%}".format)).to_markdown(),
               "", "## Motivos nos 8.000 pedidos", "",
               dec["motivo"].value_counts().rename("pedidos").to_frame().to_markdown(), "",
               f"Envios marcados para alguém conferir antes: {int(dec['revisar'].sum())}", "",
               "Um cuidado: ajustei as regras olhando esses 200 pedidos, então o acerto aqui é otimista. "
               "A proporção de cada ação nos 8.000 pedidos ficou igual à do treino, o que é um bom sinal, "
               "mas não prova que todas as decisões estão certas."]
    return "\n".join(linhas) + "\n"
