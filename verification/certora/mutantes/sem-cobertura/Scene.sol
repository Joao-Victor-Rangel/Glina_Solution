// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {CompliantToken} from "../../../../contracts/src/CompliantToken.sol";
import {IdentityRegistry} from "../../../../contracts/src/IdentityRegistry.sol";
import {TokenizedCurrency} from "./TokenizedCurrency.sol";

// Mesma cena de harness/TokenScenes.sol, sobre a cópia mutada.
contract TokenizedCurrencyScene is TokenizedCurrency {
    constructor(bytes3 currencyCode_, IdentityRegistry identity_, address admin, CompliantToken.Policy memory p)
        TokenizedCurrency("Glina Euro", "GEUR", currencyCode_, identity_, admin, p)
    {}
}
