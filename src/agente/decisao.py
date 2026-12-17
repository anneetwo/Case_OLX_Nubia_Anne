"""A Selma: identifica o pagamento e aplica as 6 regras da política.

Fluxo de cada pedido:
    solicitante -> área (cadastro, nunca o que o texto diz)
    texto -> extração por regras (e, se as regras não acharem nada, o LLM pelo Pydantic AI)
          -> junta com o que a pessoa já tinha dito na conversa (memória, ver `conversa.py`)
    fornecedor -> pagamentos candidatos -> filtros de data/mês e valor
    0 candidatos -> escalar (regra 5) | vários -> pedir_informacao (regras 3 e 6)
    1 candidato -> folha? (regra 1) -> área dona do CC? (regra 2) -> enviar ou escalar
A resposta ao solicitante é montada em `resposta.py` (regra 4: conta mascarada).

`Agente` é uma classe porque carrega estado de verdade: os índices de busca dos 147 mil pagamentos,
montados uma vez só, e o LLM. As regras em si são funções.
"""

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from .. import cadastro
from ..texto import norm_text, sem_sufixo
from .extracao import extrair
from .parametros import (
    AREAS_FOLHA,
    CC_FOLHA,
    CORTE_FUZZY,
    CORTE_PALAVRA,
    TOLERANCIA_MIL,
    TOLERANCIA_VALOR,
)
from .resposta import rascunho
from .seguranca import trava_final
from .tipos import Campos, Decisao, Origem, campos_vazios

MODOS_LLM = ("reserva", "sempre")


def palavra_a_palavra(nome_a, nome_b, corte=CORTE_PALAVRA):
    """Erro de digitação muda uma letra, não troca a palavra: 'Vaguarda' ~ 'Vanguarda' passa,
    'Oásis Comércio' x 'Cais Comércio' não passa (OASIS x CAIS = 67)."""
    palavras_a, palavras_b = nome_a.split(), nome_b.split()
    if len(palavras_a) != len(palavras_b):
        palavras_a, palavras_b = sem_sufixo(nome_a).split(), sem_sufixo(nome_b).split()
    return len(palavras_a) == len(palavras_b) and all(
        fuzz.ratio(a, b) >= corte for a, b in zip(palavras_a, palavras_b, strict=True)
    )


def juntar_com_memoria(
    campos_novos: Campos, campos_anteriores: Campos | None
) -> Campos:
    """Completa o que a pessoa disse agora com o que ela já tinha dito na mesma conversa.
    O que veio na mensagem nova vale mais. Data exata substitui o mês, e valor exato substitui o aproximado."""
    if not campos_anteriores:
        return campos_novos.copy()
    nome_novo = campos_novos.get("fornecedor_txt")
    nome_anterior = campos_anteriores.get("fornecedor_txt")
    mudou_assunto = (
        nome_novo
        and (
            campos_anteriores.get("folha")
            or (nome_anterior and norm_text(nome_novo) != norm_text(nome_anterior))
        )
    ) or (campos_novos.get("folha") and nome_anterior)
    if mudou_assunto:
        return campos_novos.copy()
    juntos: Campos = campos_anteriores.copy()
    for campo, valor in campos_novos.items():
        if valor is not None and valor != "" and valor is not False:
            juntos[campo] = valor  # type: ignore[literal-required]
    if campos_novos.get("data") is not None:
        juntos["mes"] = juntos["ano"] = None
        juntos["data_invalida"] = False
    if campos_novos.get("mes") is not None:
        juntos["data"] = None
        juntos["ano"] = campos_novos.get("ano")
        juntos["data_invalida"] = False
    if campos_novos.get("data_invalida"):
        juntos["data"] = juntos["mes"] = juntos["ano"] = None
    if campos_novos.get("valor") is not None:
        juntos["valor_aprox"] = None
        juntos["valor_invalido"] = False
    if campos_novos.get("valor_aprox") is not None:
        juntos["valor"] = None
        juntos["valor_invalido"] = False
    if campos_novos.get("valor_invalido"):
        juntos["valor"] = juntos["valor_aprox"] = None
    return juntos


class Agente:
    def __init__(self, pagamentos, cadastro_path, llm=None, modo_llm="reserva"):
        """modo_llm: "reserva" = o LLM só lê o pedido quando as regras não acham nada (padrão);
        "sempre" = o LLM lê todos os pedidos no lugar das regras (usado para medir o LLM)."""
        if modo_llm not in MODOS_LLM:
            raise ValueError("modo_llm deve ser 'reserva' ou 'sempre'")
        planilhas = cadastro.ler_cadastro(cadastro_path)
        self.cc_area = cadastro.area_por_centro_de_custo(planilhas["centros_de_custo"])
        self.solicitante_por_email = cadastro.solicitantes_por_email(
            planilhas["solicitantes"]
        )
        self.solicitante_por_slack = cadastro.solicitantes_por_slack(
            planilhas["solicitantes"]
        )
        self.llm = llm
        self.modo_llm = modo_llm

        self.pagamentos = pagamentos.copy().reset_index(drop=True)
        self.pagamentos["data_dt"] = pd.to_datetime(self.pagamentos["data"])
        self.linhas_por_nome = self.pagamentos.groupby("fav_norm").indices
        self.nomes = list(self.linhas_por_nome)
        self.nomes_sem_sufixo = {}
        for nome in self.nomes:
            self.nomes_sem_sufixo.setdefault(sem_sufixo(nome), []).append(nome)
        self.folha = self.pagamentos[self.pagamentos["cc_resolvido"] == CC_FOLHA]

    # ------------------------------------------------------------ quem pediu
    def identificar_solicitante(self, pedido):
        """(nome, área) pelo cadastro; (None, None) se a pessoa não está lá."""
        if pedido["canal"] == "slack":
            solicitante = self.solicitante_por_slack.get(str(pedido.get("slack")))
        else:
            solicitante = self.solicitante_por_email.get(
                str(pedido.get("email")).lower()
            )
        return solicitante if solicitante else (None, None)

    # ------------------------------------------------------------ o que a pessoa pediu
    def entender(
        self, pedido, campos_anteriores: Campos | None = None, historico_llm=()
    ) -> tuple[Campos, Origem, list]:
        """Lê a mensagem (regras, e o LLM se precisar) e junta com a memória da conversa.
        Devolve (campos, quem leu, mensagens novas trocadas com o LLM)."""
        campos, origem, mensagens = self.ler_mensagem(pedido, historico_llm)
        return juntar_com_memoria(campos, campos_anteriores), origem, mensagens

    def ler_mensagem(self, pedido, historico_llm=()) -> tuple[Campos, Origem, list]:
        """Só a mensagem nova. O LLM entra se as regras não acharam nem fornecedor nem "folha" nela."""
        campos = extrair(pedido["texto"], pedido["data_pedido"])
        if campos["data_invalida"] or campos["valor_invalido"]:
            return campos, "regras", []
        sempre = self.modo_llm == "sempre"
        regras_nao_acharam = not campos["folha"] and not campos["fornecedor_txt"]
        if self.llm is None or not (sempre or regras_nao_acharam):
            return campos, "regras", []

        lidos, mensagens = self.llm.extrair(
            pedido["texto"], pedido["data_pedido"], historico=historico_llm
        )
        if not lidos:
            return campos, "regras", mensagens
        if sempre:  # só o que o LLM leu, para medir o LLM sozinho
            campos = campos_vazios()
        # `campos_validos` (llm.py) só devolve chaves de Campos, já conferidas
        campos.update(lidos)
        if lidos.get("data") is not None:
            campos["mes"] = campos["ano"] = None
        elif lidos.get("mes") is not None:
            campos["data"] = None
            campos["ano"] = lidos.get("ano") or pedido["data_pedido"].year
        if lidos.get("valor") is not None:
            campos["valor_aprox"] = None
        elif lidos.get("valor_aprox") is not None:
            campos["valor"] = None
        return campos, "llm", mensagens

    # ------------------------------------------------------------ qual fornecedor
    def achar_fornecedores(self, nome_txt):
        """Devolve (lista de nomes normalizados da base, como achou)."""
        if not nome_txt:
            return [], "sem_nome"
        nome = norm_text(nome_txt)
        if nome in self.linhas_por_nome:
            return [nome], "exato"
        if nome in self.nomes_sem_sufixo:  # citou sem Ltda/ME/EPP/S.A.
            return self.nomes_sem_sufixo[nome], "sem_sufixo"
        palavras = set(nome.split())
        contem = [outro for outro in self.nomes if palavras <= set(outro.split())]
        if contem and (
            len(palavras) >= 2 or len(nome) >= 5
        ):  # apelido: "Café & Copa", "NuvemBR"
            return contem, "apelido"
        parecidos = process.extract(
            nome, self.nomes, scorer=fuzz.ratio, limit=5, score_cutoff=CORTE_FUZZY
        )
        parecidos = [
            (outro, nota)
            for outro, nota, _ in parecidos
            if palavra_a_palavra(nome, outro)
        ]
        if parecidos:  # erro de digitação: "Vaguarda"
            melhor_nota = parecidos[0][1]
            return [
                outro for outro, nota in parecidos if nota == melhor_nota
            ], "aproximado"
        return [], "nao_encontrado"

    # ------------------------------------------------------------ quais pagamentos
    def filtrar_candidatos(self, campos, nomes):
        if campos["folha"]:
            candidatos = self.folha
        else:
            linhas = (
                np.concatenate([self.linhas_por_nome[nome] for nome in nomes])
                if nomes
                else np.array([], int)
            )
            candidatos = self.pagamentos.iloc[linhas]
        filtros = []
        if campos["data"] is not None:
            candidatos = candidatos[candidatos["data_dt"].dt.date == campos["data"]]
            filtros.append("data")
        elif campos["mes"] is not None:
            candidatos = candidatos[candidatos["data_dt"].dt.month == campos["mes"]]
            if campos.get("ano") is not None:
                candidatos = candidatos[candidatos["data_dt"].dt.year == campos["ano"]]
            filtros.append("mes")
        if campos["valor"] is not None:
            candidatos = candidatos[
                (candidatos["valor"] - campos["valor"]).abs() < TOLERANCIA_VALOR
            ]
            filtros.append("valor")
        elif campos["valor_aprox"] is not None:  # "uns R$ 8,2 mil"
            candidatos = candidatos[
                (candidatos["valor"] / 1000 - campos["valor_aprox"]).abs()
                <= TOLERANCIA_MIL
            ]
            filtros.append("valor_aprox")
        return candidatos, filtros

    # ------------------------------------------------------------ decisão
    def decidir(
        self,
        pedido,
        campos_anteriores: Campos | None = None,
        historico_llm=(),
        revisao_anterior: bool = False,
    ) -> Decisao:
        """Pedido -> decisão completa (ação, protocolo, justificativa e resposta rascunho).
        `campos_anteriores` e `historico_llm` são a memória da conversa; num pedido avulso ficam vazios."""
        nome_solicitante, area = self.identificar_solicitante(pedido)
        origem: Origem
        mensagens_llm: list
        if area is None:
            campos, origem, mensagens_llm = campos_vazios(), "regras", []
        else:
            campos, origem, mensagens_llm = self.entender(
                pedido, campos_anteriores, historico_llm
            )
        if campos["folha"]:
            nomes, como_achou = [], "folha"
        else:
            nomes, como_achou = self.achar_fornecedores(campos["fornecedor_txt"])
        decisao: Decisao = {
            "id_pedido": pedido["id_pedido"],
            "canal": pedido["canal"],
            "solicitante": nome_solicitante,
            "area": area,
            "fornecedor_txt": campos["fornecedor_txt"],
            "match_fornecedor": como_achou,
            "extracao": origem,
            "info": campos,
            "protocolo": "",
            "arquivo": "",
            "pagamento": None,
            "n_candidatos": 0,
            "revisar": origem == "llm",
            "mensagens_llm": mensagens_llm,
        }

        if area is None:
            decisao.update(
                {
                    "acao": "escalar",
                    "motivo": "solicitante_desconhecido",
                    "justificativa": "Solicitante fora do cadastro; não dá para checar permissão.",
                }
            )
        elif campos.get("data_invalida") or campos.get("valor_invalido"):
            falta = (
                "data ou valor"
                if campos.get("data_invalida") and campos.get("valor_invalido")
                else ("data" if campos.get("data_invalida") else "valor")
            )
            decisao.update(
                {
                    "acao": "pedir_informacao",
                    "motivo": "campo_invalido",
                    "falta": falta,
                    "justificativa": f"Campo inválido; confirmar {falta} antes de buscar.",
                }
            )
        elif not campos["folha"] and como_achou == "sem_nome":
            decisao.update(
                {
                    "acao": "pedir_informacao",
                    "motivo": "sem_identificacao",
                    "falta": "fornecedor, data e valor",
                    "justificativa": "Pedido não identifica fornecedor nem pagamento (regra 6).",
                }
            )
        elif not campos["folha"] and not nomes:
            decisao.update(
                {
                    "acao": "escalar",
                    "motivo": "sem_comprovante",
                    "justificativa": f"Fornecedor '{campos['fornecedor_txt']}' sem nenhum comprovante "
                    "na base (regra 5).",
                }
            )
        else:
            decisao.update(
                self.decidir_entre_candidatos(campos, nomes, area, como_achou)
            )
        decisao["revisar"] = bool(
            decisao["revisar"] or origem == "llm" or revisao_anterior
        )
        return self.finalizar_decisao(decisao)

    def finalizar_decisao(self, decisao: Decisao) -> Decisao:
        """Gera o rascunho, roda a trava e distingue previsão de liberação automática."""
        decisao["resposta_rascunho"] = rascunho(decisao)
        bloqueio = trava_final(decisao, self.cc_area)
        if bloqueio:  # nunca deveria acontecer; se acontecer, uma pessoa decide
            decisao.update(
                {
                    "acao": "escalar",
                    "motivo": "trava_seguranca",
                    "revisar": True,
                    "justificativa": f"Envio bloqueado pela trava de segurança: {bloqueio}.",
                }
            )
            decisao["resposta_rascunho"] = rascunho(decisao)
        decisao["envio_automatico_permitido"] = bool(
            decisao["acao"] == "enviar" and not decisao["revisar"]
        )
        return decisao

    def decidir_entre_candidatos(
        self, campos: Campos, nomes, area, como_achou
    ) -> Decisao:
        candidatos, filtros = self.filtrar_candidatos(campos, nomes)
        protocolos = sorted(candidatos["protocolo"].unique())
        resultado: Decisao = {"n_candidatos": len(protocolos), "filtros": filtros}
        if not protocolos:
            return {
                **resultado,
                "acao": "escalar",
                "motivo": "sem_comprovante",
                "justificativa": "Nenhum comprovante corresponde ao fornecedor, data e valor citados (regra 5).",
            }
        if len(protocolos) > 1:
            tem_valor = "valor" in filtros or "valor_aprox" in filtros
            tem_data = "data" in filtros
            falta = (
                "data ou valor"
                if not (tem_valor or tem_data)
                else ("valor" if tem_data else "data")
            )
            criterio = ", ".join(filtros) if filtros else "só o fornecedor"
            return {
                **resultado,
                "acao": "pedir_informacao",
                "motivo": "varios_pagamentos",
                "falta": falta,
                "protocolo": " | ".join(protocolos) if filtros else "",
                "candidatos": candidatos.sort_values("data_dt"),
                "justificativa": f"{len(protocolos)} pagamentos possíveis ({criterio}); "
                f"perguntar {falta} (regras 3 e 6).",
            }

        pagamento = candidatos.iloc[0]
        resultado.update(
            {
                "protocolo": pagamento["protocolo"],
                "arquivo": pagamento["arquivo"],
                "pagamento": pagamento,
                "revisar": bool(
                    como_achou == "aproximado"
                    or pagamento["data_incerta"]
                    or pagamento["valor_suspeito"]
                    or pagamento.get("valor_ausente", False)
                    or pagamento.get("data_corrigida", False)
                    or pagamento.get("cc_origem", "comprovante") != "comprovante"
                ),
            }
        )
        return {**resultado, **self.decidir_permissao(pagamento, area, como_achou)}

    def decidir_permissao(self, pagamento, area, como_achou) -> Decisao:
        """Aplica o controle de acesso a um pagamento já identificado."""
        resultado: Decisao = {}
        cc = pagamento["cc_resolvido"]
        origem_cc = pagamento.get(
            "cc_origem",
            "comprovante" if pagamento.get("cc_norm") == cc else "desconhecido",
        )
        if origem_cc in ("frequencia", "cadastro_aproximado", "desconhecido"):
            return {
                "acao": "escalar",
                "motivo": "cc_sem_evidencia",
                "revisar": True,
                "justificativa": "Centro de custo sem evidência suficiente para autorizar o envio.",
            }
        dono = self.cc_area.get(cc)
        if cc == CC_FOLHA:
            if area in AREAS_FOLHA:
                return {
                    **resultado,
                    "acao": "enviar",
                    "motivo": "folha_autorizada",
                    "justificativa": f"Folha ({cc}); solicitante de {area}, área autorizada (regra 1).",
                }
            return {
                **resultado,
                "acao": "escalar",
                "motivo": "folha_sem_permissao",
                "justificativa": f"Folha ({cc}); solicitante de {area} não é de RH ou Finanças (regra 1).",
            }
        if dono != area:
            return {
                **resultado,
                "acao": "escalar",
                "motivo": "area_sem_permissao",
                "justificativa": f"Solicitante de {area}; o centro de custo {cc} pertence a {dono} (regra 2).",
            }
        segunda_via = (
            " Havia 2ª via; usada a mais recente (regra 3)."
            if pagamento["via"] == 2
            else ""
        )
        aproximado = (
            " Nome com erro de digitação reconhecido."
            if como_achou == "aproximado"
            else ""
        )
        return {
            **resultado,
            "acao": "enviar",
            "motivo": "unico_area_dona",
            "justificativa": f"Pagamento único; solicitante é da área dona de {cc} ({dono}).{segunda_via}{aproximado}",
        }

    def processar(self, pedidos) -> list[Decisao]:
        return [self.decidir(pedido) for _, pedido in pedidos.iterrows()]
