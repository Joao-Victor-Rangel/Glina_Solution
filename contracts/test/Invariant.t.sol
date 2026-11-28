// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {Test} from "forge-std/Test.sol";
import {GlinaBase} from "./Base.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";
import {RestrictedShare} from "../src/RestrictedShare.sol";

/// @dev Executa sequencias aleatorias de operacoes e registra, em variaveis
///      fantasma, qualquer operacao bem-sucedida que violaria uma guarda no
///      estado anterior a chamada.
contract ShareHandler is Test {
    RestrictedShare internal share;
    IdentityRegistry internal id;
    address internal gestor;
    address[] public actors;

    uint256 public ghost_violations;
    uint256 public ghost_successfulTransfers;

    constructor(RestrictedShare share_, IdentityRegistry id_, address gestor_, address[] memory actors_) {
        share = share_;
        id = id_;
        gestor = gestor_;
        actors = actors_;
    }

    function actorCount() external view returns (uint256) {
        return actors.length;
    }

    function _actor(uint256 seed) internal view returns (address) {
        return actors[seed % actors.length];
    }

    function _allowed(address w) internal view returns (bool) {
        uint256 groups = share.policy().allowedGroups;
        return id.isVerified(w) && ((groups >> id.eligibilityGroupOf(w)) & 1) == 1;
    }

    function transfer(uint256 fromSeed, uint256 toSeed, uint256 amount) external {
        address from = _actor(fromSeed);
        address to = _actor(toSeed);
        amount = bound(amount, 0, 1200);
        bool expectedOk = _expectedOk(from, to, amount);
        vm.prank(from);
        try share.transfer(to, amount) {
            ghost_successfulTransfers++;
            if (!expectedOk) ghost_violations++;
        } catch {}
    }

    function transferFrom(uint256 fromSeed, uint256 toSeed, uint256 amount) external {
        address from = _actor(fromSeed);
        address to = _actor(toSeed);
        amount = bound(amount, 0, 1200);
        vm.prank(from);
        share.approve(address(this), amount);
        bool expectedOk = _expectedOk(from, to, amount);
        try share.transferFrom(from, to, amount) {
            ghost_successfulTransfers++;
            if (!expectedOk) ghost_violations++;
        } catch {}
    }

    function issue(uint256 toSeed, uint256 amount) external {
        address to = _actor(toSeed);
        amount = bound(amount, 0, 400);
        CompliantToken.Policy memory p = share.policy();
        bool expectedOk = !share.paused() && _allowed(to)
            && (p.maxBalance == 0 || share.balanceOf(to) + amount <= p.maxBalance);
        vm.prank(gestor);
        try share.issue(to, amount) {
            if (!expectedOk) ghost_violations++;
        } catch {}
    }

    function redeem(uint256 fromSeed, uint256 amount) external {
        address from = _actor(fromSeed);
        amount = bound(amount, 0, share.balanceOf(from));
        vm.prank(gestor);
        share.redeem(from, amount);
    }

    function warp(uint256 secondsAhead) external {
        vm.warp(block.timestamp + bound(secondsAhead, 1, 20 days));
    }

    function revoke(uint256 seed) external {
        vm.prank(gestor);
        id.revoke(_actor(seed));
    }

    function reissue(uint256 seed, uint8 group) external {
        vm.prank(gestor);
        id.issue(_actor(seed), group % 3, uint64(block.timestamp + 200 days));
    }

    function _expectedOk(address from, address to, uint256 amount) internal view returns (bool) {
        if (share.paused() || !_allowed(from) || !_allowed(to)) return false;
        if (amount > share.unlockedBalanceOf(from)) return false;
        uint256 cap = share.policy().maxBalance;
        if (cap != 0 && from != to && share.balanceOf(to) + amount > cap) return false;
        return true;
    }
}

/// @notice R06: invariantes sob sequencias aleatorias.
contract InvariantTest is GlinaBase {
    ShareHandler internal handler;
    address[] internal actorList;

    function setUp() public override {
        super.setUp();
        actorList.push(alice);
        actorList.push(bob);
        actorList.push(carol);
        actorList.push(dave);
        handler = new ShareHandler(share, id, gestor, actorList);
        targetContract(address(handler));
    }

    /// Conservacao: soma dos saldos = supply.
    function invariant_Conservation() public view {
        uint256 sum;
        for (uint256 i; i < actorList.length; i++) {
            sum += share.balanceOf(actorList[i]);
        }
        assertEq(sum, share.totalSupply());
    }

    /// Concentracao: com teto fixo, nenhuma carteira passa do teto.
    function invariant_Concentration() public view {
        for (uint256 i; i < actorList.length; i++) {
            assertLe(share.balanceOf(actorList[i]), CAP);
        }
    }

    /// Trava nunca maior que o saldo.
    function invariant_LockWithinBalance() public view {
        for (uint256 i; i < actorList.length; i++) {
            assertLe(share.lockedBalanceOf(actorList[i]), share.balanceOf(actorList[i]));
        }
    }

    /// Autorizacao, jurisdicao e carencia: nenhuma operacao bem-sucedida
    /// violou uma guarda no estado em que foi executada.
    function invariant_NoGuardBypass() public view {
        assertEq(handler.ghost_violations(), 0);
    }
}
