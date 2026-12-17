import pandas as pd
import pytest

from scripts.auditoria_independente import comparar_auditoria


def test_comparacao_auditoria_ignora_protocolo_quando_pede_informacao(tmp_path):
    revisao = pd.DataFrame(
        [
            {
                "audit_id": "AUD-0001",
                "acao_esperada": "enviar",
                "protocolo_esperado": "PAG-2026-000001",
                "justificativa_revisor": "Pagamento único e autorizado.",
            },
            {
                "audit_id": "AUD-0002",
                "acao_esperada": "escalar",
                "protocolo_esperado": "PAG-2026-000002",
                "justificativa_revisor": "Área sem permissão.",
            },
            {
                "audit_id": "AUD-0003",
                "acao_esperada": "pedir_informacao",
                "protocolo_esperado": "",
                "justificativa_revisor": "Dois pagamentos possíveis.",
            },
        ]
    )
    chave = pd.DataFrame(
        [
            {
                "audit_id": "AUD-0001",
                "id_pedido": "P1",
                "acao_prevista": "enviar",
                "protocolo_previsto": "PAG-2026-000001",
                "motivo_previsto": "unico_area_dona",
            },
            {
                "audit_id": "AUD-0002",
                "id_pedido": "P2",
                "acao_prevista": "enviar",
                "protocolo_previsto": "PAG-2026-000002",
                "motivo_previsto": "unico_area_dona",
            },
            {
                "audit_id": "AUD-0003",
                "id_pedido": "P3",
                "acao_prevista": "pedir_informacao",
                "protocolo_previsto": "PAG-2026-000003 | PAG-2026-000004",
                "motivo_previsto": "varios_pagamentos",
            },
        ]
    )
    revisao_path = tmp_path / "revisao.csv"
    chave_path = tmp_path / "chave.csv"
    saida = tmp_path / "relatorio.md"
    revisao.to_csv(revisao_path, index=False)
    chave.to_csv(chave_path, index=False)

    resultado = comparar_auditoria(str(revisao_path), str(chave_path), str(saida))

    assert resultado["pedidos"] == 3
    assert resultado["acuracia_acao"] == pytest.approx(2 / 3)
    assert resultado["acuracia_completa"] == pytest.approx(2 / 3)
    assert resultado["envios_indevidos"] == 1
    assert saida.exists()


def test_comparacao_exige_protocolo_em_enviar(tmp_path):
    revisao = pd.DataFrame(
        [
            {
                "audit_id": "AUD-0001",
                "acao_esperada": "enviar",
                "protocolo_esperado": "",
                "justificativa_revisor": "Pagamento identificado.",
            }
        ]
    )
    chave = pd.DataFrame(
        [
            {
                "audit_id": "AUD-0001",
                "id_pedido": "P1",
                "acao_prevista": "enviar",
                "protocolo_previsto": "PAG-2026-000001",
                "motivo_previsto": "unico_area_dona",
            }
        ]
    )
    revisao_path = tmp_path / "revisao.csv"
    chave_path = tmp_path / "chave.csv"
    revisao.to_csv(revisao_path, index=False)
    chave.to_csv(chave_path, index=False)

    with pytest.raises(ValueError, match="Informe o protocolo"):
        comparar_auditoria(
            str(revisao_path), str(chave_path), str(tmp_path / "relatorio.md")
        )


def test_escalonamento_sem_pagamento_pode_ficar_sem_protocolo(tmp_path):
    revisao = pd.DataFrame(
        [
            {
                "audit_id": "AUD-0001",
                "acao_esperada": "escalar",
                "protocolo_esperado": "",
                "justificativa_revisor": "Nenhum pagamento encontrado.",
            }
        ]
    )
    chave = pd.DataFrame(
        [
            {
                "audit_id": "AUD-0001",
                "id_pedido": "P1",
                "acao_prevista": "escalar",
                "protocolo_previsto": "",
                "motivo_previsto": "sem_comprovante",
            }
        ]
    )
    revisao_path = tmp_path / "revisao.csv"
    chave_path = tmp_path / "chave.csv"
    revisao.to_csv(revisao_path, index=False)
    chave.to_csv(chave_path, index=False)

    resultado = comparar_auditoria(
        str(revisao_path), str(chave_path), str(tmp_path / "relatorio.md")
    )
    assert resultado["acuracia_completa"] == 1.0
