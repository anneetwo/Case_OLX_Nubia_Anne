import numpy as np
import pandas as pd

from src.tratamento.consolidacao import (
    corrigir_datas,
    deduplicar,
    marcar_valores,
    medir_duplicatas,
    normalizar_cc,
)


def reg(protocolo, data, valor, via=1, arquivo="a.txt", cc="CC-TEC-01"):
    return {
        "protocolo": protocolo,
        "data": data,
        "valor": valor,
        "favorecido": "X",
        "cnpj": "99300001000100",
        "cc": cc,
        "forma": "PIX",
        "conta": "",
        "via": via,
        "arquivo": arquivo,
        "valor_negativo": False,
    }


def test_segunda_via_vence_e_completa_campos():
    df = pd.DataFrame(
        [
            reg("PAG-2026-000001", "2026-01-05", 100.0, via=1, arquivo="v1.txt"),
            reg("PAG-2026-000001", None, np.nan, via=2, arquivo="v2.xml", cc=""),
        ]
    )
    out = deduplicar(df)
    assert len(out) == 1
    pagamento = out.iloc[0]
    assert (
        pagamento["arquivo"] == "v2.xml" and pagamento["via"] == 2
    )  # regra 3: vale a 2ª via
    assert (
        pagamento["valor"] == 100.0 and pagamento["data"] == "2026-01-05"
    )  # campos vazios vêm da outra cópia
    assert pagamento["cc"] == "CC-TEC-01"
    assert medir_duplicatas(df, out) == {
        "duplicatas_com_conflito": 0,
        "duplicados_removidos": 1,
    }


def test_data_corrigida_pelo_protocolo_vizinho():
    df = pd.DataFrame(
        [
            reg("PAG-2026-000001", "2026-01-05", 10.0),
            reg("PAG-2026-000002", "2016-01-05", 20.0),  # ano digitado errado
            reg("PAG-2026-000003", None, 30.0),  # data impossível que virou nulo
            reg("PAG-2026-000004", "2026-01-05", 40.0),
        ]
    )
    out = corrigir_datas(df)
    assert out["data"].tolist() == ["2026-01-05"] * 4
    assert out["data_corrigida"].tolist() == [False, True, True, False]
    assert not out["data_incerta"].any()


def test_normalizar_centro_de_custo():
    validos = {"CC-JUR-02", "CC-RH-02"}
    assert normalizar_cc("CCJUR02", validos) == "CC-JUR-02"
    assert normalizar_cc("JUR-02", validos) == "CC-JUR-02"
    assert normalizar_cc("CCRH02", validos) == "CC-RH-02"
    assert (
        normalizar_cc("CC-MKT-92", validos) == ""
    )  # não existe: cai no CC padrão do fornecedor


def test_etapas_nao_mexem_no_dataframe_de_entrada():
    df = pd.DataFrame(
        [
            reg("PAG-2026-000002", "2016-01-05", 20.0),
            reg("PAG-2026-000001", "2026-01-05", 10.0),
        ]
    )
    copia = df.copy()
    df.pipe(deduplicar).pipe(corrigir_datas).pipe(marcar_valores)
    pd.testing.assert_frame_equal(df, copia)


def test_valor_em_centavos_so_e_marcado():
    valores = [
        100.0,
        101.5,
        99.9,
        120.0,
        10000.0,
    ]  # 10.000 = 100x a mediana e sem centavos
    df = pd.DataFrame(
        [reg(f"PAG-2026-00000{i}", "2026-01-05", v) for i, v in enumerate(valores)]
    )
    out = marcar_valores(df)
    assert out["valor_suspeito"].tolist() == [False, False, False, False, True]
    assert out["valor"].tolist() == valores  # ninguém corrigiu sozinho


def test_mesmo_protocolo_com_valor_conflitante_fica_marcado():
    df = pd.DataFrame(
        [
            reg("PAG-2026-000010", "2026-01-05", 100.0, via=1, arquivo="v1.txt"),
            reg("PAG-2026-000010", "2026-01-05", 200.0, via=2, arquivo="v2.xml"),
        ]
    )
    out = deduplicar(df)
    assert len(out) == 1
    assert bool(out.iloc[0]["duplicata_conflito"])
    assert medir_duplicatas(df, out)["duplicatas_com_conflito"] == 1


def test_mesmo_protocolo_com_cnpj_conflitante_fica_marcado():
    primeira = reg("PAG-2026-000011", "2026-01-05", 100.0, via=1)
    segunda = reg("PAG-2026-000011", "2026-01-05", 100.0, via=2)
    segunda["cnpj"] = "11222333000181"
    out = deduplicar(pd.DataFrame([primeira, segunda]))
    assert bool(out.iloc[0]["duplicata_conflito"])
