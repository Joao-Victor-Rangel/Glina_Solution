// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {Test} from "forge-std/Test.sol";
import {MarketBase} from "./MarketBase.t.sol";
import {TokenizedCurrency} from "../src/TokenizedCurrency.sol";
import {SecondaryMarket} from "../src/SecondaryMarket.sol";

/// @dev Sequencias aleatorias de publicar, propor, aceitar, cancelar e
///      avancar o tempo. O modelo fantasma conta liquidacoes por oferta e por
///      proposta; qualquer segunda liquidacao conta como violacao.
contract MarketHandler is Test {
    SecondaryMarket internal market;
    TokenizedCurrency internal eur;
    TokenizedCurrency internal brl;
    address[] internal actors;

    mapping(uint256 offerId => uint256) public ghost_offerSettlements;
    mapping(uint256 proposalId => uint256) public ghost_proposalSettlements;
    uint256 public ghost_doubleSettlements;
    uint256 public ghost_settlements;
    uint256 public ghost_settleWhileClosed; // liquidou com oferta/proposta nao aberta
    uint256 public ghost_wrongDeltas; // liquidou com saldo diferente do modelo

    constructor(SecondaryMarket m, TokenizedCurrency e, TokenizedCurrency b, address[] memory a) {
        market = m;
        eur = e;
        brl = b;
        actors = a;
        for (uint256 i; i < a.length; i++) {
            vm.prank(a[i]);
            e.approve(address(m), type(uint256).max);
            vm.prank(a[i]);
            b.approve(address(m), type(uint256).max);
        }
    }

    function _actor(uint256 seed) internal view returns (address) {
        return actors[seed % actors.length];
    }

    function post(uint256 sellerSeed, uint128 qty, uint128 price) external {
        qty = uint128(bound(qty, 1, 20_000));
        price = uint128(bound(price, 1, 1_000));
        vm.prank(_actor(sellerSeed));
        try market.postOffer(eur, qty, price, uint64(block.timestamp) + 1 days) {} catch {}
    }

    function propose(uint256 buyerSeed, uint256 offerSeed, uint128 bump) external {
        uint256 n = market.offerCount();
        if (n == 0) return;
        uint256 offerId = bound(offerSeed, 1, n);
        (SecondaryMarket.Offer memory o,) = market.getOffer(offerId);
        uint128 price = o.askPrice + uint128(bound(bump, 0, 50));
        bytes32 h = market.offerHash(offerId);
        SecondaryMarket.ProposalCommitments memory expected = market.proposalCommitments(eur);
        vm.prank(_actor(buyerSeed));
        try market.submitProposal(offerId, h, price, type(uint128).max, uint64(block.timestamp) + 1 days, expected) {} catch {}
    }

    function accept(uint256 callerSeed, uint256 proposalSeed, bool useSeller) external {
        uint256 n = market.proposalCount();
        if (n == 0) return;
        uint256 pid = bound(proposalSeed, 1, n);
        (SecondaryMarket.Proposal memory p,) = market.getProposal(pid);
        (SecondaryMarket.Offer memory o,) = market.getOffer(p.offerId);
        address caller = useSeller ? o.seller : _actor(callerSeed);
        bool wasOpen = market.offerStatus(p.offerId) == SecondaryMarket.Status.Open
            && market.proposalStatus(pid) == SecondaryMarket.Status.Open;
        bytes32 h = market.termsHash(pid);
        // Deltas esperados calculados pelo modelo (formula documentada, sem
        // ler `quote` do contrato).
        uint256 gross = (uint256(o.quantity) * p.price + 99) / 100;
        uint256 fee = (gross * market.feeBps() + 9_999) / 10_000;
        uint256[4] memory before = [
            eur.balanceOf(p.buyer), brl.balanceOf(o.seller), brl.balanceOf(p.buyer), brl.balanceOf(p.feeRecipient)
        ];
        vm.prank(caller);
        try market.acceptProposal(pid, h) {
            ghost_settlements++;
            if (
                eur.balanceOf(p.buyer) != before[0] + o.quantity || brl.balanceOf(o.seller) != before[1] + gross
                    || brl.balanceOf(p.buyer) != before[2] - gross - fee
                    || brl.balanceOf(p.feeRecipient) != before[3] + fee
            ) ghost_wrongDeltas++;
            if (ghost_offerSettlements[p.offerId]++ != 0) ghost_doubleSettlements++;
            if (ghost_proposalSettlements[pid]++ != 0) ghost_doubleSettlements++;
            if (!wasOpen) ghost_settleWhileClosed++;
        } catch {}
    }

    function cancelOffer(uint256 callerSeed, uint256 offerSeed) external {
        uint256 n = market.offerCount();
        if (n == 0) return;
        uint256 offerId = bound(offerSeed, 1, n);
        bytes32 h = market.offerHash(offerId);
        vm.prank(_actor(callerSeed));
        try market.cancelOffer(offerId, h) {} catch {}
    }

    function cancelProposal(uint256 callerSeed, uint256 proposalSeed) external {
        uint256 n = market.proposalCount();
        if (n == 0) return;
        uint256 pid = bound(proposalSeed, 1, n);
        bytes32 h = market.termsHash(pid);
        vm.prank(_actor(callerSeed));
        try market.cancelProposal(pid, h) {} catch {}
    }

    function warp(uint32 dt) external {
        vm.warp(block.timestamp + bound(dt, 0, 12 hours));
    }
}

/// @notice R03: invariantes do mercado sob sequencias aleatorias.
contract MarketInvariantTest is MarketBase {
    MarketHandler internal handler;
    address[] internal actorList;
    uint256 internal eurSupply0;
    uint256 internal brlSupply0;

    function setUp() public override {
        super.setUp();
        _issueEur(bob, EUR_ALICE);
        _issueEur(carol, EUR_ALICE);
        _issueBrl(alice, BRL_BOB);
        _issueBrl(carol, BRL_BOB);
        actorList.push(alice);
        actorList.push(bob);
        actorList.push(carol);
        handler = new MarketHandler(market, eur, brl, actorList);
        eurSupply0 = eur.totalSupply();
        brlSupply0 = brl.totalSupply();
        targetContract(address(handler));
    }

    /// Nenhuma oferta ou proposta liquida duas vezes.
    function invariant_NoDoubleSettlement() public view {
        assertEq(handler.ghost_doubleSettlements(), 0);
        assertEq(handler.ghost_settleWhileClosed(), 0);
    }

    /// Cada liquidacao bem-sucedida moveu exatamente os valores do modelo.
    function invariant_SettlementDeltasMatchModel() public view {
        assertEq(handler.ghost_wrongDeltas(), 0);
    }

    /// O handler consegue liquidar (a invariante nao fica verde por
    /// "tudo reverte"). Sondagem manual: `ghost_settlements < 2` falha nas
    /// sequencias aleatorias, ou seja, elas liquidam varias vezes.
    function test_HandlerSettlesAndBlocksReplay() public {
        handler.post(0, 10_000, 585); // alice vende
        handler.propose(1, 1, 0); // bob propoe
        handler.accept(0, 1, true); // alice aceita
        assertEq(handler.ghost_settlements(), 1);
        handler.accept(0, 1, true); // replay
        handler.accept(1, 1, false); // replay por outro chamador
        assertEq(handler.ghost_settlements(), 1);
        assertEq(handler.ghost_doubleSettlements(), 0);
        assertEq(eur.balanceOf(bob), EUR_ALICE + 10_000);
    }

    /// Sem escrow: o mercado nunca guarda saldo.
    function invariant_MarketHoldsNothing() public view {
        assertEq(eur.balanceOf(address(market)), 0);
        assertEq(brl.balanceOf(address(market)), 0);
    }

    /// Conservacao dos dois tokens entre participantes e tesouraria.
    function invariant_Conservation() public view {
        uint256 e;
        uint256 b = brl.balanceOf(treasury);
        for (uint256 i; i < actorList.length; i++) {
            e += eur.balanceOf(actorList[i]);
            b += brl.balanceOf(actorList[i]);
        }
        assertEq(e, eurSupply0);
        assertEq(b, brlSupply0);
        assertEq(eur.totalSupply(), eurSupply0);
        assertEq(brl.totalSupply(), brlSupply0);
    }

    /// Status de storage coerente com as liquidacoes do modelo.
    function invariant_ExecutedMatchesModel() public view {
        uint256 executed;
        uint256 n = market.offerCount();
        for (uint256 i = 1; i <= n; i++) {
            if (market.offerStatus(i) == SecondaryMarket.Status.Executed) executed++;
        }
        assertEq(executed, handler.ghost_settlements());
    }
}
