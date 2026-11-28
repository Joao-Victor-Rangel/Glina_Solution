import "AccessControl.spec";

methods {
    function REGISTRAR_ROLE() external returns (bytes32) envfree;
    function isVerified(address) external returns (bool);
    function eligibilityGroupOf(address) external returns (uint8) envfree;
    function credentialOf(address) external returns (bool,uint8,uint64);
}

// SPEC 3.1/3.3 Autorização: a carteira nula nunca tem credencial.
invariant zeroWalletHasNoCredential(env e)
    !isVerified(e, 0) && eligibilityGroupOf(0) == 0;

// SPEC 3.2/3.3/4.1 Autorização, governança e validade máxima.
rule credentialIssuance(env e, address wallet, uint8 group, uint64 expiry, address other) {
    require e.msg.value == 0;
    require other != wallet;
    bool preVerified;
    uint8 preGroup;
    uint64 preExpiry;
    (preVerified, preGroup, preExpiry) = credentialOf(e, other);
    bool allowed = hasRole(REGISTRAR_ROLE(), e.msg.sender) && wallet != 0 &&
        expiry > e.block.timestamp && to_mathint(expiry) <= to_mathint(e.block.timestamp) + 63072000;
    issue@withrevert(e, wallet, group, expiry);
    bool success = !lastReverted;
    bool verified;
    uint8 storedGroup;
    uint64 storedExpiry;
    (verified, storedGroup, storedExpiry) = credentialOf(e, wallet);
    assert success <=> allowed;
    assert success => verified && storedGroup == group && storedExpiry == expiry;
    bool otherVerified;
    uint8 otherGroup;
    uint64 otherExpiry;
    (otherVerified, otherGroup, otherExpiry) = credentialOf(e, other);
    assert otherVerified == preVerified && otherGroup == preGroup && otherExpiry == preExpiry;
}

// SPEC 3.2/3.3/4.1 Autorização: revogação elimina os campos.
rule credentialRevocation(env e, address wallet) {
    require e.msg.value == 0;
    bool role = hasRole(REGISTRAR_ROLE(), e.msg.sender);
    revoke@withrevert(e, wallet);
    bool success = !lastReverted;
    bool verified;
    uint8 group;
    uint64 expiry;
    (verified, group, expiry) = credentialOf(e, wallet);
    assert success <=> role;
    assert success => !verified && group == 0 && expiry == 0;
}

// SPEC 3.2/3.3/4.1 Validade depende do relógio, com fronteira exclusiva.
rule issuedCredentialExpires(env e, env atExpiry, address wallet, uint8 group, uint64 expiry) {
    require atExpiry.block.timestamp >= expiry;
    issue(e, wallet, group, expiry);
    assert !isVerified(atExpiry, wallet);
}

// SPEC 3.1/3.3/10.2: emissão no prazo máximo, validade no ato e zero vazio.
rule reachCredentialAtMaximumValidity(env e, address wallet, uint8 group, uint64 expiry) {
    requireInvariant zeroWalletHasNoCredential(e);
    require to_mathint(expiry) == to_mathint(e.block.timestamp) + 63072000;
    issue@withrevert(e, wallet, group, expiry);
    bool success = !lastReverted;
    satisfy success && isVerified(e, wallet);
}

// SPEC 3.2/3.3/10.2: o relógio retira validade sem nova escrita.
rule reachCredentialExpiry(env e, env atExpiry, address wallet, uint8 group, uint64 expiry) {
    require atExpiry.block.timestamp == expiry;
    issue(e, wallet, group, expiry);
    require isVerified(e, wallet);
    satisfy !isVerified(atExpiry, wallet);
}

// SPEC 3.3/10.2: revogação de credencial anteriormente ativa.
rule reachRevocation(env e, address wallet, uint8 group, uint64 expiry) {
    issue(e, wallet, group, expiry);
    require isVerified(e, wallet);
    revoke@withrevert(e, wallet);
    bool success = !lastReverted;
    satisfy success && !isVerified(e, wallet);
}
