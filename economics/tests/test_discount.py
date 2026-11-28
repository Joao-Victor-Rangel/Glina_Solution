from decimal import Decimal

import pytest

from glina_econ.discount import (
    decompor_desagio,
    fator_desconto,
    forward_paridade_coberta,
    prazo_em_anos,
    taxa_equivalente,
    valor_presente,
    valor_presente_moeda_estrangeira,
)

# referencias calculadas no contexto padrao do teste (28 digitos): tolerancia 1e-24
TOL = Decimal("1e-24")


def test_valor_presente_calculado_a_mao():
    assert valor_presente(1100, "0.10", 1) == Decimal(1000)
    assert valor_presente(1210, "0.10", 2) == Decimal(1000)
    assert valor_presente(500, "0.10", 0) == Decimal(500)
    # T fracionario: 1000 / 1,21^0,5 = 1000 / 1,1
    assert abs(valor_presente(1000, "0.21", "0.5") - Decimal(1000) / Decimal("1.1")) < TOL
    # taxa negativa (> -100%) e valida: VP > nominal
    assert valor_presente(99, "-0.01", 1) == Decimal(100)


def test_base_temporal_consistente():
    # 21% ao ano equivale a 10% ao semestre; 1 ano = 2 semestres
    r_sem = taxa_equivalente("0.21", 1, 2)
    assert abs(r_sem - Decimal("0.1")) < TOL
    assert abs(valor_presente(1210, r_sem, 2) - valor_presente(1210, "0.21", 1)) < TOL
    assert prazo_em_anos(126, "du252") == Decimal("0.5")
    assert prazo_em_anos(73, "dc365") == Decimal("0.2")
    assert abs(fator_desconto("0.1", 1) - Decimal(1) / Decimal("1.1")) < TOL


def test_paridade_coberta_calculada_a_mao():
    # 6 x 1,10 / 1,03 = 6,6 / 1,03 = 6,40776699029126...
    f = forward_paridade_coberta(6, "0.10", "0.03", 1)
    assert abs(f - Decimal("6.6") / Decimal("1.03")) < TOL
    assert str(f).startswith("6.407766990291262")
    assert forward_paridade_coberta(6, "0.10", "0.03", 0) == Decimal(6)
    # 2 anos: 6 x 1,21 / 1,0609
    assert abs(forward_paridade_coberta(6, "0.10", "0.03", 2) - Decimal("7.26") / Decimal("1.0609")) < TOL


def test_paridade_sem_dupla_contagem():
    # VP em BRL do forward descontado a r_BRL == Q x / (1 + r_FX)^T, para qualquer r_BRL
    Q, x, r_fx, T = 100, 6, "0.03", "1.5"
    alvo = valor_presente_moeda_estrangeira(Q, x, r_fx, T)
    for r_brl in ("0", "0.05", "0.1375"):
        f = forward_paridade_coberta(x, r_brl, r_fx, T)
        assert abs(valor_presente(Q * f, r_brl, T) - alvo) < TOL


def test_decomposicao_calculada_a_mao():
    d = decompor_desagio(1100, "0.10", 1, spread="0.02", penalidade="0.05")
    assert d.valor_presente == Decimal("1000.00")
    assert d.desagio_temporal == Decimal("100.00")
    assert d.spread_comercial == Decimal("20.00")  # 2% de 1000
    assert d.apos_spread == Decimal("980.00")
    assert d.penalidade == Decimal("49.00")  # 5% de 980, nao de 1000 nem de 1100
    assert d.liquido == Decimal("931.00")
    assert d.total_desagio + d.liquido == d.nominal


@pytest.mark.parametrize("M,r,T,s,p", [("1234.56", "0.1375", "0.73", "0.0123", "0.031"),
                                       ("0.07", "0.5", "3", "0.5", "0.5"), ("999999.99", "-0.02", "2", "0", "0.1")])
def test_decomposicao_fecha_ao_centavo(M, r, T, s, p):
    d = decompor_desagio(M, r, T, s, p)
    assert d.desagio_temporal + d.spread_comercial + d.penalidade + d.liquido == d.nominal
    exato = decompor_desagio(M, r, T, s, p, arredondar=False)
    assert abs(exato.total_desagio + exato.liquido - exato.nominal) < TOL


def test_sem_tempo_nao_ha_desagio_temporal():
    d = decompor_desagio("551", 0, 0, spread=0, penalidade="0.05")
    assert d.desagio_temporal == 0 and d.penalidade == Decimal("27.55")


@pytest.mark.parametrize("chamada", [
    lambda: valor_presente(100, -1, 1),
    lambda: valor_presente(100, "-1.5", 1),
    lambda: valor_presente(100, "0.1", -1),
    lambda: forward_paridade_coberta(0, "0.1", "0.1", 1),
    lambda: forward_paridade_coberta(6, "0.1", -1, 1),
    lambda: decompor_desagio(100, "0.1", 1, spread=1),
    lambda: decompor_desagio(100, "0.1", 1, penalidade="-0.01"),
    lambda: decompor_desagio(-1, "0.1", 1),
    lambda: prazo_em_anos(10, "dc366"),
    lambda: taxa_equivalente("0.1", 0, 12),
    lambda: valor_presente("NaN", "0.1", 1),
])
def test_entradas_invalidas(chamada):
    with pytest.raises(ValueError):
        chamada()
