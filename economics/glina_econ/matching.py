"""Casamento bipartido de ofertas por programacao linear (SPEC 6.3).

RESULTADO = SUGESTAO OFF-CHAIN. O contrato on-chain revalida guardas (carteira aprovada,
jurisdicao, carencia, teto de concentracao) e saldos no momento da liquidacao; esta
sugestao pode ser rejeitada la. Uma IA nao substitui o solver nem o contrato.

Modelo (quantidades divisiveis; precos por unidade em BRL)::

    variaveis   q_ij >= 0  para pares elegiveis e compativeis em preco
    objetivo    max sum_ij (pi_i - f - rho_j) q_ij           (excedente total)
    demanda     sum_j q_ij <= D_i                             (por comprador)
    saldo       sum_i q_ij <= S_j                             (por vendedor, saldo disponivel)
    concentr.   H_i + sum_j q_ij <= teto_i                    (posicao final do comprador)
    preco       q_ij = 0  se pi_i - f < rho_j                  (compatibilidade)

``pi_i`` e o preco maximo do comprador por unidade (ja incluindo a taxa que ele aceita
pagar), ``f`` a taxa por unidade, ``rho_j`` o preco minimo do vendedor. O preco sugerido
por par divide o excedente unitario ao meio: ``P_ij = rho_j + (pi_i - f - rho_j)/2``.
Resolvido com ``scipy.optimize.linprog`` (HiGHS) em ponto flutuante; para lotes
indivisiveis seria preciso programacao inteira (fora do escopo).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional, Union

import numpy as np
from scipy.optimize import linprog

AVISO_OFF_CHAIN = (
    "Sugestão off-chain: cada casamento deve ser revalidado on-chain (guardas, saldos e "
    "teto no momento da liquidação) e pode ser rejeitado."
)


@dataclass(frozen=True)
class OfertaCompra:
    id: str
    quantidade: float          # demanda maxima D_i (unidades)
    preco_max: float           # pi_i (BRL/unidade, inclui a taxa)
    posicao_atual: float = 0.0  # H_i
    teto: Optional[float] = None  # teto de concentracao da posicao final (None = sem teto)


@dataclass(frozen=True)
class OfertaVenda:
    id: str
    quantidade: float  # saldo disponivel S_j (unidades)
    preco_min: float   # rho_j (BRL/unidade)


@dataclass(frozen=True)
class Casamento:
    comprador: str
    vendedor: str
    quantidade: float
    preco_sugerido: float
    excedente_unitario: float

    @property
    def excedente(self) -> float:
        return self.quantidade * self.excedente_unitario


@dataclass
class ResultadoMatching:
    status: str  # "otimo", "sem_pares_compativeis" ou mensagem do solver
    excedente_total: float
    casamentos: list[Casamento] = field(default_factory=list)
    natureza: str = "sugestao_off_chain"
    requer_revalidacao_on_chain: bool = True
    aviso: str = AVISO_OFF_CHAIN

    def comprado(self, comprador: str) -> float:
        return sum(c.quantidade for c in self.casamentos if c.comprador == comprador)

    def vendido(self, vendedor: str) -> float:
        return sum(c.quantidade for c in self.casamentos if c.vendedor == vendedor)


Elegibilidade = Union[None, Iterable[tuple[str, str]], Callable[[OfertaCompra, OfertaVenda], bool]]


def _validar(compras: list[OfertaCompra], vendas: list[OfertaVenda], taxa: float) -> None:
    if taxa < 0 or not np.isfinite(taxa):
        raise ValueError("taxa por unidade deve ser finita e >= 0")
    ids_c = [c.id for c in compras]
    ids_v = [v.id for v in vendas]
    if len(set(ids_c)) != len(ids_c) or len(set(ids_v)) != len(ids_v):
        raise ValueError("ids de ofertas devem ser unicos em cada lado")
    for c in compras:
        if not (np.isfinite(c.quantidade) and c.quantidade >= 0 and c.preco_max > 0 and c.posicao_atual >= 0):
            raise ValueError(f"oferta de compra invalida: {c.id}")
        if c.teto is not None and c.teto < 0:
            raise ValueError(f"teto negativo: {c.id}")
    for v in vendas:
        if not (np.isfinite(v.quantidade) and v.quantidade >= 0 and v.preco_min > 0):
            raise ValueError(f"oferta de venda invalida: {v.id}")


def casar_ofertas(
    compras: list[OfertaCompra],
    vendas: list[OfertaVenda],
    taxa_por_unidade: float = 0.0,
    elegivel: Elegibilidade = None,
    tolerancia: float = 1e-9,
) -> ResultadoMatching:
    """Resolve o LP de casamento. ``elegivel``: None (todos), conjunto de pares
    ``(id_comprador, id_vendedor)`` permitidos, ou funcao ``(compra, venda) -> bool``
    (ex.: jurisdicao compativel)."""
    _validar(compras, vendas, taxa_por_unidade)
    if elegivel is None:
        ok = lambda c, v: True  # noqa: E731
    elif callable(elegivel):
        ok = elegivel
    else:
        pares = set(elegivel)
        ok = lambda c, v: (c.id, v.id) in pares  # noqa: E731

    arestas = []  # (i, j, excedente unitario)
    for i, c in enumerate(compras):
        for j, v in enumerate(vendas):
            e = c.preco_max - taxa_por_unidade - v.preco_min
            if e >= 0 and ok(c, v):
                arestas.append((i, j, e))
    if not arestas:
        return ResultadoMatching("sem_pares_compativeis", 0.0)

    n = len(arestas)
    custo = -np.array([e for _, _, e in arestas])
    linhas, limites = [], []
    for i, c in enumerate(compras):  # demanda
        linhas.append([1.0 if a[0] == i else 0.0 for a in arestas])
        limites.append(c.quantidade)
    for j, v in enumerate(vendas):  # saldo do vendedor
        linhas.append([1.0 if a[1] == j else 0.0 for a in arestas])
        limites.append(v.quantidade)
    for i, c in enumerate(compras):  # concentracao
        if c.teto is not None:
            linhas.append([1.0 if a[0] == i else 0.0 for a in arestas])
            limites.append(max(0.0, c.teto - c.posicao_atual))
    res = linprog(custo, A_ub=np.array(linhas), b_ub=np.array(limites),
                  bounds=[(0, None)] * n, method="highs")
    if res.status != 0:
        return ResultadoMatching(f"falha_solver: {res.message}", 0.0)

    casamentos = []
    for (i, j, e), q in zip(arestas, res.x):
        if q > tolerancia:
            c, v = compras[i], vendas[j]
            preco = v.preco_min + e / 2.0
            casamentos.append(Casamento(c.id, v.id, float(q), float(preco), float(e)))
    return ResultadoMatching("otimo", float(-res.fun), casamentos)
