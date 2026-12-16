import openpyxl
import pytest

from src.tratamento.leitores import (
    conta_ou_boleto,
    ler_excel,
    ler_linha_por_regex,
    ler_txt,
    ler_xml,
    valor_em_centavos,
    xml_regex,
)

XML_MISTO = """<?xml version="1.0" encoding="UTF-8"?>
<comprovantes>
  <pagamento>
    <protocolo>PAG-2026-000010</protocolo><dataPagamento>07-jan-2026</dataPagamento>
    <valor>R$ 993,31</valor><tipo>PIX</tipo>
    <favorecido><nome>Lacerda &amp; Pinheiro EPP</nome><cnpj>99.300.553/0001-00</cnpj></favorecido>
    <contaDestino banco="001" agencia="8932" conta="33774-4"/><centroCusto>CC-PRD-04</centroCusto>
  </pagamento>
  <Registro protocolo="PAG-2026-000011" data="02/01/26" vlr="817653.00" forma="Boleto" via="2">
    <Fav cnpj="99.301.544/0001-00">Cerrado Serviços Ltda</Fav><CC>CC-FIN-06</CC><CodBarras>2732</CodBarras>
  </Registro>
</comprovantes>"""


def test_xml_dois_layouts_no_mesmo_arquivo(tmp_path):
    p = tmp_path / "a.xml"
    p.write_text(XML_MISTO, encoding="utf-8")
    ok, regex, contagens = ler_xml(str(p))
    assert regex == [] and contagens == {"xml_v1": 1, "xml_v2": 1}
    assert [r["protocolo"] for r in ok] == ["PAG-2026-000010", "PAG-2026-000011"]
    assert ok[0]["valor"] == 993.31 and ok[0]["data"] == "2026-01-07"
    assert ok[0]["favorecido"] == "Lacerda & Pinheiro EPP"
    assert ok[1]["via"] == 2 and ok[1]["conta"].startswith("BOL:")


def test_xml_quebrado_cai_no_plano_c(tmp_path):
    p = tmp_path / "b.xml"
    p.write_text(XML_MISTO[:-30], encoding="utf-8")  # arquivo cortado no meio
    ok, regex, contagens = ler_xml(str(p))
    assert contagens["xml_quebrado_regex"] == 1
    assert ok == [] and any(r["protocolo"] == "PAG-2026-000010" for r in regex)


def test_txt_ponto_e_virgula_latin1_total_e_linha_colada(tmp_path):
    texto = (
        "protocolo;data;valor;favorecido;cnpj;centro_custo;forma;conta_destino;via\n"
        "PAG-2026-077239;08-jun-2026;R$ 26.713,30;Pulsar Transportes ME;99.300.177/0001-00;CC-COM-06;PIX;341/1367/28507-2;1\n"
        "PAG-2026-077618;09-jun-2026;R$ 4.101,12Cobalto Materiais S.A.;99.301.325/0001-00;CC-COM-01;TED;341/7387/61629-5;1\n"
        "TOTAL;2;30814.42\n"
    )
    p = tmp_path / "c.txt"
    p.write_bytes(texto.replace("Pulsar", "Pulsár").encode("latin-1"))
    regs, contagens = ler_txt(str(p))
    assert [r["protocolo"] for r in regs] == ["PAG-2026-077239", "PAG-2026-077618"]
    assert contagens["txt_latin1"] == 1 and contagens["linhas_total_ignoradas"] == 1
    assert contagens["txt_linhas_recuperadas_regex"] == 1  # a linha com o valor colado no nome
    assert regs[1]["valor"] == 4101.12 and regs[1]["cc"] == "CC-COM-01"


def test_txt_pipe_com_campo_vazio_extra(tmp_path):
    p = tmp_path / "d.txt"
    p.write_text(
        "2026-07-02||Cedro Produções EPP|99.300.655/0001-00|8297,51|PIX|CC-MKT-01|PAG-2026-089223|1|341/0597/14725-1\n"
        "TOTAL|1|8297.51\n",
        encoding="utf-8",
    )
    regs, contagens = ler_txt(str(p))
    assert len(regs) == 1 and contagens["txt_pipe_campo_vazio_extra"] == 1
    assert regs[0]["protocolo"] == "PAG-2026-089223" and regs[0]["valor"] == 8297.51


def test_txt_largura_fixa(tmp_path):
    linha = (
        "20261014"
        + "0000000816588"
        + "99300172000100"
        + "BRISA MANUTENCAO LTDA".ljust(40)
        + "CC-TEC-01".ljust(10)
        + "PAG2026139293".ljust(14)
        + "PIX"
        + "1"
    )
    assert len(linha) == 103
    p = tmp_path / "e.txt"
    p.write_text(linha + "\n", encoding="utf-8")
    r = ler_txt(str(p))[0][0]
    assert r["protocolo"] == "PAG-2026-139293" and r["valor"] == 8165.88 and r["data"] == "2026-10-14"


def test_excel_cabecalho_deslocado_aba_aux_e_total(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Abr-26"
    ws.append(["Relatório de pagamentos - abril/2026"])
    ws.append(["Gerado pela Tesouraria"])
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
            "PAG-2026-053320",
            "21/04/2026",
            12004.41,
            "Barbosa Sistemas EPP",
            "99.300.476/0001-00",
            "CC-FIN-04",
            "PIX",
            "341/0318/90312-5",
            "2ª via",
        ]
    )
    ws.append(["TOTAL", None, 12004.41])
    wb.create_sheet("aux").append(["forma", "codigo"])
    p = tmp_path / "f.xlsx"
    wb.save(p)
    regs, contagens = ler_excel(str(p))
    assert contagens["excel_abas_aux_ignoradas"] == 1 and contagens["linhas_total_ignoradas"] == 1
    assert len(regs) == 1 and regs[0]["via"] == 2 and regs[0]["valor"] == 12004.41


def test_leitura_nao_guarda_estado_entre_rodadas(tmp_path):
    p = tmp_path / "a.xml"
    p.write_text(XML_MISTO, encoding="utf-8")
    assert ler_xml(str(p))[2] == ler_xml(str(p))[2]  # a segunda leitura não soma com a primeira


# ---------------------------------------------------------------- bordas dos leitores


def test_xml_com_ampersand_solto_e_corrigido(tmp_path):
    p = tmp_path / "g.xml"
    p.write_text(XML_MISTO.replace("Lacerda &amp; Pinheiro", "Lacerda & Pinheiro"), encoding="utf-8")
    ok, regex, contagens = ler_xml(str(p))
    assert contagens["xml_ampersand_corrigido"] == 1 and regex == []
    assert ok[0]["favorecido"] == "Lacerda & Pinheiro EPP"


def test_xml_ignora_tag_desconhecida(tmp_path):
    p = tmp_path / "h.xml"
    p.write_text("<comprovantes><resumo total='1'/></comprovantes>", encoding="utf-8")
    assert ler_xml(str(p)) == ([], [], {})


def test_plano_c_le_os_dois_layouts_e_boleto():
    quebrado = (
        "<pagamento><protocolo>PAG-2026-000020</protocolo><valor>10,00</valor><segundaVia/>"
        "<codigoBarras>2379</codigoBarras><favorecido><nome>A</nome></favorecido></pagamento>"
        "<registro protocolo='PAG-2026-000021' data='02/01/26' vlr='5.00' via='2'>"
        "<Fav cnpj='99.300.001/0001-00'>B Ltda</Fav><Conta b='001' a='1' c='2'/></registro><quebrado"
    )
    v1, v2 = xml_regex(quebrado, "x.xml")
    assert v1["conta"] == "BOL:2379" and v1["via"] == 2 and v1["cnpj"] == ""
    assert v2["conta"] == "001/1/2" and v2["via"] == 2 and v2["cnpj"] == "99300001000100"


@pytest.mark.parametrize(
    ("banco", "agencia", "conta", "codigo", "esperado"),
    [
        ("341", "1", "2", None, "341/1/2"),
        ("", "", None, " 2379 ", "BOL:2379"),
        ("", "", None, None, ""),
    ],
)
def test_conta_ou_boleto(banco, agencia, conta, codigo, esperado):
    assert conta_ou_boleto(banco, agencia, conta, codigo) == esperado


def test_valor_em_centavos():
    assert valor_em_centavos("0000000816588") == 8165.88 and valor_em_centavos("00000ABC") is None


def test_linha_sem_protocolo_e_perdida():
    assert ler_linha_por_regex("uma linha qualquer;sem protocolo;10,00", "x.txt") is None
    assert (
        ler_linha_por_regex("20261014" + "0000000816588" + "99300172000100" + "SEM PROTOCOLO", "x.txt")
        is None
    )


def test_largura_fixa_desalinhada_e_recuperada(tmp_path):
    linha = "20261014" + "0000000816588" + "99300172000100" + "BRISA LTDA  CC-TEC-01 PAG-2026-139293"
    p = tmp_path / "i.txt"
    p.write_text(linha + "\nlixo sem nada\n", encoding="utf-8")
    regs, contagens = ler_txt(str(p))
    assert contagens["txt_largura_fixa"] == 1 and contagens["txt_linhas_recuperadas_regex"] == 1
    assert contagens["txt_linhas_perdidas"] == 1
    assert regs[0]["protocolo"] == "PAG-2026-139293" and regs[0]["cc"] == "CC-TEC-01"
    assert regs[0]["valor"] == 8165.88 and regs[0]["favorecido"] == "BRISA LTDA"


def test_txt_cabecalho_repetido_e_pipe_fora_do_layout(tmp_path):
    p = tmp_path / "j.txt"
    p.write_text(
        "PAG-2026-000001;2026-01-02;10,00;A Ltda;;CC-TEC-01;PIX;001/1/2;1\n"
        "protocolo;data;valor;favorecido;cnpj;centro_custo;forma;conta_destino;via\n",
        encoding="utf-8",
    )
    regs, _ = ler_txt(str(p))
    assert [r["protocolo"] for r in regs] == [
        "PAG-2026-000001"
    ]  # sem cabeçalho no começo, e o do meio pulado
    q = tmp_path / "k.txt"
    q.write_text(
        "data|favorecido|cnpj|valor|forma|centro_custo|protocolo|via|conta_destino\n"
        "2026-01-02|B Ltda|PAG-2026-000002|20,00|2\n",
        encoding="utf-8",
    )
    regs, contagens = ler_txt(str(q))
    assert contagens["txt_linhas_recuperadas_regex"] == 1 and regs[0]["via"] == 2 and regs[0]["valor"] == 20.0


def test_txt_vazio(tmp_path):
    p = tmp_path / "l.txt"
    p.write_text("\n\n", encoding="utf-8")
    assert ler_txt(str(p)) == ([], {})
