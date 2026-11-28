"""Semântica de um ativo e sua composição com BRL em um mercado finito.

Inteiros Z3, com limites explícitos para valores na EVM. Produtos e contadores
fantasma são matemáticos. Veja correspondencia.md para as projeções adotadas.
"""

from dataclasses import dataclass, fields, replace

from z3 import And, Bool, BoolVal, If, Implies, Int, IntVal, Not, Or

BPS = 10_000
U32 = 2**32 - 1
U64 = 2**64 - 1
U128 = 2**128 - 1
U256 = 2**256 - 1
DAY = 86_400
MAX_LOCK = 730 * DAY
MAX_ATTEST = 7 * DAY
MAX_TTL = 90 * DAY
WALLETS = range(4)
SELLER, BUYER, TREASURY, MARKET = WALLETS
NONE, OPEN, CANCELLED, EXECUTED = range(4)


def between(x, lo, hi):
    return And(lo <= x, x <= hi)


def ceil_div(x, divisor):
    return (x + IntVal(divisor - 1)) / divisor


def select(values, w):
    if isinstance(w, int):
        return values[w]
    return If(w == 0, values[0], If(w == 1, values[1], If(w == 2, values[2], values[MARKET])))


def write(values, w, value):
    return tuple(If(w == i, value, values[i]) for i in WALLETS)


@dataclass(frozen=True)
class Credential:
    active: object
    expiry: object
    group: object
    generation: object
    excluded: object


@dataclass(frozen=True)
class Context:
    now: object
    ids: tuple


@dataclass(frozen=True)
class Token:
    balances: tuple
    amounts: tuple
    until: tuple
    allowances: tuple
    owner_generations: tuple
    operator_generations: tuple
    supply: object
    issued: object
    redeemed: object
    cap: object
    groups: tuple
    lockup: object
    version: object
    paused: object
    oracle: object
    reserve: object
    mark: object
    sequence: object
    issued_at: object
    valid_until: object
    k: object


@dataclass(frozen=True)
class Offer:
    status: object
    expiry: object
    quantity: object
    ask: object


@dataclass(frozen=True)
class Proposal:
    status: object
    expiry: object
    price: object
    max_fee: object
    recipient: object
    asset_version: object
    payment_version: object
    asset_policy: object
    payment_policy: object


@dataclass(frozen=True)
class Market:
    offer: Offer
    proposals: tuple
    paused: object
    listed: object
    recipient: object
    bps: object


@dataclass(frozen=True)
class Step:
    name: str
    domain: object
    guards: dict
    after: object

    def enabled(self, omit=()):
        return And(self.domain, *(p for n, p in self.guards.items() if n not in omit))


def vector(prefix):
    return tuple(Int(f"{prefix}{i}") for i in WALLETS)


def context(prefix):
    return Context(Int(prefix + "time"), tuple(
        Credential(Bool(f"{prefix}active{i}"), Int(f"{prefix}expiry{i}"), Int(f"{prefix}group{i}"),
                   Int(f"{prefix}generation{i}"), Bool(f"{prefix}excluded{i}"))
        for i in WALLETS
    ))


def token(prefix):
    return Token(
        *(vector(prefix + n) for n in ("balance", "lock", "until", "allowance", "ownerGeneration", "operatorGeneration")),
        *(Int(prefix + n) for n in ("supply", "issued", "redeemed", "cap")),
        tuple(Bool(f"{prefix}allows{i}") for i in range(2)),
        Int(prefix + "lockup"), Int(prefix + "version"),
        Bool(prefix + "paused"), Bool(prefix + "configured"),
        *(Int(prefix + n) for n in ("reserve", "mark", "sequence", "issuedAt", "validUntil", "k")),
    )


def market(prefix):
    def ints(record, suffix):
        return record(*(Int(f"{prefix}{suffix}{f.name}") for f in fields(record)))

    return Market(ints(Offer, "o"), (ints(Proposal, "p0"), ints(Proposal, "p1")),
                  Bool(prefix + "paused"), Bool(prefix + "listed"),
                  Int(prefix + "recipient"), Int(prefix + "bps"))


def context_invariants(c):
    return {
        "relogio_uint64": between(c.now, 0, U64),
        "credenciais_tipadas": And(*(
            And(between(id_.expiry, 0, U64), between(id_.group, 0, 1), between(id_.generation, 0, U128),
                Implies(id_.excluded, Not(id_.active))) for id_ in c.ids
        )),
    }


def token_invariants(t, c, backed):
    return {
        "limites_uint": And(
            *(between(v, 0, U256) for v in (*t.balances, *t.amounts, *t.allowances, t.supply, t.cap)),
            *(between(v, 0, U64) for v in (*t.until, t.sequence, t.issued_at, t.valid_until)),
            *(between(v, 0, U128) for v in (*t.owner_generations, *t.operator_generations)),
            between(t.reserve, 0, U256), between(t.mark, 0, U256),
            between(t.version, 0, U32),
        ),
        "conservacao": t.supply == sum(t.balances),
        "emissao_liquida": And(t.redeemed >= 0, t.supply == t.issued - t.redeemed,
                              t.redeemed <= U256 if backed else True),
        "trava_ativa": And(*(Implies(t.until[i] > c.now, t.amounts[i] <= t.balances[i]) for i in WALLETS)),
        "politica_valida": And(Or(*t.groups), between(t.lockup, 0, MAX_LOCK)),
        "k_valido": between(t.k, BPS, 3 * BPS),
        "marca_resgate": t.mark <= t.redeemed,
        "atestado_no_passado": t.issued_at <= c.now,
    }


def market_invariants(m):
    o = m.offer
    return {
        "taxa_nominal": between(m.bps, 0, 200),
        "destinatario_valido": between(m.recipient, 0, 2),
        "oferta_tipificada": And(
            between(o.status, NONE, EXECUTED), between(o.expiry, 0, U64),
            between(o.quantity, 0, U128), between(o.ask, 0, U128),
            Implies(o.status != NONE, And(o.quantity > 0, o.ask > 0,
                                        gross_value(o.quantity, o.ask) <= U128)),
        ),
        "propostas_tipificadas": And(*(
            And(between(p.status, NONE, EXECUTED), between(p.expiry, 0, U64),
                between(p.price, 0, U128), between(p.max_fee, 0, U128),
                between(p.asset_version, 0, U32), between(p.payment_version, 0, U32),
                Implies(p.status != NONE, And(p.recipient == TREASURY, p.price >= o.ask, o.status != NONE,
                                             gross_value(o.quantity, p.price) <= U128)))
            for p in m.proposals
        )),
        "consumo_unico": (o.status == EXECUTED) == (
            If(m.proposals[0].status == EXECUTED, 1, 0) + If(m.proposals[1].status == EXECUTED, 1, 0) == 1
        ),
        "sem_duplo_consumo": Not(And(*(p.status == EXECUTED for p in m.proposals))),
    }


def initial_token(t):
    return And(*(v == 0 for v in (
        *t.balances, *t.amounts, *t.until, *t.allowances, *t.owner_generations, *t.operator_generations,
        t.supply, t.issued, t.redeemed,
        t.reserve, t.mark, t.sequence, t.issued_at, t.valid_until,
    )), Not(t.oracle), t.k == BPS, t.version == 1, Not(t.paused))


def initial_context(c):
    return And(*(And(Not(x.active), x.expiry == 0, x.group == 0, x.generation == 0, Not(x.excluded)) for x in c.ids))


def initial_market(m):
    return And(Not(m.paused), Not(m.listed), m.offer.status == NONE,
               *(p.status == NONE for p in m.proposals))


def unlocked(t, c, w):
    balance = select(t.balances, w)
    locked = select(t.amounts, w)
    return balance - If(select(t.until, w) > c.now, If(locked < balance, locked, balance), 0)


def effective_reserve(t):
    remaining = t.reserve - (t.redeemed - t.mark)
    return If(Or(t.redeemed < t.mark, remaining < 0), 0, remaining)


def freshness(t, c):
    return And(t.sequence > 0, c.now < t.valid_until)


def required_reserve(t, liability):
    return ceil_div(t.k * liability, BPS)


def cap_entry(t, wallet, amount, entry):
    return Implies(And(entry, t.cap != 0), select(t.balances, wallet) + amount <= t.cap)


def restricted_wallet(t, wallet):
    return And(t.cap != 0, select(t.balances, wallet) > t.cap)


def restricted_reserve(t, c):
    return Or(Not(t.oracle), Not(freshness(t, c)),
              effective_reserve(t) * BPS < t.k * t.supply)


def credential_guards(t, c, w, prefix):
    group = select(tuple(x.group for x in c.ids), w)
    return {
        prefix + "_ativa": select(tuple(And(x.active, Not(x.excluded)) for x in c.ids), w),
        prefix + "_prazo": select(tuple(x.expiry for x in c.ids), w) > c.now,
        prefix + "_grupo": If(group == 0, *t.groups),
    }


def credential_generation(c, wallet):
    return select(tuple(x.generation for x in c.ids), wallet)


def effective_allowance(t, c, source):
    return If(And(select(t.owner_generations, source) == credential_generation(c, source),
                  select(t.operator_generations, source) == c.ids[MARKET].generation),
              select(t.allowances, source), 0)


def movement_guards(t, c, source, dest, q, delegated):
    return {
        "despausado": Not(t.paused),
        **credential_guards(t, c, source, "origem"),
        **credential_guards(t, c, dest, "destino"),
        # O teste de saldo anterior a este muda o motivo, mas não a aceitação.
        "destravado": q <= unlocked(t, c, source),
        "teto_entrada": cap_entry(t, dest, q, And(q > 0, source != dest)),
        **({"allowance": effective_allowance(t, c, source) >= q} if delegated else {}),
    }


def move(t, c, source, dest, q, delegated=True):
    balances = tuple(b + If(dest == i, q, 0) - If(source == i, q, 0)
                     for i, b in enumerate(t.balances))
    allowances = t.allowances
    if delegated:
        allowances = tuple(
            If(And(source == i, effective_allowance(t, c, i) != U256), effective_allowance(t, c, i) - q, raw)
            for i, raw in enumerate(allowances)
        )
    return replace(t, balances=balances, allowances=allowances)


def movement_steps(t, c, backed, source, dest, q, role):
    u = And(between(source, 0, MARKET), between(dest, 0, MARKET), between(q, 0, U256))
    for name, delegated in (("transfer", False), ("transferFrom", True)):
        yield Step(name, u, movement_guards(t, c, source, dest, q, delegated),
                   move(t, c, source, dest, q, delegated))

    deadline = c.now + t.lockup
    old_until = select(t.until, dest)
    old_amount = select(t.amounts, dest)
    yield Step("issue", u, {
        "emissor": role,
        "despausado": Not(t.paused),
        **credential_guards(t, c, dest, "destino"),
        "emissao_positiva": q > 0,
        "folga_supply": t.supply + q <= U256,
        "teto_entrada": cap_entry(t, dest, q, q > 0),
        "prazo_cabe": Or(t.lockup == 0, deadline <= U64),
        **({
            "oraculo_configurado": t.oracle,
            "atestado_vigente": freshness(t, c),
            "cobertura": effective_reserve(t) * BPS >= t.k * (t.supply + q),
        } if backed else {}),
    }, replace(t, supply=t.supply + q, issued=t.issued + q,
               balances=write(t.balances, dest, select(t.balances, dest) + q),
               amounts=write(t.amounts, dest, If(t.lockup == 0, old_amount,
                                                  If(old_until > c.now, old_amount, 0) + q)),
               until=write(t.until, dest, If(Or(t.lockup == 0, old_until >= deadline), old_until, deadline))))

    remaining = select(t.balances, source) - q
    raw = select(t.amounts, source)
    yield Step("redeem", u, {
        "resgatador": role,
        "saldo": remaining >= 0,
        **({"contador_cabe": t.redeemed + q <= U256} if backed else {}),
    }, replace(t, supply=t.supply - q, redeemed=t.redeemed + q,
               balances=write(t.balances, source, remaining),
               amounts=write(t.amounts, source, If(raw > remaining, remaining, raw))))


def token_admin_steps(t, c, backed, role):
    cap, lockup, k, reserve, mark, sequence, issued_at, until = (
        Int(n) for n in ("newCap", "newLockup", "newK", "newReserve", "newMark",
                         "newSequence", "newIssuedAt", "newValidUntil")
    )
    groups = Bool("newGroup0"), Bool("newGroup1")
    yield Step("setPolicy", And(between(cap, 0, U256), between(lockup, 0, U64)), {
        "administrador_politica": role,
        "grupos_nao_vazios": Or(*groups),
        "carencia_maxima": lockup <= MAX_LOCK,
    }, replace(t, cap=cap, groups=groups, lockup=lockup, version=(t.version + 1) % (U32 + 1)))
    for paused in (True, False):
        yield Step("pause" if paused else "unpause", True, {"pausador": role}, replace(t, paused=BoolVal(paused)))
    w, q = Int("approvalWallet"), Int("approvalAmount")
    yield Step("approve", And(between(w, 0, MARKET), between(q, 0, U256)), {},
               replace(t, allowances=write(t.allowances, w, q),
                       owner_generations=write(t.owner_generations, w, credential_generation(c, w)),
                       operator_generations=write(t.operator_generations, w, c.ids[MARKET].generation)))

    if backed:
        yield Step("setMinCoverage", between(k, 0, U256), {
            "administrador_politica": role, "k_min": k >= BPS, "k_max": k <= 3 * BPS,
        }, replace(t, k=k))
        # Seleciona a fotografia armazenada no destino. A identidade do
        # oráculo e as fotografias que deixaram de ser selecionadas são abstraídas.
        same_oracle = Bool("sameOracle")
        snapshot = {
            field: Int("replacement_" + field)
            for field in ("reserve", "mark", "sequence", "issued_at", "valid_until")
        }
        replacement = replace(t, **snapshot)
        replacement_domain = And(
            between(replacement.reserve, 0, U256), between(replacement.mark, 0, t.redeemed),
            between(replacement.sequence, 0, U64), between(replacement.issued_at, 0, c.now),
            between(replacement.valid_until, replacement.issued_at, replacement.issued_at + MAX_ATTEST),
            replacement.issued_at + MAX_ATTEST <= U64,
            Implies(replacement.sequence == 0, And(*(value == 0 for value in snapshot.values()))),
        )
        yield Step("setReserveOracle", And(Implies(same_oracle, t.oracle),
                                          Implies(Not(same_oracle), replacement_domain)), {
            "administrador_raiz": role, "oraculo_com_codigo": Bool("oracleHasCode"),
        }, replace(t, oracle=BoolVal(True), **{
            field: If(same_oracle, getattr(t, field), value) for field, value in snapshot.items()
        }))
        yield Step("attest", And(between(reserve, 0, U256), between(mark, 0, U256),
                                *(between(x, 0, U64) for x in (sequence, issued_at, until))), {
            "ativo_correto": Bool("attestedTokenMatches"),
            "assinatura_dominio": Bool("signatureMatchesPayloadAndDomain"),
            "atestador": role,
            "sequencia_nova": sequence > t.sequence,
            "salto_maximo": sequence - t.sequence <= 1000,
            "marca_realizada": mark <= t.redeemed,
            "sem_fotografia_futura": issued_at <= c.now,
            "fotografia_monotona": issued_at >= t.issued_at,
            "nao_vencida": until > c.now,
            "validade_maxima": until <= issued_at + MAX_ATTEST,
            "prazo_cabe": issued_at + MAX_ATTEST <= U64,
        }, replace(t, reserve=reserve, mark=mark, sequence=sequence, issued_at=issued_at, valid_until=until))
        yield Step("revokeAttestation", True, {"administrador_raiz": role},
                   replace(t, valid_until=If(t.valid_until > c.now, c.now, t.valid_until)))


def context_steps(c, role):
    w, expiry, group, now = (Int(n) for n in ("idWallet", "newExpiry", "newGroup", "newTime"))
    for action in ("credentialIssue", "credentialRevoke", "permanentlyExclude"):
        issue = action == "credentialIssue"
        exclude = action == "permanentlyExclude"
        guards = {"administrador_raiz" if exclude else "registrador": role}
        domain = w == MARKET if exclude else between(w, 0, MARKET)
        selected = tuple(w == i for i in WALLETS)
        bumps = tuple(And(selected[i], And(Not(x.active), x.generation != 0) if issue
                          else Not(x.excluded)) for i, x in enumerate(c.ids))
        guards["geracao_cabe"] = And(*(Implies(bump, x.generation < U128) for bump, x in zip(bumps, c.ids)))
        if issue:
            guards.update(validade_futura=expiry > c.now, validade_maxima=expiry <= c.now + MAX_LOCK,
                          credenciavel=Not(select(tuple(x.excluded for x in c.ids), w)))
            domain = And(domain, between(expiry, 0, U64), between(group, 0, 1))
        updated = tuple(And(selected[i], Or(issue, Not(x.excluded))) for i, x in enumerate(c.ids))
        ids = tuple(Credential(
            If(updated[i], issue, x.active),
            If(updated[i], expiry if issue else 0, x.expiry),
            If(updated[i], group if issue else 0, x.group),
            If(bumps[i], x.generation + 1, x.generation),
            Or(x.excluded, And(selected[i], exclude)),
        ) for i, x in enumerate(c.ids))
        yield Step(action, domain, guards, replace(c, ids=ids))
    yield Step("warp", between(now, 0, U64), {"monotono": now >= c.now}, replace(c, now=now))


def gross_value(quantity, price):
    return ceil_div(quantity * price, 100)


def fee_value(gross, bps):
    return ceil_div(gross * bps, BPS)


def effective_fee_allowed(gross, bps):
    return BPS * fee_value(gross, bps) <= 200 * gross


def policy_commitment(token):
    # Codificação injetiva dos parâmetros na projeção de dois grupos.
    group_bits = If(token.groups[0], 1, 0) + If(token.groups[1], 2, 0)
    return 4 * (token.cap * (MAX_LOCK + 1) + token.lockup) + group_bits


def market_admission(payment):
    return {
        "bytecode_brl": Bool("paymentRuntimeMatches"),
        "codigo_brl_e_decimais": Bool("paymentConfigurationMatches"),
        "bytecode_registro": Bool("registryRuntimeMatches"),
        "saldo_brl_zerado": payment.balances[MARKET] == 0,
    }


def order_open(o, c, label):
    return {label + "_aberta": o.status == OPEN, label + "_vigente": c.now < o.expiry}


def order_expiry(c, expiry):
    return {"prazo_futuro": expiry > c.now, "ttl": expiry <= c.now + MAX_TTL}


def set_proposal(m, index, p):
    return replace(m, proposals=tuple(p if i == index else old for i, old in enumerate(m.proposals)))


def market_steps(m, c, asset, payment, role):
    o = m.offer
    quantity, price, expiry, max_fee, bps, recipient = (
        Int(n) for n in ("orderQty", "orderPrice", "orderExpiry", "orderMaxFee", "newFeeBps", "newRecipient")
    )
    unpaused = {"mercado_despausado": Not(m.paused)}
    yield Step("postOffer", And(between(quantity, 0, U128), between(price, 0, U128),
                                between(expiry, 0, U64), o.status == NONE), {
        **unpaused, "listado": m.listed, "quantidade_positiva": quantity > 0,
        "preco_positivo": price > 0, **order_expiry(c, expiry),
        "gross_cabe": gross_value(quantity, price) <= U128,
    }, replace(m, offer=Offer(OPEN, expiry, quantity, price)))
    yield Step("cancelOffer", True, {
        "vendedor": Bool("callerIsSeller"), **order_open(o, c, "oferta"), "hash_oferta": Bool("offerHashMatches"),
    }, replace(m, offer=replace(o, status=CANCELLED)))
    treasury, av, pv, ah, ph = (Int(name) for name in (
        "expectedTreasury", "expectedAssetVersion", "expectedPaymentVersion", "expectedAssetHash", "expectedPaymentHash"
    ))
    asset_policy, payment_policy = policy_commitment(asset), policy_commitment(payment)
    for index, p in enumerate(m.proposals):
        gross = gross_value(o.quantity, price)
        yield Step(f"submitProposal{index}", And(p.status == NONE, between(price, 0, U128),
                                                between(max_fee, 0, U128), between(expiry, 0, U64)), {
            **unpaused, **order_open(o, c, "oferta"), "hash_oferta": Bool("offerHashMatches"),
            "partes_distintas": Bool("buyerDiffersFromSeller"),
            "tesouraria_distinta": m.recipient == TREASURY,
            "tesouraria_cotada": treasury == m.recipient,
            "preco_minimo": price >= o.ask, **order_expiry(c, expiry),
            "gross_cabe": gross <= U128,
            "taxa_efetiva": effective_fee_allowed(gross, m.bps),
            "versao_cotada_ativo": av == asset.version,
            "versao_cotada_brl": pv == payment.version,
            "politica_cotada_ativo": ah == asset_policy,
            "politica_cotada_brl": ph == payment_policy,
        }, set_proposal(m, index, Proposal(OPEN, expiry, price, max_fee, treasury, av, pv, ah, ph)))
        yield Step(f"cancelProposal{index}", True, {
            "comprador": Bool("callerIsBuyer"), **order_open(o, c, "oferta"),
            **order_open(p, c, "proposta"), "hash_termos": Bool("termsHashMatches"),
        }, set_proposal(m, index, replace(p, status=CANCELLED)))
    yield Step("setFeeBps", between(bps, 0, 2**16 - 1), {
        "administrador_tarifa": role, "taxa_maxima": bps <= 200,
    }, replace(m, bps=bps))
    yield Step("setFeeRecipient", between(recipient, 0, 2), {
        "administrador_tarifa": role,
    }, replace(m, recipient=recipient))
    listed = Bool("newListed")
    yield Step("setAssetListed", True, {
        "administrador_mercado": role,
        "bytecode_ativo": Implies(listed, Bool("assetRuntimeMatches")),
        "codigo_e_decimais_ativo": Implies(listed, Bool("assetConfigurationMatches")),
        "registro_compartilhado": Implies(listed, Bool("assetSharesRegistry")),
        "mercado_excluido": Implies(listed, c.ids[MARKET].excluded),
        "saldo_ativo_zerado": Implies(listed, asset.balances[MARKET] == 0),
        "saldo_brl_zerado": Implies(listed, payment.balances[MARKET] == 0),
    }, replace(m, listed=listed))
    for paused in (True, False):
        yield Step("pauseMarket" if paused else "unpauseMarket", True,
                   {"administrador_mercado": role}, replace(m, paused=BoolVal(paused)))


def settlement(m, c, asset, payment, index):
    o, p = m.offer, m.proposals[index]
    gross = gross_value(o.quantity, p.price)
    fee = fee_value(gross, m.bps)
    guards = {
        "mercado_despausado": Not(m.paused),
        "vendedor": Bool("callerIsSeller"),
        **order_open(o, c, "oferta"), **order_open(p, c, "proposta"),
        "hash_termos": Bool("termsHashMatches"),
        "listado": m.listed,
        "versao_ativo": asset.version == p.asset_version,
        "versao_brl": payment.version == p.payment_version,
        "politica_ativo": policy_commitment(asset) == p.asset_policy,
        "politica_brl": policy_commitment(payment) == p.payment_policy,
        "gross_cabe": gross <= U128,
        "taxa_efetiva": effective_fee_allowed(gross, m.bps),
        "maxFee": fee <= p.max_fee,
    }
    legs = (
        ("ativo", asset, SELLER, BUYER, o.quantity),
        ("brl", payment, BUYER, SELLER, gross),
        ("tarifa", payment, BUYER, TREASURY, fee),
    )
    for name, token_, source, dest, q in legs:
        guards.update({name + "_" + key: Implies(q > 0, valid)
                       for key, valid in movement_guards(token_, c, source, dest, q, True).items()})
    guards.update(
        brl_total_destravado=unlocked(payment, c, BUYER) >= gross + fee,
        brl_total_allowance=effective_allowance(payment, c, BUYER) >= gross + fee,
    )
    after_asset = move(asset, c, SELLER, BUYER, o.quantity)
    after_gross = move(payment, c, BUYER, SELLER, gross)
    after_fee = move(after_gross, c, BUYER, TREASURY, fee)
    consumed = set_proposal(replace(m, offer=replace(o, status=EXECUTED)), index, replace(p, status=EXECUTED))
    step = Step(f"acceptProposal{index}", True, guards, (after_asset, after_fee, consumed))
    return step, after_gross, gross, fee


def attempt(step, prior, after_gross, fee, leg_ok, rollback=True):
    """Execução provisória em ordem, com ponto de commit após a última perna."""
    a, p, m = prior
    after_asset, after_fee, consumed = step.after
    first = And(step.enabled(), leg_ok[0])
    second = And(first, leg_ok[1])
    commit = And(second, Or(fee == 0, leg_ok[2]))
    if rollback:
        persisted = choose(commit, step.after, prior)
        persistent_legs = (commit, commit, And(commit, fee > 0))
    else:
        # Mutação de atomicidade. Publica os estados provisórios antes do commit.
        persisted = (choose(first, after_asset, a),
                     choose(commit, after_fee, choose(second, after_gross, p)),
                     choose(first, consumed, m))
        persistent_legs = (first, second, And(commit, fee > 0))
    return commit, persisted, persistent_legs


def same(left, right):
    if isinstance(left, tuple):
        return And(*(same(a, b) for a, b in zip(left, right, strict=True)))
    if hasattr(left, "__dataclass_fields__"):
        return And(*(same(getattr(left, f.name), getattr(right, f.name)) for f in fields(left)))
    return left == right


def choose(condition, left, right):
    if isinstance(left, tuple):
        return tuple(choose(condition, a, b) for a, b in zip(left, right, strict=True))
    if hasattr(left, "__dataclass_fields__"):
        return type(left)(*(choose(condition, getattr(left, f.name), getattr(right, f.name)) for f in fields(left)))
    return If(condition, left, right)
