// Instanciado junto com TokenizedCurrency em uma execução própria. Não executado.
using ReserveOracle as oracle;

methods {
    function totalSupply() external returns (uint256) envfree;
    function totalRedeemed() external returns (uint256) envfree;
    function minCoverageBps() external returns (uint256) envfree;
    function reserveOracle() external returns (address) envfree;
    function POLICY_ADMIN_ROLE() external returns (bytes32) envfree;
    function DEFAULT_ADMIN_ROLE() external returns (bytes32) envfree;
    function ISSUER_ROLE() external returns (bytes32) envfree;
    function hasRole(bytes32,address) external returns (bool) envfree;
    function canIssue(address,uint256) external returns (bool,CompliantToken.Reason);
    function oracle.reserveOf(address) external returns (ReserveOracle.Record) envfree;
}

invariant coverageParameterRange()
    minCoverageBps() >= 10000 && minCoverageBps() <= 30000;

rule issueUsesLiveCoverage(env e, address to, uint256 amount) {
    // Escopo: token conectado ao oráculo concreto no scene.
    require reserveOracle() == oracle;
    require to_mathint(e.block.timestamp) + 63072000 <= 18446744073709551615;
    ReserveOracle.Record snapshot = oracle.reserveOf(currentContract);
    uint256 redeemed = totalRedeemed();
    uint256 previousSupply = totalSupply();
    uint256 k = minCoverageBps();
    mathint remaining = to_mathint(snapshot.reserve) - (to_mathint(redeemed) - snapshot.redeemedMark);
    mathint effective = redeemed < snapshot.redeemedMark || remaining < 0 ? 0 : remaining;
    bool role = hasRole(ISSUER_ROLE(), e.msg.sender);
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue(e, to, amount);
    issue@withrevert(e, to, amount);
    bool success = !lastReverted;
    assert success == (role && preview);
    assert success => snapshot.sequence > 0 && snapshot.validUntil > e.block.timestamp &&
        to_mathint(totalSupply()) == to_mathint(previousSupply) + amount &&
        effective * 10000 >= to_mathint(k) * totalSupply();
    satisfy success && amount > 0;
}

rule redeemCounter(env e, address wallet, uint256 amount) {
    uint256 old = totalRedeemed();
    redeem@withrevert(e, wallet, amount);
    bool success = !lastReverted;
    assert success => to_mathint(totalRedeemed()) == to_mathint(old) + amount;
}

rule reserveGovernance(env e, uint256 bps, address next) {
    bool policyAdmin = hasRole(POLICY_ADMIN_ROLE(), e.msg.sender);
    bool admin = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    setMinCoverage@withrevert(e, bps);
    bool changedK = !lastReverted;
    assert changedK => policyAdmin && bps >= 10000 && bps <= 30000;
    setReserveOracle@withrevert(e, next);
    bool changedOracle = !lastReverted;
    assert changedOracle => admin && reserveOracle() == next;
}
