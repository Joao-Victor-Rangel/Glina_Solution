import pytest

from glina_econ.matching import AVISO_OFF_CHAIN, OfertaCompra, OfertaVenda, casar_ofertas

# Instancia minima verificavel a mao (taxa 0,05/unidade):
#   excedentes unitarios  B1S1 0,45  B1S2 0,25  B2S1 0,25  B2S2 0,05
#   oferta total 140 < demanda 150 -> toda a oferta e vendida; o comprador de maior
#   preco (B1, 6,10) leva tudo o que quer (100), B2 leva 40.
#   excedente = (100*6,10 + 40*5,90) - (80*5,60 + 60*5,80) - 140*0,05 = 846 - 796 - 7 = 43


def ofertas(teto_b1=None, posicao_b1=0.0):
    compras = [OfertaCompra("B1", 100, 6.10, posicao_b1, teto_b1), OfertaCompra("B2", 50, 5.90)]
    vendas = [OfertaVenda("S1", 80, 5.60), OfertaVenda("S2", 60, 5.80)]
    return compras, vendas


def test_otimo_verificado_a_mao():
    r = casar_ofertas(*ofertas(), taxa_por_unidade=0.05)
    assert r.status == "otimo"
    assert r.excedente_usuarios == pytest.approx(43.0, abs=1e-7)
    assert r.excedente_total == pytest.approx(50.0, abs=1e-7)  # + taxa 140 x 0,05 (transferencia)
    # fluxos individuais tem empate (excedente separavel); os totais sao unicos
    assert r.comprado("B1") == pytest.approx(100) and r.comprado("B2") == pytest.approx(40)
    assert r.vendido("S1") == pytest.approx(80) and r.vendido("S2") == pytest.approx(60)
    assert sum(c.excedente for c in r.casamentos) == pytest.approx(43.0, abs=1e-7)


def test_rotulo_off_chain():
    r = casar_ofertas(*ofertas(), taxa_por_unidade=0.05)
    assert r.natureza == "sugestao_off_chain" and r.requer_revalidacao_on_chain
    assert r.aviso == AVISO_OFF_CHAIN and "revalidado on-chain" in r.aviso


def test_teto_de_concentracao():
    # B1 ja tem 950 e teto 1000 -> compra no maximo 50; B2 50; vendem-se os mais baratos
    # excedente = (50*6,10 + 50*5,90) - (80*5,60 + 20*5,80) - 100*0,05 = 600 - 564 - 5 = 31
    r = casar_ofertas(*ofertas(teto_b1=1000, posicao_b1=950), taxa_por_unidade=0.05)
    assert r.excedente_usuarios == pytest.approx(31.0, abs=1e-7)
    assert r.excedente_total == pytest.approx(36.0, abs=1e-7)
    assert r.comprado("B1") == pytest.approx(50) and r.comprado("B2") == pytest.approx(50)
    assert r.vendido("S1") == pytest.approx(80) and r.vendido("S2") == pytest.approx(20)


def test_teto_ja_excedido_bloqueia_compra():
    r = casar_ofertas(*ofertas(teto_b1=1000, posicao_b1=1200), taxa_por_unidade=0.05)
    assert r.comprado("B1") == pytest.approx(0, abs=1e-9)


def test_elegibilidade_por_pares():
    # (B1, S1) proibido: B1 so compra de S2 (60 * 0,25), B2 de S1 (50 * 0,25) = 27,5
    pares = {("B1", "S2"), ("B2", "S1"), ("B2", "S2")}
    r = casar_ofertas(*ofertas(), taxa_por_unidade=0.05, elegivel=pares)
    assert r.excedente_usuarios == pytest.approx(27.5, abs=1e-7)
    fluxo = {(c.comprador, c.vendedor): c.quantidade for c in r.casamentos}
    assert ("B1", "S1") not in fluxo
    assert fluxo[("B1", "S2")] == pytest.approx(60) and fluxo[("B2", "S1")] == pytest.approx(50)


def test_compatibilidade_de_preco_e_preco_sugerido():
    # taxa 0,15: B2S2 tem excedente 5,90 - 0,15 - 5,80 < 0 -> par excluido
    r = casar_ofertas(*ofertas(), taxa_por_unidade=0.15)
    assert ("B2", "S2") not in r.pares_compativeis  # a aresta nem e construida
    assert ("B2", "S2") in casar_ofertas(*ofertas(), taxa_por_unidade=0.05).pares_compativeis
    assert all((c.comprador, c.vendedor) != ("B2", "S2") for c in r.casamentos)
    compras, vendas = ofertas()
    pmax = {c.id: c.preco_max for c in compras}
    pmin = {v.id: v.preco_min for v in vendas}
    for c in r.casamentos:
        assert pmin[c.vendedor] <= c.preco_sugerido <= pmax[c.comprador] - 0.15


def test_sem_pares_compativeis():
    r = casar_ofertas([OfertaCompra("B", 10, 5.0)], [OfertaVenda("S", 10, 6.0)])
    assert r.status == "sem_pares_compativeis" and r.casamentos == [] and r.excedente_total == 0


def test_mvp_preenchimento_integral():
    # SPEC 4.3: oferta de 30 EUR contra demanda de 20 EUR
    compras, vendas = [OfertaCompra("B", 20, 6.0)], [OfertaVenda("S", 30, 5.0)]
    analitico = casar_ofertas(compras, vendas)
    assert analitico.comprado("B") == pytest.approx(20)
    assert not analitico.liquidavel_mvp
    assert any("parcial" in p for p in analitico.casamentos[0].pendencias)
    mvp = casar_ofertas(compras, vendas, modo="mvp")
    assert mvp.status == "otimo" and mvp.casamentos == []
    # com demanda suficiente a oferta vai inteira
    mvp = casar_ofertas([OfertaCompra("B", 30, 6.0)], vendas, modo="mvp")
    assert mvp.vendido("S") == pytest.approx(30) and mvp.liquidavel_mvp


def test_mvp_escolhe_ofertas_inteiras_otimas():
    # demanda 50; ofertas inteiras de 30 (rho 5,0), 25 (rho 5,1) e 20 (rho 5,5); pi = 6
    # combinacoes que cabem: 30+20 (excedente 30*1 + 20*0,5 = 40) ; 25+20 (25*0,9+10 = 32,5) ;
    # 30 ou 25 sozinhas. Otimo: 30 + 20.
    compras = [OfertaCompra("B", 50, 6.0)]
    vendas = [OfertaVenda("S1", 30, 5.0), OfertaVenda("S2", 25, 5.1), OfertaVenda("S3", 20, 5.5)]
    r = casar_ofertas(compras, vendas, modo="mvp")
    assert {c.vendedor for c in r.casamentos} == {"S1", "S3"}
    assert r.excedente_total == pytest.approx(40.0)


def test_saldo_e_teto_agregados_por_carteira():
    # duas ofertas de 7 da mesma carteira com saldo 10: no maximo 10 vendidos
    vendas = [OfertaVenda("S_a", 7, 5.0, carteira="W", saldo_carteira=10),
              OfertaVenda("S_b", 7, 5.0, carteira="W", saldo_carteira=10)]
    r = casar_ofertas([OfertaCompra("B", 100, 6.0)], vendas)
    assert r.vendido("S_a") + r.vendido("S_b") == pytest.approx(10)
    # duas ofertas de compra da mesma carteira com teto 10
    compras = [OfertaCompra("B_a", 10, 6.0, 0, 10, carteira="X"), OfertaCompra("B_b", 10, 6.0, 0, 10, carteira="X")]
    r = casar_ofertas(compras, [OfertaVenda("S", 50, 5.0)])
    assert r.comprado("B_a") + r.comprado("B_b") == pytest.approx(10)
    with pytest.raises(ValueError):  # estado divergente da mesma carteira
        casar_ofertas([OfertaCompra("B_a", 1, 6.0, 0, 10, carteira="X"),
                       OfertaCompra("B_b", 1, 6.0, 0, 20, carteira="X")], [OfertaVenda("S", 1, 5.0)])


def test_unidade_minima_do_token():
    r = casar_ofertas([OfertaCompra("B", 1, 6.0)], [OfertaVenda("S", 0.005, 5.0)])
    assert any("unidade minima" in p for p in r.casamentos[0].pendencias)
    with pytest.raises(ValueError):
        casar_ofertas([OfertaCompra("B", 1, 6.0)], [OfertaVenda("S", 0.005, 5.0)], modo="mvp")


def test_objetivo_total_vs_usuarios():
    # capacidade unitaria; pi 10 e 6; rho 1 e 5; taxa 2; par (Bb, Sb) inelegivel
    compras = [OfertaCompra("Ba", 1, 10.0), OfertaCompra("Bb", 1, 6.0)]
    vendas = [OfertaVenda("Sa", 1, 1.0), OfertaVenda("Sb", 1, 5.0)]
    pares = {("Ba", "Sa"), ("Ba", "Sb"), ("Bb", "Sa")}
    usu = casar_ofertas(compras, vendas, 2.0, pares, objetivo="usuarios")
    tot = casar_ofertas(compras, vendas, 2.0, pares, objetivo="total")
    assert usu.excedente_usuarios == pytest.approx(7) and usu.excedente_total == pytest.approx(9)
    assert tot.excedente_usuarios == pytest.approx(6) and tot.excedente_total == pytest.approx(10)
    assert sum(c.quantidade for c in usu.casamentos) == pytest.approx(1)
    assert sum(c.quantidade for c in tot.casamentos) == pytest.approx(2)


def test_aresta_de_excedente_zero_e_metrica_coerente():
    # 0,30 - 0,10 - 0,20 = 0 em Decimal (em float daria -2,8e-17): par compativel
    r = casar_ofertas([OfertaCompra("B", 1, 0.30)], [OfertaVenda("S", 1, 0.20)], taxa_por_unidade=0.10)
    assert r.pares_compativeis == [("B", "S")]
    # fluxo abaixo do limiar de publicacao: metrica recalculada dos fluxos publicados
    r = casar_ofertas([OfertaCompra("B", 1, 2.0)], [OfertaVenda("S", 0.01, 1.0)], tolerancia=0.02)
    assert r.casamentos == [] and r.excedente_total == 0 and r.excedente_usuarios == 0


@pytest.mark.parametrize("compras,vendas,taxa", [
    ([OfertaCompra("B", -1, 6)], [OfertaVenda("S", 1, 5)], 0),
    ([OfertaCompra("B", 1, 6)], [OfertaVenda("S", 1, 0)], 0),
    ([OfertaCompra("B", 1, 6), OfertaCompra("B", 1, 6)], [OfertaVenda("S", 1, 5)], 0),
    ([OfertaCompra("B", 1, 6)], [OfertaVenda("S", 1, 5)], -0.1),
])
def test_entradas_invalidas(compras, vendas, taxa):
    with pytest.raises(ValueError):
        casar_ofertas(compras, vendas, taxa)
