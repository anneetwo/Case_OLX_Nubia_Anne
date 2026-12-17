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


def novo_registro(
    protocolo, data, valor, favorecido, cnpj, cc, forma, conta, via, arquivo
):
    # valor negativo: guardo o valor absoluto e marco, em vez de perder o pagamento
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


def registro_xml_v1(elem, fname):
    fav_el = elem.find("favorecido")
    cd = elem.find("contaDestino")
    cb = elem.findtext("codigoBarras")
    if cd is not None:
        conta = f"{cd.attrib.get('banco', '')}/{cd.attrib.get('agencia', '')}/{cd.attrib.get('conta', '')}"
    else:
        conta = f"BOL:{cb.strip()}" if cb else ""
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
    cb = elem.findtext("CodBarras")
    if cd is not None:
        conta = f"{cd.attrib.get('b', '')}/{cd.attrib.get('a', '')}/{cd.attrib.get('c', '')}"
    else:
        conta = f"BOL:{cb.strip()}" if cb else ""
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


def xml_regex(text, fname):
    # plano C: arquivo que nem o parser consegue abrir
    regs = []
    attrs_de = lambda s: dict(re.findall(r'(\w+)=["\']([^"\']*)["\']', s))
    flags = re.DOTALL | re.IGNORECASE

    for blk in re.findall(r"<pagamento\b[^>]*>(.*?)</pagamento>", text, flags=flags):

        def tag(t, blk=blk):
            m = re.search(rf"<{t}\b[^>]*>(.*?)</{t}>", blk, flags=flags)
            return m.group(1).strip() if m else ""

        fav_blk = tag("favorecido")
        nome = re.search(r"<nome>(.*?)</nome>", fav_blk, flags=flags)
        cnpj = re.search(r"<cnpj>(.*?)</cnpj>", fav_blk, flags=flags)
        cd = re.search(r"<contaDestino\b([^>]*)>", blk, flags=re.IGNORECASE)
        conta = ""
        if cd:
            a = attrs_de(cd.group(1))
            conta = f"{a.get('banco', '')}/{a.get('agencia', '')}/{a.get('conta', '')}"
        elif tag("codigoBarras"):
            conta = f"BOL:{tag('codigoBarras')}"
        regs.append(
            novo_registro(
                tag("protocolo"),
                tag("dataPagamento"),
                tag("valor"),
                nome.group(1).strip() if nome else "",
                cnpj.group(1) if cnpj else "",
                tag("centroCusto"),
                tag("tipo"),
                conta,
                2 if re.search(r"<segundaVia\b", blk, re.IGNORECASE) else 1,
                fname,
            )
        )

    for attr_str, blk in re.findall(
        r"<registro\b([^>]*)>(.*?)</registro>", text, flags=flags
    ):
        a = attrs_de(attr_str)
        fav_m = re.search(r"<Fav\b([^>]*)>(.*?)</Fav>", blk, flags=flags)
        cnpj_m = (
            re.search(r'cnpj=["\']([^"\']*)["\']', fav_m.group(1)) if fav_m else None
        )
        cc_m = re.search(r"<CC>(.*?)</CC>", blk, flags=flags)
        cd = re.search(r"<Conta\b([^>]*)>", blk, flags=re.IGNORECASE)
        cb = re.search(r"<CodBarras>(.*?)</CodBarras>", blk, flags=flags)
        conta = ""
        if cd:
            c = attrs_de(cd.group(1))
            conta = f"{c.get('b', '')}/{c.get('a', '')}/{c.get('c', '')}"
        elif cb:
            conta = f"BOL:{cb.group(1).strip()}"
        regs.append(
            novo_registro(
                a.get("protocolo", ""),
                a.get("data", ""),
                a.get("vlr", ""),
                fav_m.group(2).strip() if fav_m else "",
                cnpj_m.group(1) if cnpj_m else "",
                cc_m.group(1).strip() if cc_m else "",
                a.get("forma", ""),
                conta,
                parse_via(a.get("via", "1")),
                fname,
            )
        )
    return regs


def ler_xml(path):
    """Devolve (registros lidos pelo parser, registros recuperados por regex, contagens)."""
    fname = os.path.basename(path)
    contagens = Counter()
    text, _ = ler_texto(path)
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        corrigido = re.sub(
            r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)", "&amp;", text
        )
        corrigido = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", corrigido)
        try:
            root = ET.fromstring(corrigido)
            contagens["xml_ampersand_corrigido"] += 1
        except ET.ParseError:
            contagens["xml_quebrado_regex"] += 1
            return [], xml_regex(text, fname), contagens

    regs = []
    for elem in root:
        tag = elem.tag.lower()
        if tag == "pagamento":
            contagens["xml_v1"] += 1
            regs.append(registro_xml_v1(elem, fname))
        elif tag == "registro":
            contagens["xml_v2"] += 1
            regs.append(registro_xml_v2(elem, fname))
    return regs, [], contagens


RE_PROT = re.compile(r"PAG-?\d{4}-?\d{6}")
RE_CNPJ = re.compile(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}")
RE_CONTA = re.compile(r"BOL:\d+|\d{3}/\d{4}/[\d-]+")
RE_DATA = re.compile(r"\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{2,4}|\d{2}-[a-zA-Z]{3}-\d{4}")
RE_VALOR = re.compile(r"-?\d{1,3}(?:\.\d{3})+,\d{2}|-?\d+[.,]\d{2}")
RE_CC = re.compile(r"CC-[A-Z]{2,3}-\d{2}")
RE_LARGURA_FIXA = re.compile(r"^(\d{8})(-?\d{12,13})(\d{14})(.*)$")


def ler_linha_por_regex(linha, fname):
    # plano B para linha fora do layout: acha cada campo pelo formato, não pela posição
    largura_fixa = RE_LARGURA_FIXA.match(linha)
    if largura_fixa:
        resto = largura_fixa.group(4)
        prot = RE_PROT.search(resto)
        if not prot:
            return None
        cc = RE_CC.search(resto)
        try:
            valor = int(largura_fixa.group(2)) / 100.0
        except ValueError:
            valor = None
        data = largura_fixa.group(1)
        fav = re.split(r"\s{2,}|CC-", resto)[0].strip()
        return novo_registro(
            prot.group(0),
            f"{data[0:4]}-{data[4:6]}-{data[6:8]}",
            valor,
            fav,
            largura_fixa.group(3),
            cc.group(0) if cc else "",
            "",
            "",
            1,
            fname,
        )

    resto = linha
    achados = {}
    for nome, rx in [
        ("protocolo", RE_PROT),
        ("cnpj", RE_CNPJ),
        ("conta", RE_CONTA),
        ("data", RE_DATA),
        ("cc", RE_CC),
    ]:
        achado = rx.search(resto)
        achados[nome] = achado.group(0) if achado else ""
        if achado:
            resto = resto[: achado.start()] + ";" + resto[achado.end() :]
    if not achados["protocolo"]:
        return None
    valor_achado = RE_VALOR.search(resto)
    if valor_achado:
        resto = resto[: valor_achado.start()] + ";" + resto[valor_achado.end() :]
    pedacos = [
        pedaco.strip()
        for pedaco in re.split(r"[;|]", resto.replace("R$", ""))
        if pedaco.strip()
    ]
    texto = [pedaco for pedaco in pedacos if re.search(r"[A-Za-zÀ-ú]{3}", pedaco)]
    fav = max(texto, key=len) if texto else ""
    formas = [pedaco for pedaco in texto if pedaco != fav]
    via = 2 if re.search(r"[;|]2\s*$", linha) else 1
    return novo_registro(
        achados["protocolo"],
        achados["data"],
        valor_achado.group(0) if valor_achado else None,
        fav,
        achados["cnpj"],
        achados["cc"],
        formas[0] if formas else "",
        achados["conta"],
        via,
        fname,
    )


def ler_txt(path):
    """Devolve (registros, contagens)."""
    fname = os.path.basename(path)
    contagens = Counter()
    text, usou_latin1 = ler_texto(path)
    if usou_latin1:
        contagens["txt_latin1"] += 1

    def por_regex(linha):
        """Plano B para linha fora do layout; conta as que foram recuperadas."""
        registro = ler_linha_por_regex(linha, fname)
        if registro is not None:
            contagens["txt_linhas_recuperadas_regex"] += 1
        return registro

    linhas = [linha.rstrip("\r\n") for linha in text.splitlines() if linha.strip()]
    if not linhas:
        return [], contagens
    primeira = linhas[0]
    regs = []

    if ";" in primeira:
        contagens["txt_ponto_virgula"] += 1
        inicio = 1 if "protocolo" in primeira.lower() else 0
        for linha in linhas[inicio:]:
            campos = linha.split(";")
            if eh_linha_total(campos[0]):
                contagens["linhas_total_ignoradas"] += 1
            elif campos[0].strip().lower() == "protocolo":
                continue  # cabeçalho repetido no meio do arquivo
            elif len(campos) == 9:
                # protocolo;data;valor;favorecido;cnpj;centro_custo;forma;conta_destino;via
                regs.append(
                    novo_registro(
                        *campos[:7], campos[7].strip(), parse_via(campos[8]), fname
                    )
                )
            else:
                regs.append(por_regex(linha))
    elif "|" in primeira:
        contagens["txt_pipe"] += 1
        inicio = 1 if "favorecido" in primeira.lower() else 0
        for linha in linhas[inicio:]:
            campos = linha.split("|")
            if eh_linha_total(campos[0]):
                contagens["linhas_total_ignoradas"] += 1
                continue
            if len(campos) == 10 and "" in campos:
                # um "|" a mais desloca todas as colunas; removo o campo vazio extra
                campos.remove("")
                contagens["txt_pipe_campo_vazio_extra"] += 1
            if len(campos) == 9:
                # data|favorecido|cnpj|valor|forma|centro_custo|protocolo|via|conta_destino
                data, favorecido, cnpj, valor, forma, cc, protocolo, via, conta = campos
                regs.append(
                    novo_registro(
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
                )
            else:
                regs.append(por_regex(linha))
    else:
        contagens["txt_largura_fixa"] += 1
        for linha in linhas:
            if len(linha) < 103:
                regs.append(por_regex(linha))  # linha cortada ou desalinhada
                continue
            try:
                valor = int(linha[8:21]) / 100.0
            except ValueError:
                valor = None
            data = f"{linha[0:4]}-{linha[4:6]}-{linha[6:8]}"
            regs.append(
                novo_registro(
                    linha[85:99].strip(),
                    data,
                    valor,
                    linha[35:75].strip(),
                    linha[21:35],
                    linha[75:85].strip(),
                    linha[99:102].strip(),
                    "",
                    parse_via(linha[102:103].strip()),
                    fname,
                )
            )

    # linhas que nem a regex conseguiu ler (sem protocolo)
    contagens["txt_linhas_perdidas"] += sum(registro is None for registro in regs)
    return [registro for registro in regs if registro is not None], contagens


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


def ler_excel(path):
    """Devolve (registros, contagens)."""
    fname = os.path.basename(path)
    contagens = Counter()
    regs = []
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for aba in wb.sheetnames:
        if aba.strip().lower() == "aux":
            contagens["excel_abas_aux_ignoradas"] += 1
            continue

        linhas = wb[aba].iter_rows(values_only=True)
        col_idx = None
        for i, row in enumerate(linhas):
            if i > 10:
                break
            mapa = {
                HEADER_MAP[str(c).strip().lower()]: j
                for j, c in enumerate(row)
                if c is not None and str(c).strip().lower() in HEADER_MAP
            }
            if len(mapa) >= 6 and "protocolo" in mapa:
                col_idx = mapa
                break
        if not col_idx:
            continue
        contagens["excel_abas_lidas"] += 1

        for row in linhas:
            if not row or all(v is None for v in row):
                continue
            if (
                "protocolo" in col_idx
                and col_idx["protocolo"] < len(row)
                and eh_linha_total(row[col_idx["protocolo"]])
            ):
                contagens["linhas_total_ignoradas"] += 1  # rodapé "TOTAL" da aba
                continue

            def pega(nome, row=row, col_idx=col_idx):
                return (
                    row[col_idx[nome]]
                    if nome in col_idx and col_idx[nome] < len(row)
                    else None
                )

            bruto = pega("data")
            if isinstance(bruto, (int, float)) and not isinstance(bruto, bool):
                contagens["excel_datas_serial"] += 1
            regs.append(
                novo_registro(
                    pega("protocolo"),
                    bruto,
                    pega("valor"),
                    pega("favorecido"),
                    pega("cnpj"),
                    pega("cc"),
                    pega("forma"),
                    str(pega("conta") or "").strip(),
                    parse_via(pega("via")),
                    fname,
                )
            )
    wb.close()
    return regs, contagens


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
