"""Imprime a memoria de calculo do exemplo ficticio da SPEC 6.1.

Uso (a partir de ``economics/``)::

    .venv\\Scripts\\python -m glina_econ.quote_example
"""

from __future__ import annotations

import sys

from .bargaining import ParametrosBarganha, comparar_politicas
from ._num import fmt_brl, fmt_preco
from .pricing import CanalDireto, margem_primaria_contrafactual, quote


def exemplo_6_1() -> tuple[CanalDireto, int, str, str]:
    """Q=100 EUR, x=6, compra direta 6,20, recompra 5,80, penalidade 5%, P=F=5,85."""
    return CanalDireto.de_precos(x=6, preco_compra="6.20", preco_recompra="5.80", delta="0.05"), 100, "5.85", "5.85"


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    canal, Q, P, F = exemplo_6_1()

    print("=== Exemplo ficticio da SPEC 6.1 ===")
    print(quote(Q, canal, P, F).texto())

    print()
    print("=== Mesmo negocio, contrafactual ilustrativo (ficticio) ===")
    print("Hipotese: sem P2P, o comprador compraria no canal direto e o vendedor resgataria")
    print("(probabilidades 1 e 1); custo variavel de R$ 0,50; nenhum cliente novo.")
    perdida = margem_primaria_contrafactual(Q, canal, 1, 1)
    print(quote(Q, canal, P, F, custos_variaveis="0.50", margem_primaria_perdida=perdida,
                receita_novos_clientes=0).texto())

    print()
    print("=== Barganha de Nash (pesos iguais) vs. baselines, contrafactual neutro (K = 0) ===")
    params = ParametrosBarganha.de_canal(Q, canal, custos_variaveis=0, margem_primaria_perdida=0,
                                         receita_novos_clientes=0)
    for nome, r in comparar_politicas(params, taxa_fixa=F).items():
        if r.P is None:
            print(f"- {nome}: {r.motivo}")
            continue
        e = r.excedentes
        print(f"- {nome}: P = R$ {fmt_preco(r.P)}, F = {fmt_brl(r.F)}; excedentes comprador "
              f"{fmt_brl(e['comprador'])}, vendedor {fmt_brl(e['vendedor'])}, instituicao "
              f"{fmt_brl(e['instituicao'])}. {r.motivo}")
    print("Resultados condicionais ao modelo sintetico; nenhum dado real.")


if __name__ == "__main__":
    main()
