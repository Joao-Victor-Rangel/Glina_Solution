import json
from pathlib import Path

from glina_api.exportar import exportar
from glina_api.explicacoes import ERROS, MOTIVOS


def test_catalogo_web_corresponde_a_exportacao(tmp_path):
    gerado = tmp_path / "explicacoes.json"
    exportar(gerado)
    versionado = Path(__file__).resolve().parents[2] / "web" / "src" / "data" / "explicacoes.json"
    texto = gerado.read_text(encoding="utf-8")
    assert versionado.read_text(encoding="utf-8") == texto
    catalogo = json.loads(texto)
    assert [m["codigo"] for m in catalogo["motivos"]] == list(MOTIVOS)
    assert [e["codigo"] for e in catalogo["erros"]] == list(ERROS)
    assert all(e["assinatura"].startswith(e["codigo"] + "(") and len(e["seletor"]) == 10 for e in catalogo["erros"])
