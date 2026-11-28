"""Casamento bipartido de ofertas por programacao linear (SPEC 6.3).

RESULTADO = SUGESTAO OFF-CHAIN. O contrato on-chain revalida guardas (carteira aprovada,
jurisdicao, carencia, teto de concentracao) e saldos no momento da liquidacao; esta
sugestao pode ser rejeitada la. Uma IA nao substitui o solver nem o contrato.

Modelo (precos por unidade em BRL)::

    variaveis   q_ij >= 0  para pares elegiveis e compativeis em preco
    objetivo    max sum_ij e_ij q_ij
                  e_ij = pi_i - rho_j - k        (objetivo "total", padrao)
                  e_ij = pi_i - f - rho_j        (objetivo "usuarios")
    demanda     sum_j q_ij <= D_i                             (por oferta de compra)
    oferta      sum_i q_ij <= S_j                             (por oferta de venda)
    saldo       sum_{j em carteira c} q_ij <= saldo_c         (por carteira vendedora)
    concentr.   H_c + sum_{i em carteira c} q_ij <= teto_c    (por carteira compradora)
    preco       q_ij = 0  se pi_i - f < rho_j                  (compatibilidade, em Decimal)

``pi_i`` e o preco maximo do comprador por unidade (ja incluindo a taxa), ``f`` a taxa por
unidade (transferencia a instituicao), ``k`` o custo marginal da instituicao por unidade e
``rho_j`` o preco minimo do vendedor. No objetivo "total" a taxa e transferencia e nao reduz
o excedente; no "usuarios" mede-se so o que sobra a comprador e vendedor. Os dois numeros
sao sempre reportados, recalculados a partir dos fluxos publicados.

Modos:

* ``"analitico"`` (LP continuo, ``linprog``/HiGHS): fluxos divisiveis; cada casamento traz
  pendencias se nao for liquidavel no MVP (preenchimento parcial, lote fora da unidade minima).
* ``"mvp"`` (programacao inteira, ``milp``): preenchimento integral (SPEC 4.3) -- cada oferta
  de venda vai inteira a um unico comprador ou fica fora; quantidades multiplas da unidade
  minima do token (0,01).

Preco sugerido por par: ``P_ij = rho_j + (pi_i - f - rho_j)/2``.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Callable, Iterable, Optional, Union

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp

from ._num import D

AVISO_OFF_CHAIN = (
    "Sugestão off-chain: cada casamento deve ser revalidado on-chain (guardas, saldos e "
    "teto no momento da liquidação) e pode ser rejeitado."
)

UNIDADE_MINIMA = 0.01  # token com duas casas decimais


@dataclass(frozen=True)
class OfertaCompra:
    id: str
    quantidade: float           # demanda maxima D_i (unidades)
    preco_max: float            # pi_i (BRL/unidade, inclui a taxa)
    posicao_atual: float = 0.0  # H da carteira
    teto: Optional[float] = None  # teto de concentracao da posicao final da carteira
    carteira: Optional[str] = None  # padrao: o proprio id


@dataclass(frozen=True)
class OfertaVenda:
    id: str
    quantidade: float  # quantidade ofertada S_j (unidades)
    preco_min: float   # rho_j (BRL/unidade)
    carteira: Optional[str] = None
    saldo_carteira: Optional[float] = None  # saldo disponivel compartilhado pelas ofertas da carteira


@dataclass(frozen=True)
class Casamento:
    comprador: str
    vendedor: str
    quantidade: float
    preco_sugerido: float
    excedente_unitario_usuarios: float
    excedente_unitario_total: float
    pendencias: tuple[str, ...] = ()

    @property
    def excedente(self) -> float:
        """Excedente dos usuarios neste casamento."""
        return self.quantidade * self.excedente_unitario_usuarios

    @property
    def liquidavel_mvp(self) -> bool:
        return not self.pendencias


@dataclass
class ResultadoMatching:
    status: str  # "otimo", "sem_pares_compativeis" ou "falha_solver: ..."
    modo: str
    objetivo: str
    excedente_total: float = 0.0     # usuarios + instituicao (taxa - custo), dos fluxos publicados
    excedente_usuarios: float = 0.0  # comprador + vendedor, dos fluxos publicados
    casamentos: list[Casamento] = field(default_factory=list)
    pares_compativeis: list[tuple[str, str]] = field(default_factory=list)
    natureza: str = "sugestao_off_chain"
    requer_revalidacao_on_chain: bool = True
    aviso: str = AVISO_OFF_CHAIN

    def comprado(self, comprador: str) -> float:
        return sum(c.quantidade for c in self.casamentos if c.comprador == comprador)

    def vendido(self, vendedor: str) -> float:
        return sum(c.quantidade for c in self.casamentos if c.vendedor == vendedor)

    @property
    def liquidavel_mvp(self) -> bool:
        return all(c.liquidavel_mvp for c in self.casamentos)


Elegibilidade = Union[None, Iterable[tuple[str, str]], Callable[[OfertaCompra, OfertaVenda], bool]]


def _finito(*vals: float) -> bool:
    return bool(np.isfinite(np.array(vals, dtype=float)).all())


def _validar(compras, vendas, taxa, custo) -> None:
    if not _finito(taxa, custo) or taxa < 0 or custo < 0:
        raise ValueError("taxa e custo por unidade devem ser finitos e >= 0")
    ids_c = [c.id for c in compras]
    ids_v = [v.id for v in vendas]
    if len(set(ids_c)) != len(ids_c) or len(set(ids_v)) != len(ids_v):
        raise ValueError("ids de ofertas devem ser unicos em cada lado")
    for c in compras:
        if not (_finito(c.quantidade, c.preco_max, c.posicao_atual)
                and c.quantidade >= 0 and c.preco_max > 0 and c.posicao_atual >= 0):
            raise ValueError(f"oferta de compra invalida: {c.id}")
        if c.teto is not None and (not _finito(c.teto) or c.teto < 0):
            raise ValueError(f"teto invalido: {c.id}")
    for v in vendas:
        if not (_finito(v.quantidade, v.preco_min) and v.quantidade >= 0 and v.preco_min > 0):
            raise ValueError(f"oferta de venda invalida: {v.id}")
        if v.saldo_carteira is not None and (not _finito(v.saldo_carteira) or v.saldo_carteira < 0):
            raise ValueError(f"saldo de carteira invalido: {v.id}")
    # ofertas da mesma carteira precisam declarar o mesmo estado da carteira
    estado_c: dict[str, tuple] = {}
    for c in compras:
        k = c.carteira or c.id
        if estado_c.setdefault(k, (c.posicao_atual, c.teto)) != (c.posicao_atual, c.teto):
            raise ValueError(f"carteira compradora {k}: posicao/teto divergentes entre ofertas")
    estado_v: dict[str, Optional[float]] = {}
    for v in vendas:
        k = v.carteira or v.id
        if estado_v.setdefault(k, v.saldo_carteira) != v.saldo_carteira:
            raise ValueError(f"carteira vendedora {k}: saldo divergente entre ofertas")


def _multiplo(q: float, unidade: float) -> bool:
    return abs(q / unidade - round(q / unidade)) < 1e-6


def casar_ofertas(
    compras: list[OfertaCompra],
    vendas: list[OfertaVenda],
    taxa_por_unidade: float = 0.0,
    elegivel: Elegibilidade = None,
    tolerancia: float = 1e-9,
    *,
    objetivo: str = "total",
    custo_instituicao_por_unidade: float = 0.0,
    modo: str = "analitico",
    unidade_minima: float = UNIDADE_MINIMA,
) -> ResultadoMatching:
    """Resolve o casamento. ``elegivel``: None (todos), conjunto de pares
    ``(id_comprador, id_vendedor)`` permitidos, ou funcao ``(compra, venda) -> bool``."""
    if objetivo not in ("total", "usuarios"):
        raise ValueError("objetivo deve ser 'total' ou 'usuarios'")
    if modo not in ("analitico", "mvp"):
        raise ValueError("modo deve ser 'analitico' ou 'mvp'")
    if not (unidade_minima > 0):
        raise ValueError("unidade_minima deve ser positiva")
    _validar(compras, vendas, taxa_por_unidade, custo_instituicao_por_unidade)
    if modo == "mvp":
        for v in vendas:
            if not _multiplo(v.quantidade, unidade_minima):
                raise ValueError(f"oferta {v.id}: quantidade fora da unidade minima do token")
    if elegivel is None:
        ok = lambda c, v: True  # noqa: E731
    elif callable(elegivel):
        ok = elegivel
    else:
        pares = set(elegivel)
        ok = lambda c, v: (c.id, v.id) in pares  # noqa: E731

    f_dec, k_dec = D(taxa_por_unidade, "taxa"), D(custo_instituicao_por_unidade, "custo")
    arestas = []  # (i, j, e_usuarios, e_total)
    for i, c in enumerate(compras):
        for j, v in enumerate(vendas):
            e_u = D(c.preco_max) - f_dec - D(v.preco_min)  # compatibilidade exata em Decimal
            if e_u >= 0 and ok(c, v):
                e_t = D(c.preco_max) - D(v.preco_min) - k_dec
                arestas.append((i, j, float(e_u), float(e_t)))
    res_base = dict(modo=modo, objetivo=objetivo,
                    pares_compativeis=[(compras[i].id, vendas[j].id) for i, j, _, _ in arestas])
    if not arestas:
        return ResultadoMatching("sem_pares_compativeis", **res_base)

    n = len(arestas)
    coef = np.array([eu if objetivo == "usuarios" else et for _, _, eu, et in arestas])
    # No modo mvp a variavel e binaria (oferta de venda inteira); peso = quantidade ofertada.
    peso = np.array([vendas[j].quantidade if modo == "mvp" else 1.0 for _, j, _, _ in arestas])
    linhas, limites = [], []

    def linha(pred) -> list[float]:
        return [peso[k] if pred(a) else 0.0 for k, a in enumerate(arestas)]

    for i, c in enumerate(compras):
        linhas.append(linha(lambda a, i=i: a[0] == i))
        limites.append(c.quantidade)
    for j, v in enumerate(vendas):
        if modo == "mvp":  # cada oferta de venda vai a no maximo um comprador
            linhas.append([1.0 if a[1] == j else 0.0 for a in arestas])
            limites.append(1.0)
        else:
            linhas.append(linha(lambda a, j=j: a[1] == j))
            limites.append(v.quantidade)
    carteiras_v: dict[str, list[int]] = defaultdict(list)
    for j, v in enumerate(vendas):
        carteiras_v[v.carteira or v.id].append(j)
    for cart, js in carteiras_v.items():
        saldo = vendas[js[0]].saldo_carteira
        if saldo is not None:
            linhas.append(linha(lambda a, js=set(js): a[1] in js))
            limites.append(saldo)
    carteiras_c: dict[str, list[int]] = defaultdict(list)
    for i, c in enumerate(compras):
        carteiras_c[c.carteira or c.id].append(i)
    for cart, is_ in carteiras_c.items():
        c0 = compras[is_[0]]
        if c0.teto is not None:
            linhas.append(linha(lambda a, is_=set(is_): a[0] in is_))
            limites.append(max(0.0, c0.teto - c0.posicao_atual))

    A, b = np.array(linhas), np.array(limites)
    if modo == "mvp":
        res = milp(-(coef * peso), constraints=LinearConstraint(A, -np.inf, b),
                   integrality=np.ones(n), bounds=Bounds(0, 1))
        if res.status != 0 or res.x is None:
            return ResultadoMatching(f"falha_solver: {res.message}", **res_base)
        q = np.round(res.x) * peso
    else:
        res = linprog(-coef, A_ub=A, b_ub=b, bounds=[(0, None)] * n, method="highs")
        if res.status != 0:
            return ResultadoMatching(f"falha_solver: {res.message}", **res_base)
        q = res.x

    casamentos = []
    for (i, j, eu, et), qk in zip(arestas, q):
        if qk > tolerancia:
            c, v = compras[i], vendas[j]
            pend = []
            if abs(qk - v.quantidade) > 1e-9:
                pend.append("preenchimento parcial da oferta de venda (MVP exige integral)")
            if not _multiplo(qk, unidade_minima):
                pend.append("quantidade fora da unidade minima do token")
            casamentos.append(Casamento(c.id, v.id, float(qk), v.preco_min + eu / 2.0, eu, et, tuple(pend)))
    # metricas recalculadas a partir dos fluxos publicados (coerentes com a lista)
    exc_u = sum(cm.quantidade * cm.excedente_unitario_usuarios for cm in casamentos)
    exc_t = sum(cm.quantidade * cm.excedente_unitario_total for cm in casamentos)
    return ResultadoMatching("otimo", excedente_total=exc_t, excedente_usuarios=exc_u,
                             casamentos=casamentos, **res_base)
