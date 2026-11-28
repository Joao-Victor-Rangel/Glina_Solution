"""Regras de bruto e tarifa do ``SecondaryMarket`` reproduzidas em centavos inteiros.

Fonte: ``contracts/src/SecondaryMarket.sol`` (somente leitura).

* ``gross = ceil(quantity * price / 10^decimals)``, com ``quantity`` em unidades mínimas do
  ativo (2 casas) e ``price`` em centavos de BRL por unidade inteira do ativo;
  quantidade e preço entram como ``uint128``. O bruto acima de ``uint128`` reverte com
  ``AmountTooLarge``.
* ``fee = ceil(gross * feeBps / 10_000)``, com ``0 <= feeBps <= MAX_FEE_BPS = 200``
  (``FeeTooHigh`` no construtor e em ``setFeeBps``).
* ``fee * 10_000 > gross * 200`` reverte com ``EffectiveFeeTooHigh`` na proposta e no aceite.
* O comprador paga ``gross + fee``; o vendedor recebe ``gross``.

Consequências que o simulador herda: com ``feeBps > 0`` a tarifa mínima é 1 centavo, então
``gross < 50`` centavos sempre reverte; com ``feeBps = 200`` só passam brutos múltiplos de 50
centavos; um lote de ``q`` unidades inteiras só tem brutos múltiplos de ``q`` centavos
(o preço é um inteiro de centavos por unidade).
"""

from decimal import Decimal

BPS = 10_000
MAX_FEE_BPS = 200
DECIMAIS_ATIVO = 2
ESCALA_ATIVO = 10**DECIMAIS_ATIVO
UINT128_MAX = 2**128 - 1
LOTE_MAXIMO = UINT128_MAX // ESCALA_ATIVO


class ReversaoContrato(ValueError):
    """Operação que o contrato reverteria. O nome da subclasse segue o erro em Solidity."""


class FeeTooHigh(ReversaoContrato):
    pass


class EffectiveFeeTooHigh(ReversaoContrato):
    def __init__(self, fee, gross):
        super().__init__(f"EffectiveFeeTooHigh(fee={fee}, gross={gross})")
        self.fee, self.gross = fee, gross


class ZeroQuantity(ReversaoContrato):
    pass


class ZeroPrice(ReversaoContrato):
    pass


class AmountTooLarge(ReversaoContrato):
    pass


def _ceil_div(a: int, b: int) -> int:
    return -(-a // b)


def _inteiro(nome, valor):
    if type(valor) is not int or valor < 0:
        raise ValueError(f"{nome} deve ser inteiro >= 0")


def _uint128(nome, valor):
    _inteiro(nome, valor)
    if valor > UINT128_MAX:
        raise AmountTooLarge(f"{nome} excede uint128")


def validar_bps(fee_bps: int) -> int:
    _inteiro("fee_bps", fee_bps)
    if fee_bps > MAX_FEE_BPS:
        raise FeeTooHigh(f"FeeTooHigh({fee_bps}, {MAX_FEE_BPS})")
    return fee_bps


def bps_de_fracao(fracao) -> int:
    """Converte fração (0.01 = 1%) em bps inteiros. Recusa frações fora da malha de 1 bp."""
    valor = Decimal(str(fracao)) * BPS
    if valor != valor.to_integral_value() or valor < 0:
        raise ValueError(f"tarifa {fracao} não cabe na malha inteira de bps")
    return validar_bps(int(valor))


def bruto(quantidade: int, preco: int, decimais: int = DECIMAIS_ATIVO) -> int:
    """Helper aritmético ``_gross``: ceil(quantity * price / 10^decimals), com teto no bruto."""
    _inteiro("quantidade", quantidade)
    _inteiro("preco", preco)
    if quantidade == 0:
        raise ZeroQuantity("ZeroQuantity")
    if preco == 0:
        raise ZeroPrice("ZeroPrice")
    g = _ceil_div(quantidade * preco, 10**decimais)
    if g > UINT128_MAX:
        raise AmountTooLarge("AmountTooLarge")
    return g


def tarifa(gross: int, fee_bps: int) -> int:
    """``_fee``: ceil(gross * feeBps / 10_000)."""
    _inteiro("gross", gross)
    return _ceil_div(gross * validar_bps(fee_bps), BPS)


def checar_tarifa_efetiva(gross: int, fee: int) -> None:
    """``_checkEffectiveFee``: compara em inteiros, sem arredondar o teto."""
    if fee * BPS > gross * MAX_FEE_BPS:
        raise EffectiveFeeTooHigh(fee, gross)


def executavel(gross: int, fee_bps: int) -> bool:
    """True se o bruto positivo cabe em uint128 e passa no teto efetivo."""
    return 0 < gross <= UINT128_MAX and tarifa(gross, fee_bps) * BPS <= gross * MAX_FEE_BPS


def cotar(quantidade: int, preco: int, fee_bps: int, decimais: int = DECIMAIS_ATIVO):
    """(gross, fee) após validar entradas do ABI, bruto e tarifa de uma proposta."""
    validar_bps(fee_bps)
    _uint128("quantidade", quantidade)
    _uint128("preco", preco)
    g = bruto(quantidade, preco, decimais)
    f = tarifa(g, fee_bps)
    checar_tarifa_efetiva(g, f)
    return g, f


def bruto_minimo(fee_bps: int) -> int:
    """Menor bruto executável: 1 centavo sem tarifa, 50 centavos com qualquer tarifa positiva."""
    return 1 if validar_bps(fee_bps) == 0 else 50


# ---------------------------------------------------------------- lotes do simulador
# Lote de ``lote`` unidades inteiras: quantity = 100 * lote e gross = lote * preco.


def _maior_k(passo, limite_total, fee_bps):
    """Maior ``k`` com ``passo*k + fee(passo*k) <= limite_total`` (função crescente em k)."""
    k = max(0, limite_total) * BPS // ((BPS + fee_bps) * passo)
    while (k + 1) * passo + tarifa((k + 1) * passo, fee_bps) <= limite_total:
        k += 1
    while k > 0 and k * passo + tarifa(k * passo, fee_bps) > limite_total:
        k -= 1
    return k


def teto_principal(lote: int, limite_total: int, fee_bps: int):
    """Maior bruto executável ``lote * k`` com ``gross + fee <= limite_total`` (None se não há)."""
    if type(lote) is not int or lote <= 0:
        raise ValueError("lote deve ser inteiro positivo")
    validar_bps(fee_bps)
    if lote > LOTE_MAXIMO:
        return None
    # Com lote >= 1, o teto de bruto também limita o preço unitário k a uint128.
    k = min(UINT128_MAX // lote, _maior_k(lote, limite_total, fee_bps))
    while k > 0 and not executavel(lote * k, fee_bps):
        k -= 1
    return lote * k if k > 0 else None


def teto_centavo(limite_total: int, fee_bps: int):
    """Referência sem as regras do contrato: malha de 1 centavo e sem teto efetivo."""
    k = _maior_k(1, limite_total, validar_bps(fee_bps))
    return k if k > 0 else None


def principal_bilateral(lote: int, reserva_comprador: int, reserva_vendedor: int,
                        fee_bps: int, peso_vendedor: float):
    """Bruto executável que reparte ``W - fee`` com peso ``theta`` do vendedor.

    Ganhos estritos: comprador paga ``gross + fee <= reserva_comprador - 1`` e o vendedor
    recebe ``gross >= reserva_vendedor + 1``. O alvo é ``gross - V* = theta (B* - V* - fee)``,
    a mesma divisão de ``bargaining.preco_bilateral``, com a tarifa calculada sobre o bruto.
    O desvio ``d(k)`` é estritamente crescente em ``k``; escolhe o ``k`` executável de menor
    ``|d|`` e, em empate, o menor bruto. Devolve ``(gross, fee)`` ou None.
    """
    teto = teto_principal(lote, reserva_comprador - 1, fee_bps)
    k_lo = max(1, reserva_vendedor // lote + 1)
    if teto is None or teto // lote < k_lo:
        return None
    k_hi = teto // lote
    theta = Decimal(str(peso_vendedor))

    def desvio(k):
        g = lote * k
        return (g - reserva_vendedor) - theta * (reserva_comprador - reserva_vendedor - tarifa(g, fee_bps))

    if desvio(k_lo) > 0:
        corte = k_lo - 1
    else:  # maior k com desvio <= 0
        a, b = k_lo, k_hi
        while a < b:
            meio = (a + b + 1) // 2
            if desvio(meio) <= 0:
                a = meio
            else:
                b = meio - 1
        corte = a
    candidatos = []
    k = corte
    while k >= k_lo and not executavel(lote * k, fee_bps):
        k -= 1
    if k >= k_lo:
        candidatos.append(k)
    k = corte + 1
    while k <= k_hi and not executavel(lote * k, fee_bps):
        k += 1
    if k <= k_hi:
        candidatos.append(k)
    melhor = min(candidatos, key=lambda k: (abs(desvio(k)), k))
    g = lote * melhor
    return g, tarifa(g, fee_bps)
