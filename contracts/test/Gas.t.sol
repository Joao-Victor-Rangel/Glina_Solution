// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {Test} from "forge-std/Test.sol";
import {console2} from "forge-std/console2.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {GlinaBase} from "./Base.t.sol";
import {MarketBase} from "./MarketBase.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";
import {ReserveOracle} from "../src/ReserveOracle.sol";
import {SecondaryMarket} from "../src/SecondaryMarket.sol";
import {TokenizedCurrency} from "../src/TokenizedCurrency.sol";
import {PureERC20, ThreeTransfers} from "./gas/PureERC20.sol";

abstract contract GasMeasurements is Test {
    function _sample(string memory key, address caller, address target, bytes memory input)
        internal
        returns (bytes memory output)
    {
        vm.prank(caller);
        uint256 start = gasleft();
        (bool success, bytes memory result) = target.call(input);
        uint256 used = start - gasleft();
        if (!success) {
            assembly ("memory-safe") {
                revert(add(result, 32), mload(result))
            }
        }
        console2.log(string.concat("R08 ", key), used);
        return result;
    }

    function _sampleView(string memory key, address target, bytes memory input) internal view {
        uint256 start = gasleft();
        (bool success, bytes memory result) = target.staticcall(input);
        uint256 used = start - gasleft();
        assertTrue(success);
        (bool ok, CompliantToken.Reason reason) = abi.decode(result, (bool, CompliantToken.Reason));
        assertTrue(ok);
        assertEq(uint256(reason), uint256(CompliantToken.Reason.OK));
        console2.log(string.concat("R08 ", key), used);
    }
}

abstract contract GasTokenCases is GlinaBase, GasMeasurements {
    uint256 private constant SENDER_BALANCE = 500;
    uint256 private constant EXISTING_BALANCE = 100;
    uint256 private constant AMOUNT = 20;
    PureERC20 private pureToken;

    function _token() internal view virtual returns (CompliantToken);
    function _prefix() internal pure virtual returns (string memory);

    function setUp() public override {
        super.setUp();
        CompliantToken token = _token();
        if (address(token) == address(eur)) {
            CompliantToken.Policy memory matchedPolicy = share.policy();
            vm.prank(gestor);
            eur.setPolicy(matchedPolicy);
        }
        vm.startPrank(gestor);
        id.issue(dave, GROUP_A, T0 + 365 days);
        token.issue(alice, SENDER_BALANCE);
        vm.stopPrank();
        vm.warp(T0 + LOCKUP);
        if (address(token) == address(eur)) _attestReserve(eur, EUR_RESERVE);
        vm.prank(gestor);
        token.issue(bob, EXISTING_BALANCE);

        pureToken = new PureERC20();
        pureToken.mint(alice, SENDER_BALANCE);
        pureToken.mint(bob, EXISTING_BALANCE);
        vm.startPrank(alice);
        token.approve(spender, AMOUNT * 2);
        pureToken.approve(spender, AMOUNT * 2);
        vm.stopPrank();
    }

    function _moveTokens(address to, bool delegated) private {
        CompliantToken token = _token();
        string memory key = string.concat(
            _prefix(), delegated ? ".transferFrom." : ".transfer.", to == bob ? "funded" : "empty"
        );
        bytes memory input = delegated
            ? abi.encodeCall(IERC20.transferFrom, (alice, to, AMOUNT))
            : abi.encodeCall(IERC20.transfer, (to, AMOUNT));
        address caller = delegated ? spender : alice;
        assertTrue(abi.decode(_sample(key, caller, address(token), input), (bool)));
        assertTrue(abi.decode(_sample(string.concat(key, ".oz"), caller, address(pureToken), input), (bool)));
        assertEq(token.balanceOf(to), to == bob ? EXISTING_BALANCE + AMOUNT : AMOUNT);
        assertEq(token.balanceOf(to), pureToken.balanceOf(to));
    }

    function _issue(address to) private {
        string memory key = string.concat(_prefix(), ".issue.", to == bob ? "funded" : "empty");
        CompliantToken token = _token();
        _sample(key, gestor, address(token), abi.encodeCall(CompliantToken.issue, (to, AMOUNT)));
        _sample(string.concat(key, ".oz"), gestor, address(pureToken), abi.encodeCall(PureERC20.mint, (to, AMOUNT)));
        assertEq(token.balanceOf(to), to == bob ? EXISTING_BALANCE + AMOUNT : AMOUNT);
        assertEq(token.balanceOf(to), pureToken.balanceOf(to));
        assertEq(token.lockedBalanceOf(to), token.balanceOf(to));
    }

    function _redeem(uint256 amount, string memory scenario) private {
        string memory key = string.concat(_prefix(), ".redeem.", scenario);
        CompliantToken token = _token();
        _sample(key, gestor, address(token), abi.encodeCall(CompliantToken.redeem, (bob, amount)));
        _sample(string.concat(key, ".oz"), gestor, address(pureToken), abi.encodeCall(PureERC20.burn, (bob, amount)));
        assertEq(token.balanceOf(bob), EXISTING_BALANCE - amount);
        assertEq(token.balanceOf(bob), pureToken.balanceOf(bob));
        assertEq(token.lockedBalanceOf(bob), token.balanceOf(bob));
    }

    function _preview(address to, string memory operation, bytes memory input) private view {
        string memory key = string.concat(_prefix(), ".", operation, to == bob ? ".funded" : ".empty");
        _sampleView(key, address(_token()), input);
    }

    function test_Gas_TransferEmpty() public { _moveTokens(dave, false); }
    function test_Gas_TransferFunded() public { _moveTokens(bob, false); }
    function test_Gas_TransferFromEmpty() public { _moveTokens(dave, true); }
    function test_Gas_TransferFromFunded() public { _moveTokens(bob, true); }
    function test_Gas_IssueEmpty() public { _issue(dave); }
    function test_Gas_IssueFunded() public { _issue(bob); }
    function test_Gas_RedeemPartial() public { _redeem(AMOUNT, "partial"); }
    function test_Gas_RedeemFull() public { _redeem(EXISTING_BALANCE, "full"); }

    function test_Gas_CanTransferEmpty() public view {
        _preview(dave, "canTransfer", abi.encodeCall(CompliantToken.canTransfer, (alice, dave, AMOUNT)));
    }

    function test_Gas_CanTransferFunded() public view {
        _preview(bob, "canTransfer", abi.encodeCall(CompliantToken.canTransfer, (alice, bob, AMOUNT)));
    }

    function test_Gas_CanTransferFromEmpty() public view {
        _preview(dave, "canTransferFrom", abi.encodeCall(CompliantToken.canTransferFrom, (spender, alice, dave, AMOUNT)));
    }

    function test_Gas_CanTransferFromFunded() public view {
        _preview(bob, "canTransferFrom", abi.encodeCall(CompliantToken.canTransferFrom, (spender, alice, bob, AMOUNT)));
    }

    function test_Gas_CanIssueEmpty() public view {
        _preview(dave, "canIssue", abi.encodeCall(CompliantToken.canIssue, (dave, AMOUNT)));
    }

    function test_Gas_CanIssueFunded() public view {
        _preview(bob, "canIssue", abi.encodeCall(CompliantToken.canIssue, (bob, AMOUNT)));
    }

    function test_Gas_SetPolicy() public {
        CompliantToken token = _token();
        CompliantToken.Policy memory updated = CompliantToken.Policy(CAP + 1, 1 << GROUP_B, LOCKUP + 1);
        _sample(
            string.concat(_prefix(), ".setPolicy.update"),
            gestor,
            address(token),
            abi.encodeCall(CompliantToken.setPolicy, (updated))
        );
        CompliantToken.Policy memory policy = token.policy();
        assertEq(policy.maxBalance, updated.maxBalance);
        assertEq(policy.allowedGroups, updated.allowedGroups);
        assertEq(policy.lockupSeconds, updated.lockupSeconds);
        assertEq(token.policyVersion(), address(token) == address(eur) ? 3 : 2);
    }
}

contract GasShareTest is GasTokenCases {
    function _token() internal view override returns (CompliantToken) { return share; }
    function _prefix() internal pure override returns (string memory) { return "share"; }
}

contract GasCurrencyTest is GasTokenCases {
    function _token() internal view override returns (CompliantToken) { return eur; }
    function _prefix() internal pure override returns (string memory) { return "currency"; }
}

contract GasRegistryOracleTest is GlinaBase, GasMeasurements {
    bytes private firstSubmission;
    bytes private renewalSubmission;
    TokenizedCurrency private fresh;

    function setUp() public override {
        super.setUp();
        fresh = new TokenizedCurrency("Fresh EUR", "gEUR", "EUR", id, gestor, share.policy());
        vm.prank(gestor);
        fresh.setReserveOracle(oracle);
        vm.warp(T0 + 1);
        firstSubmission = _attestationCall(fresh);
        renewalSubmission = _attestationCall(eur);
    }

    function _attestationCall(TokenizedCurrency token) private view returns (bytes memory) {
        ReserveOracle.Attestation memory a = _nextAttestation(token, EUR_RESERVE + 1);
        return abi.encodeCall(ReserveOracle.submit, (a, _signAttestation(attestorKey, a)));
    }

    function _issueCredential(address wallet, string memory key) private {
        _sample(
            key, gestor, address(id), abi.encodeCall(IdentityRegistry.issue, (wallet, GROUP_B, T0 + 300 days))
        );
        assertTrue(id.isVerified(wallet));
        assertEq(id.eligibilityGroupOf(wallet), GROUP_B);
    }

    function _revokeCredential(address wallet, string memory key) private {
        _sample(key, gestor, address(id), abi.encodeCall(IdentityRegistry.revoke, (wallet)));
        assertFalse(id.isVerified(wallet));
    }

    function test_Gas_IssueNewCredential() public { _issueCredential(dave, "identity.issue.new"); }
    function test_Gas_RenewCredential() public { _issueCredential(alice, "identity.issue.renew"); }
    function test_Gas_RevokeCredential() public { _revokeCredential(alice, "identity.revoke.present"); }
    function test_Gas_RevokeAbsentCredential() public { _revokeCredential(dave, "identity.revoke.absent"); }

    function test_Gas_FirstAttestation() public {
        _sample("oracle.submit.first", dave, address(oracle), firstSubmission);
        assertEq(oracle.reserveOf(address(fresh)).sequence, 1);
    }

    function test_Gas_RenewAttestation() public {
        _sample("oracle.submit.renew", dave, address(oracle), renewalSubmission);
        assertEq(oracle.reserveOf(address(eur)).sequence, 2);
    }
}

contract GasOrdersTest is MarketBase, GasMeasurements {
    SecondaryMarket private emptyMarket;
    SecondaryMarket private offeredMarket;
    bytes private firstProposal;
    bytes private nextProposal;

    function setUp() public override {
        super.setUp();
        emptyMarket = _newMarket();
        offeredMarket = _newMarket();
        firstProposal = _prepareProposal(offeredMarket);
        nextProposal = _prepareProposal(market);
        vm.prank(bob);
        (bool success,) = address(market).call(nextProposal);
        require(success);
    }

    function _newMarket() private returns (SecondaryMarket result) {
        result = new SecondaryMarket(brl, gestor, treasury, FEE_BPS);
        vm.startPrank(gestor);
        id.permanentlyExclude(address(result));
        result.setAssetListed(eur, true);
        vm.stopPrank();
    }

    function _prepareProposal(SecondaryMarket target) private returns (bytes memory) {
        vm.prank(alice);
        uint256 offerId = target.postOffer(eur, 10_000, 585, T0 + TTL);
        return abi.encodeCall(SecondaryMarket.submitProposal, (offerId, target.offerHash(offerId), 585, 585, T0 + TTL, target.proposalCommitments(eur)));
    }

    function _postOffer(SecondaryMarket target, string memory key, uint256 expected) private {
        bytes memory input = abi.encodeCall(SecondaryMarket.postOffer, (eur, 10_000, 585, T0 + TTL));
        assertEq(abi.decode(_sample(key, alice, address(target), input), (uint256)), expected);
    }

    function test_Gas_PostFirstOffer() public { _postOffer(emptyMarket, "market.postOffer.first", 1); }
    function test_Gas_PostNextOffer() public { _postOffer(market, "market.postOffer.next", 2); }

    function test_Gas_SubmitFirstProposal() public {
        bytes memory output = _sample("market.submitProposal.first", bob, address(offeredMarket), firstProposal);
        assertEq(abi.decode(output, (uint256)), 1);
    }

    function test_Gas_SubmitNextProposal() public {
        bytes memory output = _sample("market.submitProposal.next", bob, address(market), nextProposal);
        assertEq(abi.decode(output, (uint256)), 2);
    }
}

abstract contract GasSettlementCases is MarketBase, GasMeasurements {
    uint256 private constant QUANTITY = 10_000;
    uint256 private constant GROSS = 58_500;
    uint256 private constant FEE = 585;
    PureERC20 private pureAsset;
    PureERC20 private purePayment;
    ThreeTransfers private plainOperator;
    ThreeTransfers private compliantOperator;
    bytes private acceptCall;

    function _seedBalance() internal pure virtual returns (uint256);
    function _scenario() internal pure virtual returns (string memory);

    function setUp() public override {
        super.setUp();
        uint256 initial = _seedBalance();
        pureAsset = new PureERC20();
        purePayment = new PureERC20();
        plainOperator = new ThreeTransfers();
        compliantOperator = new ThreeTransfers();
        pureAsset.mint(alice, EUR_ALICE);
        purePayment.mint(bob, BRL_BOB);
        if (initial != 0) {
            vm.startPrank(gestor);
            eur.issue(bob, initial);
            brl.issue(alice, initial);
            brl.issue(treasury, initial);
            vm.stopPrank();
            pureAsset.mint(bob, initial);
            purePayment.mint(alice, initial);
            purePayment.mint(treasury, initial);
        }
        _approveAll(alice, QUANTITY, bob, GROSS + FEE);
        vm.startPrank(alice);
        pureAsset.approve(address(plainOperator), QUANTITY);
        eur.approve(address(compliantOperator), QUANTITY);
        vm.stopPrank();
        vm.startPrank(bob);
        purePayment.approve(address(plainOperator), GROSS + FEE);
        brl.approve(address(compliantOperator), GROSS + FEE);
        vm.stopPrank();
        (, uint256 proposalId) = _specOrder();
        acceptCall = abi.encodeCall(SecondaryMarket.acceptProposal, (proposalId, market.termsHash(proposalId)));
    }

    function _sampleLegs(string memory key, ThreeTransfers operator, IERC20 asset, IERC20 payment) private {
        bytes memory input = abi.encodeCall(
            ThreeTransfers.move, (asset, payment, alice, bob, treasury, QUANTITY, GROSS, FEE)
        );
        _sample(key, alice, address(operator), input);
    }

    function _assertLegs(IERC20 asset, IERC20 payment) private view {
        uint256 initial = _seedBalance();
        assertEq(asset.balanceOf(alice), EUR_ALICE - QUANTITY);
        assertEq(asset.balanceOf(bob), initial + QUANTITY);
        assertEq(payment.balanceOf(bob), BRL_BOB - GROSS - FEE);
        assertEq(payment.balanceOf(alice), initial + GROSS);
        assertEq(payment.balanceOf(treasury), initial + FEE);
    }

    function test_Gas_ThreeTransferFrom() public {
        string memory key = string.concat("market.threeTransferFrom.", _scenario());
        _sampleLegs(key, compliantOperator, eur, brl);
        _sampleLegs(string.concat(key, ".oz"), plainOperator, pureAsset, purePayment);
        _assertLegs(eur, brl);
        _assertLegs(pureAsset, purePayment);
    }

    function test_Gas_AcceptProposal() public {
        _sample(string.concat("market.acceptProposal.", _scenario()), alice, address(market), acceptCall);
        _assertLegs(eur, brl);
        assertEq(uint256(market.offerStatus(1)), uint256(SecondaryMarket.Status.Executed));
        assertEq(uint256(market.proposalStatus(1)), uint256(SecondaryMarket.Status.Executed));
    }
}

contract GasSettlementEmptyTest is GasSettlementCases {
    function _seedBalance() internal pure override returns (uint256) { return 0; }
    function _scenario() internal pure override returns (string memory) { return "empty"; }
}

contract GasSettlementFundedTest is GasSettlementCases {
    function _seedBalance() internal pure override returns (uint256) { return 100; }
    function _scenario() internal pure override returns (string memory) { return "funded"; }
}
