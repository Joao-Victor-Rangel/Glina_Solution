// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {TokenizedCurrency} from "../../../contracts/src/TokenizedCurrency.sol";
import {IdentityRegistry} from "../../../contracts/src/IdentityRegistry.sol";

// Two distinct deployments of the production implementation.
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

// Reference encoding for offerHash and termsHash.
contract MarketReference {
    function offer(
        address market, uint256 id, address seller, address asset, uint128 quantity, uint128 price, uint64 expiry
    ) external view returns (bytes32) {
        return keccak256(abi.encode(block.chainid, market, id, seller, asset, quantity, price, expiry));
    }

    function proposal(
        bytes32 offerCommitment, uint256 id, address buyer, uint128 price, uint128 maxFee,
        uint64 expiry, address treasury, uint32 assetVersion, uint32 paymentVersion
    ) external pure returns (bytes32) {
        return keccak256(abi.encode(
            offerCommitment, id, buyer, price, maxFee, expiry, treasury, assetVersion, paymentVersion
        ));
    }
}
