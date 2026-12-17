import os
import sys

import pandas as pd
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
BASE_REAL = os.path.join(RAIZ, "dados", "base_candidato")


@pytest.fixture
def cadastro_xlsx(tmp_path):
    """Cadastro mínimo com as três abas, no mesmo formato de centros_de_custo.xlsx."""
    path = tmp_path / "centros_de_custo.xlsx"
    with pd.ExcelWriter(path) as w:
        pd.DataFrame(
            {
                "codigo": ["CC-MKT-01", "CC-TEC-01", "CC-RH-02"],
                "descricao": ["Marca", "Nuvem", "Folha"],
                "area_dona": ["Marketing", "Tech", "RH"],
                "restrito": ["não", "não", "sim (RH e Finanças)"],
            }
        ).to_excel(w, sheet_name="centros_de_custo", index=False)
        pd.DataFrame(
            {
                "razao_social": [
                    "Vanguarda Tecnologia Ltda",
                    "Cais Comércio ME",
                    "Folha de pagamento - Colaboradores",
                ],
                "cnpj": [
                    "99.300.001/0001-00",
                    "99.300.002/0001-00",
                    "99.122.222/0001-00",
                ],
                "centro_custo_padrao": ["CC-TEC-01", "CC-MKT-01", "CC-RH-02"],
            }
        ).to_excel(w, sheet_name="fornecedores", index=False)
        pd.DataFrame(
            {
                "nome": ["Ana Tech", "Bia Mkt", "Caio RH"],
                "email": ["ana@x.example", "bia@x.example", "caio@x.example"],
                "area": ["Tech", "Marketing", "RH"],
                "id_slack": ["U1", "U2", "U3"],
            }
        ).to_excel(w, sheet_name="solicitantes", index=False)
    return str(path)


def pagamento(
    protocolo,
    data,
    valor,
    fav,
    cc,
    conta="341/0597/14725-1",
    forma="PIX",
    via=1,
    **extra,
):
    from src.texto import norm_text

    base = {
        "protocolo": protocolo,
        "data": data,
        "valor": valor,
        "favorecido": fav,
        "cnpj": "",
        "cc": cc,
        "forma": forma,
        "conta": conta,
        "via": via,
        "arquivo": f"{protocolo}.xml",
        "cc_norm": cc,
        "cc_resolvido": cc,
        "cnpj_canonico": "",
        "fav_canonico": fav,
        "fav_norm": norm_text(fav),
        "data_suspeita": False,
        "data_original": data,
        "data_corrigida": False,
        "data_incerta": False,
        "valor_negativo": False,
        "valor_ausente": False,
        "valor_suspeito": False,
    }
    base.update(extra)
    return base


@pytest.fixture
def pagamentos():
    return pd.DataFrame(
        [
            pagamento(
                "PAG-2026-000001",
                "2026-03-10",
                1500.00,
                "Vanguarda Tecnologia Ltda",
                "CC-TEC-01",
            ),
            pagamento(
                "PAG-2026-000002",
                "2026-03-20",
                2500.00,
                "Vanguarda Tecnologia Ltda",
                "CC-TEC-01",
            ),
            pagamento(
                "PAG-2026-000003",
                "2026-04-05",
                8200.00,
                "Cais Comércio ME",
                "CC-MKT-01",
                conta="BOL:12345678901234567890123456789012345678901234567",
                forma="Boleto",
            ),
            pagamento(
                "PAG-2026-000004",
                "2026-07-05",
                1292830.71,
                "Folha de pagamento - Colaboradores",
                "CC-RH-02",
            ),
        ]
    )


def pedido(texto, quem="ana@x.example", canal="csv", data="2026-11-10 10:00"):
    return {
        "id_pedido": "PED-TESTE",
        "canal": canal,
        "data_pedido": pd.Timestamp(data),
        "email": quem if canal != "slack" else None,
        "slack": quem if canal == "slack" else None,
        "nome_informado": "",
        "texto": texto,
    }


def llm_que_responde(*respostas):
    """Um ExtratorLLM de verdade (Pydantic AI), mas com um modelo falso que devolve `respostas` em ordem.
    Guarda em `.vistas` as mensagens que o modelo recebeu em cada chamada, para testar a memória."""
    from pydantic_ai.messages import ModelResponse, ToolCallPart
    from pydantic_ai.models.function import FunctionModel

    from src.agente.llm import ExtratorLLM

    vistas = []

    def responder(mensagens, info):
        vistas.append(list(mensagens))
        campos = respostas[min(len(vistas), len(respostas)) - 1]
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, campos)])

    llm = ExtratorLLM(FunctionModel(responder), nome="falso")
    llm.vistas = vistas
    return llm
