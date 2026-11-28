// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {CompliantToken} from "./CompliantToken.sol";
import {IdentityRegistry} from "./IdentityRegistry.sol";

/// @title TokenizedCurrency
/// @notice Moeda estrangeira fictícia tokenizada (USD, EUR ou GBP), 2 casas
///         decimais (centavos). O controle de emissao por lastro (R10) entra
///         pelo hook `_beforeIssue` numa etapa posterior.
contract TokenizedCurrency is CompliantToken {
    /// @notice Codigo ISO 4217 da moeda representada (ex.: "EUR").
    bytes3 public immutable currencyCode;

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
}
