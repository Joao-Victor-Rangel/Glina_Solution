"""Ponto de equilíbrio com LTV e CAC sobre as saídas da v2."""

import csv
from pathlib import Path

import pytest

from glina_econ.twin.multiobjetivo import anuidade
from glina_econ.twin.viabilidade import (INATINGIVEL, clientes_alem, decompor, executar,
                                         ler_bruto, ltv, margem_economica, n_minimo, situacao)

RAIZ = Path(__file__).resolve().parents[1]
V2 = RAIZ / "twin" / "out" / "v2"


def test_n_minimo_casos():
    assert n_minimo(100.0, 30.0, 10.0) == 5
    assert n_minimo(101.0, 30.0, 10.0) == 6
    assert n_minimo(0.0, 30.0, 10.0) == 0
    assert n_minimo(-50.0, 5.0, 25.0) == 0  # já viável: aquisição não é necessária
    assert n_minimo(100.0, 10.0, 10.0) == INATINGIVEL  # LTV = CAC
    assert n_minimo(100.0, 5.0, 25.0) == INATINGIVEL  # LTV < CAC


def test_situacao():
    # situacao(deficit, LTV - CAC, N_at)
    assert situacao(-1, 5.0, 10).startswith("viável")
    assert situacao(100, 0.0, 10).startswith("insustentável")
    assert situacao(100, 12.5, 10.5).startswith("sustentável")  # N_min = 8
    assert situacao(100, 5.0, 10.5) == "exige 10 clientes além dos que o modelo atrai"
    # No empate fracionário decide o sinal de -D + N_at (LTV - CAC), nunca "exige 0".
    assert situacao(2003.55, 58.0, 34.546875).startswith("sustentável")
    assert situacao(2003.55, 57.99, 34.546875) == "exige 1 clientes além dos que o modelo atrai"
    assert clientes_alem(100, 5.0, 10.5) == 10
    assert clientes_alem(100, -1.0, 10.5) == INATINGIVEL


def test_variantes_de_cac():
    tabela = ler_bruto(V2 / "bruto.csv")
    _, comp = decompor(tabela, "T200")
    v, cac = 30.0, 10.0
    for p, o, a, n, adm in zip(margem_economica(comp, v, cac),
                               margem_economica(comp, v, cac, "organicos_sem_cac"),
                               margem_economica(comp, v, cac, "cac_por_admitido"),
                               comp["N_at"], comp["N_adm"]):
        assert o - p == pytest.approx(n * cac)
        assert p - a == pytest.approx((adm - n) * cac)
        assert adm >= n


def test_ltv_usa_a_anuidade_da_v2():
    assert ltv(15, 0.7, 0.02, 12) == pytest.approx(15 * anuidade(0.7, 0.02, 12))
    assert ltv(10, 0.0, 0.02, 12) == 0


def test_decomposicao_reproduz_a_margem_da_v2():
    tabela = ler_bruto(V2 / "bruto.csv")
    _, comp = decompor(tabela, "T200")
    m = sum(comp["dPi"]) / len(comp["dPi"])
    assert len(comp["dPi"]) == 64
    # breakeven.csv da v2: diferença média de margem de T200 contra A, alfa = 1
    with open(V2 / "breakeven.csv", encoding="utf-8") as f:
        ref = next(r for r in csv.DictReader(f) if r["politica"] == "T200" and r["alfa"] == "1.0")
    assert m == pytest.approx(float(ref["dif_margem_vs_A"]))
    # alfa < 1 tira da perda a fração da margem deslocada que não seria da instituição
    _, c75 = decompor(tabela, "T200", 0.75)
    for l1, l75, desl in zip(comp["L"], c75["L"], comp["deslocada"]):
        assert l75 == pytest.approx(l1 - 0.25 * desl)
    # Conferência independente de alfa: contrafactual.csv da v2, calculado em outro código.
    with open(V2 / "contrafactual.csv", encoding="utf-8") as f:
        ref = {(r["politica"], r["alfa"]): float(r["dif_margem_vs_A"]) for r in csv.DictReader(f)}
    for pol in ("T000", "T100", "T200"):
        for alfa in (0.75, 0.5):
            _, c = decompor(tabela, pol, alfa)
            assert sum(c["dPi"]) / len(c["dPi"]) == pytest.approx(ref[pol, str(alfa)])


def test_saidas_reprodutiveis(tmp_path):
    cfg = RAIZ / "twin" / "config_viabilidade.json"
    executar(cfg, tmp_path / "a", RAIZ)
    executar(cfg, tmp_path / "b", RAIZ)
    nomes = sorted(p.relative_to(tmp_path / "a") for p in (tmp_path / "a").rglob("*") if p.is_file())
    assert nomes
    for nome in nomes:
        assert (tmp_path / "a" / nome).read_bytes() == (tmp_path / "b" / nome).read_bytes()
    publicado = RAIZ / "twin" / "out" / "viabilidade"
    for nome in nomes:
        # No Windows, core.autocrlf e write_text gravam CRLF; o conteúdo tem de ser o mesmo.
        def lf(p):
            return p.read_bytes().replace(b"\r\n", b"\n")
        assert lf(publicado / nome) == lf(tmp_path / "a" / nome), nome


def test_tarifa_simulada_respeita_o_teto():
    tabela = ler_bruto(V2 / "bruto.csv")
    fr = [r["tarifa_efetiva_max_fracao"] for (p, _), r in tabela.items()
          if r["regra_tarifa"] == "contrato" and r["tarifa_efetiva_max_fracao"] is not None]
    assert fr and max(fr) <= 0.02 + 1e-12
