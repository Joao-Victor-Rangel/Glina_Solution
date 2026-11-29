"""Experimento v2 do Digital Twin: tarifa fiel ao contrato e estudo multiobjetivo.

Dados 100% sintéticos. Comando único, a partir de ``economics/``::

    .venv\\Scripts\\python -m glina_econ.twin.v2 --config twin/config_v2.json --out twin/out/v2

Cenários: A (primário), B (tarifa fixa na regra do contrato), C histórico (regra R09 a 12%,
não executável), D (tarifa da grade 0-200 bps que maximiza Pi na calibração) e E (Pareto e
epsilon-restrição sobre (Pi + V, U, Q) com cenários hipotéticos de aquisição e retenção).
A seleção e os limiares de piloto usam calibração. Os resultados de desempenho usam avaliação.
Todas as políticas de uma semente compartilham a mesma entrada (números aleatórios comuns).
"""

import argparse
import csv
import json
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from statistics import mean
from time import perf_counter

from . import tarifa_contrato
from .config import Config
from .multiobjetivo import (CenarioValor, anuidade, epsilon_restricao, ic_t, nao_dominados,
                            razao_bootstrap, valor_incremental)
from .simulacao import gerar_entrada, marcar_migracoes, simular

DADOS = "100% sintéticos"
COMANDO = ("cd economics && .venv\\Scripts\\python -m glina_econ.twin.v2 "
           "--config twin/config_v2.json --out twin/out/v2")
PARAMETROS_MODELO = {f for f in Config.__dataclass_fields__} - {
    "grade_tarifas", "sementes_calibracao", "sementes_avaliacao", "sensibilidade", "estresse",
    "tarifa_fixa"}
PARAMETROS_SENSIBILIDADE = ("spread_compra", "spread_venda", "penalidade", "custo_primario_brl",
                            "custo_p2p_brl", "elasticidade", "volatilidade", "taxa_chegada",
                            "chegada_venda", "peso_vendedor")
METRICAS_NUCLEO = (
    "margem_liquida_brl", "receita_primaria_brl", "receita_tarifa_brl", "custos_variaveis_brl",
    "utilidade_usuarios_brl", "volume_p2p_eur", "volume_p2p_brl", "negocios_p2p",
    "volume_primario_eur", "novos_clientes", "novos_atendidos", "novos_p2p", "novos_primario",
    "novos_saidas", "base_p2p", "migracoes", "margem_primaria_deslocada_brl",
    "taxa_preenchimento", "taxa_preenchimento_p2p", "espera_media_periodos",
    "spread_efetivo_fracao", "beneficio_medio_p2p_brl", "tarifa_efetiva_max_fracao",
    "pares_bloqueados_contrato", "hhi_volume", "saidas",
)
VOLUMES = {"eur": "volume_p2p_eur", "brl": "volume_p2p_brl", "negocios": "negocios_p2p"}


# ------------------------------------------------------------------ configuração


@dataclass(frozen=True)
class ConfigV2:
    modelo: dict
    grade_bps: tuple[int, ...]
    tarifa_b_bps: int
    tarifa_c_historica_fracao: float
    sementes_calibracao: tuple[int, ...]
    sementes_avaliacao: tuple[int, ...]
    cenarios_valor: tuple[CenarioValor, ...]
    q_min_eur: tuple[float, ...]
    tolerancia_margem: tuple[float, ...]
    contrafactual_alfa: tuple[float, ...] = (1.0,)
    retencoes_breakeven: tuple[float, ...] = (0.5, 0.7, 0.85)
    desconto_breakeven: float = 0.02
    horizonte_breakeven: int = 12
    sensibilidade: dict = field(default_factory=dict)
    sensibilidade_grade_bps: tuple[int, ...] = (0, 100, 200)
    sensibilidade_n_calibracao: int = 8
    sensibilidade_n_avaliacao: int = 16
    bootstrap_reamostras: int = 2000
    bootstrap_semente: int = 7
    versao: str = "v2"
    descricao: str = ""

    def __post_init__(self):
        if set(self.modelo) - PARAMETROS_MODELO:
            raise ValueError(f"parâmetros de modelo desconhecidos: {set(self.modelo) - PARAMETROS_MODELO}")
        for nome in ("grade_bps", "sensibilidade_grade_bps"):
            valores = tuple(getattr(self, nome))
            if not valores or len(set(valores)) != len(valores):
                raise ValueError(f"{nome} deve ser não vazio e sem repetição")
            for b in valores:
                tarifa_contrato.validar_bps(b)  # FeeTooHigh acima de 200 bps
            object.__setattr__(self, nome, tuple(sorted(valores)))
        tarifa_contrato.validar_bps(self.tarifa_b_bps)
        if self.tarifa_b_bps not in self.grade_bps:
            raise ValueError("tarifa_b_bps deve pertencer à grade")
        cal, ava = tuple(self.sementes_calibracao), tuple(self.sementes_avaliacao)
        if len(set(cal)) != len(cal) or len(set(ava)) != len(ava) or set(cal) & set(ava):
            raise ValueError("sementes de calibração e avaliação devem ser distintas e disjuntas")
        if len(ava) < 2:
            raise ValueError("são necessárias ao menos 2 sementes de avaliação")
        object.__setattr__(self, "sementes_calibracao", cal)
        object.__setattr__(self, "sementes_avaliacao", ava)
        cenarios = tuple(c if isinstance(c, CenarioValor) else CenarioValor(**c)
                         for c in self.cenarios_valor)
        if len({c.nome for c in cenarios}) != len(cenarios):
            raise ValueError("nomes de cenários de valor repetidos")
        object.__setattr__(self, "cenarios_valor", cenarios)
        for nome in ("q_min_eur", "tolerancia_margem", "contrafactual_alfa", "retencoes_breakeven"):
            object.__setattr__(self, nome, tuple(getattr(self, nome)))
        if any(not 0 <= a <= 1 for a in self.contrafactual_alfa + self.tolerancia_margem):
            raise ValueError("alfa e tolerâncias devem estar em [0, 1]")
        if 1.0 not in self.contrafactual_alfa:
            raise ValueError("contrafactual_alfa deve incluir 1.0 (contrafactual central)")
        if not self.cenarios_valor or not self.q_min_eur or not self.tolerancia_margem:
            raise ValueError("cenários de valor, q_min_eur e tolerancia_margem são obrigatórios")
        variacoes = {}
        for nome, valores in self.sensibilidade.items():
            if nome not in PARAMETROS_SENSIBILIDADE:
                raise ValueError(f"parâmetro de sensibilidade desconhecido: {nome}")
            variacoes[nome] = tuple(valores)
        object.__setattr__(self, "sensibilidade", variacoes)
        self.config_motor()  # valida o modelo

    def config_motor(self, **mudancas) -> Config:
        return Config(**{**self.modelo, **mudancas}, sementes_calibracao=self.sementes_calibracao,
                      sementes_avaliacao=self.sementes_avaliacao)


def carregar(caminho: Path) -> ConfigV2:
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    dados.pop("_comentario", None)
    return ConfigV2(**dados)


# ------------------------------------------------------------------ simulação


def politicas_centrais(cfg: ConfigV2, avaliacao: bool):
    """(id, regra, tarifa) por política. A grade usa a regra do contrato."""
    pols = [("A", "primario", None)]
    pols += [(f"T{b:03d}", "contrato", b) for b in cfg.grade_bps]
    if avaliacao:
        pols += [("C_hist", "r09", cfg.tarifa_c_historica_fracao),
                 ("B_r09", "r09", cfg.tarifa_b_bps / tarifa_contrato.BPS)]
    return pols


def _linha(politica, regra, tarifa, semente, conjunto, resultado):
    m = resultado.metricas
    pernas_p2p = sum(e.canal == "p2p" for e in resultado.execucoes.values())
    if regra in ("contrato", "primario"):
        executavel = True
    else:  # regra R09: executável só se a fração cabe em bps inteiros <= 200
        try:
            tarifa_contrato.bps_de_fracao(tarifa)
            executavel = None  # cabe no teto, mas a base e o arredondamento diferem do contrato
        except tarifa_contrato.FeeTooHigh:
            executavel = False
    linha = {
        "dados": DADOS, "conjunto": conjunto, "politica": politica, "regra_tarifa": regra,
        "tarifa_bps": tarifa if regra == "contrato" else (
            None if tarifa is None else round(tarifa * tarifa_contrato.BPS, 6)),
        "executavel_no_contrato": executavel, "semente": semente,
    }
    for nome in METRICAS_NUCLEO:
        linha[nome] = m.get(nome)
    linha["novos_atendidos"] = m["novos_p2p"] + m["novos_primario"]
    linha["base_p2p"] = pernas_p2p - m["novos_p2p"]
    if linha["negocios_p2p"] is None:
        linha["negocios_p2p"] = pernas_p2p // 2
    if linha["volume_p2p_brl"] is None:  # regra R09: o vendedor recebe o principal
        linha["volume_p2p_brl"] = sum(
            e.valor for id_, e in resultado.execucoes.items()
            if e.canal == "p2p" and id_.startswith("2-")) / 100  # fluxo 2 = vendas de base
    return linha


def rodar_semente(tarefa):
    """Uma semente, todas as políticas, mesma entrada. Função de topo (multiprocessamento)."""
    config, semente, conjunto, politicas = tarefa
    entrada = gerar_entrada(config, semente)
    base = simular(config, entrada)
    linhas = []
    for politica, regra, tarifa in politicas:
        if regra == "primario":
            resultado = base
        elif regra == "contrato":
            resultado = simular(config, entrada, tarifa_bps=tarifa)
        else:
            resultado = simular(config, entrada, tarifa)
        if regra != "primario":
            marcar_migracoes(base, resultado)
        linhas.append(_linha(politica, regra, tarifa, semente, conjunto, resultado))
    return linhas


def rodar(tarefas, processos=None):
    tarefas = list(tarefas)
    if processos == 1 or len(tarefas) < 2:
        return [linha for t in tarefas for linha in rodar_semente(t)]
    processos = processos or min(len(tarefas), 8, max(1, (os.cpu_count() or 2) - 2))
    # Cada processo filho importa numpy/scipy; sem isto o OpenBLAS abre um pool de threads por
    # processo e pode esgotar a memória. Um thread por processo não muda nenhum resultado.
    for variavel in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(variavel, "1")
    # "spawn" em todo sistema: no Linux o padrão "fork" copia um processo que já tem threads do
    # OpenBLAS ativas (numpy importado), o que pode travar os filhos. O Windows já usa "spawn".
    contexto = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=processos, mp_context=contexto) as pool:
        return [linha for linhas in pool.map(rodar_semente, tarefas) for linha in linhas]


# ------------------------------------------------------------------ agregação


def _por_politica(linhas, conjunto):
    tabela = {}
    for linha in linhas:
        if linha["conjunto"] == conjunto:
            tabela.setdefault(linha["politica"], {})[linha["semente"]] = linha
    return tabela


def _serie(tabela, politica, metrica, sementes):
    return [float(tabela[politica][s][metrica] or 0) for s in sementes]


def medias(tabela, sementes):
    return {pol: {m: mean(float(por_semente[s][m] or 0) for s in sementes) for m in METRICAS_NUCLEO}
            for pol, por_semente in tabela.items()}


def pi_mais_v(linha, cenario):
    return linha["margem_liquida_brl"] + valor_incremental(
        linha["novos_atendidos"], linha["base_p2p"], cenario)


def selecionar_d(medias_cal, cfg):
    """D: maior margem média de calibração na grade 0-200 bps (empate: menor tarifa)."""
    grade = {f"T{b:03d}": medias_cal[f"T{b:03d}"] for b in cfg.grade_bps}
    return epsilon_restricao(grade, lambda p: round(p["margem_liquida_brl"], 6), [],
                             desempate=lambda k: int(k[1:]))


def _pontos(medias_):
    return {k: v for k, v in medias_.items() if k == "A" or k.startswith("T")}


def _bps(pol):
    return int(pol[1:]) if pol.startswith("T") else None


def resumo(tabela, sementes, politicas, base="A"):
    """Nível e diferença pareada contra ``base`` com IC t de 95%."""
    for pol in politicas:
        for metrica in METRICAS_NUCLEO:
            serie = _serie(tabela, pol, metrica, sementes)
            ref = _serie(tabela, base, metrica, sementes)
            m, s, i, u = ic_t(serie)
            dm, ds, di, du = ic_t([a - b for a, b in zip(serie, ref, strict=True)])
            yield dict(dados=DADOS, politica=pol, metrica=metrica, n=len(sementes), media=m,
                       desvio=s, ic95_inf=i, ic95_sup=u, dif_vs_A_media=dm, dif_vs_A_desvio=ds,
                       dif_vs_A_ic95_inf=di, dif_vs_A_ic95_sup=du)


def breakeven(tabela, sementes, pol, cfg, alfa=1.0):
    """Valor incremental por cliente que zera a perda de margem frente a A.

    Perda por semente ``L = Pi_A - Pi_alfa``, com ``Pi_alfa = Pi + (1 - alfa) * margem_deslocada``
    (alfa = fração da margem primária deslocada que de fato seria da instituição sem P2P).
    Razão de médias ``mean(L) / mean(N)``, com N = novos admitidos ou novos atendidos.
    """
    pi_a = _serie(tabela, "A", "margem_liquida_brl", sementes)
    pi = _serie(tabela, pol, "margem_liquida_brl", sementes)
    desloc = _serie(tabela, pol, "margem_primaria_deslocada_brl", sementes)
    perda = [a - (p + (1 - alfa) * d) for a, p, d in zip(pi_a, pi, desloc, strict=True)]
    saida = {"perda_media_brl": mean(perda)}
    for nome, metrica in (("admitido", "novos_clientes"), ("atendido", "novos_atendidos")):
        n = _serie(tabela, pol, metrica, sementes)
        r, i, u = razao_bootstrap(perda, n, cfg.bootstrap_reamostras, cfg.bootstrap_semente)
        saida.update({f"n_{nome}_media": mean(n), f"be_por_{nome}_brl": r,
                      f"be_por_{nome}_ic95_inf": i, f"be_por_{nome}_ic95_sup": u})
    return saida


# ------------------------------------------------------------------ experimento


def _gravar_csv(caminho, linhas, campos=None):
    linhas = list(linhas)
    campos = campos or list(dict.fromkeys(k for linha in linhas for k in linha))
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(linhas)


def _r(x, casas=2):
    return None if x is None else round(x, casas)


def _piso_margem(pi_a, tolerancia):
    """Piso Π(A) − tolerância · |Π(A)|, calculado na amostra em questão."""
    if pi_a < 0:
        return pi_a - tolerancia * abs(pi_a)
    return (1 - tolerancia) * pi_a


def rotulo(pol, cfg, d):
    if pol == "A":
        return "A: só canal primário"
    if pol == "C_hist":
        return f"C histórico: R09 a {cfg.tarifa_c_historica_fracao:.0%} (não executável)"
    if pol == "B_r09":
        return f"B na regra R09 ({cfg.tarifa_b_bps} bps sobre o nocional de referência)"
    b = _bps(pol)
    marcas = [m for m, ok in (("B", b == cfg.tarifa_b_bps), ("D", pol == d)) if ok]
    return f"{b} bps ({b / 100:.2f}%) no contrato" + (f" = {'/'.join(marcas)}" if marcas else "")


def analisar(cfg: ConfigV2, linhas):
    """Calibração, D, Pareto, epsilon-restrição, break-even e contrafactual."""
    cal = _por_politica(linhas, "calibracao")
    ava = _por_politica(linhas, "avaliacao")
    s_cal, s_ava = cfg.sementes_calibracao, cfg.sementes_avaliacao
    med_cal, med_ava = medias(cal, s_cal), medias(ava, s_ava)
    d = selecionar_d(med_cal, cfg)
    pi_a_cal = med_cal["A"]["margem_liquida_brl"]
    pi_a_ava = med_ava["A"]["margem_liquida_brl"]
    saida = {"D": d, "pi_a_cal": pi_a_cal, "pi_a_ava": pi_a_ava}

    saida["calibracao"] = [
        dict(dados=DADOS, politica=pol, tarifa_bps=_bps(pol), n=len(s_cal),
             selecionada_D=pol == d, **{m: med_cal[pol][m] for m in (
                 "margem_liquida_brl", "utilidade_usuarios_brl", "volume_p2p_eur",
                 "novos_clientes", "novos_atendidos", "base_p2p")})
        for pol in med_cal]

    politicas_ava = ["A"] + [f"T{b:03d}" for b in cfg.grade_bps] + ["C_hist", "B_r09"]
    saida["resumo"] = list(resumo(ava, s_ava, politicas_ava))

    # Pareto por cenário de valor e definição de volume (seleção na calibração).
    pareto = []
    pontos_cal, pontos_ava = _pontos(med_cal), _pontos(med_ava)
    for cen in cfg.cenarios_valor:
        for vol, coluna in VOLUMES.items():
            obj_cal = {k: (pi_mais_v(p, cen), p["utilidade_usuarios_brl"], p[coluna])
                       for k, p in pontos_cal.items()}
            obj_ava = {k: (pi_mais_v(p, cen), p["utilidade_usuarios_brl"], p[coluna])
                       for k, p in pontos_ava.items()}
            nd_cal, nd_ava = nao_dominados(obj_cal), nao_dominados(obj_ava)
            for k in pontos_cal:
                pv_series = [pi_mais_v(ava[k][s], cen) - pi_mais_v(ava["A"][s], cen) for s in s_ava]
                m, _, i, u = ic_t(pv_series)
                pareto.append(dict(
                    dados=DADOS, cenario_valor=cen.nome, definicao_volume=vol, politica=k,
                    tarifa_bps=_bps(k), nao_dominado_calibracao=k in nd_cal,
                    nao_dominado_avaliacao=k in nd_ava,
                    pi_mais_v_cal=obj_cal[k][0], u_cal=obj_cal[k][1], q_cal=obj_cal[k][2],
                    pi_mais_v_ava=obj_ava[k][0], u_ava=obj_ava[k][1], q_ava=obj_ava[k][2],
                    dif_pi_mais_v_vs_A_ava=m, dif_pi_mais_v_ic95_inf=i, dif_pi_mais_v_ic95_sup=u))
    saida["pareto"] = pareto

    # E: epsilon-restrição. max U s.a. Q >= Q_min e Pi + V >= Pi_A - tol * |Pi_A|.
    eps, piloto = [], []
    grade_cal = {k: v for k, v in pontos_cal.items() if k != "A"}
    for cen in cfg.cenarios_valor:
        for q_min in cfg.q_min_eur:
            for tol in cfg.tolerancia_margem:
                pi_min = _piso_margem(pi_a_cal, tol)
                escolha = epsilon_restricao(
                    grade_cal, lambda p: p["utilidade_usuarios_brl"],
                    [lambda p, q=q_min: p["volume_p2p_eur"] >= q,
                     lambda p, c=cen, pm=pi_min: pi_mais_v(p, c) >= pm],
                    desempate=lambda k: int(k[1:]))
                linha = dict(dados=DADOS, cenario_valor=cen.nome, q_min_eur=q_min,
                             tolerancia_margem=tol, pi_min_cal_brl=pi_min,
                             status="viavel" if escolha else "inviavel_na_grade",
                             politica=escolha, tarifa_bps=_bps(escolha) if escolha else None)
                if escolha:
                    p_ava = med_ava[escolha]
                    du = ic_t([ava[escolha][s]["utilidade_usuarios_brl"]
                               - ava["A"][s]["utilidade_usuarios_brl"] for s in s_ava])
                    dpv = ic_t([pi_mais_v(ava[escolha][s], cen) - ava["A"][s]["margem_liquida_brl"]
                                for s in s_ava])
                    q = ic_t(_serie(ava, escolha, "volume_p2p_eur", s_ava))
                    linha.update(
                        dif_u_vs_A_ava=du[0], dif_u_ic95_inf=du[2], dif_u_ic95_sup=du[3],
                        dif_pi_mais_v_vs_A_ava=dpv[0], dif_pi_mais_v_ic95_inf=dpv[2],
                        dif_pi_mais_v_ic95_sup=dpv[3], q_ava=q[0], q_ic95_inf=q[2], q_ic95_sup=q[3],
                        restricoes_valem_na_avaliacao=(
                            p_ava["volume_p2p_eur"] >= q_min
                            and pi_mais_v(p_ava, cen) >= _piso_margem(pi_a_ava, tol)))
                eps.append(linha)
    # Condições mínimas para um piloto, sem nenhum V assumido: menor valor presente por novo
    # atendido que faz algum ponto da grade com Q >= Q_min alcançar Pi_min (calibração).
    for q_min in cfg.q_min_eur:
        for tol in cfg.tolerancia_margem:
            pi_min = _piso_margem(pi_a_cal, tol)
            melhor = None
            for k, p in grade_cal.items():
                if p["volume_p2p_eur"] < q_min or p["novos_atendidos"] <= 0:
                    continue
                vp = max(0.0, pi_min - p["margem_liquida_brl"]) / p["novos_atendidos"]
                if melhor is None or vp < melhor[1]:
                    melhor = (k, vp)
            linha = dict(dados=DADOS, q_min_eur=q_min, tolerancia_margem=tol, pi_min_cal_brl=pi_min,
                         politica=melhor[0] if melhor else None,
                         tarifa_bps=_bps(melhor[0]) if melhor else None,
                         vp_minimo_por_novo_atendido_brl=melhor[1] if melhor else None)
            for rho in cfg.retencoes_breakeven:
                a = anuidade(rho, cfg.desconto_breakeven, cfg.horizonte_breakeven)
                linha[f"c_novo_minimo_rho_{rho}"] = melhor[1] / a if melhor and a else None
            piloto.append(linha)
    saida["epsilon"], saida["piloto"] = eps, piloto

    # Break-even e contrafactual por política (avaliação).
    be, contra = [], []
    for pol in politicas_ava[1:]:
        for alfa in cfg.contrafactual_alfa:
            r = breakeven(ava, s_ava, pol, cfg, alfa)
            pi_alfa = [ava[pol][s]["margem_liquida_brl"]
                       + (1 - alfa) * ava[pol][s]["margem_primaria_deslocada_brl"]
                       - ava["A"][s]["margem_liquida_brl"] for s in s_ava]
            m, _, i, u = ic_t(pi_alfa)
            linha = dict(dados=DADOS, politica=pol, tarifa_bps=_bps(pol), alfa=alfa, n=len(s_ava),
                         dif_margem_vs_A=m, dif_margem_ic95_inf=i, dif_margem_ic95_sup=u, **r)
            for rho in cfg.retencoes_breakeven:
                a = anuidade(rho, cfg.desconto_breakeven, cfg.horizonte_breakeven)
                be_at = r["be_por_atendido_brl"]
                linha[f"c_novo_equivalente_rho_{rho}"] = (
                    max(0.0, be_at) / a if be_at is not None and a else None)
            contra.append(linha)  # todas as alfas
            if alfa == 1.0:  # contrafactual central (A integral)
                be.append(linha)
    saida["breakeven"], saida["contrafactual"] = be, contra
    saida["medias_ava"], saida["medias_cal"] = med_ava, med_cal
    saida["tabela_ava"] = ava
    return saida


def sensibilidade(cfg: ConfigV2, d_central, processos=None):
    """Um parâmetro por vez. D_var é recalibrado em sementes próprias da variação."""
    s_cal = cfg.sementes_calibracao[:cfg.sensibilidade_n_calibracao]
    s_ava = cfg.sementes_avaliacao[:cfg.sensibilidade_n_avaliacao]
    grade = sorted(set(cfg.sensibilidade_grade_bps) | {_bps(d_central)})
    pols = [("A", "primario", None)] + [(f"T{b:03d}", "contrato", b) for b in grade]
    variacoes = [(p, v) for p, vs in cfg.sensibilidade.items() for v in vs]
    tarefas, chaves = [], []
    for parametro, valor in variacoes:
        motor = cfg.config_motor(**{parametro: valor})
        for conjunto, sementes in (("calibracao", s_cal), ("avaliacao", s_ava)):
            for s in sementes:
                tarefas.append((motor, s, conjunto, pols))
                chaves.append((parametro, valor))
    resultados = rodar(tarefas, processos) if tarefas else []
    por_variacao = {}
    i = 0
    for (parametro, valor), tarefa in zip(chaves, tarefas, strict=True):
        n = len(tarefa[3])
        por_variacao.setdefault((parametro, valor), []).extend(resultados[i:i + n])
        i += n
    saida = []
    for (parametro, valor), linhas in por_variacao.items():
        cal, ava = _por_politica(linhas, "calibracao"), _por_politica(linhas, "avaliacao")
        med_cal = medias(cal, s_cal)
        d_var = epsilon_restricao({k: v for k, v in med_cal.items() if k != "A"},
                                  lambda p: round(p["margem_liquida_brl"], 6), [],
                                  desempate=lambda k: int(k[1:]))
        for pol in [k for k, *_ in pols if k != "A"]:
            dpi = ic_t([ava[pol][s]["margem_liquida_brl"] - ava["A"][s]["margem_liquida_brl"]
                        for s in s_ava])
            du = ic_t([ava[pol][s]["utilidade_usuarios_brl"] - ava["A"][s]["utilidade_usuarios_brl"]
                       for s in s_ava])
            q = ic_t(_serie(ava, pol, "volume_p2p_eur", s_ava))
            r = breakeven(ava, s_ava, pol, cfg)
            linha = dict(dados=DADOS, parametro=parametro, valor=valor, politica=pol,
                         tarifa_bps=_bps(pol), d_central=pol == d_central, d_recalibrado=pol == d_var,
                         n_calibracao=len(s_cal), n_avaliacao=len(s_ava),
                         pi_A=mean(_serie(ava, "A", "margem_liquida_brl", s_ava)),
                         dif_margem=dpi[0], dif_margem_ic95_inf=dpi[2], dif_margem_ic95_sup=dpi[3],
                         dif_utilidade=du[0], dif_utilidade_ic95_inf=du[2],
                         dif_utilidade_ic95_sup=du[3], volume_p2p_eur=q[0],
                         novos_atendidos=mean(_serie(ava, pol, "novos_atendidos", s_ava)), **{
                             k: r[k] for k in ("be_por_atendido_brl", "be_por_atendido_ic95_inf",
                                               "be_por_atendido_ic95_sup", "be_por_admitido_brl")})
            for cen in cfg.cenarios_valor:
                linha[f"dif_pi_mais_v_{cen.nome}"] = mean(
                    pi_mais_v(ava[pol][s], cen) - ava["A"][s]["margem_liquida_brl"] for s in s_ava)
            saida.append(linha)
    return saida


def retencao(cfg, analise):
    """Sensibilidade analítica do break-even à retenção e ao desconto (sem nova simulação)."""
    for linha in analise["breakeven"]:
        if linha["politica"] not in (analise["D"], f"T{cfg.tarifa_b_bps:03d}"):
            continue
        for rho in (0.3, 0.5, 0.7, 0.85, 0.95):
            for desconto in (0.0, 0.02, 0.05):
                a = anuidade(rho, desconto, cfg.horizonte_breakeven)
                be = linha["be_por_atendido_brl"]
                yield dict(dados=DADOS, politica=linha["politica"], tarifa_bps=linha["tarifa_bps"],
                           retencao=rho, desconto_ciclo=desconto,
                           horizonte_ciclos=cfg.horizonte_breakeven, anuidade=a,
                           be_por_atendido_brl=be,
                           c_novo_minimo_brl=max(0.0, be) / a if be is not None else None,
                           c_novo_minimo_ic95_inf=(max(0.0, linha["be_por_atendido_ic95_inf"]) / a
                                                   if linha["be_por_atendido_ic95_inf"] is not None
                                                   else None),
                           c_novo_minimo_ic95_sup=(max(0.0, linha["be_por_atendido_ic95_sup"]) / a
                                                   if linha["be_por_atendido_ic95_sup"] is not None
                                                   else None))


def resumo_web(cfg, analise, sens):
    """JSON compacto para um seletor de cenários na web (não editado aqui)."""
    d = analise["D"]
    res = {(r["politica"], r["metrica"]): r for r in analise["resumo"]}
    be = {r["politica"]: r for r in analise["breakeven"]}
    chaves = ("margem_liquida_brl", "utilidade_usuarios_brl", "volume_p2p_eur", "novos_clientes",
              "novos_atendidos", "taxa_preenchimento", "espera_media_periodos",
              "receita_tarifa_brl", "receita_primaria_brl", "custos_variaveis_brl")

    def pol(p):
        item = {"id": p, "rotulo": rotulo(p, cfg, d), "tarifa_bps": _bps(p),
                "executavel_no_contrato": p not in ("C_hist", "B_r09"),
                "metricas": {k: {"media": _r(res[p, k]["media"]),
                                 "ic95": [_r(res[p, k]["ic95_inf"]), _r(res[p, k]["ic95_sup"])],
                                 "dif_vs_A": _r(res[p, k]["dif_vs_A_media"]),
                                 "dif_vs_A_ic95": [_r(res[p, k]["dif_vs_A_ic95_inf"]),
                                                   _r(res[p, k]["dif_vs_A_ic95_sup"])]}
                             for k in chaves}}
        if p in be:
            item["breakeven_por_atendido_brl"] = {
                "valor": _r(be[p]["be_por_atendido_brl"]),
                "ic95": [_r(be[p]["be_por_atendido_ic95_inf"]), _r(be[p]["be_por_atendido_ic95_sup"])]}
        if p == "C_hist":
            item["nota"] = ("Contrafactual histórico do R09. setFeeBps(1200) reverte com "
                            "FeeTooHigh (teto de 200 bps); não é política implantável.")
        if p == "B_r09":
            item["nota"] = "Regra de tarifa do R09 (base e arredondamento diferentes do contrato)."
        return item

    destaque = ["A", f"T{cfg.tarifa_b_bps:03d}", d, "C_hist", "B_r09"]
    return {
        "aviso": ("Dados 100% sintéticos. Nenhum número vem da Glina ou de clientes reais. "
                  "V (valor futuro de clientes) é hipotético."),
        "versao": cfg.versao, "comando": COMANDO,
        "n_calibracao": len(cfg.sementes_calibracao), "n_avaliacao": len(cfg.sementes_avaliacao),
        "teto_contrato_bps": tarifa_contrato.MAX_FEE_BPS, "D": d, "B": f"T{cfg.tarifa_b_bps:03d}",
        "politicas": [pol(p) for p in dict.fromkeys(destaque)],
        "grade": [{"id": f"T{b:03d}", "tarifa_bps": b,
                   **{k: _r(res[f"T{b:03d}", k]["dif_vs_A_media"]) for k in (
                       "margem_liquida_brl", "utilidade_usuarios_brl")},
                   "volume_p2p_eur": _r(res[f"T{b:03d}", "volume_p2p_eur"]["media"])}
                  for b in cfg.grade_bps],
        "cenarios_valor": [{**asdict(c), "pareto_eur_avaliacao": sorted(
            r["politica"] for r in analise["pareto"]
            if r["cenario_valor"] == c.nome and r["definicao_volume"] == "eur"
            and r["nao_dominado_avaliacao"])} for c in cfg.cenarios_valor],
        "epsilon": [{k: (_r(v) if k in ("dif_u_vs_A_ava", "dif_pi_mais_v_vs_A_ava") else v)
                     for k, v in r.items()
                     if k in ("cenario_valor", "q_min_eur", "tolerancia_margem", "status",
                              "politica", "tarifa_bps", "dif_u_vs_A_ava",
                              "dif_pi_mais_v_vs_A_ava", "restricoes_valem_na_avaliacao")}
                    for r in analise["epsilon"]],
        "condicoes_piloto": [{k: (_r(v) if isinstance(v, float) and k not in (
                                  "q_min_eur", "tolerancia_margem") else v) for k, v in r.items()
                              if k != "dados"} for r in analise["piloto"]],
        "sensibilidade_D_central": [
            {k: (v if k in ("parametro", "valor") else _r(v)) for k, v in r.items()
             if k in ("parametro", "valor", "dif_margem", "dif_margem_ic95_inf",
                      "dif_margem_ic95_sup", "dif_utilidade", "volume_p2p_eur")}
            for r in sens if r["d_central"]],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Digital Twin v2 com dados 100% sintéticos.")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--processos", type=int, default=None, help="1 = sem paralelismo")
    parser.add_argument("--sem-graficos", action="store_true")
    args = parser.parse_args(argv)
    inicio = perf_counter()
    try:
        cfg = carregar(args.config)
    except (OSError, ValueError, TypeError) as erro:
        parser.error(f"configuração inválida: {erro}")
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    motor = cfg.config_motor()
    tarefas = [(motor, s, "calibracao", politicas_centrais(cfg, False)) for s in cfg.sementes_calibracao]
    tarefas += [(motor, s, "avaliacao", politicas_centrais(cfg, True)) for s in cfg.sementes_avaliacao]
    linhas = rodar(tarefas, args.processos)
    print(f"Dados {DADOS}. Cenário central: {len(linhas)} trajetórias-política em "
          f"{perf_counter() - inicio:.1f} s.", flush=True)
    analise = analisar(cfg, linhas)
    sens = sensibilidade(cfg, analise["D"], args.processos)
    print(f"Sensibilidade: {len(sens)} linhas. D = {analise['D']}. "
          f"Tempo acumulado: {perf_counter() - inicio:.1f} s.", flush=True)

    config_resolvida = asdict(cfg)
    (out / "config.json").write_text(json.dumps(config_resolvida, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    _gravar_csv(out / "bruto.csv", linhas)
    _gravar_csv(out / "calibracao.csv", analise["calibracao"])
    _gravar_csv(out / "resumo.csv", analise["resumo"])
    _gravar_csv(out / "pareto.csv", analise["pareto"])
    _gravar_csv(out / "epsilon.csv", analise["epsilon"])
    _gravar_csv(out / "condicoes_piloto.csv", analise["piloto"])
    _gravar_csv(out / "breakeven.csv", analise["breakeven"])
    _gravar_csv(out / "contrafactual.csv", analise["contrafactual"])
    _gravar_csv(out / "sensibilidade.csv", sens)
    _gravar_csv(out / "retencao.csv", retencao(cfg, analise))
    web = resumo_web(cfg, analise, sens)
    (out / "web-summary.json").write_text(json.dumps(web, ensure_ascii=False, indent=1) + "\n",
                                          encoding="utf-8")
    if not args.sem_graficos:
        from .graficos import gerar_graficos
        gerar_graficos(cfg, analise, sens, out / "graficos")
    print(f"Dados {DADOS}. Resultados em {out}. Tempo total: {perf_counter() - inicio:.1f} s.")
    return analise


if __name__ == "__main__":
    main()
