"""Exporta o catálogo usado pela interface web."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .explicacoes import ERROS, MOTIVOS, _SELETORES


def exportar(saida: Path) -> None:
    por_erro = {d.nome: (d.assinatura, "0x" + s.hex()) for s, d in _SELETORES.items()}
    catalogo = {
        "motivos": [
            dict(asdict(motivo), indice=indice, assinatura=None, seletor=None)
            for indice, motivo in enumerate(MOTIVOS.values())
        ],
        "erros": [
            dict(asdict(erro), assinatura=por_erro[erro.codigo][0], seletor=por_erro[erro.codigo][1])
            for erro in ERROS.values()
        ],
    }
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(catalogo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", type=Path)
    exportar(parser.parse_args().saida)
