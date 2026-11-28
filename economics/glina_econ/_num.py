"""Utilitarios numericos compartilhados (Decimal, arredondamento e formatacao pt-BR).

Politica de numeros do pacote:

* Valores monetarios e precos sao ``decimal.Decimal``. ``float`` e aceito na entrada
  apenas por conveniencia e e convertido pela sua representacao decimal mais curta
  (``repr``), de modo que ``0.1`` vira ``Decimal('0.1')`` e nao ``0.1000000000000000055...``.
* Os calculos internos usam contexto decimal com 50 digitos significativos.
* Valores em reais sao arredondados ao centavo **no momento em que viram uma perna
  monetaria** (B, V, Q*P, F, custos), com ``ROUND_HALF_EVEN`` (arredondamento bancario).
  As vantagens sao diferencas de pernas ja arredondadas, logo fecham ao centavo e a
  conservacao ``pago pelo comprador = recebido pelo vendedor + taxa`` e exata.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation, localcontext
from typing import Union

Numero = Union[Decimal, int, float, str]

CENTAVO = Decimal("0.01")
PRECISAO = 50


def contexto():
    """Contexto decimal local com precisao alta (usar em ``with contexto():``)."""
    return localcontext(prec=PRECISAO)


def D(valor: Numero, nome: str = "valor") -> Decimal:
    """Converte ``valor`` para ``Decimal`` finito, com mensagem de erro em portugues."""
    if isinstance(valor, bool):
        raise TypeError(f"{nome}: booleano nao e numero")
    try:
        if isinstance(valor, Decimal):
            d = valor
        elif isinstance(valor, int):
            d = Decimal(valor)
        elif isinstance(valor, float):
            d = Decimal(repr(valor))
        elif isinstance(valor, str):
            d = Decimal(valor.strip())
        else:
            raise TypeError(f"{nome}: tipo nao suportado ({type(valor).__name__})")
    except InvalidOperation as exc:
        raise ValueError(f"{nome}: numero invalido ({valor!r})") from exc
    if not d.is_finite():
        raise ValueError(f"{nome}: precisa ser finito (recebido {valor!r})")
    return d


def reais(valor: Decimal) -> Decimal:
    """Arredonda um valor em reais ao centavo (ROUND_HALF_EVEN)."""
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_EVEN)


def fmt_num(valor: Decimal | None, casas: int = 2) -> str:
    """Formata no padrao brasileiro: milhar com ponto e decimal com virgula."""
    if valor is None:
        return "n/d"
    q = Decimal(1).scaleb(-casas)
    texto = f"{valor.quantize(q, rounding=ROUND_HALF_EVEN):,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_brl(valor: Decimal | None) -> str:
    if valor is None:
        return "n/d"
    if valor < 0:
        return f"−R$ {fmt_num(-valor, 2)}"
    return f"R$ {fmt_num(valor, 2)}"


def fmt_pct(valor: Decimal | None, casas: int = 4) -> str:
    """Formata fracao como percentual, removendo zeros a direita (0.05 -> '5%')."""
    if valor is None:
        return "n/d"
    texto = fmt_num(valor * 100, casas)
    if "," in texto:
        texto = texto.rstrip("0").rstrip(",")
    return f"{texto}%"


def fmt_preco(valor: Decimal | None, casas: int | None = None) -> str:
    """Preco por unidade, no minimo duas decimais.

    ``casas=None`` mostra todas as decimais significativas do valor (ate 10), para que a
    linha de substituicao reproduza a conta; dizimas sao cortadas em 10 casas.
    """
    if valor is None:
        return "n/d"
    if casas is None:
        expo = valor.normalize().as_tuple().exponent
        casas = min(10, max(2, -expo if isinstance(expo, int) else 2))
    texto = fmt_num(valor, casas)
    inteiro, _, frac = texto.partition(",")
    frac = frac.rstrip("0")
    if len(frac) < 2:
        frac = frac.ljust(2, "0")
    return f"{inteiro},{frac}"
