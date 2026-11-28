import json
from decimal import Decimal

import pytest

from glina_econ.pricing import (
    CanalDireto,
    custo_compra_direta,
    margem_incremental_instituicao,
    margem_primaria_contrafactual,
    quote,
    valor_resgate_liquido,
)


@pytest.fixture
def canal():
    # SPEC 6.1: x=6, compra direta 6,20, recompra 5,80, penalidade 5%
    return CanalDireto.de_precos(x=6, preco_compra="6.20", preco_recompra="5.80", delta="0.05")


def test_exemplo_spec_6_1_numero_a_numero(canal):
    m = quote(100, canal, P="5.85", F="5.85")
    assert m["B"] == Decimal("620.00")
    assert m["V"] == Decimal("551.00")
    assert m["QP"] == Decimal("585.00")
    assert m["recebido_vendedor"] == Decimal("585.00")
    assert m["pago_comprador"] == Decimal("590.85")
    assert m["u_b"] == Decimal("29.15")  # economia do comprador
    assert m["u_v"] == Decimal("34.00")  # ganho do vendedor acima do resgate
    assert m["receita_bruta_instituicao"] == Decimal("5.85")
    assert m["soma_vantagens"] == Decimal("69.00")
    # sem contrafactual a margem incremental nao e calculada (taxa bruta nao e lucro)
    assert m["margem_incremental"] is None
    assert any("não é lucro" in a for a in m.avisos)


def test_memoria_texto_em_portugues_com_formulas(canal):
    texto = quote(100, canal, "5.85", "5.85").texto()
    for trecho in ("B = Q × x × (1 + s_b)", "u_b = B − Q × P − F", "u_v = Q × P − V",
                   "R$ 620,00", "R$ 551,00", "R$ 590,85", "R$ 29,15", "R$ 34,00", "R$ 69,00",
                   "100 × 5,80 × (1 − 5%)"):
        assert trecho in texto, trecho


def test_memoria_serializavel(canal):
    d = quote(100, canal, "5.85", "5.85").para_dict()
    json.dumps(d)
    assert d["resultados"]["pago_comprador"] == "590.85"
    assert all({"formula", "valor", "descricao"} <= set(l) for l in d["linhas"])


def test_spreads_e_precos_equivalentes():
    por_spread = CanalDireto.de_spreads(x=5, s_b="0.04", s_v="0.02", delta="0.05")
    por_preco = CanalDireto.de_precos(x=5, preco_compra="5.20", preco_recompra="4.90", delta="0.05")
    assert custo_compra_direta(10, por_spread) == custo_compra_direta(10, por_preco) == Decimal("52.00")
    assert valor_resgate_liquido(10, por_spread) == valor_resgate_liquido(10, por_preco) == Decimal("46.55")
    assert "p_b = x × (1 + s_b)" in quote(10, por_spread, 5, 0).texto()


@pytest.mark.parametrize("P,F", [("5.85", "5.85"), ("5.60", "0"), ("6.10", "2.37"), ("5.123", "0.01")])
def test_identidade_soma_vantagens(canal, P, F):
    m = quote(100, canal, P, F)
    assert m["u_b"] + m["u_v"] + m["F"] == m["B"] - m["V"]
    assert m["pago_comprador"] == m["recebido_vendedor"] + m["receita_bruta_instituicao"]


def test_p2p_nao_vantajoso_para_instituicao(canal):
    # Sem P2P ambos usariam o canal direto: margem perdida = (620 - 600) + (600 - 551) = 69
    perdida = margem_primaria_contrafactual(100, canal, prob_compra_direta=1, prob_resgate=1)
    assert perdida == Decimal("69.00")
    m = quote(100, canal, "5.85", "5.85", custos_variaveis="0.50",
              margem_primaria_perdida=perdida, receita_novos_clientes=0)
    assert m["margem_incremental"] == Decimal("-63.65")  # 5,85 - 0,50 - 69 + 0
    assert any("não é vantajoso para a instituição" in a for a in m.avisos)
    # se ambos usariam o canal direto, o P2P so redistribui B - V: o excedente total e -C_var
    assert m["excedente_total"] == Decimal("-0.50")


def test_p2p_vantajoso_com_novos_clientes(canal):
    m = quote(100, canal, "5.85", "5.85", custos_variaveis="0.50",
              margem_primaria_perdida="69", receita_novos_clientes="80")
    assert m["margem_incremental"] == Decimal("16.35")


def test_margem_primaria_parcial(canal):
    assert margem_primaria_contrafactual(100, canal, "0.5", 0) == Decimal("10.00")
    assert margem_primaria_contrafactual(100, canal, 0, "0.5") == Decimal("24.50")


def test_margem_incremental_exige_termos_nao_negativos():
    assert margem_incremental_instituicao(10, 1, 2, 3) == Decimal(10)
    with pytest.raises(ValueError):
        margem_incremental_instituicao(10, -1, 0, 0)


def test_arredondamento_bancario_por_perna(canal):
    m = quote(1, canal, "0.125", "0")  # Q*P = 0,125 -> 0,12 (meio para o par)
    assert m["QP"] == Decimal("0.12")
    m = quote(1, canal, "0.135", "0.005")  # 0,135 -> 0,14 ; F 0,005 -> 0,00
    assert m["QP"] == Decimal("0.14") and m["F"] == Decimal("0.00")
    assert m["pago_comprador"] == m["QP"] + m["F"]


def test_float_sem_deriva(canal):
    assert quote(100, canal, 5.85, 5.85)["pago_comprador"] == Decimal("590.85")


@pytest.mark.parametrize("kw", [dict(Q=0), dict(Q=-1), dict(P=0), dict(F="-0.01")])
def test_entradas_invalidas(canal, kw):
    args = dict(Q=100, P="5.85", F="5.85") | kw
    with pytest.raises(ValueError):
        quote(args["Q"], canal, args["P"], args["F"])


@pytest.mark.parametrize("x,pb,pv,d", [(0, 1, 1, 0), (6, "5.9", "5.8", 0), (6, "6.2", "6.1", 0),
                                        (6, "6.2", "5.8", 1), (6, "6.2", 0, 0), (6, "6.2", "5.8", "-0.1")])
def test_canal_invalido(x, pb, pv, d):
    with pytest.raises(ValueError):
        CanalDireto.de_precos(x, pb, pv, d)


def test_nan_e_infinito_rejeitados(canal):
    with pytest.raises(ValueError):
        quote(100, canal, "NaN", 1)
    with pytest.raises(ValueError):
        quote(100, canal, float("inf"), 1)
