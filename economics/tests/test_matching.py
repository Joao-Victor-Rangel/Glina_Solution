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
    assert r.excedente_total == pytest.approx(43.0, abs=1e-7)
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
    assert r.excedente_total == pytest.approx(31.0, abs=1e-7)
    assert r.comprado("B1") == pytest.approx(50) and r.comprado("B2") == pytest.approx(50)
    assert r.vendido("S1") == pytest.approx(80) and r.vendido("S2") == pytest.approx(20)


def test_teto_ja_excedido_bloqueia_compra():
    r = casar_ofertas(*ofertas(teto_b1=1000, posicao_b1=1200), taxa_por_unidade=0.05)
    assert r.comprado("B1") == pytest.approx(0, abs=1e-9)


def test_elegibilidade_por_pares():
    # (B1, S1) proibido: B1 so compra de S2 (60 * 0,25), B2 de S1 (50 * 0,25) = 27,5
    pares = {("B1", "S2"), ("B2", "S1"), ("B2", "S2")}
    r = casar_ofertas(*ofertas(), taxa_por_unidade=0.05, elegivel=pares)
    assert r.excedente_total == pytest.approx(27.5, abs=1e-7)
    fluxo = {(c.comprador, c.vendedor): c.quantidade for c in r.casamentos}
    assert ("B1", "S1") not in fluxo
    assert fluxo[("B1", "S2")] == pytest.approx(60) and fluxo[("B2", "S1")] == pytest.approx(50)


def test_compatibilidade_de_preco_e_preco_sugerido():
    # taxa 0,15: B2S2 tem excedente 5,90 - 0,15 - 5,80 < 0 -> par excluido
    r = casar_ofertas(*ofertas(), taxa_por_unidade=0.15)
    assert all((c.comprador, c.vendedor) != ("B2", "S2") for c in r.casamentos)
    compras, vendas = ofertas()
    pmax = {c.id: c.preco_max for c in compras}
    pmin = {v.id: v.preco_min for v in vendas}
    for c in r.casamentos:
        assert pmin[c.vendedor] <= c.preco_sugerido <= pmax[c.comprador] - 0.15


def test_sem_pares_compativeis():
    r = casar_ofertas([OfertaCompra("B", 10, 5.0)], [OfertaVenda("S", 10, 6.0)])
    assert r.status == "sem_pares_compativeis" and r.casamentos == [] and r.excedente_total == 0


@pytest.mark.parametrize("compras,vendas,taxa", [
    ([OfertaCompra("B", -1, 6)], [OfertaVenda("S", 1, 5)], 0),
    ([OfertaCompra("B", 1, 6)], [OfertaVenda("S", 1, 0)], 0),
    ([OfertaCompra("B", 1, 6), OfertaCompra("B", 1, 6)], [OfertaVenda("S", 1, 5)], 0),
    ([OfertaCompra("B", 1, 6)], [OfertaVenda("S", 1, 5)], -0.1),
])
def test_entradas_invalidas(compras, vendas, taxa):
    with pytest.raises(ValueError):
        casar_ofertas(compras, vendas, taxa)
