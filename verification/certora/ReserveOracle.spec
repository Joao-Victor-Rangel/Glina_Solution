// Não executado.
methods {
    function reserveOf(address) external returns (ReserveOracle.Record) envfree;
    function DEFAULT_ADMIN_ROLE() external returns (bytes32) envfree;
    function hasRole(bytes32,address) external returns (bool) envfree;
}

rule attestationMonotonic(env e, ReserveOracle.Attestation a, bytes signature) {
    ReserveOracle.Record pre = reserveOf(a.token);
    submit@withrevert(e, a, signature);
    bool success = !lastReverted;
    ReserveOracle.Record post = reserveOf(a.token);
    assert success => post.sequence == a.sequence && post.sequence > pre.sequence &&
        to_mathint(post.sequence) - pre.sequence <= 1000 &&
        post.issuedAt == a.issuedAt && post.issuedAt >= pre.issuedAt &&
        post.issuedAt <= e.block.timestamp && post.validUntil == a.validUntil &&
        post.validUntil > e.block.timestamp &&
        to_mathint(post.validUntil) <= to_mathint(post.issuedAt) + 604800 &&
        post.reserve == a.reserve && post.redeemedMark == a.redeemedMark;
    satisfy success;
    require success;
    submit@withrevert(e, a, signature);
    assert lastReverted;
}

rule revokePreservesSequence(env e, address token) {
    bool admin = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    ReserveOracle.Record pre = reserveOf(token);
    revokeAttestation@withrevert(e, token);
    bool success = !lastReverted;
    ReserveOracle.Record post = reserveOf(token);
    assert success => admin && post.sequence == pre.sequence && post.validUntil <= e.block.timestamp;
}
