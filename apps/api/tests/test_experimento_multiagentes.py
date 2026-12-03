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
    assert all(ra[m]["violacoes_propostas"] == "0" for m in ra if m.startswith("regra_"))
    config = json.loads((a / "config.json").read_text(encoding="utf-8"))
    assert config["robustez"]["orcamento_zero"]["chamadas_modelo"] == 0
    assert config["robustez"]["orcamento_zero"]["origens"] == ["regra"]
