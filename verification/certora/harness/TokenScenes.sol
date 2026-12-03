// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {CompliantToken} from "../../../contracts/src/CompliantToken.sol";
import {IdentityRegistry} from "../../../contracts/src/IdentityRegistry.sol";
import {RestrictedShare} from "../../../contracts/src/RestrictedShare.sol";
import {TokenizedCurrency} from "../../../contracts/src/TokenizedCurrency.sol";

// Cenas dos ativos com nome e símbolo fixos, iguais aos do deploy
// (contracts/ignition/modules/GlinaNexus.ts). Strings com menos de 32 bytes
// ficam num único slot; com tamanho simbólico, a cópia no construtor tem um
// laço sem limite e a base de todo invariante para em "Unwinding condition".
// O restante do construtor e todo o código de execução são os de produção.
contract RestrictedShareScene is RestrictedShare {
    constructor(IdentityRegistry identity_, address admin, CompliantToken.Policy memory p)
        RestrictedShare("Glina Cota", "GCOTA", identity_, admin, p)
    {}
}

contract TokenizedCurrencyScene is TokenizedCurrency {
    constructor(bytes3 currencyCode_, IdentityRegistry identity_, address admin, CompliantToken.Policy memory p)
        TokenizedCurrency("Glina Euro", "GEUR", currencyCode_, identity_, admin, p)
    {}
}
