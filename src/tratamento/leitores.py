"""Leitores dos comprovantes: XML (v1, v2 e arquivos quebrados), TXT (3 layouts) e Excel.

Todos devolvem dicionários com as mesmas chaves (ver `novo_registro`) e, junto, as contagens do que
aconteceu na leitura (layouts, correções, linhas perdidas), que alimentam o relatório de qualidade de dados.
Cada leitor devolve as próprias contagens; nada fica guardado em variável global.
"""

import glob
import html
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter

import openpyxl
import pandas as pd

from .normalizacao import (
    norm_cnpj,
    norm_protocolo,
    parse_data,
    parse_valor,
    parse_via,
    valor_com_sinal,
)

CONTAGENS_ZERADAS = {
    "xml_v1": 0,
    "xml_v2": 0,
    "xml_ampersand_corrigido": 0,
    "xml_quebrado_regex": 0,
    "xml_regex_registros": 0,
    "txt_ponto_virgula": 0,
    "txt_pipe": 0,
    "txt_largura_fixa": 0,
    "txt_latin1": 0,
    "excel_abas_lidas": 0,
    "excel_abas_aux_ignoradas": 0,
    "excel_datas_serial": 0,
    "linhas_total_ignoradas": 0,
    "txt_linhas_recuperadas_regex": 0,
    "txt_linhas_perdidas": 0,
    "txt_pipe_campo_vazio_extra": 0,
}


def ler_texto(path):
    # tenta UTF-8 e cai para Latin-1; devolve também se precisou do fallback
    with open(path, "rb") as f:
        raw = f.read()
    try:
        return raw.decode("utf-8"), False
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace"), True


def novo_registro(  # noqa: PLR0913, PLR0917 (os 10 campos do comprovante)
    protocolo, data, valor, favorecido, cnpj, cc, forma, conta, via, arquivo
):
    """Um registro com as mesmas chaves para os 3 formatos. São os 10 campos do comprovante, por isso
    a função tem 10 argumentos. Valor negativo: guardo o valor absoluto e marco, em vez de perder o pagamento."""
    bruto = valor_com_sinal(valor)
    negativo = bruto is not None and bruto < 0
    return {
        "protocolo": norm_protocolo(protocolo),
        "data": parse_data(data),
        "valor": abs(bruto) if negativo else parse_valor(valor),
        "favorecido": html.unescape(str(favorecido or "")).strip(),
        "cnpj": norm_cnpj(cnpj),
        "cc": str(cc or "").strip().upper(),
        "forma": str(forma or "").strip(),
        "conta": conta,
        "via": via,
        "arquivo": arquivo,
        "valor_negativo": negativo,
    }


def eh_linha_total(primeiro_campo):
    # rodapés de totalização ("TOTAL|1000|8687295.26") não são pagamentos
    return str(primeiro_campo or "").strip().upper() == "TOTAL"


def conta_ou_boleto(banco, agencia, conta, codigo_barras):
    """'banco/agência/conta' quando há conta de destino; 'BOL:<código>' quando é boleto."""
    if conta is not None:
        return f"{banco}/{agencia}/{conta}"
    return f"BOL:{codigo_barras.strip()}" if codigo_barras else ""


# ---------------------------------------------------------------- XML


def registro_xml_v1(elem, fname):
    fav_el = elem.find("favorecido")
    cd = elem.find("contaDestino")
    atributos = cd.attrib if cd is not None else {}
    conta = conta_ou_boleto(
        atributos.get("banco", ""),
        atributos.get("agencia", ""),
        atributos.get("conta", "") if cd is not None else None,
        elem.findtext("codigoBarras"),
    )
    return novo_registro(
        elem.findtext("protocolo"),
        elem.findtext("dataPagamento"),
        elem.findtext("valor"),
        fav_el.findtext("nome") if fav_el is not None else "",
        fav_el.findtext("cnpj") if fav_el is not None else "",
        elem.findtext("centroCusto"),
        elem.findtext("tipo"),
        conta,
        2 if elem.find("segundaVia") is not None else 1,
        fname,
    )


def registro_xml_v2(elem, fname):
    fav_el = elem.find("Fav")
    cd = elem.find("Conta")
    atributos = cd.attrib if cd is not None else {}
    conta = conta_ou_boleto(
        atributos.get("b", ""),
        atributos.get("a", ""),
        atributos.get("c", "") if cd is not None else None,
        elem.findtext("CodBarras"),
    )
    return novo_registro(
        elem.attrib.get("protocolo", ""),
        elem.attrib.get("data", ""),
        elem.attrib.get("vlr", ""),
        (fav_el.text or "") if fav_el is not None else "",
        fav_el.attrib.get("cnpj", "") if fav_el is not None else "",
        elem.findtext("CC"),
        elem.attrib.get("forma", ""),
        conta,
        parse_via(elem.attrib.get("via", "1")),
        fname,
    )


FLAGS_XML = re.DOTALL | re.IGNORECASE


def atributos(texto):
    """'banco="001" agencia="8932"' -> {'banco': '001', 'agencia': '8932'}"""
    return dict(re.findall(r'(\w+)=["\']([^"\']*)["\']', texto))


def conteudo_da_tag(bloco, tag):
    """Texto entre <tag ...> e </tag>, ou '' se a tag não existe."""
    achado = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", bloco, flags=FLAGS_XML)
    return achado.group(1).strip() if achado else ""


def conta_por_regex(bloco, tag_conta, chaves, tag_codigo_barras):
    """A conta de um bloco XML quebrado: atributos da tag de conta, ou o código de barras."""
    achado = re.search(rf"<{tag_conta}\b([^>]*)>", bloco, flags=re.IGNORECASE)
    if achado:
        valores = atributos(achado.group(1))
        return conta_ou_boleto(*(valores.get(chave, "") for chave in chaves), None)
    return conta_ou_boleto("", "", None, conteudo_da_tag(bloco, tag_codigo_barras))


def registro_v1_por_regex(bloco, fname):
    favorecido = conteudo_da_tag(bloco, "favorecido")
    return novo_registro(
        conteudo_da_tag(bloco, "protocolo"),
        conteudo_da_tag(bloco, "dataPagamento"),
        conteudo_da_tag(bloco, "valor"),
        conteudo_da_tag(favorecido, "nome"),
        conteudo_da_tag(favorecido, "cnpj"),
        conteudo_da_tag(bloco, "centroCusto"),
        conteudo_da_tag(bloco, "tipo"),
        conta_por_regex(
            bloco, "contaDestino", ("banco", "agencia", "conta"), "codigoBarras"
        ),
        2 if re.search(r"<segundaVia\b", bloco, re.IGNORECASE) else 1,
        fname,
    )


def registro_v2_por_regex(texto_atributos, bloco, fname):
    attrs = atributos(texto_atributos)
    fav = re.search(r"<Fav\b([^>]*)>(.*?)</Fav>", bloco, flags=FLAGS_XML)
    return novo_registro(
        attrs.get("protocolo", ""),
        attrs.get("data", ""),
        attrs.get("vlr", ""),
        fav.group(2).strip() if fav else "",
        atributos(fav.group(1)).get("cnpj", "") if fav else "",
        conteudo_da_tag(bloco, "CC"),
        attrs.get("forma", ""),
        conta_por_regex(bloco, "Conta", ("b", "a", "c"), "CodBarras"),
        parse_via(attrs.get("via", "1")),
        fname,
    )


def xml_regex(text, fname):
    """Plano C: arquivo que nem o parser consegue abrir. Acha cada bloco <pagamento> e <registro> por regex."""
    v1 = [
        registro_v1_por_regex(bloco, fname)
        for bloco in re.findall(
            r"<pagamento\b[^>]*>(.*?)</pagamento>", text, flags=FLAGS_XML
        )
    ]
    v2 = [
        registro_v2_por_regex(attrs, bloco, fname)
        for attrs, bloco in re.findall(
            r"<registro\b([^>]*)>(.*?)</registro>", text, flags=FLAGS_XML
        )
    ]
    return v1 + v2


def corrigir_xml(text):
    """Escapa '&' solto e tira caracteres de controle, os dois defeitos que quebram o parser."""
    corrigido = re.sub(
        r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)", "&amp;", text
    )
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", corrigido)


LEITORES_XML = {
    "pagamento": ("xml_v1", registro_xml_v1),
    "registro": ("xml_v2", registro_xml_v2),
}


def ler_xml(path):
    """Devolve (registros lidos pelo parser, registros recuperados por regex, contagens)."""
    fname = os.path.basename(path)
    contagens = Counter()
    text, _ = ler_texto(path)
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        try:
            root = ET.fromstring(corrigir_xml(text))
        except ET.ParseError:
            contagens["xml_quebrado_regex"] += 1
            return [], xml_regex(text, fname), contagens
        contagens["xml_ampersand_corrigido"] += 1

    regs = []
    for elem in root:
        layout = LEITORES_XML.get(elem.tag.lower())
        if layout:
            nome_layout, ler = layout
            contagens[nome_layout] += 1
            regs.append(ler(elem, fname))
    return regs, [], contagens


# ---------------------------------------------------------------- TXT

RE_PROT = re.compile(r"PAG-?\d{4}-?\d{6}")
RE_CNPJ = re.compile(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}")
RE_CONTA = re.compile(r"BOL:\d+|\d{3}/\d{4}/[\d-]+")
RE_DATA = re.compile(r"\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{2,4}|\d{2}-[a-zA-Z]{3}-\d{4}")
RE_VALOR = re.compile(r"-?\d{1,3}(?:\.\d{3})+,\d{2}|-?\d+[.,]\d{2}")
RE_CC = re.compile(r"CC-[A-Z]{2,3}-\d{2}")
RE_LARGURA_FIXA = re.compile(r"^(\d{8})(-?\d{12,13})(\d{14})(.*)$")

CAMPOS_POR_FORMATO = (
    ("protocolo", RE_PROT),
    ("cnpj", RE_CNPJ),
    ("conta", RE_CONTA),
    ("data", RE_DATA),
    ("cc", RE_CC),
)
N_CAMPOS_TXT = 9  # os layouts ";" e "|" têm 9 colunas
TAMANHO_LARGURA_FIXA = 103  # tamanho da linha no layout de largura fixa


def data_aaaammdd(texto):
    """'20261014' -> '2026-10-14' (a validação fica com parse_data)."""
    return f"{texto[0:4]}-{texto[4:6]}-{texto[6:8]}"


def valor_em_centavos(texto):
    """'0000000816588' -> 8165.88; None se não for número."""
    try:
        return int(texto) / 100.0
    except ValueError:
        return None


def tirar_trecho(texto, achado):
    """Troca o trecho achado por ';', para ele não ser lido de novo como outro campo."""
    return texto[: achado.start()] + ";" + texto[achado.end() :]


def achar_campos_por_formato(linha):
    """Acha protocolo, CNPJ, conta, data e CC pelo formato. Devolve (campos, o que sobrou da linha)."""
    resto, achados = linha, {}
    for nome, rx in CAMPOS_POR_FORMATO:
        achado = rx.search(resto)
        achados[nome] = achado.group(0) if achado else ""
        if achado:
            resto = tirar_trecho(resto, achado)
    return achados, resto


def favorecido_e_forma(resto):
    """Dos pedaços de texto que sobraram, o maior é o favorecido e o seguinte é a forma de pagamento."""
    pedacos = [
        pedaco.strip()
        for pedaco in re.split(r"[;|]", resto.replace("R$", ""))
        if pedaco.strip()
    ]
    texto = [pedaco for pedaco in pedacos if re.search(r"[A-Za-zÀ-ú]{3}", pedaco)]
    fav = max(texto, key=len) if texto else ""
    formas = [pedaco for pedaco in texto if pedaco != fav]
    return fav, formas[0] if formas else ""


def largura_fixa_por_regex(partes, fname):
    """Linha de largura fixa desalinhada: data, valor e CNPJ estão no começo; o resto é achado por formato."""
    resto = partes.group(4)
    prot = RE_PROT.search(resto)
    if not prot:
        return None
    cc = RE_CC.search(resto)
    fav = re.split(r"\s{2,}|CC-", resto)[0].strip()
    return novo_registro(
        prot.group(0),
        data_aaaammdd(partes.group(1)),
        valor_em_centavos(partes.group(2)),
        fav,
        partes.group(3),
        cc.group(0) if cc else "",
        "",
        "",
        1,
        fname,
    )


def campos_soltos_por_regex(linha, fname):
    """Linha separada por ';' ou '|' fora do layout: cada campo é achado pelo formato, não pela posição."""
    achados, resto = achar_campos_por_formato(linha)
    if not achados["protocolo"]:
        return None
    valor = RE_VALOR.search(resto)
    if valor:
        resto = tirar_trecho(resto, valor)
    fav, forma = favorecido_e_forma(resto)
    via = 2 if re.search(r"[;|]2\s*$", linha) else 1
    return novo_registro(
        achados["protocolo"],
        achados["data"],
        valor.group(0) if valor else None,
        fav,
        achados["cnpj"],
        achados["cc"],
        forma,
        achados["conta"],
        via,
        fname,
    )


def ler_linha_por_regex(linha, fname):
    """Plano B para linha fora do layout. None se nem o protocolo aparece."""
    largura_fixa = RE_LARGURA_FIXA.match(linha)
    if largura_fixa:
        return largura_fixa_por_regex(largura_fixa, fname)
    return campos_soltos_por_regex(linha, fname)


def recuperar_por_regex(linha, fname, contagens):
    """Plano B com contagem: linha recuperada ou linha perdida (sem protocolo)."""
    registro = ler_linha_por_regex(linha, fname)
    contagens[
        "txt_linhas_recuperadas_regex" if registro else "txt_linhas_perdidas"
    ] += 1
    return registro


def linha_ponto_virgula(linha, fname, contagens):
    """protocolo;data;valor;favorecido;cnpj;centro_custo;forma;conta_destino;via"""
    campos = linha.split(";")
    if eh_linha_total(campos[0]):
        contagens["linhas_total_ignoradas"] += 1
        return None
    if (
        campos[0].strip().lower() == "protocolo"
    ):  # cabeçalho repetido no meio do arquivo
        return None
    if len(campos) != N_CAMPOS_TXT:
        return recuperar_por_regex(linha, fname, contagens)
    return novo_registro(*campos[:7], campos[7].strip(), parse_via(campos[8]), fname)


def linha_pipe(linha, fname, contagens):
    """data|favorecido|cnpj|valor|forma|centro_custo|protocolo|via|conta_destino"""
    campos = linha.split("|")
    if eh_linha_total(campos[0]):
        contagens["linhas_total_ignoradas"] += 1
        return None
    if len(campos) == N_CAMPOS_TXT + 1 and "" in campos:
        campos.remove("")  # um "|" a mais desloca todas as colunas
        contagens["txt_pipe_campo_vazio_extra"] += 1
    if len(campos) != N_CAMPOS_TXT:
        return recuperar_por_regex(linha, fname, contagens)
    data, favorecido, cnpj, valor, forma, cc, protocolo, via, conta = campos
    return novo_registro(
        protocolo,
        data,
        valor,
        favorecido,
        cnpj,
        cc,
        forma,
        conta.strip(),
        parse_via(via),
        fname,
    )


def linha_largura_fixa(linha, fname, contagens):
    """AAAAMMDD | valor em centavos (13) | CNPJ (14) | favorecido (40) | CC (10) | protocolo (14) | forma (3) | via"""
    if len(linha) < TAMANHO_LARGURA_FIXA:
        return recuperar_por_regex(
            linha, fname, contagens
        )  # linha cortada ou desalinhada
    return novo_registro(
        linha[85:99].strip(),
        data_aaaammdd(linha[0:8]),
        valor_em_centavos(linha[8:21]),
        linha[35:75].strip(),
        linha[21:35],
        linha[75:85].strip(),
        linha[99:102].strip(),
        "",
        parse_via(linha[102:103].strip()),
        fname,
    )


def layout_txt(primeira_linha):
    """(nome do layout, leitor de uma linha, palavra que indica cabeçalho) pela primeira linha do arquivo."""
    if ";" in primeira_linha:
        return "txt_ponto_virgula", linha_ponto_virgula, "protocolo"
    if "|" in primeira_linha:
        return "txt_pipe", linha_pipe, "favorecido"
    return "txt_largura_fixa", linha_largura_fixa, None


def ler_txt(path):
    """Devolve (registros, contagens)."""
    fname = os.path.basename(path)
    contagens = Counter()
    text, usou_latin1 = ler_texto(path)
    if usou_latin1:
        contagens["txt_latin1"] += 1
    linhas = [linha.rstrip("\r\n") for linha in text.splitlines() if linha.strip()]
    if not linhas:
        return [], contagens
    nome_layout, ler_linha, cabecalho = layout_txt(linhas[0])
    contagens[nome_layout] += 1
    if cabecalho and cabecalho in linhas[0].lower():
        linhas = linhas[1:]
    registros = [ler_linha(linha, fname, contagens) for linha in linhas]
    return [registro for registro in registros if registro is not None], contagens


# ---------------------------------------------------------------- Excel

HEADER_MAP = {
    "protocolo": "protocolo",
    "id": "protocolo",
    "data": "data",
    "dt. pagamento": "data",
    "data_pgto": "data",
    "valor": "valor",
    "valor (r$)": "valor",
    "vlr": "valor",
    "favorecido": "favorecido",
    "fornecedor": "favorecido",
    "razao_social": "favorecido",
    "cnpj": "cnpj",
    "cnpj/cpf": "cnpj",
    "centro de custo": "cc",
    "c. custo": "cc",
    "cc": "cc",
    "forma": "forma",
    "meio de pagamento": "forma",
    "tipo": "forma",
    "conta destino": "conta",
    "dados bancários": "conta",
    "dados bancarios": "conta",
    "destino": "conta",
    "via": "via",
    "emissão": "via",
    "emissao": "via",
}
LINHAS_PROCURANDO_CABECALHO = (
    11  # o cabeçalho pode vir depois de um título de algumas linhas
)
MIN_COLUNAS_RECONHECIDAS = 6


def mapa_de_colunas(linha):
    """{'protocolo': 0, 'data': 1, ...} com as colunas da linha que estão no HEADER_MAP."""
    return {
        HEADER_MAP[str(c).strip().lower()]: j
        for j, c in enumerate(linha)
        if c is not None and str(c).strip().lower() in HEADER_MAP
    }


def achar_cabecalho(linhas):
    """Consome as linhas até achar o cabeçalho; devolve o mapa de colunas ou None."""
    for _, linha in zip(range(LINHAS_PROCURANDO_CABECALHO), linhas, strict=False):
        mapa = mapa_de_colunas(linha)
        if len(mapa) >= MIN_COLUNAS_RECONHECIDAS and "protocolo" in mapa:
            return mapa
    return None


def celula(linha, colunas, nome):
    indice = colunas.get(nome)
    return linha[indice] if indice is not None and indice < len(linha) else None


def eh_serial_excel(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def registro_excel(linha, colunas, fname, contagens):
    """Uma linha da aba -> registro; None para linha vazia ou de total."""
    if not linha or all(v is None for v in linha):
        return None
    if eh_linha_total(celula(linha, colunas, "protocolo")):
        contagens["linhas_total_ignoradas"] += 1  # rodapé "TOTAL" da aba
        return None
    data = celula(linha, colunas, "data")
    if eh_serial_excel(data):
        contagens["excel_datas_serial"] += 1
    valores = {
        nome: celula(linha, colunas, nome)
        for nome in (
            "protocolo",
            "valor",
            "favorecido",
            "cnpj",
            "cc",
            "forma",
            "conta",
            "via",
        )
    }
    return novo_registro(
        valores["protocolo"],
        data,
        valores["valor"],
        valores["favorecido"],
        valores["cnpj"],
        valores["cc"],
        valores["forma"],
        str(valores["conta"] or "").strip(),
        parse_via(valores["via"]),
        fname,
    )


def ler_aba(planilha, fname, contagens):
    linhas = planilha.iter_rows(values_only=True)
    colunas = achar_cabecalho(linhas)
    if not colunas:
        return []
    contagens["excel_abas_lidas"] += 1
    registros = [registro_excel(linha, colunas, fname, contagens) for linha in linhas]
    return [registro for registro in registros if registro is not None]


def ler_excel(path):
    """Devolve (registros, contagens)."""
    fname = os.path.basename(path)
    contagens = Counter()
    regs = []
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for aba in wb.sheetnames:
        if aba.strip().lower() == "aux":
            contagens["excel_abas_aux_ignoradas"] += 1
        else:
            regs += ler_aba(wb[aba], fname, contagens)
    wb.close()
    return regs, contagens


# ---------------------------------------------------------------- tudo junto


def ler_todos(base_dir):
    """Lê as três origens. Devolve (DataFrame com todos os registros brutos, contagens da leitura)."""
    comprovantes = os.path.join(base_dir, "comprovantes")
    contagens = Counter(CONTAGENS_ZERADAS)
    registros, registros_regex = [], []
    for path in sorted(glob.glob(os.path.join(comprovantes, "xml", "*.xml"))):
        pelo_parser, por_regex, do_arquivo = ler_xml(path)
        registros += pelo_parser
        registros_regex += por_regex
        contagens.update(do_arquivo)
    contagens["xml_regex_registros"] = len(registros_regex)
    for path in sorted(glob.glob(os.path.join(comprovantes, "txt", "*.txt"))):
        do_arquivo, contagens_do_arquivo = ler_txt(path)
        registros += do_arquivo
        contagens.update(contagens_do_arquivo)
    for path in sorted(glob.glob(os.path.join(comprovantes, "excel", "*.xlsx"))):
        do_arquivo, contagens_do_arquivo = ler_excel(path)
        registros += do_arquivo
        contagens.update(contagens_do_arquivo)
    todos = pd.concat(
        [pd.DataFrame(registros), pd.DataFrame(registros_regex)], ignore_index=True
    )
    return todos, dict(contagens)
