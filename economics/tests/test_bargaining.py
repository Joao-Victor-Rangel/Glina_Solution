import itertools
import math
from decimal import Decimal

import numpy as np
import pytest
from scipy.optimize import minimize

from glina_econ.bargaining import (
    ParametrosBarganha,
    baseline_preco_medio,
    baseline_taxa_fixa,
    comparar_politicas,
    liquidar_nash,
    preco_bilateral,
    resolver_nash,
    tarifa_lider_uniforme,
)
from glina_econ.pricing import CanalDireto, custo_liquido_instituicao, margens_por_ponta, quote

CANAL = CanalDireto.de_precos(x=6, preco_compra="6.20", preco_recompra="5.80", delta="0.05")


def params(**kw):
    base = dict(custos_variaveis=0, margem_primaria_perdida=0, receita_novos_clientes=0)
    return ParametrosBarganha.de_canal(100, CANAL, **(base | kw))


def test_pesos_iguais_dividem_excedente_igualmente():
    r = resolver_nash(params())
    assert r.acordo
    assert r.excedentes == {"comprador": Decimal(23), "vendedor": Decimal(23), "instituicao": Decimal(23)}
    assert r.F == Decimal(23) and r.P == Decimal("5.74")
    assert r.restricoes_ativas == []
    # o par (P, F) reproduz os excedentes
    assert params().excedentes(r.P, r.F) == r.excedentes


def test_pesos_mudam_divisao_na_direcao_esperada():
    base = resolver_nash(params())
    mais_vendedor = resolver_nash(params(w_v=2))
    mais_inst = resolver_nash(params(w_i=3))
    assert mais_vendedor.excedentes["vendedor"] == Decimal("34.5")
    assert mais_vendedor.P > base.P  # vendedor com mais poder -> preco maior
    assert mais_inst.F > base.F  # instituicao com mais poder -> taxa maior
    assert mais_inst.excedentes["instituicao"] == Decimal("41.4")  # 3/5 de 69
    pesos = [Decimal(w) for w in ("0.5", "1", "2", "4")]
    precos = [resolver_nash(params(w_v=w)).P for w in pesos]
    assert precos == sorted(precos)


def test_contrafactual_reduz_excedente():
    r = resolver_nash(params(margem_primaria_perdida=60))  # K = 60 -> S = 9
    assert r.acordo and sum(r.excedentes.values()) == Decimal(9)
    assert r.F == Decimal(63)  # K + 3


@pytest.mark.parametrize("kw,trecho", [
    (dict(margem_primaria_perdida=69), "excedente total"),  # S = 0
    (dict(margem_primaria_perdida=69, custos_variaveis="0.5"), "excedente total"),  # S < 0
    (dict(custos_variaveis=10, taxa_max=5), "teto da taxa"),
    (dict(preco_max="5.50"), "preço máximo"),
    (dict(preco_min="6.15", taxa_min=10), "comprador"),
    (dict(d_b=30, d_v=30, d_i=10), "excedente total"),
])
def test_inviabilidade_explicita(kw, trecho):
    r = resolver_nash(params(**kw))
    assert not r.acordo and r.P is None and r.F is None
    assert trecho in r.motivo


def test_p2p_nao_vantajoso_para_instituicao_sem_acordo():
    # Ambos usariam o canal direto: margem primaria perdida (69) + custo variavel > B - V
    r = resolver_nash(params(margem_primaria_perdida=69, custos_variaveis="0.5"))
    assert not r.acordo and "Sem acordo" in r.motivo


def test_limite_de_taxa_ativo():
    r = resolver_nash(params(taxa_max=10))
    assert r.acordo and r.restricoes_ativas == ["F=F_max"]
    assert r.F == Decimal(10)
    assert r.excedentes["vendedor"] == r.excedentes["comprador"] == Decimal("29.5")
    assert r.P == Decimal("5.805")


def test_limites_de_preco_ativos():
    r = resolver_nash(params(preco_max="5.70"))  # P* livre seria 5,74
    assert r.acordo and r.P == Decimal("5.70") and "P=P_max" in r.restricoes_ativas
    # canto: com F=2 o vendedor levaria 33,5 (P=5,845) < P_min; com P=5,95 a instituicao
    # levaria 12,5 > teto. Otimo no vertice (P_min, F_max): excedentes 23 / 44 / 2.
    r = resolver_nash(params(preco_min="5.95", taxa_max="2"))
    assert r.acordo and set(r.restricoes_ativas) == {"P=P_min", "F=F_max"}
    assert r.excedentes == {"comprador": Decimal(23), "vendedor": Decimal(44), "instituicao": Decimal(2)}


# ------------------------------------------------------------ verificacao numerica


def _objetivo(p: ParametrosBarganha):
    Q, B, V, K = float(p.Q), float(p.B), float(p.V), float(p.K)
    wb, wv, wi = float(p.w_b), float(p.w_v), float(p.w_i)
    db, dv = float(p.d_b), float(p.d_v)

    def f(z):
        P, F = z
        e = (B - Q * P - F - db, Q * P - V - dv, F - K)
        if min(e) <= 0:
            return 1e9
        return -(wb * math.log(e[0]) + wv * math.log(e[1]) + wi * math.log(e[2]))

    return f


def _caixa(p: ParametrosBarganha):
    lo = lambda v, d: d if v is None else float(v)  # noqa: E731
    return [(lo(p.preco_min, 0.01), lo(p.preco_max, 20.0)), (lo(p.taxa_min, -100.0), lo(p.taxa_max, 200.0))]


CASOS = [
    dict(),
    dict(w_b="0.3", w_v="2.5", w_i="1.2"),
    dict(margem_primaria_perdida=30, custos_variaveis=2, receita_novos_clientes=5),
    dict(taxa_max=10),
    dict(preco_max="5.70"),
    dict(preco_min="5.95", taxa_max=2),
    dict(preco_min="5.90", w_v="0.2"),
    dict(taxa_min=30, w_i="0.1"),
    dict(d_b=5, d_v=7, d_i=3, w_b=2),
    dict(receita_novos_clientes=40, taxa_min=0),  # K < 0, F_min = 0 ativo?
]


@pytest.mark.parametrize("kw", CASOS)
def test_forma_fechada_confere_com_scipy(kw):
    p = params(**kw)
    r = resolver_nash(p)
    assert r.acordo, r.motivo
    f = _objetivo(p)
    caixa = _caixa(p)
    melhor = None
    (p_lo, p_hi), (f_lo, f_hi) = caixa
    partidas = itertools.product(np.linspace(max(p_lo, 5.0), min(p_hi, 6.5), 15),
                                 np.linspace(max(f_lo, -60.0), min(f_hi, 80.0), 15))
    for P0, F0 in partidas:
        if f((P0, F0)) >= 1e9:
            continue
        res = minimize(f, x0=[P0, F0], bounds=caixa, method="L-BFGS-B",
                       options=dict(ftol=1e-15, gtol=1e-12, maxiter=5000))
        if res.success and (melhor is None or res.fun < melhor.fun):
            melhor = res
    assert melhor is not None and melhor.fun < 1e9  # referencia valida e viavel
    obj_fechada = f((float(r.P), float(r.F)))
    assert obj_fechada <= melhor.fun + 1e-9  # forma fechada nunca pior que o otimizador
    assert abs(float(r.P) - melhor.x[0]) < 1e-4
    assert abs(float(r.F) - melhor.x[1]) < 1e-2
    assert abs(-obj_fechada - float(r.log_nash)) < 1e-9


@pytest.mark.parametrize("kw", CASOS)
def test_forma_fechada_domina_busca_em_grade(kw):
    p = params(**kw)
    r = resolver_nash(p)
    f = _objetivo(p)
    (p_lo, p_hi), (f_lo, f_hi) = _caixa(p)
    Ps = np.linspace(max(p_lo, 5.0), min(p_hi, 6.5), 301)
    Fs = np.linspace(max(f_lo, -60.0), min(f_hi, 80.0), 301)
    grade = min(f((P, F)) for P in Ps for F in Fs)
    assert grade < 1e9, "grade sem nenhum ponto viavel: comparacao vazia"
    assert f((float(r.P), float(r.F))) <= grade + 1e-12


# ------------------------------------------------------------ baselines


def test_baselines_exemplo_6_1():
    p = params()
    medio = baseline_preco_medio(p, "5.85")
    assert medio.P == Decimal("5.855")  # (620 + 551) / 200
    assert medio.excedentes == {"comprador": Decimal("28.65"), "vendedor": Decimal("34.5"),
                                "instituicao": Decimal("5.85")}
    assert medio.acordo
    fixa = baseline_taxa_fixa(p, "5.85")
    assert fixa.P == Decimal("5.82575")  # 551 + (69 - 5,85)/2, por 100
    assert fixa.excedentes["comprador"] == fixa.excedentes["vendedor"] == Decimal("31.575")
    nash = resolver_nash(p)
    # utilidade transferivel: o total e o mesmo; Nash maximiza o produto ponderado
    assert medio.excedente_total == fixa.excedente_total == nash.excedente_total == Decimal(69)
    assert nash.log_nash > medio.log_nash and nash.log_nash > fixa.log_nash


def test_baseline_viola_racionalidade_da_instituicao():
    p = params(margem_primaria_perdida=30)  # K = 30
    res = comparar_politicas(p, "5.85")
    assert res["nash"].acordo and res["nash"].excedentes["instituicao"] == Decimal(13)
    for nome in ("preco_medio_taxa_fixa", "taxa_fixa"):
        assert not res[nome].acordo
        assert any("instituicao" in v for v in res[nome].violacoes)
        assert res[nome].log_nash is None


def test_baseline_taxa_fixa_sem_excedente_bilateral():
    r = baseline_taxa_fixa(params(), 70)
    assert not r.acordo and r.P is None
    assert r.excedentes == {} and r.excedente_total is None  # nada "realizado" sem acordo


# ------------------------------------------------------------ analise economica (secoes 2 e 3)


def _K(alpha):
    mg = margens_por_ponta(100, CANAL)
    return custo_liquido_instituicao(2, alpha, alpha, mg.m_b, mg.m_v)


def test_canibalizacao_total_inviabiliza_qualquer_tarifa():
    K = _K(1)  # 71,00 > 69 = B - V
    r = resolver_nash(params(custos_variaveis=2, margem_primaria_perdida=K - 2))
    assert not r.acordo and "nenhuma tarifa" in r.motivo
    assert liquidar_nash(params(custos_variaveis=2, margem_primaria_perdida=K - 2)).codigo == "SEM_ACORDO_CONTINUO"


def test_nash_tres_partes_exemplo_k_36_50():
    p = params(custos_variaveis=2, margem_primaria_perdida=_K("0.5") - 2)  # K = 36,50
    assert p.K == Decimal("36.50") and p.S == Decimal("32.50")  # Z
    r = resolver_nash(p)
    assert r.F.quantize(Decimal("0.01")) == Decimal("47.33")
    assert r.P.quantize(Decimal("0.000001")) == Decimal("5.618333")
    liq = liquidar_nash(p)
    assert liq.acordo and liq.busca_exaustiva
    assert liq.principal == Decimal("561.83") and liq.taxa == Decimal("47.33")
    assert liq.pago_comprador == Decimal("609.16")
    assert liq.ganhos == {"comprador": Decimal("10.84"), "vendedor": Decimal("10.83"),
                          "instituicao": Decimal("10.83")}
    # a memoria de calculo reproduz a liquidacao ao centavo
    m = quote(100, CANAL, liq.preco_unitario, liq.taxa, custos_variaveis=2,
              margem_primaria_perdida="34.50", receita_novos_clientes=0)
    assert (m["QP"], m["pago_comprador"], m["u_b"], m["u_v"], m["margem_incremental"]) == (
        Decimal("561.83"), Decimal("609.16"), Decimal("10.84"), Decimal("10.83"), Decimal("10.83"))


def test_teto_de_taxa_reparte_o_resto_pelos_pesos():
    p = params(custos_variaveis=2, margem_primaria_perdida="34.50", taxa_max=40)
    r = resolver_nash(p)
    assert r.F == Decimal(40) and r.restricoes_ativas == ["F=F_max"]
    assert r.excedentes["vendedor"] == r.excedentes["comprador"] == Decimal("14.5")  # (69-40)/2
    assert r.P == Decimal("5.655")


def test_arredondamento_ingenuo_quebraria_racionalidade():
    # Codex R04-1: otimo continuo P=6,0025, F=0,025; arredondar daria vendedor com ganho 0
    base = dict(Q=1, custos_variaveis=0, margem_primaria_perdida=0, receita_novos_clientes=0,
                w_b=1, w_v=1, w_i=10)
    p = ParametrosBarganha(B="6.03", V="6.00", **base)
    r = resolver_nash(p)
    assert r.P == Decimal("6.0025") and r.F == Decimal("0.025")
    liq = liquidar_nash(p)
    assert liq.acordo and liq.principal == Decimal("6.01") and liq.taxa == Decimal("0.01")
    assert set(liq.ganhos.values()) == {Decimal("0.01")}
    # B = 6,02: existe solucao continua, mas nenhum centavo para cada parte
    p2 = ParametrosBarganha(B="6.02", V="6.00", **base)
    assert resolver_nash(p2).acordo
    assert liquidar_nash(p2).codigo == "SEM_VALOR_NA_GRADE"


@pytest.mark.parametrize("B,K,pesos", [("6.20", "0.03", (1, 2, 3)), ("6.37", "0.111", (5, 1, 2)),
                                       ("6.08", "0", (1, 1, 1))])
def test_liquidacao_confere_com_forca_bruta(B, K, pesos):
    base = dict(Q=1, B=B, V="6.00", custos_variaveis=K, margem_primaria_perdida=0,
                receita_novos_clientes=0, w_b=pesos[0], w_v=pesos[1], w_i=pesos[2])
    p = ParametrosBarganha(**base)
    liq = liquidar_nash(p)
    assert liq.acordo
    melhor = None
    for pc in range(600, int(Decimal(B) * 100) + 1):
        for fc in range(0, 100):
            e = (Decimal(B) - Decimal(pc) / 100 - Decimal(fc) / 100, Decimal(pc) / 100 - 6, Decimal(fc) / 100 - Decimal(K))
            if min(e) <= 0:
                continue
            obj = sum(w * math.log(float(v)) for w, v in zip(pesos, e))
            melhor = obj if melhor is None else max(melhor, obj)
    assert float(liq.log_nash) == pytest.approx(melhor, abs=1e-12)


def test_pesos_extremos_nao_quebram():
    p = ParametrosBarganha(Q=1, B=2, V=1, custos_variaveis=0, margem_primaria_perdida=0,
                           receita_novos_clientes=0, w_v=Decimal(10) ** 50)
    r = resolver_nash(p)  # nao pode levantar AssertionError
    if r.acordo:
        assert all(v > 0 for v in r.excedentes.values())
    else:
        assert "precisão" in r.motivo


def test_margem_primaria_liquida_negativa_aceita():
    p = params(custos_variaveis="0.5", margem_primaria_perdida=-5)
    assert p.K == Decimal("-4.5") and resolver_nash(p).acordo


def test_politica_dois_estagios():
    # tarifa publicada, preco bilateral com theta = 1/2: ponto medio liquido da tarifa
    P = preco_bilateral(100, 620, 551, "5.85", "0.5")
    assert P == Decimal("5.82575") == baseline_taxa_fixa(params(), "5.85").P
    assert preco_bilateral(100, 620, 551, "0.0", "0.75") == Decimal("6.0275")  # vendedor mais forte
    assert preco_bilateral(100, 620, 551, 69, "0.5") is None
    # lider com excedentes uniformes em [0, 69] e K = 36,50
    assert tarifa_lider_uniforme(69, "36.50") == Decimal("52.75")
    assert tarifa_lider_uniforme(69, 71) is None
    assert tarifa_lider_uniforme(69, -100) == Decimal(0)


def test_baseline_taxa_fixa_respeita_faixa_de_preco():
    r = baseline_taxa_fixa(params(preco_max="5.70"), "5.85")
    assert r.P == Decimal("5.70") and r.restricoes_ativas == ["P=P_max"]


@pytest.mark.parametrize("kw", [dict(w_b=0), dict(w_v=-1), dict(taxa_min=5, taxa_max=1),
                                dict(taxa_min=None), dict(taxa_min="-0.01"),
                                dict(preco_min=6, preco_max=5), dict(d_b=-1), dict(custos_variaveis=-1),
                                dict(preco_min=0)])
def test_parametros_invalidos(kw):
    with pytest.raises(ValueError):
        params(**kw)
