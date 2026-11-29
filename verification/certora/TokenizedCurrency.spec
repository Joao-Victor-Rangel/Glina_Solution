import "AccessControl.spec";
import "CompliantToken.spec";

using ReserveOracle as oracle;
using RotatedReserveOracle as rotated;
using RevertingReserveOracle as broken;
using CodeReference as codeReference;

methods {
    function totalRedeemed() external returns (uint256) envfree;
    function minCoverageBps() external returns (uint256) envfree;
    function reserveOracle() external returns (address) envfree;
    function oracle.reserveOf(address) external returns (ReserveOracle.Record) envfree;
    function rotated.reserveOf(address) external returns (ReserveOracle.Record) envfree;
    function codeReference.hasCode(address) external returns (bool) envfree;
    function reserveStatus() external returns (TokenizedCurrency.ReserveStatus);
    function _.reserveOf(address) external => DISPATCHER(false);
}

definition effectiveReserve(uint256 reserve, uint256 mark, uint256 redeemed) returns mathint =
    redeemed < mark || to_mathint(reserve) + mark <= redeemed ?
        0 : to_mathint(reserve) + mark - redeemed;

definition issueDependencyInScope() returns bool =
    reserveOracle() == 0 || reserveOracle() == oracle || reserveOracle() == rotated;

function selectedSnapshot() returns ReserveOracle.Record {
    if (reserveOracle() == rotated) { return rotated.reserveOf(currentContract); }
    return oracle.reserveOf(currentContract);
}

function expectedIssueExtension(env e, uint256 amount) returns CompliantToken.Reason {
    if (reserveOracle() == 0) { return CompliantToken.Reason.RESERVE_NOT_CONFIGURED; }
    ReserveOracle.Record r = selectedSnapshot();
    if (r.sequence == 0 || r.validUntil <= e.block.timestamp) {
        return CompliantToken.Reason.RESERVE_STALE;
    }
    mathint available = effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed());
    if (available * 10000 < to_mathint(minCoverageBps()) * (to_mathint(totalSupply()) + amount)) {
        return CompliantToken.Reason.INSUFFICIENT_COVERAGE;
    }
    return CompliantToken.Reason.OK;
}

// SPEC 3.1/3.3/5 Lastro: faixa do parâmetro, independente do relógio.
invariant coverageParameterRange()
    minCoverageBps() >= 10000 && minCoverageBps() <= 30000;

// SPEC 3.1/3.3/5 Conservação: contador concreto igual às queimas acumuladas.
invariant redeemedEqualsBurned()
    to_mathint(totalRedeemed()) == burned
    {
        preserved redeem(address from, uint256 amount) with (env e) {
            requireInvariant individualBalanceFitsSupply(from);
        }
    }

// SPEC 3.2/3.3/5 Lastro: inteiro matemático, incluindo reserva insuficiente
// e atestação vencida. R*10000 >= k*(L+q) equivale a R >= ceil(k*(L+q)/10000).
rule issueUsesLiveCoverage(env e, address to, uint256 amount) {
    require reserveOracle() == oracle || reserveOracle() == rotated;
    require e.msg.value == 0;
    requireInvariant coverageParameterRange();
    requireInvariant individualBalanceFitsSupply(to);
    requireInvariant activeRawLockPreserved(e, to);
    ReserveOracle.Record snapshot = selectedSnapshot();
    bool otherwiseAllowed = commonReason(e, 0, to, amount) == CompliantToken.Reason.OK &&
        hasRole(ISSUER_ROLE(), e.msg.sender) && issueDeadlineFits(e.block.timestamp, policy().lockupSeconds);
    uint256 redeemed = totalRedeemed();
    uint256 previousSupply = totalSupply();
    uint256 k = minCoverageBps();
    mathint reserve = effectiveReserve(snapshot.reserve, snapshot.redeemedMark, redeemed);
    bool live = snapshot.sequence != 0 && snapshot.validUntil > e.block.timestamp;
    bool covered = reserve * 10000 >= to_mathint(k) * (to_mathint(previousSupply) + amount);
    issue@withrevert(e, to, amount);
    bool success = !lastReverted;
    assert success <=> otherwiseAllowed && live && covered;
    assert success => to_mathint(totalSupply()) == to_mathint(previousSupply) + amount;
    assert success => reserve >= (to_mathint(k) * totalSupply() + 9999) / 10000;
    assert !live || !covered => !success && totalSupply() == previousSupply;
}

// SPEC 3.2/5 Lastro: sem oráculo, abertura da emissão falha fechada.
rule unconfiguredBlocksIssue(env e, address to, uint256 amount) {
    require reserveOracle() == 0;
    issue@withrevert(e, to, amount);
    assert lastReverted;
}

// SPEC 3.2/5 Lastro: o resgate não consulta o oráculo e não depende da pausa.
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
    requireInvariant individualBalanceFitsSupply(from);
    ReserveOracle.Record r = oracle.reserveOf(currentContract);
    uint256 k = minCoverageBps();
    mathint preGap = to_mathint(k) * totalSupply() -
        10000 * effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed());
    redeem@withrevert(e, from, amount);
    mathint postGap = to_mathint(k) * totalSupply() -
        10000 * effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed());
    assert postGap <= preGap;
}

// SPEC 3.3/5 Governança: limites de k e papel ao configurar o oráculo.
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
    bool hasCode = codeReference.hasCode(nextOracle);
    setReserveOracle@withrevert(e, nextOracle);
    bool configured = !lastReverted;
    assert configured <=> root && nextOracle != 0 && hasCode;
    assert reserveOracle() == (configured ? nextOracle : previousOracle);
}

// SPEC 3.3/5/10.2 Lastro: testemunha de emissão com reserva exatamente no limite.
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

// SPEC 3.2/5/10.2 Lastro: antes do vencimento a prévia é OK, no limite falha.
rule reachExpiryBoundary(env beforeExpiry, env atExpiry, address to, uint256 amount) {
    require reserveOracle() == oracle && amount > 0;
    require beforeExpiry.msg.sender == atExpiry.msg.sender;
    require beforeExpiry.msg.value == 0 && atExpiry.msg.value == 0;
    require commonReason(beforeExpiry, 0, to, amount) == CompliantToken.Reason.OK &&
        commonReason(atExpiry, 0, to, amount) == CompliantToken.Reason.OK;
    require issueDeadlineFits(beforeExpiry.block.timestamp, policy().lockupSeconds) &&
        issueDeadlineFits(atExpiry.block.timestamp, policy().lockupSeconds);
    require hasRole(ISSUER_ROLE(), atExpiry.msg.sender);
    ReserveOracle.Record r = oracle.reserveOf(currentContract);
    require beforeExpiry.block.timestamp < r.validUntil && atExpiry.block.timestamp == r.validUntil;
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue(beforeExpiry, to, amount);
    require preview;
    storage initial = lastStorage;
    issue@withrevert(beforeExpiry, to, amount) at initial;
    bool control = !lastReverted;
    issue@withrevert(atExpiry, to, amount) at initial;
    assert control => lastReverted;
    satisfy control && lastReverted;
}

// SPEC 3.2/5/10.2 Lastro: déficit vigente permite saída positiva.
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

// SPEC 3.2/5/10.2 Lastro: prévia com motivo específico para faltar oráculo.
rule reachUnconfiguredIssue(env e, address to, uint256 amount) {
    require reserveOracle() == 0 && amount > 0 && hasRole(ISSUER_ROLE(), e.msg.sender);
    bool preview;
    CompliantToken.Reason reason;
    (preview, reason) = canIssue(e, to, amount);
    require !preview && reason == CompliantToken.Reason.RESERVE_NOT_CONFIGURED;
    issue@withrevert(e, to, amount);
    satisfy lastReverted;
}

// SPEC 3.3/5/10.2 Governança: configuração concreta e aumento de k.
rule reachReserveGovernance(env e) {
    require reserveOracle() == 0 && minCoverageBps() == 10000;
    setReserveOracle(e, oracle);
    setMinCoverage@withrevert(e, 20000);
    bool success = !lastReverted;
    satisfy success && reserveOracle() == oracle && minCoverageBps() == 20000;
}


rule reserveGovernanceRoutes(method f, env e, calldataarg args) filtered { f -> !f.isView } {
    address previousOracle = reserveOracle();
    uint256 previousK = minCoverageBps();
    bool root = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    bool policyAdmin = hasRole(POLICY_ADMIN_ROLE(), e.msg.sender);
    f@withrevert(e, args);
    bool success = !lastReverted;
    assert reserveOracle() != previousOracle =>
        success && root && f.selector == sig:setReserveOracle(address).selector;
    assert minCoverageBps() != previousK =>
        success && policyAdmin && f.selector == sig:setMinCoverage(uint256).selector;
}

rule reserveStatusMatchesSnapshot(env e) {
    require issueDependencyInScope() && e.msg.value == 0;
    requireInvariant coverageParameterRange();
    TokenizedCurrency.ReserveStatus s = reserveStatus(e);
    assert s.supply == totalSupply() && s.minCoverageBps == minCoverageBps();
    assert s.configured == (reserveOracle() != 0);
    if (reserveOracle() == 0) {
        assert !s.valid && !s.covered && s.sequence == 0 && s.validUntil == 0 &&
            s.effectiveReserve == 0 && s.required == 0 && s.maxIssuable == 0;
    } else {
        ReserveOracle.Record r = selectedSnapshot();
        mathint available = effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed());
        mathint required = (to_mathint(s.minCoverageBps) * s.supply + 9999) / 10000;
        mathint ceiling = available * 10000 / s.minCoverageBps;
        bool live = r.sequence != 0 && r.validUntil > e.block.timestamp;
        assert s.sequence == r.sequence && s.validUntil == r.validUntil && s.valid == live;
        assert s.effectiveReserve == available && s.covered == (live && available >= required);
        assert to_mathint(s.required) == (required > maxTokenUint() ? maxTokenUint() : required);
        assert to_mathint(s.maxIssuable) == (live && ceiling > s.supply ? ceiling - s.supply : 0);
    }
}

rule reachCoverageRoundingBoundary(env e, address to, uint256 amount, uint8 outcome) {
    require reserveOracle() == oracle || reserveOracle() == rotated;
    require e.msg.value == 0 && hasRole(ISSUER_ROLE(), e.msg.sender);
    require commonReason(e, 0, to, amount) == CompliantToken.Reason.OK;
    require issueDeadlineFits(e.block.timestamp, policy().lockupSeconds);
    requireInvariant coverageParameterRange();
    requireInvariant activeRawLockPreserved(e, to);
    ReserveOracle.Record snapshot = selectedSnapshot();
    require snapshot.sequence != 0 && snapshot.validUntil > e.block.timestamp;
    mathint available = effectiveReserve(snapshot.reserve, snapshot.redeemedMark, totalRedeemed());
    mathint product = to_mathint(minCoverageBps()) * (to_mathint(totalSupply()) + amount);
    require product % 10000 != 0;
    mathint required = (product + 9999) / 10000;
    issue@withrevert(e, to, amount);
    bool success = !lastReverted;
    satisfy outcome == 0 && required == available && success;
    satisfy outcome == 1 && required == available + 1 && !success;
    satisfy outcome == 2 && required > maxTokenUint() && !success;
}

rule rotationDiscardsPreviousSnapshot(env admin, env issuer, address to, uint256 amount) {
    require reserveOracle() == oracle && admin.msg.value == 0 && issuer.msg.value == 0;
    require rotated.reserveOf(currentContract).sequence == 0;
    storage initial = lastStorage;
    issue@withrevert(issuer, to, amount) at initial;
    bool oldCovered = !lastReverted;
    setReserveOracle(admin, rotated) at initial;
    assert reserveOracle() == rotated;
    bool ok;
    CompliantToken.Reason reason;
    (ok, reason) = canIssue(issuer, to, amount);
    issue@withrevert(issuer, to, amount);
    bool rejected = lastReverted;
    assert oldCovered => !ok && reason == CompliantToken.Reason.RESERVE_STALE && rejected;
    satisfy oldCovered && rejected;
}

rule rotationUsesReplacementSnapshot(env admin, env issuer, address to, uint256 amount) {
    require reserveOracle() == oracle && admin.msg.value == 0 && issuer.msg.value == 0;
    require commonReason(issuer, 0, to, amount) == CompliantToken.Reason.OK;
    require hasRole(ISSUER_ROLE(), issuer.msg.sender) && issueDeadlineFits(issuer.block.timestamp, policy().lockupSeconds);
    requireInvariant individualBalanceFitsSupply(to);
    requireInvariant activeRawLockPreserved(issuer, to);
    requireInvariant coverageParameterRange();
    ReserveOracle.Record replacement = rotated.reserveOf(currentContract);
    require replacement.sequence != 0 && replacement.validUntil > issuer.block.timestamp;
    mathint required = (to_mathint(minCoverageBps()) * (to_mathint(totalSupply()) + amount) + 9999) / 10000;
    require effectiveReserve(replacement.reserve, replacement.redeemedMark, totalRedeemed()) >= required;
    require expectedIssueExtension(issuer, amount) == CompliantToken.Reason.INSUFFICIENT_COVERAGE;
    storage initial = lastStorage;
    issue@withrevert(issuer, to, amount) at initial;
    bool oldRejected = lastReverted;
    setReserveOracle(admin, rotated) at initial;
    issue@withrevert(issuer, to, amount);
    assert oldRejected && !lastReverted;
    satisfy oldRejected && !lastReverted;
}

rule revertingOracleFailsClosed(env admin, env issuer, address to, uint256 amount) {
    require commonReason(issuer, 0, to, amount) == CompliantToken.Reason.OK;
    require issuer.msg.value == 0 && hasRole(ISSUER_ROLE(), issuer.msg.sender);
    requireInvariant activeRawLockPreserved(issuer, to);
    require issueDeadlineFits(issuer.block.timestamp, policy().lockupSeconds);
    setReserveOracle(admin, broken);
    uint256 supply = totalSupply();
    canIssue@withrevert(issuer, to, amount);
    bool previewRejected = lastReverted;
    issue@withrevert(issuer, to, amount);
    bool issueRejected = lastReverted;
    assert previewRejected && issueRejected && totalSupply() == supply;
    satisfy previewRejected && issueRejected;
}

rule nonpayableIssueRejectsValue(env e, address to, uint256 amount) {
    require e.msg.value != 0;
    issue@withrevert(e, to, amount);
    assert lastReverted;
}

// Regras e invariantes importados só são verificados quando usados (CVL `use`).
use invariant onlyRootAdministersRoles;
use rule grantRequiresRoot;
use rule revokeRequiresRoot;
use rule renounceRequiresSelf;
use rule reachRoleAdministration;
use rule onlyRoleAdministrationChangesMembership;

use invariant supplyEqualsAllBalances;
use invariant supplyEqualsTrackedSum;
use invariant supplyEqualsNetIssuance;
use invariant balanceHookMatchesStorage;
use invariant individualBalanceFitsSupply;
use invariant wellFormedPolicy;
use invariant effectiveLockFitsBalance;
use invariant activeRawLockPreserved;
use invariant tokenRoleIdsDistinct;
use rule revocationInvalidatesAllowance;
use rule onlyMovementRoutes;
use rule onlyMovementRoutesOnRedeem;
use rule transferChecks;
use rule delegatedChecks;
use rule issueChecks;
use rule issuePreviewEquivalence;
use rule adminRedeem;
use rule policyGovernance;
use rule pauseGovernance;
use rule reachTransfer;
use rule reachDelegatedTransfer;
use rule reachLockedIssue;
use rule reachRestrictedRedeem;
use rule reachReducedCap;
use rule reachPauseAndResume;
use rule tokenGovernanceRoutes;
use rule approveWritesOnlyChosenAllowance;
use rule delegatedAllowanceDebit;
use rule reachIssuePreviewWithoutRole;
use rule reachTruncatedIssueDeadline;
use rule reachIsolatedPauseRole;
use rule reachIsolatedPolicyRole;
