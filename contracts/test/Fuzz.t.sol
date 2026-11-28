// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {GlinaBase} from "./Base.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";

/// @notice R06: a pre-validacao (`canTransfer`) e a execucao concordam para
///         entradas aleatorias, e transferencias conservam o supply.
contract FuzzTest is GlinaBase {
    address[4] internal actors;

    function setUp() public override {
        super.setUp();
        actors = [alice, bob, carol, dave];
        _issueShare(alice, 600);
        _issueShare(bob, 300);
    }

    function testFuzz_CanTransferMatchesExecution(uint8 fromSeed, uint8 toSeed, uint256 amount, uint32 elapsed)
        public
    {
        address from = actors[fromSeed % 4];
        address to = actors[toSeed % 4];
        amount = bound(amount, 0, 1200);
        vm.warp(T0 + uint256(elapsed % (400 days)));

        (bool ok,) = share.canTransfer(from, to, amount);
        uint256 supplyBefore = share.totalSupply();
        uint256 fromBefore = share.balanceOf(from);
        uint256 toBefore = share.balanceOf(to);

        vm.prank(from);
        (bool success,) = address(share).call(abi.encodeCall(share.transfer, (to, amount)));

        assertEq(success, ok, "pre-validacao divergiu da execucao");
        assertEq(share.totalSupply(), supplyBefore, "transferencia alterou o supply");
        if (success && from != to) {
            assertEq(share.balanceOf(from), fromBefore - amount);
            assertEq(share.balanceOf(to), toBefore + amount);
        }
        if (!success) {
            assertEq(share.balanceOf(from), fromBefore, "revert alterou saldo");
            assertEq(share.balanceOf(to), toBefore, "revert alterou saldo");
        }
    }

    /// transferFrom com operador, allowance aleatoria e endereco nulo entre os atores.
    function testFuzz_CanTransferFromMatchesExecution(
        uint8 fromSeed,
        uint8 toSeed,
        uint256 amount,
        uint256 allowanceAmt,
        uint32 elapsed
    ) public {
        address[5] memory pool = [alice, bob, carol, dave, address(0)];
        address from = pool[fromSeed % 5];
        address to = pool[toSeed % 5];
        amount = bound(amount, 0, 1200);
        allowanceAmt = bound(allowanceAmt, 0, 1300);
        vm.warp(T0 + uint256(elapsed % (400 days)));
        if (from != address(0)) {
            vm.prank(from);
            share.approve(spender, allowanceAmt);
        }

        (bool ok,) = share.canTransferFrom(spender, from, to, amount);
        uint256 supplyBefore = share.totalSupply();
        vm.prank(spender);
        (bool success,) = address(share).call(abi.encodeCall(share.transferFrom, (from, to, amount)));
        assertEq(success, ok, "canTransferFrom divergiu da execucao");
        assertEq(share.totalSupply(), supplyBefore);
    }
}
