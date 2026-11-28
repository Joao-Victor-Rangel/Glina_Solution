// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {GlinaBase} from "./Base.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";

/// @notice R01: positivo e negativo para cada uma das quatro politicas, em
///         todos os caminhos de movimentacao.
contract PoliciesTest is GlinaBase {
    // ------------------------------------------------------------ fluxo valido

    function test_ValidTransfer_AfterLockup() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        _assertReason(alice, bob, 40, CompliantToken.Reason.OK);
        vm.prank(alice);
        share.transfer(bob, 40);
        assertEq(share.balanceOf(alice), 60);
        assertEq(share.balanceOf(bob), 40);
        assertEq(share.totalSupply(), 100);
    }

    // ------------------------------------------------ politica 1: carteira aprovada

    function test_RevertWhen_RecipientNotApproved() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        _assertReason(alice, dave, 10, CompliantToken.Reason.RECIPIENT_NOT_APPROVED);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, dave));
        share.transfer(dave, 10);
    }

    function test_RevertWhen_SenderRevoked_BalanceKept() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        vm.prank(gestor);
        id.revoke(alice);
        assertEq(share.balanceOf(alice), 100, "revogar nao confisca");
        _assertReason(alice, bob, 10, CompliantToken.Reason.SENDER_NOT_APPROVED);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, alice));
        share.transfer(bob, 10);
    }

    function test_RevertWhen_CredentialExpired() public {
        _issueShare(alice, 100);
        vm.warp(T0 + 365 days); // expiresAt <= agora
        _assertReason(alice, bob, 10, CompliantToken.Reason.SENDER_NOT_APPROVED);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, alice));
        share.transfer(bob, 10);
    }

    function test_RevertWhen_IssueToUnapproved() public {
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, dave));
        share.issue(dave, 1);
    }

    // --------------------------------------------------- politica 2: jurisdicao

    function test_RevertWhen_RecipientGroupNotAllowed() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        _assertReason(alice, carol, 10, CompliantToken.Reason.RECIPIENT_JURISDICTION);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.JurisdictionDenied.selector, carol));
        share.transfer(carol, 10);
    }

    function test_RevertWhen_IssueToGroupNotAllowed() public {
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.JurisdictionDenied.selector, carol));
        share.issue(carol, 1);
    }

    function test_Jurisdiction_GestorWidensPolicy() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        CompliantToken.Policy memory p = share.policy();
        p.allowedGroups |= uint256(1) << GROUP_B;
        vm.prank(gestor);
        share.setPolicy(p);
        vm.prank(alice);
        share.transfer(carol, 10);
        assertEq(share.balanceOf(carol), 10);
    }

    function test_Currency_AcceptsBothGroups() public {
        vm.prank(gestor);
        eur.issue(alice, 50_000); // 500,00 EUR
        vm.prank(alice);
        eur.transfer(carol, 12_345);
        assertEq(eur.balanceOf(carol), 12_345);
        assertEq(eur.decimals(), 2);
    }

    // ----------------------------------------------------- politica 3: carencia

    function test_RevertWhen_LockupActive() public {
        _issueShare(alice, 100);
        _assertReason(alice, bob, 10, CompliantToken.Reason.LOCKUP_ACTIVE);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.LockupActive.selector, 0, 10));
        share.transfer(bob, 10);

        vm.warp(T0 + LOCKUP - 1); // fronteira: 1 segundo antes
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.LockupActive.selector, 0, 10));
        share.transfer(bob, 10);

        vm.warp(T0 + LOCKUP); // fronteira: libera exatamente no prazo
        vm.prank(alice);
        share.transfer(bob, 10);
    }

    function test_Lockup_NewIssueExtendsWholeLock() public {
        _issueShare(alice, 100);
        vm.warp(T0 + 20 days);
        _issueShare(alice, 50);
        vm.warp(T0 + LOCKUP + 1); // primeira emissao ja venceria, mas a trava foi estendida
        assertEq(share.lockedBalanceOf(alice), 150, "trava conservadora");
        vm.warp(T0 + 20 days + LOCKUP);
        assertEq(share.lockedBalanceOf(alice), 0);
    }

    function test_Lockup_SecondaryReceiptIsFree() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        vm.prank(alice);
        share.transfer(bob, 40);
        vm.prank(bob); // bob recebeu no secundario: sem carencia
        share.transfer(alice, 40);
    }

    // -------------------------------------------------- politica 4: concentracao

    function test_RevertWhen_ConcentrationExceeded_Transfer() public {
        _issueShare(alice, 100);
        _issueShare(bob, 950);
        vm.warp(T0 + LOCKUP);
        _assertReason(alice, bob, 51, CompliantToken.Reason.CONCENTRATION_EXCEEDED);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.ConcentrationExceeded.selector, 1001, CAP));
        share.transfer(bob, 51);

        vm.prank(alice); // fronteira: exatamente no teto passa
        share.transfer(bob, 50);
        assertEq(share.balanceOf(bob), CAP);
    }

    function test_RevertWhen_ConcentrationExceeded_Issue() public {
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.ConcentrationExceeded.selector, CAP + 1, CAP));
        share.issue(bob, CAP + 1);
    }

    function test_LoweringCap_BlocksEntryOnly() public {
        _issueShare(alice, 100);
        _issueShare(bob, 900);
        vm.warp(T0 + LOCKUP);
        CompliantToken.Policy memory p = share.policy();
        p.maxBalance = 500;
        vm.prank(gestor);
        share.setPolicy(p);
        assertEq(share.balanceOf(bob), 900, "reduzir teto nao confisca");

        _assertReason(alice, bob, 1, CompliantToken.Reason.CONCENTRATION_EXCEEDED);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.ConcentrationExceeded.selector, 901, 500));
        share.transfer(bob, 1);

        _assertReason(alice, bob, 0, CompliantToken.Reason.OK); // nada entra: teto nao se aplica
        vm.prank(bob); // saida continua livre
        share.transfer(alice, 100);
        vm.prank(bob); // autotransferencia nao muda a posicao
        share.transfer(bob, 10);
        vm.prank(gestor); // resgate continua possivel
        share.redeem(bob, 300);
        assertEq(share.balanceOf(bob), 500);
    }

    // ------------------------------------------------- emissao: bordas (Codex r01)

    function test_RevertWhen_ZeroIssue_LockUnchanged() public {
        _issueShare(alice, 100);
        vm.warp(T0 + 29 days);
        (bool ok, CompliantToken.Reason r) = share.canIssue(alice, 0);
        assertFalse(ok);
        assertEq(uint8(r), uint8(CompliantToken.Reason.ZERO_ISSUE));
        vm.prank(gestor);
        vm.expectRevert(CompliantToken.ZeroIssue.selector);
        share.issue(alice, 0);
        vm.warp(T0 + LOCKUP); // vencimento original continua valendo
        vm.prank(alice);
        share.transfer(bob, 100);
    }

    function test_SupplyLimit_NoPanic() public {
        _attestReserve(eur, type(uint256).max); // lastro suficiente para o limite do supply (R10)
        vm.prank(gestor);
        eur.issue(alice, type(uint256).max);
        (bool ok, CompliantToken.Reason r) = eur.canIssue(bob, 1);
        assertFalse(ok);
        assertEq(uint8(r), uint8(CompliantToken.Reason.SUPPLY_LIMIT));
        vm.prank(gestor);
        vm.expectRevert(CompliantToken.SupplyLimit.selector);
        eur.issue(bob, 1);

        CompliantToken.Policy memory p = eur.policy();
        p.maxBalance = 1000; // teto ativo com saldo gigante: consulta nao pode dar Panic
        vm.prank(gestor);
        eur.setPolicy(p);
        (ok, r) = eur.canIssue(alice, 1);
        assertFalse(ok);
        (ok, r) = eur.canTransfer(bob, alice, 0);
        assertTrue(ok, "valor zero nao estoura nem bate no teto");
    }

    function test_CapComparison_ExactAndAbove() public view {
        (bool ok,) = share.canIssue(bob, CAP);
        assertTrue(ok);
        (bool ok2, CompliantToken.Reason r) = share.canIssue(bob, CAP + 1);
        assertFalse(ok2);
        assertEq(uint8(r), uint8(CompliantToken.Reason.CONCENTRATION_EXCEEDED));
    }

    function test_InvalidAddressReason() public view {
        (bool ok, CompliantToken.Reason r) = share.canTransfer(address(0), bob, 0);
        assertFalse(ok);
        assertEq(uint8(r), uint8(CompliantToken.Reason.INVALID_ADDRESS));
        (ok, r) = share.canTransfer(alice, address(0), 0);
        assertEq(uint8(r), uint8(CompliantToken.Reason.INVALID_ADDRESS));
        (ok, r) = share.canIssue(address(0), 1);
        assertEq(uint8(r), uint8(CompliantToken.Reason.INVALID_ADDRESS));
    }

    // ------------------------------------------- caminho alternativo: transferFrom

    function test_TransferFrom_EnforcesSameGuards() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        vm.prank(alice);
        share.approve(spender, 100);

        vm.prank(spender);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, dave));
        share.transferFrom(alice, dave, 10);

        vm.prank(spender);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.JurisdictionDenied.selector, carol));
        share.transferFrom(alice, carol, 10);

        vm.prank(spender); // operador sem credencial pode movimentar entre partes elegiveis
        share.transferFrom(alice, bob, 10);
        assertEq(share.balanceOf(bob), 10);
    }

    function test_TransferFrom_LockupCapPauseExpiryAllowance() public {
        _issueShare(alice, 100);
        _issueShare(bob, 990);
        vm.prank(alice);
        share.approve(spender, 50);

        // carencia ativa
        vm.prank(spender);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.LockupActive.selector, 0, 10));
        share.transferFrom(alice, bob, 10);

        vm.warp(T0 + LOCKUP);
        // teto excedido
        vm.prank(spender);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.ConcentrationExceeded.selector, 1001, CAP));
        share.transferFrom(alice, bob, 11);

        // allowance insuficiente: pre-validacao avisa
        (bool ok, CompliantToken.Reason r) = share.canTransferFrom(spender, alice, bob, 60);
        assertFalse(ok);
        assertEq(uint8(r), uint8(CompliantToken.Reason.CONCENTRATION_EXCEEDED));
        (ok, r) = share.canTransferFrom(spender, alice, bob, 10);
        assertTrue(ok);
        (ok, r) = share.canTransferFrom(dave, alice, bob, 10);
        assertEq(uint8(r), uint8(CompliantToken.Reason.INSUFFICIENT_ALLOWANCE));

        // pausa
        vm.prank(gestor);
        share.pause();
        vm.prank(spender);
        vm.expectRevert(CompliantToken.TokenPaused.selector);
        share.transferFrom(alice, bob, 10);
        vm.prank(gestor);
        share.unpause();

        // remetente expirado
        vm.warp(T0 + 365 days);
        vm.prank(spender);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, alice));
        share.transferFrom(alice, bob, 10);
    }

    function test_CanTransferFrom_AllowanceExactAndInfinite() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        vm.prank(alice);
        share.approve(spender, 10);
        (bool ok,) = share.canTransferFrom(spender, alice, bob, 10);
        assertTrue(ok, "allowance exata");
        (ok,) = share.canTransferFrom(spender, alice, bob, 11);
        assertFalse(ok, "allowance curta");
        vm.prank(alice);
        share.approve(spender, type(uint256).max);
        (ok,) = share.canTransferFrom(spender, alice, bob, 100);
        assertTrue(ok, "allowance infinita");
        vm.prank(spender);
        share.transferFrom(alice, bob, 100);
    }

    // ------------------------------------------------- matriz de permissoes

    function test_RevertWhen_NonRoleCallsAdminFunctions() public {
        _issueShare(bob, 10);
        bytes32 redeemer = share.REDEEMER_ROLE();
        bytes32 pauser = share.PAUSER_ROLE();
        bytes32 registrar = id.REGISTRAR_ROLE();

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, redeemer));
        share.redeem(bob, 1);

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, pauser));
        share.pause();

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, pauser));
        share.unpause();

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, registrar));
        id.revoke(bob);
    }

    function test_SeparatedRoles() public {
        address issuer = makeAddr("emissor");
        bytes32 issuerRole = share.ISSUER_ROLE();
        vm.prank(gestor);
        share.grantRole(issuerRole, issuer);
        vm.prank(issuer);
        share.issue(bob, 5);
        bytes32 policyRole = share.POLICY_ADMIN_ROLE();
        CompliantToken.Policy memory p = share.policy();
        vm.prank(issuer); // emissor nao administra politica
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, issuer, policyRole));
        share.setPolicy(p);
        vm.prank(gestor);
        share.revokeRole(issuerRole, issuer);
        vm.prank(issuer);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, issuer, issuerRole));
        share.issue(bob, 5);
    }

    // --------------------------------------------------------------- eventos

    event PolicyUpdated(uint32 indexed version, uint256 maxBalance, uint256 allowedGroups, uint64 lockupSeconds);
    event Issued(address indexed to, uint256 amount, uint64 lockedUntil);
    event Redeemed(address indexed from, uint256 amount, address indexed operator);

    function test_Events() public {
        vm.expectEmit(address(share));
        emit Issued(alice, 100, T0 + LOCKUP);
        _issueShare(alice, 100);

        CompliantToken.Policy memory p = share.policy();
        p.maxBalance = 2000;
        vm.expectEmit(address(share));
        emit PolicyUpdated(2, 2000, p.allowedGroups, p.lockupSeconds);
        vm.prank(gestor);
        share.setPolicy(p);

        vm.expectEmit(address(share));
        emit Redeemed(alice, 40, gestor);
        vm.prank(gestor);
        share.redeem(alice, 40);
    }

    // ------------------------------------------------------- governanca (R07)

    function test_RevertWhen_NonAdminSetsPolicy() public {
        CompliantToken.Policy memory p = share.policy();
        p.maxBalance = type(uint256).max;
        bytes32 role = share.POLICY_ADMIN_ROLE(); // ler antes do prank: chamada externa consumiria o prank
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, role));
        share.setPolicy(p);
    }

    function test_PolicyVersionIncrements() public {
        assertEq(share.policyVersion(), 1);
        CompliantToken.Policy memory p = share.policy();
        p.maxBalance = 2000;
        vm.prank(gestor);
        share.setPolicy(p);
        assertEq(share.policyVersion(), 2);
        assertEq(share.policy().maxBalance, 2000);
    }

    function test_RevertWhen_InvalidPolicy() public {
        CompliantToken.Policy memory p = share.policy();
        p.allowedGroups = 0;
        vm.prank(gestor);
        vm.expectRevert(CompliantToken.InvalidPolicy.selector);
        share.setPolicy(p);

        p = share.policy();
        p.lockupSeconds = share.MAX_LOCKUP() + 1;
        vm.prank(gestor);
        vm.expectRevert(CompliantToken.InvalidPolicy.selector);
        share.setPolicy(p);
    }

    function test_RevertWhen_NonIssuerIssues() public {
        bytes32 role = share.ISSUER_ROLE();
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, role));
        share.issue(alice, 1);
    }

    function test_RevertWhen_NonRegistrarIssuesCredential() public {
        bytes32 role = id.REGISTRAR_ROLE();
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, role));
        id.issue(dave, GROUP_A, T0 + 1 days);
    }

    function test_RevertWhen_CredentialExpiryInvalid() public {
        vm.startPrank(gestor);
        vm.expectRevert(abi.encodeWithSelector(IdentityRegistry.InvalidExpiry.selector, T0));
        id.issue(dave, GROUP_A, T0);
        uint64 tooFar = T0 + id.MAX_VALIDITY() + 1;
        vm.expectRevert(abi.encodeWithSelector(IdentityRegistry.InvalidExpiry.selector, tooFar));
        id.issue(dave, GROUP_A, tooFar);
        vm.stopPrank();
    }

    // -------------------------------------------------- pausa (modo restrito)

    function test_RevertWhen_Paused() public {
        _issueShare(alice, 100);
        vm.warp(T0 + LOCKUP);
        vm.prank(gestor);
        share.pause();
        _assertReason(alice, bob, 10, CompliantToken.Reason.PAUSED);
        vm.prank(alice);
        vm.expectRevert(CompliantToken.TokenPaused.selector);
        share.transfer(bob, 10);
        vm.prank(gestor);
        vm.expectRevert(CompliantToken.TokenPaused.selector);
        share.issue(bob, 1);
        vm.prank(gestor);
        share.unpause();
        vm.prank(alice);
        share.transfer(bob, 10);
    }

    // ----------------------------------------------------------- resgate

    function test_RedeemRevokedHolder_ClampsLock() public {
        _issueShare(alice, 100);
        vm.prank(gestor);
        id.revoke(alice);
        vm.prank(gestor);
        share.redeem(alice, 70);
        assertEq(share.balanceOf(alice), 30);
        (uint256 lockedAmount,) = share.lockOf(alice);
        assertEq(lockedAmount, 30, "trava nunca maior que o saldo");
        assertEq(share.totalSupply(), 30);
    }

    function testFuzz_RedeemWhilePausedRequiresRoleAndBalance(uint256 amount, uint256 excess) public {
        amount = bound(amount, 1, 100);
        excess = bound(excess, 101, type(uint256).max);
        _issueShare(alice, 100);
        bytes32 role = share.REDEEMER_ROLE();
        vm.startPrank(gestor);
        id.revoke(alice);
        share.pause();
        vm.stopPrank();

        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, bob, role));
        share.redeem(alice, amount);
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSignature("ERC20InsufficientBalance(address,uint256,uint256)", alice, 100, excess));
        share.redeem(alice, excess);

        vm.prank(gestor);
        share.redeem(alice, amount);
        (uint256 lockedAmount,) = share.lockOf(alice);
        assertEq(lockedAmount, 100 - amount);
        assertEq(share.balanceOf(alice), 100 - amount);
        assertEq(share.totalSupply(), 100 - amount);
    }
}
