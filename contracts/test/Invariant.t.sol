// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {Test} from "forge-std/Test.sol";
import {GlinaBase} from "./Base.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";
import {RestrictedShare} from "../src/RestrictedShare.sol";

/// @dev Executa sequencias aleatorias de operacoes. O resultado esperado e
///      calculado por um modelo independente (travas e supply fantasma, nao
///      lidos do contrato). Qualquer divergencia, nos dois sentidos (sucesso
///      indevido ou rejeicao indevida), conta como violacao.
contract ShareHandler is Test {
    RestrictedShare internal share;
    IdentityRegistry internal id;
    address internal gestor;
    address[] public actors;

    struct GhostLock {
        uint256 amount;
        uint256 until;
    }

    mapping(address => GhostLock) internal ghostLock;
    uint256 public ghost_supply;
    uint256 public ghost_violations; // sucesso que o modelo proibia
    uint256 public ghost_wrongRejections; // rejeicao que o modelo permitia
    uint256 public ghost_successfulTransfers;
    uint256 public ghost_successfulIssues;
    bool internal ghostPaused;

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
        } catch {
            if (expectedOk) ghost_wrongRejections++;
        }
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
        } catch {
            if (expectedOk) ghost_wrongRejections++;
        }
    }

    function issue(uint256 toSeed, uint256 amount) external {
        address to = _actor(toSeed);
        amount = bound(amount, 0, 400);
        bool expectedOk = !ghostPaused && amount != 0 && _allowed(to)
            && share.balanceOf(to) + amount <= share.policy().maxBalance;
        vm.prank(gestor);
        try share.issue(to, amount) {
            ghost_successfulIssues++;
            ghost_supply += amount;
            _ghostApplyLock(to, amount);
            if (!expectedOk) ghost_violations++;
        } catch {
            if (expectedOk) ghost_wrongRejections++;
        }
    }

    function redeem(uint256 fromSeed, uint256 amount) external {
        address from = _actor(fromSeed);
        amount = bound(amount, 0, share.balanceOf(from));
        vm.prank(gestor);
        share.redeem(from, amount);
        ghost_supply -= amount;
        uint256 bal = share.balanceOf(from);
        if (ghostLock[from].amount > bal) ghostLock[from].amount = bal;
    }

    function togglePause() external {
        vm.prank(gestor);
        if (ghostPaused) share.unpause();
        else share.pause();
        ghostPaused = !ghostPaused;
    }

    /// Modelo da carencia (regra do ADR 0001), mantido fora do contrato.
    function _ghostApplyLock(address to, uint256 amount) internal {
        uint256 lockup = share.policy().lockupSeconds;
        GhostLock storage g = ghostLock[to];
        uint256 until = block.timestamp + lockup;
        if (g.until <= block.timestamp) g.amount = amount;
        else g.amount += amount;
        if (until > g.until) g.until = until;
    }

    function ghostLocked(address w) public view returns (uint256) {
        GhostLock memory g = ghostLock[w];
        if (g.until <= block.timestamp) return 0;
        uint256 bal = share.balanceOf(w);
        return g.amount < bal ? g.amount : bal;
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
        if (ghostPaused || !_allowed(from) || !_allowed(to)) return false;
        uint256 bal = share.balanceOf(from);
        if (amount > bal || amount > bal - ghostLocked(from)) return false;
        uint256 cap = share.policy().maxBalance;
        if (from != to && amount != 0 && share.balanceOf(to) + amount > cap) return false;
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

    /// Supply igual a emissao liquida registrada pelo modelo.
    function invariant_SupplyMatchesNetIssuance() public view {
        assertEq(share.totalSupply(), handler.ghost_supply());
    }

    /// Carencia do contrato igual a do modelo independente.
    function invariant_LockMatchesModel() public view {
        for (uint256 i; i < actorList.length; i++) {
            assertEq(share.lockedBalanceOf(actorList[i]), handler.ghostLocked(actorList[i]));
        }
    }

    function invariant_ActiveRawLockFitsBalance() public view {
        for (uint256 i; i < actorList.length; i++) {
            (uint256 amount, uint64 until) = share.lockOf(actorList[i]);
            if (until > block.timestamp) assertLe(amount, share.balanceOf(actorList[i]));
        }
    }

    /// Autorizacao, jurisdicao, carencia, teto e pausa: nenhuma operacao
    /// teve sucesso que o modelo proibia.
    function invariant_NoGuardBypass() public view {
        assertEq(handler.ghost_violations(), 0);
    }

    /// Nenhuma operacao valida pelo modelo foi rejeitada (pega a regressao
    /// "tudo reverte", que deixaria NoGuardBypass verde).
    function invariant_NoWrongRejection() public view {
        assertEq(handler.ghost_wrongRejections(), 0);
    }
}
