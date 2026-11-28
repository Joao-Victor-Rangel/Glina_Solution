"""Testes do Digital Twin com dados 100% sintéticos."""

import csv
import json
from dataclasses import asdict, replace
from decimal import Decimal

import pytest


@pytest.fixture
def twin():
    from glina_econ import twin

    return twin


def test_determinismo_e_chegadas_comuns(twin):
    config = twin.Config(periodos=6)
    entrada = twin.gerar_entrada(config, 8)
    resultados = twin.avaliar_semente(config, entrada, tarifa_c=0.05)
    assert resultados == twin.avaliar_semente(config, twin.gerar_entrada(config, 8), 0.05)
    assert entrada == twin.gerar_entrada(replace(config, tarifa_fixa=0.2), 8)
    assert sum(map(len, entrada.chegadas)) > 0
    assert {r.metricas["chegadas_latentes"] for r in resultados.values()} == {
        sum(map(len, entrada.chegadas))
    }


@pytest.mark.parametrize("lado", [None, "compra", "venda"])
def test_sem_chegadas_ou_com_um_lado_so(twin, lado):
    config = twin.Config(periodos=5, chegada_compra=5 if lado == "compra" else 0,
                         chegada_venda=5 if lado == "venda" else 0, chegada_potencial=0)
    entrada = twin.gerar_entrada(config, 12)
    a, b, c = twin.avaliar_semente(config, entrada, tarifa_c=0.05).values()
    assert all(r.metricas["volume_p2p_eur"] == 0 for r in (a, b, c))
    assert all(r.metricas["novos_clientes"] == 0 for r in (a, b, c))
    assert (a.metricas["volume_primario_eur"] > 0) == (lado is not None)
    if lado is None:
        assert all(all(v == 0 for v in r.metricas.values()) for r in (a, b, c))


def _entrada(twin, *agentes, referencias=(6, 6), seed=1):
    return twin.Entrada(seed, tuple(map(Decimal, referencias)), (agentes,))


def _agentes(twin, comprador=65000, vendedor=54000):
    return (
        twin.Agente("b", "compra", 100, horizonte=1, paciencia=1,
                    reserva=comprador, preferencia=0, custo_espera=0),
        twin.Agente("v", "venda", 100, horizonte=1, paciencia=1,
                    reserva=vendedor, preferencia=0, custo_espera=0),
    )


def test_exemplo_primario_e_conservacao_por_periodo(twin):
    config = twin.Config(periodos=1, paciencia_max=1, spread_compra=1/30,
                         spread_venda=1/30, penalidade=0.05, tarifa_fixa=0.01,
                         custo_primario_brl=1, custo_p2p_brl=2)
    resultados = twin.avaliar_semente(config, _entrada(twin, *_agentes(twin)), 0.04)
    a, b, c = resultados.values()
    assert a.metricas["volume_p2p_eur"] == 0
    assert a.metricas["receita_primaria_brl"] == 69
    assert a.metricas["margem_liquida_brl"] == 67
    assert b.metricas["volume_p2p_eur"] == 100
    assert b.metricas["receita_tarifa_brl"] == 6
    assert b.metricas["margem_liquida_brl"] == 4
    assert b.metricas["migracoes"] == 2
    assert b.metricas["hhi_volume"] == 0.5
    assert b.metricas["margem_primaria_deslocada_brl"] == 67
    for resultado in (a, b, c):
        assert len(resultado.totais_por_periodo) == 2
        assert all(t == resultado.totais_iniciais for t in resultado.totais_por_periodo)
    assert a.totais_iniciais == b.totais_iniciais == c.totais_iniciais


def test_tarifa_inviavel_equivale_a_primario_mesmo_com_volatilidade(twin):
    config = twin.Config(periodos=10, tarifa_fixa=999, volatilidade=0.1)
    a, b, _ = twin.avaliar_semente(config, twin.gerar_entrada(config, 13), 0.05).values()
    assert a == b


@pytest.mark.parametrize("folga", [0, 1, 2])
def test_liquidacao_exige_dois_ganhos_positivos_em_centavos(twin, folga):
    b, v = _agentes(twin, comprador=60000 + folga, vendedor=60000)
    config = twin.Config(periodos=1, paciencia_max=1, spread_compra=0.02, spread_venda=0.02,
                         tarifa_fixa=0, peso_vendedor=0.99)
    resultado = twin.avaliar_semente(config, _entrada(twin, b, v), 0.01)["B"]
    if folga < 2:
        assert resultado.metricas["volume_p2p_eur"] == 0
    else:
        assert {execucao.ganho for execucao in resultado.execucoes.values()} == {1}
        assert resultado.metricas["volume_p2p_eur"] == 100


def test_paciencia_e_fim_da_janela_preservam_resgate_no_vencimento(twin):
    _, vendedor = _agentes(twin)
    config = twin.Config(periodos=1, paciencia_max=1, chegada_potencial=0,
                         penalidade=0.05, spread_venda=0, tarifa_fixa=0)
    a, b, _ = twin.avaliar_semente(config, _entrada(twin, vendedor), 0).values()
    assert a.execucoes["v"].valor == 57000
    assert b.execucoes["v"].valor == 60000
    assert b.execucoes["v"].periodo == 1


def test_novos_podem_usar_primario_ou_sair(twin):
    comprador, _ = _agentes(twin)
    acima = replace(comprador, id="acima", potencial=True, sorteio_entrada=0)
    abaixo = replace(acima, id="abaixo", reserva=59000)
    fora = replace(acima, id="fora", sorteio_entrada=1)
    config = twin.Config(periodos=1, paciencia_max=1, elasticidade=100,
                         spread_compra=0.03, tarifa_fixa=0)
    a, b, _ = twin.avaliar_semente(config, _entrada(twin, acima, abaixo, fora), 0).values()
    assert a.metricas["novos_clientes"] == 0
    assert b.metricas["novos_clientes"] == 2
    assert b.metricas["novos_primario"] == 1
    assert b.metricas["novos_saidas"] == 1
    assert b.metricas["migracoes"] == 0
    assert b.metricas["volume_primario_eur"] == 100


def test_calibracao_maximiza_margem_e_independe_da_avaliacao(twin):
    config = twin.Config(periodos=8, sementes_calibracao=(11, 12),
                         sementes_avaliacao=(21, 22), grade_tarifas=(0, 0.01, 0.06, 0.15))
    ajuste = twin.calibrar(config)
    esperado = {
        taxa: sum(
            twin.simular(config, twin.gerar_entrada(config, semente), taxa)
            .metricas["margem_liquida_brl"]
            for semente in (11, 12)
        ) / 2
        for taxa in config.grade_tarifas
    }
    assert ajuste.sementes == (11, 12)
    assert ajuste.margens == pytest.approx(esperado)
    assert ajuste.tarifa == max(esperado, key=lambda taxa: (esperado[taxa], -taxa))
    assert ajuste == twin.calibrar(replace(config, sementes_avaliacao=(31, 32)))
    with pytest.raises(ValueError, match="disjuntas"):
        replace(config, sementes_avaliacao=(11, 31))


def test_cli_grava_pares_e_aplica_sensibilidade_e_estresse(twin, tmp_path):
    config = twin.Config(periodos=4, sementes_calibracao=(9,), sementes_avaliacao=(1, 2),
                         grade_tarifas=(0, 0.03), sensibilidade={"tarifa_fixa": (0.08,)},
                         estresse={"baixa_liquidez": {"chegada_venda": 0}})
    origem = tmp_path / "entrada.json"
    origem.write_text(json.dumps(asdict(config)), encoding="utf-8")
    saida = tmp_path / "saida"
    twin.main(["--config", str(origem), "--out", str(saida)])

    def linhas(nome):
        with (saida / nome).open(encoding="utf-8", newline="") as arquivo:
            return list(csv.DictReader(arquivo))

    bruto = linhas("bruto.csv")
    assert {(r["cenario"], int(r["semente"])) for r in bruto} == {
        (cenario, semente) for cenario in "ABC" for semente in (1, 2)
    }
    ajustada = {r["tarifa_fracao"] for r in bruto if r["cenario"] == "C"}
    valores = {(r["cenario"], r["semente"]): float(r["margem_liquida_brl"]) for r in bruto}
    d1 = valores["C", "1"] - valores["A", "1"]
    d2 = valores["C", "2"] - valores["A", "2"]
    resumo = next(r for r in linhas("resumo.csv")
                  if r["metrica"] == "margem_liquida_brl" and r["comparacao"] == "C-A")
    assert float(resumo["media"]) == pytest.approx((d1 + d2) / 2)
    assert float(resumo["desvio"]) == pytest.approx(abs(d1 - d2) / 2**0.5)
    assert float(resumo["ic95_inf"]) == pytest.approx((d1 + d2) / 2 - 12.7062047364 * abs(d1 - d2) / 2)
    assert {r["tarifa_c_fracao"] for r in linhas("sensibilidade.csv")} == ajustada
    assert {r["tarifa_c_fracao"] for r in linhas("estresse.csv")} == ajustada
    assert json.loads((saida / "config.json").read_text(encoding="utf-8")) == json.loads(
        origem.read_text(encoding="utf-8")
    )
