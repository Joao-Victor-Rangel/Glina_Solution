// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {EIP712} from "@openzeppelin/contracts/utils/cryptography/EIP712.sol";
import {ECDSA} from "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";

/// @notice Interface minima que um ativo lastreado expoe ao oraculo.
interface IReserveBacked {
    function totalSupply() external view returns (uint256);
    /// @dev Cobertura minima k_c em pontos-base (10000 = 1,0).
    function minCoverageBps() external view returns (uint256);
    /// @dev Contador cumulativo de resgates, monotono (nunca diminui nem da a volta).
    function totalRedeemed() external view returns (uint256);
}

/// @title CoverageMath
/// @notice Aritmetica inteira da regra de lastro (SPEC 5): R >= k (L + q).
/// @dev Escala: k em pontos-base, BPS = 10000 = 1,0. A comparacao exata
///      `R * BPS >= k * X` e feita como `R >= ceil(k * X / BPS)`, que e
///      equivalente para inteiros e evita overflow do lado esquerdo. O produto
///      `k * X` e calculado em 512 bits; se o requisito nao cabe em 256 bits,
///      nenhuma reserva o cobre.
library CoverageMath {
    uint256 internal constant BPS = 10_000;

    /// @return req reserva minima exigida (arredondada para cima); `max` se nao cabe.
    /// @return fits falso se o requisito excede 2^256 - 1 (nunca coberto).
    function requiredReserve(uint256 kBps, uint256 liability) internal pure returns (uint256 req, bool fits) {
        (uint256 high,) = Math.mul512(kBps, liability);
        if (high >= BPS) return (type(uint256).max, false);
        req = Math.mulDiv(kBps, liability, BPS);
        if (mulmod(kBps, liability, BPS) != 0) {
            if (req == type(uint256).max) return (type(uint256).max, false);
            unchecked {
                ++req;
            }
        }
        return (req, true);
    }

    function covers(uint256 reserve, uint256 kBps, uint256 liability) internal pure returns (bool) {
        (uint256 req, bool fits) = requiredReserve(kBps, liability);
        return fits && reserve >= req;
    }

    /// @notice Reserva atestada menos o que foi resgatado on-chain depois da
    ///         fotografia do custodiante (resgate paga com a propria reserva).
    /// @dev O contador e monotono e o oraculo rejeita marca acima do contador
    ///      na submissao, entao `redeemedNow >= redeemedMark`. Se ainda assim
    ///      vier marca maior (defesa em profundidade), reserva efetiva zero.
    function effectiveReserve(uint256 reserve, uint256 redeemedMark, uint256 redeemedNow)
        internal
        pure
        returns (uint256)
    {
        if (redeemedNow < redeemedMark) return 0;
        uint256 since = redeemedNow - redeemedMark;
        return since >= reserve ? 0 : reserve - since;
    }
}

/// @title ReserveOracle
/// @notice Reservas atestadas por moeda tokenizada (R10, SPEC 5). Cada
///         atestacao e um dado tipado EIP-712 assinado por um atestador
///         autorizado (custodiante simulado). Qualquer conta pode retransmitir
///         a atestacao (relayer); o que vale e a assinatura.
/// @dev Regras de aceite: assinatura de quem tem ATTESTOR_ROLE no momento da
///      submissao; sequencia estritamente crescente por token; `issuedAt` nao
///      futuro e nao anterior ao da atestacao vigente; `validUntil` no futuro
///      e no maximo `MAX_VALIDITY` apos `issuedAt`. Uma reserva menor (deficit)
///      e SEMPRE aceita e registrada, com evento de incidente: rejeita-la
///      manteria uma falsa aparencia de solvencia. A assinatura comprova a
///      origem da atestacao, nao a existencia do dinheiro externo.
contract ReserveOracle is AccessControl, EIP712 {
    bytes32 public constant ATTESTOR_ROLE = keccak256("ATTESTOR_ROLE");

    /// @notice Validade maxima de uma atestacao, contada de `issuedAt`.
    uint64 public constant MAX_VALIDITY = 7 days;

    /// @notice Salto maximo de sequencia entre atestacoes registradas. Permite
    ///         lacunas (atestacao assinada e nunca publicada), mas impede que um
    ///         erro do atestador leve a sequencia ao valor terminal e trave o token.
    uint64 public constant MAX_SEQUENCE_GAP = 1_000;

    bytes32 public constant ATTESTATION_TYPEHASH = keccak256(
        "Attestation(address token,uint256 reserve,uint256 redeemedMark,uint64 sequence,uint64 issuedAt,uint64 validUntil)"
    );

    /// @param token moeda tokenizada a que a reserva se refere.
    /// @param reserve R_c, nas mesmas unidades e casas decimais do passivo.
    /// @param redeemedMark `totalRedeemed()` do token lido na fotografia do
    ///        custodiante; resgates posteriores sao descontados da reserva.
    /// @param sequence numero de sequencia, estritamente crescente por token.
    /// @param issuedAt instante da fotografia (segundos Unix).
    /// @param validUntil fim da validade (exclusivo: vencida quando now >= validUntil).
    struct Attestation {
        address token;
        uint256 reserve;
        uint256 redeemedMark;
        uint64 sequence;
        uint64 issuedAt;
        uint64 validUntil;
    }

    struct Record {
        uint256 reserve;
        uint256 redeemedMark;
        uint64 sequence;
        uint64 issuedAt;
        uint64 validUntil;
        bool deficit;
    }

    struct CoverageStatus {
        bool attested;
        bool valid;
        bool covered;
        uint64 sequence;
        uint64 validUntil;
        uint256 reserve;
        uint256 effectiveReserve;
        uint256 supply;
        uint256 minCoverageBps;
        uint256 required;
    }

    mapping(address token => Record) private _records;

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
    /// @notice Incidente: a reserva efetiva nao cobre k * supply no momento do registro.
    event ReserveDeficit(
        address indexed token, uint64 indexed sequence, uint256 effectiveReserve, uint256 required, uint256 supply
    );
    /// @notice Fim do incidente: atestacao nova voltou a cobrir k * supply.
    event ReserveRestored(address indexed token, uint64 indexed sequence, uint256 effectiveReserve, uint256 required);
    event AttestationRevoked(address indexed token, uint64 indexed sequence, address indexed by);

    error InvalidAddress();
    error InvalidToken(address token);
    error InvalidSignature();
    error UnauthorizedAttestor(address signer);
    error StaleSequence(uint64 sequence, uint64 current);
    error SequenceGapTooLarge(uint64 sequence, uint64 current);
    error FutureRedeemedMark(uint256 redeemedMark, uint256 totalRedeemed);
    error FutureAttestation(uint64 issuedAt, uint256 nowTs);
    error NonMonotonicIssuedAt(uint64 issuedAt, uint64 current);
    error AttestationExpired(uint64 validUntil, uint256 nowTs);
    error ValidityTooLong(uint64 issuedAt, uint64 validUntil);

    constructor(address admin) EIP712("Glina ReserveOracle", "1") {
        if (admin == address(0)) revert InvalidAddress();
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }

    // ---------------------------------------------------------------- views

    function reserveOf(address token) external view returns (Record memory) {
        return _records[token];
    }

    /// @notice Digest EIP-712 que o atestador assina (dominio inclui chainId e este contrato).
    function hashAttestation(Attestation calldata a) public view returns (bytes32) {
        return _hashTypedDataV4(
            keccak256(
                abi.encode(
                    ATTESTATION_TYPEHASH, a.token, a.reserve, a.redeemedMark, a.sequence, a.issuedAt, a.validUntil
                )
            )
        );
    }

    function domainSeparator() external view returns (bytes32) {
        return _domainSeparatorV4();
    }

    /// @notice Situacao de cobertura agora, sem nova emissao (q = 0). A regra
    ///         aplicada na emissao fica no proprio token; ambos usam CoverageMath.
    function coverageOf(address token) external view returns (CoverageStatus memory s) {
        Record memory r = _records[token];
        s.attested = r.sequence != 0;
        s.valid = s.attested && r.validUntil > block.timestamp;
        s.sequence = r.sequence;
        s.validUntil = r.validUntil;
        s.reserve = r.reserve;
        // Sem atestacao ainda: preenche supply, k e exigido; covered fica falso.
        if (token.code.length == 0) return s;
        (s.effectiveReserve, s.supply, s.minCoverageBps, s.required, s.covered) = _coverage(token, r);
        s.covered = s.covered && s.valid;
    }

    // ------------------------------------------------------------ operacoes

    /// @notice Registra uma atestacao assinada. Qualquer conta pode enviar.
    function submit(Attestation calldata a, bytes calldata signature) external {
        if (a.token == address(0) || a.token.code.length == 0) revert InvalidToken(a.token);

        (address signer, ECDSA.RecoverError err,) = ECDSA.tryRecoverCalldata(hashAttestation(a), signature);
        if (err != ECDSA.RecoverError.NoError) revert InvalidSignature();
        if (!hasRole(ATTESTOR_ROLE, signer)) revert UnauthorizedAttestor(signer);

        Record storage r = _records[a.token];
        if (a.sequence < r.sequence) revert StaleSequence(a.sequence, r.sequence); // Mutante: admite sequência repetida.
        if (a.sequence - r.sequence > MAX_SEQUENCE_GAP) revert SequenceGapTooLarge(a.sequence, r.sequence);
        _checkRedeemedMark(a.token, a.redeemedMark);
        if (a.issuedAt > block.timestamp) revert FutureAttestation(a.issuedAt, block.timestamp);
        if (a.issuedAt < r.issuedAt) revert NonMonotonicIssuedAt(a.issuedAt, r.issuedAt);
        if (a.validUntil <= block.timestamp) revert AttestationExpired(a.validUntil, block.timestamp);
        if (a.validUntil > a.issuedAt + MAX_VALIDITY) revert ValidityTooLong(a.issuedAt, a.validUntil);

        // Sem checagem do valor da reserva: deficit e registrado, nunca rejeitado.
        r.reserve = a.reserve;
        r.redeemedMark = a.redeemedMark;
        r.sequence = a.sequence;
        r.issuedAt = a.issuedAt;
        r.validUntil = a.validUntil;
        emit AttestationRecorded(
            a.token, a.sequence, signer, a.reserve, a.redeemedMark, a.issuedAt, a.validUntil, msg.sender
        );

        (uint256 eff, uint256 supply,, uint256 required, bool covered) = _coverage(a.token, r);
        if (!covered) {
            r.deficit = true;
            emit ReserveDeficit(a.token, a.sequence, eff, required, supply);
        } else if (r.deficit) {
            r.deficit = false;
            emit ReserveRestored(a.token, a.sequence, eff, required);
        }
    }

    /// @notice Emergencia (ex.: chave do atestador comprometida): encerra a
    ///         validade da atestacao vigente. So bloqueia emissao (falha segura);
    ///         a sequencia e mantida, entao atestacoes antigas continuam invalidas.
    function revokeAttestation(address token) external onlyRole(DEFAULT_ADMIN_ROLE) {
        Record storage r = _records[token];
        if (r.validUntil > block.timestamp) r.validUntil = uint64(block.timestamp);
        emit AttestationRevoked(token, r.sequence, msg.sender);
    }

    // ------------------------------------------------------------- internos

    /// @dev A fotografia nao pode citar resgates que ainda nao aconteceram.
    ///      Como o contador e monotono, uma marca aceita nunca fica "a frente".
    ///      Token sem contador: so marca zero.
    function _checkRedeemedMark(address token, uint256 mark) private view {
        uint256 current;
        try IReserveBacked(token).totalRedeemed() returns (uint256 t) {
            current = t;
        } catch {}
        if (mark > current) revert FutureRedeemedMark(mark, current);
    }

    /// @dev Le supply, k e contador de resgates do token. Se o token nao expoe
    ///      k ou o contador, usa k = 1,0 e nenhum resgate posterior.
    function _coverage(address token, Record memory r)
        private
        view
        returns (uint256 eff, uint256 supply, uint256 kBps, uint256 required, bool covered)
    {
        supply = IReserveBacked(token).totalSupply();
        kBps = CoverageMath.BPS;
        try IReserveBacked(token).minCoverageBps() returns (uint256 k) {
            kBps = k;
        } catch {}
        uint256 redeemedNow = r.redeemedMark;
        try IReserveBacked(token).totalRedeemed() returns (uint256 t) {
            redeemedNow = t;
        } catch {}
        eff = CoverageMath.effectiveReserve(r.reserve, r.redeemedMark, redeemedNow);
        bool fits;
        (required, fits) = CoverageMath.requiredReserve(kBps, supply);
        covered = fits && eff >= required;
    }
}
