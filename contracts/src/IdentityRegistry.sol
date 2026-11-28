// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// @title IdentityRegistry
/// @notice Registro de elegibilidade de carteiras. Nao guarda nome, documento,
///         pais nem hash de CPF: so um sinal de verificacao, um grupo de
///         elegibilidade opaco (0-255, mapeado off-chain) e a validade.
contract IdentityRegistry is AccessControl {
    bytes32 public constant REGISTRAR_ROLE = keccak256("REGISTRAR_ROLE");

    /// @notice Validade maxima de uma credencial a partir da emissao.
    uint64 public constant MAX_VALIDITY = 730 days;

    struct Credential {
        uint64 expiresAt;
        uint8 eligibilityGroup;
        bool active;
    }

    mapping(address wallet => Credential) private _credentials;
    mapping(address wallet => uint128) public credentialGeneration;
    mapping(address wallet => bool) public permanentlyExcluded;

    event CredentialIssued(address indexed wallet, uint8 eligibilityGroup, uint64 expiresAt);
    event CredentialRevoked(address indexed wallet);
    event WalletPermanentlyExcluded(address indexed wallet);

    error InvalidWallet();
    error InvalidExpiry(uint64 expiresAt);
    error WalletPermanentlyExcludedFromIdentity(address wallet);

    constructor(address admin) {
        if (admin == address(0)) revert InvalidWallet();
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(REGISTRAR_ROLE, admin);
    }

    /// @notice Emite ou renova a credencial de uma carteira.
    function issue(address wallet, uint8 eligibilityGroup, uint64 expiresAt) external onlyRole(REGISTRAR_ROLE) {
        if (wallet == address(0)) revert InvalidWallet();
        if (permanentlyExcluded[wallet]) revert WalletPermanentlyExcludedFromIdentity(wallet);
        if (expiresAt <= block.timestamp || expiresAt > block.timestamp + MAX_VALIDITY) {
            revert InvalidExpiry(expiresAt);
        }
        // Apos revogacao, invalida tambem autorizacoes feitas durante a quarentena.
        if (!_credentials[wallet].active && credentialGeneration[wallet] != 0) ++credentialGeneration[wallet];
        _credentials[wallet] = Credential({expiresAt: expiresAt, eligibilityGroup: eligibilityGroup, active: true});
        emit CredentialIssued(wallet, eligibilityGroup, expiresAt);
    }

    /// @notice Revoga a credencial. Nao mexe em saldos: revogar nao confisca.
    function revoke(address wallet) external onlyRole(REGISTRAR_ROLE) {
        // Enderecos excluidos sao operadores sem credencial. O registrador
        // nao pode invalidar as allowances concedidas a esses operadores.
        if (permanentlyExcluded[wallet]) return;
        _revoke(wallet);
    }

    /// @notice Reserva um contrato para atuar sem credencial, como o mercado.
    function permanentlyExclude(address wallet) external onlyRole(DEFAULT_ADMIN_ROLE) {
        if (wallet.code.length == 0) revert InvalidWallet();
        if (permanentlyExcluded[wallet]) return;
        permanentlyExcluded[wallet] = true;
        _revoke(wallet);
        emit WalletPermanentlyExcluded(wallet);
    }

    function _revoke(address wallet) private {
        ++credentialGeneration[wallet];
        delete _credentials[wallet];
        emit CredentialRevoked(wallet);
    }

    /// @notice Verdadeiro se a credencial esta ativa e dentro da validade agora.
    function isVerified(address wallet) public view returns (bool) {
        Credential memory c = _credentials[wallet];
        return !permanentlyExcluded[wallet] && c.active && c.expiresAt > block.timestamp;
    }

    function eligibilityGroupOf(address wallet) external view returns (uint8) {
        return _credentials[wallet].eligibilityGroup;
    }

    function credentialOf(address wallet)
        external
        view
        returns (bool verified, uint8 eligibilityGroup, uint64 expiresAt)
    {
        Credential memory c = _credentials[wallet];
        return (isVerified(wallet), c.eligibilityGroup, c.expiresAt);
    }
}
