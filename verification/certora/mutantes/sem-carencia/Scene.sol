// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {CompliantToken} from "./CompliantToken.sol";
import {IdentityRegistry} from "../../../../contracts/src/IdentityRegistry.sol";
import {RestrictedShare} from "./RestrictedShare.sol";

// Mesma cena de harness/TokenScenes.sol, sobre a cópia mutada.
contract RestrictedShareScene is RestrictedShare {
    constructor(IdentityRegistry identity_, address admin, CompliantToken.Policy memory p)
        RestrictedShare("Glina Cota", "GCOTA", identity_, admin, p)
    {}
}
