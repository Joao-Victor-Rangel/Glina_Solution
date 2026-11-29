using IdentityRegistry as registry;

methods {
    function totalSupply() external returns (uint256) envfree;
    function balanceOf(address) external returns (uint256) envfree;
    function allowance(address,address) external returns (uint256) envfree;
    function policyVersion() external returns (uint32) envfree;
    function policy() external returns (CompliantToken.Policy) envfree;
    function paused() external returns (bool) envfree;
    function lockOf(address) external returns (uint256,uint64) envfree;
    function lockedBalanceOf(address) external returns (uint256);
    function unlockedBalanceOf(address) external returns (uint256);
    function POLICY_ADMIN_ROLE() external returns (bytes32) envfree;
    function PAUSER_ROLE() external returns (bytes32) envfree;
    function ISSUER_ROLE() external returns (bytes32) envfree;
    function REDEEMER_ROLE() external returns (bytes32) envfree;
    function registry.isVerified(address) external returns (bool);
    function registry.eligibilityGroupOf(address) external returns (uint8) envfree;
    function registry.permanentlyExcluded(address) external returns (bool) envfree;
    function registry.revoke(address) external;
    function canTransfer(address,address,uint256) external returns (bool,CompliantToken.Reason);
    function canTransferFrom(address,address,address,uint256) external returns (bool,CompliantToken.Reason);
    function canIssue(address,uint256) external returns (bool,CompliantToken.Reason);
}

rule revocationInvalidatesAllowance(env registrar, address owner, address spender, bool revokeSpender) {
    address wallet = revokeSpender ? spender : owner;
    require !registry.permanentlyExcluded(wallet);
    require allowance(owner, spender) > 0;
    registry.revoke(registrar, wallet);
    assert allowance(owner, spender) == 0;
    satisfy allowance(owner, spender) == 0;
}

ghost mathint sumBalances {
    init_state axiom sumBalances == 0;
}
ghost mathint minted {
    init_state axiom minted == 0;
}
ghost mathint burned {
    init_state axiom burned == 0;
}
// A soma de um ghost cobre só os valores conhecidos e não é deduzida do
// `forall`; o axioma inicial da soma explicita o mesmo estado vazio.
ghost mapping(address => uint256) balanceBook {
    init_state axiom forall address wallet. balanceBook[wallet] == 0;
    init_state axiom (usum address wallet. balanceBook[wallet]) == 0;
}

hook Sstore _balances[KEY address wallet] uint256 next (uint256 prior) {
    sumBalances = sumBalances + to_mathint(next) - to_mathint(prior);
    balanceBook[wallet] = next;
}

hook Sstore _totalSupply uint256 next (uint256 prior) {
    minted = minted + (next > prior ? to_mathint(next) - to_mathint(prior) : 0);
    burned = burned + (prior > next ? to_mathint(prior) - to_mathint(next) : 0);
}

// SPEC 3.1/3.3 Conservação.
// Os passos indutivos que movem saldo assumem, no pré-estado, invariantes
// provados na mesma execução para as contas tocadas pela chamada. Os demais
// métodos não escrevem saldos nem supply.
invariant supplyEqualsAllBalances()
    to_mathint(totalSupply()) == sumBalances
    {
        preserved transfer(address to, uint256 amount) with (env e) {
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(e.msg.sender);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved transferFrom(address from, address to, uint256 amount) with (env e) {
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(from);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved issue(address to, uint256 amount) with (env e) {
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved redeem(address from, uint256 amount) with (env e) {
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(from);
        }
    }

// SPEC 3.1/3.3 Conservação: a soma não negativa também permite limitar
// a soma das contas distintas nas regras sobre deltas e aritmética ERC-20.
invariant supplyEqualsTrackedSum()
    to_mathint(totalSupply()) == (usum address wallet. balanceBook[wallet])
    {
        preserved transfer(address to, uint256 amount) with (env e) {
            requireInvariant balanceHookMatchesStorage(e.msg.sender);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved transferFrom(address from, address to, uint256 amount) with (env e) {
            requireInvariant balanceHookMatchesStorage(from);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved issue(address to, uint256 amount) with (env e) {
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved redeem(address from, uint256 amount) with (env e) {
            requireInvariant balanceHookMatchesStorage(from);
        }
    }

// SPEC 3.1/3.3 Conservação: onlyMovementRoutes, issueChecks e adminRedeem
// vinculam os contadores de escritas SSTORE aos valores das operações da API.
invariant supplyEqualsNetIssuance()
    to_mathint(totalSupply()) == minted - burned;

// SPEC 3.1/3.3 Conservação: consequência local útil no passo indutivo.
invariant balanceHookMatchesStorage(address holder)
    balanceBook[holder] == balanceOf(holder);

invariant individualBalanceFitsSupply(address holder)
    balanceOf(holder) <= totalSupply()
    {
        preserved transfer(address to, uint256 amount) with (env e) {
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(holder);
            requireInvariant balanceHookMatchesStorage(e.msg.sender);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved transferFrom(address from, address to, uint256 amount) with (env e) {
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(holder);
            requireInvariant balanceHookMatchesStorage(from);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved issue(address to, uint256 amount) with (env e) {
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(holder);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved redeem(address from, uint256 amount) with (env e) {
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(holder);
            requireInvariant balanceHookMatchesStorage(from);
        }
    }

// SPEC 3.1/3.3 Governança.
invariant wellFormedPolicy()
    policy().allowedGroups != 0 && policy().lockupSeconds <= 63072000;

// SPEC 3.1/3.2/3.3 Carência: trava efetiva. O prazo vencido é tratado à parte.
invariant effectiveLockFitsBalance(env e, address holder)
    lockedBalanceOf(e, holder) <= balanceOf(holder);

definition groupAllowed(uint256 mask, uint8 group) returns bool =
    ((mask >> group) & 1) == 1;

definition entryBounded(uint256 cap, uint256 balanceBefore, uint256 balanceAfter) returns bool =
    balanceAfter > balanceBefore => cap == 0 || balanceAfter <= cap;

definition maxTokenUint() returns mathint = 115792089237316195423570985008687907853269984665640564039457584007913129639935;

definition finiteDebit(uint256 previous, mathint debit) returns mathint =
    to_mathint(previous) == maxTokenUint() ? maxTokenUint() : to_mathint(previous) - debit;

// O endereço é validado pela consulta antes de _check. Dentro de _check,
// a jurisdição do remetente precede qualquer verificação do destinatário.
function commonReason(env e, address from, address to, uint256 amount) returns CompliantToken.Reason {
    if (to == 0) { return CompliantToken.Reason.INVALID_ADDRESS; }
    if (paused()) { return CompliantToken.Reason.PAUSED; }
    CompliantToken.Policy config = policy();
    if (from != 0) {
        if (!registry.isVerified(e, from)) { return CompliantToken.Reason.SENDER_NOT_APPROVED; }
        if (!groupAllowed(config.allowedGroups, registry.eligibilityGroupOf(from))) {
            return CompliantToken.Reason.SENDER_JURISDICTION;
        }
    }
    if (!registry.isVerified(e, to)) { return CompliantToken.Reason.RECIPIENT_NOT_APPROVED; }
    if (!groupAllowed(config.allowedGroups, registry.eligibilityGroupOf(to))) {
        return CompliantToken.Reason.RECIPIENT_JURISDICTION;
    }
    if (from != 0) {
        uint256 balance = balanceOf(from);
        uint256 raw;
        uint64 until;
        (raw, until) = lockOf(from);
        mathint locked = until <= e.block.timestamp ? 0 : raw < balance ? to_mathint(raw) : to_mathint(balance);
        if (amount > balance) { return CompliantToken.Reason.INSUFFICIENT_BALANCE; }
        if (to_mathint(amount) + locked > balance) { return CompliantToken.Reason.LOCKUP_ACTIVE; }
    } else {
        if (amount == 0) { return CompliantToken.Reason.ZERO_ISSUE; }
        if (to_mathint(totalSupply()) + amount > maxTokenUint()) { return CompliantToken.Reason.SUPPLY_LIMIT; }
    }
    if (config.maxBalance != 0 && from != to && amount != 0 &&
        to_mathint(balanceOf(to)) + amount > config.maxBalance) {
        return CompliantToken.Reason.CONCENTRATION_EXCEEDED;
    }
    return CompliantToken.Reason.OK;
}

function transferReason(env e, address from, address to, uint256 amount) returns CompliantToken.Reason {
    if (from == 0) { return CompliantToken.Reason.INVALID_ADDRESS; }
    return commonReason(e, from, to, amount);
}

definition issueDeadlineFits(uint256 time, uint64 duration) returns bool =
    duration == 0 || (to_mathint(time) % 18446744073709551616) + duration <= 18446744073709551615;

// SPEC 3.3/3.4/4.1 Autorização, conservação: universo de seletores do contrato
// primário. As quatro regras tipadas abaixo definem exatamente os efeitos em
// todas as contas e as guardas para cada um dos quatro caminhos permitidos.
// Funções view não escrevem estado e ficam fora. O resgate tem regra própria,
// abaixo, porque o pré-estado precisa do invariante para a conta debitada.
rule onlyMovementRoutes(method f, env e, calldataarg args, address holder) filtered {
    f -> !f.isView && f.selector != sig:redeem(address,uint256).selector
} {
    uint256 preBalance = balanceOf(holder);
    uint256 preSupply = totalSupply();
    mathint preMinted = minted;
    mathint preBurned = burned;
    bool issuer = hasRole(ISSUER_ROLE(), e.msg.sender);
    bool redeemer = hasRole(REDEEMER_ROLE(), e.msg.sender);
    bool live = !paused();
    uint256 cap = policy().maxBalance;
    f@withrevert(e, args);
    bool success = !lastReverted;
    uint256 postBalance = balanceOf(holder);
    bool isIssue = f.selector == sig:issue(address,uint256).selector;
    bool isRedeem = f.selector == sig:redeem(address,uint256).selector;
    bool isTransfer = f.selector == sig:transfer(address,uint256).selector ||
        f.selector == sig:transferFrom(address,address,uint256).selector;
    assert postBalance != preBalance =>
        success && ((isTransfer && live) || (isIssue && issuer && live) || (isRedeem && redeemer));
    assert entryBounded(cap, preBalance, postBalance);
    assert !isIssue => minted == preMinted;
    assert !isRedeem => burned == preBurned;
    assert !isIssue && !isRedeem => totalSupply() == preSupply;
}

// Mesmas obrigações de onlyMovementRoutes, instanciadas para o resgate.
rule onlyMovementRoutesOnRedeem(env e, address from, uint256 amount, address holder) {
    requireInvariant individualBalanceFitsSupply(from);
    uint256 preBalance = balanceOf(holder);
    mathint preMinted = minted;
    bool redeemer = hasRole(REDEEMER_ROLE(), e.msg.sender);
    uint256 cap = policy().maxBalance;
    redeem@withrevert(e, from, amount);
    bool success = !lastReverted;
    uint256 postBalance = balanceOf(holder);
    assert postBalance != preBalance => success && redeemer;
    assert entryBounded(cap, preBalance, postBalance);
    assert minted == preMinted;
}

// SPEC 3.2/3.3/4.2 Conservação, autorização, jurisdição, carência e concentração.
rule transferChecks(env e, address to, uint256 amount, address holder) {
    require e.msg.value == 0;
    require e.msg.sender != 0;
    uint256 raw;
    uint64 until;
    (raw, until) = lockOf(holder);
    address sender = e.msg.sender;
    requireInvariant supplyEqualsTrackedSum();
    requireInvariant balanceHookMatchesStorage(sender);
    requireInvariant balanceHookMatchesStorage(to);
    requireInvariant individualBalanceFitsSupply(sender);
    requireInvariant individualBalanceFitsSupply(to);
    uint256 supply = totalSupply();
    uint256 preBalance = balanceOf(holder);
    uint256 unlocked = unlockedBalanceOf(e, sender);
    CompliantToken.Policy p = policy();
    bool eligible = registry.isVerified(e, sender) && registry.isVerified(e, to) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(sender)) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(to));
    bool live = !paused();
    CompliantToken.Reason expectedReason = transferReason(e, sender, to, amount);
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canTransfer(e, sender, to, amount);
    assert reason == expectedReason && preview == (expectedReason == CompliantToken.Reason.OK);
    transfer@withrevert(e, to, amount);
    bool success = !lastReverted;
    uint256 postBalance = balanceOf(holder);
    assert preview => success;
    assert !preview => !success;
    assert success => live && sender != 0 && to != 0 && eligible && amount <= unlocked;
    assert totalSupply() == supply;
    assert to_mathint(postBalance) == to_mathint(preBalance) +
        (success && holder == to ? to_mathint(amount) : 0) -
        (success && holder == sender ? to_mathint(amount) : 0);
    assert entryBounded(p.maxBalance, preBalance, postBalance);
    uint256 postRaw;
    uint64 postUntil;
    (postRaw, postUntil) = lockOf(holder);
    assert postRaw == raw && postUntil == until;
}

// SPEC 3.2/3.3/4.2: mesmas guardas para o operador delegado e allowance.
rule delegatedChecks(env e, address from, address to, uint256 amount, address holder) {
    require e.msg.value == 0;
    require e.msg.sender != 0;
    uint256 raw;
    uint64 until;
    (raw, until) = lockOf(holder);
    requireInvariant supplyEqualsTrackedSum();
    requireInvariant balanceHookMatchesStorage(from);
    requireInvariant balanceHookMatchesStorage(to);
    requireInvariant individualBalanceFitsSupply(from);
    requireInvariant individualBalanceFitsSupply(to);
    uint256 supply = totalSupply();
    uint256 preBalance = balanceOf(holder);
    uint256 unlocked = unlockedBalanceOf(e, from);
    uint256 approved = allowance(from, e.msg.sender);
    CompliantToken.Policy p = policy();
    bool eligible = registry.isVerified(e, from) && registry.isVerified(e, to) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(from)) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(to));
    bool live = !paused();
    CompliantToken.Reason transferOnly = transferReason(e, from, to, amount);
    CompliantToken.Reason expectedReason;
    if (transferOnly == CompliantToken.Reason.OK && amount > approved) {
        expectedReason = CompliantToken.Reason.INSUFFICIENT_ALLOWANCE;
    } else {
        expectedReason = transferOnly;
    }
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canTransferFrom(e, e.msg.sender, from, to, amount);
    assert reason == expectedReason && preview == (expectedReason == CompliantToken.Reason.OK);
    transferFrom@withrevert(e, from, to, amount);
    bool success = !lastReverted;
    uint256 postBalance = balanceOf(holder);
    assert preview => success;
    assert !preview => !success;
    assert success => live && from != 0 && to != 0 && eligible && amount <= unlocked && amount <= approved;
    assert totalSupply() == supply;
    assert to_mathint(postBalance) == to_mathint(preBalance) +
        (success && holder == to ? to_mathint(amount) : 0) -
        (success && holder == from ? to_mathint(amount) : 0);
    assert entryBounded(p.maxBalance, preBalance, postBalance);
    uint256 postRaw;
    uint64 postUntil;
    (postRaw, postUntil) = lockOf(holder);
    assert postRaw == raw && postUntil == until;
}

// SPEC 3.2/3.3/4.1 Autorização, jurisdição, carência, concentração e conservação.
rule issueChecks(env e, address to, uint256 amount, address holder) {
    requireInvariant individualBalanceFitsSupply(to);
    uint256 supply = totalSupply();
    uint256 preBalance = balanceOf(holder);
    mathint preMinted = minted;
    CompliantToken.Policy p = policy();
    bool issuer = hasRole(ISSUER_ROLE(), e.msg.sender);
    bool allowed = !paused() && registry.isVerified(e, to) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(to));
    uint256 preLock;
    uint64 preUntil;
    (preLock, preUntil) = lockOf(to);
    issue@withrevert(e, to, amount);
    bool success = !lastReverted;
    uint256 postBalance = balanceOf(holder);
    uint256 postLock;
    uint64 postUntil;
    (postLock, postUntil) = lockOf(to);
    assert success => issuer && allowed && to != 0 && amount > 0;
    assert to_mathint(totalSupply()) == to_mathint(supply) + (success ? to_mathint(amount) : 0);
    assert minted == preMinted + (success ? to_mathint(amount) : 0);
    assert to_mathint(postBalance) == to_mathint(preBalance) +
        (success && holder == to ? to_mathint(amount) : 0);
    assert entryBounded(p.maxBalance, preBalance, postBalance);
    assert success && p.lockupSeconds > 0 =>
        to_mathint(postLock) == to_mathint(amount) +
            (preUntil > e.block.timestamp ? to_mathint(preLock) : 0) &&
        postUntil >= preUntil &&
        to_mathint(postUntil) >= (to_mathint(e.block.timestamp) % 18446744073709551616) + p.lockupSeconds;
    mathint deadline = to_mathint(e.block.timestamp) + p.lockupSeconds;
    assert success && p.lockupSeconds > 0 && deadline <= 18446744073709551615 =>
        to_mathint(postUntil) == (deadline > preUntil ? deadline : to_mathint(preUntil));
    assert success && p.lockupSeconds == 0 => postLock == preLock && postUntil == preUntil;
}

// SPEC 3.2/3.3/4.2: consulta de emissão e execução no mesmo bloco.
rule issuePreviewEquivalence(env e, address to, uint256 amount) {
    require issueDependencyInScope();
    require e.msg.value == 0;
    requireInvariant individualBalanceFitsSupply(to);
    uint256 raw;
    uint64 deadline;
    (raw, deadline) = lockOf(to);
    requireInvariant activeRawLockPreserved(e, to);
    bool fits = issueDeadlineFits(e.block.timestamp, policy().lockupSeconds);
    bool issuer = hasRole(ISSUER_ROLE(), e.msg.sender);
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue@withrevert(e, to, amount);
    bool readable = !lastReverted;
    CompliantToken.Reason common = commonReason(e, 0, to, amount);
    CompliantToken.Reason expected;
    if (common == CompliantToken.Reason.OK) { expected = expectedIssueExtension(e, amount); } else { expected = common; }
    assert readable && reason == expected && preview == (expected == CompliantToken.Reason.OK);
    issue@withrevert(e, to, amount);
    assert readable && preview && issuer && fits => !lastReverted;
    assert !readable || !preview || !issuer || !fits => lastReverted;
}

// SPEC 3.2/3.3/5: resgate é a saída administrativa, inclusive em restrição.
rule adminRedeem(env e, address from, uint256 amount, address holder) {
    requireInvariant individualBalanceFitsSupply(from);
    uint256 supply = totalSupply();
    uint256 seen = balanceOf(from);
    uint256 preBalance = balanceOf(holder);
    mathint preBurned = burned;
    bool role = hasRole(REDEEMER_ROLE(), e.msg.sender);
    uint256 preRaw;
    uint64 preDeadline;
    (preRaw, preDeadline) = lockOf(from);
    redeem@withrevert(e, from, amount);
    bool success = !lastReverted;
    uint256 raw;
    uint64 deadline;
    (raw, deadline) = lockOf(from);
    uint256 afterBalance = balanceOf(from);
    assert success => role && from != 0 && amount <= seen;
    assert deadline == preDeadline;
    assert raw == (success && preRaw > afterBalance ? afterBalance : preRaw);
    assert to_mathint(totalSupply()) == to_mathint(supply) - (success ? to_mathint(amount) : 0);
    assert burned == preBurned + (success ? to_mathint(amount) : 0);
    assert to_mathint(balanceOf(holder)) == to_mathint(preBalance) -
        (success && holder == from ? to_mathint(amount) : 0);
}

// SPEC 3.1/3.2/3.3 Carência: uma trava não volta a ficar ativa com o avanço
// do relógio. O invariante é avaliado no instante `e`; a transação ocorre em
// `t` com t <= e (relógio monótono, H5), e o pré-estado também satisfaz o
// invariante no instante da transação.
invariant activeRawLockPreserved(env e, address holder)
    rawLockFits(e, holder)
    {
        preserved transfer(address to, uint256 amount) with (env t) {
            require t.block.timestamp <= e.block.timestamp;
            requireInvariant activeRawLockPreserved(t, holder);
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(t.msg.sender);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved transferFrom(address from, address to, uint256 amount) with (env t) {
            require t.block.timestamp <= e.block.timestamp;
            requireInvariant activeRawLockPreserved(t, holder);
            requireInvariant supplyEqualsTrackedSum();
            requireInvariant balanceHookMatchesStorage(from);
            requireInvariant balanceHookMatchesStorage(to);
        }
        preserved issue(address to, uint256 amount) with (env t) {
            require t.block.timestamp <= e.block.timestamp;
            requireInvariant activeRawLockPreserved(t, holder);
            requireInvariant individualBalanceFitsSupply(to);
        }
        preserved redeem(address from, uint256 amount) with (env t) {
            require t.block.timestamp <= e.block.timestamp;
            requireInvariant activeRawLockPreserved(t, holder);
        }
    }

function rawLockFits(env e, address holder) returns bool {
    uint256 raw;
    uint64 until;
    (raw, until) = lockOf(holder);
    return until <= e.block.timestamp || raw <= balanceOf(holder);
}

// SPEC 3.1/3.2/3.3 Governança e concentração: redução sem confisco.
rule policyGovernance(env e, CompliantToken.Policy next, address holder) {
    require e.msg.value == 0;
    uint32 version = policyVersion();
    uint256 supply = totalSupply();
    uint256 seen = balanceOf(holder);
    bool role = hasRole(POLICY_ADMIN_ROLE(), e.msg.sender);
    setPolicy@withrevert(e, next);
    bool success = !lastReverted;
    assert success <=> role && next.allowedGroups != 0 && next.lockupSeconds <= 63072000;
    assert success => to_mathint(policyVersion()) == (to_mathint(version) + 1) % 4294967296;
    assert success => policy().maxBalance == next.maxBalance &&
        policy().allowedGroups == next.allowedGroups && policy().lockupSeconds == next.lockupSeconds;
    assert balanceOf(holder) == seen && totalSupply() == supply;
}

// SPEC 3.3 Governança: ambas as direções da pausa exigem o papel.
rule pauseGovernance(env e, bool target) {
    require e.msg.value == 0;
    bool role = hasRole(PAUSER_ROLE(), e.msg.sender);
    if (target) {
        pause@withrevert(e);
    } else {
        unpause@withrevert(e);
    }
    bool success = !lastReverted;
    assert success <=> role;
    assert success => paused() == target;
}

// SPEC 3.3/10.2 Conservação, autorização e escopo paramétrico: movimento positivo.
rule reachTransfer(env e, address to, uint256 amount) {
    require to != e.msg.sender && amount > 0;
    requireInvariant individualBalanceFitsSupply(to);
    uint256 preBalance = balanceOf(to);
    transfer@withrevert(e, to, amount);
    satisfy !lastReverted && balanceOf(to) > preBalance;
}

// SPEC 3.3/10.2 Autorização delegada: operador distinto, movimento positivo.
rule reachDelegatedTransfer(env e, address from, address to, uint256 amount) {
    require e.msg.sender != from && from != to && amount > 0;
    requireInvariant individualBalanceFitsSupply(to);
    uint256 preBalance = balanceOf(to);
    transferFrom@withrevert(e, from, to, amount);
    satisfy !lastReverted && balanceOf(to) > preBalance;
}

// SPEC 3.2/3.3/10.2 Emissão, trava ativa, prévia e conservação.
rule reachLockedIssue(env e, address to, uint256 amount) {
    require issueDependencyInScope();
    requireInvariant individualBalanceFitsSupply(to);
    requireInvariant wellFormedPolicy();
    requireInvariant supplyEqualsAllBalances();
    requireInvariant supplyEqualsTrackedSum();
    requireInvariant supplyEqualsNetIssuance();
    require policy().lockupSeconds > 0 && amount > 0;
    uint256 raw;
    uint64 deadline;
    (raw, deadline) = lockOf(to);
    require deadline > e.block.timestamp => raw <= balanceOf(to);
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue(e, to, amount);
    issue@withrevert(e, to, amount);
    bool success = !lastReverted;
    satisfy success && preview && lockedBalanceOf(e, to) > 0;
}

// SPEC 3.2/3.3/10.2 Saída de carteira revogada durante pausa.
rule reachRestrictedRedeem(env e, address from, uint256 amount) {
    require paused() && !registry.isVerified(e, from) && amount > 0;
    uint256 preBalance = balanceOf(from);
    redeem@withrevert(e, from, amount);
    satisfy !lastReverted && balanceOf(from) < preBalance;
}

// SPEC 3.2/3.3/10.2 Teto reduzido com saldo preservado e entrada bloqueada.
rule reachReducedCap(env admin, env sender, CompliantToken.Policy next, address to, uint256 amount) {
    require admin.block.timestamp == sender.block.timestamp;
    require sender.msg.sender != to && amount > 0;
    require next.maxBalance > 0 && next.maxBalance < balanceOf(to);
    setPolicy(admin, next);
    require !paused() && registry.isVerified(sender, sender.msg.sender) && registry.isVerified(sender, to);
    require groupAllowed(next.allowedGroups, registry.eligibilityGroupOf(sender.msg.sender)) &&
        groupAllowed(next.allowedGroups, registry.eligibilityGroupOf(to));
    require amount <= unlockedBalanceOf(sender, sender.msg.sender);
    transfer@withrevert(sender, to, amount);
    satisfy lastReverted && balanceOf(to) > next.maxBalance;
}

// SPEC 3.3/10.2 Governança: transições nos dois sentidos.
rule reachPauseAndResume(env e) {
    require !paused();
    pause(e);
    require paused();
    unpause@withrevert(e);
    satisfy !lastReverted && !paused();
}
invariant tokenRoleIdsDistinct()
    DEFAULT_ADMIN_ROLE() != POLICY_ADMIN_ROLE() && DEFAULT_ADMIN_ROLE() != PAUSER_ROLE() &&
    DEFAULT_ADMIN_ROLE() != ISSUER_ROLE() && DEFAULT_ADMIN_ROLE() != REDEEMER_ROLE() &&
    POLICY_ADMIN_ROLE() != PAUSER_ROLE() && POLICY_ADMIN_ROLE() != ISSUER_ROLE() &&
    POLICY_ADMIN_ROLE() != REDEEMER_ROLE() && PAUSER_ROLE() != ISSUER_ROLE() &&
    PAUSER_ROLE() != REDEEMER_ROLE() && ISSUER_ROLE() != REDEEMER_ROLE();

rule tokenGovernanceRoutes(method f, env e, calldataarg args) filtered { f -> !f.isView } {
    CompliantToken.Policy before = policy();
    uint32 version = policyVersion();
    bool wasPaused = paused();
    bool policyAdmin = hasRole(POLICY_ADMIN_ROLE(), e.msg.sender);
    bool pauser = hasRole(PAUSER_ROLE(), e.msg.sender);
    f@withrevert(e, args);
    bool success = !lastReverted;
    CompliantToken.Policy after = policy();
    assert before.maxBalance != after.maxBalance || before.allowedGroups != after.allowedGroups ||
        before.lockupSeconds != after.lockupSeconds || version != policyVersion() =>
        success && policyAdmin && f.selector == sig:setPolicy(CompliantToken.Policy).selector;
    assert wasPaused != paused() => success && pauser &&
        (f.selector == sig:pause().selector || f.selector == sig:unpause().selector);
}

rule approveWritesOnlyChosenAllowance(env e, address spender, uint256 amount, address owner, address operator) {
    uint256 before = allowance(owner, operator);
    bool result = approve@withrevert(e, spender, amount);
    bool success = !lastReverted;
    assert success <=> e.msg.value == 0 && e.msg.sender != 0 && spender != 0;
    assert success => result;
    assert allowance(owner, operator) ==
        (success && owner == e.msg.sender && operator == spender ? amount : before);
}

rule delegatedAllowanceDebit(env e, address from, address to, uint256 amount, address owner, address operator) {
    uint256 before = allowance(owner, operator);
    transferFrom@withrevert(e, from, to, amount);
    bool success = !lastReverted;
    assert to_mathint(allowance(owner, operator)) ==
        (success && owner == from && operator == e.msg.sender ? finiteDebit(before, to_mathint(amount)) : to_mathint(before));
}

// Consulta sem papel de emissor. A mesma transação é recusada pela execução.
rule reachIssuePreviewWithoutRole(env e, env issuer, address to, uint256 amount) {
    require issueDependencyInScope() && e.msg.value == 0 && issuer.msg.value == 0;
    require e.block.timestamp == issuer.block.timestamp;
    require !hasRole(ISSUER_ROLE(), e.msg.sender) && hasRole(ISSUER_ROLE(), issuer.msg.sender);
    bool ok;
    CompliantToken.Reason reason;
    (ok, reason) = canIssue(e, to, amount);
    storage initial = lastStorage;
    issue@withrevert(issuer, to, amount) at initial;
    bool allowed = !lastReverted;
    issue@withrevert(e, to, amount) at initial;
    assert lastReverted;
    satisfy allowed && ok && reason == CompliantToken.Reason.OK && lastReverted;
}

// Acima de uint64, o cast pode truncar o relógio. Testemunha a restrição atual.
rule reachTruncatedIssueDeadline(env e, address to, uint256 amount) {
    require issueDependencyInScope();
    require e.block.timestamp > 18446744073709551615 && policy().lockupSeconds > 0;
    issue@withrevert(e, to, amount);
    bool success = !lastReverted;
    uint256 raw;
    uint64 until;
    (raw, until) = lockOf(to);
    satisfy success && raw > 0 && until <= e.block.timestamp;
}

rule reachIsolatedPauseRole(env e) {
    require hasRole(PAUSER_ROLE(), e.msg.sender) && !hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender) &&
        !hasRole(ISSUER_ROLE(), e.msg.sender) && !hasRole(REDEEMER_ROLE(), e.msg.sender) &&
        !hasRole(POLICY_ADMIN_ROLE(), e.msg.sender) && !paused();
    pause@withrevert(e);
    satisfy !lastReverted && paused();
}

rule reachIsolatedPolicyRole(env e, CompliantToken.Policy next) {
    require e.msg.value == 0 && hasRole(POLICY_ADMIN_ROLE(), e.msg.sender) &&
        !hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender) && !hasRole(PAUSER_ROLE(), e.msg.sender) &&
        !hasRole(ISSUER_ROLE(), e.msg.sender) && !hasRole(REDEEMER_ROLE(), e.msg.sender);
    uint32 before = policyVersion();
    setPolicy@withrevert(e, next);
    satisfy !lastReverted && policyVersion() != before;
}
