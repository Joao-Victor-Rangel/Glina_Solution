// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {ReserveOracle} from "../../../contracts/src/ReserveOracle.sol";

contract RotatedReserveOracle is ReserveOracle {
    constructor(address admin) ReserveOracle(admin) {}
}

contract RevertingReserveOracle {
    error Unavailable();

    function reserveOf(address) external pure returns (ReserveOracle.Record memory) {
        revert Unavailable();
    }
}

contract CodeReference {
    function hasCode(address target) external view returns (bool) {
        return target.code.length != 0;
    }
}
