"""O agente: identifica o pagamento e aplica as 6 regras da política.

Fluxo de cada pedido:
    solicitante -> área (cadastro, nunca o que o texto diz)
    texto -> extração por regras (e, se as regras não acharem nada, LLM opcional)
    fornecedor -> pagamentos candidatos -> filtros de data/mês e valor
    0 candidatos -> escalar (regra 5) | vários -> pedir_informacao (regras 3 e 6)
    1 candidato -> folha? (regra 1) -> área dona do CC? (regra 2) -> enviar ou escalar
A resposta ao solicitante é montada em `resposta.py` (regra 4: conta mascarada).
"""
import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from .extracao import extrair
from .parametros import (AREAS_FOLHA, CC_FOLHA, CORTE_FUZZY, CORTE_PALAVRA, TOLERANCIA_MIL,
                         TOLERANCIA_VALOR)
from .resposta import rascunho
from .seguranca import trava_final
from .texto import norm_text, sem_sufixo



def palavra_a_palavra(a, b, corte=CORTE_PALAVRA):
    """Erro de digitação muda uma letra, não troca a palavra: 'Vaguarda' ~ 'Vanguarda' passa,
    'Oásis Comércio' x 'Cais Comércio' não passa (OASIS x CAIS = 67)."""
    ta, tb = a.split(), b.split()
    if len(ta) != len(tb):
        ta, tb = sem_sufixo(a).split(), sem_sufixo(b).split()
    return len(ta) == len(tb) and all(fuzz.ratio(x, y) >= corte for x, y in zip(ta, tb))


class Agente:
    def __init__(self, pagamentos, cadastro_path, llm=None, modo_llm="reserva"):
        """modo_llm: "reserva" = o LLM só lê o pedido quando as regras não acham nada (padrão);
        "sempre" = o LLM lê todos os pedidos no lugar das regras (usado para medir o LLM)."""
        if modo_llm not in ("reserva", "sempre"):
            raise ValueError("modo_llm deve ser 'reserva' ou 'sempre'")
        xl = pd.ExcelFile(cadastro_path)
        cc = xl.parse("centros_de_custo")
        sol = xl.parse("solicitantes")
        self.cc_area = dict(zip(cc["codigo"].str.strip().str.upper(), cc["area_dona"].str.strip()))
        self.sol_email = {str(r["email"]).lower(): (r["nome"], r["area"]) for _, r in sol.iterrows()}
        self.sol_slack = {str(r["id_slack"]): (r["nome"], r["area"]) for _, r in sol.iterrows()}
        self.llm = llm
        self.modo_llm = modo_llm

        p = pagamentos.copy().reset_index(drop=True)
        p["data_dt"] = pd.to_datetime(p["data"])
        self.pag = p
        self.por_nome = p.groupby("fav_norm").indices
        self.nomes = list(self.por_nome)
        self.nomes_base = {}
        for n in self.nomes:
            self.nomes_base.setdefault(sem_sufixo(n), []).append(n)
        self.folha = p[p["cc_resolvido"] == CC_FOLHA]

    # ------------------------------------------------------------ quem pediu
    def solicitante(self, pedido):
        if pedido["canal"] == "slack":
            s = self.sol_slack.get(str(pedido["slack"]))
        else:
            s = self.sol_email.get(str(pedido["email"]).lower())
        return s if s else (None, None)

    # ------------------------------------------------------------ qual fornecedor
    def fornecedores(self, nome_txt):
        """Devolve (lista de nomes normalizados da base, como achou)."""
        if not nome_txt:
            return [], "sem_nome"
        n = norm_text(nome_txt)
        if n in self.por_nome:
            return [n], "exato"
        if n in self.nomes_base:                                  # citou sem Ltda/ME/EPP/S.A.
            return self.nomes_base[n], "sem_sufixo"
        toks = set(n.split())
        contem = [x for x in self.nomes if toks <= set(x.split())]
        if contem and (len(toks) >= 2 or len(n) >= 5):            # apelido: "Café & Copa", "NuvemBR"
            return contem, "apelido"
        res = process.extract(n, self.nomes, scorer=fuzz.ratio, limit=5, score_cutoff=CORTE_FUZZY)
        res = [(x, s) for x, s, _ in res if palavra_a_palavra(n, x)]
        if res:                                                   # erro de digitação: "Vaguarda"
            top = res[0][1]
            return [x for x, s in res if s == top], "aproximado"
        return [], "nao_encontrado"

    # ------------------------------------------------------------ quais pagamentos
    def candidatos(self, info, nomes):
        if info["folha"]:
            c = self.folha
        else:
            idx = np.concatenate([self.por_nome[n] for n in nomes]) if nomes else np.array([], int)
            c = self.pag.iloc[idx]
        filtros = []
        if info["data"] is not None:
            c = c[c["data_dt"].dt.date == info["data"]]
            filtros.append("data")
        elif info["mes"] is not None:
            c = c[c["data_dt"].dt.month == info["mes"]]
            filtros.append("mes")
        if info["valor"] is not None:
            c = c[(c["valor"] - info["valor"]).abs() < TOLERANCIA_VALOR]
            filtros.append("valor")
        elif info["valor_aprox"] is not None:                     # "uns R$ 8,2 mil"
            c = c[(c["valor"] / 1000 - info["valor_aprox"]).abs() <= TOLERANCIA_MIL]
            filtros.append("valor_aprox")
        return c, filtros

    # ------------------------------------------------------------ decisão
    def decidir(self, pedido):
        nome_sol, area = self.solicitante(pedido)
        info = extrair(pedido["texto"], pedido["data_pedido"])
        origem = "regras"
        sempre = self.modo_llm == "sempre"
        if self.llm is not None and (sempre or (not info["folha"] and not info["fornecedor_txt"])):
            extra = self.llm.extrair(pedido["texto"], pedido["data_pedido"])
            if extra:
                if sempre:               # só o que o LLM leu, para medir o LLM sozinho
                    info = {k: (False if k == "folha" else None) for k in info}
                info.update({k: v for k, v in extra.items() if v not in (None, "")})
                origem = "llm"

        nomes, como = ([], "folha") if info["folha"] else self.fornecedores(info["fornecedor_txt"])
        out = {"id_pedido": pedido["id_pedido"], "canal": pedido["canal"], "solicitante": nome_sol,
               "area": area, "fornecedor_txt": info["fornecedor_txt"], "match_fornecedor": como,
               "extracao": origem, "info": info, "protocolo": "", "arquivo": "", "pagamento": None,
               "n_candidatos": 0, "revisar": origem == "llm"}

        if area is None:
            out.update(acao="escalar", motivo="solicitante_desconhecido",
                       justificativa="Solicitante fora do cadastro; não dá para checar permissão.")
        elif not info["folha"] and como == "sem_nome":
            out.update(acao="pedir_informacao", motivo="sem_identificacao", falta="fornecedor, data e valor",
                       justificativa="Pedido não identifica fornecedor nem pagamento (regra 6).")
        elif not info["folha"] and not nomes:
            out.update(acao="escalar", motivo="sem_comprovante",
                       justificativa=f"Fornecedor '{info['fornecedor_txt']}' sem nenhum comprovante na base (regra 5).")
        else:
            out.update(self._decidir_candidatos(info, nomes, area, como))
        out["revisar"] = bool(out["revisar"] or origem == "llm")
        out["resposta_rascunho"] = rascunho(out)
        bloqueio = trava_final(out, self.cc_area)
        if bloqueio:                     # nunca deveria acontecer; se acontecer, uma pessoa decide
            out.update(acao="escalar", motivo="trava_seguranca", revisar=True,
                       justificativa=f"Envio bloqueado pela trava de segurança: {bloqueio}.")
            out["resposta_rascunho"] = rascunho(out)
        return out

    def _decidir_candidatos(self, info, nomes, area, como):
        c, filtros = self.candidatos(info, nomes)
        protos = sorted(c["protocolo"].unique())
        r = {"n_candidatos": len(protos), "filtros": filtros}
        if not protos:
            return {**r, "acao": "escalar", "motivo": "sem_comprovante",
                    "justificativa": "Nenhum comprovante corresponde ao fornecedor, data e valor citados (regra 5)."}
        if len(protos) > 1:
            tem_valor = "valor" in filtros or "valor_aprox" in filtros
            tem_data = "data" in filtros
            falta = "data ou valor" if not (tem_valor or tem_data) else ("valor" if tem_data else "data")
            criterio = ", ".join(filtros) if filtros else "só o fornecedor"
            return {**r, "acao": "pedir_informacao", "motivo": "varios_pagamentos", "falta": falta,
                    "protocolo": " | ".join(protos) if filtros else "",
                    "candidatos": c.sort_values("data_dt"),
                    "justificativa": f"{len(protos)} pagamentos possíveis ({criterio}); perguntar {falta} (regras 3 e 6)."}

        pg = c.iloc[0]
        r.update(protocolo=pg["protocolo"], arquivo=pg["arquivo"], pagamento=pg,
                 revisar=bool(como == "aproximado" or pg["data_incerta"] or pg["valor_suspeito"]))
        cc = pg["cc_resolvido"]
        dono = self.cc_area.get(cc)
        if cc == CC_FOLHA:
            if area in AREAS_FOLHA:
                return {**r, "acao": "enviar", "motivo": "folha_autorizada",
                        "justificativa": f"Folha ({cc}); solicitante de {area}, área autorizada (regra 1)."}
            return {**r, "acao": "escalar", "motivo": "folha_sem_permissao",
                    "justificativa": f"Folha ({cc}); solicitante de {area} não é de RH ou Finanças (regra 1)."}
        if dono != area:
            return {**r, "acao": "escalar", "motivo": "area_sem_permissao",
                    "justificativa": f"Solicitante de {area}; o centro de custo {cc} pertence a {dono} (regra 2)."}
        extra = " Havia 2ª via; usada a mais recente (regra 3)." if pg["via"] == 2 else ""
        aprox = " Nome com erro de digitação reconhecido." if como == "aproximado" else ""
        return {**r, "acao": "enviar", "motivo": "unico_area_dona",
                "justificativa": f"Pagamento único; solicitante é da área dona de {cc} ({dono}).{extra}{aprox}"}

    def processar(self, pedidos):
        return [self.decidir(p) for _, p in pedidos.iterrows()]
