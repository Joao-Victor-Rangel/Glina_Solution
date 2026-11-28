"""Gráficos SVG estáticos do experimento v2, sem dependências além da biblioteca padrão.

O venv do projeto não tem matplotlib; por isso os gráficos são SVG escritos à mão. Cada ponto
tem ``<title>`` (dica ao passar o mouse) e os mesmos números estão nos CSVs ao lado.
"""

from html import escape
from math import floor, log10
from pathlib import Path

SUPERFICIE = "#fcfcfb"
TEXTO = "#0b0b0b"
TEXTO_2 = "#52514e"
GRADE = "#e4e3df"
SERIES = ("#2a78d6", "#eb6834", "#1baf7a")  # paleta de referência validada (3 primeiras)


def _fmt(v):
    if v is None:
        return "–"
    if float(v).is_integer() and abs(v) < 1000:
        return f"{int(v)}"
    if abs(v) >= 1000:
        return f"{v:,.0f}".replace(",", ".")
    return f"{v:.1f}".replace(".", ",") if abs(v) < 100 else f"{v:.0f}"


def _ticks(lo, hi, n=5):
    if hi <= lo:
        hi = lo + 1
    bruto = (hi - lo) / n
    mag = 10 ** floor(log10(bruto))
    passo = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= bruto)
    inicio = floor(lo / passo) * passo
    ticks = []
    v = inicio
    while v <= hi + passo * 1e-9:
        ticks.append(round(v, 10))
        v += passo
    return ticks


class Painel:
    """Um painel cartesiano com escala linear em x e y."""

    def __init__(self, x0, y0, w, h, xlim, ylim, titulo, xrot="", yrot=""):
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        yt = _ticks(*ylim)
        self.xlim, self.ylim = xlim, (min(yt[0], ylim[0]), max(yt[-1], ylim[1]))
        self.partes = [f'<text x="{x0}" y="{y0 - (24 if yrot else 14)}" font-size="13" font-weight="600" '
                       f'fill="{TEXTO}">{escape(titulo)}</text>']
        for t in yt:
            y = self.py(t)
            self.partes.append(f'<line x1="{x0}" x2="{x0 + w}" y1="{y:.1f}" y2="{y:.1f}" '
                               f'stroke="{GRADE}" stroke-width="1"/>')
            self.partes.append(f'<text x="{x0 - 6}" y="{y + 4:.1f}" font-size="11" '
                               f'text-anchor="end" fill="{TEXTO_2}">{_fmt(t)}</text>')
        for t in _ticks(*xlim):
            if xlim[0] <= t <= xlim[1]:
                x = self.px(t)
                self.partes.append(f'<text x="{x:.1f}" y="{y0 + h + 16}" font-size="11" '
                                   f'text-anchor="middle" fill="{TEXTO_2}">{_fmt(t)}</text>')
        if xrot:
            self.partes.append(f'<text x="{x0 + w / 2}" y="{y0 + h + 32}" font-size="11" '
                               f'text-anchor="middle" fill="{TEXTO_2}">{escape(xrot)}</text>')
        if yrot:
            self.partes.append(f'<text x="{x0}" y="{y0 - 8}" font-size="11" '
                               f'fill="{TEXTO_2}">{escape(yrot)}</text>')

    def px(self, x):
        a, b = self.xlim
        return self.x0 + (x - a) / ((b - a) or 1) * self.w

    def py(self, y):
        a, b = self.ylim
        return self.y0 + self.h - (y - a) / ((b - a) or 1) * self.h

    def zero(self, rotulo=None):
        if self.ylim[0] <= 0 <= self.ylim[1]:
            y = self.py(0)
            self.partes.append(f'<line x1="{self.x0}" x2="{self.x0 + self.w}" y1="{y:.1f}" '
                               f'y2="{y:.1f}" stroke="{TEXTO_2}" stroke-width="1"/>')
            if rotulo:
                self.partes.append(f'<text x="{self.x0 + self.w - 2}" y="{y - 5:.1f}" '
                                   f'font-size="11" text-anchor="end" fill="{TEXTO_2}">'
                                   f'{escape(rotulo)}</text>')

    def faixa(self, xs, inf, sup, cor):
        pts = [(self.px(x), self.py(v)) for x, v in zip(xs, sup)]
        pts += [(self.px(x), self.py(v)) for x, v in reversed(list(zip(xs, inf)))]
        caminho = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.partes.append(f'<polygon points="{caminho}" fill="{cor}" fill-opacity="0.15" '
                           f'stroke="none"/>')

    def linha(self, xs, ys, cor, dicas=None, rotulo=None):
        caminho = " ".join(f"{self.px(x):.1f},{self.py(y):.1f}" for x, y in zip(xs, ys))
        self.partes.append(f'<polyline points="{caminho}" fill="none" stroke="{cor}" '
                           f'stroke-width="2" stroke-linejoin="round"/>')
        for i, (x, y) in enumerate(zip(xs, ys)):
            dica = f"<title>{escape(dicas[i])}</title>" if dicas else ""
            self.partes.append(f'<circle cx="{self.px(x):.1f}" cy="{self.py(y):.1f}" r="4" '
                               f'fill="{cor}" stroke="{SUPERFICIE}" stroke-width="2">{dica}'
                               f'</circle>')
        if rotulo:
            self.partes.append(f'<text x="{self.px(xs[-1]) + 8:.1f}" y="{self.py(ys[-1]) + 4:.1f}" '
                               f'font-size="11" fill="{TEXTO}">{escape(rotulo)}</text>')

    def ponto(self, x, y, cor, rotulo=None, dica=None, inf=None, sup=None, horizontal=False):
        if inf is not None and sup is not None:
            if horizontal:
                self.partes.append(f'<line x1="{self.px(inf):.1f}" x2="{self.px(sup):.1f}" '
                                   f'y1="{self.py(y):.1f}" y2="{self.py(y):.1f}" stroke="{cor}" '
                                   f'stroke-width="2"/>')
            else:
                self.partes.append(f'<line x1="{self.px(x):.1f}" x2="{self.px(x):.1f}" '
                                   f'y1="{self.py(inf):.1f}" y2="{self.py(sup):.1f}" stroke="{cor}" '
                                   f'stroke-width="2"/>')
        d = f"<title>{escape(dica)}</title>" if dica else ""
        self.partes.append(f'<circle cx="{self.px(x):.1f}" cy="{self.py(y):.1f}" r="4.5" '
                           f'fill="{cor}" stroke="{SUPERFICIE}" stroke-width="2">{d}</circle>')
        if rotulo:
            self.partes.append(f'<text x="{self.px(x) + 8:.1f}" y="{self.py(y) - 6:.1f}" '
                               f'font-size="11" fill="{TEXTO}">{escape(rotulo)}</text>')


def _svg(largura, altura, titulo, nota, paineis, extras=()):
    corpo = "\n".join(p for painel in paineis for p in painel.partes)
    corpo += "\n" + "\n".join(extras)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}" '
            f'width="{largura}" height="{altura}" font-family="system-ui, -apple-system, '
            f'Segoe UI, sans-serif" role="img" aria-label="{escape(titulo)}">\n'
            f'<title>{escape(titulo)}</title>\n'
            f'<rect width="100%" height="100%" fill="{SUPERFICIE}"/>\n'
            f'<text x="24" y="28" font-size="15" font-weight="600" fill="{TEXTO}">'
            f'{escape(titulo)}</text>\n'
            f'<text x="24" y="{altura - 12}" font-size="11" fill="{TEXTO_2}">{escape(nota)}</text>\n'
            f'{corpo}\n</svg>\n')


def _lim(*series, folga=0.06):
    vals = [v for s in series for v in s if v is not None]
    lo, hi = min(vals), max(vals)
    d = (hi - lo) or abs(hi) or 1
    return lo - folga * d, hi + folga * d


NOTA = "Dados 100% sintéticos. Médias nas sementes de avaliação; faixas = IC 95% (t pareado)."


def grafico_grade(cfg, analise):
    res = {(r["politica"], r["metrica"]): r for r in analise["resumo"]}
    xs = list(cfg.grade_bps)
    pols = [f"T{b:03d}" for b in xs]
    especs = [
        ("margem_liquida_brl", True, "Δ margem institucional vs A (BRL)"),
        ("utilidade_usuarios_brl", True, "Δ utilidade dos usuários vs A (BRL-eq.)"),
        ("volume_p2p_eur", False, "Volume P2P (EUR por trajetória)"),
        ("novos_atendidos", False, "Novos clientes atendidos por trajetória"),
    ]
    paineis = []
    for i, (metrica, dif, titulo) in enumerate(especs):
        chave = "dif_vs_A_" if dif else ""
        med = [res[p, metrica][f"{chave}media" if dif else "media"] for p in pols]
        inf = [res[p, metrica][f"{chave}ic95_inf"] for p in pols]
        sup = [res[p, metrica][f"{chave}ic95_sup"] for p in pols]
        ylim = _lim(inf, sup, [0] if dif else [])
        if not dif:
            ylim = (0, ylim[1])
        x0, y0 = 90 + (i % 2) * 450, 80 + (i // 2) * 270
        painel = Painel(x0, y0, 360, 180, (0, 200), ylim, titulo, xrot="tarifa (bps sobre o bruto)")
        painel.faixa(xs, inf, sup, SERIES[0])
        if dif:
            painel.zero("A = 0")
        dicas = [f"{b} bps: {_fmt(m)} [{_fmt(a)}; {_fmt(c)}]" for b, m, a, c in zip(xs, med, inf, sup)]
        painel.linha(xs, med, SERIES[0], dicas)
        d = _bps(analise["D"])
        if d is not None:
            j = xs.index(d)
            painel.ponto(d, med[j], SERIES[1], rotulo="D")
        paineis.append(painel)
    n = len(cfg.sementes_avaliacao)
    return _svg(980, 620, f"Políticas na grade de tarifas do contrato (0 a 200 bps, n = {n})",
                NOTA, paineis)


def _bps(pol):
    return int(pol[1:]) if pol and pol.startswith("T") else None


def grafico_pareto(cfg, analise):
    """Δ(Pi + V) contra ΔU para até três cenários de valor, pontos ordenados pela tarifa."""
    cenarios = [cfg.cenarios_valor[i] for i in sorted({0, len(cfg.cenarios_valor) // 2,
                                                         len(cfg.cenarios_valor) - 1})][:3]
    linhas = [r for r in analise["pareto"] if r["definicao_volume"] == "eur"]
    pi_a = analise["pi_a_ava"]
    u_a = analise["medias_ava"]["A"]["utilidade_usuarios_brl"]
    series = []
    for cen in cenarios:
        pts = sorted((r for r in linhas if r["cenario_valor"] == cen.nome and r["politica"] != "A"),
                     key=lambda r: r["tarifa_bps"])
        series.append((cen, pts))
    xs = [r["u_ava"] - u_a for _, pts in series for r in pts] + [0]
    ys = [r["pi_mais_v_ava"] - pi_a for _, pts in series for r in pts] + [0]
    xlim = _lim(xs)
    painel = Painel(110, 90, 760, 380, (xlim[0], xlim[1] + 0.12 * (xlim[1] - xlim[0])), _lim(ys),
                    "Δ(Π + V) contra ΔU, por cenário de V",
                    xrot="Δ utilidade dos usuários vs A (BRL-eq.)", yrot="Δ(Π + V) vs A (BRL)")
    painel.zero("Π de A")
    painel.ponto(0, 0, TEXTO_2, rotulo="A", dica="A: só primário")
    for cor, (cen, pts) in zip(SERIES, series):
        x = [r["u_ava"] - u_a for r in pts]
        y = [r["pi_mais_v_ava"] - pi_a for r in pts]
        dicas = [f"{cen.nome}, {r['tarifa_bps']} bps: ΔU {_fmt(a)}, Δ(Π+V) {_fmt(b)}"
                 + (" (não dominado)" if r["nao_dominado_avaliacao"] else " (dominado)")
                 for r, a, b in zip(pts, x, y)]
        painel.linha(x, y, cor, dicas)
        painel.partes.append(f'<text x="{painel.px(x[0]) + 9:.1f}" y="{painel.py(y[0]) + 4:.1f}" '
                             f'font-size="11" fill="{TEXTO}">{escape(cen.nome)} · 0 bps</text>')
        painel.partes.append(f'<text x="{painel.px(x[-1]) - 9:.1f}" y="{painel.py(y[-1]) + 4:.1f}" '
                             f'font-size="11" text-anchor="end" fill="{TEXTO}">200 bps</text>')
    legenda = []
    for i, (cor, (cen, _)) in enumerate(zip(SERIES, series)):
        x = 110 + 190 * i
        legenda.append(f'<rect x="{x}" y="518" width="12" height="12" rx="3" fill="{cor}"/>'
                       f'<text x="{x + 18}" y="528" font-size="12" fill="{TEXTO}">'
                       f'{escape(cen.nome)}</text>')
    legenda.append(f'<text x="{110 + 190 * len(series)}" y="528" font-size="11" '
                   f'fill="{TEXTO_2}">V é hipotético (ver relatório)</text>')
    return _svg(980, 570, "Fronteira (Π + V, U) na grade do contrato", NOTA, [painel], legenda)


def grafico_breakeven(cfg, analise):
    linhas = sorted((r for r in analise["breakeven"] if r["politica"].startswith("T")),
                    key=lambda r: r["tarifa_bps"])
    xs = [r["tarifa_bps"] for r in linhas]
    esp = (("atendido", "por novo atendido"), ("admitido", "por novo admitido"))
    todos = [r[f"be_por_{k}_ic95_{l}"] for r in linhas for k, _ in esp for l in ("inf", "sup")]
    painel = Painel(110, 80, 640, 360, (0, 200), (0, _lim(todos)[1]),
                    "Valor presente necessário por cliente novo para igualar a margem de A",
                    xrot="tarifa (bps sobre o bruto)", yrot="BRL por cliente")
    for cor, (k, nome) in zip(SERIES, esp):
        med = [r[f"be_por_{k}_brl"] for r in linhas]
        inf = [r[f"be_por_{k}_ic95_inf"] for r in linhas]
        sup = [r[f"be_por_{k}_ic95_sup"] for r in linhas]
        painel.faixa(xs, inf, sup, cor)
        dicas = [f"{b} bps, {nome}: {_fmt(m)} [{_fmt(a)}; {_fmt(c)}]"
                 for b, m, a, c in zip(xs, med, inf, sup)]
        painel.linha(xs, med, cor, dicas, rotulo=nome)
    return _svg(980, 520, "Break-even de valor incremental por cliente novo",
                NOTA.replace("t pareado", "bootstrap percentil"), [painel])


def grafico_sensibilidade(cfg, analise, sens):
    linhas = [r for r in sens if r["d_central"]]
    if not linhas:
        return None
    altura = 110 + 26 * len(linhas)
    xs = [v for r in linhas for v in (r["dif_margem_ic95_inf"], r["dif_margem_ic95_sup"])] + [0]
    painel = Painel(260, 70, 560, 26 * len(linhas), _lim(xs), (0, len(linhas)),
                    f"Δ margem de D ({_bps(analise['D'])} bps) vs A, um parâmetro por vez",
                    xrot="BRL por trajetória")
    painel.partes = painel.partes[:1]  # sem grade horizontal: eixo y é categórico
    x0 = painel.px(0)
    painel.partes.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="70" y2="{70 + 26 * len(linhas)}" '
                         f'stroke="{TEXTO_2}" stroke-width="1"/>')
    for t in _ticks(*painel.xlim):
        if painel.xlim[0] <= t <= painel.xlim[1]:
            painel.partes.append(f'<text x="{painel.px(t):.1f}" y="{70 + 26 * len(linhas) + 16}" '
                                 f'font-size="11" text-anchor="middle" fill="{TEXTO_2}">{_fmt(t)}</text>')
    painel.partes.append(f'<text x="{260 + 280}" y="{70 + 26 * len(linhas) + 32}" font-size="11" '
                         f'text-anchor="middle" fill="{TEXTO_2}">BRL por trajetória (0 = margem de A '
                         f'na mesma variação)</text>')
    for i, r in enumerate(linhas):
        y = len(linhas) - i - 0.5
        painel.partes.append(f'<text x="250" y="{painel.py(y) + 4:.1f}" font-size="11" '
                             f'text-anchor="end" fill="{TEXTO}">{escape(r["parametro"])} = '
                             f'{r["valor"]}</text>')
        painel.ponto(r["dif_margem"], y, SERIES[0], inf=r["dif_margem_ic95_inf"],
                     sup=r["dif_margem_ic95_sup"], horizontal=True,
                     dica=f"{r['parametro']} = {r['valor']}: {_fmt(r['dif_margem'])}")
    n = linhas[0]["n_avaliacao"]
    return _svg(980, altura + 40, f"Sensibilidade (n = {n} sementes de avaliação por variação)",
                NOTA, [painel])


def gerar_graficos(cfg, analise, sens, pasta: Path):
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos = {
        "grade_tarifas.svg": grafico_grade(cfg, analise),
        "pareto_margem_utilidade.svg": grafico_pareto(cfg, analise),
        "breakeven.svg": grafico_breakeven(cfg, analise),
        "sensibilidade_D.svg": grafico_sensibilidade(cfg, analise, sens),
    }
    for nome, conteudo in arquivos.items():
        if conteudo:
            (pasta / nome).write_text(conteudo, encoding="utf-8")
    return [nome for nome, c in arquivos.items() if c]
