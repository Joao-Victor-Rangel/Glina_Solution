// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {Vm} from "forge-std/Vm.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {MarketBase} from "./MarketBase.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {TokenizedCurrency} from "../src/TokenizedCurrency.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";
import {SecondaryMarket} from "../src/SecondaryMarket.sol";

/// @dev Moeda de teste com gancho: durante `transferFrom` chama um alvo
///      arbitrario (o mercado, para reentrar; o registro, para revogar).
///      So existe nos testes: o mercado so negocia ativos listados pelo admin.
contract HookCurrency is TokenizedCurrency {
    address internal target;
    bytes internal hookCall;
    bool internal swallow;
    bool public lastHookOk;

    constructor(IdentityRegistry id_, address admin, Policy memory p)
        TokenizedCurrency("Moeda com gancho", "gHK", "XHK", id_, admin, p)
    {}

    function arm(address target_, bytes calldata call_) external {
        target = target_;
        hookCall = call_;
        swallow = false;
    }

    function armSwallow(address target_, bytes calldata call_) external {
        target = target_;
        hookCall = call_;
        swallow = true;
    }

    function transferFrom(address from, address to, uint256 value) public override returns (bool) {
        if (hookCall.length != 0) {
            bytes memory c = hookCall;
            delete hookCall;
            (bool ok, bytes memory ret) = target.call(c);
            lastHookOk = ok;
            if (!ok && !swallow) {
                assembly {
                    revert(add(ret, 32), mload(ret))
                }
            }
        }
        return super.transferFrom(from, to, value);
    }
}

/// @dev Moeda de teste que reporta sucesso sem mover saldo.
contract LyingCurrency is TokenizedCurrency {
    constructor(IdentityRegistry id_, address admin, Policy memory p, bytes3 code)
        TokenizedCurrency("Moeda mentirosa", "gLIE", code, id_, admin, p)
    {}

    function transferFrom(address, address, uint256) public pure override returns (bool) {
        return true;
    }
}

/// @notice R03: oferta, proposta, aceite, cancelamento, prazo, tarifa e
///         liquidacao atomica sem escrow.
contract MarketTest is MarketBase {
    function _hookPolicy() internal pure returns (CompliantToken.Policy memory) {
        return CompliantToken.Policy({maxBalance: 0, allowedGroups: (uint256(1) << GROUP_A), lockupSeconds: 0});
    }

    /// @dev Fault injection depois da admissao, para testar as guardas internas.
    function _injectExistingHook() internal returns (HookCurrency h) {
        HookCurrency fixture = new HookCurrency(id, gestor, _hookPolicy());
        vm.etch(address(eur), address(fixture).code);
        h = HookCurrency(address(eur));
    }

    // ----------------------------------------------------------- fluxo valido

    /// SPEC 6.1: Q = 100 EUR, P = 5,85 BRL/EUR, F = 5,85 BRL (1%).
    /// Comprador paga 590,85; vendedor recebe 585,00; instituicao 5,85.
    function test_SpecExample_HappyPath() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        (uint256 gross, uint256 fee) = market.quote(pid);
        assertEq(gross, 58_500, "585,00 BRL");
        assertEq(fee, 585, "5,85 BRL");
        _approveAll(alice, 10_000, bob, gross + fee);

        (bool ok, SecondaryMarket.Leg leg,,,) = market.previewSettlement(pid);
        assertTrue(ok);
        assertEq(uint8(leg), uint8(SecondaryMarket.Leg.NONE));

        uint256 eurSupply = eur.totalSupply();
        uint256 brlSupply = brl.totalSupply();
        _accept(alice, pid);

        assertEq(eur.balanceOf(alice), EUR_ALICE - 10_000, "vendedor entrega 100 EUR");
        assertEq(eur.balanceOf(bob), 10_000, "comprador recebe 100 EUR");
        assertEq(brl.balanceOf(alice), 58_500, "vendedor recebe 585,00");
        assertEq(brl.balanceOf(bob), BRL_BOB - 59_085, "comprador paga 590,85");
        assertEq(brl.balanceOf(treasury), 585, "instituicao recebe 5,85");
        assertEq(eur.balanceOf(address(market)), 0, "sem escrow");
        assertEq(brl.balanceOf(address(market)), 0, "sem escrow");
        assertEq(eur.totalSupply(), eurSupply);
        assertEq(brl.totalSupply(), brlSupply);
        assertEq(eur.allowance(alice, address(market)), 0, "allowance consumida exatamente");
        assertEq(brl.allowance(bob, address(market)), 0, "allowance consumida exatamente");
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Executed));
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Executed));
    }

    function test_ProposalAboveAsk_SellerPicksBest() public {
        uint256 offerId = _post(alice, 10_000, 585);
        uint256 p1 = _propose(bob, offerId, 585, 1000);
        _issueBrl(carol, BRL_BOB);
        uint256 p2 = _propose(carol, offerId, 600, 1000);
        vm.prank(alice);
        eur.approve(address(market), 10_000);
        vm.prank(carol);
        brl.approve(address(market), 60_600);
        _accept(alice, p2);
        assertEq(brl.balanceOf(alice), 60_000);
        assertEq(eur.balanceOf(carol), 10_000);
        assertEq(uint8(market.proposalStatus(p1)), uint8(SecondaryMarket.Status.Void), "outra proposta fica sem efeito");
        _expectAcceptRevert(
            alice,
            p1,
            abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Executed)
        );
    }

    // -------------------------------------------------------------- atomicidade

    function _assertNothingMoved(uint256 offerId, uint256 pid) internal view {
        assertEq(eur.balanceOf(alice), EUR_ALICE);
        assertEq(eur.balanceOf(bob), 0);
        assertEq(brl.balanceOf(alice), 0);
        assertEq(brl.balanceOf(bob), BRL_BOB);
        assertEq(brl.balanceOf(treasury), 0);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Open));
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Open));
    }

    function test_Atomic_BuyerLacksBrlForPayment() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        vm.prank(bob);
        brl.transfer(carol, BRL_BOB - 50_000); // sobra 500,00 < 585,00
        _expectAcceptRevert(
            alice, pid, _blocked(SecondaryMarket.Leg.PAYMENT, CompliantToken.Reason.INSUFFICIENT_BALANCE)
        );
        assertEq(eur.balanceOf(alice), EUR_ALICE);
        assertEq(eur.balanceOf(bob), 0);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Open));
    }

    function test_Atomic_BuyerLacksBrlForFeeOnly() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        vm.prank(bob);
        brl.transfer(carol, BRL_BOB - 59_084); // um centavo a menos que gross + fee
        _expectAcceptRevert(alice, pid, _blocked(SecondaryMarket.Leg.FEE, CompliantToken.Reason.INSUFFICIENT_BALANCE));
        assertEq(eur.balanceOf(bob), 0);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Open));
    }

    function test_Atomic_BuyerAllowanceShort() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 58_499);
        _expectAcceptRevert(
            alice, pid, _blocked(SecondaryMarket.Leg.PAYMENT, CompliantToken.Reason.INSUFFICIENT_ALLOWANCE)
        );
        // Cobre o gross mas nao a tarifa.
        vm.prank(bob);
        brl.approve(address(market), 59_084);
        _expectAcceptRevert(alice, pid, _blocked(SecondaryMarket.Leg.FEE, CompliantToken.Reason.INSUFFICIENT_ALLOWANCE));
        _assertNothingMoved(offerId, pid);
        // Exato: passa.
        vm.prank(bob);
        brl.approve(address(market), 59_085);
        _accept(alice, pid);
        assertEq(brl.balanceOf(treasury), 585);
    }

    function test_Atomic_SellerLacksCurrencyOrAllowance() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 9_999, bob, 59_085);
        _expectAcceptRevert(alice, pid, _blocked(SecondaryMarket.Leg.ASSET, CompliantToken.Reason.INSUFFICIENT_ALLOWANCE));
        vm.prank(alice);
        eur.approve(address(market), 10_000);
        vm.prank(alice);
        eur.transfer(carol, EUR_ALICE - 9_999);
        _expectAcceptRevert(alice, pid, _blocked(SecondaryMarket.Leg.ASSET, CompliantToken.Reason.INSUFFICIENT_BALANCE));
        assertEq(brl.balanceOf(bob), BRL_BOB);
        assertEq(brl.balanceOf(treasury), 0);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Open));
    }

    /// Pernas 1 e 2 executam de fato e a 3 (tarifa) falha no proprio token
    /// BRL: um ativo com gancho revoga a credencial da tesouraria durante a
    /// perna 1 (depois da pre-validacao). A transacao inteira reverte.
    function test_Atomic_ThirdLegFailsInToken_FirstLegsRolledBack() public {
        HookCurrency hook = _injectExistingHook();
        bytes32 registrar = id.REGISTRAR_ROLE();
        vm.prank(gestor);
        id.grantRole(registrar, address(hook));
        hook.arm(address(id), abi.encodeCall(IdentityRegistry.revoke, (treasury)));

        vm.prank(alice);
        uint256 offerId = market.postOffer(hook, 10_000, 585, uint64(block.timestamp) + TTL);
        uint256 pid = _propose(bob, offerId, 585, 585);
        vm.prank(alice);
        hook.approve(address(market), 10_000);
        vm.prank(bob);
        brl.approve(address(market), 59_085);
        (bool ok,,,,) = market.previewSettlement(pid);
        assertTrue(ok, "pre-validacao passa antes do gancho");

        _expectAcceptRevert(alice, pid, abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, treasury));
        assertEq(hook.balanceOf(alice), EUR_ALICE, "perna 1 desfeita");
        assertEq(hook.balanceOf(bob), 0, "perna 1 desfeita");
        assertEq(brl.balanceOf(alice), 0, "perna 2 desfeita");
        assertEq(brl.balanceOf(bob), BRL_BOB, "perna 2 desfeita");
        assertEq(hook.allowance(alice, address(market)), 10_000, "allowance intacta");
        assertEq(brl.allowance(bob, address(market)), 59_085, "allowance intacta");
        assertTrue(id.isVerified(treasury), "revogacao do gancho desfeita");
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Open), "status desfeito");
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Open), "status desfeito");
    }

    function test_Admission_LyingTokenRejectedOnBothSides() public {
        LyingCurrency liar = new LyingCurrency(id, gestor, _hookPolicy(), "XLI");
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidAsset.selector, address(liar)));
        market.setAssetListed(liar, true);
        assertFalse(market.isListed(address(liar)));

        LyingCurrency fakeBrl = new LyingCurrency(id, gestor, _hookPolicy(), "BRL");
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidPaymentToken.selector, address(fakeBrl)));
        new SecondaryMarket(fakeBrl, gestor, treasury, FEE_BPS);
    }

    function test_Atomic_LyingTokenRejected() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        vm.mockCall(
            address(eur), abi.encodeCall(IERC20.transferFrom, (alice, bob, 10_000)), abi.encode(true)
        );
        _expectAcceptRevert(
            alice, pid, abi.encodeWithSelector(SecondaryMarket.LegNotDelivered.selector, SecondaryMarket.Leg.ASSET)
        );
        _assertNothingMoved(offerId, pid);
    }

    /// O destinatario da tarifa nao pode ser parte da operacao.
    function test_FeeRecipientIsPartyRejected() public {
        vm.prank(gestor);
        market.setFeeRecipient(alice);
        initialCommitments.feeRecipient = alice;
        uint256 offerId = _post(alice, 10_000, 585);
        bytes32 h = market.offerHash(offerId);
        vm.prank(bob);
        vm.expectRevert(SecondaryMarket.FeeRecipientIsParty.selector);
        market.submitProposal(offerId, h, 585, 585, uint64(block.timestamp) + TTL, initialCommitments);

        vm.prank(gestor);
        market.setFeeRecipient(bob);
        initialCommitments.feeRecipient = bob;
        vm.prank(bob);
        vm.expectRevert(SecondaryMarket.FeeRecipientIsParty.selector);
        market.submitProposal(offerId, h, 585, 585, uint64(block.timestamp) + TTL, initialCommitments);
    }

    /// O mercado nunca e destinatario da tarifa (nao guarda saldo).
    function test_MarketCannotBeFeeRecipient() public {
        vm.prank(gestor);
        vm.expectRevert(SecondaryMarket.InvalidAddress.selector);
        market.setFeeRecipient(address(market));
    }

    /// Troca do destinatario depois da proposta: a tarifa vai para o
    /// destinatario congelado, mesmo que o novo seja inelegivel.
    function test_FeeRecipientFrozenAtProposal() public {
        (, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        bytes32 before = market.termsHash(pid);
        vm.prank(gestor);
        market.setFeeRecipient(dave); // sem credencial
        assertEq(market.termsHash(pid), before, "termos da proposta nao mudam");
        (bool ok,,,,) = market.previewSettlement(pid);
        assertTrue(ok);
        _accept(alice, pid);
        assertEq(brl.balanceOf(treasury), 585, "tarifa para o destinatario congelado");
        assertEq(brl.balanceOf(dave), 0);
        assertEq(brl.balanceOf(bob), BRL_BOB - 59_085, "comprador paga o mesmo");
    }

    /// SPEC 4.3: a versao da politica e revalidada. Mudanca de politica em
    /// qualquer dos dois tokens, mesmo sem afetar as partes, invalida a
    /// proposta pendente.
    function test_PolicyVersionChanged_BlocksPendingProposal() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 20_000, bob, 2 * 59_085);
        uint32 v = eur.policyVersion();
        CompliantToken.Policy memory pol = eur.policy();
        vm.prank(gestor);
        eur.setPolicy(pol); // mesmos parametros, versao nova
        _expectAcceptRevert(
            alice, pid, abi.encodeWithSelector(SecondaryMarket.PolicyVersionChanged.selector, address(eur), v, v + 1)
        );

        // Nova proposta sob a versao vigente liquida; depois o BRL muda.
        uint256 p2 = _propose(bob, offerId, 585, 585);
        uint32 vb = brl.policyVersion();
        CompliantToken.Policy memory polb = brl.policy();
        vm.prank(gestor);
        brl.setPolicy(polb);
        _expectAcceptRevert(
            alice, p2, abi.encodeWithSelector(SecondaryMarket.PolicyVersionChanged.selector, address(brl), vb, vb + 1)
        );
        uint256 p3 = _propose(bob, offerId, 585, 585);
        _accept(alice, p3);
        assertEq(eur.balanceOf(bob), 10_000);
    }

    /// Cancelamento amarrado ao hash: o id de outra ordem do mesmo autor
    /// (reorganizacao) nao e cancelado por engano.
    function test_CancelRequiresMatchingHash() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        uint256 offer2 = _post(alice, 20_000, 500);
        bytes32 wrongOffer = market.offerHash(offer2);
        bytes32 rightOffer = market.offerHash(offerId);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.OfferTermsMismatch.selector, rightOffer, wrongOffer));
        market.cancelOffer(offerId, wrongOffer);

        uint256 p2 = _propose(bob, offer2, 500, 1000);
        bytes32 wrongTerms = market.termsHash(p2);
        bytes32 rightTerms = market.termsHash(pid);
        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.ProposalTermsMismatch.selector, rightTerms, wrongTerms));
        market.cancelProposal(pid, wrongTerms);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Open));
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Open));
    }

    /// Dominio do hash: muda com a cadeia e com a instancia do mercado.
    function test_HashDomain_ChainAndInstance() public {
        uint256 offerId = _post(alice, 10_000, 585);
        bytes32 h = market.offerHash(offerId);
        vm.chainId(block.chainid + 1);
        assertTrue(market.offerHash(offerId) != h, "chainId no dominio");
        vm.chainId(block.chainid - 1);
        assertEq(market.offerHash(offerId), h);

        vm.startPrank(gestor);
        SecondaryMarket other = new SecondaryMarket(brl, gestor, treasury, FEE_BPS);
        id.permanentlyExclude(address(other));
        other.setAssetListed(eur, true);
        vm.stopPrank();
        vm.prank(alice);
        other.postOffer(eur, 10_000, 585, uint64(block.timestamp) + TTL);
        assertTrue(other.offerHash(offerId) != h, "mercado no dominio");
    }

    /// Listagem so aceita moeda tokenizada do projeto.
    function test_Listing_RejectsNonCurrency() public {
        vm.startPrank(gestor);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidAsset.selector, address(share)));
        market.setAssetListed(share, true); // cota, sem currencyCode
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidAsset.selector, alice));
        market.setAssetListed(CompliantToken(alice), true); // sem codigo
        IdentityRegistry otherId = new IdentityRegistry(gestor);
        TokenizedCurrency foreign = new TokenizedCurrency("Fora", "gX", "USD", otherId, gestor, _hookPolicy());
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidAsset.selector, address(foreign)));
        market.setAssetListed(foreign, true); // outro registro de identidade
        TokenizedCurrency brl2 = new TokenizedCurrency("BRL 2", "gB2", "BRL", id, gestor, _hookPolicy());
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidAsset.selector, address(brl2)));
        market.setAssetListed(brl2, true); // outro BRL
        // Pagamento precisa ser BRL.
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidPaymentToken.selector, address(eur)));
        new SecondaryMarket(eur, gestor, treasury, FEE_BPS);
        // Retirar da lista sempre e possivel.
        market.setAssetListed(eur, false);
        vm.stopPrank();
    }

    // ------------------------------------------------------------ elegibilidade

    function _assertPreview(uint256 pid, SecondaryMarket.Leg leg, CompliantToken.Reason reason) internal view {
        (bool ok, SecondaryMarket.Leg l, CompliantToken.Reason r,,) = market.previewSettlement(pid);
        assertFalse(ok);
        assertEq(uint8(l), uint8(leg), "perna");
        assertEq(uint8(r), uint8(reason), "motivo");
    }

    function test_Ineligible_BuyerWithoutCredential() public {
        uint256 offerId = _post(alice, 10_000, 585);
        // dave nao tem credencial: a proposta e aceita (so compromisso), mas
        // o token barra a liquidacao com o motivo exato.
        uint256 pid = _propose(dave, offerId, 585, 585);
        _approveAll(alice, 10_000, dave, 59_085);
        _assertPreview(pid, SecondaryMarket.Leg.ASSET, CompliantToken.Reason.RECIPIENT_NOT_APPROVED);
        _expectAcceptRevert(
            alice, pid, _blocked(SecondaryMarket.Leg.ASSET, CompliantToken.Reason.RECIPIENT_NOT_APPROVED)
        );
    }

    function test_Ineligible_SellerRevokedAfterPosting() public {
        (, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        vm.prank(gestor);
        id.revoke(alice);
        _assertPreview(pid, SecondaryMarket.Leg.ASSET, CompliantToken.Reason.SENDER_NOT_APPROVED);
        _expectAcceptRevert(alice, pid, _blocked(SecondaryMarket.Leg.ASSET, CompliantToken.Reason.SENDER_NOT_APPROVED));
    }

    function test_Ineligible_BuyerWrongGroupForAsset() public {
        uint256 offerId = _post(alice, 10_000, 585);
        _issueBrl(carol, BRL_BOB);
        CompliantToken.Policy memory pol = eur.policy();
        pol.allowedGroups = uint256(1) << GROUP_A; // EUR passa a aceitar so o grupo A
        vm.prank(gestor);
        eur.setPolicy(pol);
        uint256 pid = _propose(carol, offerId, 585, 585);
        _approveAll(alice, 10_000, carol, 59_085);
        _expectAcceptRevert(
            alice, pid, _blocked(SecondaryMarket.Leg.ASSET, CompliantToken.Reason.RECIPIENT_JURISDICTION)
        );
    }

    function test_Ineligible_SellerWrongGroupForBrl() public {
        _issueEur(carol, 10_000);
        vm.prank(carol);
        uint256 offerId = market.postOffer(eur, 10_000, 585, uint64(block.timestamp) + TTL);
        CompliantToken.Policy memory pol = brl.policy();
        pol.allowedGroups = uint256(1) << GROUP_A;
        vm.prank(gestor);
        brl.setPolicy(pol);
        uint256 pid = _propose(bob, offerId, 585, 585);
        _approveAll(carol, 10_000, bob, 59_085);
        _expectAcceptRevert(
            carol, pid, _blocked(SecondaryMarket.Leg.PAYMENT, CompliantToken.Reason.RECIPIENT_JURISDICTION)
        );
    }

    function test_Ineligible_FeeRecipientNotApproved() public {
        vm.prank(gestor);
        market.setFeeRecipient(dave);
        (, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        _expectAcceptRevert(alice, pid, _blocked(SecondaryMarket.Leg.FEE, CompliantToken.Reason.RECIPIENT_NOT_APPROVED));
    }

    function test_Ineligible_TokenPausedAndBuyerLockup() public {
        (, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        vm.prank(gestor);
        eur.pause();
        _expectAcceptRevert(alice, pid, _blocked(SecondaryMarket.Leg.ASSET, CompliantToken.Reason.PAUSED));
        vm.prank(gestor);
        eur.unpause();

        // BRL com carencia: o saldo novo do comprador fica travado.
        CompliantToken.Policy memory pol = brl.policy();
        pol.lockupSeconds = 7 days;
        vm.prank(gestor);
        brl.setPolicy(pol);
        address erin = makeAddr("erin");
        vm.prank(gestor);
        id.issue(erin, GROUP_A, T0 + 365 days);
        _issueBrl(erin, 59_085);
        uint256 offer2 = _post(alice, 10_000, 585);
        uint256 p2 = _propose(erin, offer2, 585, 585);
        vm.prank(erin);
        brl.approve(address(market), 59_085);
        vm.prank(alice);
        eur.approve(address(market), 20_000);
        _expectAcceptRevert(alice, p2, _blocked(SecondaryMarket.Leg.PAYMENT, CompliantToken.Reason.LOCKUP_ACTIVE));
    }

    // ------------------------------------------------------------------- prazo

    function test_Expiry_OfferBoundary() public {
        uint64 exp = uint64(block.timestamp) + TTL;
        vm.prank(alice);
        uint256 offerId = market.postOffer(eur, 10_000, 585, exp);
        bytes32 h = market.offerHash(offerId);

        vm.warp(exp - 1);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Open));
        vm.prank(bob);
        uint256 pid = market.submitProposal(offerId, h, 585, 585, exp + 10, initialCommitments);
        _approveAll(alice, 10_000, bob, 59_085);

        vm.warp(exp); // vence exatamente no prazo
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Expired));
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Void));
        vm.prank(bob);
        vm.expectRevert(
            abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Expired)
        );
        market.submitProposal(offerId, h, 585, 585, exp + 10, initialCommitments);
        _expectAcceptRevert(
            alice,
            pid,
            abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Expired)
        );
        _expectCancelOfferRevert(alice, offerId, abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Expired));
    }

    function test_Expiry_ProposalBoundary() public {
        uint256 offerId = _post(alice, 10_000, 585);
        bytes32 h = market.offerHash(offerId);
        uint64 pexp = uint64(block.timestamp) + 1 hours;
        vm.prank(bob);
        uint256 pid = market.submitProposal(offerId, h, 585, 585, pexp, initialCommitments);
        _approveAll(alice, 10_000, bob, 59_085);

        vm.warp(pexp);
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Expired));
        _expectAcceptRevert(
            alice,
            pid,
            abi.encodeWithSelector(SecondaryMarket.ProposalNotOpen.selector, pid, SecondaryMarket.Status.Expired)
        );

        vm.warp(pexp - 1); // um segundo antes ainda liquida
        _accept(alice, pid);
        assertEq(eur.balanceOf(bob), 10_000);
    }

    function test_Expiry_InvalidValues() public {
        uint64 nowTs = uint64(block.timestamp);
        uint64 maxTtl = market.MAX_TTL();
        vm.startPrank(alice);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidExpiry.selector, nowTs));
        market.postOffer(eur, 1, 1, nowTs);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidExpiry.selector, nowTs + maxTtl + 1));
        market.postOffer(eur, 1, 1, nowTs + maxTtl + 1);
        market.postOffer(eur, 1, 1, nowTs + maxTtl); // limite exato
        vm.stopPrank();
    }

    // -------------------------------------------------------------- cancelamento

    function test_CancelOffer() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        _expectCancelOfferRevert(bob, offerId, abi.encodeWithSelector(SecondaryMarket.NotSeller.selector, offerId));

        _cancelOffer(alice, offerId);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Cancelled));
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Void));
        _expectAcceptRevert(
            alice,
            pid,
            abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Cancelled)
        );
        _expectCancelOfferRevert(alice, offerId, abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Cancelled));
        // Proposta nova contra oferta cancelada tambem e barrada.
        bytes32 h = market.offerHash(offerId);
        vm.prank(bob);
        vm.expectRevert(
            abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Cancelled)
        );
        market.submitProposal(offerId, h, 585, 585, uint64(block.timestamp) + TTL, initialCommitments);
    }

    function test_CancelProposal() public {
        (, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        _expectCancelProposalRevert(alice, pid, abi.encodeWithSelector(SecondaryMarket.NotBuyer.selector, pid));

        _cancelProposal(bob, pid);
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Cancelled));
        _expectAcceptRevert(
            alice,
            pid,
            abi.encodeWithSelector(SecondaryMarket.ProposalNotOpen.selector, pid, SecondaryMarket.Status.Cancelled)
        );
        _expectCancelProposalRevert(bob, pid, abi.encodeWithSelector(SecondaryMarket.ProposalNotOpen.selector, pid, SecondaryMarket.Status.Cancelled));
    }

    function test_CancelAfterExecution_Reverts() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        _accept(alice, pid);
        _expectCancelOfferRevert(alice, offerId, abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Executed));
        _expectCancelProposalRevert(bob, pid, abi.encodeWithSelector(SecondaryMarket.ProposalNotOpen.selector, pid, SecondaryMarket.Status.Executed));
    }

    // ------------------------------------------------------- replay e autoria

    function test_Replay_DoubleAcceptReverts() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 20_000, bob, 2 * 59_085); // allowance sobrando nao reabre a ordem
        _accept(alice, pid);
        _expectAcceptRevert(
            alice,
            pid,
            abi.encodeWithSelector(SecondaryMarket.OfferNotOpen.selector, offerId, SecondaryMarket.Status.Executed)
        );
        assertEq(eur.balanceOf(bob), 10_000, "liquidou uma unica vez");
        assertEq(brl.balanceOf(treasury), 585);
    }

    function test_OnlySellerAccepts() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        _expectAcceptRevert(bob, pid, abi.encodeWithSelector(SecondaryMarket.NotSeller.selector, offerId));
        _expectAcceptRevert(gestor, pid, abi.encodeWithSelector(SecondaryMarket.NotSeller.selector, offerId));
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.UnknownProposal.selector, 99));
        vm.prank(alice);
        market.acceptProposal(99, bytes32(0));
    }

    function test_SelfTradeRejected() public {
        uint256 offerId = _post(alice, 10_000, 585);
        bytes32 h = market.offerHash(offerId);
        vm.prank(alice);
        vm.expectRevert(SecondaryMarket.SelfTrade.selector);
        market.submitProposal(offerId, h, 585, 585, uint64(block.timestamp) + TTL, initialCommitments);
    }

    // --------------------------------------------------- termos amarrados

    function test_ChangedTerms_Rejected() public {
        uint256 offerA = _post(alice, 10_000, 585);
        uint256 offerB = _post(alice, 20_000, 500);
        uint256 pA = _propose(bob, offerA, 585, 585);
        uint256 pB = _propose(bob, offerB, 500, 1000);
        _approveAll(alice, 30_000, bob, 200_000);

        // Hash dos termos de A usado para aceitar B.
        bytes32 hA = market.termsHash(pA);
        bytes32 hB = market.termsHash(pB);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.ProposalTermsMismatch.selector, hB, hA));
        market.acceptProposal(pB, hA);

        // Comprador que viu a oferta A nao cai na oferta B com outro preco/quantidade.
        bytes32 oA = market.offerHash(offerA);
        bytes32 oB = market.offerHash(offerB);
        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.OfferTermsMismatch.selector, oB, oA));
        market.submitProposal(offerB, oA, 600, 1000, uint64(block.timestamp) + TTL, initialCommitments);

        // Termos guardados nao mudam entre proposta e aceite.
        (SecondaryMarket.Offer memory o,) = market.getOffer(offerA);
        (SecondaryMarket.Proposal memory p,) = market.getProposal(pA);
        assertEq(o.quantity, 10_000);
        assertEq(o.askPrice, 585);
        assertEq(p.price, 585);
        assertEq(p.maxFee, 585);
        assertEq(p.offerId, offerA);
        _accept(alice, pA);
        assertEq(eur.balanceOf(bob), 10_000);
    }

    function test_PriceBelowAskRejected() public {
        uint256 offerId = _post(alice, 10_000, 585);
        bytes32 h = market.offerHash(offerId);
        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.PriceBelowAsk.selector, 584, 585));
        market.submitProposal(offerId, h, 584, 585, uint64(block.timestamp) + TTL, initialCommitments);
    }

    // ------------------------------------------------------------------ tarifa

    function test_Fee_UpperBoundAndRole() public {
        uint16 maxBps = market.MAX_FEE_BPS();
        bytes32 role = market.FEE_ADMIN_ROLE();
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.FeeTooHigh.selector, maxBps + 1, maxBps));
        market.setFeeBps(maxBps + 1);
        vm.prank(gestor);
        market.setFeeBps(maxBps);
        assertEq(market.feeBps(), maxBps);

        vm.prank(alice);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, role)
        );
        market.setFeeBps(1);
        vm.prank(alice);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, role)
        );
        market.setFeeRecipient(alice);
        vm.prank(gestor);
        vm.expectRevert(SecondaryMarket.InvalidAddress.selector);
        market.setFeeRecipient(address(0));

        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.FeeTooHigh.selector, maxBps + 1, maxBps));
        new SecondaryMarket(brl, gestor, treasury, maxBps + 1);
    }

    /// Admin sobe a tarifa entre proposta e aceite: `maxFee` protege o comprador.
    function test_Fee_RaisedAfterProposal_MaxFeeProtects() public {
        (, uint256 pid) = _specOrder(); // maxFee = 585 (1%)
        _approveAll(alice, 10_000, bob, 100_000);
        vm.prank(gestor);
        market.setFeeBps(101);
        // ceil(58500 * 101 / 10000) = ceil(590,85) = 591 centavos
        _expectAcceptRevert(alice, pid, abi.encodeWithSelector(SecondaryMarket.FeeAboveMax.selector, 591, 585));
        vm.prank(gestor);
        market.setFeeBps(100);
        _accept(alice, pid);
        assertEq(brl.balanceOf(treasury), 585);
    }

    /// Ambos os valores arredondam para cima quando a tarifa efetiva cabe no teto.
    function test_Fee_AndGross_RoundUp() public {
        uint256 offerId = _post(alice, 9, 585);
        uint256 pid = _propose(bob, offerId, 585, 1);
        (uint256 gross, uint256 fee) = market.quote(pid);
        assertEq(gross, 53, "gross arredonda para cima");
        assertEq(fee, 1, "fee arredonda para cima");
        _approveAll(alice, 9, bob, 54);
        _accept(alice, pid);
        assertEq(brl.balanceOf(alice), 53);
        assertEq(brl.balanceOf(treasury), 1);
        assertEq(brl.balanceOf(bob), BRL_BOB - 54);

        uint256 o2 = _post(alice, 9, 585);
        uint256 p2 = _propose(bob, o2, 585, 0);
        _approveAll(alice, 9, bob, 54);
        _expectAcceptRevert(alice, p2, abi.encodeWithSelector(SecondaryMarket.FeeAboveMax.selector, 1, 0));
    }

    function test_Fee_ExactGross_MaxBps() public {
        vm.prank(gestor);
        market.setFeeBps(200);
        uint256 offerId = _post(alice, 100, 600);
        uint256 pid = _propose(bob, offerId, 600, 12);
        (uint256 gross, uint256 fee) = market.quote(pid);
        assertEq(gross, 600);
        assertEq(fee, 12);
        _approveAll(alice, 100, bob, 612);
        _accept(alice, pid);
        assertEq(brl.balanceOf(treasury), 12);
    }

    function test_Fee_NominalLimitWithOneCentGross() public {
        vm.prank(gestor);
        market.setFeeBps(200);
        uint256 offerId = _post(alice, 1, 100);
        _expectEffectiveFeeAtSubmit(offerId, 100, 1, 1);
        assertEq(market.proposalCount(), 0);
    }

    function test_Fee_RoundingRaisesEffectiveRateAfterProposal() public {
        uint256 offerId = _post(alice, 100, 585);
        uint256 pid = _propose(bob, offerId, 585, 12);
        _approveAll(alice, 100, bob, 597);
        vm.prank(gestor);
        market.setFeeBps(200);
        _expectAcceptRevert(alice, pid, abi.encodeWithSelector(SecondaryMarket.EffectiveFeeTooHigh.selector, 12, 585));
        _assertNothingMoved(offerId, pid);
    }

    /// Tarifa zero: a perna de tarifa nao existe (destinatario nem e consultado).
    function test_Fee_ZeroSkipsFeeLeg() public {
        vm.prank(gestor);
        market.setFeeBps(0);
        vm.prank(gestor);
        market.setFeeRecipient(dave); // sem credencial; irrelevante com tarifa zero
        (, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 58_500);
        _accept(alice, pid);
        assertEq(brl.balanceOf(dave), 0);
        assertEq(brl.balanceOf(alice), 58_500);
    }

    // ----------------------------------------------------------- reentrancia

    /// Injeta o fixture depois da admissao para preservar a cobertura do guard.
    function test_Reentrancy_Blocked() public {
        HookCurrency evil = _injectExistingHook();

        vm.startPrank(alice);
        uint256 o1 = market.postOffer(evil, 10_000, 585, uint64(block.timestamp) + TTL);
        uint256 o2 = market.postOffer(evil, 10_000, 585, uint64(block.timestamp) + TTL);
        evil.approve(address(market), 20_000);
        vm.stopPrank();
        uint256 p1 = _propose(bob, o1, 585, 585);
        uint256 p2 = _propose(bob, o2, 585, 585);
        vm.prank(bob);
        brl.approve(address(market), 2 * 59_085);

        bytes32 t1 = market.termsHash(p1);
        bytes32 t2 = market.termsHash(p2);
        bytes[4] memory calls = [
            abi.encodeCall(SecondaryMarket.acceptProposal, (p2, t2)),
            abi.encodeCall(SecondaryMarket.acceptProposal, (p1, t1)),
            abi.encodeCall(SecondaryMarket.cancelOffer, (o1, market.offerHash(o1))),
            abi.encodeCall(SecondaryMarket.cancelProposal, (p1, t1))
        ];
        for (uint256 i; i < calls.length; i++) {
            evil.arm(address(market), calls[i]);
            vm.prank(alice);
            vm.expectRevert(ReentrancyGuard.ReentrancyGuardReentrantCall.selector);
            market.acceptProposal(p1, t1);
        }
        assertEq(evil.balanceOf(alice), EUR_ALICE);
        assertEq(brl.balanceOf(bob), BRL_BOB);
        assertEq(uint8(market.offerStatus(o1)), uint8(SecondaryMarket.Status.Open));
        assertEq(uint8(market.offerStatus(o2)), uint8(SecondaryMarket.Status.Open));

        // Gancho que engole o revert da reentrada e segue: a reentrada nao
        // tem efeito e a liquidacao externa termina normalmente, uma vez.
        evil.armSwallow(address(market), calls[0]);
        _accept(alice, p1);
        assertFalse(evil.lastHookOk(), "reentrada barrada");
        assertEq(uint8(market.offerStatus(o2)), uint8(SecondaryMarket.Status.Open), "o2 intacta");
        assertEq(evil.balanceOf(bob), 10_000, "uma unica entrega");
    }

    // ----------------------------------------------------------------- eventos

    function test_Events() public {
        uint64 exp = uint64(block.timestamp) + TTL;
        vm.expectEmit(true, true, true, false, address(market));
        emit SecondaryMarket.OfferPosted(1, alice, address(eur), 10_000, 585, exp, bytes32(0));
        vm.prank(alice);
        uint256 offerId = market.postOffer(eur, 10_000, 585, exp);
        bytes32 oh = market.offerHash(offerId);

        // Recria o evento com o hash correto (checagem completa dos dados).
        vm.prank(alice);
        uint256 offer2 = market.postOffer(eur, 100, 100, exp);
        bytes32 oh2 = market.offerHash(offer2);
        assertTrue(oh2 != oh, "hash muda com os termos");

        vm.recordLogs();
        vm.prank(bob);
        uint256 pid = market.submitProposal(offerId, oh, 585, 585, exp, initialCommitments);
        bytes32 th = market.termsHash(pid);
        Vm.Log[] memory logs = vm.getRecordedLogs();
        assertEq(logs.length, 1);
        assertEq(logs[0].topics[0], SecondaryMarket.ProposalSubmitted.selector);
        (uint256 price, uint256 maxFee, uint64 pexp, uint256 gross, address rcpt, bytes32 loggedHash) =
            abi.decode(logs[0].data, (uint256, uint256, uint64, uint256, address, bytes32));
        assertEq(rcpt, treasury, "destinatario congelado no evento");
        assertEq(price, 585);
        assertEq(maxFee, 585);
        assertEq(pexp, exp);
        assertEq(gross, 58_500);
        assertEq(loggedHash, th);

        _approveAll(alice, 10_000, bob, 59_085);
        vm.expectEmit(true, true, true, true, address(market));
        emit SecondaryMarket.Settled(offerId, pid, alice, bob, address(eur), 10_000, 585, 58_500, 585, treasury);
        vm.prank(alice);
        market.acceptProposal(pid, th);

        uint256 p2 = _propose(bob, offer2, 100, 1);
        bytes32 th2 = market.termsHash(p2);
        vm.expectEmit(true, true, false, false, address(market));
        emit SecondaryMarket.ProposalCancelled(p2, bob);
        vm.prank(bob);
        market.cancelProposal(p2, th2);

        vm.expectEmit(true, true, false, false, address(market));
        emit SecondaryMarket.OfferCancelled(offer2, alice);
        vm.prank(alice);
        market.cancelOffer(offer2, oh2);

        vm.expectEmit(false, false, false, true, address(market));
        emit SecondaryMarket.FeeUpdated(100, 150);
        vm.prank(gestor);
        market.setFeeBps(150);

        vm.expectEmit(true, false, false, true, address(market));
        emit SecondaryMarket.AssetListed(address(eur), false);
        vm.prank(gestor);
        market.setAssetListed(eur, false);
    }

    function test_OfferPostedEventCarriesHash() public {
        uint64 exp = uint64(block.timestamp) + TTL;
        vm.recordLogs();
        vm.prank(alice);
        uint256 offerId = market.postOffer(eur, 10_000, 585, exp);
        Vm.Log[] memory logs = vm.getRecordedLogs();
        assertEq(logs[0].topics[0], SecondaryMarket.OfferPosted.selector);
        assertEq(uint256(logs[0].topics[1]), offerId);
        assertEq(address(uint160(uint256(logs[0].topics[2]))), alice);
        assertEq(address(uint160(uint256(logs[0].topics[3]))), address(eur));
        (uint256 q, uint256 ask, uint64 e, bytes32 h) = abi.decode(logs[0].data, (uint256, uint256, uint64, bytes32));
        assertEq(q, 10_000);
        assertEq(ask, 585);
        assertEq(e, exp);
        assertEq(h, market.offerHash(offerId));
    }

    // --------------------------------------------------- admin e validacoes

    function test_Admin_ListingPauseAndInputs() public {
        bytes32 role = market.MARKET_ADMIN_ROLE();
        vm.prank(alice);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, role)
        );
        market.setAssetListed(eur, false);
        vm.startPrank(gestor);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidAsset.selector, address(brl)));
        market.setAssetListed(brl, true);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.InvalidAsset.selector, address(0)));
        market.setAssetListed(CompliantToken(address(0)), true);
        vm.stopPrank();

        uint64 exp = uint64(block.timestamp) + TTL;
        vm.startPrank(alice);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.AssetNotListed.selector, address(share)));
        market.postOffer(share, 1, 1, exp);
        vm.expectRevert(SecondaryMarket.ZeroQuantity.selector);
        market.postOffer(eur, 0, 1, exp);
        vm.expectRevert(SecondaryMarket.ZeroPrice.selector);
        market.postOffer(eur, 1, 0, exp);
        vm.stopPrank();

        // Pausa: barra publicacao, proposta e aceite; cancelamento continua.
        (uint256 offerId, uint256 pid) = _specOrder();
        _approveAll(alice, 10_000, bob, 59_085);
        vm.prank(gestor);
        market.pause();
        vm.prank(alice);
        vm.expectRevert(SecondaryMarket.MarketIsPaused.selector);
        market.postOffer(eur, 1, 1, exp);
        bytes32 oh = market.offerHash(offerId);
        vm.prank(bob);
        vm.expectRevert(SecondaryMarket.MarketIsPaused.selector);
        market.submitProposal(offerId, oh, 585, 585, exp, initialCommitments);
        _expectAcceptRevert(alice, pid, abi.encodeWithSelector(SecondaryMarket.MarketIsPaused.selector));
        vm.prank(gestor);
        market.unpause();

        // Retirar o ativo da lista barra a liquidacao de ofertas antigas.
        vm.prank(gestor);
        market.setAssetListed(eur, false);
        _expectAcceptRevert(alice, pid, abi.encodeWithSelector(SecondaryMarket.AssetNotListed.selector, address(eur)));
        vm.prank(gestor);
        market.setAssetListed(eur, true);
        _accept(alice, pid);

        assertEq(eur.balanceOf(bob), 10_000);
    }

    function test_CancelWorksWhilePaused() public {
        (uint256 offerId, uint256 pid) = _specOrder();
        vm.prank(gestor);
        market.pause();
        _cancelProposal(bob, pid);
        _cancelOffer(alice, offerId);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Cancelled));
    }

    function test_AmountTooLarge() public {
        uint128 big = type(uint128).max;
        vm.prank(alice);
        vm.expectRevert(SecondaryMarket.AmountTooLarge.selector);
        market.postOffer(eur, big, big, uint64(block.timestamp) + TTL);
    }

    function test_UnknownIds() public {
        assertEq(uint8(market.offerStatus(42)), uint8(SecondaryMarket.Status.None));
        assertEq(uint8(market.proposalStatus(42)), uint8(SecondaryMarket.Status.None));
        vm.startPrank(alice);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.UnknownOffer.selector, 42));
        market.cancelOffer(42, bytes32(0));
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.UnknownProposal.selector, 42));
        market.cancelProposal(42, bytes32(0));
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.UnknownOffer.selector, 42));
        market.submitProposal(42, bytes32(0), 1, 1, uint64(block.timestamp) + TTL, initialCommitments);
        vm.stopPrank();
    }

    // -------------------------------------------------------------------- fuzz

    function testFuzz_CancelWorksWhilePaused(uint64 elapsed) public {
        (uint256 offerId, uint256 pid) = _specOrder();
        vm.warp(T0 + bound(elapsed, 0, TTL - 1));
        vm.prank(gestor);
        market.pause();
        _cancelProposal(bob, pid);
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Cancelled));
        _cancelOffer(alice, offerId);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Cancelled));
    }

    function testFuzz_FeeLimits(uint16 bps, uint128 maxFee) public {
        uint16 invalidBps = uint16(bound(bps, 201, type(uint16).max));
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.FeeTooHigh.selector, invalidBps, 200));
        market.setFeeBps(invalidBps);

        // Bruto de 10.000 centavos para testar maxFee sem rejeição por arredondamento.
        bps = uint16(bound(bps, 1, 200));
        vm.prank(gestor);
        market.setFeeBps(bps);
        maxFee = uint128(bound(maxFee, 0, 2 * uint256(bps)));
        uint256 offerId = _post(alice, 10_000, 100);
        uint256 pid = _propose(bob, offerId, 100, maxFee);
        _approveAll(alice, 10_000, bob, 10_000 + bps);
        if (maxFee < bps) {
            _expectAcceptRevert(alice, pid, abi.encodeWithSelector(SecondaryMarket.FeeAboveMax.selector, bps, maxFee));
            assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Open));
        } else {
            _accept(alice, pid);
            assertEq(brl.balanceOf(treasury), bps);
        }
    }

    /// Conservacao dos dois tokens na liquidacao, valores pela formula
    /// documentada e mercado sem saldo.
    function testFuzz_SettlementConservesBothTokens(uint128 qty, uint128 price, uint16 bps) public {
        qty = uint128(bound(qty, 1, EUR_ALICE));
        price = uint128(bound(price, 1, 10_000)); // ate 100,00 BRL por unidade
        bps = uint16(bound(bps, 0, market.MAX_FEE_BPS()));
        vm.prank(gestor);
        market.setFeeBps(bps);

        uint256 offerId = _post(alice, qty, price);
        uint256 pid;
        uint256 gross;
        uint256 fee;
        {
            uint256 expectedGross = (uint256(qty) * price + 99) / 100;
            uint256 expectedFee = (expectedGross * bps + 9_999) / 10_000;
            if (expectedFee * 10_000 > expectedGross * 200) {
                _expectEffectiveFeeAtSubmit(offerId, price, expectedFee, expectedGross);
                return;
            }
            pid = _propose(bob, offerId, price, type(uint128).max);
            (gross, fee) = market.quote(pid);
            assertEq(gross, expectedGross, "gross = ceil(q*p/100)");
            assertEq(fee, expectedFee, "fee = ceil(gross*bps/1e4)");
            assertLe(fee * 10_000, gross * 200);
        }
        if (gross + fee > BRL_BOB) _issueBrl(bob, gross + fee - BRL_BOB);
        _approveAll(alice, qty, bob, gross + fee);
        uint256 bobBefore = brl.balanceOf(bob);

        uint256 eurSum = eur.balanceOf(alice) + eur.balanceOf(bob) + eur.balanceOf(treasury);
        uint256 brlSum = brl.balanceOf(alice) + brl.balanceOf(bob) + brl.balanceOf(treasury);
        uint256 eurSupply = eur.totalSupply();
        uint256 brlSupply = brl.totalSupply();

        _accept(alice, pid);

        assertEq(eur.balanceOf(alice) + eur.balanceOf(bob) + eur.balanceOf(treasury), eurSum, "EUR conservado");
        assertEq(brl.balanceOf(alice) + brl.balanceOf(bob) + brl.balanceOf(treasury), brlSum, "BRL conservado");
        assertEq(eur.totalSupply(), eurSupply);
        assertEq(brl.totalSupply(), brlSupply);
        assertEq(eur.balanceOf(bob), qty);
        assertEq(brl.balanceOf(alice), gross);
        assertEq(brl.balanceOf(treasury), fee);
        assertEq(brl.balanceOf(bob), bobBefore - gross - fee);
        assertEq(eur.balanceOf(address(market)), 0);
        assertEq(brl.balanceOf(address(market)), 0);
        // Preco efetivo nunca abaixo do proposto: gross * 100 >= q * p.
        assertGe(gross * 100, uint256(qty) * price);
    }

    /// A pre-validacao (`previewSettlement`) e a execucao concordam para
    /// saldos, allowances e credenciais aleatorios.
    function testFuzz_PreviewMatchesExecution(
        uint256 eurAllow,
        uint256 brlAllow,
        uint256 brlKeep,
        uint8 flags,
        uint256 cap
    ) public {
        if (flags & 8 != 0) {
            // Teto de BRL perto do valor que o vendedor recebe (fronteira exata
            // em 58.500). Aplicado antes da proposta: a versao fica congelada.
            CompliantToken.Policy memory pol = brl.policy();
            pol.maxBalance = bound(cap, 58_400, 58_600);
            vm.prank(gestor);
            brl.setPolicy(pol);
        }
        (uint256 offerId, uint256 pid) = _specOrder();
        eurAllow = bound(eurAllow, 9_990, 10_010);
        brlAllow = bound(brlAllow, 58_490, 59_100);
        brlKeep = bound(brlKeep, 58_490, 59_100);
        _approveAll(alice, eurAllow, bob, brlAllow);
        vm.prank(gestor);
        brl.redeem(bob, BRL_BOB - brlKeep); // resgate nao passa pelo teto
        if (flags & 1 != 0) {
            vm.prank(gestor);
            id.revoke(alice);
        }
        if (flags & 2 != 0) {
            vm.prank(gestor);
            id.revoke(treasury);
        }
        if (flags & 4 != 0) {
            vm.prank(gestor);
            brl.pause();
        }

        (bool ok,,,,) = market.previewSettlement(pid);
        bytes32 h = market.termsHash(pid);
        vm.prank(alice);
        (bool success,) = address(market).call(abi.encodeCall(SecondaryMarket.acceptProposal, (pid, h)));
        assertEq(success, ok, "preview divergiu da execucao");
        assertEq(
            uint8(market.offerStatus(offerId)),
            uint8(success ? SecondaryMarket.Status.Executed : SecondaryMarket.Status.Open)
        );
    }

    /// Uma oferta liquidada nunca liquida de novo, qualquer que seja a
    /// proposta, o hash, o chamador ou o tempo.
    function testFuzz_SettledOfferNeverSettlesAgain(uint8 extra, bytes32 h, uint8 callerSeed, uint32 dt) public {
        uint256 offerId = _post(alice, 10_000, 585);
        _issueBrl(carol, BRL_BOB);
        uint256 n = bound(extra, 1, 5);
        uint256[] memory pids = new uint256[](n + 1);
        pids[0] = _propose(bob, offerId, 585, 1000);
        for (uint256 i = 1; i <= n; i++) {
            pids[i] = _propose(i % 2 == 0 ? bob : carol, offerId, uint128(585 + i), 1000);
        }
        _approveAll(alice, type(uint256).max, bob, type(uint256).max);
        vm.prank(carol);
        brl.approve(address(market), type(uint256).max);
        _accept(alice, pids[0]);
        uint256 bobEur = eur.balanceOf(bob);

        vm.warp(block.timestamp + (dt % TTL));
        address[4] memory callers = [alice, bob, carol, gestor];
        address caller = callers[callerSeed % 4];
        for (uint256 i; i <= n; i++) {
            bytes32 good = market.termsHash(pids[i]);
            vm.prank(caller);
            (bool s1,) = address(market).call(abi.encodeCall(SecondaryMarket.acceptProposal, (pids[i], good)));
            vm.prank(caller);
            (bool s2,) = address(market).call(abi.encodeCall(SecondaryMarket.acceptProposal, (pids[i], h)));
            assertFalse(s1 || s2, "oferta liquidada aceitou de novo");
        }
        assertEq(eur.balanceOf(bob), bobEur);
        assertEq(eur.balanceOf(carol), 0);
        assertEq(eur.balanceOf(alice), EUR_ALICE - 10_000);
    }
}

