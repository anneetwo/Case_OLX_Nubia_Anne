import numpy as np
import pandas as pd

from src.tratamento.consolidacao import corrigir_data_e_valor, deduplicar, normalizar_cc


def reg(protocolo, data, valor, via=1, arquivo="a.txt", cc="CC-TEC-01"):
    return {"protocolo": protocolo, "data": data, "valor": valor, "favorecido": "X", "cnpj": "99300001000100",
            "cc": cc, "forma": "PIX", "conta": "", "via": via, "arquivo": arquivo, "valor_negativo": False}


def test_segunda_via_vence_e_completa_campos():
    df = pd.DataFrame([reg("PAG-2026-000001", "2026-01-05", 100.0, via=1, arquivo="v1.txt"),
                       reg("PAG-2026-000001", None, np.nan, via=2, arquivo="v2.xml", cc="")])
    out = deduplicar(df)
    assert len(out) == 1
    r = out.iloc[0]
    assert r["arquivo"] == "v2.xml" and r["via"] == 2           # regra 3: vale a 2ª via
    assert r["valor"] == 100.0 and r["data"] == "2026-01-05"    # campos vazios vêm da outra cópia
    assert r["cc"] == "CC-TEC-01"


def test_data_corrigida_pelo_protocolo_vizinho():
    df = pd.DataFrame([reg("PAG-2026-000001", "2026-01-05", 10.0),
                       reg("PAG-2026-000002", "2016-01-05", 20.0),     # ano digitado errado
                       reg("PAG-2026-000003", None, 30.0),             # data impossível que virou nulo
                       reg("PAG-2026-000004", "2026-01-05", 40.0)])
    out = corrigir_data_e_valor(df)
    assert out["data"].tolist() == ["2026-01-05"] * 4
    assert out["data_corrigida"].tolist() == [False, True, True, False]
    assert not out["data_incerta"].any()


def test_normalizar_centro_de_custo():
    validos = {"CC-JUR-02", "CC-RH-02"}
    assert normalizar_cc("CCJUR02", validos) == "CC-JUR-02"
    assert normalizar_cc("JUR-02", validos) == "CC-JUR-02"
    assert normalizar_cc("CCRH02", validos) == "CC-RH-02"
    assert normalizar_cc("CC-MKT-92", validos) == ""         # não existe: cai no CC padrão do fornecedor
