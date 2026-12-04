"""Agentes LLM independentes na mesa de negociacao (plano final, secao 4, metodo 3).

Roda o modo ``ia`` da producao (dois agentes do modelo configurado, cada um so com o proprio
limite, e o mesmo arbitro) sobre os MESMOS casos sinteticos de ``avaliacao_multiagentes.py``
(mesma semente, primeiros N casos). Na mesma amostra roda tambem a regra equilibrada e o
solver de Nash, para a comparacao pareada.

Chama o provedor de verdade e gasta credito. O orcamento do experimento e um ``Limites``
proprio: ao chegar a ``--parada-usd`` o experimento para antes do proximo caso. Se o modelo
falhar num lance, a producao usa a regra naquele lance; a coluna ``origem`` registra isso.

A chave vem do ambiente (``OPENAI_API_KEY``) e nunca e impressa nem gravada. Uso (de apps/api):
    railway run --service api <python> experimentos/avaliacao_llm.py --casos 200
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from glina_api.agente import Limites, ModeloOpenAI  # noqa: E402

from avaliacao_multiagentes import gerar_casos, resumir, rodar_mesa, rodar_nash  # noqa: E402

METODO = "llm_equilibrado_equilibrado"
ESTILOS_LLM = ("equilibrado", "equilibrado")


class Contador:
    """Repassa a chamada ao modelo real e conta chamadas e custo desta mesa."""

    def __init__(self, modelo):
        self.modelo, self.chamadas, self.custo = modelo, 0, Decimal(0)

    def __call__(self, *a, **k):
        self.chamadas += 1
        mensagem, custo = self.modelo(*a, **k)
        self.custo += custo
        return mensagem, custo


def _gravar(caminho: Path, linhas: list[dict]) -> None:
    campos = list(dict.fromkeys(k for l in linhas for k in l))
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, campos)
        w.writeheader()
        for l in linhas:
            w.writerow({k: (round(v, 6) if isinstance(v, float) and k != "tempo_ms" else v) for k, v in l.items()})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", type=int, default=200)
    ap.add_argument("--semente", type=int, default=20261203)
    ap.add_argument("--universo", type=int, default=400, help="casos gerados; usa os primeiros --casos")
    ap.add_argument("--parada-usd", type=Decimal, default=Decimal("1.90"))
    ap.add_argument("--saida", type=Path, default=Path("experimentos/resultados/llm"))
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    modelo = ModeloOpenAI.do_ambiente()
    if modelo is None:
        print("Sem OPENAI_API_KEY no ambiente: nada foi chamado.")
        return 2
    limites = Limites(teto_usd=a.parada_usd)
    casos = gerar_casos(a.universo, a.semente)[: a.casos]
    a.saida.mkdir(parents=True, exist_ok=True)
    linhas: list[dict] = []
    feitos = 0
    inicio = time.time()
    for c in casos:
        if limites.gasto_usd >= a.parada_usd:
            print(f"Parada por orcamento: US$ {limites.gasto_usd:.4f} antes do caso {c['caso']}.")
            break
        contador = Contador(modelo)
        linha = rodar_mesa(c, METODO, lambda _m: contador, ESTILOS_LLM, limites=limites)
        linha["custo_api_usd"] = float(contador.custo)
        linhas.append(linha)
        linhas.append(rodar_mesa(c, "regra_equilibrado_equilibrado", None, ESTILOS_LLM))
        linhas.append(rodar_nash(c))
        feitos += 1
        _gravar(a.saida / "bruto.csv", linhas)
        print(f"caso {c['caso']:>3} {linha['origem']:<8} acordo={linha['acordo']!s:<5} lances={linha['lances']} "
              f"chamadas={contador.chamadas} gasto=US$ {limites.gasto_usd:.4f}", flush=True)
    resumo = resumir(linhas)
    for r in resumo:
        if r["metodo"] == METODO:
            r["custo_api_usd"] = sum(l.get("custo_api_usd", 0) for l in linhas if l["metodo"] == METODO)
            r["mesas_com_fallback_regra"] = sum(1 for l in linhas if l["metodo"] == METODO and l["origem"] != "ia")
    _gravar(a.saida / "resumo.csv", resumo)
    config = {
        "casos_pedidos": a.casos, "casos_rodados": feitos, "universo": a.universo, "semente": a.semente,
        "amostra": f"primeiros {feitos} casos de gerar_casos({a.universo}, {a.semente})",
        "modelo": modelo.modelo, "esforco_de_raciocinio_no_lance": modelo.esforco_curto,
        "preco_usd_1m": {"entrada": str(modelo.preco_entrada), "saida": str(modelo.preco_saida)},
        "estilos": {"vendedor": ESTILOS_LLM[0], "comprador": ESTILOS_LLM[1]},
        "parada_usd": str(a.parada_usd), "gasto_usd": str(limites.gasto_usd.quantize(Decimal("0.000001"))),
        "duracao_s": round(time.time() - inicio, 1), "data": time.strftime("%Y-%m-%d"),
        "aviso": "Casos sinteticos. Chamadas reais ao provedor; custo calculado pelo uso de tokens informado "
                 "na resposta e pelos precos acima.",
    }
    (a.saida / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for r in resumo:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
