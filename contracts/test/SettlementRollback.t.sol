// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {MarketBase} from "./MarketBase.t.sol";
import {SecondaryMarket} from "../src/SecondaryMarket.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";

contract SettlementRollbackTest is MarketBase {
    error PaymentUnavailable();

    function _snapshot(uint256 offerId, uint256 pid) private view returns (bytes32) {
        return keccak256(abi.encode(
            eur.balanceOf(alice), eur.balanceOf(bob), eur.balanceOf(treasury), eur.totalSupply(),
            brl.balanceOf(alice), brl.balanceOf(bob), brl.balanceOf(treasury), brl.totalSupply(),
            eur.allowance(alice, address(market)), brl.allowance(bob, address(market)),
            market.offerStatus(offerId), market.proposalStatus(pid), market.termsHash(pid)
        ));
    }

    function testFuzz_RollbackAfterPaymentTokenFailure(uint128 qty, uint128 price, bool feeLeg) public {
        qty = uint128(bound(qty, 1, 2_000));
        // Mantem tarifa positiva dentro do novo dominio do aceite (gross >= 50).
        uint256 minPrice = 4_900 / qty + 1;
        price = uint128(bound(price, minPrice, minPrice > 2_000 ? minPrice : 2_000));
        uint256 offerId = _post(alice, qty, price);
        uint256 pid = _propose(bob, offerId, price, type(uint128).max);
        (uint256 gross, uint256 fee) = market.quote(pid);
        _approveAll(alice, qty, bob, gross + fee);
        (bool ok,,,,) = market.previewSettlement(pid);
        assertTrue(ok, "pre-validacao deve passar");
        assertGt(fee, 0, "terceira perna deve existir");

        bytes32 before_ = _snapshot(offerId, pid);
        vm.mockCallRevert(
            address(brl),
            abi.encodeCall(IERC20.transferFrom, (bob, feeLeg ? treasury : alice, feeLeg ? fee : gross)),
            abi.encodeWithSelector(PaymentUnavailable.selector)
        );
        _expectAcceptRevert(alice, pid, abi.encodeWithSelector(PaymentUnavailable.selector));
        assertEq(_snapshot(offerId, pid), before_, "revert deve desfazer saldo, allowance e ordens");

        vm.clearMockedCalls();
        _accept(alice, pid);
        assertEq(uint8(market.offerStatus(offerId)), uint8(SecondaryMarket.Status.Executed));
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Executed));
    }
}
