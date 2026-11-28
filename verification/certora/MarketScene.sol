// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {TokenizedCurrency} from "../../contracts/src/TokenizedCurrency.sol";
import {IdentityRegistry} from "../../contracts/src/IdentityRegistry.sol";

// Dois objetos do mesmo tipo de produção no scene, com identidades próprias.
// Nenhuma função sobrescrita e nenhum acesso adicional a storage.
contract AssetCurrency is TokenizedCurrency {
    constructor(IdentityRegistry registry, address admin, Policy memory config)
        TokenizedCurrency("Asset", "ASSET", "EUR", registry, admin, config)
    {}
}

contract PaymentCurrency is TokenizedCurrency {
    constructor(IdentityRegistry registry, address admin, Policy memory config)
        TokenizedCurrency("Payment", "PAY", "BRL", registry, admin, config)
    {}
}
