// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {ReserveBase} from "./Reserve.t.sol";
import {ReserveOracle} from "../src/ReserveOracle.sol";

/// @dev Token que so expoe totalSupply, como SupplyOnlySubject do harness Certora.
contract SupplyOnlyToken {
    uint256 public totalSupply;

    constructor(uint256 supply) {
        totalSupply = supply;
    }
}

/// @dev Contraparte concreta dos contraexemplos de attestationChecks e
///      coverageViewMatchesSnapshot (Certora job 467ee5f1). No Prover, o getter
///      ausente e uma leitura livre; na EVM a chamada reverte e o catch usa
///      os padroes (contador 0, k = 10000).
contract SupplyOnlyFallbackTest is ReserveBase {
    function _attestation(address token, uint256 reserve, uint256 mark)
        private
        view
        returns (ReserveOracle.Attestation memory a)
    {
        a = ReserveOracle.Attestation({
            token: token,
            reserve: reserve,
            redeemedMark: mark,
            sequence: oracle.reserveOf(token).sequence + 1,
            issuedAt: uint64(block.timestamp),
            validUntil: uint64(block.timestamp) + ATTESTATION_TTL
        });
    }

    function testFuzz_MissingCounterRejectsAnyPositiveMark(uint256 mark) public {
        mark = bound(mark, 1, type(uint256).max);
        SupplyOnlyToken token = new SupplyOnlyToken(8);
        ReserveOracle.Attestation memory a = _attestation(address(token), 2, mark);
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.FutureRedeemedMark.selector, mark, 0));
        oracle.submit(a, sig);
    }

    function test_MissingGettersUseCatchDefaults() public {
        SupplyOnlyToken token = new SupplyOnlyToken(8);
        ReserveOracle.Attestation memory a = _attestation(address(token), 8, 0);
        oracle.submit(a, _signAttestation(attestorKey, a));
        assertEq(oracle.reserveOf(address(token)).redeemedMark, 0);
        ReserveOracle.CoverageStatus memory s = oracle.coverageOf(address(token));
        // Os campos que divergem no contraexemplo de coverageViewMatchesSnapshot:
        // k padrao (sem getter) e reserva efetiva sem resgate (contador padrao 0).
        assertEq(s.minCoverageBps, 10000, "k padrao do catch");
        assertEq(s.effectiveReserve, 8, "sem contador: reserva efetiva = reserva atestada");
        assertEq(s.supply, 8);
        assertEq(s.required, 8);
        assertTrue(s.covered, "k padrao 10000: reserva 8 cobre supply 8");

        token = new SupplyOnlyToken(9);
        a = _attestation(address(token), 8, 0);
        oracle.submit(a, _signAttestation(attestorKey, a));
        s = oracle.coverageOf(address(token));
        assertEq(s.minCoverageBps, 10000);
        assertEq(s.effectiveReserve, 8);
        assertEq(s.required, 9);
        assertFalse(s.covered, "reserva 8 nao cobre supply 9");
    }
}
