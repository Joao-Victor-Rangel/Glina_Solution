import "AccessControl.spec";

using OracleReference as reference;
using OracleReserveSubject as currency;

methods {
    function reserveOf(address) external returns (ReserveOracle.Record) envfree;
    function ATTESTOR_ROLE() external returns (bytes32) envfree;
    function domainSeparator() external returns (bytes32);
    function hashAttestation(ReserveOracle.Attestation) external returns (bytes32);
    function reference.chainId() external returns (uint256);
    function reference.domain(uint256,address) external returns (bytes32) envfree;
    function reference.digest(uint256,address,address,uint256,uint256,uint64,uint64,uint64) external returns (bytes32) envfree;
    function currency.totalRedeemed() external returns (uint256) envfree;
    function currency.totalSupply() external returns (uint256) envfree;
    function currency.minCoverageBps() external returns (uint256) envfree;
    function _.totalRedeemed() external => DISPATCHER(false);
    function _.totalSupply() external => DISPATCHER(false);
    function _.minCoverageBps() external => DISPATCHER(false);
    function ECDSA.tryRecoverCalldata(bytes32 hash, bytes calldata signature) internal
        returns (address, ECDSA.RecoverError, bytes32) => recover(hash, signature);
}

// SPEC 5: abstração determinística da fronteira ECDSA do OpenZeppelin.
// Zero representa falha de recuperação. A relação criptográfica é premissa.
ghost signerFor(bytes32, bytes) returns address;

function recover(bytes32 hash, bytes signature) returns (address, ECDSA.RecoverError, bytes32) {
    address signer = signerFor(hash, signature);
    return (signer, signer == 0 ? ECDSA.RecoverError.InvalidSignature : ECDSA.RecoverError.NoError, to_bytes32(0));
}

// SPEC 3.1/5 Lastro: limite absoluto da janela persistida por token.
invariant recordedValidityBound(address token)
    to_mathint(reserveOf(token).validUntil) <= to_mathint(reserveOf(token).issuedAt) + 604800;

// SPEC 3.1/3.3/5 Replay: nenhuma função diminui sequência por token.
rule sequenceNeverDecreases(method f, env e, calldataarg args, address token) {
    uint64 sequence = reserveOf(token).sequence;
    f@withrevert(e, args);
    assert reserveOf(token).sequence >= sequence;
}

// SPEC 3.3/5 Replay: todo submit bem-sucedido avança a sequência do token.
rule successfulSubmissionAdvancesSequence(env e, ReserveOracle.Attestation a, bytes signature) {
    uint64 sequence = reserveOf(a.token).sequence;
    submit@withrevert(e, a, signature);
    bool success = !lastReverted;
    assert success => reserveOf(a.token).sequence > sequence;
}

// SPEC 3.3/5 Autorização: papel do signatário para qualquer token submetido.
rule unauthorizedAttestorCannotSubmit(env e, ReserveOracle.Attestation a, bytes signature) {
    address signer = signerFor(hashAttestation(e, a), signature);
    require signer == 0 || !hasRole(ATTESTOR_ROLE(), signer);
    submit@withrevert(e, a, signature);
    assert lastReverted;
}

// SPEC 3.2/3.3/5 Lastro, replay, autorização: relayer é independente do signer.
rule attestationChecks(env e, ReserveOracle.Attestation a, bytes signature, address other) {
    require a.token == currency && other != a.token;
    ReserveOracle.Record pre = reserveOf(a.token);
    ReserveOracle.Record previousOther = reserveOf(other);
    uint256 redeemed = currency.totalRedeemed();
    uint256 supply = currency.totalSupply();
    uint256 coverage = currency.minCoverageBps();
    address signer = signerFor(hashAttestation(e, a), signature);
    bool allowed = signer != 0 && hasRole(ATTESTOR_ROLE(), signer);
    bool fresh = a.sequence > pre.sequence && to_mathint(a.sequence) <= to_mathint(pre.sequence) + 1000 &&
        a.issuedAt >= pre.issuedAt && a.issuedAt <= e.block.timestamp &&
        a.validUntil > e.block.timestamp &&
        to_mathint(a.validUntil) <= to_mathint(a.issuedAt) + 604800 &&
        to_mathint(a.issuedAt) + 604800 <= 18446744073709551615 && a.redeemedMark <= redeemed;
    submit@withrevert(e, a, signature);
    bool success = !lastReverted;
    ReserveOracle.Record post = reserveOf(a.token);
    assert success => allowed && fresh;
    mathint remaining = to_mathint(a.reserve) - (to_mathint(redeemed) - a.redeemedMark);
    mathint effective = remaining < 0 ? 0 : remaining;
    assert success => post.sequence == a.sequence && post.issuedAt == a.issuedAt &&
        post.validUntil == a.validUntil && post.reserve == a.reserve &&
        post.redeemedMark == a.redeemedMark &&
        post.deficit == (effective * 10000 < to_mathint(coverage) * supply);
    assert sameRecord(previousOther, reserveOf(other));
    assert !success => sameRecord(pre, post);
}

definition sameRecord(ReserveOracle.Record a, ReserveOracle.Record b) returns bool =
    a.sequence == b.sequence && a.issuedAt == b.issuedAt && a.validUntil == b.validUntil &&
    a.reserve == b.reserve && a.redeemedMark == b.redeemedMark && a.deficit == b.deficit;

// SPEC 3.3/5 Replay inclusive depois de revogar o registro.
rule rejectReplay(env e, env admin, ReserveOracle.Attestation a, bytes signature) {
    require a.token == currency && admin.block.timestamp == e.block.timestamp;
    submit(e, a, signature);
    revokeAttestation(admin, a.token);
    submit@withrevert(e, a, signature);
    assert lastReverted;
}

// SPEC 3.3/5 Lastro e domínio. Referência independente para todos os campos.
function expectedDigest(uint256 chain, address verifier, ReserveOracle.Attestation a) returns bytes32 {
    return reference.digest(chain, verifier, a.token, a.reserve, a.redeemedMark, a.sequence, a.issuedAt, a.validUntil);
}

rule exactEip712Domain(env e, ReserveOracle.Attestation a) {
    assert domainSeparator(e) == reference.domain(reference.chainId(e), currentContract);
    assert hashAttestation(e, a) == expectedDigest(reference.chainId(e), currentContract, a);
}

// SPEC 3.3/5 Replay entre domínios: chain, verificador e token são vinculados.
rule domainAndTokenSeparation(env e, uint256 foreignChain, ReserveOracle.Attestation a,
    ReserveOracle.Attestation alternate, address foreignVerifier) {
    require reference.chainId(e) != foreignChain && foreignVerifier != currentContract;
    require a.token != alternate.token && a.reserve == alternate.reserve &&
        a.redeemedMark == alternate.redeemedMark && a.sequence == alternate.sequence &&
        a.issuedAt == alternate.issuedAt && a.validUntil == alternate.validUntil;
    bytes32 digest = hashAttestation(e, a);
    assert digest != expectedDigest(foreignChain, currentContract, a);
    assert digest != expectedDigest(reference.chainId(e), foreignVerifier, a);
    assert digest != hashAttestation(e, alternate);
}

// SPEC 3.2/3.3/5 Governança: revogação só invalida a janela corrente.
rule revokePreservesSequence(env e, address token) {
    require e.msg.value == 0;
    bool root = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    ReserveOracle.Record pre = reserveOf(token);
    revokeAttestation@withrevert(e, token);
    bool success = !lastReverted;
    ReserveOracle.Record post = reserveOf(token);
    assert success <=> root;
    assert post.sequence == pre.sequence && post.issuedAt == pre.issuedAt &&
        post.reserve == pre.reserve && post.redeemedMark == pre.redeemedMark && post.deficit == pre.deficit;
    assert post.validUntil == (success && pre.validUntil > e.block.timestamp ? e.block.timestamp : pre.validUntil);
}

// SPEC 3.3/5/10.2: uma nova reserva deficitária é aceita inclusive por relayer.
rule reachDeficitAttestation(env e, ReserveOracle.Attestation a, bytes signature) {
    require a.token == currency && a.reserve < currency.totalSupply();
    requireInvariant recordedValidityBound(a.token);
    require currency.minCoverageBps() >= 10000;
    require !hasRole(ATTESTOR_ROLE(), e.msg.sender);
    uint64 previous = reserveOf(a.token).sequence;
    require a.sequence > previous;
    submit@withrevert(e, a, signature);
    bool success = !lastReverted;
    ReserveOracle.Record result = reserveOf(a.token);
    satisfy success && result.deficit && result.sequence == a.sequence;
}

// SPEC 3.3/5/10.2: uma assinatura passa apenas após atribuir papel ao signer.
rule reachAttestorAuthorization(env e, env admin, ReserveOracle.Attestation a, bytes signature) {
    require a.token == currency;
    address signer = signerFor(hashAttestation(e, a), signature);
    require signer != 0 && signer != e.msg.sender && !hasRole(ATTESTOR_ROLE(), signer);
    submit@withrevert(e, a, signature);
    require lastReverted;
    grantRole(admin, ATTESTOR_ROLE(), signer);
    submit@withrevert(e, a, signature);
    satisfy !lastReverted;
}

// SPEC 3.3/5/10.2: submissão, revogação e tentativa de replay no mesmo bloco.
rule reachRevokedReplay(env e, env admin, ReserveOracle.Attestation a, bytes signature) {
    require a.token == currency && admin.block.timestamp == e.block.timestamp;
    submit(e, a, signature);
    require reserveOf(a.token).validUntil > e.block.timestamp;
    revokeAttestation(admin, a.token);
    require reserveOf(a.token).validUntil == e.block.timestamp;
    submit@withrevert(e, a, signature);
    satisfy lastReverted;
}

// SPEC 3.3/5/10.2: há domínio distinto para o mesmo payload.
rule reachDistinctDomains(env e, uint256 foreignChain, ReserveOracle.Attestation a) {
    require reference.chainId(e) != foreignChain;
    satisfy hashAttestation(e, a) != expectedDigest(foreignChain, currentContract, a);
}

// SPEC 3.3/5: assinatura autorizada apenas no domínio de outra chain.
rule foreignSignatureCannotAuthorize(env e, uint256 foreignChain, ReserveOracle.Attestation a, bytes signature) {
    require a.token == currency && reference.chainId(e) != foreignChain;
    bytes32 foreignDigest = expectedDigest(foreignChain, currentContract, a);
    address foreignSigner = signerFor(foreignDigest, signature);
    require foreignSigner != 0 && hasRole(ATTESTOR_ROLE(), foreignSigner);
    require signerFor(expectedDigest(reference.chainId(e), currentContract, a), signature) == 0;
    submit@withrevert(e, a, signature);
    assert lastReverted;
}

// SPEC 3.3/5/10.2: o payload correto pode ser registrado após rejeitar a assinatura estrangeira.
rule reachForeignSignature(env e, uint256 foreignChain, ReserveOracle.Attestation a, bytes foreign, bytes local) {
    require a.token == currency && reference.chainId(e) != foreignChain;
    bytes32 currentDigest = expectedDigest(reference.chainId(e), currentContract, a);
    address signer = signerFor(expectedDigest(foreignChain, currentContract, a), foreign);
    require signer != 0 && hasRole(ATTESTOR_ROLE(), signer);
    require signerFor(currentDigest, foreign) == 0 && signerFor(currentDigest, local) == signer;
    submit@withrevert(e, a, foreign);
    require lastReverted;
    submit@withrevert(e, a, local);
    satisfy !lastReverted;
}
