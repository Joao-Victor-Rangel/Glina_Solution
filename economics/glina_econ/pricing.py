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
    """
    F = D(F, "F")
    c = D(custos_variaveis, "custos_variaveis")
    m = D(margem_primaria_perdida, "margem_primaria_perdida")
    r = D(receita_novos_clientes, "receita_novos_clientes")
    for nome, v in (("custos_variaveis", c), ("margem_primaria_perdida", m), ("receita_novos_clientes", r)):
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
    moeda: str = "EUR",
) -> MemoriaCalculo:
    """Cotacao P2P com memoria de calculo completa (SPEC 6.1).

    Os tres parametros do contrafactual da instituicao sao opcionais; se algum faltar,
    a margem incremental **nao** e calculada (fica ``None``) e um aviso explica por que,
    em vez de apresentar a taxa bruta como lucro.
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
        total = u_b + u_v + delta_m
        add(LinhaMemoria("C_var", "Custos variáveis da operação P2P", "C_var", "", c, "BRL"))
        add(LinhaMemoria("M_perdida", "Margem primária perdida (contrafactual)", "M_perdida", "", m, "BRL"))
        add(LinhaMemoria("R_novos", "Receita incremental de novos clientes", "R_novos", "", r, "BRL"))
        add(LinhaMemoria("margem_incremental", "Margem incremental da instituição vs. cenário sem P2P",
                         "ΔM = F − C_var − M_perdida + R_novos",
                         f"{n(F)} − {n(c)} − {n(m)} + {n(r)}", delta_m, "BRL"))
        add(LinhaMemoria("excedente_total", "Excedente total vs. cenário sem P2P",
                         "u_b + u_v + ΔM", f"{n(u_b)} + {n(u_v)} + {n(delta_m)}", total, "BRL"))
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
        "margem_incremental": delta_m, "excedente_total": total,
    }
    return MemoriaCalculo(linhas, resultados, avisos)
