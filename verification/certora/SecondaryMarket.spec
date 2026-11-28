// Cena com ativo e pagamento concretos, dois contratos independentes. Não executado.
using AssetCurrency as assetToken;
using PaymentCurrency as brl;

methods {
    function paymentToken() external returns (address) envfree;
    function feeBps() external returns (uint16) envfree;
    function feeRecipient() external returns (address) envfree;
    function FEE_ADMIN_ROLE() external returns (bytes32) envfree;
    function MARKET_ADMIN_ROLE() external returns (bytes32) envfree;
    function hasRole(bytes32,address) external returns (bool) envfree;
    function paused() external returns (bool) envfree;
    function isListed(address) external returns (bool) envfree;
    function offerCount() external returns (uint256) envfree;
    function proposalCount() external returns (uint256) envfree;
    function getOffer(uint256) external returns (SecondaryMarket.Offer,SecondaryMarket.Status);
    function getProposal(uint256) external returns (SecondaryMarket.Proposal,SecondaryMarket.Status);
    function offerHash(uint256) external returns (bytes32);
    function termsHash(uint256) external returns (bytes32);
    function quote(uint256) external returns (uint256,uint256);
    function assetToken.policyVersion() external returns (uint32) envfree;
    function brl.policyVersion() external returns (uint32) envfree;
    function assetToken.balanceOf(address) external returns (uint256) envfree;
    function brl.balanceOf(address) external returns (uint256) envfree;
    function assetToken.allowance(address,address) external returns (uint256) envfree;
    function brl.allowance(address,address) external returns (uint256) envfree;
    function assetToken.totalSupply() external returns (uint256) envfree;
    function brl.totalSupply() external returns (uint256) envfree;
    function _.policyVersion() external => DISPATCHER(true);
    function _.canTransferFrom(address,address,address,uint256) external => DISPATCHER(true);
    function _.balanceOf(address) external => DISPATCHER(true);
    function _.transferFrom(address,address,uint256) external => DISPATCHER(true);
    function _.unlockedBalanceOf(address) external => DISPATCHER(true);
    function _.allowance(address,address) external => DISPATCHER(true);
    function _.decimals() external => DISPATCHER(true);
}

invariant nominalFeeCapped()
    feeBps() <= 200;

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
        p.feeRecipient == recipient && p.offerId == oid && p.maxFee == limit;
    satisfy success;
}

rule committedTermsImmutable(method f, env e, calldataarg args, uint256 pid) {
    require pid > 0 && pid <= proposalCount();
    bytes32 commitment = termsHash(e, pid);
    f(e, args);
    assert termsHash(e, pid) == commitment;
}

rule acceptIsAtomic(env e, uint256 pid, bytes32 expected) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, pid);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(e, p.offerId);
    require p.buyer != 0 && o.asset == assetToken && paymentToken() == brl;
    require o.seller != p.buyer && o.seller != p.feeRecipient && p.buyer != p.feeRecipient;
    uint256 qty = o.quantity;
    uint256 gross;
    uint256 fee;
    (gross, fee) = quote(e, pid);
    uint32 av = assetToken.policyVersion();
    uint32 pv = brl.policyVersion();
    uint256 sellerAsset = assetToken.balanceOf(o.seller);
    uint256 ab = assetToken.balanceOf(p.buyer);
    uint256 bb = brl.balanceOf(p.buyer);
    uint256 bs = brl.balanceOf(o.seller);
    uint256 bt = brl.balanceOf(p.feeRecipient);
    uint256 aa = assetToken.allowance(o.seller, currentContract);
    uint256 ba = brl.allowance(p.buyer, currentContract);
    uint256 sa = assetToken.totalSupply();
    uint256 sb = brl.totalSupply();
    bytes32 terms = termsHash(e, pid);
    acceptProposal@withrevert(e, pid, expected);
    bool success = !lastReverted;
    SecondaryMarket.Proposal pAfter;
    SecondaryMarket.Status psAfter;
    (pAfter, psAfter) = getProposal(e, pid);
    SecondaryMarket.Offer oAfter;
    SecondaryMarket.Status osAfter;
    (oAfter, osAfter) = getOffer(e, p.offerId);
    assert assetToken.totalSupply() == sa && brl.totalSupply() == sb;
    assert success => p.assetPolicyVersion == av && p.paymentPolicyVersion == pv &&
        fee <= p.maxFee && to_mathint(fee) * 10000 <= to_mathint(gross) * 200 + 9999 && expected == terms;
    assert success =>
        to_mathint(assetToken.balanceOf(o.seller)) == to_mathint(sellerAsset) - qty &&
        to_mathint(assetToken.balanceOf(p.buyer)) == to_mathint(ab) + qty &&
        to_mathint(brl.balanceOf(p.buyer)) == to_mathint(bb) - gross - fee &&
        to_mathint(brl.balanceOf(o.seller)) == to_mathint(bs) + gross &&
        to_mathint(brl.balanceOf(p.feeRecipient)) == to_mathint(bt) + fee;
    assert !success =>
        assetToken.balanceOf(o.seller) == sellerAsset && assetToken.balanceOf(p.buyer) == ab &&
        brl.balanceOf(p.buyer) == bb && brl.balanceOf(o.seller) == bs && brl.balanceOf(p.feeRecipient) == bt &&
        assetToken.allowance(o.seller, currentContract) == aa && brl.allowance(p.buyer, currentContract) == ba &&
        psAfter == ps && osAfter == os && termsHash(e, pid) == terms;
    satisfy success && fee > 0;
    satisfy !success;
    require success;
    acceptProposal@withrevert(e, pid, terms);
    assert lastReverted;
}

rule competingProposalCannotConsumeSameOffer(env e, uint256 first, uint256 second) {
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(e, first);
    SecondaryMarket.Proposal q;
    SecondaryMarket.Status qs;
    (q, qs) = getProposal(e, second);
    require first != second && p.buyer != 0 && q.buyer != 0 && p.offerId == q.offerId;
    bytes32 firstTerms = termsHash(e, first);
    bytes32 secondTerms = termsHash(e, second);
    acceptProposal(e, first, firstTerms);
    acceptProposal@withrevert(e, second, secondTerms);
    assert lastReverted;
}

rule marketGovernance(env e, address target, uint16 rate, bool listed) {
    bool fees = hasRole(FEE_ADMIN_ROLE(), e.msg.sender);
    bool admin = hasRole(MARKET_ADMIN_ROLE(), e.msg.sender);
    setFeeBps@withrevert(e, rate);
    assert !lastReverted => fees && rate <= 200;
    setFeeRecipient@withrevert(e, target);
    assert !lastReverted => fees && target != 0 && target != currentContract;
    setAssetListed@withrevert(e, target, listed);
    assert !lastReverted => admin && isListed(target) == listed;
    pause@withrevert(e);
    assert !lastReverted => admin && paused();
    unpause@withrevert(e);
    assert !lastReverted => admin && !paused();
}
