import "AccessControl.spec";
import "CompliantToken.spec";

using ReserveOracle as oracle;

methods {
    function totalRedeemed() external returns (uint256) envfree;
    function minCoverageBps() external returns (uint256) envfree;
    function reserveOracle() external returns (address) envfree;
    function oracle.reserveOf(address) external returns (ReserveOracle.Record) envfree;
    function _.reserveOf(address) external => DISPATCHER(false);
}

definition effectiveReserve(uint256 reserve, uint256 mark, uint256 redeemed) returns mathint =
    redeemed < mark || to_mathint(reserve) + mark <= redeemed ?
        0 : to_mathint(reserve) + mark - redeemed;

definition issueDependencyInScope() returns bool =
    reserveOracle() == 0 || reserveOracle() == oracle;

// SPEC 3.1/3.3/5 Lastro: faixa do parÃ¢metro, independente do relÃ³gio.
invariant coverageParameterRange()
    minCoverageBps() >= 10000 && minCoverageBps() <= 30000;

// SPEC 3.1/3.3/5 ConservaÃ§Ã£o: contador concreto igual Ã s queimas acumuladas.
invariant redeemedEqualsBurned()
    to_mathint(totalRedeemed()) == burned
    { preserved { requireInvariant supplyEqualsTrackedSum(); } }

// SPEC 3.2/3.3/5 Lastro: inteiro matemÃ¡tico, incluindo reserva insuficiente
// e atestaÃ§Ã£o vencida. R*10000 >= k*(L+q) equivale a R >= ceil(k*(L+q)/10000).
rule issueUsesLiveCoverage(env e, address to, uint256 amount) {
    require reserveOracle() == oracle;
    requireInvariant coverageParameterRange();
    ReserveOracle.Record snapshot = oracle.reserveOf(currentContract);
    uint256 redeemed = totalRedeemed();
    uint256 previousSupply = totalSupply();
    uint256 k = minCoverageBps();
    mathint reserve = effectiveReserve(snapshot.reserve, snapshot.redeemedMark, redeemed);
    bool live = snapshot.sequence != 0 && snapshot.validUntil > e.block.timestamp;
    bool covered = reserve * 10000 >= to_mathint(k) * (to_mathint(previousSupply) + amount);
    issue@withrevert(e, to, amount);
    bool success = !lastReverted;
    assert success => live && covered;
    assert success => to_mathint(totalSupply()) == to_mathint(previousSupply) + amount;
    assert success => reserve >= (to_mathint(k) * totalSupply() + 9999) / 10000;
    assert !live || !covered => !success && totalSupply() == previousSupply;
}

// SPEC 3.2/5 Lastro: sem orÃ¡culo, abertura da emissÃ£o falha fechada.
rule unconfiguredBlocksIssue(env e, address to, uint256 amount) {
    require reserveOracle() == 0;
    issue@withrevert(e, to, amount);
    assert lastReverted;
}

// SPEC 3.2/5 Lastro: o resgate nÃ£o consulta o orÃ¡culo e nÃ£o depende da pausa.
// O contador cumulativo pode atingir o limite uint256.
rule redeemIndependentOfReserve(env e, address from, uint256 amount) {
    require e.msg.value == 0;
    requireInvariant supplyEqualsTrackedSum();
    uint256 redeemed = totalRedeemed();
    bool allowed = hasRole(REDEEMER_ROLE(), e.msg.sender) && from != 0 &&
        amount <= balanceOf(from) && to_mathint(redeemed) + amount <=
        115792089237316195423570985008687907853269984665640564039457584007913129639935;
    redeem@withrevert(e, from, amount);
    bool success = !lastReverted;
    assert success <=> allowed;
    assert to_mathint(totalRedeemed()) == to_mathint(redeemed) + (success ? to_mathint(amount) : 0);
}

// SPEC 3.2/5 Lastro: com k e fotografia fixos, resgatar não aumenta o
// déficit absoluto em pontos-base vezes centavos.
rule redeemCannotWorsenDeficit(env e, address from, uint256 amount) {
    require reserveOracle() == oracle;
    requireInvariant coverageParameterRange();
    requireInvariant supplyEqualsTrackedSum();
    ReserveOracle.Record r = oracle.reserveOf(currentContract);
    uint256 k = minCoverageBps();
    mathint preGap = to_mathint(k) * totalSupply() -
        10000 * effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed());
    redeem@withrevert(e, from, amount);
    mathint postGap = to_mathint(k) * totalSupply() -
        10000 * effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed());
    assert postGap <= preGap;
}

// SPEC 3.3/5 GovernanÃ§a: limites de k e papel ao configurar o orÃ¡culo.
rule reserveGovernance(env e, uint256 bps, address nextOracle) {
    require e.msg.value == 0;
    bool policyAdmin = hasRole(POLICY_ADMIN_ROLE(), e.msg.sender);
    bool root = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    uint256 previousK = minCoverageBps();
    setMinCoverage@withrevert(e, bps);
    bool changedK = !lastReverted;
    assert changedK <=> policyAdmin && bps >= 10000 && bps <= 30000;
    assert minCoverageBps() == (changedK ? bps : previousK);
    address previousOracle = reserveOracle();
    setReserveOracle@withrevert(e, nextOracle);
    bool configured = !lastReverted;
    assert configured => root && nextOracle != 0;
    assert reserveOracle() == (configured ? nextOracle : previousOracle);
}

// SPEC 3.3/5/10.2 Lastro: testemunha de emissÃ£o com reserva exatamente no limite.
rule reachCoveredIssue(env e, address to, uint256 amount) {
    require reserveOracle() == oracle && amount > 0;
    requireInvariant coverageParameterRange();
    ReserveOracle.Record r = oracle.reserveOf(currentContract);
    mathint effective = effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed());
    mathint required = (to_mathint(minCoverageBps()) * (to_mathint(totalSupply()) + amount) + 9999) / 10000;
    require r.sequence > 0 && r.validUntil > e.block.timestamp && effective == required;
    issue@withrevert(e, to, amount);
    satisfy !lastReverted;
}

// SPEC 3.2/5/10.2 Lastro: antes do vencimento a prÃ©via Ã© OK, no limite falha.
rule reachExpiryBoundary(env beforeExpiry, env atExpiry, address to, uint256 amount) {
    require reserveOracle() == oracle && amount > 0;
    require beforeExpiry.msg.sender == atExpiry.msg.sender;
    require hasRole(ISSUER_ROLE(), atExpiry.msg.sender);
    ReserveOracle.Record r = oracle.reserveOf(currentContract);
    require beforeExpiry.block.timestamp < r.validUntil && atExpiry.block.timestamp == r.validUntil;
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue(beforeExpiry, to, amount);
    require preview;
    issue@withrevert(atExpiry, to, amount);
    satisfy lastReverted;
}

// SPEC 3.2/5/10.2 Lastro: dÃ©ficit vigente permite saÃ­da positiva.
rule reachRedeemDuringDeficit(env e, address from, uint256 amount) {
    require reserveOracle() == oracle && amount > 0;
    requireInvariant coverageParameterRange();
    requireInvariant redeemedEqualsBurned();
    ReserveOracle.Record r = oracle.reserveOf(currentContract);
    require r.sequence > 0 && r.validUntil > e.block.timestamp;
    require effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed()) * 10000 <
        to_mathint(minCoverageBps()) * totalSupply();
    uint256 previous = totalRedeemed();
    redeem@withrevert(e, from, amount);
    bool success = !lastReverted;
    satisfy success && totalRedeemed() > previous;
}

// SPEC 3.2/5/10.2: a emissão que passaria nas guardas comuns falha por cobertura.
rule reachDeficitBlocksIssue(env e, address to, uint256 amount) {
    require reserveOracle() == oracle && amount > 0 && hasRole(ISSUER_ROLE(), e.msg.sender);
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue(e, to, amount);
    require !preview && reason == CompliantToken.Reason.INSUFFICIENT_COVERAGE;
    issue@withrevert(e, to, amount);
    satisfy lastReverted;
}

// SPEC 3.2/5/10.2 Lastro: prÃ©via com motivo especÃ­fico para faltar orÃ¡culo.
rule reachUnconfiguredIssue(env e, address to, uint256 amount) {
    require reserveOracle() == 0 && amount > 0 && hasRole(ISSUER_ROLE(), e.msg.sender);
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue(e, to, amount);
    require !preview && reason == CompliantToken.Reason.RESERVE_NOT_CONFIGURED;
    issue@withrevert(e, to, amount);
    satisfy lastReverted;
}

// SPEC 3.3/5/10.2 GovernanÃ§a: configuraÃ§Ã£o concreta e aumento de k.
rule reachReserveGovernance(env e) {
    require reserveOracle() == 0 && minCoverageBps() == 10000;
    setReserveOracle(e, oracle);
    setMinCoverage@withrevert(e, 20000);
    bool success = !lastReverted;
    satisfy success && reserveOracle() == oracle && minCoverageBps() == 20000;
}
