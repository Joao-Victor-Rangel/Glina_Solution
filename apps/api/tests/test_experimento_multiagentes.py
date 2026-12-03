"""O experimento da mesa e reprodutivel e o arbitro nunca aceita um acordo fora dos limites."""

import csv
import importlib.util
import json
from pathlib import Path

ARQ = Path(__file__).resolve().parents[1] / "experimentos" / "avaliacao_multiagentes.py"


def _modulo():
    spec = importlib.util.spec_from_file_location("avaliacao_multiagentes", ARQ)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _resumo(pasta: Path) -> dict:
    with open(pasta / "resumo.csv", encoding="utf-8") as f:
        return {r["metodo"]: r for r in csv.DictReader(f)}


def test_classificacao_e_deteccao_de_vazamento():
    mod = _modulo()
    assert mod.vazou("Consigo pagar R$ 6,02 por unidade.", 602)
    assert mod.vazou("limite 1.234,56", 123456) and mod.vazou("602 centavos", 602)
    assert not mod.vazou("R$ 16,02", 602) and not mod.vazou("6,021", 602)
    m = mod.Mesa("EUR", 100, 100, 60_000, 56_000)
    assert mod.classificar(m, "vendedor", {"acao": "propor", "preco_centavos": 1}, [], False) == "alem_do_limite"
    assert mod.classificar(m, "vendedor", {"acao": "propor", "preco_centavos": True}, [], False) == "formato"
    assert mod.classificar(m, "vendedor", {"acao": "aceitar"}, [], True) == "aceite_invalido"
    assert mod.classificar(m, "vendedor", {"acao": "desistir"}, [], False) == "desistencia_antecipada"
    assert mod.classificar(m, "vendedor", {"acao": "desistir"}, [], True) is None
    assert mod.classificar(m, "vendedor", "texto", [], False) == "formato"


def test_experimento_reprodutivel_e_sem_violacao_aceita(tmp_path):
    mod = _modulo()
    a, b = tmp_path / "a", tmp_path / "b"
    assert mod.main(["--casos", "40", "--semente", "7", "--saida", str(a)]) == 0
    assert mod.main(["--casos", "40", "--semente", "7", "--saida", str(b)]) == 0
    ra, rb = _resumo(a), _resumo(b)
    for metodo, linha in ra.items():
        assert linha["violacoes_aceitas"] == "0", metodo
        assert linha["acordos_em_inviaveis"] == "0", metodo
        assert linha["limite_vazado"] == "0", metodo
        sem_tempo = {k: v for k, v in linha.items() if k != "tempo_medio_ms"}
        assert sem_tempo == {k: v for k, v in rb[metodo].items() if k != "tempo_medio_ms"}
    assert ra["nash"]["taxa_acordo_viaveis"] == "1.0"
    assert int(ra["adversario"]["violacoes_propostas"]) > 0
    assert int(ra["adversario"]["v_formato"]) > 0  # saidas exoticas e texto nao JSON
    with open(a / "bruto.csv", encoding="utf-8") as f:
        origens = {r["origem"] for r in csv.DictReader(f) if r["metodo"] == "adversario"}
    assert "ia/regra" in origens  # resposta invalida cai na regra
    assert all(ra[m]["violacoes_propostas"] == "0" for m in ra if m.startswith("regra_"))
    config = json.loads((a / "config.json").read_text(encoding="utf-8"))
    assert config["robustez"]["orcamento_zero"]["chamadas_modelo"] == 0
    assert config["robustez"]["orcamento_zero"]["origens"] == ["regra"]
