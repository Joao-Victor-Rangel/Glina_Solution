"""Formacao de preco transparente (SPEC 6.1, requisito R04).

Notacao (todas as quantias monetarias em BRL; Q em unidades da moeda estrangeira):

* ``Q``      quantidade de moeda negociada (ex.: 100 EUR).
* ``x``      cotacao de referencia BRL por unidade.
* ``s_b``    spread de compra direta; preco de compra ``p_b = x (1 + s_b)``.
* ``s_v``    spread de recompra; preco de recompra ``p_v = x (1 - s_v)``.
* ``delta``  penalidade ficticia de saida antecipada, aplicada sobre o valor de recompra.
* ``P``      preco P2P por unidade (BRL/unidade), pago pelo comprador ao vendedor.
* ``F``      taxa total em BRL cobrada do comprador pela instituicao.

Formulas:

* custo de compra direta      ``B = Q x (1 + s_b) = Q p_b``
* valor liquido de resgate    ``V = Q x (1 - s_v)(1 - delta) = Q p_v (1 - delta)``
* vantagem do comprador       ``u_b = B - Q P - F``
* vantagem do vendedor        ``u_v = Q P - V``
* identidade                  ``u_b + u_v + F = B - V`` (independe de P)
* margem incremental da instituicao contra o cenario sem P2P::

      Delta_M = F - C_var - M_perdida + R_novos

  onde ``C_var`` sao custos variaveis da operacao P2P, ``M_perdida`` a margem primaria
  que a instituicao deixa de ganhar porque comprador e/ou vendedor teriam usado o canal
  direto, e ``R_novos`` a receita incremental de clientes novos atraidos pelo P2P.
  A taxa bruta ``F`` **nao** e lucro: sem esses tres termos a margem nao e calculada.

Arredondamento: ver :mod:`glina_econ._num` (centavo por perna, ROUND_HALF_EVEN).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from ._num import D, Numero, contexto, fmt_brl, fmt_num, fmt_pct, fmt_preco, reais

ZERO = Decimal(0)
UM = Decimal(1)
CENT = Decimal("0.01")


# --------------------------------------------------------------------------- canal direto


@dataclass(frozen=True)
class CanalDireto:
    """Precos do canal primario por unidade de moeda.

    Pode ser construido a partir de spreads (:meth:`de_spreads`) ou de precos cotados
    (:meth:`de_precos`). Os precos sao a fonte de verdade: ``B`` e ``V`` sao calculados
    a partir deles, para que um spread com dizima (ex.: 0,20/6) nao introduza erro.
    """

    x: Decimal
    preco_compra: Decimal
    preco_recompra: Decimal
    penalidade: Decimal
    origem: str = "precos"  # "precos" ou "spreads": muda apenas a memoria de calculo

    def __post_init__(self) -> None:
        if self.x <= 0:
            raise ValueError("x (cotacao de referencia) deve ser positiva")
        if self.preco_recompra <= 0:
            raise ValueError("preco de recompra deve ser positivo (s_v < 1)")
        if self.preco_compra < self.x:
            raise ValueError("preco de compra direta abaixo da referencia (s_b < 0) nao suportado")
        if self.preco_recompra > self.x:
            raise ValueError("preco de recompra acima da referencia (s_v < 0) nao suportado")
        if not (ZERO <= self.penalidade < UM):
            raise ValueError("penalidade delta deve estar em [0, 1)")

    @classmethod
    def de_spreads(cls, x: Numero, s_b: Numero, s_v: Numero, delta: Numero = 0) -> "CanalDireto":
        x, s_b, s_v, delta = D(x, "x"), D(s_b, "s_b"), D(s_v, "s_v"), D(delta, "delta")
        if s_b < 0 or not (ZERO <= s_v < UM):
            raise ValueError("spreads devem satisfazer s_b >= 0 e 0 <= s_v < 1")
        with contexto():
            return cls(x, x * (UM + s_b), x * (UM - s_v), delta, origem="spreads")

    @classmethod
    def de_precos(
        cls, x: Numero, preco_compra: Numero, preco_recompra: Numero, delta: Numero = 0
    ) -> "CanalDireto":
        return cls(
            D(x, "x"),
            D(preco_compra, "preco_compra"),
            D(preco_recompra, "preco_recompra"),
            D(delta, "delta"),
            origem="precos",
        )

    @property
    def s_b(self) -> Decimal:
        """Spread de compra implicito ``p_b / x - 1`` (pode ser dizima; so para exibicao)."""
        with contexto():
            return self.preco_compra / self.x - UM

    @property
    def s_v(self) -> Decimal:
        """Spread de recompra implicito ``1 - p_v / x``."""
        with contexto():
            return UM - self.preco_recompra / self.x


# --------------------------------------------------------------------------- formulas base


def _q(Q: Numero) -> Decimal:
    Q = D(Q, "Q")
    if Q <= 0:
        raise ValueError("Q (quantidade) deve ser positiva")
    return Q


def custo_compra_direta(Q: Numero, canal: CanalDireto) -> Decimal:
    """``B = Q x (1 + s_b) = Q p_b``, em BRL arredondado ao centavo."""
    with contexto():
        return reais(_q(Q) * canal.preco_compra)


def valor_resgate_liquido(Q: Numero, canal: CanalDireto) -> Decimal:
    """``V = Q x (1 - s_v)(1 - delta) = Q p_v (1 - delta)``, em BRL ao centavo."""
    with contexto():
        return reais(_q(Q) * canal.preco_recompra * (UM - canal.penalidade))


def valor_p2p(Q: Numero, P: Numero) -> Decimal:
    """Perna principal ``Q P`` em BRL ao centavo."""
    P = D(P, "P")
    if P <= 0:
        raise ValueError("P (preco P2P) deve ser positivo")
    with contexto():
        return reais(_q(Q) * P)


def vantagem_comprador(B: Numero, QP: Numero, F: Numero) -> Decimal:
    """``u_b = B - Q P - F`` (economia do comprador frente a compra direta)."""
    return D(B, "B") - D(QP, "QP") - D(F, "F")


def vantagem_vendedor(QP: Numero, V: Numero) -> Decimal:
    """``u_v = Q P - V`` (ganho do vendedor frente ao resgate antecipado)."""
    return D(QP, "QP") - D(V, "V")


def margem_incremental_instituicao(
    F: Numero,
    custos_variaveis: Numero,
    margem_primaria_perdida: Numero,
    receita_novos_clientes: Numero,
) -> Decimal:
    """``Delta_M = F - C_var - M_perdida + R_novos`` contra o cenario sem P2P.

    Todos os termos sao obrigatorios e explicitos: a taxa bruta isolada nao e lucro.
    ``M_perdida`` e a margem primaria *liquida* deslocada e pode ser negativa (ex.: spread
    menor que o custo primario evitado); custos e receita nova sao >= 0.
    """
    F = D(F, "F")
    c = D(custos_variaveis, "custos_variaveis")
    m = D(margem_primaria_perdida, "margem_primaria_perdida")
    r = D(receita_novos_clientes, "receita_novos_clientes")
    for nome, v in (("custos_variaveis", c), ("receita_novos_clientes", r)):
        if v < 0:
            raise ValueError(f"{nome} nao pode ser negativo")
    return F - c - m + r


def margem_primaria_contrafactual(
    Q: Numero,
    canal: CanalDireto,
    prob_compra_direta: Numero,
    prob_resgate: Numero,
) -> Decimal:
    """Estimativa auxiliar (opcional) da margem primaria perdida, em BRL ao centavo.

    ``M_perdida = pi_b (B - Q x) + pi_v (Q x - V)``, onde ``pi_b`` e a probabilidade de
    o comprador ter comprado no canal direto sem o P2P e ``pi_v`` a de o vendedor ter
    resgatado antecipadamente. Hipoteses: margem primaria bruta medida contra a
    referencia ``x`` e penalidade retida pela instituicao; custos do canal primario
    (hedge, funding) nao sao descontados aqui -- se existirem, o chamador deve informar
    a margem primaria liquida diretamente.
    """
    pb, pv = D(prob_compra_direta, "prob_compra_direta"), D(prob_resgate, "prob_resgate")
    if not (ZERO <= pb <= UM and ZERO <= pv <= UM):
        raise ValueError("probabilidades devem estar em [0, 1]")
    Q = _q(Q)
    B = custo_compra_direta(Q, canal)
    V = valor_resgate_liquido(Q, canal)
    with contexto():
        Qx = reais(Q * canal.x)
        return reais(pb * (B - Qx) + pv * (Qx - V))


@dataclass(frozen=True)
class MargensPorPonta:
    """Margens de contribuicao primarias por ponta (BRL ao centavo).

    ``m_b = B - Q x - k_b``;  ``m_v = Q x - V - k_v`` = spread de recompra ``Q x s_v`` +
    penalidade sobre a recompra BRUTA ``Q x (1 - s_v) delta`` - ``k_v``.
    """

    m_b: Decimal
    m_v: Decimal
    spread_compra: Decimal
    spread_recompra: Decimal
    penalidade_recompra: Decimal


def margens_por_ponta(Q: Numero, canal: CanalDireto, custo_primario_compra: Numero = 0,
                      custo_primario_recompra: Numero = 0) -> MargensPorPonta:
    """Margem que a instituicao ganharia em cada ponta no canal direto (abastecimento a x).

    Hipoteses: a instituicao compra e vende a moeda a ``x`` e retem toda a penalidade.
    Os custos primarios ``k_b``, ``k_v`` sao custos variaveis por ponta (>= 0).
    """
    Q = _q(Q)
    k_b, k_v = D(custo_primario_compra, "k_b"), D(custo_primario_recompra, "k_v")
    if k_b < 0 or k_v < 0:
        raise ValueError("custos primarios nao podem ser negativos")
    B = custo_compra_direta(Q, canal)
    V = valor_resgate_liquido(Q, canal)
    with contexto():
        Qx = reais(Q * canal.x)
        bruto_recompra = reais(Q * canal.preco_recompra)
    return MargensPorPonta(
        m_b=B - Qx - reais(k_b),
        m_v=Qx - V - reais(k_v),
        spread_compra=B - Qx,
        spread_recompra=Qx - bruto_recompra,
        penalidade_recompra=bruto_recompra - V,
    )


def custo_liquido_instituicao(custo_p2p: Numero, alpha_b: Numero, alpha_v: Numero,
                              m_b: Numero, m_v: Numero, contribuicao_nova: Numero = 0) -> Decimal:
    """Tarifa de indiferenca ``K = k_I + alpha_b m_b + alpha_v m_v - G``.

    ``alpha_b``, ``alpha_v`` em [0, 1]: fracao das pontas P2P que executariam no primario
    sem o P2P. ``G``: contribuicao incremental liquida de negocios induzidos. A margem
    incremental e ``g_I = F - K``.
    """
    ab, av = D(alpha_b, "alpha_b"), D(alpha_v, "alpha_v")
    if not (ZERO <= ab <= UM and ZERO <= av <= UM):
        raise ValueError("alphas devem estar em [0, 1]")
    k = D(custo_p2p, "custo_p2p")
    if k < 0:
        raise ValueError("custo_p2p nao pode ser negativo")
    with contexto():
        return k + ab * D(m_b, "m_b") + av * D(m_v, "m_v") - D(contribuicao_nova, "G")


def alpha_maximo_cobertura(F: Numero, custo_p2p: Numero, m_b: Numero, m_v: Numero,
                           contribuicao_nova: Numero = 0) -> Optional[Decimal]:
    """Com ``alpha_b = alpha_v = alpha``: maior alpha com ``g_I >= 0``,
    ``(F - k_I + G) / (m_b + m_v)`` (fracao, pode sair de [0, 1]); None se m_b + m_v <= 0."""
    soma = D(m_b, "m_b") + D(m_v, "m_v")
    if soma <= 0:
        return None
    with contexto():
        return (D(F, "F") - D(custo_p2p, "custo_p2p") + D(contribuicao_nova, "G")) / soma


# --------------------------------------------------------------------------- regiao viavel

OK = "OK"
TARIFA_ESGOTA_EXCEDENTE = "TARIFA_ESGOTA_EXCEDENTE"
SEM_VALOR_NA_GRADE = "SEM_VALOR_NA_GRADE"
MENSAGEM_SEM_PRECO = "Sem preço que beneficie as duas partes com esta tarifa"


@dataclass(frozen=True)
class RegiaoViavel:
    """Faixa de principal (Q x P, BRL) em que comprador e vendedor ganham estritamente."""

    codigo: str
    motivo: str
    piso_vendedor: Decimal              # V*: principal deve ser > V*
    teto_comprador: Decimal             # B* - F: principal deve ser < B* - F
    principal_min: Optional[Decimal]    # menor centavo > V*
    principal_max: Optional[Decimal]    # maior centavo < B* - F
    preco_min_continuo: Decimal         # V*/Q (exclusivo)
    preco_max_continuo: Decimal         # (B* - F)/Q (exclusivo)

    @property
    def viavel(self) -> bool:
        return self.codigo == OK


def regiao_viavel(reserva_comprador: Numero, reserva_vendedor: Numero, F: Numero, Q: Numero) -> RegiaoViavel:
    """Intervalo de principais executaveis em centavos (``feasible_region``).

    Ganho estrito: ``V* < Q P < B* - F``. Devolve o menor centavo acima do piso do vendedor e o
    maior abaixo do teto do comprador ja liquido da tarifa. Codigos: ``OK``,
    ``TARIFA_ESGOTA_EXCEDENTE`` (``B* - F <= V*``: intervalo continuo vazio) e
    ``SEM_VALOR_NA_GRADE`` (intervalo continuo nao vazio sem nenhum centavo dentro).
    """
    Bs, Vs, F, Q = D(reserva_comprador, "B*"), D(reserva_vendedor, "V*"), D(F, "F"), _q(Q)
    if F < 0:
        raise ValueError("F (taxa) nao pode ser negativa")
    teto = Bs - F
    with contexto():
        p_min_c, p_max_c = Vs / Q, teto / Q
        cent_min = (Vs / CENT).to_integral_value(rounding="ROUND_FLOOR") * CENT + CENT
        cent_max = (teto / CENT).to_integral_value(rounding="ROUND_CEILING") * CENT - CENT
    if teto <= Vs:
        return RegiaoViavel(TARIFA_ESGOTA_EXCEDENTE, f"{MENSAGEM_SEM_PRECO}: B* − F ≤ V*.",
                            Vs, teto, None, None, p_min_c, p_max_c)
    if cent_min > cent_max:
        return RegiaoViavel(SEM_VALOR_NA_GRADE, f"{MENSAGEM_SEM_PRECO}: nenhum centavo na faixa.",
                            Vs, teto, None, None, p_min_c, p_max_c)
    return RegiaoViavel(OK, "Faixa executável não vazia.", Vs, teto, cent_min, cent_max, p_min_c, p_max_c)


feasible_region = regiao_viavel  # nome usado na analise economica (secao 8)


# --------------------------------------------------------------------------- memoria


@dataclass(frozen=True)
class LinhaMemoria:
    """Uma linha da memoria de calculo: o que e, como se calcula e quanto deu."""

    chave: str
    descricao: str
    formula: str
    substituicao: str
    valor: Optional[Decimal]
    unidade: str  # "BRL", "BRL/unidade", "fracao", "unidades"

    def valor_formatado(self) -> str:
        if self.valor is None:
            return "não calculado"
        if self.unidade == "BRL":
            return fmt_brl(self.valor)
        if self.unidade == "BRL/unidade":
            return f"R$ {fmt_preco(self.valor)}"
        if self.unidade == "fracao":
            return fmt_pct(self.valor)
        return fmt_num(self.valor, 6).rstrip("0").rstrip(",")


@dataclass
class MemoriaCalculo:
    """Resultado de :func:`quote`: linhas da memoria, resultados e avisos."""

    linhas: list[LinhaMemoria]
    resultados: dict[str, Optional[Decimal]]
    avisos: list[str] = field(default_factory=list)

    def __getitem__(self, chave: str) -> Optional[Decimal]:
        return self.resultados[chave]

    def para_dict(self) -> dict:
        """Estrutura serializavel (Decimal como string) para a interface."""
        return {
            "linhas": [
                {
                    "chave": l.chave,
                    "descricao": l.descricao,
                    "formula": l.formula,
                    "substituicao": l.substituicao,
                    "valor": None if l.valor is None else str(l.valor),
                    "valor_formatado": l.valor_formatado(),
                    "unidade": l.unidade,
                }
                for l in self.linhas
            ],
            "resultados": {k: None if v is None else str(v) for k, v in self.resultados.items()},
            "avisos": list(self.avisos),
        }

    def texto(self) -> str:
        """Memoria de calculo legivel, em portugues."""
        partes = ["Memória de cálculo (modelo fictício; valores em BRL)", ""]
        for l in self.linhas:
            partes.append(f"- {l.descricao}")
            partes.append(f"    {l.formula}")
            if l.substituicao:
                partes.append(f"    = {l.substituicao}")
            partes.append(f"    = {l.valor_formatado()}")
        if self.avisos:
            partes.append("")
            partes.append("Avisos:")
            partes.extend(f"- {a}" for a in self.avisos)
        return "\n".join(partes)


def quote(
    Q: Numero,
    canal: CanalDireto,
    P: Numero,
    F: Numero,
    *,
    custos_variaveis: Optional[Numero] = None,
    margem_primaria_perdida: Optional[Numero] = None,
    receita_novos_clientes: Optional[Numero] = None,
    reserva_comprador: Optional[Numero] = None,
    reserva_vendedor: Optional[Numero] = None,
    origem_reserva_vendedor: Optional[str] = None,
    moeda: str = "EUR",
) -> MemoriaCalculo:
    """Cotacao P2P com memoria de calculo completa (SPEC 6.1).

    Os tres parametros do contrafactual da instituicao sao opcionais; se algum faltar,
    a margem incremental **nao** e calculada (fica ``None``) e um aviso explica por que,
    em vez de apresentar a taxa bruta como lucro.

    ``u_b`` e ``u_v`` sao sempre medidos contra os precos do canal direto (B e V, SPEC 6.1).
    O bem-estar usa as alternativas *efetivas* ``B*`` (desembolso maximo do comprador) e
    ``V*`` (recebimento minimo do vendedor), que por padrao sao B e V. Se, no contrafactual,
    o comprador nao compraria no canal direto, informe ``reserva_comprador`` (ex.: o valor
    que ele atribui ao lote); se o vendedor esperaria (ex.: venda futura trazida a valor
    presente por :func:`glina_econ.discount.valor_venda_futura`), informe ``reserva_vendedor``
    e, opcionalmente, ``origem_reserva_vendedor`` para a memoria.
    """
    Q = _q(Q)
    P = D(P, "P")
    F = D(F, "F")
    if F < 0:
        raise ValueError("F (taxa) nao pode ser negativa")
    x, pb, pv, delta = canal.x, canal.preco_compra, canal.preco_recompra, canal.penalidade

    B = custo_compra_direta(Q, canal)
    V = valor_resgate_liquido(Q, canal)
    F = reais(F)
    QP = valor_p2p(Q, P)
    pago = QP + F
    u_b = vantagem_comprador(B, QP, F)
    u_v = vantagem_vendedor(QP, V)
    soma = u_b + u_v + F
    Bs = B if reserva_comprador is None else reais(D(reserva_comprador, "reserva_comprador"))
    Vs = V if reserva_vendedor is None else reais(D(reserva_vendedor, "reserva_vendedor"))
    g_b = Bs - QP - F
    g_v = QP - Vs

    def n(v: Decimal, c: int = 2) -> str:
        """Numero para a linha de substituicao; negativos entre parenteses."""
        return f"(−{fmt_num(-v, c)})" if v < 0 else fmt_num(v, c)

    p = fmt_preco
    qtd = n(Q, 6).rstrip("0").rstrip(",")
    linhas: list[LinhaMemoria] = []
    add = linhas.append

    add(LinhaMemoria("Q", f"Quantidade negociada ({moeda})", "Q", "", Q, "unidades"))
    add(LinhaMemoria("x", f"Cotação de referência (BRL/{moeda})", "x", "", x, "BRL/unidade"))
    if canal.origem == "spreads":
        add(LinhaMemoria("p_b", "Preço de compra direta", "p_b = x × (1 + s_b)",
                         f"{p(x)} × (1 + {fmt_pct(canal.s_b)})", pb, "BRL/unidade"))
        add(LinhaMemoria("p_v", "Preço de recompra", "p_v = x × (1 − s_v)",
                         f"{p(x)} × (1 − {fmt_pct(canal.s_v)})", pv, "BRL/unidade"))
    else:
        add(LinhaMemoria("p_b", "Preço de compra direta (cotado)", "p_b (informado)", "", pb, "BRL/unidade"))
        add(LinhaMemoria("s_b", "Spread de compra implícito (exibição)", "s_b = p_b / x − 1",
                         f"{p(pb)} / {p(x)} − 1", canal.s_b, "fracao"))
        add(LinhaMemoria("p_v", "Preço de recompra (cotado)", "p_v (informado)", "", pv, "BRL/unidade"))
        add(LinhaMemoria("s_v", "Spread de recompra implícito (exibição)", "s_v = 1 − p_v / x",
                         f"1 − {p(pv)} / {p(x)}", canal.s_v, "fracao"))
    add(LinhaMemoria("delta", "Penalidade de saída antecipada (fictícia)", "δ", "", delta, "fracao"))
    add(LinhaMemoria("B", "Custo de compra direta (alternativa do comprador)",
                     "B = Q × x × (1 + s_b) = Q × p_b", f"{qtd} × {p(pb)}",
                     B, "BRL"))
    add(LinhaMemoria("V", "Valor líquido de resgate (alternativa do vendedor)",
                     "V = Q × x × (1 − s_v) × (1 − δ) = Q × p_v × (1 − δ)",
                     f"{qtd} × {p(pv)} × (1 − {fmt_pct(delta)})", V, "BRL"))
    add(LinhaMemoria("P", "Preço P2P por unidade", "P", "", P, "BRL/unidade"))
    add(LinhaMemoria("F", "Taxa total cobrada do comprador", "F", "", F, "BRL"))
    add(LinhaMemoria("QP", "Valor recebido pelo vendedor", "Q × P",
                     f"{qtd} × {p(P)}", QP, "BRL"))
    add(LinhaMemoria("pago_comprador", "Total pago pelo comprador", "Q × P + F",
                     f"{n(QP)} + {n(F)}", pago, "BRL"))
    add(LinhaMemoria("u_b", "Vantagem do comprador (economia frente à compra direta)",
                     "u_b = B − Q × P − F", f"{n(B)} − {n(QP)} − {n(F)}", u_b, "BRL"))
    add(LinhaMemoria("u_v", "Vantagem do vendedor (ganho frente ao resgate)",
                     "u_v = Q × P − V", f"{n(QP)} − {n(V)}", u_v, "BRL"))
    add(LinhaMemoria("receita_bruta_instituicao", "Receita bruta da instituição (não é lucro)",
                     "F", "", F, "BRL"))
    add(LinhaMemoria("soma_vantagens", "Soma das vantagens antes de custos e contrafactual",
                     "u_b + u_v + F = B − V", f"{n(u_b)} + {n(u_v)} + {n(F)}", soma, "BRL"))
    if reserva_comprador is not None:
        add(LinhaMemoria("B*", "Desembolso máximo do comprador (alternativa efetiva)", "B*",
                         "informado", Bs, "BRL"))
        add(LinhaMemoria("g_b", "Ganho do comprador frente à alternativa efetiva",
                         "g_b = B* − Q × P − F", f"{n(Bs)} − {n(QP)} − {n(F)}", g_b, "BRL"))
    if reserva_vendedor is not None:
        add(LinhaMemoria("V*", "Recebimento mínimo do vendedor (alternativa efetiva)", "V*",
                         origem_reserva_vendedor or "informado", Vs, "BRL"))
        add(LinhaMemoria("g_v", "Ganho do vendedor frente à alternativa efetiva",
                         "g_v = Q × P − V*", f"{n(QP)} − {n(Vs)}", g_v, "BRL"))

    avisos: list[str] = []
    contrafactual = (custos_variaveis, margem_primaria_perdida, receita_novos_clientes)
    delta_m: Optional[Decimal]
    total: Optional[Decimal]
    if any(v is None for v in contrafactual):
        delta_m = None
        total = None
        avisos.append(
            "Margem incremental da instituição não calculada: informe custos variáveis, "
            "margem primária perdida e receita de novos clientes. A taxa bruta F não é lucro."
        )
        add(LinhaMemoria("margem_incremental", "Margem incremental da instituição vs. cenário sem P2P",
                         "ΔM = F − C_var − M_perdida + R_novos", "contrafactual não informado", None, "BRL"))
    else:
        c = reais(D(custos_variaveis, "custos_variaveis"))
        m = reais(D(margem_primaria_perdida, "margem_primaria_perdida"))
        r = reais(D(receita_novos_clientes, "receita_novos_clientes"))
        delta_m = margem_incremental_instituicao(F, c, m, r)
        total = g_b + g_v + delta_m
        add(LinhaMemoria("C_var", "Custos variáveis da operação P2P", "C_var", "", c, "BRL"))
        add(LinhaMemoria("M_perdida", "Margem primária perdida (contrafactual)", "M_perdida", "", m, "BRL"))
        add(LinhaMemoria("R_novos", "Receita incremental de novos clientes", "R_novos", "", r, "BRL"))
        add(LinhaMemoria("margem_incremental", "Margem incremental da instituição vs. cenário sem P2P",
                         "ΔM = F − C_var − M_perdida + R_novos",
                         f"{n(F)} − {n(c)} − {n(m)} + {n(r)}", delta_m, "BRL"))
        add(LinhaMemoria("excedente_total", "Excedente total vs. cenário sem P2P",
                         "g_b + g_v + ΔM (g = ganho frente à alternativa efetiva)",
                         f"{n(g_b)} + {n(g_v)} + {n(delta_m)}", total, "BRL"))
        if reserva_comprador is None or reserva_vendedor is None:
            avisos.append(
                "Excedente total supõe que, sem P2P, as alternativas efetivas seriam B (comprador) "
                "e V (vendedor). Se o contrafactual da margem diz o contrário, informe B* e V*."
            )
        if delta_m <= 0:
            avisos.append(
                "Neste cenário o P2P não é vantajoso para a instituição: a margem primária perdida "
                "e os custos superam a taxa e a receita de novos clientes."
            )
    if u_b <= 0:
        avisos.append("Comprador não ganha frente à compra direta (u_b ≤ 0).")
    if u_v <= 0:
        avisos.append("Vendedor não ganha frente ao resgate (u_v ≤ 0).")

    resultados: dict[str, Optional[Decimal]] = {
        "B": B, "V": V, "QP": QP, "F": F, "pago_comprador": pago,
        "recebido_vendedor": QP, "receita_bruta_instituicao": F,
        "u_b": u_b, "u_v": u_v, "soma_vantagens": soma,
        "B*": Bs, "V*": Vs, "g_b": g_b, "g_v": g_v,
        "margem_incremental": delta_m, "excedente_total": total,
    }
    return MemoriaCalculo(linhas, resultados, avisos)
