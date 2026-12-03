"""Ponto de equilíbrio em clientes com LTV e CAC, sobre as saídas do Digital Twin v2.

Não simula nada: lê ``bruto.csv`` e ``sensibilidade.csv`` da v2 (mesmas sementes, mesmos
resultados) e aplica a formulação do plano de análise final, por ciclo e em BRL:

    Delta Pi_econ = R_P2P - C_P2P - M_perdida + N (LTV - CAC)

* ``R_P2P``: receita de tarifas (A não tem tarifa).
* ``C_P2P``: variação dos custos variáveis contra A, já líquida dos custos evitados no
  canal primário (negativa quando o P2P economiza custo).
* ``M_perdida``: queda da receita primária contra A. Os custos ficam só em ``C_P2P``, então
  não há dupla contagem. Com ``alfa < 1``, uma fração ``1 - alfa`` da margem primária deslocada
  não seria da instituição sem P2P e sai da perda.
* ``LTV = c * sum_{k=1..H} (rho / (1 + d))^k``: valor presente da contribuição futura a partir
  do ciclo 1. A margem do ciclo observado já está em ``R``, ``C`` e ``M``.
* ``N``: clientes incrementais. O twin produz ``N_at`` atendidos por ciclo sem custo de
  aquisição (vêm da elasticidade, não de aquisição paga). Na variante principal eles pagam
  ``CAC``, como qualquer cliente incremental, e o CAC incide por cliente atendido. As
  variantes ``organicos_sem_cac`` (os ``N_at`` do modelo não pagam CAC) e ``cac_por_admitido``
  (CAC sobre os ``N_adm`` admitidos, inclusive os que saem sem atendimento) vão nas mesmas
  tabelas.

``N_min = max(0, ceil(L / (LTV - CAC)))`` com ``L = M + C - R`` (o déficit) só existe se
``LTV > CAC``. Com ``LTV <= CAC`` e déficit positivo, mais clientes não fecham a conta.

Uso (a partir de ``economics/``)::

    python -m glina_econ.twin.viabilidade --config twin/config_viabilidade.json \
        --out twin/out/viabilidade
"""

import argparse
import csv
import json
import sys
from html import escape
from math import ceil
from pathlib import Path
from statistics import mean

from .graficos import NOTA, SERIES, TEXTO, TEXTO_2, Painel, _fmt, _lim, _svg, _ticks
from .multiobjetivo import anuidade, ic_t, nao_dominados

DADOS = "100% sintéticos"
INATINGIVEL = "inatingível"


def ler_bruto(caminho: Path):
    """Linhas da avaliação indexadas por (política, semente), com números convertidos."""
    tabela = {}
    with open(caminho, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["conjunto"] != "avaliacao":
                continue
            linha = dict(r)
            for k, v in r.items():
                if k in ("dados", "conjunto", "politica", "regra_tarifa", "executavel_no_contrato"):
                    continue
                linha[k] = float(v) if v not in ("", None) else None
            tabela[r["politica"], int(r["semente"])] = linha
    return tabela


def ltv(c_novo: float, retencao: float, desconto: float, horizonte: int) -> float:
    return c_novo * anuidade(retencao, desconto, horizonte)


def n_minimo(deficit: float, valor_ltv: float, cac: float):
    """Clientes incrementais para zerar o déficit; ``INATINGIVEL`` quando não há solução."""
    if deficit <= 0:
        return 0
    folga = valor_ltv - cac
    if folga <= 0:
        return INATINGIVEL
    return max(0, ceil(deficit / folga - 1e-9))


def decompor(tabela, politica: str, alfa: float = 1.0):
    """Componentes pareados por semente contra A. Devolve listas por semente e as médias."""
    sementes = sorted(s for p, s in tabela if p == politica)
    comp = {k: [] for k in ("R", "C", "M", "L", "dPi", "N_adm", "N_at", "N_p2p", "N_prim",
                            "N_saidas", "deslocada")}
    for s in sementes:
        a, p = tabela["A", s], tabela[politica, s]
        r = p["receita_tarifa_brl"] - a["receita_tarifa_brl"]
        c = p["custos_variaveis_brl"] - a["custos_variaveis_brl"]
        m = (a["receita_primaria_brl"] - p["receita_primaria_brl"]
             - (1 - alfa) * p["margem_primaria_deslocada_brl"])
        dpi = p["margem_liquida_brl"] - a["margem_liquida_brl"] + (1 - alfa) * p[
            "margem_primaria_deslocada_brl"]
        if abs((r - c - m) - dpi) > 1e-6:
            raise ValueError(f"identidade R - C - M = Delta Pi falhou em {politica}, semente {s}")
        comp["R"].append(r)
        comp["C"].append(c)
        comp["M"].append(m)
        comp["L"].append(-dpi)
        comp["dPi"].append(dpi)
        comp["N_adm"].append(p["novos_clientes"])
        comp["N_at"].append(p["novos_atendidos"])
        comp["N_p2p"].append(p["novos_p2p"])
        comp["N_prim"].append(p["novos_primario"])
        comp["N_saidas"].append(p["novos_saidas"])
        comp["deslocada"].append(p["margem_primaria_deslocada_brl"])
    return sementes, comp


def _ic(valores):
    m, _, inf, sup = ic_t(valores)
    return m, inf, sup


def margem_economica(comp, valor_ltv, cac, variante="principal"):
    """Delta Pi_econ por semente, com N = N_at observado na própria semente.

    ``principal``: N_at (LTV - CAC). ``organicos_sem_cac``: N_at LTV, porque o modelo atrai
    esses clientes sem aquisição paga. ``cac_por_admitido``: N_at LTV - N_adm CAC.
    """
    if variante == "principal":
        return [d + n * (valor_ltv - cac) for d, n in zip(comp["dPi"], comp["N_at"])]
    if variante == "organicos_sem_cac":
        return [d + n * valor_ltv for d, n in zip(comp["dPi"], comp["N_at"])]
    if variante == "cac_por_admitido":
        return [d + n * valor_ltv - a * cac
                for d, n, a in zip(comp["dPi"], comp["N_at"], comp["N_adm"])]
    raise ValueError(variante)


def clientes_alem(deficit, folga, n_at):
    """Clientes pagos (LTV - CAC cada) além dos N_at para zerar o déficit; 0 se já fecha."""
    if deficit <= 0:
        return 0
    if folga <= 0:
        return INATINGIVEL
    falta = deficit - n_at * folga
    return 0 if falta <= 0 else max(1, ceil(falta / folga - 1e-9))


def situacao(deficit, folga, n_at):
    """Decide pelo sinal de ``-D + N_at (LTV - CAC)``, e não pelo ``ceil`` de N_min."""
    if deficit <= 0:
        return "viável sem clientes incrementais"
    if folga <= 0:
        return "insustentável: LTV ≤ CAC, aquisição não fecha o déficit"
    alem = clientes_alem(deficit, folga, n_at)
    if alem == 0:
        return "sustentável com os clientes que o modelo já atrai"
    return f"exige {alem} clientes além dos que o modelo atrai"


def tabela_decomposicao(tabela, cfg):
    linhas = []
    for pol in cfg["politicas"]:
        for alfa in sorted({c["alfa"] for c in cfg["cenarios"]} | {1.0, 0.5}):
            _, comp = decompor(tabela, pol, alfa)
            linha = {"dados": DADOS, "politica": pol, "alfa": alfa, "n": len(comp["L"])}
            for chave, nome in (("R", "r_p2p"), ("C", "c_p2p"), ("M", "m_perdida"),
                                ("L", "deficit"), ("N_adm", "novos_admitidos"),
                                ("N_at", "novos_atendidos"), ("N_p2p", "novos_no_p2p"),
                                ("N_prim", "novos_no_primario"), ("N_saidas", "novos_saidas")):
                m, inf, sup = _ic(comp[chave])
                linha[f"{nome}"] = m
                linha[f"{nome}_ic95_inf"] = inf
                linha[f"{nome}_ic95_sup"] = sup
            linhas.append(linha)
    return linhas


def tabela_cenarios(tabela, cfg):
    h, d = cfg["horizonte_ciclos"], cfg["desconto_ciclo"]
    linhas = []
    for cen in cfg["cenarios"]:
        v = ltv(cen["c_novo"], cen["retencao"], d, h)
        for pol in cfg["politicas"]:
            _, comp = decompor(tabela, pol, cen["alfa"])
            l_m, l_inf, l_sup = _ic(comp["L"])
            n_at = mean(comp["N_at"])
            n_min = n_minimo(l_m, v, cen["cac"])
            econ, econ_inf, econ_sup = _ic(margem_economica(comp, v, cen["cac"]))
            org, org_inf, org_sup = _ic(margem_economica(comp, v, cen["cac"], "organicos_sem_cac"))
            adm, adm_inf, adm_sup = _ic(margem_economica(comp, v, cen["cac"], "cac_por_admitido"))
            n_adm = mean(comp["N_adm"])
            # Clientes pagos além dos orgânicos quando os orgânicos não pagam CAC.
            alem_org = clientes_alem(l_m - n_at * v, v - cen["cac"], 0.0)
            # Intervalo de N_min a partir do IC do déficit (N_min é monótono no déficit).
            n_inf, n_sup = n_minimo(l_inf, v, cen["cac"]), n_minimo(l_sup, v, cen["cac"])
            linhas.append({
                "dados": DADOS, "cenario": cen["nome"], "politica": pol,
                "c_novo_brl_por_ciclo": cen["c_novo"], "retencao": cen["retencao"],
                "desconto_ciclo": d, "horizonte_ciclos": h, "alfa": cen["alfa"],
                "ltv_brl": v, "cac_brl": cen["cac"], "ltv_menos_cac_brl": v - cen["cac"],
                "deficit_brl": l_m, "deficit_ic95_inf": l_inf, "deficit_ic95_sup": l_sup,
                "n_min": n_min, "n_min_ic95_inf": n_inf, "n_min_ic95_sup": n_sup,
                "novos_atendidos_modelo": n_at,
                "retidos_esperados_ciclo_seguinte": n_at * cen["retencao"],
                "dif_margem_economica_brl": econ, "dif_margem_economica_ic95_inf": econ_inf,
                "dif_margem_economica_ic95_sup": econ_sup,
                "situacao": situacao(l_m, v - cen["cac"], n_at),
                "clientes_alem_principal": clientes_alem(l_m, v - cen["cac"], n_at),
                "dif_margem_organicos_sem_cac_brl": org,
                "dif_margem_organicos_sem_cac_ic95_inf": org_inf,
                "dif_margem_organicos_sem_cac_ic95_sup": org_sup,
                "clientes_pagos_alem_organicos_sem_cac": alem_org,
                "novos_admitidos_modelo": n_adm,
                "dif_margem_cac_por_admitido_brl": adm,
                "dif_margem_cac_por_admitido_ic95_inf": adm_inf,
                "dif_margem_cac_por_admitido_ic95_sup": adm_sup,
            })
    return linhas


def tabela_grade(tabela, cfg):
    _, comp = decompor(tabela, cfg["politica_central"], 1.0)
    l_m = mean(comp["L"])
    n_at = mean(comp["N_at"])
    linhas = []
    for cac in cfg["grade_cac"]:
        for v in cfg["grade_ltv"]:
            n_min = n_minimo(l_m, v, cac)
            linhas.append({"dados": DADOS, "politica": cfg["politica_central"], "alfa": 1.0,
                           "ltv_brl": v, "cac_brl": cac, "deficit_brl": l_m, "n_min": n_min,
                           "novos_atendidos_modelo": n_at,
                           "situacao": situacao(l_m, v - cac, n_at)})
    return linhas


def ler_sensibilidade(caminho: Path, tarifa_bps: int):
    linhas = []
    with open(caminho, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if int(float(r["tarifa_bps"])) == tarifa_bps:
                linhas.append(r)
    return linhas


def tabela_tornado(tabela, sens, cfg):
    """Variação de Delta Pi_econ (cenário central, política central) um parâmetro por vez."""
    central = next(c for c in cfg["cenarios"] if c["nome"] == "central")
    h, d = cfg["horizonte_ciclos"], cfg["desconto_ciclo"]
    _, comp = decompor(tabela, cfg["politica_central"], central["alfa"])
    dpi, n_at = mean(comp["dPi"]), mean(comp["N_at"])
    base_params = {"c_novo": central["c_novo"], "retencao": central["retencao"],
                   "desconto_ciclo": d, "cac": central["cac"], "alfa": central["alfa"]}

    def econ(params, dpi_, n_at_):
        v = ltv(params["c_novo"], params["retencao"], params["desconto_ciclo"], h)
        return dpi_ + n_at_ * (v - params["cac"])

    base = econ(base_params, dpi, n_at)
    linhas = []
    for nome, valores in cfg["tornado_analitico"].items():
        res = []
        for valor in valores:
            p = dict(base_params, **{nome: valor})
            if nome == "alfa":
                _, c2 = decompor(tabela, cfg["politica_central"], valor)
                res.append(econ(p, mean(c2["dPi"]), mean(c2["N_at"])))
            else:
                res.append(econ(p, dpi, n_at))
        linhas.append({"dados": DADOS, "parametro": nome, "origem": "analítica (mesmas sementes)",
                       "valor_baixo": valores[0], "valor_alto": valores[1],
                       "econ_baixo": res[0], "econ_alto": res[1], "econ_base": base,
                       "amplitude": abs(res[1] - res[0])})
    por_param = {}
    for r in sens:
        por_param.setdefault(r["parametro"], []).append(r)
    for nome, rs in por_param.items():
        rs = sorted(rs, key=lambda r: float(r["valor"]))
        res = [econ(base_params, float(r["dif_margem"]), float(r["novos_atendidos"])) for r in rs]
        linhas.append({"dados": DADOS, "parametro": nome,
                       "origem": f"sensibilidade da v2 (n = {rs[0]['n_avaliacao']} sementes)",
                       "valor_baixo": float(rs[0]["valor"]), "valor_alto": float(rs[-1]["valor"]),
                       "econ_baixo": res[0], "econ_alto": res[-1], "econ_base": base,
                       "amplitude": max(res) - min(res)})
    return sorted(linhas, key=lambda r: -r["amplitude"])


def tabela_tarifa(tabela, cfg):
    """Conferência da tarifa efetiva simulada contra o teto do contrato, por política."""
    lim = cfg["limite_tarifa_efetiva"]
    por_pol = {}
    for (pol, _), r in tabela.items():
        por_pol.setdefault(pol, []).append(r)
    linhas = []
    for pol, rs in sorted(por_pol.items()):
        fr = [r["tarifa_efetiva_max_fracao"] for r in rs if r["tarifa_efetiva_max_fracao"] is not None]
        maximo = max(fr) if fr else None
        executavel = rs[0]["executavel_no_contrato"]
        regra = rs[0]["regra_tarifa"]
        if regra == "contrato":
            classe = "implementável" if maximo is None or maximo <= lim + 1e-12 else "VIOLA O TETO"
        elif regra == "primario":
            classe = "sem P2P"
        else:
            classe = "hipotético (regra R09, fora do contrato)"
        linhas.append({"dados": DADOS, "politica": pol, "regra_tarifa": regra,
                       "tarifa_bps": rs[0]["tarifa_bps"], "executavel_no_contrato": executavel,
                       "sementes": len(rs), "tarifa_efetiva_max": maximo,
                       "pares_bloqueados_contrato": sum(r["pares_bloqueados_contrato"] or 0 for r in rs),
                       "classe": classe})
    return linhas


def tabela_pareto(tabela, cfg):
    """Pareto (Pi + N_at (LTV - CAC), U, Q) no cenário central, só com políticas executáveis."""
    central = next(c for c in cfg["cenarios"] if c["nome"] == "central")
    v = ltv(central["c_novo"], central["retencao"], cfg["desconto_ciclo"], cfg["horizonte_ciclos"])
    pols = sorted({p for p, _ in tabela})
    medias = {}
    for pol in pols:
        rs = [r for (p, _), r in tabela.items() if p == pol]
        medias[pol] = {
            "pi": mean(r["margem_liquida_brl"] for r in rs),
            "n_at": mean(r["novos_atendidos"] for r in rs),
            "u": mean(r["utilidade_usuarios_brl"] for r in rs),
            "q": mean(r["volume_p2p_eur"] for r in rs),
            "regra": rs[0]["regra_tarifa"], "bps": rs[0]["tarifa_bps"],
        }
    compat = [p for p in pols if medias[p]["regra"] in ("contrato", "primario")]
    pontos = {p: (medias[p]["pi"] + medias[p]["n_at"] * (v - central["cac"]), medias[p]["u"],
                  medias[p]["q"]) for p in compat}
    nd = nao_dominados(pontos)
    pi_a = medias["A"]["pi"]
    linhas = []
    for p in pols:
        m = medias[p]
        obj = m["pi"] + m["n_at"] * (v - central["cac"])
        linhas.append({"dados": DADOS, "politica": p, "tarifa_bps": m["bps"], "regra": m["regra"],
                       "compativel_com_contrato": p in compat, "pi_brl": m["pi"],
                       "pi_mais_clientes_brl": obj, "dif_vs_A_brl": obj - pi_a,
                       "utilidade_brl": m["u"], "volume_p2p_eur": m["q"],
                       "nao_dominado": p in nd if p in compat else None})
    return linhas


# ------------------------------------------------------------------ gráficos


def grafico_equilibrio(cenarios, cfg):
    pol = cfg["politica_central"]
    linhas = [r for r in cenarios if r["politica"] == pol]
    n_at = linhas[0]["novos_atendidos_modelo"]
    alvo = [r["n_min"] for r in linhas if isinstance(r["n_min"], int)]
    xmax = max([n_at * 2, 120] + [n * 1.2 for n in alvo if n < 400])
    xs = [0, xmax]
    ys = [-r["deficit_brl"] + x * r["ltv_menos_cac_brl"] for r in linhas for x in xs]
    painel = Painel(110, 80, 640, 360, (0, xmax), _lim(ys + [0]),
                    f"Margem econômica incremental contra clientes incrementais ({pol[1:].lstrip('0')} bps)",
                    xrot="clientes incrementais por ciclo (N)", yrot="ΔΠ + N (LTV − CAC), BRL por ciclo")
    painel.zero()
    painel.partes.append(f'<text x="116" y="{painel.py(0) + 14:.1f}" font-size="11" '
                         f'fill="{TEXTO_2}">0 = margem de A</text>')
    x = painel.px(n_at)
    painel.partes.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="80" y2="440" stroke="{TEXTO_2}" '
                         f'stroke-dasharray="4 4" stroke-width="1"/>')
    painel.partes.append(f'<text x="{x + 4:.1f}" y="94" font-size="11" fill="{TEXTO_2}">'
                         f'atendidos no modelo: {_fmt(n_at)}</text>')
    for cor, r in zip(SERIES, linhas):
        y = [-r["deficit_brl"] + xx * r["ltv_menos_cac_brl"] for xx in xs]
        rot = f"{r['cenario']} (LTV {_fmt(r['ltv_brl'])}, CAC {_fmt(r['cac_brl'])})"
        painel.linha(xs, y, cor, [f"{rot}: N = {_fmt(xx)}" for xx in xs])
        painel.partes.append(f'<text x="{painel.px(xs[-1]) + 8:.1f}" y="{painel.py(y[-1]) + 4:.1f}" '
                             f'font-size="11" fill="{TEXTO}">{escape(rot)}</text>')
        if isinstance(r["n_min"], int) and r["n_min"] <= xmax:
            painel.ponto(r["n_min"], 0, cor, rotulo=f"N_min = {r['n_min']}",
                         dica=f"{r['cenario']}: N_min = {r['n_min']}")
    return _svg(1000, 520, "Ponto de equilíbrio em clientes incrementais",
                "Dados 100% sintéticos. Déficit médio nas 64 sementes de avaliação da v2; LTV e CAC são hipóteses.",
                [painel])


def grafico_grade(grade, cfg):
    n_at = grade[0]["novos_atendidos_modelo"]
    teto = 400
    painel = Painel(110, 80, 640, 360, (0, max(cfg["grade_ltv"])), (0, teto),
                    "Clientes incrementais necessários por ciclo, por LTV e CAC",
                    xrot="LTV por cliente (BRL, valor presente)", yrot="N_min (cortado em 400)")
    y = painel.py(n_at)
    painel.partes.append(f'<line x1="110" x2="750" y1="{y:.1f}" y2="{y:.1f}" stroke="{TEXTO_2}" '
                         f'stroke-dasharray="4 4" stroke-width="1"/>')
    painel.partes.append(f'<text x="748" y="{y - 5:.1f}" font-size="11" text-anchor="end" '
                         f'fill="{TEXTO_2}">atendidos no modelo: {_fmt(n_at)}</text>')
    cores = SERIES + ("#7a5af5", "#9a9893")
    for i, cac in enumerate(cfg["grade_cac"]):
        pts = [(r["ltv_brl"], r["n_min"]) for r in grade if r["cac_brl"] == cac
               and isinstance(r["n_min"], int) and r["n_min"] <= teto]
        if not pts:
            continue
        xs, ys = zip(*pts)
        cor = cores[i % len(cores)]
        painel.linha(list(xs), list(ys), cor,
                     [f"CAC {cac}, LTV {_fmt(a)}: N_min {b}" for a, b in pts])
        painel.partes.append(f'<text x="{painel.px(xs[0]):.1f}" y="{painel.py(ys[0]) - 9 - 13 * (i % 3):.1f}" '
                             f'font-size="11" text-anchor="middle" fill="{cor}" '
                             f'font-weight="600">CAC {cac}</text>')
    return _svg(1000, 520, "Sensibilidade do ponto de equilíbrio a LTV e CAC",
                "Dados 100% sintéticos. Política de 200 bps, alfa = 1. Sem ponto: LTV ≤ CAC (inatingível) ou N_min > 400.",
                [painel])


def _num(v):
    if v != 0 and abs(v) < 1:
        return f"{v:g}".replace(".", ",")
    return _fmt(v)


def grafico_tornado(tornado):
    n = len(tornado)
    base = tornado[0]["econ_base"]
    xs = [v for r in tornado for v in (r["econ_baixo"], r["econ_alto"])] + [base, 0]
    topo = 100
    painel = Painel(280, topo, 560, 26 * n, _lim(xs), (0, n),
                    "Influência de cada hipótese sobre a margem econômica (cenário central)")
    painel.partes = painel.partes[:1]
    for xv, rot, traco in ((0, "margem de A", ""), (base, "cenário central", ' stroke-dasharray="4 4"')):
        x = painel.px(xv)
        painel.partes.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{topo}" y2="{topo + 26 * n}" '
                             f'stroke="{TEXTO_2}" stroke-width="1"{traco}/>')
        painel.partes.append(f'<text x="{x:.1f}" y="{topo - 4}" font-size="11" text-anchor="middle" '
                             f'fill="{TEXTO_2}">{escape(rot)}</text>')
    for i, r in enumerate(tornado):
        y = n - i - 0.5
        painel.partes.append(f'<text x="270" y="{painel.py(y) + 4:.1f}" font-size="11" '
                             f'text-anchor="end" fill="{TEXTO}">{escape(r["parametro"])} '
                             f'({_num(r["valor_baixo"])} a {_num(r["valor_alto"])})</text>')
        painel.ponto(r["econ_baixo"], y, SERIES[0], inf=r["econ_baixo"], sup=r["econ_alto"],
                     horizontal=True, dica=f"{r['parametro']} = {r['valor_baixo']}: {_fmt(r['econ_baixo'])}")
        painel.ponto(r["econ_alto"], y, SERIES[1],
                     dica=f"{r['parametro']} = {r['valor_alto']}: {_fmt(r['econ_alto'])}")
    for t in _ticks(*painel.xlim):
        if painel.xlim[0] <= t <= painel.xlim[1]:
            painel.partes.append(f'<text x="{painel.px(t):.1f}" y="{topo + 26 * n + 16}" font-size="11" '
                                 f'text-anchor="middle" fill="{TEXTO_2}">{_fmt(t)}</text>')
    fim = topo + 26 * n
    legenda = [f'<rect x="280" y="{fim + 30}" width="12" height="12" rx="3" fill="{SERIES[0]}"/>'
               f'<text x="298" y="{fim + 40}" font-size="12" fill="{TEXTO}">valor baixo</text>',
               f'<rect x="400" y="{fim + 30}" width="12" height="12" rx="3" fill="{SERIES[1]}"/>'
               f'<text x="418" y="{fim + 40}" font-size="12" fill="{TEXTO}">valor alto</text>',
               f'<text x="520" y="{fim + 40}" font-size="11" fill="{TEXTO_2}">'
               f'eixo: ΔΠ + N_at (LTV − CAC) contra A, BRL por ciclo</text>']
    return _svg(1000, 26 * n + 190, "Sensibilidade da viabilidade (BRL por ciclo, 200 bps)",
                NOTA.replace("; faixas = IC 95% (t pareado)", ""), [painel], legenda)


# ------------------------------------------------------------------ saída


def _gravar(caminho: Path, linhas):
    campos = list(linhas[0].keys())
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, lineterminator="\n")
        w.writeheader()
        for r in linhas:
            w.writerow({k: _celula(v) for k, v in r.items()})


def _celula(v):
    if isinstance(v, (bool, int, str)) or v is None:
        return v
    return repr(float(v))


def executar(cfg_caminho: Path, out: Path, raiz: Path = Path(".")):
    cfg = json.loads(cfg_caminho.read_text(encoding="utf-8"))
    fonte = raiz / cfg["fonte_v2"]
    tabela = ler_bruto(fonte / "bruto.csv")
    bps = int(cfg["politica_central"][1:])
    sens = ler_sensibilidade(fonte / "sensibilidade.csv", bps)
    res = {
        "decomposicao.csv": tabela_decomposicao(tabela, cfg),
        "cenarios.csv": tabela_cenarios(tabela, cfg),
        "grade_ltv_cac.csv": tabela_grade(tabela, cfg),
        "tornado.csv": tabela_tornado(tabela, sens, cfg),
        "conformidade_tarifa.csv": tabela_tarifa(tabela, cfg),
        "pareto_cac.csv": tabela_pareto(tabela, cfg),
    }
    out.mkdir(parents=True, exist_ok=True)
    for nome, linhas in res.items():
        _gravar(out / nome, linhas)
    graf = out / "graficos"
    graf.mkdir(exist_ok=True)
    (graf / "equilibrio_clientes.svg").write_text(grafico_equilibrio(res["cenarios.csv"], cfg), encoding="utf-8")
    (graf / "grade_ltv_cac.svg").write_text(grafico_grade(res["grade_ltv_cac.csv"], cfg), encoding="utf-8")
    (graf / "tornado.svg").write_text(grafico_tornado(res["tornado.csv"]), encoding="utf-8")
    (out / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return res


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ponto de equilíbrio com LTV e CAC (dados sintéticos).")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res = executar(args.config, args.out)
    for r in res["cenarios.csv"]:
        print(f"{r['cenario']:12s} {r['politica']}  LTV {r['ltv_brl']:8.2f}  CAC {r['cac_brl']:6.2f}  "
              f"déficit {r['deficit_brl']:9.2f}  N_min {r['n_min']!s:>12}  "
              f"N_at {r['novos_atendidos_modelo']:6.2f}  {r['situacao']}")


if __name__ == "__main__":
    main()
