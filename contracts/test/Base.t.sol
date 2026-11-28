// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {Test} from "forge-std/Test.sol";
import {IdentityRegistry} from "../src/IdentityRegistry.sol";
import {CompliantToken} from "../src/CompliantToken.sol";
import {RestrictedShare} from "../src/RestrictedShare.sol";
import {TokenizedCurrency} from "../src/TokenizedCurrency.sol";
import {ReserveOracle} from "../src/ReserveOracle.sol";

/// @dev Cenario ficticio compartilhado pelos testes.
abstract contract GlinaBase is Test {
    uint8 internal constant GROUP_A = 1; // grupo aceito nas cotas
    uint8 internal constant GROUP_B = 2; // grupo aceito so nas moedas
    uint256 internal constant CAP = 1000; // teto de cotas por carteira
    uint64 internal constant LOCKUP = 30 days;
    uint64 internal constant T0 = 1_800_000_000;
    /// @dev Reserva inicial de eur no cenario: 1 bilhao de EUR em centavos.
    uint256 internal constant EUR_RESERVE = 1_000_000_000_00;
    /// @dev Validade padrao das atestacoes dos testes.
    uint64 internal constant ATTESTATION_TTL = 1 days;

    IdentityRegistry internal id;
    RestrictedShare internal share;
    TokenizedCurrency internal eur;
    ReserveOracle internal oracle;
    address internal attestor;
    uint256 internal attestorKey;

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
        _setUpReserveOracle();
    }

    // ------------------------------------------------------------ lastro (R10)

    /// @dev Implanta o oraculo (admin = gestor), autoriza o atestador, liga o
    ///      oraculo a `eur` e publica uma atestacao valida de EUR_RESERVE.
    ///      Reutilizavel: suites com outras moedas chamam `_connectReserve`.
    function _setUpReserveOracle() internal {
        (attestor, attestorKey) = makeAddrAndKey("atestador");
        vm.startPrank(gestor);
        oracle = new ReserveOracle(gestor);
        oracle.grantRole(oracle.ATTESTOR_ROLE(), attestor);
        vm.stopPrank();
        _connectReserve(eur, EUR_RESERVE);
    }

    /// @dev Liga `token` ao oraculo do cenario e publica a primeira atestacao.
    function _connectReserve(TokenizedCurrency token, uint256 reserve) internal {
        vm.prank(gestor);
        token.setReserveOracle(oracle);
        _attestReserve(token, reserve);
    }

    /// @dev Proxima atestacao de `token`: sequencia + 1, fotografia agora,
    ///      marca de resgates atual e validade ATTESTATION_TTL.
    function _nextAttestation(TokenizedCurrency token, uint256 reserve)
        internal
        view
        returns (ReserveOracle.Attestation memory a)
    {
        a = ReserveOracle.Attestation({
            token: address(token),
            reserve: reserve,
            redeemedMark: token.totalRedeemed(),
            sequence: oracle.reserveOf(address(token)).sequence + 1,
            issuedAt: uint64(block.timestamp),
            validUntil: uint64(block.timestamp) + ATTESTATION_TTL
        });
    }

    function _signAttestation(uint256 key, ReserveOracle.Attestation memory a) internal view returns (bytes memory) {
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(key, oracle.hashAttestation(a));
        return abi.encodePacked(r, s, v);
    }

    /// @dev Assina com a chave do atestador e submete (o teste age como relayer).
    function _attestReserve(TokenizedCurrency token, uint256 reserve)
        internal
        returns (ReserveOracle.Attestation memory a)
    {
        a = _nextAttestation(token, reserve);
        oracle.submit(a, _signAttestation(attestorKey, a));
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
