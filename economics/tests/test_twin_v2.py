"""Experimento v2: valor hipotético, Pareto, epsilon-restrição e CLI (dados 100% sintéticos)."""

import csv
import json
from pathlib import Path

import pytest

from glina_econ.twin import multiobjetivo as mo
from glina_econ.twin import tarifa_contrato as tc
from glina_econ.twin import v2

CONFIG_V2 = Path(__file__).resolve().parents[1] / "twin" / "config_v2.json"


def test_anuidade_comeca_no_ciclo_seguinte_sem_dupla_contagem():
    assert mo.anuidade(1, 0, 0) == 0  # o ciclo 0 já está em Pi
    assert mo.anuidade(1, 0, 3) == 3
    r = 0.7 / 1.02
    assert mo.anuidade(0.7, 0.02, 12) == pytest.approx(r * (1 - r**12) / (1 - r))
    nulo = mo.CenarioValor("V0", "nulo")
    assert mo.valor_incremental(50, 200, nulo) == 0
    cen = mo.CenarioValor("x", "", valor_ciclo_novo=10, retencao_novo=1, horizonte_ciclos=2,
                          valor_ciclo_base=4, retencao_base=0.5, retencao_base_extra=0.5)
    # 3 novos * 10 * 2 ciclos + 5 de base * 4 * [(1 + 1) - (0,5 + 0,25)]
    assert mo.valor_incremental(3, 5, cen) == pytest.approx(60 + 5 * 4 * 1.25)
    with pytest.raises(ValueError):
        mo.CenarioValor("y", "", retencao_base=0.9, retencao_base_extra=0.2)


def test_pareto_e_epsilon_restricao():
    pontos = {"a": (3, 1, 0), "b": (1, 3, 2), "c": (1, 2, 2), "d": (2, 2, 1)}
    assert mo.nao_dominados(pontos) == {"a", "b", "d"}
    assert mo.domina((1, 1), (1, 0)) and not mo.domina((1, 1), (1, 1))
    met = {k: {"pi": p[0], "u": p[1], "q": p[2]} for k, p in pontos.items()}
    assert mo.epsilon_restricao(met, lambda p: p["u"], [lambda p: p["q"] >= 1]) == "b"
    assert mo.epsilon_restricao(met, lambda p: p["u"], [lambda p: p["pi"] >= 2,
                                                         lambda p: p["q"] >= 1]) == "d"
    assert mo.epsilon_restricao(met, lambda p: p["u"], [lambda p: p["pi"] > 9]) is None
    empate = {"T010": {"u": 1}, "T005": {"u": 1}}
    assert mo.epsilon_restricao(empate, lambda p: p["u"], [], desempate=lambda k: int(k[1:])) == "T005"


def test_intervalos_t_e_bootstrap():
    m, s, i, u = mo.ic_t([1.0, 2.0, 3.0])
    assert (m, s) == (2.0, 1.0) and i == pytest.approx(2 - 4.302652729911275 / 3**0.5)
    assert mo.ic_t([5.0])[1:] == (None, None, None)
    r = mo.razao_bootstrap([10, 20, 30, 40], [1, 2, 3, 4], reamostras=500, semente=1)
    assert r[0] == 10 and r[1] == pytest.approx(10) and r[2] == pytest.approx(10)
    r = mo.razao_bootstrap([10, 0, 30, 5], [1, 2, 0, 4], reamostras=500, semente=1)
    assert r == mo.razao_bootstrap([10, 0, 30, 5], [1, 2, 0, 4], reamostras=500, semente=1)
    assert r[1] <= r[0] <= r[2]
    assert mo.razao_bootstrap([1, 2], [0, 0]) == (None, None, None)


def test_bootstrap_sem_replicas_validas_preserva_razao_sem_ic():
    assert mo.razao_bootstrap([1, 2], [0, 1], reamostras=1, semente=11) == (3.0, None, None)


@pytest.mark.parametrize("reamostras", [0, -1, 1.5])
def test_bootstrap_exige_numero_inteiro_positivo_de_reamostras(reamostras):
    with pytest.raises(ValueError, match="reamostras"):
        mo.razao_bootstrap([1, 2], [0, 1], reamostras=reamostras)


def _mini(tmp_path, **mudancas):
    dados = json.loads(CONFIG_V2.read_text(encoding="utf-8"))
    dados["modelo"]["periodos"] = 4
    dados.update(grade_bps=[0, 100, 200], sementes_calibracao=[31, 32], sementes_avaliacao=[41, 42, 43],
                 sensibilidade={"penalidade": [0.1]}, sensibilidade_grade_bps=[0, 200],
                 sensibilidade_n_calibracao=2, sensibilidade_n_avaliacao=3, bootstrap_reamostras=200)
    dados.update(mudancas)
    caminho = tmp_path / "config.json"
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return caminho


def test_config_v2_versionada_e_validada(tmp_path):
    cfg = v2.carregar(CONFIG_V2)
    assert max(cfg.grade_bps) == tc.MAX_FEE_BPS and 0 in cfg.grade_bps
    assert not set(cfg.sementes_calibracao) & set(cfg.sementes_avaliacao)
    assert len(cfg.sementes_avaliacao) >= 64
    assert cfg.cenarios_valor[0].valor_ciclo_novo == 0  # cenário sem valor futuro existe
    with pytest.raises(tc.FeeTooHigh):
        v2.carregar(_mini(tmp_path, grade_bps=[0, 100, 201]))
    with pytest.raises(ValueError, match="disjuntas"):
        v2.carregar(_mini(tmp_path, sementes_avaliacao=[31, 50]))
    with pytest.raises(ValueError, match="desconhecido"):
        v2.carregar(_mini(tmp_path, sensibilidade={"tarifa_fixa": [0.5]}))


def _ler(pasta, nome):
    with (pasta / nome).open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def test_tolerancia_de_margem_negativa_na_calibracao_avaliacao_e_piloto(tmp_path):
    cfg = v2.carregar(_mini(tmp_path, q_min_eur=[1], tolerancia_margem=[0, .1],
                            cenarios_valor=[dict(nome="V0", descricao="nulo")]))
    linhas = []
    for conjunto, sementes, pi_a in (("calibracao", cfg.sementes_calibracao, -100),
                                     ("avaliacao", cfg.sementes_avaliacao, -200)):
        for pol, regra, _ in v2.politicas_centrais(cfg, conjunto == "avaliacao"):
            for semente in sementes:
                linha = dict.fromkeys(v2.METRICAS_NUCLEO, 0)
                linha.update(conjunto=conjunto, politica=pol, semente=semente,
                             margem_liquida_brl=pi_a)
                if regra == "contrato":
                    linha.update(margem_liquida_brl=pi_a * 1.05, utilidade_usuarios_brl=10,
                                 volume_p2p_eur=10, novos_clientes=1, novos_atendidos=1)
                linhas.append(linha)
    analise = v2.analisar(cfg, linhas)
    zero, dez = analise["epsilon"]
    assert zero["status"] == "inviavel_na_grade"
    assert dez["pi_min_cal_brl"] == -110 and dez["politica"] == "T000"
    assert dez["restricoes_valem_na_avaliacao"] is True
    piloto_zero, piloto_dez = analise["piloto"]
    assert piloto_zero["vp_minimo_por_novo_atendido_brl"] == 5
    assert piloto_dez["pi_min_cal_brl"] == -110
    assert piloto_dez["vp_minimo_por_novo_atendido_brl"] == 0


def test_cli_mini_gera_saidas_coerentes(tmp_path):
    saida = tmp_path / "out"
    cfg = _mini(tmp_path, sensibilidade={"volatilidade": [.025]},
                q_min_eur=[.125, 500, 1_000], tolerancia_margem=[0, .025, .25, .50])
    analise = v2.main(["--config", str(cfg), "--out", str(saida), "--processos", "1"])
    for nome in ("bruto.csv", "calibracao.csv", "resumo.csv", "pareto.csv", "epsilon.csv",
                 "breakeven.csv", "contrafactual.csv", "sensibilidade.csv", "retencao.csv",
                 "condicoes_piloto.csv", "web-summary.json", "config.json",
                 "graficos/grade_tarifas.svg", "graficos/pareto_margem_utilidade.svg"):
        assert (saida / nome).exists(), nome
    bruto = _ler(saida, "bruto.csv")
    assert {r["semente"] for r in bruto if r["conjunto"] == "calibracao"} == {"31", "32"}
    assert {r["semente"] for r in bruto if r["conjunto"] == "avaliacao"} == {"41", "42", "43"}
    assert {r["executavel_no_contrato"] for r in bruto if r["politica"] == "C_hist"} == {"False"}
    assert all(float(r["tarifa_efetiva_max_fracao"]) <= 0.02
               for r in bruto if r["regra_tarifa"] == "contrato")
    # D é o argmax da margem média de calibração, só dentro da grade do contrato.
    cal = {r["politica"]: float(r["margem_liquida_brl"]) for r in _ler(saida, "calibracao.csv")}
    grade = {k: v for k, v in cal.items() if k.startswith("T")}
    assert analise["D"] == max(grade, key=lambda k: (round(grade[k], 6), -int(k[1:])))
    # Diferença pareada contra A confere com o bruto.
    ava = {(r["politica"], r["semente"]): float(r["margem_liquida_brl"]) for r in bruto
           if r["conjunto"] == "avaliacao"}
    dif = [ava["T100", s] - ava["A", s] for s in ("41", "42", "43")]
    linha = next(r for r in _ler(saida, "resumo.csv")
                 if r["politica"] == "T100" and r["metrica"] == "margem_liquida_brl")
    assert float(linha["dif_vs_A_media"]) == pytest.approx(sum(dif) / 3)
    # Break-even por atendido = perda média / atendidos médios.
    atend = {r["semente"]: float(r["novos_atendidos"]) for r in bruto
             if r["conjunto"] == "avaliacao" and r["politica"] == "T100"}
    be = next(r for r in _ler(saida, "breakeven.csv") if r["politica"] == "T100")
    if sum(atend.values()):
        assert float(be["be_por_atendido_brl"]) == pytest.approx(-sum(dif) / sum(atend.values()))
    web = json.loads((saida / "web-summary.json").read_text(encoding="utf-8"))
    assert "sintéticos" in web["aviso"] and web["teto_contrato_bps"] == 200
    c_hist = next(p for p in web["politicas"] if p["id"] == "C_hist")
    assert c_hist["executavel_no_contrato"] is False and "FeeTooHigh" in c_hist["nota"]
    eps = _ler(saida, "epsilon.csv")
    assert {r["status"] for r in eps} <= {"viavel", "inviavel_na_grade"}
    assert len(eps) == 5 * 3 * 4
    sens = next(r for r in _ler(saida, "sensibilidade.csv") if r["d_central"] == "True")
    assert web["sensibilidade_D_central"][0]["valor"] == float(sens["valor"]) == .025
    for secao, csv_linhas in (("epsilon", eps), ("condicoes_piloto", _ler(saida, "condicoes_piloto.csv"))):
        for item, linha_csv in zip(web[secao], csv_linhas, strict=True):
            assert item["q_min_eur"] == float(linha_csv["q_min_eur"])
            assert item["tolerancia_margem"] == float(linha_csv["tolerancia_margem"])


def test_paralelo_e_serial_dao_o_mesmo_bruto(tmp_path):
    cfg = v2.carregar(_mini(tmp_path))
    motor = cfg.config_motor()
    tarefas = [(motor, s, "avaliacao", v2.politicas_centrais(cfg, True)) for s in (41, 42)]
    assert v2.rodar(tarefas, processos=1) == v2.rodar(tarefas, processos=2)
