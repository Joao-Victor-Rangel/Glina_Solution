"""Cambio futuro e desagio (SPEC 6.2).

Regras de unidade e base temporal:

* Uma taxa ``r`` e sempre **por periodo** e o prazo ``T`` e medido **no mesmo periodo**
  (ex.: taxa anual e T em anos). Use :func:`prazo_em_anos` para converter dias e
  :func:`taxa_equivalente` para trocar a periodicidade de uma taxa composta.
* Capitalizacao composta discreta: fator de desconto ``(1 + r)^(-T)``.
* Taxas validas: ``r > -1`` (acima de -100%). Prazo valido: ``T >= 0``.

Formulas:

* valor presente                 ``VP = M_T / (1 + r)^T``
* paridade coberta de juros      ``F_{0,T} = x (1 + r_BRL)^T / (1 + r_FX)^T``
  (hipoteses: ausencia de arbitragem, taxas comparaveis em risco e base, mesma convencao
  de prazo). O forward de paridade **nao** e previsao da cotacao futura.
* decomposicao sem dupla contagem (:func:`decompor_desagio`), na ordem
  tempo -> spread -> penalidade, cada fator aplicado uma unica vez sobre o saldo restante::

      liquido = M_T (1 + r)^(-T) (1 - s) (1 - delta)
      M_T - liquido = D_tempo + D_spread + D_penalidade  (exato)
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ._num import D, Numero, contexto, reais

ZERO = Decimal(0)
UM = Decimal(1)

_DIAS_POR_ANO = {"du252": Decimal(252), "dc365": Decimal(365), "dc360": Decimal(360)}


def _taxa(r: Numero, nome: str = "r") -> Decimal:
    r = D(r, nome)
    if r <= -1:
        raise ValueError(f"{nome} deve ser maior que -100% (recebido {r})")
    return r


def _prazo(T: Numero) -> Decimal:
    T = D(T, "T")
    if T < 0:
        raise ValueError(f"T (prazo) nao pode ser negativo (recebido {T})")
    return T


def _fracao(v: Numero, nome: str) -> Decimal:
    v = D(v, nome)
    if not (ZERO <= v < UM):
        raise ValueError(f"{nome} deve estar em [0, 1) (recebido {v})")
    return v


def fator_capitalizacao(r: Numero, T: Numero) -> Decimal:
    """``(1 + r)^T`` com r e T na mesma base temporal."""
    r, T = _taxa(r), _prazo(T)
    with contexto():
        return (UM + r) ** T


def fator_desconto(r: Numero, T: Numero) -> Decimal:
    """``(1 + r)^(-T)``."""
    with contexto():
        return UM / fator_capitalizacao(r, T)


def valor_presente(M_T: Numero, r: Numero, T: Numero) -> Decimal:
    """``VP = M_T / (1 + r)^T`` (sem arredondamento; arredonde ao exibir/liquidar)."""
    M_T = D(M_T, "M_T")
    with contexto():
        return M_T / fator_capitalizacao(r, T)


def taxa_equivalente(r: Numero, periodos_origem_por_ano: Numero, periodos_destino_por_ano: Numero) -> Decimal:
    """Converte taxa composta entre periodicidades: ``(1 + r)^(n_o / n_d) - 1``.

    Ex.: taxa anual 12% para mensal: ``taxa_equivalente(0.12, 1, 12)``.
    """
    r = _taxa(r)
    n_o, n_d = D(periodos_origem_por_ano, "periodos_origem"), D(periodos_destino_por_ano, "periodos_destino")
    if n_o <= 0 or n_d <= 0:
        raise ValueError("numero de periodos por ano deve ser positivo")
    with contexto():
        return (UM + r) ** (n_o / n_d) - UM


def prazo_em_anos(dias: Numero, convencao: str = "du252") -> Decimal:
    """Converte dias em anos: ``du252`` (dias uteis/252), ``dc365`` ou ``dc360``."""
    if convencao not in _DIAS_POR_ANO:
        raise ValueError(f"convencao desconhecida: {convencao!r}; use {sorted(_DIAS_POR_ANO)}")
    dias = _prazo(dias)
    with contexto():
        return dias / _DIAS_POR_ANO[convencao]


def forward_paridade_coberta(x: Numero, r_brl: Numero, r_fx: Numero, T: Numero,
                             T_fx: Numero | None = None) -> Decimal:
    """``F_{0,T} = x (1 + r_BRL)^T / (1 + r_FX)^T`` (BRL por unidade da moeda).

    Hipoteses explicitas: ausencia de arbitragem, taxas livres de risco comparaveis e
    capitalizacao composta. Nao e previsao de cotacao. Se as curvas usam convencoes
    diferentes para a mesma data (ex.: BRL em DU/252 e EUR em DC/365), passe ``T`` na base
    da taxa BRL e ``T_fx`` na base da taxa estrangeira:
    ``x (1 + r_BRL)^T / (1 + r_FX)^T_fx``.
    """
    x = D(x, "x")
    if x <= 0:
        raise ValueError("x (cotacao a vista) deve ser positiva")
    r_brl, r_fx, T = _taxa(r_brl, "r_BRL"), _taxa(r_fx, "r_FX"), _prazo(T)
    T_fx = T if T_fx is None else _prazo(T_fx)
    with contexto():
        return x * (UM + r_brl) ** T / (UM + r_fx) ** T_fx


def valor_presente_moeda_estrangeira(Q: Numero, x: Numero, r_fx: Numero, T: Numero) -> Decimal:
    """Valor hoje, em BRL, de receber ``Q`` unidades da moeda em ``T``: ``Q x / (1 + r_FX)^T``.

    E consistente com a paridade: ``VP(Q F_{0,T}, r_BRL, T)`` da o mesmo valor para qualquer
    ``r_BRL`` -- descontar o forward a ``r_BRL`` *e* tambem a ``r_FX`` seria dupla contagem.
    """
    Q, x = D(Q, "Q"), D(x, "x")
    if Q < 0 or x <= 0:
        raise ValueError("Q >= 0 e x > 0 sao obrigatorios")
    with contexto():
        return Q * x / fator_capitalizacao(_taxa(r_fx, "r_FX"), T)


@dataclass(frozen=True)
class VendaFutura:
    """Venda futura de Q unidades a cotacao y_T: condicoes comerciais em T, depois desconto."""

    bruto_futuro: Decimal       # Q y_T
    spread: Decimal             # Q y_T s_v      (como diferenca de saldos arredondados)
    penalidade: Decimal         # Q y_T (1 - s_v) delta_T
    liquido_futuro: Decimal     # M_T = Q y_T (1 - s_v)(1 - delta_T)
    valor_presente: Decimal     # M_T / (1 + r_d)^T, calculado antes de arredondar
    desagio_temporal: Decimal   # M_T - VP

    def linhas(self) -> list[tuple[str, str, Decimal]]:
        return [
            ("Valor bruto futuro", "Q × y_T", self.bruto_futuro),
            ("Spread de recompra em T", "Q × y_T × s_v", self.spread),
            ("Penalidade em T", "Q × y_T × (1 − s_v) × δ_T", self.penalidade),
            ("Valor líquido futuro", "M_T = Q × y_T × (1 − s_v) × (1 − δ_T)", self.liquido_futuro),
            ("Valor presente", "VP = M_T / (1 + r_d)^T", self.valor_presente),
            ("Deságio temporal", "M_T − VP", self.desagio_temporal),
        ]


def valor_venda_futura(Q: Numero, y_T: Numero, s_v: Numero, delta_T: Numero, r_d: Numero,
                       T: Numero) -> VendaFutura:
    """Valor hoje (BRL) de vender ``Q`` unidades em ``T`` a cotacao de referencia ``y_T``.

    Ordem (analise economica, secao 4): aplica a cotacao, depois as condicoes comerciais
    daquela data (spread e penalidade), depois desconta a ``r_d`` -- cada componente uma vez.
    ``y_T`` pode ser o forward de :func:`forward_paridade_coberta` (com hedge) ou um cenario
    de cotacao a vista futura (sem hedge; nao e preco garantido). Se ``y_T`` ja for cotacao
    executavel liquida de spread, passe ``s_v=0``.

    A diferenca para :func:`decompor_desagio` e so de atribuicao: la o spread incide sobre o
    VP; aqui, sobre o valor futuro. O liquido exato e o mesmo (fatores multiplicativos).
    """
    Q, y = D(Q, "Q"), D(y_T, "y_T")
    if Q < 0 or y <= 0:
        raise ValueError("Q >= 0 e y_T > 0 sao obrigatorios")
    s, d = _fracao(s_v, "s_v"), _fracao(delta_T, "delta_T")
    with contexto():
        bruto = Q * y
        apos = bruto * (UM - s)
        liq = apos * (UM - d)
        vp = valor_presente(liq, r_d, T)
        bruto_r, apos_r, liq_r, vp_r = reais(bruto), reais(apos), reais(liq), reais(vp)
    return VendaFutura(bruto_r, bruto_r - apos_r, apos_r - liq_r, liq_r, vp_r, liq_r - vp_r)


@dataclass(frozen=True)
class Decomposicao:
    """Cascata de desagio: cada componente aparece uma unica vez."""

    nominal: Decimal
    desagio_temporal: Decimal
    valor_presente: Decimal
    spread_comercial: Decimal
    apos_spread: Decimal
    penalidade: Decimal
    liquido: Decimal

    @property
    def total_desagio(self) -> Decimal:
        return self.desagio_temporal + self.spread_comercial + self.penalidade

    def linhas(self) -> list[tuple[str, str, Decimal]]:
        """(descricao, formula, valor) para memoria de calculo."""
        return [
            ("Valor nominal futuro", "M_T", self.nominal),
            ("Desagio temporal", "D_tempo = M_T − VP", self.desagio_temporal),
            ("Valor presente", "VP = M_T/(1+r)^T", self.valor_presente),
            ("Spread comercial", "D_spread = VP − VP × (1 − s)  (diferença de saldos arredondados)",
             self.spread_comercial),
            ("Penalidade", "D_pen = VP × (1 − s) − VP × (1 − s) × (1 − δ)  (diferença de saldos)",
             self.penalidade),
            ("Valor liquido", "VP × (1 − s) × (1 − δ)", self.liquido),
        ]


def decompor_desagio(
    M_T: Numero, r: Numero, T: Numero, spread: Numero = 0, penalidade: Numero = 0,
    *, arredondar: bool = True,
) -> Decomposicao:
    """Separa desagio temporal, spread comercial e penalidade, sem dupla contagem.

    Convencao (fixa e documentada): primeiro o tempo, depois o spread sobre o valor
    presente, depois a penalidade sobre o valor apos o spread. Com ``arredondar=True`` cada
    componente e arredondado ao centavo e o liquido e obtido por diferenca, garantindo
    ``nominal = desagio_temporal + spread + penalidade + liquido`` exatamente.

    Se a cotacao usada ja embute o desconto temporal (ex.: um preco a termo ja trazido a
    valor presente), chame com ``r=0`` -- caso contrario o tempo seria contado duas vezes.
    """
    M_T = D(M_T, "M_T")
    if M_T < 0:
        raise ValueError("M_T nao pode ser negativo")
    s = _fracao(spread, "spread")
    delta = _fracao(penalidade, "penalidade")
    with contexto():
        vp = valor_presente(M_T, r, T)
        apos = vp * (UM - s)
        liquido = apos * (UM - delta)
        if arredondar:
            nominal = reais(M_T)
            vp_r = reais(vp)
            apos_r = reais(apos)
            liq_r = reais(liquido)
            return Decomposicao(
                nominal=nominal,
                desagio_temporal=nominal - vp_r,
                valor_presente=vp_r,
                spread_comercial=vp_r - apos_r,
                apos_spread=apos_r,
                penalidade=apos_r - liq_r,
                liquido=liq_r,
            )
        return Decomposicao(M_T, M_T - vp, vp, vp - apos, apos, apos - liquido, liquido)
