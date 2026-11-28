"""Calibração, comparações pareadas e CLI do experimento sintético."""

import argparse
import csv
import json
from dataclasses import asdict, dataclass, replace
from math import sqrt
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter

from scipy.stats import t as student

from .config import Config
from .simulacao import avaliar_semente, gerar_entrada, simular


@dataclass(frozen=True)
class Calibracao:
    tarifa: float
    sementes: tuple[int, ...]
    margens: dict[float, float]  # BRL por trajetória


def calibrar(config: Config) -> Calibracao:
    """Escolhe a maior margem média. Em empate, publica a menor tarifa."""
    totais = dict.fromkeys(config.grade_tarifas, 0)
    for semente in config.sementes_calibracao:
        entrada = gerar_entrada(config, semente)
        for tarifa in totais:
            margem = simular(config, entrada, tarifa).metricas["margem_liquida_brl"]
            totais[tarifa] += round(100 * margem)
    escolhida = max(totais, key=lambda tarifa: (totais[tarifa], -tarifa))
    margens = {
        tarifa: total / (100 * len(config.sementes_calibracao)) for tarifa, total in totais.items()
    }
    return Calibracao(escolhida, config.sementes_calibracao, margens)


def avaliar(config: Config, tarifa_c: float):
    linhas = []
    for semente in config.sementes_avaliacao:
        entrada = gerar_entrada(config, semente)
        resultados = avaliar_semente(config, entrada, tarifa_c)
        tarifas = {"A": None, "B": config.tarifa_fixa, "C": tarifa_c}
        for cenario, resultado in resultados.items():
            linhas.append({
                "dados": "100% sintéticos", "cenario": cenario, "semente": semente,
                "tarifa_fracao": tarifas[cenario], **resultado.metricas,
            })
    return linhas


CAMPOS_RESUMO = ("dados", "comparacao", "metrica", "n", "media_origem", "media_destino",
                 "media", "desvio", "ic95_inf", "ic95_sup")


def resumir(linhas):
    n = len(linhas) // 3
    escala = student.ppf(0.975, n - 1) / sqrt(n) if n > 1 else None
    indices = {(r["cenario"], r["semente"]): r for r in linhas}
    sementes = sorted({r["semente"] for r in linhas})
    metricas = [k for k in linhas[0] if k not in ("dados", "cenario", "semente", "tarifa_fracao")]
    for origem, destino in ("AB", "AC", "BC"):
        for metrica in metricas:
            anteriores = [indices[origem, s][metrica] for s in sementes]
            posteriores = [indices[destino, s][metrica] for s in sementes]
            difs = [b - a for a, b in zip(anteriores, posteriores, strict=True)]
            media = mean(difs)
            desvio = stdev(difs) if n > 1 else None
            semi_ic = escala * desvio if n > 1 else None
            yield dict(dados="100% sintéticos", comparacao=f"{destino}-{origem}", metrica=metrica,
                       n=n, media_origem=mean(anteriores), media_destino=mean(posteriores),
                       media=media, desvio=desvio,
                       ic95_inf=media - semi_ic if n > 1 else None,
                       ic95_sup=media + semi_ic if n > 1 else None)


def _gravar_csv(caminho, linhas, campos):
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(linhas)


def _sensibilidade(config, tarifa_c):
    for parametro, valores in config.sensibilidade.items():
        for valor in valores:
            variacao = replace(config, **{parametro: valor})
            for linha in resumir(avaliar(variacao, tarifa_c)):
                yield dict(parametro=parametro, valor=valor, tarifa_c_fracao=tarifa_c, **linha)


def _estresse(config, tarifa_c):
    for nome, mudancas in config.estresse.items():
        variacao = replace(config, **mudancas)
        for linha in resumir(avaliar(variacao, tarifa_c)):
            yield dict(estresse=nome, alteracoes=json.dumps(mudancas, sort_keys=True),
                       tarifa_c_fracao=tarifa_c, **linha)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Digital Twin R09 com dados 100% sintéticos.")
    parser.add_argument("--config", type=Path, required=True, help="configuração JSON")
    parser.add_argument("--out", type=Path, required=True, help="diretório dos resultados")
    args = parser.parse_args(argv)
    inicio = perf_counter()
    try:
        config = Config(**json.loads(args.config.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError) as erro:
        parser.error(f"configuração inválida: {erro}")

    calibracao = calibrar(config)
    print(f"Dados 100% sintéticos. Tarifa C calibrada: {calibracao.tarifa:.4%} "
          f"com {len(calibracao.sementes)} sementes.", flush=True)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(
        json.dumps(asdict(config), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    grade = [
        dict(dados="100% sintéticos", tarifa_fracao=taxa, margem_media_brl=margem,
             selecionada=taxa == calibracao.tarifa, n=len(calibracao.sementes))
        for taxa, margem in sorted(calibracao.margens.items())
    ]
    _gravar_csv(out / "calibracao.csv", grade, grade[0].keys())
    bruto = avaliar(config, calibracao.tarifa)
    _gravar_csv(out / "bruto.csv", bruto, bruto[0].keys())
    _gravar_csv(out / "resumo.csv", resumir(bruto), CAMPOS_RESUMO)
    _gravar_csv(out / "sensibilidade.csv", _sensibilidade(config, calibracao.tarifa),
                ("parametro", "valor", "tarifa_c_fracao", *CAMPOS_RESUMO))
    _gravar_csv(out / "estresse.csv", _estresse(config, calibracao.tarifa),
                ("estresse", "alteracoes", "tarifa_c_fracao", *CAMPOS_RESUMO))
    print(f"Dados 100% sintéticos. {len(bruto)} linhas de avaliação central gravadas em {out}. "
          f"Tempo total: {perf_counter() - inicio:.2f} s.")
