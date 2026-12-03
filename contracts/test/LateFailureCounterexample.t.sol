// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {MarketBase} from "./MarketBase.t.sol";
import {SecondaryMarket} from "../src/SecondaryMarket.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";

/// @dev Observador minimo, igual em forma ao SettlementTrace do harness Certora.
contract TraceObserver {
    uint8 public mark;

    function record(uint8 point) external {
        mark = point;
    }
}

/// @dev Registra um ponto no observador e depois reverte, como FaultPayment.
contract RecordThenRevert {
    error InjectedFailure(uint8 leg);

    function fail(TraceObserver observer, uint8 leg) external {
        observer.record(leg + 2);
        revert InjectedFailure(leg);
    }
}

/// @dev Contraparte concreta da propriedade de rollback de lateFailureRollsBack
///      (Certora job 9f1cf362). Nao reproduz o contraexemplo: usa a moeda real com
///      vm.mockCallRevert, e nao o FaultPayment nem a testemunha do harness.
///      Tarifa de 200 bps, bruto 100 e tarifa 2 sao os valores fixos de
///      openFundedOrder na spec; falha na perna de pagamento (2) e na de tarifa (3).
contract LateFailureCounterexampleTest is MarketBase {
    error PaymentUnavailable();

    function _state(uint256 offerId, uint256 pid) private view returns (bytes32) {
        return keccak256(abi.encode(
            eur.balanceOf(alice), eur.balanceOf(bob), eur.totalSupply(),
            brl.balanceOf(alice), brl.balanceOf(bob), brl.balanceOf(treasury), brl.totalSupply(),
            eur.allowance(alice, address(market)), brl.allowance(bob, address(market)),
            market.offerStatus(offerId), market.proposalStatus(pid), market.termsHash(pid)
        ));
    }

    function _order() private returns (uint256 offerId, uint256 pid, uint256 gross, uint256 fee) {
        vm.prank(gestor);
        market.setFeeBps(200);
        offerId = _post(alice, 100, 100);
        pid = _propose(bob, offerId, 100, type(uint128).max);
        (gross, fee) = market.quote(pid);
        assertEq(gross, 100, "bruto do contraexemplo");
        assertEq(fee, 2, "tarifa do contraexemplo");
        _approveAll(alice, 100, bob, gross + fee);
    }

    function _lateFailure(bool feeLeg) private {
        (uint256 offerId, uint256 pid, uint256 gross, uint256 fee) = _order();
        bytes32 before_ = _state(offerId, pid);
        vm.mockCallRevert(
            address(brl),
            abi.encodeCall(IERC20.transferFrom, (bob, feeLeg ? treasury : alice, feeLeg ? fee : gross)),
            abi.encodeWithSelector(PaymentUnavailable.selector)
        );
        _expectAcceptRevert(alice, pid, abi.encodeWithSelector(PaymentUnavailable.selector));
        assertEq(_state(offerId, pid), before_, "falha tardia deve desfazer tudo");

        vm.clearMockedCalls();
        _accept(alice, pid);
        assertEq(uint8(market.proposalStatus(pid)), uint8(SecondaryMarket.Status.Executed));
    }

    function test_PaymentLegFailureRollsBack() public {
        _lateFailure(false);
    }

    function test_FeeLegFailureRollsBack() public {
        _lateFailure(true);
    }

    /// @dev Na EVM o registro feito antes do revert tambem e desfeito. O
    ///      comentario do harness ("o observador nao perde o store") so vale
    ///      para o ghost persistente do Certora, nao para o estado on-chain.
    function test_ObserverStoreInsideRevertedFrameIsUndone() public {
        TraceObserver observer = new TraceObserver();
        RecordThenRevert token = new RecordThenRevert();
        (bool ok,) = address(token).call(abi.encodeCall(RecordThenRevert.fail, (observer, 2)));
        assertFalse(ok);
        assertEq(observer.mark(), 0);
    }
}
