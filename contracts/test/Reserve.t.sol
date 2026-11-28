// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {Test} from "forge-std/Test.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {MessageHashUtils} from "@openzeppelin/contracts/utils/cryptography/MessageHashUtils.sol";
import {GlinaBase} from "./Base.t.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";
import {TokenizedCurrency} from "../src/TokenizedCurrency.sol";
import {ReserveOracle, CoverageMath} from "../src/ReserveOracle.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";

contract CoverageMathHarness {
    function requiredReserve(uint256 kBps, uint256 liability) external pure returns (uint256, bool) {
        return CoverageMath.requiredReserve(kBps, liability);
    }
}

/// @dev Cenario de lastro: moeda `usd` (2 casas) ligada ao oraculo do GlinaBase.
abstract contract ReserveBase is GlinaBase {
    TokenizedCurrency internal usd;

    // Valores do exemplo da SPEC 5, em centavos.
    uint256 internal constant R_100K = 100_000_00;
    uint256 internal constant L_95K = 95_000_00;
    uint256 internal constant R_90K = 90_000_00;

    function setUp() public virtual override {
        super.setUp();
        usd = _newCurrency("USD");
        vm.prank(gestor);
        usd.setReserveOracle(oracle);
    }

    function _newCurrency(bytes3 code) internal returns (TokenizedCurrency t) {
        vm.prank(gestor);
        t = new TokenizedCurrency(
            "Moeda Tokenizada Glina (ficticia)",
            "gX",
            code,
            id,
            gestor,
            CompliantToken.Policy({
                maxBalance: 0,
                allowedGroups: (uint256(1) << GROUP_A) | (uint256(1) << GROUP_B),
                lockupSeconds: 0
            })
        );
    }

    function _issueUsd(address to, uint256 amount) internal {
        vm.prank(gestor);
        usd.issue(to, amount);
    }

    /// R = 100.000,00 e L = 95.000,00 (exemplo da SPEC 5).
    function _specScenario() internal {
        _attestReserve(usd, R_100K);
        _issueUsd(alice, L_95K);
        assertEq(usd.totalSupply(), L_95K);
    }

    function _assertIssueReason(TokenizedCurrency t, uint256 amount, CompliantToken.Reason expected) internal view {
        (bool ok, CompliantToken.Reason r) = t.canIssue(bob, amount);
        assertEq(uint8(r), uint8(expected), "motivo de canIssue");
        assertEq(ok, expected == CompliantToken.Reason.OK, "flag ok");
    }
}

/// @notice R10: lastro, atestacoes e bloqueio de emissao (SPEC 3.2, 3.3 "Lastro", 5).
contract ReserveTest is ReserveBase {
    uint256 internal constant SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141;

    event AttestationRecorded(
        address indexed token,
        uint64 indexed sequence,
        address indexed attestor,
        uint256 reserve,
        uint256 redeemedMark,
        uint64 issuedAt,
        uint64 validUntil,
        address relayer
    );
    event ReserveDeficit(
        address indexed token, uint64 indexed sequence, uint256 effectiveReserve, uint256 required, uint256 supply
    );
    event ReserveRestored(address indexed token, uint64 indexed sequence, uint256 effectiveReserve, uint256 required);
    event AttestationRevoked(address indexed token, uint64 indexed sequence, address indexed by);
    event ReserveOracleUpdated(address indexed previous, address indexed current);
    event MinCoverageUpdated(uint256 previousBps, uint256 currentBps);

    // ------------------------------------------------------ exemplo da SPEC 5

    function test_SpecExample_Issue5000Passes_5000_01Fails() public {
        _specScenario();
        _assertIssueReason(usd, 5_000_01, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.InsufficientCoverage.selector, 100_000_01, R_100K));
        usd.issue(bob, 5_000_01);

        _assertIssueReason(usd, 5_000_00, CompliantToken.Reason.OK);
        assertEq(usd.reserveStatus().maxIssuable, 5_000_00);
        _issueUsd(bob, 5_000_00);
        assertEq(usd.totalSupply(), R_100K, "cobertura exata com k = 1");

        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        assertEq(usd.reserveStatus().maxIssuable, 0);
    }

    // ---------------------------------------------------------------- deficit

    function test_Deficit_RecordedAndBlocksIssuance_TransfersAndRedeemWork() public {
        _specScenario();

        // Custodiante informa queda para 90.000,00: aceito e registrado, com incidente.
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_90K);
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectEmit(address(oracle));
        emit ReserveDeficit(address(usd), a.sequence, R_90K, L_95K, L_95K);
        oracle.submit(a, sig);
        ReserveOracle.Record memory rec = oracle.reserveOf(address(usd));
        assertEq(rec.reserve, R_90K, "deficit registrado, nao rejeitado");
        assertTrue(rec.deficit);
        ReserveOracle.CoverageStatus memory cs = oracle.coverageOf(address(usd));
        assertTrue(cs.valid);
        assertFalse(cs.covered);
        assertEq(cs.required, L_95K);
        assertFalse(usd.reserveStatus().covered);

        // Modo restrito: nenhuma emissao, nem de 1 centavo.
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.InsufficientCoverage.selector, L_95K + 1, R_90K));
        usd.issue(bob, 1);

        // Transferencias seguem.
        vm.prank(alice);
        usd.transfer(carol, 1_000_00);
        assertEq(usd.balanceOf(carol), 1_000_00);
        vm.prank(alice);
        usd.approve(spender, 500_00);
        vm.prank(spender);
        usd.transferFrom(alice, bob, 500_00);
        assertEq(usd.balanceOf(bob), 500_00);

        // Resgate segue e reduz o passivo (e a reserva efetiva: paga com ela).
        vm.prank(gestor);
        usd.redeem(carol, 1_000_00);
        assertEq(usd.totalSupply(), L_95K - 1_000_00);
        assertEq(usd.totalRedeemed(), 1_000_00);
        assertEq(usd.reserveStatus().effectiveReserve, R_90K - 1_000_00);
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
    }

    function test_Deficit_ReturnToNormalOnlyWithSufficientValidAttestation() public {
        _specScenario();
        _attestReserve(usd, R_90K); // deficit

        // Nova atestacao ainda insuficiente: continua restrito, incidente de novo.
        ReserveOracle.Attestation memory a = _nextAttestation(usd, L_95K - 1);
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectEmit(address(oracle));
        emit ReserveDeficit(address(usd), a.sequence, L_95K - 1, L_95K, L_95K);
        oracle.submit(a, sig);
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);

        // Cobre exatamente o passivo: incidente encerrado, mas sem folga para emitir.
        a = _nextAttestation(usd, L_95K);
        sig = _signAttestation(attestorKey, a);
        vm.expectEmit(address(oracle));
        emit ReserveRestored(address(usd), a.sequence, L_95K, L_95K);
        oracle.submit(a, sig);
        assertFalse(oracle.reserveOf(address(usd)).deficit);
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);

        // Reserva recomposta e valida: volta ao normal.
        _attestReserve(usd, R_100K);
        _issueUsd(bob, 5_000_00);

        // Mesmo com reserva alta, atestacao vencida nao reativa.
        _attestReserve(usd, 2 * R_100K);
        vm.warp(block.timestamp + ATTESTATION_TTL);
        _assertIssueReason(usd, 1, CompliantToken.Reason.RESERVE_STALE);
    }

    function test_ZeroReserveAccepted() public {
        _specScenario();
        _attestReserve(usd, 0);
        assertEq(oracle.reserveOf(address(usd)).reserve, 0);
        assertTrue(oracle.reserveOf(address(usd)).deficit);
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
    }

    // ------------------------------------------- validade no momento da execucao

    function test_ExpiredAttestationBlocksIssuance_NoIntermediateTx() public {
        ReserveOracle.Attestation memory a = _attestReserve(usd, R_100K);
        _issueUsd(alice, 1_000_00);

        vm.warp(a.validUntil - 1); // fronteira: ainda vale
        _assertIssueReason(usd, 1_000_00, CompliantToken.Reason.OK);
        _issueUsd(alice, 1_000_00);

        vm.warp(a.validUntil); // vence exatamente em validUntil, sem transacao no meio
        _assertIssueReason(usd, 1, CompliantToken.Reason.RESERVE_STALE);
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.ReserveStale.selector, a.validUntil, a.validUntil));
        usd.issue(alice, 1);
        assertFalse(oracle.coverageOf(address(usd)).valid);
        assertEq(usd.reserveStatus().maxIssuable, 0);

        // Transferencia e resgate nao dependem da validade.
        vm.prank(alice);
        usd.transfer(bob, 10);
        vm.prank(gestor);
        usd.redeem(bob, 10);

        _attestReserve(usd, R_100K); // nova atestacao valida reativa
        _issueUsd(alice, 1);
    }

    function test_NotConfigured_And_NoAttestation() public {
        TokenizedCurrency gbp = _newCurrency("GBP");
        _assertIssueReason(gbp, 1, CompliantToken.Reason.RESERVE_NOT_CONFIGURED);
        vm.prank(gestor);
        vm.expectRevert(TokenizedCurrency.ReserveNotConfigured.selector);
        gbp.issue(alice, 1);
        assertFalse(gbp.reserveStatus().configured);

        vm.prank(gestor);
        gbp.setReserveOracle(oracle); // oraculo sem atestacao para gbp
        _assertIssueReason(gbp, 1, CompliantToken.Reason.RESERVE_STALE);
        // Codex R10-3: as duas visoes concordam antes da primeira atestacao.
        ReserveOracle.CoverageStatus memory cs = oracle.coverageOf(address(gbp));
        TokenizedCurrency.ReserveStatus memory rs = gbp.reserveStatus();
        assertFalse(cs.attested);
        assertFalse(cs.covered);
        assertFalse(rs.covered);
        assertEq(cs.minCoverageBps, 10_000);
        assertEq(cs.minCoverageBps, rs.minCoverageBps);
        assertEq(cs.supply, rs.supply);
        assertEq(cs.effectiveReserve, rs.effectiveReserve);
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.ReserveStale.selector, 0, block.timestamp));
        gbp.issue(alice, 1);

        _attestReserve(gbp, 100);
        vm.prank(gestor);
        gbp.issue(alice, 100);
    }

    // ------------------------------------------------------ concorrencia

    function test_ConcurrentIssuance_SameBlock_SecondFails() public {
        _specScenario(); // folga de 5.000,00
        uint256 blockBefore = block.number;
        _assertIssueReason(usd, 3_000_00, CompliantToken.Reason.OK); // cada uma, sozinha, passa
        _issueUsd(bob, 3_000_00);
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.InsufficientCoverage.selector, 101_000_00, R_100K));
        usd.issue(carol, 3_000_00);
        assertEq(block.number, blockBefore, "mesmo bloco");
        assertEq(usd.totalSupply(), 98_000_00);
    }

    // ------------------------------------------------- resgate desconta reserva

    function test_RedemptionAfterSnapshot_DeductedFromReserve() public {
        _specScenario();
        vm.prank(gestor);
        usd.redeem(alice, 10_000_00); // pago com a reserva fotografada
        // Sem o desconto, a folga seria 15.000,00; com ele, continua 5.000,00.
        assertEq(usd.reserveStatus().effectiveReserve, 90_000_00);
        assertEq(usd.reserveStatus().maxIssuable, 5_000_00);
        _assertIssueReason(usd, 5_000_01, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        _issueUsd(bob, 5_000_00);

        // Nova fotografia ja inclui o resgate (marca atual): sem desconto em dobro.
        _attestReserve(usd, 90_000_00);
        assertEq(usd.reserveStatus().effectiveReserve, 90_000_00);
    }

    /// Codex R10-1: marca futura era aceita e "destravava" quando o contador a alcancava.
    function test_RevertWhen_FutureRedeemedMark_EvenAfterCounterCatchesUp() public {
        _attestReserve(usd, 100);
        _issueUsd(alice, 100);
        ReserveOracle.Attestation memory a = _nextAttestation(usd, 100);
        a.redeemedMark = 10; // atestador com bug: marca a frente do contador (0)
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.FutureRedeemedMark.selector, 10, 0));
        oracle.submit(a, sig);

        // O contador alcanca a marca; a reserva vigente (100, marca 0) desconta o resgate.
        vm.prank(gestor);
        usd.redeem(alice, 10);
        assertEq(usd.reserveStatus().effectiveReserve, 90);
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        // Fotografia coerente (marca = contador) e aceita; marca acima continua rejeitada.
        a = _nextAttestation(usd, 90);
        assertEq(a.redeemedMark, 10);
        oracle.submit(a, _signAttestation(attestorKey, a));
        a = _nextAttestation(usd, 90);
        a.redeemedMark = 11;
        sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.FutureRedeemedMark.selector, 11, 10));
        oracle.submit(a, sig);
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
    }

    /// Codex R10-1: fronteira de uint256 sem aritmetica modular.
    function test_RevertWhen_FutureMarkWithMaxReserve() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, type(uint256).max);
        a.redeemedMark = 2;
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.FutureRedeemedMark.selector, 2, 0));
        oracle.submit(a, sig);
    }

    /// Codex R10-2: sequencia terminal travava a moeda no oraculo.
    function test_RevertWhen_SequenceGapTooLarge() public {
        uint64 gap = oracle.MAX_SEQUENCE_GAP();
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        a.sequence = type(uint64).max;
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.SequenceGapTooLarge.selector, type(uint64).max, 0));
        oracle.submit(a, sig);

        a.sequence = gap + 1;
        sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.SequenceGapTooLarge.selector, gap + 1, 0));
        oracle.submit(a, sig);

        a.sequence = gap; // fronteira aceita (lacuna de atestacoes nao publicadas)
        oracle.submit(a, _signAttestation(attestorKey, a));
        _attestReserve(usd, R_100K); // e a seguinte continua possivel
        assertEq(oracle.reserveOf(address(usd)).sequence, gap + 1);
    }

    /// Codex R10-4: cada campo assinado, alterado isoladamente, invalida a assinatura.
    function test_RevertWhen_AnySignedFieldMutated() public {
        for (uint256 i; i < 5; i++) {
            ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
            a.issuedAt -= 10;
            (uint8 v, bytes32 r, bytes32 s) = vm.sign(attestorKey, oracle.hashAttestation(a));
            if (i == 0) a.token = address(eur);
            if (i == 1) a.reserve += 1;
            if (i == 2) a.sequence += 1;
            if (i == 3) a.issuedAt += 1;
            if (i == 4) a.validUntil -= 1;
            address rec = ecrecover(oracle.hashAttestation(a), v, r, s);
            assertTrue(rec != attestor);
            vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, rec));
            oracle.submit(a, abi.encodePacked(r, s, v));
        }
        // Marca: mutacao para baixo com contador > 0.
        _attestReserve(usd, R_100K);
        _issueUsd(alice, 10);
        vm.prank(gestor);
        usd.redeem(alice, 5);
        ReserveOracle.Attestation memory m = _nextAttestation(usd, R_100K);
        (uint8 v2, bytes32 r2, bytes32 s2) = vm.sign(attestorKey, oracle.hashAttestation(m));
        m.redeemedMark = 4;
        address rec2 = ecrecover(oracle.hashAttestation(m), v2, r2, s2);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, rec2));
        oracle.submit(m, abi.encodePacked(r2, s2, v2));
    }

    /// Codex R10-4: fronteiras de 512 bits com R = 2^256 - 1 e k = 1,0001.
    function test_CoverageMath_512BitBoundaries() public {
        CoverageMathHarness h = new CoverageMathHarness();
        uint256 max = type(uint256).max;
        uint256 k = 10_001;
        uint256 cap = Math.mulDiv(max, 10_000, k); // floor(R * 10000 / k)

        (uint256 req, bool fits) = h.requiredReserve(k, cap);
        assertTrue(fits);
        assertLe(req, max);
        (req, fits) = h.requiredReserve(k, cap + 1);
        assertFalse(fits, "cap + 1 nao cabe");
        assertEq(req, max);
        (req, fits) = h.requiredReserve(k, cap + 2);
        assertFalse(fits, "cap + 2 nao cabe");
        (req, fits) = h.requiredReserve(30_000, max);
        assertFalse(fits, "quociente fora da faixa");
        (req, fits) = h.requiredReserve(10_000, max);
        assertTrue(fits);
        assertEq(req, max);

        // Mesmo vetor pelo token: canIssue, execucao e maxIssuable concordam.
        vm.prank(gestor);
        usd.setMinCoverage(k);
        _attestReserve(usd, max);
        assertEq(usd.reserveStatus().maxIssuable, cap);
        _assertIssueReason(usd, cap + 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.InsufficientCoverage.selector, max, max));
        usd.issue(alice, cap + 1);
        _assertIssueReason(usd, cap, CompliantToken.Reason.OK);
        _issueUsd(alice, cap);
        assertEq(usd.reserveStatus().maxIssuable, 0);
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        _assertIssueReason(usd, 2, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
    }

    // ----------------------------------------------- assinatura e replay

    function test_RevertWhen_ReplayedAttestation() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        bytes memory sig = _signAttestation(attestorKey, a);
        oracle.submit(a, sig);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.StaleSequence.selector, 1, 1));
        oracle.submit(a, sig);
    }

    function test_RevertWhen_OldSequenceAfterNewer() public {
        ReserveOracle.Attestation memory old = _nextAttestation(usd, R_100K); // seq 1, reserva alta
        bytes memory oldSig = _signAttestation(attestorKey, old);
        ReserveOracle.Attestation memory newer = _nextAttestation(usd, R_90K);
        newer.sequence = 2;
        oracle.submit(newer, _signAttestation(attestorKey, newer));
        // Relayer segura a atestacao antiga (mais favoravel) e tenta reaplicar.
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.StaleSequence.selector, 1, 2));
        oracle.submit(old, oldSig);
        assertEq(oracle.reserveOf(address(usd)).reserve, R_90K);
    }

    function test_RevertWhen_WrongSigner_Or_RevokedAttestor() public {
        (address mallory, uint256 malloryKey) = makeAddrAndKey("mallory");
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        bytes memory badSig = _signAttestation(malloryKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, mallory));
        oracle.submit(a, badSig);

        // Atestacao assinada antes da revogacao do papel: rejeitada na submissao.
        bytes memory sig = _signAttestation(attestorKey, a);
        bytes32 role = oracle.ATTESTOR_ROLE();
        vm.prank(gestor);
        oracle.revokeRole(role, attestor);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, attestor));
        oracle.submit(a, sig);
    }

    function test_RevertWhen_WrongToken() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(attestorKey, oracle.hashAttestation(a));
        // Mesma assinatura reaproveitada para outra moeda: recupera outro endereco.
        a.token = address(eur);
        a.sequence = oracle.reserveOf(address(eur)).sequence + 1;
        address recovered = ecrecover(oracle.hashAttestation(a), v, r, s);
        assertTrue(recovered != attestor);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, recovered));
        oracle.submit(a, abi.encodePacked(r, s, v));
        assertEq(oracle.reserveOf(address(eur)).reserve, EUR_RESERVE);
    }

    function test_RevertWhen_TamperedReserve() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_90K);
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(attestorKey, oracle.hashAttestation(a));
        a.reserve = R_100K; // relayer infla a reserva
        address recovered = ecrecover(oracle.hashAttestation(a), v, r, s);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, recovered));
        oracle.submit(a, abi.encodePacked(r, s, v));
    }

    /// O digest do contrato e o EIP-712 padrao, calculado aqui de forma independente.
    function test_DigestMatchesIndependentEip712() public view {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        assertEq(oracle.hashAttestation(a), _digest(a, block.chainid, address(oracle)));
        assertEq(oracle.domainSeparator(), _domain(block.chainid, address(oracle)));
    }

    function test_RevertWhen_WrongChainOrVerifyingContract() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);

        // Assinada para outra cadeia.
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(attestorKey, _digest(a, 999, address(oracle)));
        address rec = ecrecover(_digest(a, block.chainid, address(oracle)), v, r, s);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, rec));
        oracle.submit(a, abi.encodePacked(r, s, v));

        // Assinada para outro contrato verificador (outro oraculo).
        vm.prank(gestor);
        ReserveOracle other = new ReserveOracle(gestor);
        (v, r, s) = vm.sign(attestorKey, other.hashAttestation(a));
        rec = ecrecover(oracle.hashAttestation(a), v, r, s);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, rec));
        oracle.submit(a, abi.encodePacked(r, s, v));

        // Assinatura correta, mas a cadeia muda (fork): o dominio acompanha o chainId.
        bytes memory sig = _signAttestation(attestorKey, a);
        uint256 originalChain = block.chainid;
        vm.chainId(originalChain + 1);
        (v, r, s) = vm.sign(attestorKey, _digest(a, originalChain, address(oracle)));
        rec = ecrecover(oracle.hashAttestation(a), v, r, s);
        assertTrue(rec != attestor);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.UnauthorizedAttestor.selector, rec));
        oracle.submit(a, sig);
        vm.chainId(originalChain);
        oracle.submit(a, sig); // de volta a cadeia certa, a mesma assinatura vale
    }

    function test_RevertWhen_MalformedOrMalleableSignature() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        vm.expectRevert(ReserveOracle.InvalidSignature.selector);
        oracle.submit(a, hex"1234");

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(attestorKey, oracle.hashAttestation(a));
        bytes32 highS = bytes32(SECP256K1_N - uint256(s));
        uint8 flippedV = v == 27 ? 28 : 27;
        vm.expectRevert(ReserveOracle.InvalidSignature.selector);
        oracle.submit(a, abi.encodePacked(r, highS, flippedV));
    }

    // -------------------------------------------------- regras de tempo

    function test_RevertWhen_FutureIssuedAt() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        a.issuedAt = uint64(block.timestamp) + 1;
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.FutureAttestation.selector, a.issuedAt, block.timestamp));
        oracle.submit(a, sig);
    }

    function test_RevertWhen_AlreadyExpired() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        a.issuedAt = uint64(block.timestamp) - 2 days;
        a.validUntil = uint64(block.timestamp); // vence exatamente agora
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.AttestationExpired.selector, a.validUntil, block.timestamp));
        oracle.submit(a, sig);
    }

    function test_RevertWhen_ValidityTooLong() public {
        uint64 maxValidity = oracle.MAX_VALIDITY();
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        a.validUntil = a.issuedAt + maxValidity + 1;
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.ValidityTooLong.selector, a.issuedAt, a.validUntil));
        oracle.submit(a, sig);

        a.validUntil = a.issuedAt + maxValidity; // fronteira aceita
        oracle.submit(a, _signAttestation(attestorKey, a));
    }

    function test_RevertWhen_IssuedAtGoesBackwards() public {
        _attestReserve(usd, R_100K);
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        a.issuedAt = uint64(block.timestamp) - 1; // fotografia anterior a vigente
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(
            abi.encodeWithSelector(ReserveOracle.NonMonotonicIssuedAt.selector, a.issuedAt, uint64(block.timestamp))
        );
        oracle.submit(a, sig);
    }

    function test_RevertWhen_TokenNotContract() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        a.token = dave;
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.InvalidToken.selector, dave));
        oracle.submit(a, sig);
    }

    function testFuzz_RevertWhen_AttestationBoundsExceeded(uint64 gap, uint64 validity, uint256 mark) public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        uint64 nextSequence = a.sequence;
        uint64 nextValidity = a.validUntil;
        a.sequence = uint64(bound(gap, 1001, type(uint64).max));
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.SequenceGapTooLarge.selector, a.sequence, 0));
        oracle.submit(a, sig);

        a.sequence = nextSequence;
        a.validUntil = uint64(bound(validity, a.issuedAt + 7 days + 1, type(uint64).max));
        sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.ValidityTooLong.selector, a.issuedAt, a.validUntil));
        oracle.submit(a, sig);

        a.validUntil = nextValidity;
        a.redeemedMark = bound(mark, 1, type(uint256).max);
        sig = _signAttestation(attestorKey, a);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.FutureRedeemedMark.selector, a.redeemedMark, 0));
        oracle.submit(a, sig);
        assertEq(oracle.reserveOf(address(usd)).sequence, 0);
    }

    // ------------------------------------------------- governanca: k e papeis

    function test_MinCoverage_BoundsAndRounding() public {
        vm.startPrank(gestor);
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.InvalidCoverage.selector, 9_999));
        usd.setMinCoverage(9_999); // abaixo de 1,0: reserva fracionaria, proibida
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.InvalidCoverage.selector, 30_001));
        usd.setMinCoverage(30_001);
        usd.setMinCoverage(30_000);
        usd.setMinCoverage(10_000);
        usd.setMinCoverage(15_000); // k = 1,5
        vm.stopPrank();

        _attestReserve(usd, R_100K);
        // floor(100.000,00 / 1,5) = 66.666,66; 66.666,67 exigiria 100.000,01 (arredonda para cima).
        assertEq(usd.reserveStatus().maxIssuable, 66_666_66);
        _assertIssueReason(usd, 66_666_67, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        vm.prank(gestor);
        vm.expectRevert(abi.encodeWithSelector(TokenizedCurrency.InsufficientCoverage.selector, 100_000_01, R_100K));
        usd.issue(alice, 66_666_67);
        _issueUsd(alice, 66_666_66);
        assertEq(usd.reserveStatus().required, 99_999_99);
    }

    function test_RaisingK_EntersRestrictedMode_TransfersContinue() public {
        _specScenario();
        vm.prank(gestor);
        usd.setMinCoverage(20_000);
        assertFalse(usd.reserveStatus().covered);
        assertFalse(oracle.coverageOf(address(usd)).covered, "oraculo le o mesmo k");
        _assertIssueReason(usd, 1, CompliantToken.Reason.INSUFFICIENT_COVERAGE);
        vm.prank(alice);
        usd.transfer(bob, 1);
    }

    function test_RevertWhen_NonRoleChangesReserveGovernance() public {
        bytes32 policyRole = usd.POLICY_ADMIN_ROLE();
        bytes32 adminRole = usd.DEFAULT_ADMIN_ROLE();
        bytes32 attestorRole = oracle.ATTESTOR_ROLE();

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, policyRole));
        usd.setMinCoverage(20_000);

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, adminRole));
        usd.setReserveOracle(oracle);

        // Gestor de politica nao troca o oraculo (ancora de confianca).
        address policyAdmin = makeAddr("politica");
        vm.prank(gestor);
        usd.grantRole(policyRole, policyAdmin);
        vm.prank(policyAdmin);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, policyAdmin, adminRole)
        );
        usd.setReserveOracle(oracle);

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, alice, adminRole));
        oracle.grantRole(attestorRole, alice);

        vm.prank(attestor); // atestador nao revoga nem concede
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, attestor, adminRole));
        oracle.revokeAttestation(address(usd));

        vm.prank(gestor);
        vm.expectRevert(CompliantToken.InvalidAddress.selector);
        usd.setReserveOracle(ReserveOracle(dave)); // EOA nao e oraculo

        assertFalse(oracle.hasRole(adminRole, attestor), "atestador sem papel admin");
        assertFalse(oracle.hasRole(attestorRole, gestor), "admin nao e atestador por padrao");
    }

    function test_RevokeAttestation_BlocksIssuance_OldStaysInvalid() public {
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        bytes memory sig = _signAttestation(attestorKey, a);
        oracle.submit(a, sig);
        vm.expectEmit(address(oracle));
        emit AttestationRevoked(address(usd), 1, gestor);
        vm.prank(gestor);
        oracle.revokeAttestation(address(usd));
        _assertIssueReason(usd, 1, CompliantToken.Reason.RESERVE_STALE);
        vm.expectRevert(abi.encodeWithSelector(ReserveOracle.StaleSequence.selector, 1, 1));
        oracle.submit(a, sig);
        _attestReserve(usd, R_100K);
        _issueUsd(alice, 1);
    }

    // ----------------------------------------------------------------- eventos

    function test_Events() public {
        address relayer = makeAddr("relayer");
        ReserveOracle.Attestation memory a = _nextAttestation(usd, R_100K);
        bytes memory sig = _signAttestation(attestorKey, a);
        vm.expectEmit(address(oracle));
        emit AttestationRecorded(address(usd), 1, attestor, R_100K, 0, a.issuedAt, a.validUntil, relayer);
        vm.prank(relayer); // qualquer conta retransmite
        oracle.submit(a, sig);

        vm.expectEmit(address(usd));
        emit MinCoverageUpdated(10_000, 12_500);
        vm.prank(gestor);
        usd.setMinCoverage(12_500);

        vm.prank(gestor);
        ReserveOracle other = new ReserveOracle(gestor);
        vm.expectEmit(address(usd));
        emit ReserveOracleUpdated(address(oracle), address(other));
        vm.prank(gestor);
        usd.setReserveOracle(other);
    }

    // ------------------------------------------------------------- auxiliares

    function _domain(uint256 chainId, address verifying) internal pure returns (bytes32) {
        return keccak256(
            abi.encode(
                keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"),
                keccak256("Glina ReserveOracle"),
                keccak256("1"),
                chainId,
                verifying
            )
        );
    }

    function _digest(ReserveOracle.Attestation memory a, uint256 chainId, address verifying)
        internal
        pure
        returns (bytes32)
    {
        bytes32 structHash = keccak256(
            abi.encode(
                keccak256(
                    "Attestation(address token,uint256 reserve,uint256 redeemedMark,uint64 sequence,uint64 issuedAt,uint64 validUntil)"
                ),
                a.token,
                a.reserve,
                a.redeemedMark,
                a.sequence,
                a.issuedAt,
                a.validUntil
            )
        );
        return MessageHashUtils.toTypedDataHash(_domain(chainId, verifying), structHash);
    }
}

/// @notice R10 (fuzz): `canIssue` concorda com a execucao e com um modelo
///         independente; toda emissao bem-sucedida deixa R_ef * 10000 >= k * supply.
contract ReserveFuzzTest is ReserveBase {
    function testFuzz_IssuanceRespectsCoverage(
        uint256 preIssue,
        uint256 redeemBefore,
        uint256 reserve,
        uint256 redeemAfter,
        uint256 kBps,
        uint256 amount,
        uint32 elapsed
    ) public {
        kBps = bound(kBps, 10_000, 30_000);
        preIssue = bound(preIssue, 1, 1e15);
        redeemBefore = bound(redeemBefore, 0, preIssue);
        reserve = bound(reserve, 0, 3e15);
        redeemAfter = bound(redeemAfter, 0, preIssue - redeemBefore);
        amount = bound(amount, 0, 3e15);
        uint256 dt = uint256(elapsed) % (2 * ATTESTATION_TTL);

        _attestReserve(usd, type(uint256).max);
        _issueUsd(alice, preIssue);
        vm.startPrank(gestor);
        usd.redeem(alice, redeemBefore);
        usd.setMinCoverage(kBps);
        vm.stopPrank();
        _attestReserve(usd, reserve); // fotografia ja inclui redeemBefore
        vm.prank(gestor);
        usd.redeem(alice, redeemAfter); // paga com a reserva: descontado
        vm.warp(block.timestamp + dt);

        uint256 supply = usd.totalSupply();
        uint256 eff = reserve > redeemAfter ? reserve - redeemAfter : 0;
        bool valid = dt < ATTESTATION_TTL;
        bool expectedOk = amount != 0 && valid && eff * 10_000 >= kBps * (supply + amount);

        (bool ok, CompliantToken.Reason reason) = usd.canIssue(bob, amount);
        assertEq(ok, expectedOk, "canIssue divergiu do modelo");
        if (amount != 0 && !valid) assertEq(uint8(reason), uint8(CompliantToken.Reason.RESERVE_STALE));
        if (amount != 0 && valid && !expectedOk) {
            assertEq(uint8(reason), uint8(CompliantToken.Reason.INSUFFICIENT_COVERAGE));
        }
        if (valid && amount != 0) {
            assertEq(amount <= usd.reserveStatus().maxIssuable, expectedOk, "maxIssuable divergiu");
        }

        vm.prank(gestor);
        (bool success,) = address(usd).call(abi.encodeCall(usd.issue, (bob, amount)));
        assertEq(success, ok, "execucao divergiu de canIssue");
        if (success) {
            assertGe(eff * 10_000, kBps * usd.totalSupply(), "emissao deixou cobertura abaixo de k");
        } else {
            assertEq(usd.totalSupply(), supply, "revert alterou supply");
        }
    }
}

/// @dev Sequencias aleatorias de atestacao, emissao, resgate, transferencia,
///      mudanca de k e passagem de tempo. O resultado esperado vem de um modelo
///      fantasma (reserva, marca, resgatado, validade, k), nao do contrato.
contract ReserveHandler is Test {
    TokenizedCurrency internal token;
    ReserveOracle internal oracle;
    uint256 internal key;
    address internal gestor;
    address[] internal actors;

    uint256 public ghost_supply;
    uint256 internal ghost_reserve;
    uint256 internal ghost_mark;
    uint256 internal ghost_redeemed;
    uint64 internal ghost_seq;
    uint64 internal ghost_validUntil;
    uint256 internal ghost_k = 10_000;

    uint256 public ghost_issues;
    uint256 public ghost_violations; // sucesso que o modelo proibia
    uint256 public ghost_wrongRejections; // rejeicao que o modelo permitia
    uint256 public ghost_coverageBreaches; // emissao que deixou R_ef < k * supply
    // Cobertura do proprio handler: quais desfechos a campanha atingiu.
    uint256 public ghost_rejectedDeficit;
    uint256 public ghost_rejectedStale;
    uint256 public ghost_heldSnapshots;

    constructor(
        TokenizedCurrency token_,
        ReserveOracle oracle_,
        uint256 key_,
        address gestor_,
        address[] memory actors_,
        uint64 seq,
        uint256 reserve,
        uint64 validUntil
    ) {
        token = token_;
        oracle = oracle_;
        key = key_;
        gestor = gestor_;
        actors = actors_;
        ghost_seq = seq;
        ghost_reserve = reserve;
        ghost_validUntil = validUntil;
    }

    function _ghostEff() internal view returns (uint256) {
        uint256 since = ghost_redeemed - ghost_mark;
        return since >= ghost_reserve ? 0 : ghost_reserve - since;
    }

    function attest(uint256 reserve, uint256 ttl) external {
        reserve = _bound(reserve, 0, 2_000_000_00);
        ttl = _bound(ttl, 1, oracle.MAX_VALIDITY());
        ReserveOracle.Attestation memory a = ReserveOracle.Attestation({
            token: address(token),
            reserve: reserve,
            redeemedMark: ghost_redeemed,
            sequence: ghost_seq + 1,
            issuedAt: uint64(block.timestamp),
            validUntil: uint64(block.timestamp + ttl)
        });
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(key, oracle.hashAttestation(a));
        oracle.submit(a, abi.encodePacked(r, s, v)); // valida: deve sempre ser aceita, mesmo em deficit
        ghost_seq = a.sequence;
        ghost_reserve = reserve;
        ghost_mark = ghost_redeemed;
        ghost_validUntil = a.validUntil;
    }

    /// Fotografia retida: o custodiante le a marca, ha um resgate antes da
    /// publicacao, e so entao a atestacao e submetida. O resgate deve ser descontado.
    function attestHeld(uint256 reserve, uint256 ttl, uint256 fromSeed, uint256 redeemAmt) external {
        reserve = _bound(reserve, 0, 2_000_000_00);
        ttl = _bound(ttl, 1, oracle.MAX_VALIDITY());
        ReserveOracle.Attestation memory a = ReserveOracle.Attestation({
            token: address(token),
            reserve: reserve,
            redeemedMark: ghost_redeemed,
            sequence: ghost_seq + 1,
            issuedAt: uint64(block.timestamp),
            validUntil: uint64(block.timestamp + ttl)
        });
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(key, oracle.hashAttestation(a));
        address from = actors[fromSeed % actors.length];
        redeemAmt = _bound(redeemAmt, 0, token.balanceOf(from));
        vm.prank(gestor);
        token.redeem(from, redeemAmt);
        ghost_supply -= redeemAmt;
        ghost_redeemed += redeemAmt;
        oracle.submit(a, abi.encodePacked(r, s, v));
        ghost_seq = a.sequence;
        ghost_reserve = reserve;
        ghost_mark = a.redeemedMark; // marca da fotografia, nao a atual
        ghost_validUntil = a.validUntil;
        ghost_heldSnapshots++;
    }

    function issue(uint256 toSeed, uint256 amount) external {
        address to = actors[toSeed % actors.length];
        amount = _bound(amount, 1, 50_000_00);
        bool valid = block.timestamp < ghost_validUntil;
        bool covered = _ghostEff() * 10_000 >= ghost_k * (ghost_supply + amount);
        bool expectedOk = valid && covered;
        vm.prank(gestor);
        try token.issue(to, amount) {
            ghost_supply += amount;
            ghost_issues++;
            if (!expectedOk) ghost_violations++;
            if (_ghostEff() * 10_000 < ghost_k * token.totalSupply()) ghost_coverageBreaches++;
        } catch {
            if (expectedOk) ghost_wrongRejections++;
            else if (!valid) ghost_rejectedStale++;
            else ghost_rejectedDeficit++;
        }
    }

    function redeem(uint256 fromSeed, uint256 amount) external {
        address from = actors[fromSeed % actors.length];
        amount = _bound(amount, 0, token.balanceOf(from));
        vm.prank(gestor);
        token.redeem(from, amount);
        ghost_supply -= amount;
        ghost_redeemed += amount;
    }

    function transfer(uint256 fromSeed, uint256 toSeed, uint256 amount) external {
        address from = actors[fromSeed % actors.length];
        address to = actors[toSeed % actors.length];
        amount = _bound(amount, 0, token.balanceOf(from));
        vm.prank(from);
        token.transfer(to, amount); // nunca bloqueada pelo lastro
    }

    function setK(uint256 k) external {
        k = _bound(k, 10_000, 30_000);
        vm.prank(gestor);
        token.setMinCoverage(k);
        ghost_k = k;
    }

    function warp(uint256 dt) external {
        dt = _bound(dt, 0, 2 days);
        vm.warp(block.timestamp + dt);
    }
}

/// @notice R10 (invariantes): propriedade "Lastro" da SPEC 3.3 sob sequencias.
contract ReserveInvariantTest is ReserveBase {
    ReserveHandler internal handler;

    function setUp() public override {
        super.setUp();
        ReserveOracle.Attestation memory a = _attestReserve(usd, 1_000_000_00);
        address[] memory actors = new address[](3);
        actors[0] = alice;
        actors[1] = bob;
        actors[2] = carol;
        // O handler age como gestor via prank; os papeis ficam com o gestor.
        handler = new ReserveHandler(usd, oracle, attestorKey, gestor, actors, a.sequence, a.reserve, a.validUntil);
        targetContract(address(handler));
    }

    /// Codex R10-4: sequencia dirigida pelo proprio handler mostra que ele
    /// alcanca os quatro desfechos (aceita, rejeitada por deficit, rejeitada por
    /// validade, fotografia retida) sem divergir do modelo.
    function test_HandlerReachesAllOutcomes() public {
        handler.issue(0, 1_000_00);
        handler.attest(0, 1 days); // deficit
        handler.issue(1, 1);
        handler.attestHeld(5_000_000_00, 1 days, 0, 500_00); // fotografia retida + resgate
        handler.issue(2, 1_000_00);
        handler.warp(1 days); // vence sem transacao intermediaria
        handler.issue(0, 1);
        assertEq(handler.ghost_issues(), 2);
        assertEq(handler.ghost_rejectedDeficit(), 1);
        assertEq(handler.ghost_rejectedStale(), 1);
        assertEq(handler.ghost_heldSnapshots(), 1);
        assertEq(handler.ghost_violations(), 0);
        assertEq(handler.ghost_wrongRejections(), 0);
        assertEq(handler.ghost_coverageBreaches(), 0);
        assertEq(usd.totalSupply(), handler.ghost_supply());
    }

    /// Toda emissao bem-sucedida deixou R_ef * 10000 >= k * supply naquele instante.
    function invariant_IssuanceAlwaysCovered() public view {
        assertEq(handler.ghost_coverageBreaches(), 0);
    }

    /// Nenhuma emissao que o modelo proibia (vencida, sem lastro) teve sucesso.
    function invariant_NoUncoveredIssuance() public view {
        assertEq(handler.ghost_violations(), 0);
    }

    /// Nenhuma emissao coberta e valida foi rejeitada.
    function invariant_NoWrongRejection() public view {
        assertEq(handler.ghost_wrongRejections(), 0);
    }

    function invariant_SupplyMatchesModel() public view {
        assertEq(usd.totalSupply(), handler.ghost_supply());
    }

    function invariant_MultiWalletConservation() public view {
        assertEq(usd.balanceOf(alice) + usd.balanceOf(bob) + usd.balanceOf(carol), usd.totalSupply());
    }

    /// O oraculo e o token concordam sobre a cobertura (mesma CoverageMath, mesmo k).
    function invariant_OracleAndTokenAgree() public view {
        assertEq(oracle.coverageOf(address(usd)).covered, usd.reserveStatus().covered);
        assertEq(oracle.coverageOf(address(usd)).effectiveReserve, usd.reserveStatus().effectiveReserve);
    }
}
