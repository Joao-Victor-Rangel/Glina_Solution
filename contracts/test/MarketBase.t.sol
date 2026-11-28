// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {GlinaBase} from "./Base.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {TokenizedCurrency} from "../src/TokenizedCurrency.sol";
import {SecondaryMarket} from "../src/SecondaryMarket.sol";

/// @dev Cenario do mercado secundario (R03): EUR ficticio como ativo, BRL
///      ficticio como pagamento, tarifa de 1% para a tesouraria.
abstract contract MarketBase is GlinaBase {
    uint16 internal constant FEE_BPS = 100; // 1,00%
    uint256 internal constant EUR_ALICE = 100_000; // 1.000,00 EUR
    uint256 internal constant BRL_BOB = 1_000_000; // 10.000,00 BRL
    uint64 internal constant TTL = 1 days;

    TokenizedCurrency internal brl;
    SecondaryMarket internal market;
    SecondaryMarket.ProposalCommitments internal initialCommitments;
    address internal treasury = makeAddr("tesouraria");

    function setUp() public virtual override {
        super.setUp();
        vm.prank(gestor);
        id.issue(treasury, GROUP_A, T0 + 365 days);

        brl = _deployBrl();

        vm.startPrank(gestor);
        market = new SecondaryMarket(brl, gestor, treasury, FEE_BPS);
        id.permanentlyExclude(address(market));
        market.setAssetListed(eur, true);
        initialCommitments = market.proposalCommitments(eur);
        eur.issue(alice, EUR_ALICE);
        vm.stopPrank();

        _issueBrl(bob, BRL_BOB);
    }

    /// @dev Reserva atestada do BRL de teste: 1 bilhao de BRL em centavos.
    uint256 internal constant BRL_RESERVE = 1_000_000_000_00;

    /// @dev Unico ponto de deploy do BRL de teste. Desde R10 a emissao de
    ///      moeda exige lastro: o BRL e ligado ao oraculo do cenario aqui.
    function _deployBrl() internal virtual returns (TokenizedCurrency t) {
        vm.prank(gestor);
        t = new TokenizedCurrency(
            "Real Tokenizado Glina (ficticio)",
            "gBRL",
            "BRL",
            id,
            gestor,
            CompliantToken.Policy({
                maxBalance: 0,
                allowedGroups: (uint256(1) << GROUP_A) | (uint256(1) << GROUP_B),
                lockupSeconds: 0
            })
        );
        _connectReserve(t, BRL_RESERVE);
    }

    function _issueBrl(address to, uint256 amount) internal virtual {
        vm.prank(gestor);
        brl.issue(to, amount);
    }

    function _issueEur(address to, uint256 amount) internal {
        vm.prank(gestor);
        eur.issue(to, amount);
    }

    function _post(address seller, uint128 qty, uint128 ask) internal returns (uint256 offerId) {
        vm.prank(seller);
        offerId = market.postOffer(eur, qty, ask, uint64(block.timestamp) + TTL);
    }

    function _propose(address buyer, uint256 offerId, uint128 price, uint128 maxFee) internal returns (uint256 pid) {
        bytes32 h = market.offerHash(offerId);
        SecondaryMarket.ProposalCommitments memory expected = market.proposalCommitments(eur);
        vm.prank(buyer);
        pid = market.submitProposal(offerId, h, price, maxFee, uint64(block.timestamp) + TTL, expected);
    }

    function _approveAll(address seller, uint256 qty, address buyer, uint256 brlAmount) internal {
        vm.prank(seller);
        eur.approve(address(market), qty);
        vm.prank(buyer);
        brl.approve(address(market), brlAmount);
    }

    function _expectEffectiveFeeAtSubmit(uint256 offerId, uint128 price, uint256 fee, uint256 gross) internal {
        bytes32 h = market.offerHash(offerId);
        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.EffectiveFeeTooHigh.selector, fee, gross));
        market.submitProposal(offerId, h, price, type(uint128).max, uint64(block.timestamp) + TTL, initialCommitments);
    }

    function _accept(address seller, uint256 pid) internal {
        bytes32 h = market.termsHash(pid);
        vm.prank(seller);
        market.acceptProposal(pid, h);
    }

    function _expectAcceptRevert(address seller, uint256 pid, bytes memory err) internal {
        bytes32 h = market.termsHash(pid);
        vm.prank(seller);
        vm.expectRevert(err);
        market.acceptProposal(pid, h);
    }

    function _cancelOffer(address seller, uint256 offerId) internal {
        bytes32 h = market.offerHash(offerId);
        vm.prank(seller);
        market.cancelOffer(offerId, h);
    }

    function _cancelProposal(address buyer, uint256 pid) internal {
        bytes32 h = market.termsHash(pid);
        vm.prank(buyer);
        market.cancelProposal(pid, h);
    }

    function _expectCancelOfferRevert(address who, uint256 offerId, bytes memory err) internal {
        bytes32 h = market.offerHash(offerId);
        vm.prank(who);
        vm.expectRevert(err);
        market.cancelOffer(offerId, h);
    }

    function _expectCancelProposalRevert(address who, uint256 pid, bytes memory err) internal {
        bytes32 h = market.termsHash(pid);
        vm.prank(who);
        vm.expectRevert(err);
        market.cancelProposal(pid, h);
    }

    function _blocked(SecondaryMarket.Leg leg, CompliantToken.Reason reason) internal pure returns (bytes memory) {
        return abi.encodeWithSelector(SecondaryMarket.SettlementBlocked.selector, leg, reason);
    }

    /// @dev Oferta de 100 EUR a 5,85 e proposta pelo preco pedido (SPEC 6.1).
    function _specOrder() internal returns (uint256 offerId, uint256 pid) {
        offerId = _post(alice, 10_000, 585);
        pid = _propose(bob, offerId, 585, 585);
    }
}
