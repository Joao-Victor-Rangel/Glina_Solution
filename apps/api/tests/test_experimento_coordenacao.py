"""Coordenacao de mesas e o experimento com LLM: invariantes sem chamar provedor."""

import csv
import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / "experimentos"


def _modulo(nome: str):
    sys.path.insert(0, str(PASTA))
    spec = importlib.util.spec_from_file_location(nome, PASTA / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_coordenador_respeita_teto_e_referencia():
    mod = _modulo("avaliacao_coordenacao")
    for equipe in mod.gerar_equipes(120, 7):
        neg = mod.Negociador()
        linhas = {m: mod.avaliar(equipe, m, neg) for m in mod.METODOS}
        for metodo in ("divisao_fixa", "coordenado"):
            assert not linhas[metodo]["estourou_teto"]
            assert linhas[metodo]["mesas_fechadas"] <= linhas[metodo]["referencia_mesas"]
        # Sem coordenacao, cada mesa fecha o que fecharia sozinha com o proprio limite.
        assert linhas["sem_coordenacao"]["mesas_fechadas"] == linhas["sem_coordenacao"]["mesas_viaveis_isoladas"]
        # O coordenador so renegocia quem foi recusado, uma vez.
        assert linhas["coordenado"]["renegociacoes"] == linhas["coordenado"]["recusas"]
        assert linhas["coordenado"]["negociacoes"] == equipe_mesas(equipe) + linhas["coordenado"]["recusas"]
        assert all(l["economia_vs_direto"] >= 0 and l["ganho_vendedores"] >= 0 for l in linhas.values())


def equipe_mesas(equipe) -> int:
    return len(equipe["mesas"])


def test_referencia_conta_o_maximo_que_cabe():
    mod = _modulo("avaliacao_coordenacao")
    base = {"moeda": "EUR", "unidades": 10, "fee_bps": 0, "direto": 6200}
    mesas = [base | {"piso_vendedor": 5600}, base | {"moeda": "USD", "direto": 5200, "piso_vendedor": 4700},
             base | {"moeda": "GBP", "direto": 7400, "piso_vendedor": 9000}]  # a ultima nunca fecha
    assert mod.referencia({"teto": 10_300, "mesas": mesas}) == 2
    assert mod.referencia({"teto": 10_299, "mesas": mesas}) == 1
    assert mod.referencia({"teto": 4_699, "mesas": mesas}) == 0


def test_coordenacao_reprodutivel(tmp_path):
    mod = _modulo("avaliacao_coordenacao")
    for pasta in ("a", "b"):
        assert mod.main(["--equipes", "40", "--saida", str(tmp_path / pasta)]) == 0
    assert (tmp_path / "a" / "bruto.csv").read_bytes() == (tmp_path / "b" / "bruto.csv").read_bytes()
    with open(tmp_path / "a" / "resumo.csv", encoding="utf-8") as f:
        resumo = {r["metodo"]: r for r in csv.DictReader(f)}
    assert resumo["coordenado"]["equipes_com_estouro"] == "0" and resumo["divisao_fixa"]["equipes_com_estouro"] == "0"
    assert resumo["coordenado"]["chamadas_modelo"] == "0"


def test_experimentos_com_llm_nao_chamam_sem_chave(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    llm = _modulo("avaliacao_llm")
    assert llm.main(["--casos", "2", "--saida", str(tmp_path / "llm")]) == 2
    coord = _modulo("avaliacao_coordenacao")
    assert coord.main(["--modo", "ia", "--equipes", "2", "--saida", str(tmp_path / "c")]) == 2
    assert not (tmp_path / "llm").exists() and not (tmp_path / "c").exists()


def test_contador_soma_chamadas_e_custo():
    llm = _modulo("avaliacao_llm")
    c = llm.Contador(lambda *a, **k: ({"content": "{}"}, Decimal("0.001")))
    c([], final=True)
    c([], final=True)
    assert c.chamadas == 2 and c.custo == Decimal("0.002")
