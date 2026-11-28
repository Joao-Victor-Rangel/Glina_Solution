// Compartilhado por RestrictedShare e TokenizedCurrency. Não executado.
using IdentityRegistry as registry;

methods {
    function totalSupply() external returns (uint256) envfree;
    function balanceOf(address) external returns (uint256) envfree;
    function allowance(address,address) external returns (uint256) envfree;
    function policyVersion() external returns (uint32) envfree;
    function policy() external returns (CompliantToken.Policy) envfree;
    function paused() external returns (bool) envfree;
    function lockOf(address) external returns (uint256,uint64) envfree;
    function unlockedBalanceOf(address) external returns (uint256);
    function POLICY_ADMIN_ROLE() external returns (bytes32) envfree;
    function PAUSER_ROLE() external returns (bytes32) envfree;
    function ISSUER_ROLE() external returns (bytes32) envfree;
    function REDEEMER_ROLE() external returns (bytes32) envfree;
    function hasRole(bytes32,address) external returns (bool) envfree;
    function registry.isVerified(address) external returns (bool);
    function registry.eligibilityGroupOf(address) external returns (uint8) envfree;
    function canTransfer(address,address,uint256) external returns (bool,CompliantToken.Reason);
    function canTransferFrom(address,address,address,uint256) external returns (bool,CompliantToken.Reason);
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

hook Sstore _balances[KEY address wallet] uint256 next (uint256 prior) {
    sumBalances = sumBalances + to_mathint(next) - to_mathint(prior);
}

hook Sstore _totalSupply uint256 next (uint256 prior) {
    minted = minted + (next > prior ? to_mathint(next) - to_mathint(prior) : 0);
    burned = burned + (prior > next ? to_mathint(prior) - to_mathint(next) : 0);
}

invariant supplyEqualsAllBalances()
    to_mathint(totalSupply()) == sumBalances;

invariant supplyEqualsNetSupplyWrites()
    to_mathint(totalSupply()) == minted - burned;

invariant wellFormedPolicy()
    policy().allowedGroups != 0 && policy().lockupSeconds <= 63072000;

definition groupAllowed(uint256 mask, uint8 group) returns bool =
    ((mask >> group) & 1) == 1;

rule transferChecks(env e, address to, uint256 amount) {
    address sender = e.msg.sender;
    uint256 supply = totalSupply();
    uint256 before = balanceOf(to);
    uint256 unlocked = unlockedBalanceOf(e, sender);
    CompliantToken.Policy p = policy();
    bool live = !paused();
    bool senderOK = registry.isVerified(e, sender) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(sender));
    bool destOK = registry.isVerified(e, to) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(to));
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canTransfer(e, sender, to, amount);
    transfer@withrevert(e, to, amount);
    bool success = !lastReverted;
    assert success == preview;
    assert success => live && senderOK && destOK && amount <= unlocked;
    assert success => totalSupply() == supply;
    assert success && amount > 0 && to != sender =>
        to_mathint(balanceOf(to)) == to_mathint(before) + amount &&
        (p.maxBalance == 0 || balanceOf(to) <= p.maxBalance);
    satisfy success && sender != to && amount > 0;
}

rule delegatedChecks(env e, address from, address to, uint256 amount) {
    uint256 supply = totalSupply();
    uint256 before = balanceOf(to);
    uint256 unlocked = unlockedBalanceOf(e, from);
    uint256 approved = allowance(from, e.msg.sender);
    CompliantToken.Policy p = policy();
    bool live = !paused();
    bool sourceOK = registry.isVerified(e, from) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(from));
    bool destOK = registry.isVerified(e, to) &&
        groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(to));
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canTransferFrom(e, e.msg.sender, from, to, amount);
    transferFrom@withrevert(e, from, to, amount);
    bool success = !lastReverted;
    assert success == preview;
    assert success => live && sourceOK && destOK && amount <= unlocked && amount <= approved;
    assert success => totalSupply() == supply;
    assert success && amount > 0 && to != from =>
        to_mathint(balanceOf(to)) == to_mathint(before) + amount &&
        (p.maxBalance == 0 || balanceOf(to) <= p.maxBalance);
    satisfy success && from != to && amount > 0;
}

rule issueChecks(env e, address to, uint256 amount) {
    uint256 supply = totalSupply();
    uint256 seen = balanceOf(to);
    mathint grossMint = minted;
    CompliantToken.Policy p = policy();
    bool allowed = hasRole(ISSUER_ROLE(), e.msg.sender) && !paused() &&
        registry.isVerified(e, to) && groupAllowed(p.allowedGroups, registry.eligibilityGroupOf(to));
    uint256 previousLock;
    uint64 previousUntil;
    (previousLock, previousUntil) = lockOf(to);
    issue@withrevert(e, to, amount);
    bool success = !lastReverted;
    assert success => allowed && amount > 0;
    assert success => to_mathint(totalSupply()) == to_mathint(supply) + amount &&
        to_mathint(balanceOf(to)) == to_mathint(seen) + amount &&
        minted == grossMint + amount && (p.maxBalance == 0 || balanceOf(to) <= p.maxBalance);
    uint256 lockAmount;
    uint64 until;
    (lockAmount, until) = lockOf(to);
    assert success && p.lockupSeconds > 0 =>
        to_mathint(lockAmount) == to_mathint(amount) +
            (previousUntil > e.block.timestamp ? to_mathint(previousLock) : 0) &&
        until >= previousUntil && to_mathint(until) >= to_mathint(e.block.timestamp) + p.lockupSeconds;
    satisfy success;
}

rule adminRedeem(env e, address from, uint256 amount) {
    uint256 supply = totalSupply();
    uint256 seen = balanceOf(from);
    mathint grossBurn = burned;
    bool role = hasRole(REDEEMER_ROLE(), e.msg.sender);
    bool wasPaused = paused();
    bool wasVerified = registry.isVerified(e, from);
    redeem@withrevert(e, from, amount);
    bool success = !lastReverted;
    assert success => role && amount <= seen &&
        to_mathint(totalSupply()) == to_mathint(supply) - amount &&
        to_mathint(balanceOf(from)) == to_mathint(seen) - amount && burned == grossBurn + amount;
    uint256 raw;
    uint64 deadline;
    (raw, deadline) = lockOf(from);
    assert success => raw <= balanceOf(from);
    satisfy success && wasPaused && !wasVerified && amount > 0;
}

rule activeRawLockPreserved(method f, env e, calldataarg args, address holder) {
    uint256 oldRaw;
    uint64 oldUntil;
    (oldRaw, oldUntil) = lockOf(holder);
    require oldUntil > e.block.timestamp => oldRaw <= balanceOf(holder);
    f(e, args);
    uint256 raw;
    uint64 until;
    (raw, until) = lockOf(holder);
    assert until > e.block.timestamp => raw <= balanceOf(holder);
}

rule policyGovernance(env e, CompliantToken.Policy next, address holder) {
    uint32 version = policyVersion();
    uint256 supply = totalSupply();
    uint256 seen = balanceOf(holder);
    bool role = hasRole(POLICY_ADMIN_ROLE(), e.msg.sender);
    setPolicy@withrevert(e, next);
    bool success = !lastReverted;
    assert success => role && next.allowedGroups != 0 && next.lockupSeconds <= 63072000;
    assert success => to_mathint(policyVersion()) == (to_mathint(version) + 1) % 4294967296;
    assert success => balanceOf(holder) == seen && totalSupply() == supply;
    satisfy success && next.maxBalance != 0 && seen > next.maxBalance;
}

rule pauseGovernance(env e, bool target) {
    bool role = hasRole(PAUSER_ROLE(), e.msg.sender);
    if (target) {
        pause@withrevert(e);
    } else {
        unpause@withrevert(e);
    }
    bool success = !lastReverted;
    assert success => role && paused() == target;
}
