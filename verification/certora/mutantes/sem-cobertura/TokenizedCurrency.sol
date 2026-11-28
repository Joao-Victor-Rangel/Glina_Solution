// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {CompliantToken} from "../../../../contracts/src/CompliantToken.sol";
import {IdentityRegistry} from "../../../../contracts/src/IdentityRegistry.sol";
import {ReserveOracle, CoverageMath} from "../../../../contracts/src/ReserveOracle.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";

/// @title TokenizedCurrency
/// @notice Moeda estrangeira ficticia tokenizada (USD, EUR ou GBP), 2 casas
///         decimais (centavos). Toda emissao exige lastro (R10, SPEC 5):
///         oraculo configurado, atestacao valida NO MOMENTO da execucao e
///         R_c >= k_c (L_c + q), com R_c, L_c e q em centavos e k_c em
///         pontos-base (10000 = 1,0). Sem lastro suficiente o token fica em
///         modo restrito: so a emissao para; transferencias e resgates seguem.
/// @dev R_c efetiva = reserva atestada menos resgates feitos depois da
///      fotografia do custodiante (`redeemedMark`), porque o resgate paga com
///      a propria reserva. Reativacao: automatica quando uma atestacao valida
///      cobre k (L + q); nao ha botao administrativo que ignore o lastro.
contract TokenizedCurrency is CompliantToken {
    /// @notice Codigo ISO 4217 da moeda representada (ex.: "EUR").
    // Gravado so no construtor para manter o runtime identico entre moedas.
    bytes3 public currencyCode;

    /// @notice Escala de k_c: 10000 pontos-base = 1,0.
    uint256 public constant COVERAGE_SCALE = CoverageMath.BPS;
    /// @notice k_c minimo: 1,0 (nunca reserva fracionaria).
    uint256 public constant MIN_COVERAGE_BPS = 10_000;
    /// @notice k_c maximo: 3,0 (evita travar a emissao por erro de digitacao).
    uint256 public constant MAX_COVERAGE_BPS = 30_000;

    ReserveOracle public reserveOracle;
    /// @notice k_c em pontos-base. Inicia em 1,0.
    uint256 public minCoverageBps = MIN_COVERAGE_BPS;
    /// @notice Total resgatado acumulado (monotono, aritmetica checada),
    ///         assinado pelo atestador como `redeemedMark` na fotografia.
    /// @dev So estouraria apos resgatar mais de 2^256 - 1 centavos no total.
    uint256 public totalRedeemed;

    event ReserveOracleUpdated(address indexed previous, address indexed current);
    event MinCoverageUpdated(uint256 previousBps, uint256 currentBps);

    error ReserveNotConfigured();
    error ReserveStale(uint64 validUntil, uint256 nowTs);
    error InsufficientCoverage(uint256 required, uint256 reserve);
    error InvalidCoverage(uint256 bps);

    struct ReserveStatus {
        bool configured;
        bool valid;
        bool covered;
        uint64 sequence;
        uint64 validUntil;
        uint256 effectiveReserve;
        uint256 supply;
        uint256 minCoverageBps;
        uint256 required;
        uint256 maxIssuable;
    }

    constructor(
        string memory name_,
        string memory symbol_,
        bytes3 currencyCode_,
        IdentityRegistry identity_,
        address admin,
        Policy memory p
    ) CompliantToken(name_, symbol_, 2, identity_, admin, p) {
        currencyCode = currencyCode_;
    }

    // ----------------------------------------------------------- governanca

    /// @notice Troca do oraculo: ancora de confianca, por isso so o admin raiz.
    function setReserveOracle(ReserveOracle oracle) external onlyRole(DEFAULT_ADMIN_ROLE) {
        if (address(oracle).code.length == 0) revert InvalidAddress();
        emit ReserveOracleUpdated(address(reserveOracle), address(oracle));
        reserveOracle = oracle;
    }

    /// @notice k_c em pontos-base, limitado a [1,0; 3,0].
    function setMinCoverage(uint256 bps) external onlyRole(POLICY_ADMIN_ROLE) {
        if (bps < MIN_COVERAGE_BPS || bps > MAX_COVERAGE_BPS) revert InvalidCoverage(bps);
        emit MinCoverageUpdated(minCoverageBps, bps);
        minCoverageBps = bps;
    }

    // ---------------------------------------------------------------- views

    /// @notice Situacao de lastro agora, para a interface e o auditor.
    /// @dev `maxIssuable` = floor(R_ef * 10000 / k) - L (0 se negativo ou se a
    ///      atestacao nao vale): a maior emissao que a regra aceitaria agora.
    function reserveStatus() external view returns (ReserveStatus memory s) {
        s.supply = totalSupply();
        s.minCoverageBps = minCoverageBps;
        ReserveOracle o = reserveOracle;
        if (address(o) == address(0)) return s;
        s.configured = true;
        ReserveOracle.Record memory r = o.reserveOf(address(this));
        s.sequence = r.sequence;
        s.validUntil = r.validUntil;
        s.valid = r.sequence != 0 && r.validUntil > block.timestamp;
        s.effectiveReserve = CoverageMath.effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed);
        bool fits;
        (s.required, fits) = CoverageMath.requiredReserve(s.minCoverageBps, s.supply);
        s.covered = s.valid && fits && s.effectiveReserve >= s.required;
        if (s.valid) {
            uint256 cap = Math.mulDiv(s.effectiveReserve, COVERAGE_SCALE, s.minCoverageBps);
            s.maxIssuable = cap > s.supply ? cap - s.supply : 0;
        }
    }

    // ------------------------------------------------------------- internos

    /// @dev Regra de lastro, unica fonte para `canIssue` e para a execucao.
    function _reserveCheck(uint256 amount)
        private
        view
        returns (Reason reason, uint64 validUntil, uint256 required, uint256 reserve)
    {
        ReserveOracle o = reserveOracle;
        if (address(o) == address(0)) return (Reason.RESERVE_NOT_CONFIGURED, 0, 0, 0);
        ReserveOracle.Record memory r = o.reserveOf(address(this));
        validUntil = r.validUntil;
        // Checado a cada execucao: vence com o relogio, sem transacao previa.
        if (r.sequence == 0 || validUntil <= block.timestamp) return (Reason.RESERVE_STALE, validUntil, 0, 0);
        reserve = CoverageMath.effectiveReserve(r.reserve, r.redeemedMark, totalRedeemed);
        // L + q nao estoura: `_check` ja garantiu folga do supply (SUPPLY_LIMIT).
        bool fits;
        (required, fits) = CoverageMath.requiredReserve(minCoverageBps, totalSupply() + amount);
        // Mutante: a emissão admite uma reserva abaixo do requisito.
        return (Reason.OK, validUntil, required, reserve);
    }

    function _issueCheck(address, uint256 amount) internal view override returns (Reason reason) {
        (reason,,,) = _reserveCheck(amount);
    }

    function _beforeIssue(address, uint256 amount) internal view override {
        (Reason reason, uint64 validUntil, uint256 required, uint256 reserve) = _reserveCheck(amount);
        if (reason == Reason.RESERVE_NOT_CONFIGURED) revert ReserveNotConfigured();
        if (reason == Reason.RESERVE_STALE) revert ReserveStale(validUntil, block.timestamp);
        if (reason == Reason.INSUFFICIENT_COVERAGE) revert InsufficientCoverage(required, reserve);
    }

    function _afterRedeem(address, uint256 amount) internal override {
        totalRedeemed += amount;
    }
}
