"""Barganha de Nash ponderada sobre (P, F) para comprador, vendedor e instituicao (SPEC 6.3).

Modelo (Q fixo, utilidade linear em BRL, agentes neutros ao risco). Excedentes sobre as
alternativas de desacordo, com ``K = C_var + M_perdida - R_novos + d_i``::

    e_b(P, F) = B - Q P - F - d_b      (comprador; alternativa: compra direta)
    e_v(P, F) = Q P - V - d_v          (vendedor;  alternativa: resgate antecipado)
    e_i(P, F) = F - K                  (instituicao; alternativa: cenario sem P2P)

Problema::

    max_{P,F}  prod_i e_i^{w_i}   s.a.  e_i > 0,  F_min <= F <= F_max,  P_min <= P <= P_max

Forma fechada. A soma ``S = e_b + e_v + e_i = B - V - d_b - d_v - K`` nao depende de
(P, F): a utilidade e transferivel. A mudanca de variaveis ``a = e_v = Q P - V - d_v``,
``c = e_i = F - K`` e afim e bijetora (Q > 0), entao o problema equivale a

    max  w_b ln(S - a - c) + w_v ln a + w_i ln c   sobre uma caixa em (a, c),

que e estritamente concavo (Hessiana negativa definida para pesos positivos). Sem limites
ativos o otimo e a divisao proporcional aos pesos::

    e_k* = w_k / (w_b + w_v + w_i) * S
    F*   = K + e_i*
    P*   = (V + d_v + e_v*) / Q

Com limites ativos o otimo esta no interior relativo de exatamente uma face da caixa;
nela, o maximo da restricao 1-D tambem tem forma fechada (ex.: com ``c`` fixo,
``a = w_v/(w_b+w_v) (S - c)``). Enumeramos os pontos estacionarios de todas as faces
(interior, 4 arestas, 4 vertices), descartamos os inviaveis e ficamos com o de maior
objetivo. Pela concavidade estrita isso e o otimo global (ver README).

Inviabilidade nunca e escondida: :func:`resolver_nash` devolve ``acordo=False`` e o motivo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from ._num import D, Numero, contexto, fmt_brl
from .pricing import CanalDireto, custo_compra_direta, valor_resgate_liquido

ZERO = Decimal(0)
UM = Decimal(1)
DOIS = Decimal(2)

AGENTES = ("comprador", "vendedor", "instituicao")


@dataclass(frozen=True)
class ParametrosBarganha:
    """Entradas do problema de barganha (BRL; Q em unidades da moeda).

    ``d_b``, ``d_v``, ``d_i`` sao excedentes minimos exigidos *alem* da alternativa de cada
    agente (0 = indiferente a alternativa). Os termos do contrafactual da instituicao sao
    obrigatorios: sem eles nao ha como saber se o P2P lhe convem.
    """

    Q: Decimal
    B: Decimal
    V: Decimal
    custos_variaveis: Decimal
    margem_primaria_perdida: Decimal
    receita_novos_clientes: Decimal
    w_b: Decimal = UM
    w_v: Decimal = UM
    w_i: Decimal = UM
    d_b: Decimal = ZERO
    d_v: Decimal = ZERO
    d_i: Decimal = ZERO
    taxa_min: Optional[Decimal] = ZERO
    taxa_max: Optional[Decimal] = None
    preco_min: Optional[Decimal] = None
    preco_max: Optional[Decimal] = None

    def __post_init__(self) -> None:
        conv = {}
        for nome in ("Q", "B", "V", "custos_variaveis", "margem_primaria_perdida",
                     "receita_novos_clientes", "w_b", "w_v", "w_i", "d_b", "d_v", "d_i"):
            conv[nome] = D(getattr(self, nome), nome)
        for nome in ("taxa_min", "taxa_max", "preco_min", "preco_max"):
            v = getattr(self, nome)
            conv[nome] = None if v is None else D(v, nome)
        for nome, v in conv.items():
            object.__setattr__(self, nome, v)
        if self.Q <= 0:
            raise ValueError("Q deve ser positiva")
        if self.B < 0 or self.V < 0:
            raise ValueError("B e V nao podem ser negativos")
        for nome in ("custos_variaveis", "margem_primaria_perdida", "receita_novos_clientes",
                     "d_b", "d_v", "d_i"):
            if conv[nome] < 0:
                raise ValueError(f"{nome} nao pode ser negativo")
        for nome in ("w_b", "w_v", "w_i"):
            if conv[nome] <= 0:
                raise ValueError(f"peso {nome} deve ser estritamente positivo")
        if self.taxa_min is not None and self.taxa_max is not None and self.taxa_min > self.taxa_max:
            raise ValueError("taxa_min > taxa_max")
        if self.preco_min is not None and self.preco_max is not None and self.preco_min > self.preco_max:
            raise ValueError("preco_min > preco_max")
        if self.preco_min is not None and self.preco_min <= 0:
            raise ValueError("preco_min deve ser positivo")
        if self.preco_max is not None and self.preco_max <= 0:
            raise ValueError("preco_max deve ser positivo")

    @classmethod
    def de_canal(cls, Q: Numero, canal: CanalDireto, **kw) -> "ParametrosBarganha":
        """Constroi a partir do canal direto, com B e V da :mod:`glina_econ.pricing`."""
        return cls(Q=D(Q, "Q"), B=custo_compra_direta(Q, canal), V=valor_resgate_liquido(Q, canal), **kw)

    @property
    def K(self) -> Decimal:
        """Custo liquido da instituicao: ``C_var + M_perdida - R_novos + d_i``."""
        return self.custos_variaveis + self.margem_primaria_perdida - self.receita_novos_clientes + self.d_i

    @property
    def S(self) -> Decimal:
        """Excedente total transferivel ``B - V - d_b - d_v - K``."""
        return self.B - self.V - self.d_b - self.d_v - self.K

    def excedentes(self, P: Numero, F: Numero) -> dict[str, Decimal]:
        """Excedentes (e_b, e_v, e_i) para um par (P, F) qualquer, sem arredondamento."""
        P, F = D(P, "P"), D(F, "F")
        with contexto():
            QP = self.Q * P
            return {
                "comprador": self.B - QP - F - self.d_b,
                "vendedor": QP - self.V - self.d_v,
                "instituicao": F - self.K,
            }

    def pesos(self) -> dict[str, Decimal]:
        return {"comprador": self.w_b, "vendedor": self.w_v, "instituicao": self.w_i}


@dataclass
class ResultadoBarganha:
    """Saida de uma politica de preco. ``acordo=False`` traz o motivo e P/F podem ser None."""

    politica: str
    acordo: bool
    motivo: str
    P: Optional[Decimal] = None
    F: Optional[Decimal] = None
    excedentes: dict[str, Decimal] = field(default_factory=dict)
    log_nash: Optional[Decimal] = None
    restricoes_ativas: list[str] = field(default_factory=list)
    violacoes: list[str] = field(default_factory=list)

    @property
    def excedente_total(self) -> Optional[Decimal]:
        return sum(self.excedentes.values(), ZERO) if self.excedentes else None


def log_nash(params: ParametrosBarganha, exc: dict[str, Decimal]) -> Optional[Decimal]:
    """``sum_i w_i ln e_i``; None se algum excedente nao for estritamente positivo."""
    if any(exc[a] <= 0 for a in AGENTES):
        return None
    w = params.pesos()
    with contexto():
        return sum((w[a] * exc[a].ln() for a in AGENTES), ZERO)


def _limites(params: ParametrosBarganha):
    """Limites (a_lo, a_hi, c_lo, c_hi) nas variaveis a = e_v e c = e_i (None = infinito)."""
    with contexto():
        base_v = params.V + params.d_v
        a_lo = None if params.preco_min is None else params.Q * params.preco_min - base_v
        a_hi = None if params.preco_max is None else params.Q * params.preco_max - base_v
        c_lo = None if params.taxa_min is None else params.taxa_min - params.K
        c_hi = None if params.taxa_max is None else params.taxa_max - params.K
    return a_lo, a_hi, c_lo, c_hi


def diagnosticar_viabilidade(params: ParametrosBarganha) -> Optional[str]:
    """Devolve None se existe (P, F) com os tres excedentes estritamente positivos;
    senao, o motivo em portugues. Criterio exato (ver README):

    regiao nao vazia  <=>  S > 0,  a_hi > 0,  c_hi > 0  e  max(a_lo,0) + max(c_lo,0) < S.
    """
    S = params.S
    a_lo, a_hi, c_lo, c_hi = _limites(params)
    if S <= 0:
        return (
            f"Sem acordo: excedente total S = B − V − d_b − d_v − K = {fmt_brl(S)} ≤ 0. "
            "Nenhum par (P, F) deixa comprador, vendedor e instituição estritamente melhor "
            "que suas alternativas."
        )
    if c_hi is not None and c_hi <= 0:
        return (
            f"Sem acordo: o teto da taxa ({fmt_brl(params.taxa_max)}) não cobre o custo líquido "
            f"da instituição K = {fmt_brl(params.K)}."
        )
    if a_hi is not None and a_hi <= 0:
        return (
            "Sem acordo: o preço máximo permitido não paga ao vendedor mais que o resgate "
            "(Q × P_max ≤ V + d_v)."
        )
    piso = max(a_lo if a_lo is not None else ZERO, ZERO) + max(c_lo if c_lo is not None else ZERO, ZERO)
    if piso >= S:
        return (
            "Sem acordo: mesmo com o menor preço e a menor taxa permitidos o comprador não "
            "tem excedente positivo frente à compra direta."
        )
    return None


def resolver_nash(params: ParametrosBarganha) -> ResultadoBarganha:
    """Solucao de barganha de Nash ponderada, em forma fechada (ver docstring do modulo)."""
    motivo = diagnosticar_viabilidade(params)
    if motivo is not None:
        return ResultadoBarganha("nash", False, motivo)

    S = params.S
    wb, wv, wi = params.w_b, params.w_v, params.w_i
    a_lo, a_hi, c_lo, c_hi = _limites(params)

    def dentro(v, lo, hi) -> bool:
        return (lo is None or v >= lo) and (hi is None or v <= hi)

    melhor = None
    with contexto():
        modos_a = [("livre", None)] + [(n, v) for n, v in (("P=P_min", a_lo), ("P=P_max", a_hi)) if v is not None]
        modos_c = [("livre", None)] + [(n, v) for n, v in (("F=F_min", c_lo), ("F=F_max", c_hi)) if v is not None]
        for nome_a, va in modos_a:
            for nome_c, vc in modos_c:
                if va is None and vc is None:
                    W = wb + wv + wi
                    a, c = wv / W * S, wi / W * S
                elif va is None:
                    c = vc
                    a = wv / (wb + wv) * (S - c)
                elif vc is None:
                    a = va
                    c = wi / (wb + wi) * (S - a)
                else:
                    a, c = va, vc
                e_b = S - a - c
                if a <= 0 or c <= 0 or e_b <= 0:
                    continue
                if not (dentro(a, a_lo, a_hi) and dentro(c, c_lo, c_hi)):
                    continue
                obj = wb * e_b.ln() + wv * a.ln() + wi * c.ln()
                ativas = [n for n in (nome_a, nome_c) if n != "livre"]
                if melhor is None or obj > melhor[0]:
                    melhor = (obj, a, c, ativas)

        # diagnosticar_viabilidade garante regiao nao vazia; o otimo existe e e enumerado.
        assert melhor is not None, "regiao viavel nao vazia sem candidato: erro de implementacao"
        obj, a, c, ativas = melhor
        F = params.K + c
        P = (params.V + params.d_v + a) / params.Q
        exc = {"comprador": S - a - c, "vendedor": a, "instituicao": c}
    return ResultadoBarganha(
        "nash", True, "Acordo: solução de Nash ponderada (forma fechada).", P, F, exc, obj, ativas
    )


def _avaliar(params: ParametrosBarganha, politica: str, P: Decimal, F: Decimal, ativas=None) -> ResultadoBarganha:
    exc = params.excedentes(P, F)
    violacoes = [f"{a} sem excedente positivo ({fmt_brl(exc[a])})" for a in AGENTES if exc[a] <= 0]
    if params.preco_min is not None and P < params.preco_min:
        violacoes.append("preço abaixo de P_min")
    if params.preco_max is not None and P > params.preco_max:
        violacoes.append("preço acima de P_max")
    if params.taxa_min is not None and F < params.taxa_min:
        violacoes.append("taxa abaixo de F_min")
    if params.taxa_max is not None and F > params.taxa_max:
        violacoes.append("taxa acima de F_max")
    acordo = not violacoes
    motivo = "Acordo individualmente racional." if acordo else "Sem acordo: " + "; ".join(violacoes) + "."
    return ResultadoBarganha(politica, acordo, motivo, P, F, exc, log_nash(params, exc), ativas or [], violacoes)


def baseline_preco_medio(params: ParametrosBarganha, taxa_fixa: Numero) -> ResultadoBarganha:
    """Baseline 1: preco medio ``P = (B + V) / (2 Q)`` e taxa fixa ``F``.

    O preco medio divide igualmente ``B - V`` entre as pontas antes da taxa; a taxa
    recai integralmente sobre o comprador.
    """
    F = D(taxa_fixa, "taxa_fixa")
    with contexto():
        P = (params.B + params.V) / (DOIS * params.Q)
    return _avaliar(params, "preco_medio_taxa_fixa", P, F)


def baseline_taxa_fixa(params: ParametrosBarganha, taxa_fixa: Numero) -> ResultadoBarganha:
    """Baseline 2: so a taxa e fixada; o preco sai da barganha de Nash bilateral
    (pesos w_b, w_v) entre comprador e vendedor, respeitando a faixa de preco.

    Com F fixo, ``e_b + e_v = S2 = B - V - F - d_b - d_v``; o otimo 1-D e
    ``e_v = w_v/(w_b+w_v) S2``, projetado na faixa de preco (concavidade 1-D).
    """
    F = D(taxa_fixa, "taxa_fixa")
    with contexto():
        S2 = params.B - params.V - F - params.d_b - params.d_v
        if S2 <= 0:
            exc = {"comprador": S2, "vendedor": ZERO, "instituicao": F - params.K}
            return ResultadoBarganha(
                "taxa_fixa", False,
                f"Sem acordo: com taxa fixa {fmt_brl(F)} não sobra excedente para comprador e "
                f"vendedor (B − V − F − d_b − d_v = {fmt_brl(S2)}).",
                None, F, exc, None, [], ["excedente bilateral nao positivo"],
            )
        a = params.w_v / (params.w_b + params.w_v) * S2
        a_lo, a_hi, _, _ = _limites(params)
        ativas = []
        if a_lo is not None and a < a_lo:
            a, ativas = a_lo, ["P=P_min"]
        if a_hi is not None and a > a_hi:
            a, ativas = a_hi, ["P=P_max"]
        P = (params.V + params.d_v + a) / params.Q
    return _avaliar(params, "taxa_fixa", P, F, ativas)


def comparar_politicas(params: ParametrosBarganha, taxa_fixa: Numero) -> dict[str, ResultadoBarganha]:
    """Nash ponderado vs. preco medio com taxa fixa vs. so taxa fixa.

    Observacao: como a utilidade e transferivel, o excedente total de qualquer par (P, F)
    e o mesmo S; as politicas so mudam a *divisao* (e a racionalidade individual). Ganho
    agregado depende de participacao e novos clientes, avaliados no R09.
    """
    return {
        "nash": resolver_nash(params),
        "preco_medio_taxa_fixa": baseline_preco_medio(params, taxa_fixa),
        "taxa_fixa": baseline_taxa_fixa(params, taxa_fixa),
    }
