"""Valor incremental hipotético, estatística Monte Carlo e fronteira de Pareto (v2).

Definições por trajetória simulada (um "ciclo" = a janela de chegadas do twin):

* ``Pi``: margem líquida institucional do ciclo (receita primária + tarifas - custos variáveis).
  ``Delta Pi = Pi(política) - Pi(A)`` na mesma semente.
* ``U``: utilidade total dos usuários do motor R09 (BRL-equivalente).
* ``Q``: volume P2P (padrão: EUR transferidos uma vez; alternativas em BRL e em negócios).
* ``N``: novos clientes admitidos; ``N_at``: novos efetivamente atendidos (P2P ou primário).
* ``V``: valor presente **hipotético** de ciclos futuros, a partir do ciclo 1. O ciclo 0 já
  está em ``Pi``, então não há dupla contagem:

  ``V = N_at * c_novo * A(rho_novo) + n_base_p2p * c_base * [A(rho_base + Delta) - A(rho_base)]``

  com ``A(rho) = sum_{k=1..H} (rho / (1 + d))^k``. ``c_novo`` e ``c_base`` são contribuições
  líquidas por ciclo mantido, já sob a política avaliada; nenhum valor vem de dados reais.
"""

from dataclasses import dataclass
from math import sqrt
from statistics import mean, stdev

import numpy as np
from scipy.stats import t as student


@dataclass(frozen=True)
class CenarioValor:
    nome: str
    descricao: str
    valor_ciclo_novo: float = 0.0  # c_novo, BRL por ciclo mantido
    retencao_novo: float = 0.0  # rho_novo por ciclo
    desconto_ciclo: float = 0.0  # d por ciclo
    horizonte_ciclos: int = 0  # H
    valor_ciclo_base: float = 0.0  # c_base
    retencao_base: float = 0.0  # rho_base sem P2P
    retencao_base_extra: float = 0.0  # Delta em rho_base para quem usou P2P

    def __post_init__(self):
        for nome in ("retencao_novo", "retencao_base"):
            if not 0 <= getattr(self, nome) <= 1:
                raise ValueError(f"{nome} deve estar em [0, 1]")
        if not 0 <= self.retencao_base + self.retencao_base_extra <= 1:
            raise ValueError("retencao_base + retencao_base_extra deve estar em [0, 1]")
        if self.desconto_ciclo <= -1 or type(self.horizonte_ciclos) is not int or self.horizonte_ciclos < 0:
            raise ValueError("desconto_ciclo > -1 e horizonte_ciclos inteiro >= 0")
        if min(self.valor_ciclo_novo, self.valor_ciclo_base) < 0:
            raise ValueError("valores por ciclo não podem ser negativos")


def anuidade(retencao: float, desconto: float, horizonte: int) -> float:
    """``sum_{k=1..H} (rho / (1 + d))^k``: ciclos futuros esperados e descontados por cliente."""
    r = retencao / (1 + desconto)
    return sum(r**k for k in range(1, horizonte + 1))


def valor_incremental(novos_atendidos: float, base_p2p: float, cenario: CenarioValor) -> float:
    h, d = cenario.horizonte_ciclos, cenario.desconto_ciclo
    aquisicao = novos_atendidos * cenario.valor_ciclo_novo * anuidade(cenario.retencao_novo, d, h)
    ganho = anuidade(cenario.retencao_base + cenario.retencao_base_extra, d, h) - anuidade(
        cenario.retencao_base, d, h)
    return aquisicao + base_p2p * cenario.valor_ciclo_base * ganho


# ------------------------------------------------------------------ estatística


def ic_t(valores, nivel=0.95):
    """(média, desvio, inf, sup) com t de Student; sem IC para n < 2."""
    valores = list(valores)
    n = len(valores)
    m = mean(valores)
    if n < 2:
        return m, None, None, None
    s = stdev(valores)
    semi = student.ppf(0.5 + nivel / 2, n - 1) * s / sqrt(n)
    return m, s, m - semi, m + semi


def razao_bootstrap(numeradores, denominadores, reamostras=2000, semente=7, nivel=0.95):
    """Razão de médias ``mean(num)/mean(den)`` com IC percentil reamostrando sementes.

    Devolve (razão, inf, sup); razão None se ``mean(den) == 0``. Descarta réplicas com
    denominador médio nulo. Sem réplicas utilizáveis, devolve a razão com IC indisponível.
    """
    if type(reamostras) is not int or reamostras < 1:
        raise ValueError("reamostras deve ser um inteiro positivo")
    num = np.asarray(numeradores, dtype=float)
    den = np.asarray(denominadores, dtype=float)
    if num.shape != den.shape or num.ndim != 1 or len(num) == 0:
        raise ValueError("numeradores e denominadores devem ser vetores do mesmo tamanho")
    if den.mean() == 0:
        return None, None, None
    razao = float(num.mean() / den.mean())
    if len(num) < 2:
        return razao, None, None
    rng = np.random.default_rng(semente)
    idx = rng.integers(0, len(num), size=(reamostras, len(num)))
    d = den[idx].mean(axis=1)
    ok = d != 0
    if not ok.any():
        return razao, None, None
    r = num[idx].mean(axis=1)[ok] / d[ok]
    cauda = (1 - nivel) / 2 * 100
    inf, sup = np.percentile(r, [cauda, 100 - cauda])
    return razao, float(inf), float(sup)


# ------------------------------------------------------------------ Pareto


def domina(a, b) -> bool:
    """``a`` domina ``b`` (todos os objetivos são maximizados)."""
    return all(x >= y for x, y in zip(a, b, strict=True)) and any(
        x > y for x, y in zip(a, b, strict=True))


def nao_dominados(pontos: dict) -> set:
    """Chaves dos pontos não dominados de ``{chave: (obj1, obj2, ...)}``."""
    return {k for k, p in pontos.items()
            if not any(domina(q, p) for j, q in pontos.items() if j != k)}


def epsilon_restricao(pontos: dict, objetivo, restricoes, desempate=None):
    """Maximiza ``objetivo(p)`` entre os pontos com todas as ``restricoes(p)`` verdadeiras.

    ``pontos``: ``{chave: métricas}``. Devolve a chave escolhida ou None (região inviável na
    grade). Empates são resolvidos por ``desempate(chave)`` (menor primeiro).
    """
    viaveis = [k for k, p in pontos.items() if all(r(p) for r in restricoes)]
    if not viaveis:
        return None
    return max(viaveis, key=lambda k: (objetivo(pontos[k]),
                                       -(desempate(k) if desempate else 0)))
