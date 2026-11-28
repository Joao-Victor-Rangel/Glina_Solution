// Não executado.
methods {
    function REGISTRAR_ROLE() external returns (bytes32) envfree;
    function hasRole(bytes32,address) external returns (bool) envfree;
    function isVerified(address) external returns (bool);
    function credentialOf(address) external returns (bool,uint8,uint64);
}

rule credentialIssuance(env e, address wallet, uint8 group, uint64 expiry) {
    bool role = hasRole(REGISTRAR_ROLE(), e.msg.sender);
    issue@withrevert(e, wallet, group, expiry);
    bool success = !lastReverted;
    bool verified;
    uint8 storedGroup;
    uint64 storedExpiry;
    (verified, storedGroup, storedExpiry) = credentialOf(e, wallet);
    assert success => role && wallet != 0 && expiry > e.block.timestamp &&
        to_mathint(expiry) <= to_mathint(e.block.timestamp) + 63072000 &&
        verified && storedGroup == group && storedExpiry == expiry;
    satisfy success;
}

rule credentialRevocation(env e, address wallet) {
    bool role = hasRole(REGISTRAR_ROLE(), e.msg.sender);
    revoke@withrevert(e, wallet);
    bool success = !lastReverted;
    assert success => role && !isVerified(e, wallet);
}
