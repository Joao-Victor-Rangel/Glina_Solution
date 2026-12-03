import "AccessControl.spec";

using AssetCurrency as assetToken;
using PaymentCurrency as brl;
using MarketReference as encoding;
using IdentityRegistry as registry;

methods {
    function currencyCodeHash() external returns (bytes32) envfree;
    function paymentToken() external returns (address) envfree;
    function feeBps() external returns (uint16) envfree;
    function feeRecipient() external returns (address) envfree;
    function FEE_ADMIN_ROLE() external returns (bytes32) envfree;
    function MARKET_ADMIN_ROLE() external returns (bytes32) envfree;
    function paused() external returns (bool) envfree;
    function isListed(address) external returns (bool) envfree;
    function offerCount() external returns (uint256) envfree;
    function proposalCount() external returns (uint256) envfree;
    function getOffer(uint256) external returns (SecondaryMarket.Offer,SecondaryMarket.Status);
    function getProposal(uint256) external returns (SecondaryMarket.Proposal,SecondaryMarket.Status);
    function offerHash(uint256) external returns (bytes32);
    function termsHash(uint256) external returns (bytes32);
    function encoding.offer(address,uint256,address,address,uint128,uint128,uint64) external returns (bytes32);
    function encoding.proposal(bytes32,uint256,address,uint128,uint128,uint64,address,uint32,uint32,bytes32,bytes32)
        external returns (bytes32) envfree;
    function offerStatus(uint256) external returns (SecondaryMarket.Status);
    function proposalStatus(uint256) external returns (SecondaryMarket.Status);
    function previewSettlement(uint256) external returns (bool,SecondaryMarket.Leg,CompliantToken.Reason,uint256,uint256);
    function registry.issue(address,uint8,uint64) external;
    function registry.revoke(address) external;
    function registry.permanentlyExcluded(address) external returns (bool) envfree;
    function registry.permanentlyExclude(address) external;
    function proposalCommitments(address) external returns (SecondaryMarket.ProposalCommitments);
    function encoding.listable(address,address,address,bytes32) external returns (bool) envfree;
    function assetToken.canTransferFrom(address,address,address,uint256) external returns (bool,CompliantToken.Reason);
    function brl.canTransferFrom(address,address,address,uint256) external returns (bool,CompliantToken.Reason);
    function brl.unlockedBalanceOf(address) external returns (uint256);
    function quote(uint256) external returns (uint256,uint256);
    function assetToken.decimals() external returns (uint8) envfree;
    function assetToken.policyVersion() external returns (uint32) envfree;
    function brl.policyVersion() external returns (uint32) envfree;
    function assetToken.policyHash() external returns (bytes32) envfree;
    function brl.policyHash() external returns (bytes32) envfree;
    function assetToken.balanceOf(address) external returns (uint256) envfree;
    function brl.balanceOf(address) external returns (uint256) envfree;
    function assetToken.allowance(address,address) external returns (uint256) envfree;
    function brl.allowance(address,address) external returns (uint256) envfree;
    function assetToken.totalSupply() external returns (uint256) envfree;
    function brl.totalSupply() external returns (uint256) envfree;
    function _.policyVersion() external => DISPATCHER(false);
    function _.policyHash() external => DISPATCHER(false);
    function _.permanentlyExcluded(address) external => DISPATCHER(false);
    function _.credentialGeneration(address) external => DISPATCHER(false);
    function _.canTransferFrom(address,address,address,uint256) external => DISPATCHER(false);
    function _.balanceOf(address) external => DISPATCHER(false);
    function _.transferFrom(address,address,uint256) external => DISPATCHER(false);
    function _.unlockedBalanceOf(address) external => DISPATCHER(false);
    function _.allowance(address,address) external => DISPATCHER(false);
    function _.decimals() external => DISPATCHER(false);
    function _.currencyCode() external => DISPATCHER(false);
    // SafeERC20 5.6.1 monta transferFrom em assembly e o seletor sai sem
    // resolução estática; os balanceOf de _move também chegam sem seletor
    // resolvido (job a5abea49 na cena de liquidação). Lista pessimista:
    // endereço e seletor conhecidos executam o código real; o resto mantém
    // HAVOC_ECF, o mesmo padrão de AUTO.
    unresolved external in SecondaryMarket._ => DISPATCH [
        AssetCurrency.transferFrom(address,address,uint256),
        PaymentCurrency.transferFrom(address,address,uint256),
        AssetCurrency.balanceOf(address),
        PaymentCurrency.balanceOf(address)
    ] default HAVOC_ECF;
    function _.identity() external => DISPATCHER(false);
}

// SPEC 3.1/3.3/4.3 Governança e tarifa nominal.
invariant nominalFeeCapped()
    feeBps() <= 200;

// SPEC 3.1/3.3/4.3 Tesouraria válida para novas propostas.
invariant treasuryNotMarket()
    feeRecipient() != 0 && feeRecipient() != currentContract;

definition storedStatus(SecondaryMarket.Status status) returns bool =
    status == SecondaryMarket.Status.Open || status == SecondaryMarket.Status.Cancelled ||
    status == SecondaryMarket.Status.Executed;

definition sameOfferTerms(SecondaryMarket.Offer a, SecondaryMarket.Offer b) returns bool =
    a.seller == b.seller && a.expiry == b.expiry && a.asset == b.asset &&
    a.quantity == b.quantity && a.askPrice == b.askPrice;

definition sameProposalTerms(SecondaryMarket.Proposal a, SecondaryMarket.Proposal b) returns bool =
    a.buyer == b.buyer && a.expiry == b.expiry && a.offerId == b.offerId &&
    a.price == b.price && a.maxFee == b.maxFee && a.feeRecipient == b.feeRecipient &&
    a.assetPolicyVersion == b.assetPolicyVersion && a.paymentPolicyVersion == b.paymentPolicyVersion &&
    a.assetPolicyHash == b.assetPolicyHash && a.paymentPolicyHash == b.paymentPolicyHash;

// SPEC 3.1/3.3/4.3 Omega: campos permanentes de ofertas existentes.
invariant wellFormedOffer(env e, uint256 id)
    offerFieldsValid(e, id);

function offerFieldsValid(env e, uint256 id) returns bool {
    SecondaryMarket.Offer o;
    SecondaryMarket.Status status;
    (o, status) = getOffer(e, id);
    return o.seller == 0 || (id > 0 && id <= offerCount() && o.asset != 0 && o.quantity > 0 &&
        o.askPrice > 0 && storedStatus(o.status));
}

// SPEC 3.1/3.3/4.3 Omega: vínculo e partes distintas, independentes do prazo.
invariant wellFormedProposal(env e, uint256 id)
    proposalFieldsValid(e, id)
    {
        preserved { requireInvariant treasuryNotMarket(); }
        preserved submitProposal(uint256 oid, bytes32 hash, uint128 price, uint128 limit, uint64 expiry, SecondaryMarket.ProposalCommitments expected) with (env caller) {
            requireInvariant treasuryNotMarket();
            requireInvariant wellFormedOffer(e, oid);
        }
    }

function proposalFieldsValid(env e, uint256 id) returns bool {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, id);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    return p.buyer == 0 || (id > 0 && id <= proposalCount() && p.offerId > 0 && p.offerId <= offerCount() && o.seller != 0 &&
        o.seller != p.buyer && p.feeRecipient != 0 && p.feeRecipient != currentContract &&
        p.feeRecipient != p.buyer && p.feeRecipient != o.seller &&
        p.price >= o.askPrice && storedStatus(p.status) &&
        (p.status == SecondaryMarket.Status.Executed => o.status == SecondaryMarket.Status.Executed));
}

invariant atMostOneExecutedProposalPerOffer(env e, uint256 first, uint256 second)
    uniqueExecutedProposal(e, first, second)
    {
        preserved {
            requireInvariant wellFormedProposal(e, first);
            requireInvariant wellFormedProposal(e, second);
        }
    }

function uniqueExecutedProposal(env e, uint256 first, uint256 second) returns bool {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, first);
    SecondaryMarket.Proposal q;
    SecondaryMarket.Status qs;
    (q, qs) = getProposal(e, second);
    return (p.buyer != 0 && q.buyer != 0 && p.offerId == q.offerId &&
        p.status == SecondaryMarket.Status.Executed && q.status == SecondaryMarket.Status.Executed) => first == second;
}

// SPEC 3.3/4.3 Governança e congelamento: captura da proposta.
rule proposalCapturesTerms(env e, uint256 oid, bytes32 expected, uint128 price, uint128 limit, uint64 expiry,
    SecondaryMarket.ProposalCommitments committed) {
    SecondaryMarket.Offer o;
    SecondaryMarket.Status status;
    (o, status) = getOffer(e, oid);
    require o.asset == assetToken && paymentToken() == brl;
    uint32 av = assetToken.policyVersion();
    uint32 pv = brl.policyVersion();
    bytes32 ah = assetToken.policyHash();
    bytes32 ph = brl.policyHash();
    address recipient = feeRecipient();
    uint256 previous = proposalCount();
    submitProposal@withrevert(e, oid, expected, price, limit, expiry, committed);
    bool success = !lastReverted;
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, proposalCount());
    assert success => committed.feeRecipient == recipient && committed.assetPolicyVersion == av &&
        committed.paymentPolicyVersion == pv && committed.assetPolicyHash == ah && committed.paymentPolicyHash == ph;
    assert success => p.assetPolicyHash == ah && p.paymentPolicyHash == ph;
    assert success => to_mathint(proposalCount()) == to_mathint(previous) + 1 &&
        p.assetPolicyVersion == av && p.paymentPolicyVersion == pv &&
        p.feeRecipient == recipient && p.offerId == oid && p.maxFee == limit &&
        p.price == price && p.expiry == expiry && p.buyer == e.msg.sender &&
        p.status == SecondaryMarket.Status.Open;
}

// SPEC 3.1/3.3/4.3 Replay e termos existentes imutáveis em qualquer método.
rule committedTermsImmutable(method f, env e, calldataarg args, uint256 pid) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, pid);
    require p.buyer != 0 && pid > 0 && pid <= proposalCount();
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    require o.seller != 0 && p.offerId > 0 && p.offerId <= offerCount();
    bytes32 commitment = termsHash(e, pid);
    f@withrevert(e, args);
    SecondaryMarket.Proposal postP;
    SecondaryMarket.Status postPs;
    (postP, postPs) = getProposal(e, pid);
    SecondaryMarket.Offer postO;
    SecondaryMarket.Status postOs;
    (postO, postOs) = getOffer(e, p.offerId);
    assert sameProposalTerms(p, postP) && sameOfferTerms(o, postO);
    assert termsHash(e, pid) == commitment;
    assert p.status == SecondaryMarket.Status.Executed => postP.status == p.status;
    assert o.status == SecondaryMarket.Status.Executed => postO.status == o.status;
}

// SPEC 3.3/4.3 Replay: o compromisso vincula os campos usados no aceite.
rule termsCommitmentEncoding(env e, uint256 id) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, id);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    bytes32 offerCommitment = encoding.offer(e, currentContract, p.offerId, o.seller, o.asset,
        o.quantity, o.askPrice, o.expiry);
    assert offerHash(e, p.offerId) == offerCommitment;
    assert termsHash(e, id) == encoding.proposal(offerCommitment, id, p.buyer, p.price, p.maxFee,
        p.expiry, p.feeRecipient, p.assetPolicyVersion, p.paymentPolicyVersion, p.assetPolicyHash, p.paymentPolicyHash);
}

// SPEC 3.1/3.2/3.3/4.3 Atomicidade, conservação, consumo e tarifa.
// watched é universal: também cobre contas que não participam da operação.
rule acceptIsAtomic(env e, uint256 pid, bytes32 expected, address watched, address operator) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, pid);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    require o.asset == assetToken && paymentToken() == brl;
    require assetToken.decimals() == 2;
    requireInvariant nominalFeeCapped();
    uint32 av = assetToken.policyVersion();
    uint32 pv = brl.policyVersion();
    bytes32 ah = assetToken.policyHash();
    bytes32 ph = brl.policyHash();
    uint16 rate = feeBps();
    bool live = !paused() && isListed(assetToken);
    uint256 assetBalance = assetToken.balanceOf(watched);
    uint256 brlBalance = brl.balanceOf(watched);
    uint256 assetAllowance = assetToken.allowance(watched, operator);
    uint256 brlAllowance = brl.allowance(watched, operator);
    uint256 assetSupply = assetToken.totalSupply();
    uint256 brlSupply = brl.totalSupply();
    bytes32 commitment = termsHash(e, pid);
    mathint gross = grossFor(o.quantity, p.price);
    mathint fee = feeFor(gross, rate);

    acceptProposal@withrevert(e, pid, expected);
    bool success = !lastReverted;
    SecondaryMarket.Proposal postP;
    SecondaryMarket.Status postPs;
    (postP, postPs) = getProposal(e, pid);
    SecondaryMarket.Offer postO;
    SecondaryMarket.Status postOs;
    (postO, postOs) = getOffer(e, p.offerId);
    assert assetToken.totalSupply() == assetSupply && brl.totalSupply() == brlSupply;
    assert sameProposalTerms(p, postP) && sameOfferTerms(o, postO) && termsHash(e, pid) == commitment;
    assert success => live && e.msg.sender == o.seller && p.buyer != 0 &&
        rawProposalStatus(e, p, o) == SecondaryMarket.Status.Open &&
        rawOfferStatus(e, o) == SecondaryMarket.Status.Open &&
        expected == commitment && p.assetPolicyVersion == av && p.paymentPolicyVersion == pv &&
        p.assetPolicyHash == ah && p.paymentPolicyHash == ph;
    assert success => fee <= p.maxFee && fee * 10000 <= gross * 200 &&
        postPs == SecondaryMarket.Status.Executed && postOs == SecondaryMarket.Status.Executed;
    assert to_mathint(assetToken.balanceOf(watched)) == to_mathint(assetBalance) +
        (success && watched == p.buyer ? to_mathint(o.quantity) : 0) -
        (success && watched == o.seller ? to_mathint(o.quantity) : 0);
    assert to_mathint(brl.balanceOf(watched)) == to_mathint(brlBalance) +
        (success && watched == o.seller ? gross : 0) +
        (success && watched == p.feeRecipient ? fee : 0) -
        (success && watched == p.buyer ? gross + fee : 0);
    assert to_mathint(assetToken.allowance(watched, operator)) ==
        spend(assetAllowance, success && operator == currentContract && watched == o.seller ? to_mathint(o.quantity) : 0);
    assert to_mathint(brl.allowance(watched, operator)) ==
        spend(brlAllowance, success && operator == currentContract && watched == p.buyer ? gross + fee : 0);
    assert !success => postP.status == p.status && postO.status == o.status && postPs == ps && postOs == os;
}

// SPEC 3.3/4.3 Replay do mesmo aceite e da proposta concorrente.
rule competingProposalCannotConsumeSameOffer(env e, uint256 first, uint256 second) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, first);
    SecondaryMarket.Proposal q;
    SecondaryMarket.Status qs;
    (q, qs) = getProposal(e, second);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    require o.asset == assetToken && paymentToken() == brl;
    require first != second && p.offerId == q.offerId &&
        ps == SecondaryMarket.Status.Open && qs == SecondaryMarket.Status.Open;
    bytes32 firstTerms = termsHash(e, first);
    bytes32 secondTerms = termsHash(e, second);
    require e.msg.value == 0;
    storage initial = lastStorage;
    acceptProposal@withrevert(e, second, secondTerms) at initial;
    require !lastReverted;
    acceptProposal(e, first, firstTerms) at initial;
    storage settled = lastStorage;
    acceptProposal@withrevert(e, first, firstTerms) at settled;
    assert lastReverted;
    acceptProposal@withrevert(e, second, secondTerms) at settled;
    assert lastReverted;
}

// SPEC 3.3/4.3 Sem custódia: cada método preserva saldo zero no fluxo de mercado
// com os dois tokens reais e apenas o ativo da cena na listagem.
rule marketDoesNotTakeCustody(env e, uint256 id, bytes32 expected) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, id);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    requireInvariant wellFormedOffer(e, p.offerId);
    requireInvariant wellFormedProposal(e, id);
    require o.asset == assetToken && paymentToken() == brl && assetToken.decimals() == 2;
    require assetToken.balanceOf(currentContract) == 0 && brl.balanceOf(currentContract) == 0;
    acceptProposal@withrevert(e, id, expected);
    assert assetToken.balanceOf(currentContract) == 0 && brl.balanceOf(currentContract) == 0;
}

// SPEC 3.3/4.3 Sem custódia: outras operações do mercado não movimentam os tokens.
rule onlySettlementMovesSceneTokens(method f, env e, calldataarg args, address holder) {
    require f.selector != sig:acceptProposal(uint256,bytes32).selector;
    uint256 assetBalance = assetToken.balanceOf(holder);
    uint256 paymentBalance = brl.balanceOf(holder);
    f@withrevert(e, args);
    assert assetToken.balanceOf(holder) == assetBalance && brl.balanceOf(holder) == paymentBalance;
}

// SPEC 3.3/4.3 Governança: todos os setters e pausa/despausa.
rule marketGovernance(env e, address target, uint16 rate, bool listed) {
    require e.msg.value == 0;
    bool fees = hasRole(FEE_ADMIN_ROLE(), e.msg.sender);
    bool admin = hasRole(MARKET_ADMIN_ROLE(), e.msg.sender);
    setFeeBps@withrevert(e, rate);
    bool rateSet = !lastReverted;
    assert rateSet <=> fees && rate <= 200;
    assert rateSet => feeBps() == rate;
    setFeeRecipient@withrevert(e, target);
    bool recipientSet = !lastReverted;
    assert recipientSet <=> fees && target != 0 && target != currentContract;
    assert recipientSet => feeRecipient() == target;
    bool eligible = encoding.listable(paymentToken(), target, currentContract, currencyCodeHash());
    setAssetListed@withrevert(e, target, listed);
    bool listingSet = !lastReverted;
    assert listingSet <=> admin && (!listed || eligible);
    assert listingSet => isListed(target) == listed;
    pause@withrevert(e);
    bool didPause = !lastReverted;
    assert didPause <=> admin;
    assert didPause => paused();
    unpause@withrevert(e);
    bool didUnpause = !lastReverted;
    assert didUnpause <=> admin;
    assert didUnpause => !paused();
}

// SPEC 3.3/4.3 Autorização e replay: cancelamentos exigem autoria, estado e hash.
rule cancellationAuthority(env e, uint256 id, bytes32 expected, bool offer) {
    require e.msg.value == 0;
    requireInvariant marketCallBoundary();
    if (offer) {
        SecondaryMarket.Offer o;
        SecondaryMarket.Status os;
        (o, os) = getOffer(e, id);
        bool allowed = o.seller != 0 && e.msg.sender == o.seller &&
            rawOfferStatus(e, o) == SecondaryMarket.Status.Open && expected == offerHash(e, id);
        cancelOffer@withrevert(e, id, expected);
        bool success = !lastReverted;
        SecondaryMarket.Offer post;
        SecondaryMarket.Status status;
        (post, status) = getOffer(e, id);
        assert success <=> allowed;
        assert sameOfferTerms(o, post);
        assert post.status == (success ? SecondaryMarket.Status.Cancelled : o.status);
    } else {
        SecondaryMarket.Proposal p;
        SecondaryMarket.Status ps;
        (p, ps) = getProposal(e, id);
        SecondaryMarket.Offer o;
        SecondaryMarket.Status os;
        (o, os) = getOffer(e, p.offerId);
        bool allowed = p.buyer != 0 && e.msg.sender == p.buyer &&
            rawProposalStatus(e, p, o) == SecondaryMarket.Status.Open && expected == termsHash(e, id);
        cancelProposal@withrevert(e, id, expected);
        bool success = !lastReverted;
        SecondaryMarket.Proposal post;
        SecondaryMarket.Status status;
        (post, status) = getProposal(e, id);
        assert success <=> allowed;
        assert sameProposalTerms(p, post);
        assert post.status == (success ? SecondaryMarket.Status.Cancelled : p.status);
    }
}

// SPEC 3.3/4.3/10.2: fluxo explícito de publicação e captura antes do aceite.
rule reachPublishedProposal(env seller, env buyer, uint128 qty, uint128 price, uint128 limit, uint64 expiry) {
    requireInvariant nominalFeeCapped();
    requireInvariant treasuryNotMarket();
    require seller.block.timestamp == buyer.block.timestamp;
    uint256 oid = postOffer(seller, assetToken, qty, price, expiry);
    require offerFieldsValid(seller, oid);
    bytes32 hash = offerHash(buyer, oid);
    SecondaryMarket.ProposalCommitments committed = proposalCommitments(buyer, assetToken);
    uint256 pid = submitProposal(buyer, oid, hash, price, limit, expiry, committed);
    require proposalFieldsValid(buyer, pid);
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(buyer, pid);
    satisfy ps == SecondaryMarket.Status.Open && p.buyer == buyer.msg.sender && p.feeRecipient == feeRecipient();
}

// SPEC 3.3/4.3/10.2: testemunhas de aceite, saldo zero e tesouraria congelada.
rule reachSettlementWithFee(env seller, env admin, uint256 pid, address newTreasury) {
    requireInvariant wellFormedProposal(seller, pid);
    requireInvariant treasuryNotMarket();
    requireInvariant nominalFeeCapped();
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(seller, pid);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(seller, p.offerId);
    require o.asset == assetToken && paymentToken() == brl;
    require p.feeRecipient == feeRecipient() && newTreasury != p.feeRecipient;
    require assetToken.balanceOf(currentContract) == 0 && brl.balanceOf(currentContract) == 0;
    require feeBps() > 0;
    setFeeRecipient(admin, newTreasury);
    bytes32 commitment = termsHash(seller, pid);
    uint256 priorFeeBalance = brl.balanceOf(p.feeRecipient);
    acceptProposal@withrevert(seller, pid, commitment);
    bool success = !lastReverted;
    satisfy success && assetToken.balanceOf(currentContract) == 0 && brl.balanceOf(currentContract) == 0 &&
        brl.balanceOf(p.feeRecipient) > priorFeeBalance;
}

// SPEC 3.3/4.3/10.2: duas pernas e tesouraria intacta se a tarifa é zero.
rule reachSettlementWithoutFee(env seller, uint256 pid) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(seller, pid);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(seller, p.offerId);
    requireInvariant wellFormedProposal(seller, pid);
    require o.asset == assetToken && paymentToken() == brl && feeBps() == 0;
    uint256 previous = brl.balanceOf(p.feeRecipient);
    bytes32 commitment = termsHash(seller, pid);
    acceptProposal@withrevert(seller, pid, commitment);
    bool success = !lastReverted;
    satisfy success && brl.balanceOf(p.feeRecipient) == previous;
}

// SPEC 3.3/4.3/10.2: proposta concorrente alcançável e rejeitada após consumo.
rule reachCompetingProposal(env seller, uint256 first, uint256 second) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(seller, first);
    SecondaryMarket.Proposal q;
    SecondaryMarket.Status qs;
    (q, qs) = getProposal(seller, second);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(seller, p.offerId);
    require o.asset == assetToken && paymentToken() == brl;
    require first != second && p.offerId == q.offerId &&
        ps == SecondaryMarket.Status.Open && qs == SecondaryMarket.Status.Open;
    bytes32 firstTerms = termsHash(seller, first);
    bytes32 secondTerms = termsHash(seller, second);
    require seller.msg.value == 0;
    storage initial = lastStorage;
    acceptProposal@withrevert(seller, second, secondTerms) at initial;
    bool secondWasLiquidable = !lastReverted;
    acceptProposal(seller, first, firstTerms) at initial;
    acceptProposal@withrevert(seller, second, secondTerms);
    satisfy secondWasLiquidable && lastReverted;
}

// SPEC 3.3/4.3/10.2: tentativa reverte ao falhar o compromisso.
rule reachRejectedCommitment(env e, uint256 pid, bytes32 incorrect) {
    require incorrect != termsHash(e, pid);
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, pid);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    require e.msg.sender == o.seller && ps == SecondaryMarket.Status.Open && o.asset == assetToken;
    require e.msg.value == 0;
    bytes32 correct = termsHash(e, pid);
    storage initial = lastStorage;
    acceptProposal@withrevert(e, pid, correct) at initial;
    bool control = !lastReverted;
    acceptProposal@withrevert(e, pid, incorrect) at initial;
    assert control => lastReverted;
    satisfy control && lastReverted;
}

// SPEC 3.3/4.3/10.2: operações privilegiadas são habilitáveis.
rule reachMarketGovernance(env e, address treasury) {
    setFeeBps(e, 200);
    setFeeRecipient(e, treasury);
    registry.permanentlyExclude(e, currentContract);
    setAssetListed(e, assetToken, true);
    pause(e);
    require paused();
    unpause(e);
    satisfy feeBps() == 200 && feeRecipient() == treasury && isListed(assetToken) && !paused();
}

// SPEC 3.3/4.3/10.2: cancelamentos habilitados sob pausa.
rule reachCancellation(env seller, env buyer, uint256 pid) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(buyer, pid);
    require paused() && ps == SecondaryMarket.Status.Open;
    bytes32 ph = termsHash(buyer, pid);
    bytes32 oh = offerHash(seller, p.offerId);
    cancelProposal(buyer, pid, ph);
    cancelOffer(seller, p.offerId, oh);
    SecondaryMarket.Proposal afterP;
    SecondaryMarket.Status status;
    (afterP, status) = getProposal(buyer, pid);
    SecondaryMarket.Offer afterO;
    SecondaryMarket.Status offerState;
    (afterO, offerState) = getOffer(seller, p.offerId);
    satisfy status == SecondaryMarket.Status.Cancelled && offerState == SecondaryMarket.Status.Cancelled;
}

definition maxMarketUint() returns mathint = 115792089237316195423570985008687907853269984665640564039457584007913129639935;
definition maxGross() returns mathint = 340282366920938463463374607431768211455;
definition spend(uint256 prior, mathint amount) returns mathint =
    to_mathint(prior) == maxMarketUint() ? maxMarketUint() : to_mathint(prior) - amount;
definition grossFor(uint128 quantity, uint128 price) returns mathint = (to_mathint(quantity) * price + 99) / 100;
definition feeFor(mathint gross, uint16 rate) returns mathint = (gross * rate + 9999) / 10000;
definition futureWithinTTL(env e, uint64 expiry) returns bool =
    expiry > e.block.timestamp && to_mathint(expiry) <= to_mathint(e.block.timestamp) + 7776000;
definition rawOfferStatus(env e, SecondaryMarket.Offer o) returns SecondaryMarket.Status =
    o.status == SecondaryMarket.Status.Open && e.block.timestamp >= o.expiry ?
        SecondaryMarket.Status.Expired : o.status;
definition rawProposalStatus(env e, SecondaryMarket.Proposal p, SecondaryMarket.Offer o)
    returns SecondaryMarket.Status =
    p.status != SecondaryMarket.Status.Open ? p.status :
        e.block.timestamp >= p.expiry ? SecondaryMarket.Status.Expired :
        rawOfferStatus(e, o) != SecondaryMarket.Status.Open ? SecondaryMarket.Status.Void : SecondaryMarket.Status.Open;

// OZ ReentrancyGuard uses this fixed storage slot in the pinned version.
ghost bool entered { init_state axiom !entered; }

hook Sstore (slot 0x9b779b17422d0df92223018b32b4d1fa46e071723d6817e2486d003becc55f00) uint256 guard {
    entered = guard == 2;
}

hook Sload uint256 guard (slot 0x9b779b17422d0df92223018b32b4d1fa46e071723d6817e2486d003becc55f00) {
    require entered == (guard == 2);
}

invariant marketCallBoundary()
    !entered;

rule rawFieldsDetermineStatus(env e, uint256 oid, uint256 pid) {
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, oid);
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, pid);
    SecondaryMarket.Offer linkedOffer;
    SecondaryMarket.Status linkedStatus;
    (linkedOffer, linkedStatus) = getOffer(e, p.offerId);
    assert os == rawOfferStatus(e, o) && offerStatus(e, oid) == rawOfferStatus(e, o);
    assert ps == rawProposalStatus(e, p, linkedOffer) &&
        proposalStatus(e, pid) == rawProposalStatus(e, p, linkedOffer);
}

rule postingGuardsAndFreshSlot(env e, uint128 quantity, uint128 price, uint64 expiry) {
    require e.msg.sender != 0 && e.msg.value == 0 && assetToken.decimals() == 2;
    requireInvariant marketCallBoundary();
    uint256 count = offerCount();
    require to_mathint(count) < maxMarketUint();
    uint256 nextId = assert_uint256(to_mathint(count) + 1);
    requireInvariant wellFormedOffer(e, nextId);
    SecondaryMarket.Offer pre;
    SecondaryMarket.Status ps;
    (pre, ps) = getOffer(e, nextId);
    bool expected = !paused() && isListed(assetToken) && quantity > 0 && price > 0 &&
        futureWithinTTL(e, expiry) && grossFor(quantity, price) <= maxGross();
    uint256 id = postOffer@withrevert(e, assetToken, quantity, price, expiry);
    bool success = !lastReverted;
    SecondaryMarket.Offer post;
    SecondaryMarket.Status status;
    (post, status) = getOffer(e, nextId);
    assert success <=> expected;
    assert success => pre.seller == 0 && offerCount() == nextId && id == nextId &&
        post.seller == e.msg.sender && post.asset == assetToken && post.expiry == expiry &&
        post.quantity == quantity && post.askPrice == price && post.status == SecondaryMarket.Status.Open;
    assert !success => offerCount() == count && sameOfferTerms(pre, post) && post.status == pre.status;
}

rule proposalGuardsAndFreshSlot(env e, uint256 oid, bytes32 hash, uint128 price, uint128 maxFee, uint64 expiry,
    SecondaryMarket.ProposalCommitments committed) {
    require e.msg.sender != 0 && e.msg.value == 0 && assetToken.decimals() == 2 && paymentToken() == brl;
    requireInvariant marketCallBoundary();
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, oid);
    require o.asset == assetToken;
    uint256 count = proposalCount();
    require to_mathint(count) < maxMarketUint();
    uint256 nextId = assert_uint256(to_mathint(count) + 1);
    requireInvariant wellFormedProposal(e, nextId);
    SecondaryMarket.Proposal pre;
    SecondaryMarket.Status ps;
    (pre, ps) = getProposal(e, nextId);
    address treasury = feeRecipient();
    bool offerAllows = !paused() && o.seller != 0 && rawOfferStatus(e, o) == SecondaryMarket.Status.Open &&
        hash == offerHash(e, oid) && e.msg.sender != o.seller && treasury != e.msg.sender &&
        treasury != o.seller && price >= o.askPrice && futureWithinTTL(e, expiry) && grossFor(o.quantity, price) <= maxGross();
    mathint gross = grossFor(o.quantity, price);
    bool expected = offerAllows && committed.feeRecipient == treasury &&
        committed.assetPolicyVersion == assetToken.policyVersion() && committed.paymentPolicyVersion == brl.policyVersion() &&
        committed.assetPolicyHash == assetToken.policyHash() && committed.paymentPolicyHash == brl.policyHash() &&
        feeFor(gross, feeBps()) * 10000 <= gross * 200;
    uint256 id = submitProposal@withrevert(e, oid, hash, price, maxFee, expiry, committed);
    bool success = !lastReverted;
    SecondaryMarket.Proposal post;
    SecondaryMarket.Status status;
    (post, status) = getProposal(e, nextId);
    assert success <=> expected;
    assert success => pre.buyer == 0 && id == nextId && proposalCount() == nextId &&
        post.buyer == e.msg.sender && post.status == SecondaryMarket.Status.Open;
    assert !success => proposalCount() == count && sameProposalTerms(pre, post) && pre.status == post.status;
}

rule cancellationPreventsConsumption(env seller, env buyer, uint256 pid, bool cancelSale) {
    require seller.msg.value == 0 && buyer.msg.value == 0;
    require seller.block.timestamp == buyer.block.timestamp;
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(seller, pid);
    require buyer.msg.sender == p.buyer && termsHash(seller, pid) == termsHash(buyer, pid);
    bytes32 hash = termsHash(seller, pid);
    bytes32 saleHash = offerHash(seller, p.offerId);
    storage initial = lastStorage;
    acceptProposal@withrevert(seller, pid, hash) at initial;
    bool control = !lastReverted;
    if (cancelSale) { cancelOffer(seller, p.offerId, saleHash) at initial; }
    else { cancelProposal(buyer, pid, hash) at initial; }
    acceptProposal@withrevert(seller, pid, hash);
    assert control => lastReverted;
    satisfy control && lastReverted;
}

rule quoteMatchesCeilings(env e, uint256 pid) {
    require e.msg.value == 0;
    requireInvariant nominalFeeCapped();
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, pid);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    require p.buyer == 0 || (o.asset == assetToken && assetToken.decimals() == 2);
    mathint gross = grossFor(o.quantity, p.price);
    mathint fee = feeFor(gross, feeBps());
    uint256 g;
    uint256 f;
    (g, f) = quote@withrevert(e, pid);
    bool success = !lastReverted;
    assert success <=> p.buyer != 0 && gross <= maxGross();
    assert success => to_mathint(g) == gross && to_mathint(f) == fee;
    assert success => f <= feeFor(gross, 200) && (f > 0 <=> gross > 0 && feeBps() > 0);
    satisfy success && g == 1 && feeBps() > 0 && f == 1 && to_mathint(f) * 10000 > to_mathint(g) * 200;
}

// As prévias individuais dos tokens têm especificações próprias.
function expectedLeg(env e, SecondaryMarket.Offer o, SecondaryMarket.Proposal p, uint256 gross, uint256 fee)
    returns (SecondaryMarket.Leg, CompliantToken.Reason) {
    bool assetOk;
    CompliantToken.Reason assetReason;
    (assetOk, assetReason) = assetToken.canTransferFrom(e, currentContract, o.seller, p.buyer, o.quantity);
    if (!assetOk) { return (SecondaryMarket.Leg.ASSET, assetReason); }
    bool paymentOk;
    CompliantToken.Reason paymentReason;
    (paymentOk, paymentReason) = brl.canTransferFrom(e, currentContract, p.buyer, o.seller, gross);
    if (!paymentOk) { return (SecondaryMarket.Leg.PAYMENT, paymentReason); }
    if (fee != 0) {
        bool feeOk;
        CompliantToken.Reason feeReason;
        (feeOk, feeReason) = brl.canTransferFrom(e, currentContract, p.buyer, p.feeRecipient, fee);
        if (!feeOk) { return (SecondaryMarket.Leg.FEE, feeReason); }
        mathint total = to_mathint(gross) + fee;
        if (total > brl.balanceOf(p.buyer)) { return (SecondaryMarket.Leg.FEE, CompliantToken.Reason.INSUFFICIENT_BALANCE); }
        if (total > brl.unlockedBalanceOf(e, p.buyer)) { return (SecondaryMarket.Leg.FEE, CompliantToken.Reason.LOCKUP_ACTIVE); }
        if (total > brl.allowance(p.buyer, currentContract)) { return (SecondaryMarket.Leg.FEE, CompliantToken.Reason.INSUFFICIENT_ALLOWANCE); }
    }
    return (SecondaryMarket.Leg.NONE, CompliantToken.Reason.OK);
}

rule previewSettlementMatchesLegs(env e, uint256 pid, bytes32 commitment) {
    require e.msg.value == 0;
    requireInvariant marketCallBoundary();
    requireInvariant nominalFeeCapped();
    requireInvariant wellFormedProposal(e, pid);
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, pid);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    require p.buyer == 0 || (paymentToken() == brl && o.asset == assetToken && assetToken.decimals() == 2);
    mathint gross = grossFor(o.quantity, p.price);
    mathint fee = feeFor(gross, feeBps());
    bool ok;
    SecondaryMarket.Leg leg;
    CompliantToken.Reason reason;
    uint256 g;
    uint256 f;
    (ok, leg, reason, g, f) = previewSettlement@withrevert(e, pid);
    bool readable = !lastReverted;
    assert readable <=> p.buyer != 0 && gross <= maxGross();
    if (readable && gross <= maxGross()) {
        SecondaryMarket.Leg expected;
        CompliantToken.Reason why;
        (expected, why) = expectedLeg(e, o, p, assert_uint256(gross), assert_uint256(fee));
        assert to_mathint(g) == gross && to_mathint(f) == fee;
        assert leg == expected && reason == why && ok == (expected == SecondaryMarket.Leg.NONE);
    }
    bool orderAllowed = p.buyer != 0 && !paused() && isListed(o.asset) && e.msg.sender == o.seller &&
        rawProposalStatus(e, p, o) == SecondaryMarket.Status.Open && commitment == termsHash(e, pid) &&
        p.assetPolicyVersion == assetToken.policyVersion() && p.paymentPolicyVersion == brl.policyVersion() &&
        p.assetPolicyHash == assetToken.policyHash() && p.paymentPolicyHash == brl.policyHash() &&
        fee <= p.maxFee && fee * 10000 <= gross * 200;
    acceptProposal@withrevert(e, pid, commitment);
    assert !lastReverted <=> readable && ok && orderAllowed;
}

invariant marketRoleIdsDistinct()
    FEE_ADMIN_ROLE() != DEFAULT_ADMIN_ROLE() && MARKET_ADMIN_ROLE() != DEFAULT_ADMIN_ROLE() &&
    FEE_ADMIN_ROLE() != MARKET_ADMIN_ROLE();

rule marketGovernanceRoutes(method f, env e, calldataarg args, address asset) {
    bool admin = hasRole(MARKET_ADMIN_ROLE(), e.msg.sender);
    bool feeAdmin = hasRole(FEE_ADMIN_ROLE(), e.msg.sender);
    bool wasPaused = paused();
    bool wasListed = isListed(asset);
    uint16 oldRate = feeBps();
    address oldRecipient = feeRecipient();
    f@withrevert(e, args);
    bool success = !lastReverted;
    assert paused() != wasPaused => success && admin &&
        (f.selector == sig:pause().selector || f.selector == sig:unpause().selector);
    assert isListed(asset) != wasListed => success && admin && f.selector == sig:setAssetListed(address,bool).selector;
    assert feeBps() != oldRate => success && feeAdmin && f.selector == sig:setFeeBps(uint16).selector;
    assert feeRecipient() != oldRecipient => success && feeAdmin && f.selector == sig:setFeeRecipient(address).selector;
}

rule credentialChangesPreserveSceneBalances(env registrar, address subject, uint8 group, uint64 expiry, address watched) {
    uint256 assetBefore = assetToken.balanceOf(watched);
    uint256 paymentBefore = brl.balanceOf(watched);
    registry.issue@withrevert(registrar, subject, group, expiry);
    assert assetToken.balanceOf(watched) == assetBefore && brl.balanceOf(watched) == paymentBefore;
    registry.revoke@withrevert(registrar, subject);
    assert assetToken.balanceOf(watched) == assetBefore && brl.balanceOf(watched) == paymentBefore;
}
