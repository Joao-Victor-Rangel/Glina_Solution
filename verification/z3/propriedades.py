"""Executa negações de obrigações, mutações e testemunhas de não vacuidade."""

from collections import Counter
from dataclasses import dataclass, replace

from z3 import And, Bool, If, Implies, Int, Not, Or, Solver, sat, simplify, unsat

from modelo import (
    BPS, BUYER, MARKET, NONE, SELLER, TREASURY, U32, U64, U256, WALLETS, Context, Step,
    attempt, context, context_invariants, context_steps, effective_allowance, effective_reserve, initial_context,
    initial_market, initial_token, market, market_admission, market_invariants, market_steps, movement_steps, policy_commitment,
    required_reserve, restricted_reserve, restricted_wallet, same, select, settlement, token,
    token_admin_steps, token_invariants, unlocked,
)


@dataclass(frozen=True)
class Problem:
    nome: str
    formula: object
    esperado: object
    observar: tuple = ()


def claim(name, pre, assertion):
    return Problem(name, And(pre, Not(assertion)), unsat)


def witness(name, formula, *observe):
    return Problem(name, formula, sat, observe)


def conjunction(properties):
    return And(*properties.values())


def guards(prefix, omega, step, redundant=(), coupled=()):
    yield witness(prefix + "/habilitada", And(omega, step.enabled()))
    for name, guard in step.guards.items():
        formula = And(omega, step.enabled((name,)), Not(guard))
        yield Problem(prefix + f"/sem/{name}", formula, unsat if name in redundant else sat)
    for names in coupled:
        yield witness(prefix + "/sem/" + "+".join(names),
                      And(omega, step.enabled(names), *(Not(step.guards[n]) for n in names)))


def inductive(prefix, assumptions, properties):
    for name, formula in properties.items():
        yield claim(f"{prefix}/Omega/{name}", assumptions, formula)


def eligible(t, c, wallet):
    return And(select(tuple(x.active for x in c.ids), wallet),
               Not(select(tuple(x.excluded for x in c.ids), wallet)),
               select(tuple(x.expiry for x in c.ids), wallet) > c.now,
               If(select(tuple(x.group for x in c.ids), wallet) == 0, *t.groups))


def entry_bounded(t, after):
    return And(*(Implies(And(after.balances[i] > t.balances[i], t.cap != 0),
                         after.balances[i] <= t.cap) for i in WALLETS))


def token_problems(backed):
    label = "moeda" if backed else "cota"
    c, t = context(label + "_id"), token(label + "_")
    ctx = context_invariants(c)
    inv = token_invariants(t, c, backed)
    omega = And(conjunction(ctx), conjunction(inv))
    base = And(initial_token(t), initial_context(c), ctx["relogio_uint64"], inv["politica_valida"],
               t.cap >= 0, t.cap <= U256)
    yield witness(label + "/base/existe", base)
    yield from inductive(label + "/base", base, ctx | inv)

    source, dest, q, role = Int("source"), Int("dest"), Int("q"), Bool("hasRequiredRole")
    tx = tuple(movement_steps(t, c, backed, source, dest, q, role))
    admin = tuple(token_admin_steps(t, c, backed, role))
    environment = tuple(context_steps(c, role))
    for step in (*tx, *admin, *environment):
        t1, c1 = (t, step.after) if isinstance(step.after, Context) else (step.after, c)
        enabled = And(omega, step.enabled())
        name = label + "/" + step.name
        redundant = ("folga_supply",) if backed and step.name == "issue" else ()
        yield from guards(name, omega, step, redundant)
        yield from inductive(name, enabled, context_invariants(c1) | token_invariants(t1, c1, backed))
        if step.name in ("transfer", "transferFrom", "issue"):
            auth = And(Not(t.paused), eligible(t, c, dest))
            yield claim(name + "/toda_entrada_respeita_teto", enabled, entry_bounded(t, t1))
            yield claim(name + "/carteira_restrita_sem_entrada", enabled,
                        Implies(restricted_wallet(t, dest), select(t1.balances, dest) <= select(t.balances, dest)))
            if step.name != "issue":
                auth = And(auth, eligible(t, c, source))
                yield claim(name + "/supply_intacto", enabled, t1.supply == t.supply)
                yield claim(name + "/carencia", enabled, q <= unlocked(t, c, source))
            yield claim(name + "/autorizacao_jurisdicao_pausa", enabled, auth)
        if step.name in ("transfer", "transferFrom", "issue"):
            admission = And(step.domain, step.guards["destino_ativa"], c.ids[MARKET].excluded)
            yield claim(name + "/mercado_excluido_sem_entrada", admission,
                        t1.balances[MARKET] <= t.balances[MARKET])
        if step.name == "transferFrom":
            yield claim(name + "/debito_allowance_atual", enabled,
                        effective_allowance(t1, c, source) == If(effective_allowance(t, c, source) == U256,
                                                                  U256, effective_allowance(t, c, source) - q))
        if step.name == "credentialRevoke":
            wallet = Int("idWallet")
            for i in WALLETS:
                allowance = effective_allowance(t, c, i)
                yield claim(name + f"/invalida_titular_ou_operador_{i}",
                            And(enabled, allowance > 0, Or(wallet == i, wallet == MARKET),
                                Not(select(tuple(x.excluded for x in c.ids), wallet))),
                            effective_allowance(t1, c1, i) == 0)
            yield claim(name + "/operador_excluido_preserva_allowances", And(enabled, wallet == MARKET, c.ids[MARKET].excluded),
                        And(same(c1, c), *(effective_allowance(t1, c1, i) == effective_allowance(t, c, i)
                                           for i in WALLETS)))
        if step.name == "credentialIssue":
            wallet = Int("idWallet")
            for i in WALLETS:
                before = c.ids[i]
                yield claim(name + f"/nao_reativa_allowance_da_quarentena_{i}",
                            And(enabled, wallet == i, Not(before.active), before.generation > 0,
                                effective_allowance(t, c, i) > 0), effective_allowance(t1, c1, i) == 0)
            operator = c.ids[MARKET]
            yield claim(name + "/operador_nao_reativa_allowances_da_quarentena",
                        And(enabled, wallet == MARKET, Not(operator.active), operator.generation > 0),
                        And(*(Implies(effective_allowance(t, c, i) > 0, effective_allowance(t1, c1, i) == 0)
                              for i in WALLETS if i != MARKET)))
            yield claim(name + "/renovacao_ativa_preserva_allowances",
                        And(enabled, select(tuple(x.active for x in c.ids), wallet)),
                        And(*(effective_allowance(t1, c1, i) == effective_allowance(t, c, i) for i in WALLETS)))
        if step.name == "permanentlyExclude":
            yield claim(name + "/exclusao_permanente", enabled,
                        And(c1.ids[MARKET].excluded, Not(c1.ids[MARKET].active)))
            first_exclusion = And(enabled, Not(c.ids[MARKET].excluded))
            yield claim(name + "/primeira_exclusao_invalida_allowances",
                        first_exclusion,
                        And(*(Implies(effective_allowance(t, c, i) > 0, effective_allowance(t1, c1, i) == 0)
                              for i in WALLETS)))
            yield witness(name + "/primeira_exclusao_com_allowance_positiva",
                          And(first_exclusion, effective_allowance(t, c, SELLER) > 0,
                              effective_allowance(t1, c1, SELLER) == 0))
        if backed and step.name == "issue":
            yield claim(name + "/lastro_apos_emissao", enabled,
                        effective_reserve(t1) >= required_reserve(t1, t1.supply))
            yield claim(name + "/bloqueio_em_modo_restrito", enabled, Not(restricted_reserve(t, c)))
            yield witness(name + "/mutacao_resulta_emissao_descoberta", And(
                omega, step.enabled(("cobertura",)), effective_reserve(t1) < required_reserve(t1, t1.supply),
            ))
        if step.name == "issue":
            preview = step.enabled(("emissor", "prazo_cabe"))
            yield claim(name + "/prevalidacao_com_papel_e_prazo", And(omega, step.guards["prazo_cabe"]),
                        step.enabled() == And(preview, role))
            yield witness(name + "/prevalidacao_sem_papel", And(omega, preview, Not(role), Not(step.enabled())))
            yield witness(name + "/prevalidacao_fronteira_uint64", And(
                omega, preview, role, c.now == U64 - 1, t.lockup == 2, Not(step.enabled()),
            ), ("now", c.now), ("lockup", t.lockup))
        if step.name in ("setPolicy", "credentialRevoke", "credentialIssue", "warp", "attest"):
            yield claim(name + "/sem_confisco", enabled,
                        And(same(t.balances, t1.balances), t.supply == t1.supply))
        if step.name == "attest":
            yield claim(name + "/replay_sequencia", enabled, t1.sequence > t.sequence)
        if step.name == "redeem":
            yield claim(name + "/exige_resgatador_e_saldo", enabled,
                        And(role, q <= select(t.balances, source)))
            yield claim(name + "/trava_limitada_ao_saldo_restante", enabled,
                        select(t1.amounts, source) <= select(t1.balances, source))
            yield witness(name + "/saida_administrativa", And(
                enabled, t.paused, source == 0, Not(c.ids[0].active), q > 0,
            ), ("q", q))
        if step.name == "setPolicy":
            yield claim(name + "/versao_incrementa_modulo", enabled,
                        t1.version == If(t.version == U32, 0, t.version + 1))
            yield witness(name + "/teto_absoluto_nao_indutivo", And(
                enabled, t.cap == 10, t.balances[0] == 10, t1.cap == 5,
                Not(restricted_wallet(t, 0)), restricted_wallet(t1, 0),
            ), ("cap", t.cap), ("capNovo", t1.cap), ("saldo", t1.balances[0]))

    transfer = tx[0]
    yield witness(label + "/transfer/trava_bruta_nao_indutiva", And(
        omega, transfer.enabled(), source == 0, dest == 1, q == 1,
        t.balances[0] == 1, t.amounts[0] == 1, t.until[0] == c.now,
        transfer.after.balances[0] < transfer.after.amounts[0],
    ), ("saldoNovo", transfer.after.balances[0]), ("travaBruta", transfer.after.amounts[0]))
    warp = environment[-1]
    yield witness(label + "/warp/titular_elegivel_nao_indutivo", And(
        omega, warp.enabled(), t.balances[0] == 1, eligible(t, c, 0),
        warp.after.now == c.ids[0].expiry, Not(eligible(t, warp.after, 0)),
    ), ("prazo", c.ids[0].expiry), ("relogioNovo", warp.after.now))
    if backed:
        attest = next(step for step in admin if step.name == "attest")
        yield witness(label + "/attest/cobertura_global_nao_indutiva", And(
            omega, attest.enabled(), t.supply == 10, t.k == BPS, effective_reserve(t) == 10,
            Not(restricted_reserve(t, c)), attest.after.reserve == 5, attest.after.mark == t.redeemed,
            restricted_reserve(attest.after, c),
        ), ("supply", t.supply), ("reservaNova", effective_reserve(attest.after)))


# Checagens repetidas por perna no preview. A guarda individual de BRL é
# implicada pela checagem total, e credenciais compartilhadas são redundantes.
REDUNDANT_SETTLEMENT = {
    "gross_cabe", "brl_destravado", "brl_allowance", "tarifa_destravado", "tarifa_allowance",
    "tarifa_despausado",
    *(f"{leg}_{who}_{test}" for leg, who in (
        ("ativo", "origem"), ("ativo", "destino"), ("brl", "origem"), ("brl", "destino"), ("tarifa", "origem"),
    ) for test in ("ativa", "prazo")),
    "tarifa_origem_grupo",
}


def market_problems():
    c, a, b, m = context("market_id"), token("asset_"), token("brl_"), market("market_")
    role = Bool("hasRequiredRole")

    def invariants(a, b, m):
        return (context_invariants(c) |
                {"ativo_" + n: f for n, f in token_invariants(a, c, True).items()} |
                {"brl_" + n: f for n, f in token_invariants(b, c, True).items()} |
                market_invariants(m) |
                {"mercado_sem_custodia": Implies(m.listed, And(c.ids[MARKET].excluded,
                                            a.balances[MARKET] == 0, b.balances[MARKET] == 0))})

    omega = conjunction(invariants(a, b, m))
    # Construtor de mercado pode receber tokens existentes. Aqui a base do
    # sistema composto começa com ambos no estado dos respectivos construtores.
    constructor_assumptions = And(c.now >= 0, c.now <= U64, m.bps >= 0, m.bps <= 200,
                                  m.recipient >= 0, m.recipient <= 2, initial_market(m),
                                  conjunction(market_admission(b)),
                                  *(get for t in (a, b) for get in (
                                      initial_token(t), t.cap >= 0, t.cap <= U256,
                                      token_invariants(t, c, True)["politica_valida"],
                                  )), initial_context(c))
    # Slots sem ordem são memória zerada no contrato.
    init = And(constructor_assumptions,
               *(v == 0 for v in (m.offer.expiry, m.offer.quantity, m.offer.ask)),
               *(v == 0 for p in m.proposals for v in (
                   p.expiry, p.price, p.max_fee, p.recipient, p.asset_version, p.payment_version,
                   p.asset_policy, p.payment_policy,
               )))
    yield from guards("mercado/construtor", conjunction(token_invariants(b, c, True)),
                      Step("constructor", True, market_admission(b), m))
    yield witness("mercado/base/existe", init)
    yield from inductive("mercado/base", init, invariants(a, b, m))

    def terms_frozen(after):
        return And(*(Implies(p.status != NONE, same(replace(p, status=NONE), replace(p1, status=NONE)))
                     for p, p1 in zip(m.proposals, after.proposals, strict=True)))

    admin = tuple(market_steps(m, c, a, b, role))
    for step in admin:
        name = "mercado/" + step.name
        enabled = And(omega, step.enabled())
        yield from guards(name, omega, step)
        yield from inductive(name, enabled, market_invariants(step.after) | {
            "mercado_sem_custodia": invariants(a, b, step.after)["mercado_sem_custodia"],
        })
        yield claim(name + "/termos_congelados", enabled, terms_frozen(step.after))
        if step.name.startswith("submit"):
            index = int(step.name[-1])
            p = step.after.proposals[index]
            yield claim(name + "/captura_cotacao", enabled, And(
                p.recipient == m.recipient, p.asset_version == a.version, p.payment_version == b.version,
                p.asset_policy == policy_commitment(a), p.payment_policy == policy_commitment(b),
            ))

    for index in range(2):
        step, after_gross, gross, fee = settlement(m, c, a, b, index)
        name = "mercado/" + step.name
        coupled = [
            ("brl_despausado", "tarifa_despausado"),
            ("brl_origem_grupo", "tarifa_origem_grupo"),
        ]
        for test in ("ativa", "prazo"):
            coupled += [(f"ativo_origem_{test}", f"brl_destino_{test}"),
                        (f"ativo_destino_{test}", f"brl_origem_{test}", f"tarifa_origem_{test}")]
        # Quando fee = 0, a última perna nem existe. Remoções que isolam uma
        # guarda de BRL admitem esse caminho mesmo com duplicação na tarifa.
        yield from guards(name, omega, step, REDUNDANT_SETTLEMENT, coupled)
        a1, b1, m1 = step.after
        enabled = And(omega, step.enabled())
        yield from inductive(name, enabled, {
            **market_invariants(m1),
            **{"ativo_" + n: p for n, p in token_invariants(a1, c, True).items()},
            **{"brl_" + n: p for n, p in token_invariants(b1, c, True).items()},
        })
        yield claim(name + "/termos_congelados", enabled, terms_frozen(m1))
        yield claim(name + "/maxFee", enabled, fee <= m.proposals[index].max_fee)
        yield claim(name + "/versoes_vigentes", enabled,
                    And(m.proposals[index].asset_version == a.version,
                        m.proposals[index].payment_version == b.version))
        yield claim(name + "/conteudo_vigente", enabled,
                    And(m.proposals[index].asset_policy == policy_commitment(a),
                        m.proposals[index].payment_policy == policy_commitment(b)))
        yield claim(name + "/mercado_sem_custodia", enabled, invariants(a1, b1, m1)["mercado_sem_custodia"])
        yield claim(name + "/entradas_brl_e_ativo", enabled, And(entry_bounded(a, a1), entry_bounded(b, b1)))
        yield claim(name + "/deltas_sem_escrow", enabled, And(
            a1.balances[SELLER] == a.balances[SELLER] - m.offer.quantity,
            a1.balances[BUYER] == a.balances[BUYER] + m.offer.quantity,
            a1.balances[TREASURY] == a.balances[TREASURY],
            b1.balances[BUYER] == b.balances[BUYER] - gross - fee,
            b1.balances[SELLER] == b.balances[SELLER] + gross,
            b1.balances[TREASURY] == b.balances[TREASURY] + fee,
            a1.supply == a.supply, b1.supply == b.supply,
        ))
        yield claim(name + "/taxa_com_arredondamento", enabled, BPS * fee <= 200 * gross + (BPS - 1))
        yield claim(name + "/taxa_efetiva_maxima", enabled, BPS * fee <= 200 * gross)
        yield claim(name + "/replay", enabled, Not(settlement(m1, c, a1, b1, index)[0].enabled()))
        yield claim(name + "/concorrente_bloqueada", enabled, Not(settlement(m1, c, a1, b1, 1 - index)[0].enabled()))

        prior = (a, b, m)
        ok = tuple(Bool(f"leg{i}Returns") for i in range(3))
        committed, after, legs = attempt(step, prior, after_gross, fee, ok)
        atomic = And(Implies(Not(committed), same(after, prior)),
                     Implies(committed, same(after, step.after)),
                     legs[0] == committed, legs[1] == committed, legs[2] == And(committed, fee > 0))
        yield claim(name + "/atomicidade", omega, atomic)
        yield from inductive(name + "/tentativa", omega, {"atomica_em_Omega": conjunction(invariants(*after))})
        for leg in (0, 1, 2):
            outcome = And(*(ok[j] for j in range(leg)), Not(ok[leg]), fee > 0)
            yield witness(name + f"/falha_perna_{leg + 1}", And(enabled, outcome, Not(committed), same(after, prior)))
            if leg:
                _, broken_after, _ = attempt(step, prior, after_gross, fee, ok, rollback=False)
                yield witness(name + f"/sem_rollback_perna_{leg + 1}",
                              And(enabled, outcome, Not(committed), Not(same(broken_after, prior))))
        yield witness(name + "/duas_pernas_taxa_zero", And(enabled, ok[0], ok[1], fee == 0, committed, Not(legs[2])))
        yield witness(name + "/tres_pernas_taxa_positiva", And(enabled, *ok, fee > 0, committed, legs[2]))
        yield witness(name + "/sem_teto_efetivo_taxa_de_cem_por_cento", And(
            omega, step.enabled(("taxa_efetiva",)), gross == 1, m.bps == 200, BPS * fee > 200 * gross,
        ), ("gross", gross), ("bps", m.bps), ("fee", fee))


def problemas():
    return (*token_problems(False), *token_problems(True), *market_problems())


def consultar(problema):
    solver = Solver()
    solver.set(timeout=10_000, random_seed=0)
    solver.add(simplify(problema.formula))
    result = solver.check()
    detail = f"{problema.nome}: {result} (esperado {problema.esperado})"
    if result == sat and problema.observar:
        model = solver.model()
        detail += " | " + ", ".join(f"{k}={model.eval(v, model_completion=True)}" for k, v in problema.observar)
    if result != problema.esperado:
        detail += f" | {solver.model() if result == sat else solver.reason_unknown()}"
    return result, detail


if __name__ == "__main__":
    from z3 import get_version_string

    print(f"Z3 {get_version_string()} | timeout=10000 ms/consulta | random_seed=0", flush=True)
    results = Counter()
    failures = 0
    for problem in problemas():
        result, detail = consultar(problem)
        print(detail, flush=True)
        results[str(result)] += 1
        failures += result != problem.esperado
    print(f"{sum(results.values())} consultas: {dict(sorted(results.items()))} | divergências: {failures}")
    raise SystemExit(failures != 0)
