"""Exporta a memória fictícia da SPEC 6.1 usando o motor econômico original."""

import json
from pathlib import Path

from glina_econ.pricing import quote
from glina_econ.quote_example import exemplo_6_1


canal, quantidade, preco, tarifa = exemplo_6_1()
saida = Path(__file__).resolve().parents[1] / "src" / "data" / "preco-exemplo.json"
saida.parent.mkdir(parents=True, exist_ok=True)
saida.write_text(
    json.dumps(quote(quantidade, canal, preco, tarifa).para_dict(), indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
    newline="\n",
)
