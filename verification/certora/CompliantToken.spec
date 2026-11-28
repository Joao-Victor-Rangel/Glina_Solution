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
    function canTransfer(address,address,uint256) external returns (bool,CompliantToken.Reason);
    function canTransferFrom(address,address,address,uint256) external returns (bool,CompliantToken.Reason);
    function canIssue(address,uint256) external returns (bool,CompliantToken.Reason);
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
ghost mapping(address => uint256) balanceBook {
    init_state axiom forall address wallet. balanceBook[wallet] == 0;
}

hook Sload uint256 actual _balances[KEY address wallet] {
    require actual == balanceBook[wallet];
}

hook Sstore _balances[KEY address wallet] uint256 next (uint256 prior) {
    sumBalances = sumBalances + to_mathint(next) - to_mathint(prior);
    balanceBook[wallet] = next;
}

hook Sstore _totalSupply uint256 next (uint256 prior) {
    minted = minted + (next > prior ? to_mathint(next) - to_mathint(prior) : 0);
    burned = burned + (prior > next ? to_mathint(prior) - to_mathint(next) : 0);
}

// SPEC 3.1/3.3 ConservaÃ§Ã£o.
invariant supplyEqualsAllBalances()
    to_mathint(totalSupply()) == sumBalances
    { preserved { requireInvariant supplyEqualsTrackedSum(); } }

// SPEC 3.1/3.3 Conservação: a soma não negativa também permite limitar
// a soma das contas distintas nas regras sobre deltas e aritmética ERC-20.
invariant supplyEqualsTrackedSum()
    to_mathint(totalSupply()) == (usum address wallet. balanceBook[wallet]);

// SPEC 3.1/3.3 ConservaÃ§Ã£o: onlyMovementRoutes, issueChecks e adminRedeem
// vinculam os contadores de escritas SSTORE aos valores das operaÃ§Ãµes da API.
invariant supplyEqualsNetIssuance()
    to_mathint(totalSupply()) == minted - burned;

// SPEC 3.1/3.3 ConservaÃ§Ã£o: consequÃªncia local Ãºtil no passo indutivo.
invariant individualBalanceFitsSupply(address holder)
    balanceOf(holder) <= totalSupply()
    { preserved { requireInvariant supplyEqualsTrackedSum(); } }

// SPEC 3.1/3.3 GovernanÃ§a.
invariant wellFormedPolicy()
    policy().allowedGroups != 0 && policy().lockupSeconds <= 63072000;

// SPEC 3.1/3.2/3.3 CarÃªncia: trava efetiva. O prazo vencido Ã© tratado Ã  parte.
invariant effectiveLockFitsBalance(env e, address holder)
    lockedBalanceOf(e, holder) <= balanceOf(holder);

definition groupAllowed(uint256 mask, uint8 group) returns bool =
    ((mask >> group) & 1) == 1;

definition entryBounded(uint256 cap, uint256 balanceBefore, uint256 balanceAfter) returns bool =
    balanceAfter > balanceBefore => cap == 0 || balanceAfter <= cap;

definition issueDeadlineFits(uint256 time, uint64 duration) returns bool =
    duration == 0 || (to_mathint(time) % 18446744073709551616) + duration <= 18446744073709551615;

// SPEC 3.3/3.4/4.1 AutorizaÃ§Ã£o, conservaÃ§Ã£o: universo de seletores do contrato
// primÃ¡rio. As quatro regras tipadas abaixo definem exatamente os efeitos em
// todas as contas e as guardas para cada um dos quatro caminhos permitidos.
rule onlyMovementRoutes(method f, env e, calldataarg args, address holder) {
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

// SPEC 3.2/3.3/4.2 ConservaÃ§Ã£o, autorizaÃ§Ã£o, jurisdiÃ§Ã£o, carÃªncia e concentraÃ§Ã£o.
rule transferChecks(env e, address to, uint256 amount, address holder) {
    address sender = e.msg.sender;
    requireInvariant supplyEqualsTrackedSum();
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
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canTransfer(e, sender, to, amount);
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
}

// SPEC 3.2/3.3/4.2: mesmas guardas para o operador delegado e allowance.
rule delegatedChecks(env e, address from, address to, uint256 amount, address holder) {
    requireInvariant supplyEqualsTrackedSum();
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
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canTransferFrom(e, e.msg.sender, from, to, amount);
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
}

// SPEC 3.2/3.3/4.1 AutorizaÃ§Ã£o, jurisdiÃ§Ã£o, carÃªncia, concentraÃ§Ã£o e conservaÃ§Ã£o.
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
    assert success && p.lockupSeconds == 0 => postLock == preLock && postUntil == preUntil;
}

// SPEC 3.2/3.3/4.2: consulta de emissÃ£o e execuÃ§Ã£o no mesmo bloco.
rule issuePreviewEquivalence(env e, address to, uint256 amount) {
    require issueDependencyInScope();
    requireInvariant individualBalanceFitsSupply(to);
    uint256 raw;
    uint64 deadline;
    (raw, deadline) = lockOf(to);
    require deadline > e.block.timestamp => raw <= balanceOf(to);
    bool fits = issueDeadlineFits(e.block.timestamp, policy().lockupSeconds);
    bool issuer = hasRole(ISSUER_ROLE(), e.msg.sender);
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue@withrevert(e, to, amount);
    bool readable = !lastReverted;
    issue@withrevert(e, to, amount);
    assert readable && preview && issuer && fits => !lastReverted;
    assert !readable || !preview || !issuer || !fits => lastReverted;
}

// SPEC 3.2/3.3/5: resgate Ã© a saÃ­da administrativa, inclusive em restriÃ§Ã£o.
rule adminRedeem(env e, address from, uint256 amount, address holder) {
    uint256 supply = totalSupply();
    uint256 seen = balanceOf(from);
    uint256 preBalance = balanceOf(holder);
    mathint preBurned = burned;
    bool role = hasRole(REDEEMER_ROLE(), e.msg.sender);
    redeem@withrevert(e, from, amount);
    bool success = !lastReverted;
    uint256 raw;
    uint64 deadline;
    (raw, deadline) = lockOf(from);
    assert success => role && from != 0 && amount <= seen && raw <= balanceOf(from);
    assert to_mathint(totalSupply()) == to_mathint(supply) - (success ? to_mathint(amount) : 0);
    assert burned == preBurned + (success ? to_mathint(amount) : 0);
    assert to_mathint(balanceOf(holder)) == to_mathint(preBalance) -
        (success && holder == from ? to_mathint(amount) : 0);
}

// SPEC 3.1/3.2/3.3 CarÃªncia: uma trava nÃ£o volta a ficar ativa com o avanÃ§o
// do relÃ³gio. O passo compara o mesmo timestamp em ambos os estados.
rule activeRawLockPreserved(method f, env e, calldataarg args, address holder) {
    requireInvariant supplyEqualsTrackedSum();
    uint256 preLock;
    uint64 preUntil;
    (preLock, preUntil) = lockOf(holder);
    require preUntil > e.block.timestamp => preLock <= balanceOf(holder);
    f@withrevert(e, args);
    uint256 postLock;
    uint64 postUntil;
    (postLock, postUntil) = lockOf(holder);
    assert postUntil > e.block.timestamp => postLock <= balanceOf(holder);
}

// SPEC 3.1/3.2/3.3 GovernanÃ§a e concentraÃ§Ã£o: reduÃ§Ã£o sem confisco.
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

// SPEC 3.3 GovernanÃ§a: ambas as direÃ§Ãµes da pausa exigem o papel.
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

// SPEC 3.3/10.2 ConservaÃ§Ã£o, autorizaÃ§Ã£o e escopo paramÃ©trico: movimento positivo.
rule reachTransfer(env e, address to, uint256 amount) {
    require to != e.msg.sender && amount > 0;
    requireInvariant individualBalanceFitsSupply(to);
    uint256 preBalance = balanceOf(to);
    transfer@withrevert(e, to, amount);
    satisfy !lastReverted && balanceOf(to) > preBalance;
}

// SPEC 3.3/10.2 AutorizaÃ§Ã£o delegada: operador distinto, movimento positivo.
rule reachDelegatedTransfer(env e, address from, address to, uint256 amount) {
    require e.msg.sender != from && from != to && amount > 0;
    requireInvariant individualBalanceFitsSupply(to);
    uint256 preBalance = balanceOf(to);
    transferFrom@withrevert(e, from, to, amount);
    satisfy !lastReverted && balanceOf(to) > preBalance;
}

// SPEC 3.2/3.3/10.2 EmissÃ£o, trava ativa, prÃ©via e conservaÃ§Ã£o.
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

// SPEC 3.2/3.3/10.2 SaÃ­da de carteira revogada durante pausa.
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

// SPEC 3.3/10.2 GovernanÃ§a: transiÃ§Ãµes nos dois sentidos.
rule reachPauseAndResume(env e) {
    require !paused();
    pause(e);
    require paused();
    unpause@withrevert(e);
    satisfy !lastReverted && !paused();
}
