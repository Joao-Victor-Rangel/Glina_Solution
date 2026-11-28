// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {CompliantToken} from "./CompliantToken.sol";
import {IdentityRegistry} from "../../../../contracts/src/IdentityRegistry.sol";

/// @title RestrictedShare
/// @notice Cotas fictícias de uma estrutura de investimento. Unidades inteiras
///         (0 casas decimais). Todas as quatro guardas valem em qualquer
///         caminho de movimentacao.
contract RestrictedShare is CompliantToken {
    constructor(string memory name_, string memory symbol_, IdentityRegistry identity_, address admin, Policy memory p)
        CompliantToken(name_, symbol_, 0, identity_, admin, p)
    {}
}
