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

interface ListedToken {
    function currencyCode() external view returns (bytes3);
    function identity() external view returns (IdentityRegistry);
}

// Reference encoding for offerHash and termsHash.
contract MarketReference {
    function listable(address payment, address asset) external view returns (bool) {
        if (asset == address(0) || asset == payment || asset.code.length == 0) return false;
        try ListedToken(asset).currencyCode() returns (bytes3 code) {
            if (code == bytes3(0) || code == "BRL") return false;
        } catch {
            return false;
        }
        try ListedToken(asset).identity() returns (IdentityRegistry registry) {
            return registry == ListedToken(payment).identity();
        } catch {
            return false;
        }
    }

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
