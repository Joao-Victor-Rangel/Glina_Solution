"""Equivalência da tarifa com o SecondaryMarket (Solidity) em centavos inteiros."""

import random
import re
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from glina_econ import twin
from glina_econ.twin import tarifa_contrato as tc

SOL = Path(__file__).resolve().parents[2] / "contracts" / "src" / "SecondaryMarket.sol"


def _solidity_fuzz(qty, price, bps):
    """Oráculo copiado de testFuzz_SettlementConservesBothTokens (contracts/test/Market.t.sol)."""
    gross = (qty * price + 99) // 100
    fee = (gross * bps + 9_999) // 10_000
    return gross, fee, fee * 10_000 > gross * 200


# (quantity, price, feeBps) -> (gross, fee, reversão), valores lidos de contracts/test/Market.t.sol
CASOS_SOLIDITY = [
    ((10_000, 585, 100), (58_500, 585, None)),          # test_SpecExample_HappyPath
    ((10_000, 585, 101), (58_500, 591, None)),          # test_Fee_RaisedAfterProposal (FeeAboveMax é do comprador)
    ((9, 585, 100), (53, 1, None)),                     # test_Fee_AndGross_RoundUp
    ((100, 600, 200), (600, 12, None)),                 # test_Fee_ExactGross_MaxBps
    ((1, 100, 200), (1, 1, "EffectiveFeeTooHigh")),     # test_Fee_NominalLimitWithOneCentGross
    ((100, 585, 200), (585, 12, "EffectiveFeeTooHigh")),  # test_Fee_RoundingRaisesEffectiveRate...
    ((10_000, 585, 0), (58_500, 0, None)),              # test_Fee_ZeroSkipsFeeLeg
]


@pytest.mark.parametrize(("entrada", "esperado"), CASOS_SOLIDITY)
def test_tabela_de_casos_dos_testes_solidity(entrada, esperado):
    qty, price, bps = entrada
    gross, fee, erro = esperado
    assert tc.bruto(qty, price) == gross
    assert tc.tarifa(gross, bps) == fee
    assert _solidity_fuzz(qty, price, bps) == (gross, fee, erro is not None)
    if erro:
        with pytest.raises(tc.EffectiveFeeTooHigh) as info:
            tc.cotar(qty, price, bps)
        assert (info.value.fee, info.value.gross) == (fee, gross)
    else:
        assert tc.cotar(qty, price, bps) == (gross, fee)


@pytest.mark.parametrize("bps", [0, 1, 100, 199, 200])
@pytest.mark.parametrize("gross", [1, 49, 50, 51, 99, 100, 101, 9_999, 10_000, 58_500])
def test_fronteiras_de_bruto_e_bps(gross, bps):
    fee = tc.tarifa(gross, bps)
    assert fee == -(-gross * bps // 10_000)
    assert tc.executavel(gross, bps) == (fee * 10_000 <= gross * 200)
    if bps == 0:
        assert fee == 0 and tc.executavel(gross, bps)
    elif gross < 50:
        assert not tc.executavel(gross, bps)  # tarifa mínima de 1 centavo passa de 2%
    if bps == 200:
        assert tc.executavel(gross, bps) == (gross % 50 == 0)


def test_bordas_49_50_51_explicitas():
    assert [tc.executavel(g, 1) for g in (49, 50, 51)] == [False, True, True]
    assert [tc.executavel(g, 199) for g in (49, 50, 51)] == [False, True, False]
    assert [tc.executavel(g, 200) for g in (49, 50, 51)] == [False, True, False]
    assert [tc.tarifa(58_500, b) for b in (0, 1, 199, 200)] == [0, 6, 1_165, 1_170]
    assert tc.bruto_minimo(0) == 1 and tc.bruto_minimo(1) == tc.bruto_minimo(200) == 50


def test_valores_grandes_e_reversoes_de_entrada():
    g = tc.UINT128_MAX
    assert tc.tarifa(g, 200) == -(-g * 200 // 10_000)
    assert tc.executavel(g, 200) == (g % 50 == 0)
    assert tc.executavel(g - g % 50, 200)
    assert tc.bruto(2**127, 100) == 2**127  # inteiro exato, sem float
    assert tc.bruto(2**127 + 1, 1) == 2**127 // 100 + 1  # ceil
    with pytest.raises(tc.AmountTooLarge):
        tc.bruto(2**127, 200)  # 2^128 passa de uint128
    with pytest.raises(tc.AmountTooLarge):
        tc.bruto(2**128, 100)
    with pytest.raises(tc.ZeroQuantity):
        tc.bruto(0, 585)
    with pytest.raises(tc.ZeroPrice):
        tc.bruto(100, 0)
    with pytest.raises(tc.FeeTooHigh):
        tc.tarifa(100, 201)
    with pytest.raises(tc.FeeTooHigh):
        tc.bps_de_fracao(0.12)  # C histórico: setFeeBps(1200) reverteria
    with pytest.raises(ValueError, match="malha"):
        tc.bps_de_fracao(0.00015)
    assert tc.bps_de_fracao(0.01) == 100 and tc.bps_de_fracao(0.02) == 200


def test_varredura_contra_o_oraculo_do_fuzz_solidity():
    rng = random.Random(20261128)
    for _ in range(20_000):
        qty, price, bps = rng.randint(1, 10**6), rng.randint(1, 10_000), rng.randint(0, 200)
        gross, fee, reverte = _solidity_fuzz(qty, price, bps)
        assert tc.bruto(qty, price) == gross and tc.tarifa(gross, bps) == fee
        assert tc.executavel(gross, bps) == (not reverte)


@pytest.mark.parametrize("campo", ["quantidade", "preco", "bruto"])
def test_cotar_fronteiras_uint128(campo):
    m = tc.UINT128_MAX
    if campo == "quantidade":
        assert tc.cotar(m, 1, 0) == ((m + 99) // 100, 0)
        fora_do_limite = (m + 1, 1)
    elif campo == "preco":
        assert tc.cotar(1, m, 0) == ((m + 99) // 100, 0)
        fora_do_limite = (1, m + 1)
    else:
        assert tc.cotar(100, m, 0) == (m, 0)
        fora_do_limite = (2**127, 200)  # bruto = m + 1, operandos dentro do limite
    with pytest.raises(tc.AmountTooLarge):
        tc.cotar(*fora_do_limite, 0)


def test_busca_de_bruto_respeita_os_limites_uint128():
    m = tc.UINT128_MAX
    assert tc.teto_principal(1, m + 1, 0) == m
    assert tc.principal_bilateral(1, m + 2, m, 0, .5) is None
    assert tc.principal_bilateral(1, m + 2, m - 1, 0, .5) == (m, 0)
    assert tc.teto_principal(1, 2 * m, 200) == m - m % 50
    maior_lote = m // 100
    assert tc.teto_principal(maior_lote, maior_lote, 0) == maior_lote
    assert tc.teto_principal(maior_lote + 1, maior_lote + 1, 0) is None


def _teto_ingenuo(lote, limite, bps):
    validos = [lote * k for k in range(1, limite // lote + 1)
               if lote * k + tc.tarifa(lote * k, bps) <= limite and tc.executavel(lote * k, bps)]
    return max(validos, default=None)


def test_teto_principal_coincide_com_busca_exaustiva():
    rng = random.Random(7)
    for _ in range(600):
        lote, bps = rng.choice([1, 3, 10, 30, 100]), rng.choice([0, 1, 7, 100, 150, 199, 200])
        limite = rng.randint(-5, 3_000)
        assert tc.teto_principal(lote, limite, bps) == _teto_ingenuo(lote, limite, bps)
    assert tc.teto_centavo(30, 100) == 29 and tc.teto_principal(1, 30, 100) is None


def test_principal_bilateral_e_otimo_na_malha_executavel():
    rng = random.Random(11)
    vistos = 0
    for _ in range(400):
        lote, bps = rng.choice([1, 10, 30, 100]), rng.choice([0, 1, 100, 199, 200])
        rv = rng.randint(0, 2_000)
        rb = rv + rng.randint(0, 400)
        theta = rng.choice([0.25, 0.5, 0.75])
        acordo = tc.principal_bilateral(lote, rb, rv, bps, theta)
        candidatos = [lote * k for k in range(1, rb // lote + 1)
                      if rv + 1 <= lote * k and lote * k + tc.tarifa(lote * k, bps) <= rb - 1
                      and tc.executavel(lote * k, bps)]
        if not candidatos:
            assert acordo is None
            continue
        vistos += 1
        g, fee = acordo
        assert g in candidatos and fee == tc.tarifa(g, bps)
        assert rb - (g + fee) >= 1 and g - rv >= 1  # ganhos estritos

        def desvio(x):
            return abs((x - rv) - Decimal(str(theta)) * (rb - rv - tc.tarifa(x, bps)))
        assert (desvio(g), g) == min((desvio(x), x) for x in candidatos)
    assert vistos > 100


@pytest.mark.skipif(not SOL.exists(), reason="contratos fora desta cópia")
def test_regras_lidas_do_solidity_continuam_as_mesmas():
    fonte = SOL.read_text(encoding="utf-8")
    assert re.search(r"MAX_FEE_BPS\s*=\s*200;", fonte)
    assert re.search(r"BPS\s*=\s*10_000;", fonte)
    assert "Math.mulDiv(quantity, price, 10 ** uint256(asset.decimals()), Math.Rounding.Ceil)" in fonte
    assert "Math.mulDiv(gross, feeBps, BPS, Math.Rounding.Ceil)" in fonte
    assert "if (fee * BPS > gross * MAX_FEE_BPS) revert EffectiveFeeTooHigh(fee, gross);" in fonte


# ------------------------------------------------------------------ simulador


def _par(quantidade=1, comprador=40, vendedor=10):
    return (twin.Agente("b", "compra", quantidade, horizonte=1, paciencia=1, reserva=comprador,
                        preferencia=Decimal(0), custo_espera=0),
            twin.Agente("v", "venda", quantidade, horizonte=1, paciencia=1, reserva=vendedor,
                        preferencia=Decimal(0), custo_espera=0))


def test_simulador_bloqueia_par_cujo_bruto_supera_uint128():
    config = twin.Config(periodos=1, paciencia_max=1, chegada_potencial=0, spread_compra=.1,
                         spread_venda=.1, penalidade=0, custo_primario_brl=0, custo_p2p_brl=0)
    x = Decimal("1e36")
    entrada = twin.Entrada(1, (x, x), (_par(quantidade=10, comprador=2 * 10**39, vendedor=0),))
    with localcontext() as ctx:
        ctx.prec = 80
        resultado = twin.simular(config, entrada, tarifa_bps=0)
    assert resultado.metricas["volume_p2p_eur"] == 0
    assert all(e.canal == "primario" for e in resultado.execucoes.values())


@pytest.mark.parametrize("campo", ["quantidade", "preco_e_bruto"])
def test_simulador_executa_pares_nas_fronteiras_uint128(campo):
    m = tc.UINT128_MAX
    config = twin.Config(periodos=1, paciencia_max=1, chegada_potencial=0, spread_compra=.4,
                         spread_venda=.4, penalidade=0, custo_primario_brl=0, custo_p2p_brl=0)
    with localcontext() as ctx:
        ctx.prec = 80
        if campo == "quantidade":
            q, x, piso, bruto = m // 100, Decimal(".01"), 0, m // 100
        else:
            q, x, piso, bruto = 1, Decimal(m + 1).scaleb(-2), m - 1, m
        entrada = twin.Entrada(1, (x, x), (_par(q, comprador=2 * m, vendedor=piso),))
        resultado = twin.simular(config, entrada, tarifa_bps=0)
    assert resultado.metricas["volume_p2p_eur"] == q
    assert resultado.execucoes["v"].valor == bruto
    assert tc.cotar(100 * q, bruto // q, 0) == (bruto, 0)


def test_simulador_aceita_tarifa_sobre_bruto_maior_que_folga_nominal():
    config = twin.Config(periodos=1, paciencia_max=1, chegada_potencial=0, spread_compra=0,
                         spread_venda=.0199, penalidade=0, custo_primario_brl=0, custo_p2p_brl=0)
    x = Decimal(100)
    entrada = twin.Entrada(1, (x, x), (_par(quantidade=100, comprador=1_100_000, vendedor=0),))
    resultado = twin.simular(config, entrada, tarifa_bps=200)
    assert resultado.metricas["volume_p2p_eur"] == 100
    assert resultado.execucoes["v"].valor == 980_200
    assert resultado.execucoes["b"].valor == 980_200 + 19_604
    assert twin.simular(config, entrada, .02).metricas["volume_p2p_eur"] == 0


def test_bruto_abaixo_de_50_centavos_nao_negocia_com_tarifa_positiva():
    """1 unidade a 0,30 BRL: a faixa de bruto viável fica abaixo de 50 centavos."""
    config = twin.Config(periodos=1, paciencia_max=1, chegada_potencial=0, spread_compra=1/30,
                         spread_venda=1/30, penalidade=0.05, custo_primario_brl=0, custo_p2p_brl=0)
    entrada = twin.Entrada(1, (Decimal("0.3"), Decimal("0.3")), (_par(),))
    legado = twin.simular(config, entrada, 0.0001)  # R09 arredonda a tarifa para zero
    livre = twin.simular(config, entrada, tarifa_bps=0)
    bloqueado = twin.simular(config, entrada, tarifa_bps=1)
    assert legado.metricas["volume_p2p_eur"] == 1
    assert livre.metricas["volume_p2p_eur"] == 1 and livre.metricas["receita_tarifa_brl"] == 0
    assert bloqueado.metricas["volume_p2p_eur"] == 0
    assert bloqueado.metricas["pares_bloqueados_contrato"] >= 1
    assert all(e.canal == "primario" for e in bloqueado.execucoes.values())


@pytest.mark.parametrize("bps", [1, 100, 199, 200])
def test_toda_execucao_p2p_do_simulador_passa_no_contrato(bps):
    config = twin.Config(periodos=8)
    resultado = twin.simular(config, twin.gerar_entrada(config, 5), tarifa_bps=bps)
    m = resultado.metricas
    vendas = {i: e for i, e in resultado.execucoes.items() if e.canal == "p2p" and i.startswith("2-")}
    compras = {i: e for i, e in resultado.execucoes.items() if e.canal == "p2p" and not i.startswith("2-")}
    assert vendas and len(vendas) == len(compras) == m["negocios_p2p"]
    for e in vendas.values():
        assert e.valor % e.quantidade == 0  # preço inteiro em centavos por unidade
        assert tc.cotar(100 * e.quantidade, e.valor // e.quantidade, bps) == (
            e.valor, tc.tarifa(e.valor, bps))
    tarifas = sum(tc.tarifa(e.valor, bps) for e in vendas.values())
    assert sum(e.valor for e in compras.values()) == sum(e.valor for e in vendas.values()) + tarifas
    assert m["receita_tarifa_brl"] == tarifas / 100
    assert m["tarifa_efetiva_max_fracao"] <= 0.02
    assert m["tarifa_bps"] == bps


def test_simulador_recusa_tarifa_acima_do_teto_e_preserva_regra_r09():
    config = twin.Config(periodos=3)
    entrada = twin.gerar_entrada(config, 3)
    with pytest.raises(tc.FeeTooHigh):
        twin.simular(config, entrada, tarifa_bps=201)
    with pytest.raises(ValueError, match="não ambos"):
        twin.simular(config, entrada, 0.01, tarifa_bps=100)
    assert "tarifa_bps" not in twin.simular(config, entrada, 0.01).metricas
