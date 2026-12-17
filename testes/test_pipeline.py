"""O caminho inteiro numa base pequena criada no teste: comprovantes -> base única -> pedidos -> avaliação.

A base real do case não vai para o repositório, então o CI não roda `test_integracao.py`. Esta base
mínima tem um exemplo de cada problema que o tratamento resolve (2ª via, data fora do ano, linha sem
protocolo, nome com erro de digitação, centro de custo faltando), e roda em menos de um segundo.
"""

import json
import shutil
import sys

import openpyxl
import pandas as pd
import pytest

from src.agente.avaliacao import avaliar, protocolo_confere, relatorio_md
from src.agente.decisao import Agente
from src.agente.pedidos import ler_email, ler_pedidos
from src.tratamento.consolidacao import COLUNAS, conferir, consolidar, normalizar_cc

XML = """<?xml version="1.0" encoding="UTF-8"?>
<comprovantes>
  <pagamento>
    <protocolo>PAG-2026-000001</protocolo><dataPagamento>2026-03-10</dataPagamento>
    <valor>1500,00</valor><tipo>PIX</tipo>
    <favorecido><nome>Vanguarda Tecnologia Ltda</nome><cnpj>99.300.001/0001-00</cnpj></favorecido>
    <contaDestino banco="341" agencia="0597" conta="14725-1"/><centroCusto>CC-TEC-01</centroCusto>
  </pagamento>
  <pagamento>
    <protocolo>PAG-2026-000002</protocolo><dataPagamento>2025-03-11</dataPagamento>
    <valor>2500,00</valor><tipo>TED</tipo>
    <favorecido><nome>Vanguarda Tecnologia Ltda</nome><cnpj>99.300.001/0001-00</cnpj></favorecido>
    <contaDestino banco="341" agencia="0597" conta="14725-1"/><centroCusto>tec01</centroCusto>
  </pagamento>
  <pagamento>
    <protocolo>PAG-2026-000003</protocolo><dataPagamento>12/03/2026</dataPagamento>
    <valor>700,00</valor><tipo>Boleto</tipo>
    <favorecido><nome>Vanguarda Tecnologia Ltd</nome></favorecido>
    <codigoBarras>23790000000000000000000000000000000000000000000</codigoBarras>
  </pagamento>
</comprovantes>"""

# 2ª via do PAG-2026-000001 (vence a 1ª), linha sem protocolo e linha de total
TXT = (
    "protocolo;data;valor;favorecido;cnpj;centro_custo;forma;conta_destino;via\n"
    "PAG-2026-000001;10/03/2026;1.500,00;Vanguarda Tecnologia Ltda;99.300.001/0001-00;CC-TEC-01;PIX;341/0597/14725-1;2\n"
    ";10/03/2026;99,00;Sem Protocolo Ltda;;CC-TEC-01;PIX;;1\n"
    "TOTAL;2;1599.00\n"
)


def criar_excel(caminho):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Mar-26"
    ws.append(
        [
            "ID",
            "Dt. Pagamento",
            "Valor (R$)",
            "Fornecedor",
            "CNPJ/CPF",
            "C. Custo",
            "Meio de pagamento",
            "Dados bancários",
            "Emissão",
        ]
    )
    ws.append(
        [
            "PAG-2026-000004",
            46096,
            830.0,
            "Cais Comércio ME",
            "99.300.002/0001-00",
            "CC-MKT-01",
            "PIX",
            "001/8932/33774-4",
            "1ª via",
        ]
    )
    # sem CC no comprovante e CNPJ fora do cadastro: herda o CC mais comum desse CNPJ (o da linha abaixo)
    ws.append(
        [
            "PAG-2026-000005",
            "2026-04-02",
            50.0,
            "Fornecedor Novo SA",
            "11.111.111/0001-11",
            "",
            "PIX",
            "001/1111/11111-1",
            "1",
        ]
    )
    ws.append(
        [
            "PAG-2026-000006",
            "2026-04-03",
            60.0,
            "Fornecedor Novo SA",
            "11.111.111/0001-11",
            "CC-MKT-01",
            "PIX",
            "001/1111/11111-1",
            "1",
        ]
    )
    ws.append([None, None, None])
    ws.append(
        [
            "PAG-2026-000007",
            "05-abr-2026",
            99000.0,
            "Folha de pagamento - Colaboradores",
            "99.122.222/0001-00",
            "",
            "TED",
            "001/0001/00001-1",
            "1",
        ]
    )
    wb.create_sheet("Sem cabeçalho").append(["isto", "não", "é", "uma", "tabela"])
    wb.save(caminho)


@pytest.fixture
def base_minima(tmp_path, cadastro_xlsx):
    base = tmp_path / "base"
    for pasta in (
        "comprovantes/xml",
        "comprovantes/txt",
        "comprovantes/excel",
        "pedidos/emails",
        "treino",
    ):
        (base / pasta).mkdir(parents=True)
    shutil.copy(cadastro_xlsx, base / "centros_de_custo.xlsx")
    (base / "comprovantes/xml/a.xml").write_text(XML, encoding="utf-8")
    (base / "comprovantes/txt/b.txt").write_text(TXT, encoding="utf-8")
    criar_excel(base / "comprovantes/excel/c.xlsx")

    pd.DataFrame(
        {
            "id_pedido": ["PED-0001", "PED-0002"],
            "data_hora": ["2026-11-10 10:00", "2026-11-10 11:00"],
            "solicitante": ["Ana Tech", "Ana Tech"],
            "email": ["ANA@x.example", "ana@x.example"],
            "area": ["Tech", "Tech"],
            "texto": [
                "Preciso do comprovante da Vanguarda Tecnologia Ltda de 1.500,00.",
                "Preciso do comprovante da Vanguarda Tecnologia Ltda de março.",
            ],
        }
    ).to_csv(base / "pedidos/pedidos.csv", index=False)
    slack = {
        "messages": [
            {
                "pedido_id": "PED-0003",
                "ts": "1794859380.0",
                "user": "U2",
                "user_name": "Bia Mkt",
                "text": "me manda o comprovante da Cais Comércio ME de 830,00?",
            }
        ]
    }
    (base / "pedidos/slack_export.json").write_text(json.dumps(slack), encoding="utf-8")
    (base / "pedidos/emails/PED-0004.eml").write_text(
        "From: Zé Ninguém <ze@fora.example>\nTo: financeiro@x.example\nSubject: comprovante\n"
        "Date: Mon, 09 Nov 2026 15:56:00 -0300\nContent-Type: text/plain; charset=UTF-8\n\n"
        "Olá, time,\n\nPreciso do comprovante da Cais Comércio ME de 830,00.\n\nObrigado,\nZé\n",
        encoding="utf-8",
    )
    pd.DataFrame(
        {
            "id_pedido": ["PED-0001", "PED-0002", "PED-0003"],
            "acao": ["enviar", "pedir_informacao", "enviar"],
            "protocolo": [
                "PAG-2026-000001",
                "PAG-2026-000001 | PAG-2026-000002...",
                "PAG-2026-000004",
            ],
            "arquivo": ["b.txt", "", "c.xlsx"],
            "motivo": ["único", "vários", "único"],
        }
    ).to_csv(base / "treino/respostas_treino.csv", index=False)
    return str(base)


@pytest.fixture
def consolidado(base_minima, tmp_path):
    return consolidar(base_minima, saidas=str(tmp_path / "saidas"))


def por_protocolo(pagamentos):
    return pagamentos.set_index("protocolo")


def test_base_unica_tem_um_pagamento_por_protocolo(consolidado):
    pagamentos, descartados, qualidade = consolidado
    assert list(pagamentos.columns) == COLUNAS
    assert pagamentos["protocolo"].is_unique and len(pagamentos) == 7
    assert len(descartados) == 1 and descartados["motivo"].iloc[0] == "sem protocolo"
    assert (
        qualidade["duplicados_removidos"] == 1
        and qualidade["linhas_total_ignoradas"] == 1
    )


def test_segunda_via_vence(consolidado):
    p = por_protocolo(consolidado[0]).loc["PAG-2026-000001"]
    assert p["via"] == 2 and p["arquivo"] == "b.txt"


def test_data_fora_do_ano_vira_a_do_protocolo_vizinho(consolidado):
    p = por_protocolo(consolidado[0]).loc["PAG-2026-000002"]
    assert p["data_original"] == "2025-03-11" and p["data_suspeita"]
    assert (
        p["data"] == "2026-03-10" and p["data_corrigida"] and p["data_incerta"]
    )  # vizinhos: 10/03 e 12/03


def test_serial_do_excel_e_mes_por_extenso(consolidado):
    pagamentos = por_protocolo(consolidado[0])
    assert pagamentos.loc["PAG-2026-000004", "data"] == "2026-03-15"
    assert pagamentos.loc["PAG-2026-000007", "data"] == "2026-04-05"
    assert consolidado[2]["excel_datas_serial"] == 1


def test_fornecedor_e_centro_de_custo(consolidado):
    pagamentos = por_protocolo(consolidado[0])
    # "tec01" escrito errado no comprovante
    assert pagamentos.loc["PAG-2026-000002", "cc_resolvido"] == "CC-TEC-01"
    # sem CNPJ e com erro de digitação ("Ltd"): acha pelo nome parecido e usa o CC padrão do cadastro
    sem_cnpj = pagamentos.loc["PAG-2026-000003"]
    assert (
        sem_cnpj["fav_canonico"] == "Vanguarda Tecnologia Ltda"
        and sem_cnpj["cc_resolvido"] == "CC-TEC-01"
    )
    # fora do cadastro e sem CC: o CC mais usado pelo mesmo CNPJ
    assert pagamentos.loc["PAG-2026-000005", "cc_resolvido"] == "CC-MKT-01"
    assert pagamentos.loc["PAG-2026-000005", "fav_canonico"] == "Fornecedor Novo SA"
    # folha: pelo CNPJ do cadastro
    assert pagamentos.loc["PAG-2026-000007", "cc_resolvido"] == "CC-RH-02"


def test_valor_suspeito_de_estar_em_centavos(consolidado):
    pagamentos = por_protocolo(consolidado[0])
    assert not pagamentos[
        "valor_suspeito"
    ].any()  # nenhum é 50x a mediana do próprio fornecedor


def test_salva_os_intermediarios(consolidado, tmp_path):
    pasta = tmp_path / "saidas"
    assert {p.name for p in pasta.iterdir()} == {
        "pagamentos_consolidados.pkl",
        "pagamentos_consolidados.csv",
        "registros_descartados.csv",
        "qa_resumo.csv",
    }
    resumo = pd.read_csv(pasta / "qa_resumo.csv", index_col=0)["ocorrencias"]
    assert resumo["pagamentos_unicos"] == 7


def test_conferir_para_o_pipeline_se_algo_impossivel_acontece(consolidado):
    pagamentos = consolidado[0].copy()
    pagamentos.loc[0, "cc_resolvido"] = "CC-INVENTADO"
    with pytest.raises(ValueError, match="CC fora do cadastro"):
        conferir(pagamentos, {"CC-TEC-01"})


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        ("CCJUR02", "CC-JUR-02"),
        ("jur-02", "CC-JUR-02"),
        ("cc-jur-02", "CC-JUR-02"),
        ("FOLHA", "CC-FOLHA"),
        ("RH", ""),
        (None, ""),
        ("CC-XYZ-99", ""),
    ],
)
def test_normalizar_cc(bruto, esperado):
    assert normalizar_cc(bruto, {"CC-JUR-02", "CC-FOLHA"}) == esperado


def test_le_os_tres_canais_de_pedido(base_minima):
    pedidos = ler_pedidos(base_minima).set_index("id_pedido")
    assert list(pedidos["canal"]) == ["csv", "csv", "slack", "email"]
    assert pedidos.loc["PED-0001", "email"] == "ana@x.example"  # e-mail em minúsculas
    assert pedidos.loc["PED-0003", "slack"] == "U2"
    assert pedidos.loc["PED-0003", "data_pedido"] == pd.Timestamp(
        "2026-11-16 17:03:00"
    )  # 20:03 UTC -> 17:03 em Brasília
    email = pedidos.loc["PED-0004"]
    assert (
        email["texto"] == "Preciso do comprovante da Cais Comércio ME de 830,00."
    )  # sem saudação
    assert email["nome_informado"] == "Zé Ninguém" and email[
        "data_pedido"
    ] == pd.Timestamp("2026-11-09 15:56")


def test_email_so_com_saudacao_usa_o_corpo_inteiro(tmp_path):
    caminho = tmp_path / "PED-0099.eml"
    caminho.write_text(
        "From: a@x.example\nDate: Mon, 09 Nov 2026 15:56:00 -0300\nContent-Type: text/plain; charset=UTF-8\n\nOlá\n",
        encoding="utf-8",
    )
    assert ler_email(str(caminho))["texto"].strip() == "Olá"


def test_avaliacao_no_treino(base_minima, consolidado):
    pedidos = ler_pedidos(base_minima)
    agente = Agente(consolidado[0], f"{base_minima}/centros_de_custo.xlsx")
    decisoes = pd.DataFrame(agente.processar(pedidos))
    gabarito = pd.read_csv(f"{base_minima}/treino/respostas_treino.csv")
    avaliacao = avaliar(decisoes, gabarito)
    assert avaliacao["acerto_acao"] == 1.0 and avaliacao["acerto_completo"] == 1.0
    assert avaliacao["envios_indevidos"] == 0
    relatorio = relatorio_md(avaliacao, decisoes)
    assert (
        "Nenhum erro no treino." in relatorio and "| escalar" in relatorio
    )  # o e-mail de fora do cadastro


def test_relatorio_lista_os_erros(base_minima, consolidado):
    pedidos = ler_pedidos(base_minima)
    decisoes = pd.DataFrame(
        Agente(consolidado[0], f"{base_minima}/centros_de_custo.xlsx").processar(
            pedidos
        )
    )
    decisoes.loc[decisoes["id_pedido"] == "PED-0003", "protocolo"] = (
        "PAG-2026-000006"  # envio errado
    )
    avaliacao = avaliar(
        decisoes, pd.read_csv(f"{base_minima}/treino/respostas_treino.csv")
    )
    assert avaliacao["envios_indevidos"] == 1
    assert "PAG-2026-000006" in relatorio_md(avaliacao, decisoes)


@pytest.mark.parametrize(
    ("acao_gab", "protocolo_gab", "protocolo", "confere"),
    [
        (
            "pedir_informacao",
            "PAG-1 | PAG-2...",
            "",
            True,
        ),  # ao perguntar, só a ação importa
        ("enviar", "PAG-1", "PAG-1", True),
        ("enviar", "PAG-1", "PAG-2", False),
        ("escalar", float("nan"), "", True),  # gabarito vazio = sem protocolo
        ("escalar", float("nan"), None, True),
    ],
)
def test_protocolo_confere(acao_gab, protocolo_gab, protocolo, confere):
    linha = {
        "acao_gab": acao_gab,
        "protocolo_gab": protocolo_gab,
        "protocolo": protocolo,
    }
    assert protocolo_confere(linha) is confere


def test_executar_do_comeco_ao_fim(base_minima, tmp_path, monkeypatch, capsys):
    import executar

    monkeypatch.setenv("OLX_LLM", "nenhum")
    # a base mínima tem 3 pedidos de treino e 4 no total, não 200 e 8.000
    monkeypatch.setattr(executar, "PEDIDOS_TREINO", 3)
    monkeypatch.setattr(executar, "PEDIDOS_TOTAL", 4)
    monkeypatch.setattr(executar, "PEDIDOS_ENTREGA", 1)
    monkeypatch.setattr(
        sys,
        "argv",
        ["executar.py", "--base", base_minima, "--saida", str(tmp_path / "res")],
    )
    executar.main()
    saida = capsys.readouterr().out
    assert "envios indevidos 0" in saida
    entrega = pd.read_csv(tmp_path / "res" / "predicoes.csv")
    assert list(entrega["id_pedido"]) == ["PED-0004"]  # só o que não está no treino
    assert list(entrega.columns) == executar.COLUNAS_ENTREGA


def test_executar_sem_base(tmp_path, monkeypatch):
    import executar

    monkeypatch.setattr(sys, "argv", ["executar.py", "--base", str(tmp_path)])
    with pytest.raises(SystemExit, match="Base não encontrada"):
        executar.main()


def test_executar_recusa_base_incompleta(base_minima, tmp_path, monkeypatch):
    import executar

    monkeypatch.setenv("OLX_LLM", "nenhum")
    monkeypatch.setattr(
        sys, "argv", ["executar.py", "--base", base_minima, "--saida", str(tmp_path)]
    )
    with pytest.raises(ValueError, match="200 pedidos de treino"):
        executar.main()
