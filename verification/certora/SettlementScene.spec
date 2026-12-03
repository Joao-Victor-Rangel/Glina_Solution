import "AccessControl.spec";

using FaultAsset as asset;
using FaultPayment as payment;
using SettlementTrace as observer;

methods {
    function isListed(address) external returns (bool) envfree;
    function MARKET_ADMIN_ROLE() external returns (bytes32) envfree;
    function currencyCodeHash() external returns (bytes32) envfree;
    function observer.canonicalCurrencyCodeHash() external returns (bytes32) envfree;
    function observer.runtimeCodeHash(address) external returns (bytes32) envfree;
    function proposalCommitments(address) external returns (SecondaryMarket.ProposalCommitments);
    function feeRecipient() external returns (address) envfree;
    function paymentToken() external returns (address) envfree;
    function getOffer(uint256) external returns (SecondaryMarket.Offer,SecondaryMarket.Status);
    function getProposal(uint256) external returns (SecondaryMarket.Proposal,SecondaryMarket.Status);
    function termsHash(uint256) external returns (bytes32);
    function offerHash(uint256) external returns (bytes32);
    function asset.actualBalance(address) external returns (uint256) envfree;
    function payment.actualBalance(address) external returns (uint256) envfree;
    function asset.allowance(address,address) external returns (uint256) envfree;
    function payment.allowance(address,address) external returns (uint256) envfree;
    function asset.totalSupply() external returns (uint256) envfree;
    function payment.totalSupply() external returns (uint256) envfree;
    function asset.fund(address,uint256) external;
    function payment.fund(address,uint256) external;
    function asset.configure(FaultAsset.Mode,address,address,uint256) external;
    function payment.configure(uint8) external;
    function asset.approve(address,uint256) external returns (bool);
    function payment.approve(address,uint256) external returns (bool);
    function _.policyVersion() external => DISPATCHER(false);
    function _.policyHash() external => DISPATCHER(false);
    function _.canTransferFrom(address,address,address,uint256) external => DISPATCHER(false);
    function _.balanceOf(address) external => DISPATCHER(false);
    function _.transferFrom(address,address,uint256) external => DISPATCHER(false);
    function _.unlockedBalanceOf(address) external => DISPATCHER(false);
    function _.allowance(address,address) external => DISPATCHER(false);
    function _.decimals() external => DISPATCHER(false);
    function _.currencyCode() external => DISPATCHER(false);
    function _.identity() external => DISPATCHER(false);
    function _.record(uint8) external => DISPATCHER(false);
    // SafeERC20 5.6.1 monta transferFrom em assembly e o seletor sai sem
    // resolução estática; os balanceOf de _move também chegam sem seletor
    // resolvido no relatório. Lista pessimista: endereço e seletor conhecidos
    // executam o código real; o resto mantém HAVOC_ECF, o mesmo padrão de AUTO.
    unresolved external in SecondaryMarket._ => DISPATCH [
        FaultAsset.transferFrom(address,address,uint256),
        FaultPayment.transferFrom(address,address,uint256),
        FaultAsset.balanceOf(address),
        FaultPayment.balanceOf(address)
    ] default HAVOC_ECF;
}

persistent ghost bool assetDelivered;
persistent ghost bool paymentDelivered;
persistent ghost bool feeDelivered;
persistent ghost bool paymentFailed;
persistent ghost bool feeFailed;

ghost mathint settledReceipts;
ghost bytes32 receiptOffer;
ghost bytes32 receiptProposal;

// Settled(uint256,uint256,address,address,address,uint256,uint256,uint256,uint256,address)
hook LOG4(uint256 offset, uint256 size, bytes32 topic, bytes32 offer, bytes32 proposal, bytes32 seller) {
    if (topic == to_bytes32(0x9f6b58029566fa1e4c23a2c8d7684a440d1662ef0b8322bc08a49ed329e79783)) {
        settledReceipts = settledReceipts + 1;
        receiptOffer = offer;
        receiptProposal = proposal;
    }
}

hook Sstore observer.mark uint8 point {
    assetDelivered = assetDelivered || point == 1;
    paymentDelivered = paymentDelivered || point == 2;
    feeDelivered = feeDelivered || point == 3;
    paymentFailed = paymentFailed || point == 4;
    feeFailed = feeFailed || point == 5;
}

function resetTrace() {
    assetDelivered = false;
    paymentDelivered = false;
    feeDelivered = false;
    paymentFailed = false;
    feeFailed = false;
    settledReceipts = 0;
}

// gross = 100, fee = 2. Each branch starts from the same funded order.
function openFundedOrder(env admin, env seller, env buyer, uint64 expiry, FaultAsset.Mode mode) returns uint256 {
    require admin.msg.value == 0 && seller.msg.value == 0 && buyer.msg.value == 0;
    require seller.block.timestamp == buyer.block.timestamp;
    require seller.msg.sender != 0 && buyer.msg.sender != 0 && seller.msg.sender != buyer.msg.sender;
    require paymentToken() == payment;
    // Fault-injection prestate for execution/rollback only. Production
    // admission is covered below and excludes this fixture.
    require isListed(asset);
    setFeeBps(admin, 200);
    unpause(admin);
    asset.fund(admin, seller.msg.sender, 100);
    payment.fund(admin, buyer.msg.sender, 102);
    asset.configure(admin, mode, seller.msg.sender, buyer.msg.sender, 100);
    asset.approve(seller, currentContract, 100);
    payment.approve(buyer, currentContract, 102);
    uint256 oid = postOffer(seller, asset, 100, 100, expiry);
    bytes32 commitment = offerHash(buyer, oid);
    SecondaryMarket.ProposalCommitments terms = proposalCommitments(buyer, asset);
    return submitProposal(buyer, oid, commitment, 100, 2, expiry, terms);
}

rule lateFailureRollsBack(env admin, env seller, env buyer, uint64 expiry, uint8 failAt,
    address watched, address operator) {
    require failAt == 2 || failAt == 3;
    uint256 pid = openFundedOrder(admin, seller, buyer, expiry, FaultAsset.Mode.Deliver);
    bytes32 expected = termsHash(seller, pid);
    SecondaryMarket.Proposal p;
    SecondaryMarket.Status ps;
    (p, ps) = getProposal(seller, pid);
    SecondaryMarket.Offer o;
    SecondaryMarket.Status os;
    (o, os) = getOffer(seller, p.offerId);
    uint256 aBalance = asset.actualBalance(watched);
    uint256 pBalance = payment.actualBalance(watched);
    uint256 aAllowance = asset.allowance(watched, operator);
    uint256 pAllowance = payment.allowance(watched, operator);
    uint256 aSupply = asset.totalSupply();
    uint256 pSupply = payment.totalSupply();
    storage initial = lastStorage;
    payment.configure(admin, 0) at initial;
    resetTrace();
    acceptProposal@withrevert(seller, pid, expected);
    bool control = !lastReverted && assetDelivered && paymentDelivered && feeDelivered;
    assert control => settledReceipts == 1 &&
        receiptOffer == to_bytes32(p.offerId) && receiptProposal == to_bytes32(pid);

    payment.configure(admin, failAt) at initial;
    resetTrace();
    acceptProposal@withrevert(seller, pid, expected);
    bool reverted = lastReverted;
    bool second = assetDelivered && paymentFailed && !paymentDelivered && !feeDelivered && !feeFailed;
    bool third = assetDelivered && paymentDelivered && feeFailed && !feeDelivered && !paymentFailed;
    assert control => reverted && (failAt == 2 ? second : third);
    assert second || third => reverted;
    assert reverted => asset.actualBalance(watched) == aBalance && payment.actualBalance(watched) == pBalance &&
        asset.allowance(watched, operator) == aAllowance && payment.allowance(watched, operator) == pAllowance &&
        asset.totalSupply() == aSupply && payment.totalSupply() == pSupply;
    SecondaryMarket.Proposal postP;
    SecondaryMarket.Status postPs;
    (postP, postPs) = getProposal(seller, pid);
    SecondaryMarket.Offer postO;
    SecondaryMarket.Status postOs;
    (postO, postOs) = getOffer(seller, p.offerId);
    assert reverted => postP.status == p.status && postO.status == o.status && postPs == ps && postOs == os &&
        termsHash(seller, pid) == expected && settledReceipts == 0;
    satisfy control && reverted && failAt == 2 && second;
    satisfy control && reverted && failAt == 3 && third;
}

rule rejectsHonestNoDelivery(env admin, env seller, env buyer, uint64 expiry) {
    uint256 pid = openFundedOrder(admin, seller, buyer, expiry, FaultAsset.Mode.NoMovement);
    bytes32 expected = termsHash(seller, pid);
    storage initial = lastStorage;
    asset.configure(admin, FaultAsset.Mode.Deliver, seller.msg.sender, buyer.msg.sender, 100) at initial;
    payment.configure(admin, 0);
    acceptProposal@withrevert(seller, pid, expected);
    bool control = !lastReverted;

    payment.configure(admin, 0) at initial;
    acceptProposal@withrevert(seller, pid, expected);
    assert control => lastReverted;
    satisfy control && lastReverted;
}

// SEC-1: mesmo com autorização de listagem e interface compatível,
// a implementação do fixture não pode entrar pela API de produção.
rule rejectsNonconformingAssetAtAdmission(env admin) {
    require admin.msg.value == 0 && hasRole(MARKET_ADMIN_ROLE(), admin.msg.sender);
    require currencyCodeHash() == observer.canonicalCurrencyCodeHash();
    require observer.runtimeCodeHash(asset) != observer.canonicalCurrencyCodeHash();
    require !isListed(asset);
    setAssetListed@withrevert(admin, asset, true);
    bool rejected = lastReverted;
    assert rejected && !isListed(asset);
    satisfy rejected;
}
