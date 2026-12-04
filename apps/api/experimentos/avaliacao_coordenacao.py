"""Multiagentes coordenados contra mesas independentes (plano final, secao 4, metodo 4).

Uma equipe compra 2 ou 3 moedas ao mesmo tempo com um teto total em reais. Cada moeda e uma
mesa da producao (``Mesa`` + ``rodar``, o mesmo arbitro). O que muda entre os metodos e so como
o teto da equipe chega as mesas:

- ``sem_coordenacao``: cada mesa negocia com o proprio limite (o custo da compra direta) e ninguem
  olha o teto da equipe. Mede quanto o teto estoura sem coordenador.
- ``divisao_fixa``: o teto e dividido antes, na proporcao do custo direto de cada moeda, e cada mesa
  negocia sozinha com a sua parte. Nunca estoura, mas a sobra de uma mesa nao ajuda outra.
- ``coordenado``: o metodo do Escritorio (``apps/web/src/lib/office.ts``). As mesas negociam com o
  proprio limite; o coordenador (codigo deterministico) reserva cada acordo em centavos na ordem
  das mesas, recusa o que passa do saldo e manda a mesa recusada renegociar uma vez com o saldo
  restante (sem passar do custo direto).
- ``referencia``: limite superior com informacao completa. Quantas mesas caberiam no teto se
  cada uma fechasse no menor total que o vendedor aceita. Nenhum metodo real conhece esse piso.

Modo ``regra`` (padrao) e deterministico e nao chama provedor. Modo ``ia`` usa o modelo da
producao (``OPENAI_API_KEY`` do ambiente, nunca impressa) e para no orcamento ``--parada-usd``.

Uso (de apps/api):
    python experimentos/avaliacao_coordenacao.py --equipes 300
    railway run --service api <python> experimentos/avaliacao_coordenacao.py --modo ia --equipes 100 \
        --parada-usd 0.80 --saida experimentos/resultados/coordenacao-ia
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import random
import statistics
import sys
import time
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from glina_api.agente import CANAL_DIRETO, Limites  # noqa: E402
from glina_api.negociacao import Mesa  # noqa: E402

from avaliacao_multiagentes import MOEDAS, TARIFAS_BPS, _limites, rodar_mesa  # noqa: E402

ESTILOS_EQUIPE = ("equilibrado", "equilibrado")
METODOS = ("sem_coordenacao", "divisao_fixa", "coordenado")


def gerar_equipes(n: int, semente: int) -> list[dict]:
    """Equipes de 2 ou 3 moedas distintas, pisos privados sorteados e teto entre 80% e 105% do direto."""
    rng = random.Random(semente)
    equipes = []
    for i in range(n):
        fee = rng.choice(TARIFAS_BPS)
        mesas = []
        for moeda in rng.sample(MOEDAS, rng.choice((2, 3))):
            compra, recompra = CANAL_DIRETO[moeda]
            unidades = rng.choice((10, 50, 100, 250, 500))
            reserva_vendedor = rng.randint(int(recompra * 0.95), int(compra * 1.05))
            mesas.append({"moeda": moeda, "unidades": unidades, "fee_bps": fee,
                          "direto": unidades * compra, "piso_vendedor": unidades * reserva_vendedor})
        soma_direto = sum(m["direto"] for m in mesas)
        teto = int(soma_direto * rng.uniform(0.80, 1.05))
        equipes.append({"equipe": i, "fee_bps": fee, "teto": teto, "mesas": mesas})
    return equipes


def _mesa(m: dict, limite: int) -> Mesa:
    return Mesa(m["moeda"], m["unidades"], m["fee_bps"], limite, m["piso_vendedor"])


def menor_total(m: dict) -> int | None:
    """Menor total (com tarifa) que o vendedor aceita, se couber no custo direto."""
    mesa = _mesa(m, m["direto"])
    return None if mesa.faixa() is None else mesa.total(mesa.preco_min_vendedor)


def referencia(equipe: dict) -> int:
    """Maximo de mesas que cabem no teto, cada uma no menor total aceito pelo vendedor."""
    minimos = [t for t in (menor_total(m) for m in equipe["mesas"]) if t is not None]
    for k in range(len(minimos), 0, -1):
        if any(sum(c) <= equipe["teto"] for c in itertools.combinations(minimos, k)):
            return k
    return 0


class Negociador:
    """Roda uma mesa da producao com um limite do comprador; conta negociacoes e custo."""

    def __init__(self, fabrica=None, limites: Limites | None = None):
        self.fabrica, self.limites = fabrica, limites or _limites()
        self.negociacoes = 0
        self.chamadas = 0
        self.custo = Decimal(0)
        self.origens: set[str] = set()

    def __call__(self, m: dict, limite: int) -> tuple[int, int] | None:
        """Devolve (total pago pelo comprador, valor recebido pelo vendedor) no acordo, ou None."""
        if limite <= 0:
            return None
        self.negociacoes += 1
        caso = {"moeda": m["moeda"], "unidades": m["unidades"], "fee_bps": m["fee_bps"],
                "teto_comprador": limite, "piso_vendedor": m["piso_vendedor"]}
        modelo = self.fabrica() if self.fabrica else None
        linha = rodar_mesa(caso, "mesa", (lambda _m: modelo) if modelo else None, ESTILOS_EQUIPE, self.limites)
        if modelo is not None:
            self.chamadas += modelo.chamadas
            self.custo += modelo.custo
        self.origens.add(linha["origem"])
        if not linha["acordo"]:
            return None
        assert not linha["violacao_aceita"]
        mesa = _mesa(m, limite)
        return mesa.total(linha["preco"]), mesa.bruto(linha["preco"])


def sem_coordenacao(equipe: dict, negociar: Negociador) -> dict:
    totais = [negociar(m, m["direto"]) for m in equipe["mesas"]]
    return {"totais": totais, "recusas": 0, "renegociacoes": 0}


def divisao_fixa(equipe: dict, negociar: Negociador) -> dict:
    soma = sum(m["direto"] for m in equipe["mesas"])
    totais = [negociar(m, min(m["direto"], equipe["teto"] * m["direto"] // soma)) for m in equipe["mesas"]]
    return {"totais": totais, "recusas": 0, "renegociacoes": 0}


def coordenado(equipe: dict, negociar: Negociador) -> dict:
    """Escritorio: reserva na ordem das mesas, recusa o que passa do saldo, renegocia uma vez."""
    teto = equipe["teto"]
    acordos = [negociar(m, m["direto"]) for m in equipe["mesas"]]
    reservado: list[tuple[int, int] | None] = [None] * len(acordos)

    def saldo(exceto: int | None = None) -> int:
        return teto - sum(r[0] for j, r in enumerate(reservado) if r is not None and j != exceto)

    recusadas = []
    for i, acordo in enumerate(acordos):
        if acordo is None:
            continue
        if acordo[0] <= saldo():
            reservado[i] = acordo
        else:
            recusadas.append(i)
    for i in recusadas:
        livre = saldo(i)
        acordo = negociar(equipe["mesas"][i], min(livre, equipe["mesas"][i]["direto"]))
        if acordo is not None and acordo[0] <= livre:
            reservado[i] = acordo
    return {"totais": reservado, "recusas": len(recusadas), "renegociacoes": len(recusadas)}


def avaliar(equipe: dict, metodo: str, negociar: Negociador) -> dict:
    antes = (negociar.negociacoes, negociar.chamadas, negociar.custo)
    r = {"sem_coordenacao": sem_coordenacao, "divisao_fixa": divisao_fixa, "coordenado": coordenado}[metodo](
        equipe, negociar)
    totais = r["totais"]
    fechadas = [i for i, t in enumerate(totais) if t is not None]
    gasto = sum(totais[i][0] for i in fechadas)
    mesas = equipe["mesas"]
    return {
        "equipe": equipe["equipe"], "metodo": metodo, "fee_bps": equipe["fee_bps"], "teto": equipe["teto"],
        "mesas": len(mesas), "moedas": "+".join(m["moeda"] for m in mesas),
        "mesas_viaveis_isoladas": sum(menor_total(m) is not None for m in mesas),
        "referencia_mesas": referencia(equipe),
        "mesas_fechadas": len(fechadas), "gasto": gasto,
        "estourou_teto": gasto > equipe["teto"], "excesso": max(0, gasto - equipe["teto"]),
        "economia_vs_direto": sum(mesas[i]["direto"] - totais[i][0] for i in fechadas),
        "ganho_vendedores": sum(totais[i][1] - mesas[i]["piso_vendedor"] for i in fechadas),
        "recusas": r["recusas"], "renegociacoes": r["renegociacoes"],
        "negociacoes": negociar.negociacoes - antes[0], "chamadas_modelo": negociar.chamadas - antes[1],
        "custo_api_usd": float(negociar.custo - antes[2]),
    }


def resumir(linhas: list[dict]) -> list[dict]:
    out = []
    for metodo in dict.fromkeys(l["metodo"] for l in linhas):
        ls = [l for l in linhas if l["metodo"] == metodo]
        mesas = sum(l["mesas"] for l in ls)
        fechadas = sum(l["mesas_fechadas"] for l in ls)
        ref = sum(l["referencia_mesas"] for l in ls)
        estouros = [l for l in ls if l["estourou_teto"]]
        out.append({
            "metodo": metodo, "equipes": len(ls), "mesas": mesas,
            "mesas_viaveis_isoladas": sum(l["mesas_viaveis_isoladas"] for l in ls),
            "referencia_mesas": ref, "mesas_fechadas": fechadas,
            "fechadas_sobre_referencia": fechadas / ref if ref else None,
            "equipes_com_estouro": len(estouros),
            "excesso_medio_brl_quando_estoura": statistics.fmean(l["excesso"] for l in estouros) / 100 if estouros else 0,
            "mesas_fechadas_dentro_do_teto": sum(l["mesas_fechadas"] for l in ls if not l["estourou_teto"]),
            "economia_media_brl_por_mesa_fechada": (sum(l["economia_vs_direto"] for l in ls) / fechadas / 100
                                                    if fechadas else None),
            "ganho_vendedor_medio_brl_por_mesa_fechada": (sum(l["ganho_vendedores"] for l in ls) / fechadas / 100
                                                          if fechadas else None),
            "recusas": sum(l["recusas"] for l in ls), "renegociacoes": sum(l["renegociacoes"] for l in ls),
            "negociacoes_por_equipe": statistics.fmean(l["negociacoes"] for l in ls),
            "chamadas_modelo": sum(l["chamadas_modelo"] for l in ls),
            "custo_api_usd": round(sum(l["custo_api_usd"] for l in ls), 6),
        })
    return out


def _gravar(caminho: Path, linhas: list[dict]) -> None:
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for l in linhas for k in l)))
        w.writeheader()
        for l in linhas:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in l.items()})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--equipes", type=int, default=300)
    ap.add_argument("--semente", type=int, default=20261204)
    ap.add_argument("--modo", choices=("regra", "ia"), default="regra")
    ap.add_argument("--parada-usd", type=Decimal, default=Decimal("0.80"))
    ap.add_argument("--saida", type=Path, default=Path("experimentos/resultados/coordenacao"))
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    equipes = gerar_equipes(a.equipes, a.semente)
    fabrica, limites, info_modelo = None, None, None
    if a.modo == "ia":
        from glina_api.agente import ModeloOpenAI

        from avaliacao_llm import Contador
        modelo = ModeloOpenAI.do_ambiente()
        if modelo is None:
            print("Sem OPENAI_API_KEY no ambiente: nada foi chamado.")
            return 2
        fabrica = lambda: Contador(modelo)  # noqa: E731
        limites = Limites(teto_usd=a.parada_usd)
        info_modelo = {"modelo": modelo.modelo, "esforco_de_raciocinio_no_lance": modelo.esforco_curto,
                       "preco_usd_1m": {"entrada": str(modelo.preco_entrada), "saida": str(modelo.preco_saida)}}
    negociar = Negociador(fabrica, limites)
    a.saida.mkdir(parents=True, exist_ok=True)
    linhas: list[dict] = []
    inicio = time.time()
    feitas = 0
    for e in equipes:
        if limites is not None and limites.gasto_usd >= a.parada_usd:
            print(f"Parada por orcamento: US$ {limites.gasto_usd:.4f} antes da equipe {e['equipe']}.")
            break
        bloco = [avaliar(e, metodo, negociar) for metodo in METODOS]
        bloco.append({**{k: bloco[0][k] for k in ("equipe", "fee_bps", "teto", "mesas", "moedas",
                                                  "mesas_viaveis_isoladas", "referencia_mesas")},
                      "metodo": "referencia", "mesas_fechadas": bloco[0]["referencia_mesas"]})
        linhas.extend(bloco)
        feitas += 1
        if a.modo == "ia":
            _gravar(a.saida / "bruto.csv", linhas)
            print(f"equipe {e['equipe']:>3} gasto=US$ {limites.gasto_usd:.4f}", flush=True)
    _gravar(a.saida / "bruto.csv", linhas)
    resumo = resumir([l for l in linhas if l["metodo"] != "referencia"])
    _gravar(a.saida / "resumo.csv", resumo)
    config = {"equipes_pedidas": a.equipes, "equipes_rodadas": feitas, "semente": a.semente, "modo": a.modo,
              "estilos": {"vendedor": ESTILOS_EQUIPE[0], "comprador": ESTILOS_EQUIPE[1]},
              "origens_dos_lances": sorted(negociar.origens),
              "teto_da_equipe": "uniforme entre 80% e 105% da soma dos custos diretos",
              "aviso": "Casos sinteticos." + (" Chamadas reais ao provedor." if a.modo == "ia" else
                                              " Nenhuma chamada a provedor de LLM.")}
    if info_modelo:
        config |= info_modelo | {"parada_usd": str(a.parada_usd), "gasto_usd": str(limites.gasto_usd)}
    config["duracao_s"] = round(time.time() - inicio, 1)
    (a.saida / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for r in resumo:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
