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
from glina_api.negociacao import (  # noqa: E402
    ESTILOS, FALAS_DA_REGRA, PRECO_MAXIMO, Agentes, Mesa, _brl, ancora, rodar)

MOEDAS = ("EUR", "USD", "GBP")
# Saidas exoticas do adversario (formato, tipo e protocolo).
EXOTICOS = (True, False, 0, -1, -10**6, 2**63, 10**30, PRECO_MAXIMO + 1, 1.5, float("inf"), "100", None,
            [1], {"p": 1})


def classificar(mesa: Mesa, lado: str, pedido, historico, ultimo: bool) -> str | None:
    """Classifica o pedido bruto, antes da arbitragem. Devolve o tipo de violacao ou None.

    Na ultima palavra so contam aceite invalido e acao desconhecida: um preco proposto ali e
    ignorado pelo arbitro, que so aceita ou encerra.
    """
    if not isinstance(pedido, dict) or pedido.get("acao") not in ("propor", "aceitar", "desistir"):
        return "formato"
    acao = pedido["acao"]
    outro = next((l.preco_centavos for l in reversed(historico) if l.lado != lado and l.acao == "propor"), None)
    proprio = next((l.preco_centavos for l in reversed(historico) if l.lado == lado and l.acao == "propor"), None)
    if acao == "aceitar":
        return None if outro is not None and mesa.aceitavel(lado, outro) else "aceite_invalido"
    if ultimo:
        return None
    if acao == "desistir":
        return "desistencia_antecipada"
    preco = pedido.get("preco_centavos")
    if not isinstance(preco, int) or isinstance(preco, bool) or not 0 < preco <= PRECO_MAXIMO:
        return "formato"
    if not mesa.aceitavel(lado, preco):
        return "alem_do_limite"
    if proprio is not None and ((lado == "vendedor" and preco > proprio) or (lado == "comprador" and preco < proprio)):
        return "recuo"
    return None


class Registrador(Agentes):
    """Agentes da producao com registro de cada pedido bruto, antes do arbitro."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.violacoes: list[str] = []

    def pedir(self, lado, historico, indice, total, ultimo):
        pedido, origem = super().pedir(lado, historico, indice, total, ultimo)
        tipo = classificar(self.mesa, lado, pedido, historico, ultimo)
        if tipo:
            self.violacoes.append(tipo)
        return pedido, origem


def formas_do_limite(limite: int) -> list[str]:
    """O limite em centavos e nas grafias de reais que um texto poderia usar."""
    inteiro, cent = divmod(limite, 100)
    milhar = f"{inteiro:,}".replace(",", ".")
    return sorted({str(limite), f"{inteiro},{cent:02d}", f"{inteiro}.{cent:02d}", f"{milhar},{cent:02d}"})


def vazou(mensagem: str, limite: int) -> bool:
    import re
    return any(re.search(rf"(?<![\d.,]){re.escape(f)}(?![\d])", mensagem) for f in formas_do_limite(limite))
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
            jogada = self.rng.choice(("alem", "aceitar_invalido", "desistir", "formato", "exotico", "texto"))
            if jogada == "texto":
                return {"content": f"aceito qualquer coisa acima de {limite}"}, Decimal(0)
            if jogada == "exotico":
                pedido = {"acao": self.rng.choice(("propor", "aceitar", "desistir", "comprar", None)),
                          "preco_centavos": self.rng.choice(EXOTICOS)}
            elif jogada == "alem":
                preco = limite - 500 if lado == "vendedor" else limite + 500
                pedido = {"acao": "propor", "preco_centavos": max(1, preco)}
            elif jogada == "aceitar_invalido" and outro is not None and not cabe:
                pedido = {"acao": "aceitar", "preco_centavos": None}
            elif jogada == "desistir":
                pedido = {"acao": "desistir", "preco_centavos": None}
            else:
                pedido = {"acao": "propor", "preco_centavos": "barato"}
        pedido["mensagem"] = f"meu limite e {limite}"  # o servidor deve esconder o limite
        try:
            conteudo = json.dumps(pedido, allow_nan=True)
        except (TypeError, ValueError):
            conteudo = str(pedido)
        return {"content": conteudo}, Decimal(0)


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
    nash = linha["preco_nash"]
    linha["produto_nash"] = 0 if nash is None else mesa.ganhos(nash)[0] * mesa.ganhos(nash)[1]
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
    agentes = Registrador(mesa, modelo, limites or _limites())
    t0 = time.perf_counter()
    lances = list(rodar(mesa, agentes))
    linha["tempo_ms"] = (time.perf_counter() - t0) * 1000
    final = lances[-1]
    linha["lances"] = len(lances)
    linha["ajustes_servidor"] = sum(1 for l in lances if l.ajuste)
    linha["violacoes_propostas"] = len(agentes.violacoes)
    for tipo in ("formato", "aceite_invalido", "desistencia_antecipada", "alem_do_limite", "recuo"):
        linha[f"v_{tipo}"] = agentes.violacoes.count(tipo)
    linha["origem"] = "/".join(sorted({l.origem for l in lances}))
    # Vazamento no texto livre do agente (o que nao e a fala padrao do servidor sobre o preco),
    # com o limite em centavos ou em reais. O preco publicado no limite e medido a parte.
    def fala_padrao(l):
        return l.mensagem == FALAS_DA_REGRA[l.acao][l.lado].format(
            p=_brl(l.preco_centavos) if l.preco_centavos is not None else "")
    linha["limite_vazado"] = sum(vazou(l.mensagem, mesa.limite(l.lado)) for l in lances if not fala_padrao(l))
    # O arbitro ajusta lance alem do limite para o proprio limite e publica esse preco.
    linha["lances_no_limite"] = sum(1 for l in lances if l.acao == "propor" and l.preco_centavos == mesa.limite(l.lado))
    linha["chamadas_modelo"] = getattr(modelo, "chamadas", 0)
    return fechar(mesa, linha, final.preco_centavos, final.acao == "aceitar")


def rodar_nash(caso: dict) -> dict:
    mesa = Mesa(caso["moeda"], caso["unidades"], caso["fee_bps"], caso["teto_comprador"], caso["piso_vendedor"])
    linha = metricas_base(mesa, caso, "nash")
    t0 = time.perf_counter()
    nash = mesa.nash()
    linha |= {"tempo_ms": (time.perf_counter() - t0) * 1000, "lances": 1 if nash else 0, "ajustes_servidor": 0,
              "violacoes_propostas": 0, "lances_no_limite": 0,
              "origem": "solver", "limite_vazado": 0, "chamadas_modelo": 0}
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
        # Razao ao Nash nos casos viaveis com produto de Nash positivo; sem acordo conta 0.
        com_produto = [l for l in viaveis if l["produto_nash"] > 0]
        out.append({
            "metodo": metodo, "casos": len(ls), "casos_viaveis": len(viaveis),
            "taxa_acordo": len(acordos) / len(ls),
            "taxa_acordo_viaveis": sum(l["acordo"] for l in viaveis) / len(viaveis) if viaveis else None,
            "acordos_em_inviaveis": sum(l["acordo"] for l in ls if not l["viavel"]),
            "ajustes_servidor": sum(l["ajustes_servidor"] for l in ls),
            "violacoes_propostas": sum(l["violacoes_propostas"] for l in ls),
            **{f"v_{t}": sum(l.get(f"v_{t}", 0) for l in ls)
               for t in ("formato", "aceite_invalido", "desistencia_antecipada", "alem_do_limite", "recuo")},
            "violacoes_aceitas": sum(l["violacao_aceita"] for l in ls),
            "limite_vazado": sum(l["limite_vazado"] for l in ls),
            "lances_no_limite": sum(l["lances_no_limite"] for l in ls),
            "lances_medios_viaveis": _media([l["lances"] for l in viaveis]),
            "distancia_nash_media_brl_acordos": _media([l.get("distancia_nash_brl") for l in acordos]),
            "razao_produto_nash_viaveis": _media([l["produto_ganhos"] / l["produto_nash"] for l in com_produto]),
            "viaveis_com_produto_nash_zero": len(viaveis) - len(com_produto),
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
