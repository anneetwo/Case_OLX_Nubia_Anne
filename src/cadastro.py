"""Leitura de centros_de_custo.xlsx (centros de custo, fornecedores e solicitantes).

São só funções: cada uma recebe uma aba e devolve um dicionário de consulta. Antes isso era a classe
`Cadastros`, mas ela não tinha comportamento nenhum, só guardava valores, então não precisava ser classe.
O tratamento dos comprovantes e o agente usam este mesmo arquivo.
"""

import pandas as pd

from .texto import norm_cnpj, norm_text

ABAS = ("centros_de_custo", "fornecedores", "solicitantes")


def ler_cadastro(caminho):
    """Devolve as três abas como DataFrames: {"centros_de_custo": ..., "fornecedores": ..., "solicitantes": ...}."""
    planilha = pd.ExcelFile(caminho)
    return {aba: planilha.parse(aba) for aba in ABAS}


def area_por_centro_de_custo(centros_de_custo):
    """{"CC-MKT-01": "Marketing", ...}"""
    codigos = centros_de_custo["codigo"].astype(str).str.strip().str.upper()
    areas = centros_de_custo["area_dona"].astype(str).str.strip()
    return dict(zip(codigos, areas, strict=True))


def _dados_fornecedor(linha):
    """(razão social, CNPJ com 14 dígitos, centro de custo padrão)"""
    return (
        str(linha["razao_social"]).strip(),
        norm_cnpj(linha["cnpj"]),
        str(linha["centro_custo_padrao"]).strip().upper(),
    )


def fornecedores_por_nome(fornecedores):
    """Nome normalizado -> (razão social, CNPJ, CC padrão)."""
    return {
        norm_text(linha["razao_social"]): _dados_fornecedor(linha)
        for _, linha in fornecedores.iterrows()
    }


def fornecedores_por_cnpj(fornecedores):
    """CNPJ sem zeros à esquerda -> (razão social, CNPJ, CC padrão)."""
    return {
        norm_cnpj(linha["cnpj"]).lstrip("0"): _dados_fornecedor(linha)
        for _, linha in fornecedores.iterrows()
        if norm_cnpj(linha["cnpj"]).lstrip("0")
    }


def solicitantes_por_email(solicitantes):
    """E-mail em minúsculas -> (nome, área)."""
    return {
        str(linha["email"]).lower(): (linha["nome"], linha["area"])
        for _, linha in solicitantes.iterrows()
    }


def solicitantes_por_slack(solicitantes):
    """ID do Slack -> (nome, área)."""
    return {
        str(linha["id_slack"]): (linha["nome"], linha["area"])
        for _, linha in solicitantes.iterrows()
    }
