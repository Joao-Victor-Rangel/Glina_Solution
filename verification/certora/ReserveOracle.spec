import "AccessControl.spec";

using OracleReference as reference;
using OracleReserveSubject as currency;
using SupplyOnlySubject as supplyOnly;

methods {
    function supplyOnly.totalSupply() external returns (uint256) envfree;
    function coverageOf(address) external returns (ReserveOracle.CoverageStatus);
    function reserveOf(address) external returns (ReserveOracle.Record) envfree;
    function ATTESTOR_ROLE() external returns (bytes32) envfree;
    function domainSeparator() external returns (bytes32);
    function hashAttestation(ReserveOracle.Attestation) external returns (bytes32);
    function reference.chainId() external returns (uint256);
    function reference.domain(uint256,address) external returns (bytes32) envfree;
    function reference.nameHash() external returns (bytes32) envfree;
    function reference.versionHash() external returns (bytes32) envfree;
    function reference.digest(uint256,address,address,uint256,uint256,uint64,uint64,uint64) external returns (bytes32) envfree;
    function currency.totalRedeemed() external returns (uint256) envfree;
    function currency.totalSupply() external returns (uint256) envfree;
    function currency.minCoverageBps() external returns (uint256) envfree;
    function _.totalRedeemed() external => redeemedAt(calledContract) expect (uint256);
    function _.totalSupply() external => supplyAt(calledContract) expect (uint256);
    function _.minCoverageBps() external => coverageAt(calledContract) expect (uint256);
    function ECDSA.tryRecoverCalldata(bytes32 hash, bytes calldata signature) internal
        returns (address, ECDSA.RecoverError, bytes32) => recover(hash, signature);
}

// Leituras de IReserveBacked por endereço. As chamadas são STATICCALL (interface
// view), então não mudam estado. A moeda da cena segue o próprio código.
// SupplyOnlySubject não tem totalRedeemed nem minCoverageBps: na EVM a chamada
// reverte e o try/catch do oráculo usa o valor padrão. Um revert dentro do
// summary não foi capturado por esse try/catch no job 33b85450
// (reachSupplyOnlyFallback ficou sem testemunha), então esse modelo cortaria
// caminhos reais. Aqui o getter ausente devolve valor livre, o que cobre os
// padrões do catch (0, 10000, redeemedMark): totalRedeemed e minCoverageBps só
// são chamados dentro de try/catch em ReserveOracle, e SupplyOnlySubject não
// tem fallback. Receptor desconhecido também pode reverter, porque um retorno
// malformado reverte o chamador fora do catch.
function freeRead() returns uint256 {
    uint256 value;
    return value;
}
function unknownRead() returns uint256 {
    bool fails;
    if (fails) { revert("receptor desconhecido"); }
    uint256 value;
    return value;
}

function redeemedAt(address target) returns uint256 {
    if (target == currency) { return currency.totalRedeemed(); }
    if (target == supplyOnly) { return freeRead(); }
    return unknownRead();
}

function coverageAt(address target) returns uint256 {
    if (target == currency) { return currency.minCoverageBps(); }
    if (target == supplyOnly) { return freeRead(); }
    return unknownRead();
}

function supplyAt(address target) returns uint256 {
    if (target == currency) { return currency.totalSupply(); }
    if (target == supplyOnly) { return supplyOnly.totalSupply(); }
    return unknownRead();
}

// SPEC 5: abstração determinística da fronteira ECDSA do OpenZeppelin.
// Zero representa falha de recuperação. A relação criptográfica é premissa.
// Como em ECDSA.tryRecoverCalldata 5.6.1, assinatura com comprimento diferente
// de 65 bytes não recupera signatário (InvalidSignatureLength). Só assinaturas
// de 65 bytes chegam ao ghost, o que mantém o hash dos bytes dentro do limite.
ghost signerOf65(bytes32, bytes) returns address;

function signerFor(bytes32 hash, bytes signature) returns address {
    if (signature.length != 65) { return 0; }
    return signerOf65(hash, signature);
}

function recover(bytes32 hash, bytes signature) returns (address, ECDSA.RecoverError, bytes32) {
    if (signature.length != 65) {
        return (0, ECDSA.RecoverError.InvalidSignatureLength, to_bytes32(signature.length));
    }
    address signer = signerOf65(hash, signature);
    return (signer, signer == 0 ? ECDSA.RecoverError.InvalidSignature : ECDSA.RecoverError.NoError, to_bytes32(0));
}

// SPEC 3.1/5 Lastro: limite absoluto da janela persistida por token.
invariant recordedValidityBound(address token)
    to_mathint(reserveOf(token).validUntil) <= to_mathint(reserveOf(token).issuedAt) + 604800;

// SPEC 3.1/3.3/5 Replay: nenhuma função diminui sequência por token.
rule sequenceNeverDecreases(method f, env e, calldataarg args, address token) filtered { f -> !f.isView } {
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
    require (a.token == currency || a.token == supplyOnly) && other != a.token;
    require e.msg.value == 0;
    ReserveOracle.Record pre = reserveOf(a.token);
    ReserveOracle.Record previousOther = reserveOf(other);
    uint256 redeemed = a.token == currency ? currency.totalRedeemed() : 0;
    uint256 supply = a.token == currency ? currency.totalSupply() : supplyOnly.totalSupply();
    uint256 coverage = a.token == currency ? currency.minCoverageBps() : 10000;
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
    assert success <=> allowed && fresh;
    mathint gap = to_mathint(a.sequence) - pre.sequence;
    assert gap > 1000 => !success;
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

// Premissa de implantação. O Prover não executa o construtor e deixa os
// imutáveis do EIP712 do OpenZeppelin livres. O construtor de ReserveOracle
// chama EIP712("Glina ReserveOracle", "1") sem proxy, o que fixa os hashes de
// nome e versão, o endereço em cache e o separador em cache para a chain da
// implantação. A chain em cache continua livre, então as duas ramificações de
// _domainSeparatorV4 seguem cobertas.
function deployedEip712() {
    require currentContract._hashedName == reference.nameHash();
    require currentContract._hashedVersion == reference.versionHash();
    require currentContract._cachedThis == currentContract;
    require currentContract._cachedDomainSeparator ==
        reference.domain(currentContract._cachedChainId, currentContract);
}

rule exactEip712Domain(env e, ReserveOracle.Attestation a) {
    deployedEip712();
    assert domainSeparator(e) == reference.domain(reference.chainId(e), currentContract);
    assert hashAttestation(e, a) == expectedDigest(reference.chainId(e), currentContract, a);
}

// SPEC 3.3/5 Replay entre domínios: chain, verificador e token são vinculados.
rule domainAndTokenSeparation(env e, uint256 foreignChain, ReserveOracle.Attestation a,
    ReserveOracle.Attestation alternate, address foreignVerifier) {
    deployedEip712();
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
    deployedEip712();
    require reference.chainId(e) != foreignChain;
    satisfy hashAttestation(e, a) != expectedDigest(foreignChain, currentContract, a);
}

// SPEC 3.3/5: assinatura autorizada apenas no domínio de outra chain.
rule foreignSignatureCannotAuthorize(env e, uint256 foreignChain, ReserveOracle.Attestation a, bytes signature) {
    deployedEip712();
    require a.token == currency && reference.chainId(e) != foreignChain;
    bytes32 foreignDigest = expectedDigest(foreignChain, currentContract, a);
    address foreignSigner = signerFor(foreignDigest, signature);
    require foreignSigner != 0 && hasRole(ATTESTOR_ROLE(), foreignSigner);
    address localSigner = signerFor(expectedDigest(reference.chainId(e), currentContract, a), signature);
    require localSigner == 0 || !hasRole(ATTESTOR_ROLE(), localSigner);
    submit@withrevert(e, a, signature);
    assert lastReverted;
}

// SPEC 3.3/5/10.2: o payload correto pode ser registrado após rejeitar a assinatura estrangeira.
rule reachForeignSignature(env e, uint256 foreignChain, ReserveOracle.Attestation a, bytes foreign, bytes local) {
    deployedEip712();
    require a.token == currency && reference.chainId(e) != foreignChain;
    bytes32 currentDigest = expectedDigest(reference.chainId(e), currentContract, a);
    address signer = signerFor(expectedDigest(foreignChain, currentContract, a), foreign);
    require signer != 0 && hasRole(ATTESTOR_ROLE(), signer);
    require e.msg.value == 0;
    address localSigner = signerFor(currentDigest, foreign);
    require localSigner == 0 || !hasRole(ATTESTOR_ROLE(), localSigner);
    require signerFor(currentDigest, local) == signer;
    submit@withrevert(e, a, foreign);
    require lastReverted;
    submit@withrevert(e, a, local);
    satisfy !lastReverted && localSigner == 0;
    satisfy !lastReverted && localSigner != 0;
}


invariant attestorDistinctFromRoot()
    ATTESTOR_ROLE() != DEFAULT_ADMIN_ROLE();

definition oracleMaxUint() returns mathint =
    115792089237316195423570985008687907853269984665640564039457584007913129639935;

rule coverageViewMatchesSnapshot(env e, address token) {
    require e.msg.value == 0 && (token == currency || token == supplyOnly);
    ReserveOracle.Record r = reserveOf(token);
    ReserveOracle.CoverageStatus s = coverageOf(e, token);
    uint256 supply = token == currency ? currency.totalSupply() : supplyOnly.totalSupply();
    uint256 k = token == currency ? currency.minCoverageBps() : 10000;
    uint256 redeemed = token == currency ? currency.totalRedeemed() : r.redeemedMark;
    mathint available = to_mathint(r.reserve) + r.redeemedMark - redeemed;
    mathint effective = redeemed < r.redeemedMark || available < 0 ? 0 : available;
    mathint required = (to_mathint(k) * supply + 9999) / 10000;
    bool live = r.sequence != 0 && r.validUntil > e.block.timestamp;
    assert s.attested == (r.sequence != 0) && s.valid == live &&
        s.sequence == r.sequence && s.validUntil == r.validUntil && s.reserve == r.reserve;
    assert s.effectiveReserve == effective && s.supply == supply && s.minCoverageBps == k;
    assert s.required == (required > oracleMaxUint() ? oracleMaxUint() : required);
    assert s.covered == (live && effective >= required);
}

rule reachExactSequenceGap(env e, ReserveOracle.Attestation atLimit, ReserveOracle.Attestation overLimit,
    bytes validSignature, bytes otherSignature) {
    require e.msg.value == 0 && (atLimit.token == currency || atLimit.token == supplyOnly);
    require atLimit.token == overLimit.token && atLimit.reserve == overLimit.reserve &&
        atLimit.redeemedMark == overLimit.redeemedMark && atLimit.issuedAt == overLimit.issuedAt &&
        atLimit.validUntil == overLimit.validUntil;
    uint64 sequence = reserveOf(atLimit.token).sequence;
    require to_mathint(atLimit.sequence) == to_mathint(sequence) + 1000 &&
        to_mathint(overLimit.sequence) == to_mathint(sequence) + 1001;
    address signer = signerFor(hashAttestation(e, atLimit), validSignature);
    require signer != 0 && hasRole(ATTESTOR_ROLE(), signer) &&
        signerFor(hashAttestation(e, overLimit), otherSignature) == signer;
    storage initial = lastStorage;
    submit@withrevert(e, atLimit, validSignature) at initial;
    bool atLimitAccepted = !lastReverted;
    submit@withrevert(e, overLimit, otherSignature) at initial;
    assert atLimitAccepted => lastReverted;
    satisfy atLimitAccepted && lastReverted;
}

rule reachHealthyDeficitRestored(env e, ReserveOracle.Attestation healthy, ReserveOracle.Attestation deficit,
    ReserveOracle.Attestation restored, bytes first, bytes second, bytes third) {
    require e.msg.value == 0 && healthy.token == currency;
    require healthy.token == deficit.token && deficit.token == restored.token;
    submit(e, healthy, first);
    require !reserveOf(healthy.token).deficit;
    submit(e, deficit, second);
    require reserveOf(healthy.token).deficit;
    submit@withrevert(e, restored, third);
    bool success = !lastReverted;
    satisfy success && !reserveOf(healthy.token).deficit;
}

rule reachSupplyOnlyFallback(env e, ReserveOracle.Attestation a, bytes signature) {
    require e.msg.value == 0 && a.token == supplyOnly && a.redeemedMark == 0;
    submit@withrevert(e, a, signature);
    bool success = !lastReverted;
    ReserveOracle.CoverageStatus s = coverageOf(e, supplyOnly);
    satisfy success && s.minCoverageBps == 10000 && s.effectiveReserve == a.reserve;
}
