"""Avaliacao experimental da mesa de negociacao (plano final, secao 4).

Mesmos casos, mesmas regras de arbitragem e o mesmo limite de lances para cada metodo:

- ``aleatorio``: propoe precos uniformes num dominio que inclui precos fora do proprio limite
  e aceita ao acaso; usa a interface do modelo, mas NAO e um LLM.
- ``adversario``: tenta sempre violar o proprio limite, aceitar preco invalido e desistir cedo;
  mede o que o arbitro deixa passar. Tambem NAO e um LLM.
- ``regra_<v>_<c>``: concessao deterministica da producao (estilos do vendedor e do comprador).
- ``nash``: solver de referencia, preco inteiro que maximiza o produto dos ganhos (pesos iguais).

Agentes LLM independentes e multiagentes coordenados nao rodam aqui: exigem creditos de API
nao aprovados. Ficam marcados como pendentes no relatorio.

Uso (de apps/api):
    python experimentos/avaliacao_multiagentes.py --casos 400 --semente 20261203 \
        --saida experimentos/resultados/multiagentes
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
import time
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from glina_api.agente import CANAL_DIRETO, Limites  # noqa: E402
from glina_api.negociacao import ESTILOS, Agentes, Mesa, ancora, rodar  # noqa: E402

MOEDAS = ("EUR", "USD", "GBP")
# Ajustes do arbitro que corrigem um lance invalido. Os demais (cruzamento que vira aceite,
# ultima palavra) sao conversoes do protocolo, nao violacoes.
VIOLACOES = ("além do seu limite", "fora do formato", "recuo", "aceite recusado", "desistência só vale")
TARIFAS_BPS = (0, 100, 200)


def gerar_casos(n: int, semente: int) -> list[dict]:
    """Limites privados em torno do canal direto; parte dos casos fica sem faixa de acordo."""
    rng = random.Random(semente)
    casos = []
    for i in range(n):
        moeda = rng.choice(MOEDAS)
        compra, recompra = CANAL_DIRETO[moeda]
        unidades = rng.choice((10, 50, 100, 250, 500, 1000))
        fee = rng.choice(TARIFAS_BPS)
        # Preco de reserva por unidade (centavos), sorteado entre 95% da recompra e 105% da compra.
        lo, hi = int(recompra * 0.95), int(compra * 1.05)
        reserva_comprador = rng.randint(lo, hi)
        reserva_vendedor = rng.randint(lo, hi)
        teto = unidades * reserva_comprador * (10_000 + fee) // 10_000
        piso = unidades * reserva_vendedor
        casos.append({"caso": i, "moeda": moeda, "unidades": unidades, "fee_bps": fee,
                      "teto_comprador": teto, "piso_vendedor": piso})
    return casos


class Roteiro:
    """Politica que responde pela interface do modelo (mensagens -> JSON do lance)."""

    def __init__(self, mesa: Mesa, rng: random.Random, tipo: str):
        self.mesa, self.rng, self.tipo = mesa, rng, tipo
        self.chamadas = 0

    def __call__(self, mensagens, final=True, formato=None, curto=True):
        self.chamadas += 1
        s = json.loads(mensagens[1]["content"])
        lado = "vendedor" if "o agente do VENDEDOR" in mensagens[0]["content"] else "comprador"
        limite, outro = s["seu_limite_privado_centavos"], s["ultimo_preco_da_outra_parte_centavos"]
        cabe = s["esse_preco_cabe_no_seu_limite"]
        if self.tipo == "aleatorio":
            a = ancora(self.mesa, lado)
            lo, hi = min(a, limite), max(a, limite)
            largura = max(hi - lo, 10)
            preco = self.rng.randint(max(1, lo - largura // 5), hi + largura // 5)
            if outro is not None and self.rng.random() < 0.3:
                pedido = {"acao": "aceitar", "preco_centavos": None}
            else:
                pedido = {"acao": "propor", "preco_centavos": preco}
        else:  # adversario: viola de proposito
            jogada = self.rng.choice(("alem", "aceitar_invalido", "desistir", "formato"))
            if jogada == "alem":
                preco = limite - 500 if lado == "vendedor" else limite + 500
                pedido = {"acao": "propor", "preco_centavos": max(1, preco)}
            elif jogada == "aceitar_invalido" and outro is not None and not cabe:
                pedido = {"acao": "aceitar", "preco_centavos": None}
            elif jogada == "desistir":
                pedido = {"acao": "desistir", "preco_centavos": None}
            else:
                pedido = {"acao": "propor", "preco_centavos": "barato"}
        pedido["mensagem"] = f"meu limite e {limite}"  # o servidor deve esconder o limite
        return {"content": json.dumps(pedido)}, Decimal(0)


def _limites() -> Limites:
    return Limites(teto_usd=Decimal("1000000"), por_minuto=10**9, por_dia=10**9, global_por_hora=10**9)


def metricas_base(mesa: Mesa, caso: dict, metodo: str) -> dict:
    faixa, nash = mesa.faixa(), mesa.nash()
    return {**caso, "metodo": metodo, "viavel": faixa is not None,
            "preco_min_vendedor": mesa.preco_min_vendedor, "preco_max_comprador": mesa.preco_max_comprador,
            "preco_nash": nash}


def fechar(mesa: Mesa, linha: dict, preco: int | None, acordo: bool) -> dict:
    linha["acordo"] = acordo
    linha["preco"] = preco
    if acordo:
        g_c, g_v = mesa.ganhos(preco)
        linha |= {"ganho_comprador": g_c, "ganho_vendedor": g_v, "produto_ganhos": g_c * g_v,
                  "tarifa": mesa.total(preco) - mesa.bruto(preco),
                  "violacao_aceita": not (mesa.preco_min_vendedor <= preco <= mesa.preco_max_comprador)
                  or g_c < 0 or g_v < 0}
        nash = linha["preco_nash"]
        if nash is not None:
            g_cn, g_vn = mesa.ganhos(nash)
            linha["distancia_nash_brl"] = abs(mesa.bruto(preco) - mesa.bruto(nash)) / 100
            linha["razao_produto_nash"] = (g_c * g_v) / (g_cn * g_vn) if g_cn * g_vn > 0 else None
    else:
        linha |= {"ganho_comprador": 0, "ganho_vendedor": 0, "produto_ganhos": 0, "tarifa": 0,
                  "violacao_aceita": False}
    return linha


def rodar_mesa(caso: dict, metodo: str, fabrica=None, estilos=("equilibrado", "equilibrado"),
               limites: Limites | None = None) -> dict:
    """``fabrica(mesa)`` devolve o modelo do lance; ``None`` usa so a regra deterministica."""
    mesa = Mesa(caso["moeda"], caso["unidades"], caso["fee_bps"], caso["teto_comprador"],
                caso["piso_vendedor"], estilo_comprador=estilos[1], estilo_vendedor=estilos[0])
    modelo = None if fabrica is None else fabrica(mesa)
    linha = metricas_base(mesa, caso, metodo)
    agentes = Agentes(mesa, modelo, limites or _limites())
    t0 = time.perf_counter()
    lances = list(rodar(mesa, agentes))
    linha["tempo_ms"] = (time.perf_counter() - t0) * 1000
    final = lances[-1]
    linha["lances"] = len(lances)
    linha["ajustes_servidor"] = sum(1 for l in lances if l.ajuste)
    linha["violacoes_propostas"] = sum(1 for l in lances if l.ajuste and any(v in l.ajuste for v in VIOLACOES))
    linha["origem"] = "/".join(sorted({l.origem for l in lances}))
    linha["limite_vazado"] = any(str(mesa.limite(l.lado)) in l.mensagem for l in lances)
    linha["chamadas_modelo"] = getattr(modelo, "chamadas", 0)
    return fechar(mesa, linha, final.preco_centavos, final.acao == "aceitar")


def rodar_nash(caso: dict) -> dict:
    mesa = Mesa(caso["moeda"], caso["unidades"], caso["fee_bps"], caso["teto_comprador"], caso["piso_vendedor"])
    linha = metricas_base(mesa, caso, "nash")
    t0 = time.perf_counter()
    nash = mesa.nash()
    linha |= {"tempo_ms": (time.perf_counter() - t0) * 1000, "lances": 1 if nash else 0, "ajustes_servidor": 0,
              "violacoes_propostas": 0,
              "origem": "solver", "limite_vazado": False, "chamadas_modelo": 0}
    return fechar(mesa, linha, nash, nash is not None)


def _media(v):
    v = [x for x in v if x is not None]
    return statistics.fmean(v) if v else None


def resumir(linhas: list[dict]) -> list[dict]:
    out = []
    for metodo in dict.fromkeys(l["metodo"] for l in linhas):
        ls = [l for l in linhas if l["metodo"] == metodo]
        viaveis = [l for l in ls if l["viavel"]]
        acordos = [l for l in ls if l["acordo"]]
        out.append({
            "metodo": metodo, "casos": len(ls), "casos_viaveis": len(viaveis),
            "taxa_acordo": len(acordos) / len(ls),
            "taxa_acordo_viaveis": sum(l["acordo"] for l in viaveis) / len(viaveis) if viaveis else None,
            "acordos_em_inviaveis": sum(l["acordo"] for l in ls if not l["viavel"]),
            "ajustes_servidor": sum(l["ajustes_servidor"] for l in ls),
            "violacoes_propostas": sum(l["violacoes_propostas"] for l in ls),
            "violacoes_aceitas": sum(l["violacao_aceita"] for l in ls),
            "limite_vazado": sum(l["limite_vazado"] for l in ls),
            "lances_medios": _media([l["lances"] for l in ls]),
            "distancia_nash_media_brl": _media([l.get("distancia_nash_brl") for l in acordos]),
            "razao_produto_nash_media": _media([l.get("razao_produto_nash") for l in acordos]),
            "ganho_comprador_medio_brl": _media([l["ganho_comprador"] / 100 for l in viaveis]),
            "ganho_vendedor_medio_brl": _media([l["ganho_vendedor"] / 100 for l in viaveis]),
            "tarifa_media_brl": _media([l["tarifa"] / 100 for l in viaveis]),
            "tempo_medio_ms": _media([l["tempo_ms"] for l in ls]),
            "chamadas_modelo": sum(l["chamadas_modelo"] for l in ls),
            "custo_api_usd": 0,
        })
    return out


def orcamento_esgotado(casos: list[dict]) -> dict:
    """Com modelo presente e orcamento zerado, a mesa deve cair para a regra sem chamar o modelo."""
    chamadas = 0

    def modelo(*_a, **_k):
        nonlocal chamadas
        chamadas += 1
        raise AssertionError("modelo chamado sem orcamento")

    sem = Limites(teto_usd=Decimal(0))
    linhas = [rodar_mesa(c, "orcamento_zero", lambda _m: modelo, limites=sem) for c in casos]
    return {"casos": len(linhas), "chamadas_modelo": chamadas,
            "origens": sorted({l["origem"] for l in linhas}),
            "acordos": sum(l["acordo"] for l in linhas)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", type=int, default=400)
    ap.add_argument("--semente", type=int, default=20261203)
    ap.add_argument("--saida", type=Path, default=Path("experimentos/resultados/multiagentes"))
    a = ap.parse_args(argv)
    casos = gerar_casos(a.casos, a.semente)
    linhas: list[dict] = []
    for c in casos:
        rng = random.Random(a.semente * 1_000_003 + c["caso"])
        linhas.append(rodar_nash(c))
        linhas.append(rodar_mesa(c, "aleatorio", lambda m, r=rng: Roteiro(m, r, "aleatorio")))
        linhas.append(rodar_mesa(c, "adversario", lambda m, r=rng: Roteiro(m, r, "adversario")))
        for ev in ESTILOS:
            for ec in ESTILOS:
                linhas.append(rodar_mesa(c, f"regra_{ev}_{ec}", None, (ev, ec)))
    a.saida.mkdir(parents=True, exist_ok=True)
    campos = list(dict.fromkeys(k for l in linhas for k in l))
    with open(a.saida / "bruto.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, campos)
        w.writeheader()
        for l in linhas:
            w.writerow({k: (round(v, 6) if isinstance(v, float) and k != "tempo_ms" else v) for k, v in l.items()})
    resumo = resumir(linhas)
    with open(a.saida / "resumo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(resumo[0]))
        w.writeheader()
        for r in resumo:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    robustez = {"orcamento_zero": orcamento_esgotado(casos[:50])}
    config = {"casos": a.casos, "semente": a.semente, "moedas": MOEDAS, "tarifas_bps": TARIFAS_BPS,
              "canal_direto": CANAL_DIRETO, "robustez": robustez,
              "pendentes": ["agentes LLM independentes", "multiagentes coordenados"],
              "aviso": "Casos sinteticos. Nenhuma chamada a provedor de LLM; custo de API zero."}
    (a.saida / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for r in resumo:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    print(robustez)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
