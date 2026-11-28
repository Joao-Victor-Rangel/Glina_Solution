import "AccessControl.spec";

using AssetCurrency as assetToken;
using PaymentCurrency as brl;
using MarketReference as encoding;

methods {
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
    function encoding.proposal(bytes32,uint256,address,uint128,uint128,uint64,address,uint32,uint32)
        external returns (bytes32) envfree;
    function quote(uint256) external returns (uint256,uint256);
    function assetToken.decimals() external returns (uint8) envfree;
    function assetToken.policyVersion() external returns (uint32) envfree;
    function brl.policyVersion() external returns (uint32) envfree;
    function assetToken.balanceOf(address) external returns (uint256) envfree;
    function brl.balanceOf(address) external returns (uint256) envfree;
    function assetToken.allowance(address,address) external returns (uint256) envfree;
    function brl.allowance(address,address) external returns (uint256) envfree;
    function assetToken.totalSupply() external returns (uint256) envfree;
    function brl.totalSupply() external returns (uint256) envfree;
    function _.policyVersion() external => DISPATCHER(false);
    function _.canTransferFrom(address,address,address,uint256) external => DISPATCHER(false);
    function _.balanceOf(address) external => DISPATCHER(false);
    function _.transferFrom(address,address,uint256) external => DISPATCHER(false);
    function _.unlockedBalanceOf(address) external => DISPATCHER(false);
    function _.allowance(address,address) external => DISPATCHER(false);
    function _.decimals() external => DISPATCHER(false);
    function _.currencyCode() external => DISPATCHER(false);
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
    a.assetPolicyVersion == b.assetPolicyVersion && a.paymentPolicyVersion == b.paymentPolicyVersion;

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
    { preserved { requireInvariant treasuryNotMarket(); } }

function proposalFieldsValid(env e, uint256 id) returns bool {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, id);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    return p.buyer == 0 || (id > 0 && id <= proposalCount() && o.seller != 0 &&
        o.seller != p.buyer && p.feeRecipient != 0 && p.feeRecipient != currentContract &&
        p.feeRecipient != p.buyer && p.feeRecipient != o.seller &&
        p.price >= o.askPrice && storedStatus(p.status));
}

// SPEC 3.3/4.3 Governança e congelamento: captura da proposta.
rule proposalCapturesTerms(env e, uint256 oid, bytes32 expected, uint128 price, uint128 limit, uint64 expiry) {
    SecondaryMarket.Offer o;
    SecondaryMarket.Status status;
    (o, status) = getOffer(e, oid);
    require o.asset == assetToken && paymentToken() == brl;
    uint32 av = assetToken.policyVersion();
    uint32 pv = brl.policyVersion();
    address recipient = feeRecipient();
    uint256 previous = proposalCount();
    submitProposal@withrevert(e, oid, expected, price, limit, expiry);
    bool success = !lastReverted;
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, proposalCount());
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
        p.expiry, p.feeRecipient, p.assetPolicyVersion, p.paymentPolicyVersion);
}

// SPEC 3.1/3.2/3.3/4.3 Atomicidade, conservação, consumo e tarifa.
// watched é universal: também cobre contas que não participam da operação.
rule acceptIsAtomic(env e, uint256 pid, bytes32 expected, address watched) {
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
    uint16 rate = feeBps();
    bool live = !paused() && isListed(assetToken);
    uint256 assetBalance = assetToken.balanceOf(watched);
    uint256 brlBalance = brl.balanceOf(watched);
    uint256 assetAllowance = assetToken.allowance(watched, currentContract);
    uint256 brlAllowance = brl.allowance(watched, currentContract);
    uint256 assetSupply = assetToken.totalSupply();
    uint256 brlSupply = brl.totalSupply();
    bytes32 commitment = termsHash(e, pid);
    mathint gross = (to_mathint(o.quantity) * p.price + 99) / 100;
    mathint fee = (gross * rate + 9999) / 10000;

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
        ps == SecondaryMarket.Status.Open && os == SecondaryMarket.Status.Open &&
        expected == commitment && p.assetPolicyVersion == av && p.paymentPolicyVersion == pv;
    assert success => fee <= p.maxFee && fee * 10000 <= gross * 200 + 9999 &&
        postPs == SecondaryMarket.Status.Executed && postOs == SecondaryMarket.Status.Executed;
    assert to_mathint(assetToken.balanceOf(watched)) == to_mathint(assetBalance) +
        (success && watched == p.buyer ? to_mathint(o.quantity) : 0) -
        (success && watched == o.seller ? to_mathint(o.quantity) : 0);
    assert to_mathint(brl.balanceOf(watched)) == to_mathint(brlBalance) +
        (success && watched == o.seller ? gross : 0) +
        (success && watched == p.feeRecipient ? fee : 0) -
        (success && watched == p.buyer ? gross + fee : 0);
    assert !success =>
        assetToken.allowance(watched, currentContract) == assetAllowance &&
        brl.allowance(watched, currentContract) == brlAllowance &&
        postP.status == p.status && postO.status == o.status && postPs == ps && postOs == os;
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
    acceptProposal(e, first, firstTerms);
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
    setAssetListed@withrevert(e, target, listed);
    bool listingSet = !lastReverted;
    assert listingSet => admin && isListed(target) == listed;
    assert admin && !listed => listingSet;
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
    if (offer) {
        SecondaryMarket.Offer o;
        SecondaryMarket.Status os;
        (o, os) = getOffer(e, id);
        bool allowed = o.seller != 0 && e.msg.sender == o.seller &&
            os == SecondaryMarket.Status.Open && expected == offerHash(e, id);
        cancelOffer@withrevert(e, id, expected);
        assert !lastReverted <=> allowed;
    } else {
        SecondaryMarket.Proposal p;
        SecondaryMarket.Status ps;
        (p, ps) = getProposal(e, id);
        bool allowed = p.buyer != 0 && e.msg.sender == p.buyer &&
            ps == SecondaryMarket.Status.Open && expected == termsHash(e, id);
        cancelProposal@withrevert(e, id, expected);
        assert !lastReverted <=> allowed;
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
    uint256 pid = submitProposal(buyer, oid, hash, price, limit, expiry);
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
    acceptProposal(seller, first, firstTerms);
    acceptProposal@withrevert(seller, second, secondTerms);
    satisfy lastReverted;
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
    acceptProposal@withrevert(e, pid, incorrect);
    satisfy lastReverted;
}

// SPEC 3.3/4.3/10.2: operações privilegiadas são habilitáveis.
rule reachMarketGovernance(env e, address treasury) {
    setFeeBps(e, 200);
    setFeeRecipient(e, treasury);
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
    satisfy status == SecondaryMarket.Status.Cancelled;
}
