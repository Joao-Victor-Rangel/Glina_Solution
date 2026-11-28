"""Simulação discreta de um mercado de câmbio com dados 100% sintéticos."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
from math import expm1

import numpy as np

from .. import bargaining, matching, pricing
from .._num import reais
from . import tarifa_contrato
from .config import Config


@dataclass(frozen=True)
class Agente:
    id: str
    lado: str
    quantidade: int  # EUR inteiros
    horizonte: int
    paciencia: int
    reserva: int  # teto do comprador ou valor de manter a moeda para o vendedor, em centavos
    preferencia: Decimal  # vantagem adicional exigida sobre o primário, em fração do nocional
    custo_espera: int  # centavos de utilidade por período
    potencial: bool = False
    sorteio_entrada: float = 0


@dataclass(frozen=True)
class Entrada:
    semente: int
    referencias: tuple[Decimal, ...]
    chegadas: tuple[tuple[Agente, ...], ...]


def _decimal(valor):
    return Decimal(str(valor))


def _centavos(valor):
    return int(reais(valor) * 100)


def _brl(centavos):
    return Decimal(centavos).scaleb(-2)


def _canal(config, x, multa):
    return pricing.CanalDireto.de_spreads(x, config.spread_compra, config.spread_venda, multa)


def gerar_entrada(config: Config, semente: int) -> Entrada:
    """Usa fluxos separados para câmbio, contagens e atributos de cada coorte."""
    rng_cambio = np.random.default_rng([semente, 0])
    passos = config.periodos + config.paciencia_max - 1
    sigma = config.volatilidade
    choques = sigma * rng_cambio.standard_normal(passos) - sigma**2 / 2
    referencias = (_decimal(config.cambio_inicial),) + tuple(
        _decimal(x) for x in config.cambio_inicial * np.exp(np.cumsum(choques))
    )
    if any(not x.is_finite() or x <= 0 for x in referencias):
        raise ValueError("trajetória cambial fora da faixa numérica")

    chegadas = [[] for _ in range(config.periodos)]
    fluxos = ((config.chegada_compra, "compra", False), (config.chegada_venda, "venda", False),
              (config.chegada_potencial, "compra", True))
    for fonte, (taxa, lado, potencial) in enumerate(fluxos, start=1):
        rng_contagem = np.random.default_rng([semente, fonte])
        contagens = rng_contagem.poisson(taxa * config.taxa_chegada, config.periodos)
        for t, n in enumerate(contagens):
            rng = np.random.default_rng([semente, fonte, t, 1])
            x = referencias[t]
            canal = _canal(config, x, config.penalidade if lado == "venda" else 0)
            for i in range(n):
                q = int(rng.choice(config.lotes_eur))
                horizonte = int(rng.integers(1, config.horizonte_max + 1))
                paciencia = int(rng.integers(config.paciencia_max + 1))
                if lado == "compra":
                    paciencia = min(paciencia, horizonte)
                    direto = pricing.custo_compra_direta(q, canal)
                    ajuste = rng.uniform(-0.05, 0.08) if potencial else rng.uniform(0.03, 0.12)
                    reserva = _centavos(direto * (1 + _decimal(ajuste)))
                else:
                    direto = pricing.valor_resgate_liquido(q, canal)
                    reserva = _centavos(direto * (1 - _decimal(rng.uniform(0.03, 0.12))))
                preferencia = _decimal(rng.uniform(0, config.preferencia_max))
                espera = _centavos(q * x * _decimal(rng.uniform(0, config.custo_espera_max)))
                chegadas[t].append(Agente(f"{fonte}-{t}-{i}", lado, q, horizonte, paciencia,
                                          reserva, preferencia, espera, potencial, float(rng.random())))
    return Entrada(semente, referencias, tuple(map(tuple, chegadas)))


class _Livro:
    """Contas pré-financiadas. BRL em centavos e EUR em unidades inteiras."""

    def __init__(self, entrada, custo_maximo):
        agentes = [agente for periodo in entrada.chegadas for agente in periodo]
        self.saldos = {
            a.id: (a.reserva, 0) if a.lado == "compra" else (0, a.quantidade) for a in agentes
        }
        q_compra = sum(a.quantidade for a in agentes if a.lado == "compra")
        maior_cambio = max(entrada.referencias)
        brl_atacado = sum(_centavos(a.quantidade * maior_cambio) for a in agentes if a.lado == "venda")
        self.saldos["atacado"] = (brl_atacado, q_compra)
        self.saldos["instituicao"] = (len(agentes) * custo_maximo, 0)
        self.saldos["servicos"] = (0, 0)
        self.iniciais = self.totais()

    def totais(self):
        brl = sum(s[0] for s in self.saldos.values())
        eur = sum(s[1] for s in self.saldos.values())
        return brl, eur

    def liquidar(self, *movimentos):
        variacao = defaultdict(lambda: [0, 0])
        for origem, destino, brl, eur in movimentos:
            if min(brl, eur) < 0:
                raise RuntimeError("transferência negativa")
            variacao[origem][0] -= brl
            variacao[origem][1] -= eur
            variacao[destino][0] += brl
            variacao[destino][1] += eur
        atualizados = {
            conta: (self.saldos[conta][0] + brl, self.saldos[conta][1] + eur)
            for conta, (brl, eur) in variacao.items()
        }
        if any(min(brl, eur) < 0 for brl, eur in atualizados.values()):
            raise RuntimeError("saldo insuficiente na liquidação")
        self.saldos.update(atualizados)


@dataclass(frozen=True)
class Execucao:
    canal: str
    periodo: int
    quantidade: int
    valor: int  # centavos efetivos pagos pelo comprador ou recebidos pelo vendedor
    ganho: int = 0  # excedente bilateral sobre a reserva executável, no instante do P2P
    margem_primaria: int = 0  # centavos


@dataclass(frozen=True)
class Resultado:
    metricas: dict[str, float]
    execucoes: dict[str, Execucao]
    totais_iniciais: tuple[int, int]
    totais_por_periodo: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class _Ordem:
    agente: Agente
    chegada: int

    def prazo(self):
        return self.chegada + self.agente.paciencia


@dataclass(frozen=True)
class _Cotacao:
    direto: int
    referencia: int
    reserva_p2p: int
    tarifa: int


def _cotar(ordem, t, x, canais, taxa):
    a = ordem.agente
    q = a.quantidade
    nocional = q * x
    preferencia = _centavos(nocional * _decimal(a.preferencia))
    if a.lado == "compra":
        direto = _centavos(pricing.custo_compra_direta(q, canais[False]))
        reserva = min(a.reserva, direto) - preferencia
    else:
        antecipado = t - ordem.chegada < a.horizonte
        direto = _centavos(pricing.valor_resgate_liquido(q, canais[antecipado]))
        reserva = max(a.reserva, direto) + preferencia
    return _Cotacao(direto, _centavos(nocional), reserva, _centavos(nocional * taxa))


def _casar_em_centavos(compras, vendas, pares, cotacoes, tetos):
    """Matching por lote na faixa em que o solver em float perde precisão ou rejeita o modelo."""
    compras_lote, vendas_lote = defaultdict(list), defaultdict(list)
    for b in compras:
        compras_lote[b.quantidade].append(b.id)
    for v in vendas:
        vendas_lote[v.quantidade].append(v.id)
    # Cada ordem preenche um lote inteiro. Para k negócios, os k maiores tetos e os k
    # menores pisos maximizam a soma de teto menos piso. Se um par não cabe, os seguintes
    # têm teto menor ou piso maior.
    for lote, ids in compras_lote.items():
        compradores = sorted(ids, key=lambda i: -tetos[i])
        vendedores = sorted(vendas_lote[lote], key=lambda i: cotacoes[i].reserva_p2p)
        for b, v in zip(compradores, vendedores):
            if (b, v) not in pares:
                break
            yield b, v


def _casamentos(pendentes, cotacoes, livro, tetos=None):
    """``tetos``: bruto máximo executável por comprador na regra do contrato (None = regra R09)."""
    compras, vendas = [], []
    for id_, ordem in pendentes.items():
        a = ordem.agente
        cot = cotacoes[id_]
        if a.lado == "compra" and tetos is not None:
            if tetos[id_] is not None:
                compras.append(matching.OfertaCompra(id_, a.quantidade,
                                                     tetos[id_] / (100 * a.quantidade)))
        elif a.lado == "compra" and cot.reserva_p2p > cot.tarifa:
            # O teto já está líquido da tarifa arredondada do lote.
            teto_unitario = (cot.reserva_p2p - cot.tarifa) / (100 * a.quantidade)
            compras.append(matching.OfertaCompra(id_, a.quantidade, teto_unitario))
        elif a.lado == "venda":
            if tetos is not None and a.quantidade > tarifa_contrato.LOTE_MAXIMO:
                continue
            # O matching R04 exige preço mínimo positivo. Principal liquidável >= 1 centavo.
            piso_unitario = max(1, cot.reserva_p2p) / (100 * a.quantidade)
            vendas.append(matching.OfertaVenda(id_, a.quantidade, piso_unitario,
                                               saldo_carteira=livro.saldos[id_][1]))
    if tetos is None:
        pares = {
            (b.id, v.id) for b in compras for v in vendas
            if b.quantidade == v.quantidade
            and cotacoes[b.id].reserva_p2p - cotacoes[b.id].tarifa - cotacoes[v.id].reserva_p2p >= 2
        }
    else:  # o teto já é um bruto executável; basta caber acima da reserva do vendedor
        pares = {
            (b.id, v.id) for b in compras for v in vendas
            if b.quantidade == v.quantidade and tetos[b.id] >= cotacoes[v.id].reserva_p2p + 1
        }
    if not pares:
        return []
    # Margem para representar diferenças de centavos em float e manter os coeficientes
    # de quantidade abaixo da faixa superior da matriz do HiGHS.
    limite_solver = 2**49
    if tetos is not None and (any((t or 0) >= limite_solver for t in tetos.values())
                             or any(v.quantidade >= limite_solver for v in vendas)):
        return _casar_em_centavos(compras, vendas, pares, cotacoes, tetos)
    resultado = matching.casar_ofertas(compras, vendas, elegivel=pares, modo="mvp",
                                        objetivo="usuarios")
    if resultado.status != "otimo" or not resultado.liquidavel_mvp:
        raise RuntimeError(f"matching MVP inesperado: {resultado.status}")
    return [(par.comprador, par.vendedor) for par in resultado.casamentos]


def _liquidar_p2p(livro, comprador, vendedor, q, compra, venda, custo, peso):
    minimo = venda.reserva_p2p + 1
    maximo = compra.reserva_p2p - compra.tarifa - 1
    preco = bargaining.preco_bilateral(q, _brl(compra.reserva_p2p), _brl(venda.reserva_p2p),
                                        _brl(compra.tarifa), peso)
    if preco is None or minimo > maximo:
        raise RuntimeError("casamento sem preço bilateral executável")
    principal = min(maximo, max(minimo, _centavos(pricing.valor_p2p(q, preco))))
    total = principal + compra.tarifa
    livro.liquidar((comprador, vendedor, principal, 0), (vendedor, comprador, 0, q),
                   (comprador, "instituicao", compra.tarifa, 0), ("instituicao", "servicos", custo, 0))
    return total, principal


def _liquidar_p2p_contrato(livro, comprador, vendedor, q, compra, venda, custo, peso, bps):
    """Bruto em múltiplos de ``q`` centavos e tarifa ceil(bruto * bps / 1e4) paga pelo comprador."""
    acordo = tarifa_contrato.principal_bilateral(q, compra.reserva_p2p, venda.reserva_p2p, bps, peso)
    if acordo is None:
        raise RuntimeError("casamento sem bruto executável no contrato")
    bruto, _ = acordo
    principal, fee = tarifa_contrato.cotar(q * tarifa_contrato.ESCALA_ATIVO, bruto // q, bps)
    livro.liquidar((comprador, vendedor, principal, 0), (vendedor, comprador, 0, q),
                   (comprador, "instituicao", fee, 0), ("instituicao", "servicos", custo, 0))
    return principal + fee, principal, fee


def _bloqueados_pelo_contrato(pendentes, cotacoes, tetos, bps):
    """Ocorrências par-período viáveis na malha livre e excluídas pelas regras aritméticas."""
    compras = [(o.agente.quantidade, cotacoes[i].reserva_p2p, tetos[i])
               for i, o in pendentes.items() if o.agente.lado == "compra"]
    vendas = [(o.agente.quantidade, cotacoes[i].reserva_p2p)
              for i, o in pendentes.items() if o.agente.lado == "venda"]
    bloqueados = 0
    for q, reserva_b, teto in compras:
        livre = tarifa_contrato.teto_centavo(reserva_b - 1, bps)
        for qv, reserva_v in vendas:
            if qv != q or livre is None or livre < max(reserva_v + 1, 1):
                continue
            bloqueados += teto is None or teto < reserva_v + 1
    return bloqueados


def _liquidar_primario(livro, a, cot, custo):
    q = a.quantidade
    if a.lado == "compra":
        movimentos = (("atacado", "instituicao", 0, q),
                      ("instituicao", "atacado", cot.referencia, 0),
                      ("instituicao", a.id, 0, q), (a.id, "instituicao", cot.direto, 0))
        receita = cot.direto - cot.referencia
    else:
        movimentos = ((a.id, "instituicao", 0, q),
                      ("instituicao", a.id, cot.direto, 0),
                      ("instituicao", "atacado", 0, q), ("atacado", "instituicao", cot.referencia, 0))
        receita = cot.referencia - cot.direto
    livro.liquidar(*movimentos, ("instituicao", "servicos", custo, 0))
    return receita


def _proporcao(numerador, denominador):
    return numerador / denominador if denominador else 0.0


def simular(config: Config, entrada: Entrada, tarifa: float | None = None, *,
            tarifa_bps: int | None = None) -> Resultado:
    """Executa uma política sobre uma entrada comum.

    ``tarifa``: regra R09 original, fração do nocional de referência arredondada ao centavo.
    ``tarifa_bps``: regra do ``SecondaryMarket`` (bps inteiros de 0 a 200 sobre o bruto, com
    arredondamento para cima, malha de preço por unidade, limites uint128 e teto efetivo de 2%).
    Uma tarifa acima de 200 bps levanta ``FeeTooHigh``.
    """
    if tarifa_bps is not None:
        if tarifa is not None:
            raise ValueError("informe tarifa ou tarifa_bps, não ambos")
        tarifa_contrato.validar_bps(tarifa_bps)
        tarifa = tarifa_bps / tarifa_contrato.BPS
    contrato = tarifa_bps is not None
    custo_prim = _centavos(_decimal(config.custo_primario_brl))
    custo_p2p = _centavos(_decimal(config.custo_p2p_brl))
    livro = _Livro(entrada, custo_prim + custo_p2p)
    brl_inst_inicial = livro.saldos["instituicao"][0]
    execucoes = {}
    pendentes = {}
    totais = []
    cont, eur_carteira = Counter(), Counter()

    taxa = _decimal(tarifa) if tarifa is not None else Decimal(0)
    taxa_cotacao = Decimal(0) if contrato else taxa  # no contrato a tarifa incide sobre o bruto
    fee_max_fracao = Decimal(0)
    s_b, s_v, multa = map(_decimal, (config.spread_compra, config.spread_venda, config.penalidade))
    folga_maxima = s_b + s_v + (1 - s_v) * multa
    # O filtro do R09 usa a referência. Na regra do contrato a viabilidade depende do bruto.
    p2p = contrato or (tarifa is not None and taxa < folga_maxima)
    economia_esperada = (s_b + s_v + (1 - s_v) * multa / 2 - taxa) / 2

    def registrar(ordem, canal, valor, cot, ganho=0, margem=0):
        a = ordem.agente
        execucoes[a.id] = Execucao(canal, t, a.quantidade, valor, ganho, margem)
        eur_carteira[a.id] += a.quantidade
        cont[canal] += 1
        cont["novos_" + canal] += a.potencial
        if a.lado == "compra":
            desvio, utilidade = valor - cot.referencia, a.reserva - valor
        else:
            desvio, utilidade = cot.referencia - valor, valor - a.reserva
        cont["custo_spread"] += desvio
        cont["nocional"] += cot.referencia
        cont["ganho_p2p"] += ganho
        cont["utilidade"] += utilidade

    def resolver_ordem(ordem):
        espera = t - ordem.chegada
        cont["espera"] += espera
        cont["utilidade"] -= espera * ordem.agente.custo_espera

    for t, x in enumerate(entrada.referencias):
        chegadas = entrada.chegadas[t] if t < len(entrada.chegadas) else ()
        cont["chegadas_latentes"] += len(chegadas)
        for a in chegadas:
            if a.potencial:
                cont["candidatos"] += 1
                friccao = a.custo_espera / float(100 * a.quantidade * x) if a.paciencia else 0
                economia = max(0.0, float(economia_esperada) - friccao)
                prob = -expm1(-config.elasticidade * economia)
                if not p2p or a.sorteio_entrada >= prob:
                    continue
                cont["novos_clientes"] += 1
            cont["admitidos"] += 1
            pendentes[a.id] = _Ordem(a, t)

        if pendentes:
            canais = {False: _canal(config, x, 0), True: _canal(config, x, multa)}
            cotacoes = {id_: _cotar(ordem, t, x, canais, taxa_cotacao)
                        for id_, ordem in pendentes.items()}
            if p2p:
                tetos = None
                if contrato:
                    tetos = {id_: tarifa_contrato.teto_principal(
                                 o.agente.quantidade, cotacoes[id_].reserva_p2p - 1, tarifa_bps)
                             for id_, o in pendentes.items() if o.agente.lado == "compra"}
                    cont["bloqueados"] += _bloqueados_pelo_contrato(pendentes, cotacoes, tetos,
                                                                     tarifa_bps)
                for comprador, vendedor in _casamentos(pendentes, cotacoes, livro, tetos):
                    b, v = pendentes[comprador], pendentes[vendedor]
                    compra, venda = cotacoes[comprador], cotacoes[vendedor]
                    q = v.agente.quantidade
                    if contrato:
                        total, principal, fee = _liquidar_p2p_contrato(
                            livro, b.agente.id, v.agente.id, q, compra, venda, custo_p2p,
                            config.peso_vendedor, tarifa_bps)
                        if principal:
                            fee_max_fracao = max(fee_max_fracao, Decimal(fee) / principal)
                    else:
                        total, principal = _liquidar_p2p(livro, b.agente.id, v.agente.id, q, compra,
                                                          venda, custo_p2p, config.peso_vendedor)
                        fee = compra.tarifa
                    del pendentes[comprador], pendentes[vendedor]
                    cont["volume_p2p"] += q
                    cont["principal_p2p"] += principal
                    cont["tarifa"] += fee
                    cont["custos"] += custo_p2p
                    registrar(b, "p2p", total, compra, compra.reserva_p2p - total)
                    registrar(v, "p2p", principal, venda, principal - venda.reserva_p2p)
                    resolver_ordem(b)
                    resolver_ordem(v)
            for id_, ordem in list(pendentes.items()):
                if p2p and t < ordem.prazo():
                    continue
                del pendentes[id_]
                a, cot = ordem.agente, cotacoes[id_]
                resolver_ordem(ordem)
                compra = a.lado == "compra"
                viavel = cot.direto <= a.reserva if compra else cot.direto >= a.reserva
                if not viavel:
                    cont["saidas"] += 1
                    cont["novos_saidas"] += a.potencial
                    continue
                receita = _liquidar_primario(livro, a, cot, custo_prim)
                cont["receita_prim"] += receita
                cont["recebimentos_prim"] += cot.direto if compra else 0
                cont["custos"] += custo_prim
                cont["volume_prim"] += a.quantidade
                registrar(ordem, "primario", cot.direto, cot, margem=receita - custo_prim)

        total = livro.totais()
        if total != livro.iniciais:
            raise RuntimeError(f"BRL ou EUR não conservado no período {t}")
        totais.append(total)

    if pendentes or cont["admitidos"] != len(execucoes) + cont["saidas"]:
        raise RuntimeError("trajetória terminou com ordens sem destino")
    margem = cont["receita_prim"] + cont["tarifa"] - cont["custos"]
    if (margem != livro.saldos["instituicao"][0] - brl_inst_inicial
            or livro.saldos["servicos"][0] != cont["custos"]
            or livro.saldos["instituicao"][1] != 0):
        raise RuntimeError("saldo institucional incompatível com o resultado por operação")
    volume_carteiras = sum(eur_carteira.values())
    metricas = {
        "margem_liquida_brl": margem / 100,
        "receita_primaria_brl": cont["receita_prim"] / 100,
        "recebimentos_primarios_brl": cont["recebimentos_prim"] / 100,
        "receita_tarifa_brl": cont["tarifa"] / 100,
        "custos_variaveis_brl": cont["custos"] / 100,
        "chegadas_latentes": cont["chegadas_latentes"],
        "candidatos": cont["candidatos"],
        "admitidos": cont["admitidos"],
        "novos_clientes": cont["novos_clientes"],
        "novos_primario": cont["novos_primario"],
        "novos_p2p": cont["novos_p2p"],
        "novos_saidas": cont["novos_saidas"],
        "saidas": cont["saidas"],
        "migracoes": 0,
        "volume_migrado_eur": 0,
        "margem_primaria_deslocada_brl": 0.0,
        "volume_p2p_eur": cont["volume_p2p"],
        "volume_primario_eur": cont["volume_prim"],
        "taxa_preenchimento": _proporcao(len(execucoes), cont["admitidos"]),
        "taxa_preenchimento_p2p": _proporcao(cont["p2p"], cont["admitidos"]),
        "espera_media_periodos": _proporcao(cont["espera"], cont["admitidos"]),
        "spread_efetivo_fracao": _proporcao(cont["custo_spread"], cont["nocional"]),
        "beneficio_medio_p2p_brl": _proporcao(cont["ganho_p2p"], cont["p2p"]) / 100,
        "utilidade_usuarios_brl": cont["utilidade"] / 100,
        "hhi_volume": _proporcao(sum(q*q for q in eur_carteira.values()), volume_carteiras**2),
    }
    if contrato:  # colunas extras só na regra do contrato; a saída R09 não muda
        metricas.update({
            "tarifa_bps": tarifa_bps,
            "negocios_p2p": cont["p2p"] // 2,
            "volume_p2p_brl": cont["principal_p2p"] / 100,
            "tarifa_efetiva_max_fracao": float(fee_max_fracao),
            "pares_bloqueados_contrato": cont["bloqueados"],
        })
    return Resultado(metricas, execucoes, livro.iniciais, tuple(totais))


def avaliar_semente(config: Config, entrada: Entrada, tarifa_c: float) -> dict[str, Resultado]:
    """Compara braços pareados e identifica pontas P2P que usaram o primário em A."""
    base = simular(config, entrada)
    resultados = {"A": base, "B": simular(config, entrada, config.tarifa_fixa),
                  "C": simular(config, entrada, tarifa_c)}
    for nome in ("B", "C"):
        marcar_migracoes(base, resultados[nome])
    return resultados


def marcar_migracoes(base: Resultado, resultado: Resultado) -> None:
    """Pontas P2P cuja mesma necessidade executou no primário em ``base`` (mesma entrada)."""
    migradas = [base.execucoes[id_] for id_, execucao in resultado.execucoes.items()
                if execucao.canal == "p2p" and id_ in base.execucoes]
    resultado.metricas.update(migracoes=len(migradas),
                              volume_migrado_eur=sum(e.quantidade for e in migradas),
                              margem_primaria_deslocada_brl=sum(e.margem_primaria for e in migradas) / 100)
