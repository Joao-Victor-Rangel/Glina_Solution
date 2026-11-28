// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {Test} from "forge-std/Test.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {RestrictedShare} from "../src/RestrictedShare.sol";
import {TokenizedCurrency} from "../src/TokenizedCurrency.sol";

/// @dev Cenario ficticio compartilhado pelos testes.
abstract contract GlinaBase is Test {
    uint8 internal constant GROUP_A = 1; // grupo aceito nas cotas
    uint8 internal constant GROUP_B = 2; // grupo aceito so nas moedas
    uint256 internal constant CAP = 1000; // teto de cotas por carteira
    uint64 internal constant LOCKUP = 30 days;
    uint64 internal constant T0 = 1_800_000_000;

    IdentityRegistry internal id;
    RestrictedShare internal share;
    TokenizedCurrency internal eur;

    address internal gestor = makeAddr("gestor");
    address internal alice = makeAddr("alice"); // grupo A
    address internal bob = makeAddr("bob"); // grupo A
    address internal carol = makeAddr("carol"); // grupo B
    address internal dave = makeAddr("dave"); // sem credencial
    address internal spender = makeAddr("spender"); // contrato/operador sem credencial

    function setUp() public virtual {
        vm.warp(T0);
        vm.startPrank(gestor);
        id = new IdentityRegistry(gestor);
        uint64 exp = T0 + 365 days;
        id.issue(alice, GROUP_A, exp);
        id.issue(bob, GROUP_A, exp);
        id.issue(carol, GROUP_B, exp);

        share = new RestrictedShare(
            "Cota Fundo Glina (ficticia)",
            "GFUND",
            id,
            gestor,
            CompliantToken.Policy({maxBalance: CAP, allowedGroups: uint256(1) << GROUP_A, lockupSeconds: LOCKUP})
        );
        eur = new TokenizedCurrency(
            "Euro Tokenizado Glina (ficticio)",
            "gEUR",
            "EUR",
            id,
            gestor,
            CompliantToken.Policy({
                maxBalance: 0,
                allowedGroups: (uint256(1) << GROUP_A) | (uint256(1) << GROUP_B),
                lockupSeconds: 0
            })
        );
        vm.stopPrank();
    }

    function _issueShare(address to, uint256 amount) internal {
        vm.prank(gestor);
        share.issue(to, amount);
    }

    function _assertReason(address from, address to, uint256 amount, CompliantToken.Reason expected) internal view {
        (bool ok, CompliantToken.Reason r) = share.canTransfer(from, to, amount);
        assertEq(uint8(r), uint8(expected), "motivo de canTransfer");
        assertEq(ok, expected == CompliantToken.Reason.OK, "flag ok");
    }
}
