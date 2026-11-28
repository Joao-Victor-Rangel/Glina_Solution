"""Estrutura indutiva, eventos ambientais, controles negativos e vivacidade.

Complementa propriedades.py. Cada consulta segue a mesma convenção:
`claim` refuta a negação (esperado unsat) e
`witness` exige um modelo (esperado sat).

- `mutante/<nome>/...` reproduz no modelo a alteração de cada variante em
  verification/certora/mutantes e exige que a obrigação correspondente FALHE
  (sat). O par `original/<nome>/...` exige que a mesma obrigação valha no
  modelo sem a alteração (unsat).
- `vivacidade/...` reagrupa as guardas do modelo em precondições e verifica
  sua suficiência para habilitar a ação em um único estado Ω. As testemunhas
  verificam satisfazibilidade, sem estabelecer progresso temporal nem validar
  as guardas contra uma especificação independente.
- `evento/...` isola eventos ambientais: rotação de oráculo, revogação de
  atestação, aumento de k, revogação e expiração de credencial, exclusão.
- `indutiva/...` fecha a composição do mercado com os passos de ativo e de
  ambiente e prova a invariante nova `validade_credencial_limitada`.
"""

from collections import Counter
from dataclasses import replace

from z3 import And, Bool, BoolVal, If, Implies, Int, Not, Or, sat, unsat
from z3.z3util import get_vars

from modelo import (
    BPS, BUYER, MARKET, MAX_LOCK, SELLER, TREASURY, U64, U256, WALLETS, Context, Step,
    context, context_invariants, context_steps, effective_allowance, effective_reserve, freshness,
    initial_context, market, market_invariants, market_steps, movement_steps, required_reserve, restricted_reserve,
    select, settlement, token, token_admin_steps, token_invariants, unlocked,
)
from propriedades import Problem, claim, conjunction, consultar, eligible, entry_bounded, witness


def credential_validity_bounded(c):
    """Toda credencial vence em no máximo MAX_VALIDITY a partir do relógio corrente."""
    return And(*(x.expiry <= c.now + MAX_LOCK for x in c.ids))


def with_guard(step, name, guard):
    return replace(step, guards={**step.guards, name: guard})


def without_guard(step, name):
    return replace(step, guards={k: v for k, v in step.guards.items() if k != name})


def kill(name, omega, original, mutant, obligation):
    """Par controle negativo: a obrigação vale no original e falha no mutante."""
    yield claim(f"original/{name}", And(omega, original.enabled()), obligation(original))
    yield witness(f"mutante/{name}", And(omega, mutant.enabled(), Not(obligation(mutant))))


def _token_setup(backed):
    label = "moeda" if backed else "cota"
    c, t = context(label + "_id"), token(label + "_")
    omega = And(conjunction(context_invariants(c)), conjunction(token_invariants(t, c, backed)))
    source, dest, q, role = Int("source"), Int("dest"), Int("q"), Bool("hasRequiredRole")
    tx = {s.name: s for s in movement_steps(t, c, backed, source, dest, q, role)}
    admin = {s.name: s for s in token_admin_steps(t, c, backed, role)}
    env = {s.name: s for s in context_steps(c, role)}
    return label, c, t, omega, (source, dest, q, role), tx, admin, env


def token_controls(backed):
    label, c, t, omega, (source, dest, q, role), tx, admin, env = _token_setup(backed)

    # --- Controles negativos: mutantes de verification/certora/mutantes. ---
    for name in ("transfer", "transferFrom", "issue"):
        step = tx[name]
        yield from kill(f"sem-teto/{label}/{name}/toda_entrada_respeita_teto", omega, step,
                        without_guard(step, "teto_entrada"), lambda s: entry_bounded(t, s.after))
    for name in ("transfer", "transferFrom"):
        step = tx[name]
        # O mutante só remove a carência. A checagem de saldo continua.
        mutant = with_guard(step, "destravado", q <= select(t.balances, source))
        yield from kill(f"sem-carencia/{label}/{name}/trava_ativa", omega, step, mutant,
                        lambda s: token_invariants(s.after, c, backed)["trava_ativa"])
    step = tx["transferFrom"]
    mutant = replace(step, after=replace(step.after, allowances=t.allowances))
    yield from kill(f"sem-debito-allowance/{label}/transferFrom/debito_allowance_atual", omega, step, mutant,
                    lambda s: effective_allowance(s.after, c, source) == If(
                        effective_allowance(t, c, source) == U256, U256, effective_allowance(t, c, source) - q))
    if backed:
        step = tx["issue"]
        yield from kill(f"sem-cobertura/{label}/issue/lastro_apos_emissao", omega, step,
                        without_guard(step, "cobertura"),
                        lambda s: effective_reserve(s.after) >= required_reserve(s.after, s.after.supply))
        step = admin["attest"]
        mutant = with_guard(step, "sequencia_nova", Int("newSequence") >= t.sequence)
        yield from kill(f"replay-oraculo/{label}/attest/replay_sequencia", omega, step, mutant,
                        lambda s: s.after.sequence > t.sequence)

    # --- Habilitação em Ω: as precondições reutilizam os predicados das guardas. ---
    cap_ok = Implies(And(q > 0, source != dest, t.cap != 0), select(t.balances, dest) + q <= t.cap)
    move_pre = And(Not(t.paused), eligible(t, c, source), eligible(t, c, dest),
                   q <= unlocked(t, c, source), cap_ok)
    delegated_pre = And(tx["transferFrom"].domain, move_pre, effective_allowance(t, c, source) >= q)
    issue_pre = And(tx["issue"].domain, role, Not(t.paused), eligible(t, c, dest), q > 0,
                    t.supply + q <= U256,
                    Implies(t.cap != 0, select(t.balances, dest) + q <= t.cap),
                    Or(t.lockup == 0, c.now + t.lockup <= U64))
    if backed:
        issue_pre = And(issue_pre, t.oracle, t.sequence > 0, c.now < t.valid_until,
                        BPS * effective_reserve(t) >= t.k * (t.supply + q))
    redeem_pre = And(tx["redeem"].domain, role, q <= select(t.balances, source),
                     t.redeemed + q <= U256 if backed else BoolVal(True))
    for name, pre in (("transfer", And(tx["transfer"].domain, move_pre)), ("transferFrom", delegated_pre),
                      ("issue", issue_pre), ("redeem", redeem_pre)):
        yield claim(f"vivacidade/{label}/{name}/precondicoes_explicitas_habilitam", And(omega, pre),
                    tx[name].enabled())
        yield witness(f"vivacidade/{label}/{name}/precondicoes_satisfaziveis", And(omega, pre, q > 0))
    # Resgate administrativo não depende de pausa nem de credencial.
    yield witness(f"vivacidade/{label}/redeem/sob_pausa_sem_credencial",
                  And(omega, redeem_pre, q > 0, t.paused, Not(eligible(t, c, source))))

    # --- Eventos ambientais. ---
    w = Int("idWallet")
    revoke = env["credentialRevoke"]
    yield claim(f"evento/{label}/credentialRevoke/titular_inelegivel", And(omega, revoke.enabled()),
                Not(eligible(t, revoke.after, w)))
    yield witness(f"evento/{label}/credentialRevoke/elegivel_antes",
                  And(omega, revoke.enabled(), eligible(t, c, w), select(t.balances, w) > 0))
    warp = env["warp"]
    yield claim(f"evento/{label}/warp/expiracao_torna_inelegivel",
                And(omega, warp.enabled(), between_wallet(w), warp.after.now >= select(
                    tuple(x.expiry for x in c.ids), w)), Not(eligible(t, warp.after, w)))
    # Passos de contexto não recebem o token como argumento: a preservação de
    # saldos e supply é por construção (enquadramento), sem consulta ao solver.
    yield claim(f"evento/{label}/permanentlyExclude/exclui_e_desativa",
                And(omega, env["permanentlyExclude"].enabled()),
                And(env["permanentlyExclude"].after.ids[MARKET].excluded,
                    Not(eligible(t, env["permanentlyExclude"].after, MARKET))))
    for name in ("pause", "unpause", "setPolicy", "approve") + (
            ("setMinCoverage", "setReserveOracle", "attest", "revokeAttestation") if backed else ()):
        step = admin[name]
        yield claim(f"evento/{label}/{name}/sem_confisco", And(omega, step.enabled()),
                    And(*(a == b for a, b in zip(t.balances, step.after.balances)),
                        t.supply == step.after.supply, t.issued == step.after.issued,
                        t.redeemed == step.after.redeemed))
    if backed:
        issue_after = lambda t1: next(s for s in movement_steps(t1, c, True, source, dest, q, role)
                                      if s.name == "issue")
        rotate = admin["setReserveOracle"]
        rotation = And(omega, rotate.enabled())
        same_oracle = Bool("sameOracle")
        yield claim(f"evento/{label}/setReserveOracle/sem_fotografia_vigente_bloqueia_emissao",
                    And(rotation, Not(freshness(rotate.after, c))),
                    Not(issue_after(rotate.after).enabled()))
        yield claim(f"evento/{label}/setReserveOracle/mesmo_oraculo_preserva_fotografia",
                    And(rotation, same_oracle),
                    And(*(getattr(t, field) == getattr(rotate.after, field) for field in
                          ("reserve", "mark", "sequence", "issued_at", "valid_until"))))
        yield witness(f"evento/{label}/setReserveOracle/saudavel_antes_sem_fotografia_depois", And(
            rotation, t.supply > 0, Not(restricted_reserve(t, c)), rotate.after.sequence == 0,
            restricted_reserve(rotate.after, c)))
        yield witness(f"evento/{label}/setReserveOracle/fotografia_substituta_permite_emissao", And(
            rotation, Not(same_oracle), restricted_reserve(t, c), issue_after(rotate.after).enabled()))
        revoke_att = admin["revokeAttestation"]
        yield claim(f"evento/{label}/revokeAttestation/sem_atestado_vigente", And(omega, revoke_att.enabled()),
                    Not(freshness(revoke_att.after, c)))
        yield claim(f"evento/{label}/revokeAttestation/preserva_sequencia", And(omega, revoke_att.enabled()),
                    revoke_att.after.sequence == t.sequence)
        yield claim(f"evento/{label}/revokeAttestation/trunca_validade_em_now",
                    And(omega, revoke_att.enabled(), t.valid_until > c.now),
                    revoke_att.after.valid_until == c.now)
        set_k = admin["setMinCoverage"]
        yield witness(f"evento/{label}/setMinCoverage/aumento_de_k_cria_deficit", And(
            omega, set_k.enabled(), Not(restricted_reserve(t, c)), restricted_reserve(set_k.after, c),
            set_k.after.k > t.k))
        # Déficit numérico com fotografia vigente, distinto de expiração.
        yield witness(f"evento/{label}/deficit/transferencia_e_resgate_habilitados", And(
            omega, t.oracle, freshness(t, c), BPS * effective_reserve(t) < t.k * t.supply,
            tx["transfer"].enabled(), q > 0, source != dest, tx["redeem"].enabled()),
            ("supply", t.supply), ("reservaEfetiva", effective_reserve(t)), ("k", t.k))

    # --- Invariante nova: validade de credencial limitada (base e passo). ---
    inv = credential_validity_bounded
    # Mesma hipótese de base de propriedades.py: relógio no intervalo uint64.
    yield claim(f"indutiva/{label}/validade_credencial_limitada/base",
                And(initial_context(c), context_invariants(c)["relogio_uint64"]), inv(c))
    for name, step in env.items():
        yield claim(f"indutiva/{label}/validade_credencial_limitada/{name}",
                    And(omega, inv(c), step.enabled()), inv(step.after))
    issue_cred = env["credentialIssue"]
    yield from kill(f"sem-validade-maxima/{label}/credentialIssue/validade_credencial_limitada",
                    And(omega, inv(c)), issue_cred, without_guard(issue_cred, "validade_maxima"),
                    lambda s: inv(s.after))


def between_wallet(w):
    return And(0 <= w, w <= MARKET)


def market_controls():
    c, a, b, m = context("market_id"), token("asset_"), token("brl_"), market("market_")
    role = Bool("hasRequiredRole")

    def custody(a, b, m, c):
        return Implies(m.listed, And(c.ids[MARKET].excluded, a.balances[MARKET] == 0, b.balances[MARKET] == 0))

    omega = And(conjunction(context_invariants(c)),
                *(conjunction(token_invariants(t, c, True)) for t in (a, b)),
                conjunction(market_invariants(m)), custody(a, b, m, c))

    # --- sem-perna-tarifa: commit sem a terceira perna. ---
    for index in range(2):
        step, after_gross, gross, fee = settlement(m, c, a, b, index)
        after_asset, _, consumed = step.after
        mutant = replace(step, after=(after_asset, after_gross, consumed))

        def deltas(s, gross=gross, fee=fee):
            a1, b1, _ = s.after
            return And(b1.balances[TREASURY] == b.balances[TREASURY] + fee,
                       b1.balances[BUYER] == b.balances[BUYER] - gross - fee,
                       b1.balances[SELLER] == b.balances[SELLER] + gross,
                       a1.balances[BUYER] == a.balances[BUYER] + m.offer.quantity)

        yield from kill(f"sem-perna-tarifa/mercado/acceptProposal{index}/deltas_sem_escrow",
                        omega, step, mutant, deltas)

    # --- Composição: passos de ativo e de ambiente preservam a custódia zero. ---
    source, dest, q = Int("source"), Int("dest"), Int("q")
    for label, t in (("ativo", a), ("brl", b)):
        for step in movement_steps(t, c, True, source, dest, q, role):
            a1, b1 = (step.after, b) if t is a else (a, step.after)
            yield claim(f"indutiva/mercado/{label}_{step.name}/mercado_sem_custodia",
                        And(omega, step.enabled()), custody(a1, b1, m, c))
    for step in context_steps(c, role):
        yield claim(f"indutiva/mercado/{step.name}/mercado_sem_custodia",
                    And(omega, step.enabled()), custody(a, b, m, step.after))
        yield claim(f"indutiva/mercado/{step.name}/invariantes_de_mercado",
                    And(omega, step.enabled()), conjunction(market_invariants(m)))

    for step in market_steps(m, c, a, b, role):
        if step.name in ("cancelOffer", "cancelProposal0", "cancelProposal1"):
            yield witness(f"vivacidade/mercado/{step.name}/sob_pausa", And(omega, m.paused, step.enabled()))


# Guardas cuja avaliação lê o relógio. A lista é conferida contra as fórmulas
# do modelo por test_controles.py e reproduzida em estrutura-indutiva.md.
def clock_dependent_guards():
    """Mapeia `(modelo, transição) -> guardas que contêm a variável do relógio`."""
    result = {}
    for backed in (False, True):
        label, c, t, omega, (source, dest, q, role), tx, admin, env = _token_setup(backed)
        for name, step in (*tx.items(), *admin.items(), *env.items()):
            result[(label, name)] = sorted(g for g, f in step.guards.items() if _reads(f, c.now))
    c, a, b, m = context("market_id"), token("asset_"), token("brl_"), market("market_")
    steps = list(market_steps(m, c, a, b, Bool("hasRequiredRole")))
    steps += [settlement(m, c, a, b, i)[0] for i in range(2)]
    for step in steps:
        result[("mercado", step.name)] = sorted(g for g, f in step.guards.items() if _reads(f, c.now))
    return result


def _reads(formula, variable):
    if not hasattr(formula, "sexpr"):
        return False
    return any(v.eq(variable) for v in get_vars(formula))


def problemas_controle():
    return (*token_controls(False), *token_controls(True), *market_controls())


if __name__ == "__main__":
    from z3 import get_version_string

    print(f"Z3 {get_version_string()} | timeout=10000 ms/consulta | random_seed=0", flush=True)
    results = Counter()
    failures = 0
    for problem in problemas_controle():
        result, detail = consultar(problem)
        print(detail, flush=True)
        results[str(result)] += 1
        failures += result != problem.esperado
    print(f"{sum(results.values())} consultas: {dict(sorted(results.items()))} | divergências: {failures}")
    raise SystemExit(failures != 0)
