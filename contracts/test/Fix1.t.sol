// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {MarketBase} from "./MarketBase.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";
import {SecondaryMarket} from "../src/SecondaryMarket.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";

contract Fix1Test is MarketBase {
    function test_SubmitRejectsTreasuryChangedSinceQuote() public {
        uint256 oid = _post(alice, 10_000, 585);
        bytes32 h = market.offerHash(oid);
        vm.prank(gestor);
        market.setFeeRecipient(carol);

        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.FeeRecipientChanged.selector, treasury, carol));
        market.submitProposal(oid, h, 585, 585, T0 + TTL, initialCommitments);
        assertEq(market.proposalCount(), 0);
        uint256 pid = _propose(bob, oid, 585, 585);
        (SecondaryMarket.Proposal memory p,) = market.getProposal(pid);
        assertEq(p.feeRecipient, carol);
    }

    function test_SubmitRejectsStaleVersionForEitherToken() public {
        uint256 oid = _post(alice, 10_000, 585);
        bytes32 h = market.offerHash(oid);
        for (uint256 i; i < 2; ++i) {
            CompliantToken token = i == 0 ? eur : brl;
            SecondaryMarket.ProposalCommitments memory expected = market.proposalCommitments(eur);
            CompliantToken.Policy memory p = token.policy();
            uint32 version = token.policyVersion();
            vm.prank(gestor);
            token.setPolicy(p);
            vm.prank(bob);
            vm.expectRevert(abi.encodeWithSelector(
                SecondaryMarket.PolicyVersionChanged.selector, address(token), version, version + 1
            ));
            market.submitProposal(oid, h, 585, 585, T0 + TTL, expected);
        }
        assertEq(market.proposalCount(), 0);
        _propose(bob, oid, 585, 585);
    }

    function test_SameVersionDifferentContentChangesTermsAndRejectsStaleQuote() public {
        uint256 oid = _post(alice, 10_000, 585);
        bytes32 offer = market.offerHash(oid);
        uint256 branch = vm.snapshotState();
        CompliantToken.Policy memory policy = eur.policy();
        policy.maxBalance = EUR_ALICE + 1;
        vm.prank(gestor);
        eur.setPolicy(policy);
        SecondaryMarket.ProposalCommitments memory old = market.proposalCommitments(eur);
        uint256 pid = _propose(bob, oid, 585, 585);
        bytes32 oldTerms = market.termsHash(pid);

        assertTrue(vm.revertToState(branch));
        policy.maxBalance += 1;
        vm.prank(gestor);
        eur.setPolicy(policy);
        bytes32 currentHash = eur.policyHash();
        assertEq(currentHash, keccak256(abi.encode(policy)));
        assertEq(eur.policyVersion(), old.assetPolicyVersion);
        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSelector(
            SecondaryMarket.PolicyHashChanged.selector, address(eur), old.assetPolicyHash, currentHash
        ));
        market.submitProposal(oid, offer, 585, 585, T0 + TTL, old);

        uint256 replacement = _propose(bob, oid, 585, 585);
        assertEq(replacement, pid);
        assertNotEq(market.termsHash(replacement), oldTerms);
        _approveAll(alice, 10_000, bob, 59_085);
        bytes32 currentTerms = market.termsHash(replacement);
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(
            SecondaryMarket.ProposalTermsMismatch.selector, currentTerms, oldTerms
        ));
        market.acceptProposal(replacement, oldTerms);
        _accept(alice, replacement);
    }

    function test_MarketRequiresExclusionAndZeroInitialBalances() public {
        vm.startPrank(gestor);
        SecondaryMarket other = new SecondaryMarket(brl, gestor, treasury, FEE_BPS);
        vm.expectRevert(SecondaryMarket.MarketCredentialNotExcluded.selector);
        other.setAssetListed(eur, true);
        id.issue(address(other), GROUP_A, T0 + TTL);
        eur.issue(address(other), 1);
        id.permanentlyExclude(address(other));
        vm.expectRevert(abi.encodeWithSelector(SecondaryMarket.NonzeroMarketBalance.selector, address(eur)));
        other.setAssetListed(eur, true);
        eur.redeem(address(other), 1);
        other.setAssetListed(eur, true);
        vm.stopPrank();
        assertTrue(other.isListed(address(eur)));
    }

    function test_MarketCannotBeCredentialedOrReceiveProjectTokens() public {
        address destination = address(market);
        vm.startPrank(gestor);
        vm.expectRevert(abi.encodeWithSelector(IdentityRegistry.WalletPermanentlyExcludedFromIdentity.selector, destination));
        id.issue(destination, GROUP_A, T0 + TTL);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, destination));
        eur.issue(destination, 1);
        vm.stopPrank();
        (bool allowed, CompliantToken.Reason reason) = brl.canTransfer(bob, destination, 1);
        assertFalse(allowed);
        assertEq(uint8(reason), uint8(CompliantToken.Reason.RECIPIENT_NOT_APPROVED));
        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, destination));
        brl.transfer(destination, 1);
        vm.prank(alice);
        eur.approve(carol, 1);
        vm.prank(carol);
        vm.expectRevert(abi.encodeWithSelector(CompliantToken.WalletNotApproved.selector, destination));
        eur.transferFrom(alice, destination, 1);
        assertEq(eur.allowance(alice, carol), 1);
    }

    function testFuzz_FirstExclusionInvalidatesOperatorAllowance(uint256 beforeExclusion, uint256 afterExclusion)
        public
    {
        beforeExclusion = bound(beforeExclusion, 1, type(uint256).max);
        afterExclusion = bound(afterExclusion, 1, type(uint256).max);
        address operator = address(new SecondaryMarket(brl, gestor, treasury, FEE_BPS));
        vm.prank(alice);
        eur.approve(operator, beforeExclusion);
        assertEq(eur.allowance(alice, operator), beforeExclusion);

        vm.prank(gestor);
        id.permanentlyExclude(operator);
        assertTrue(id.permanentlyExcluded(operator));
        assertEq(eur.allowance(alice, operator), 0);

        vm.prank(alice);
        eur.approve(operator, afterExclusion);
        vm.startPrank(gestor);
        vm.expectRevert(abi.encodeWithSelector(IdentityRegistry.WalletPermanentlyExcludedFromIdentity.selector, operator));
        id.issue(operator, GROUP_A, T0 + TTL);
        id.revoke(operator);
        id.permanentlyExclude(operator);
        vm.stopPrank();
        assertFalse(id.isVerified(operator));
        assertEq(eur.allowance(alice, operator), afterExclusion);
    }

    function test_RecredentialInvalidatesOwnerAndSpenderAllowances() public {
        vm.startPrank(alice);
        eur.approve(carol, type(uint256).max);
        eur.approve(bob, 10);
        vm.stopPrank();
        vm.startPrank(gestor);
        id.issue(alice, GROUP_A, T0 + TTL);
        assertEq(eur.allowance(alice, bob), 10, "renovacao preserva allowance");
        id.revoke(alice);
        vm.stopPrank();
        vm.prank(alice);
        eur.approve(bob, 20);
        vm.prank(gestor);
        id.issue(alice, GROUP_A, T0 + TTL);
        assertEq(eur.allowance(alice, bob), 0, "allowance da quarentena expirou");
        assertEq(eur.allowance(alice, carol), 0, "allowance infinita anterior expirou");

        vm.prank(alice);
        eur.approve(bob, 10);
        vm.startPrank(gestor);
        id.revoke(bob);
        id.issue(bob, GROUP_A, T0 + TTL);
        vm.stopPrank();
        vm.prank(bob);
        vm.expectRevert(abi.encodeWithSignature("ERC20InsufficientAllowance(address,uint256,uint256)", bob, 0, 1));
        eur.transferFrom(alice, carol, 1);
        vm.prank(alice);
        eur.approve(bob, 10);
        vm.prank(bob);
        eur.transferFrom(alice, carol, 1);
        assertEq(eur.allowance(alice, bob), 9);
    }

    function test_ExcludedMarketRetainsAllowanceAndAdminHandover() public {
        _approveAll(alice, 10_000, bob, 59_085);
        address operator = address(market);
        bytes32 root = id.DEFAULT_ADMIN_ROLE();
        vm.prank(carol);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, carol, root));
        id.permanentlyExclude(address(eur));
        uint128 generation = id.credentialGeneration(operator);
        vm.startPrank(gestor);
        id.revoke(operator);
        id.grantRole(root, carol);
        assertTrue(id.hasRole(root, carol));
        id.renounceRole(root, gestor);
        vm.stopPrank();
        assertFalse(id.hasRole(root, gestor));
        assertEq(id.credentialGeneration(operator), generation);
        assertEq(brl.allowance(bob, operator), 59_085);
        (, uint256 pid) = _specOrder();
        _accept(alice, pid);
    }
}
