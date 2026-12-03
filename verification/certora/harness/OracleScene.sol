// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

// Independent EIP-712 encoding for the expected digest. It never writes storage.
contract OracleReference {
    function chainId() external view returns (uint256) {
        return block.chainid;
    }

    function nameHash() public pure returns (bytes32) {
        return keccak256("Glina ReserveOracle");
    }

    function versionHash() public pure returns (bytes32) {
        return keccak256("1");
    }

    function domain(uint256 chainId, address verifier) public pure returns (bytes32) {
        return keccak256(abi.encode(
            keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"),
            nameHash(),
            versionHash(),
            chainId,
            verifier
        ));
    }

    function digest(
        uint256 chainId, address verifier, address token, uint256 reserve, uint256 redeemedMark,
        uint64 sequence, uint64 issuedAt, uint64 validUntil
    ) external pure returns (bytes32) {
        bytes32 payload = keccak256(abi.encode(
            keccak256("Attestation(address token,uint256 reserve,uint256 redeemedMark,uint64 sequence,uint64 issuedAt,uint64 validUntil)"),
            token, reserve, redeemedMark, sequence, issuedAt, validUntil
        ));
        return keccak256(abi.encodePacked(hex"1901", domain(chainId, verifier), payload));
    }
}

// Read-only IReserveBacked surface for the oracle baseline and its mutant.
// Keeping it independent avoids importing a second ReserveOracle struct.
contract OracleReserveSubject {
    uint256 public totalSupply;
    uint256 public minCoverageBps;
    uint256 public totalRedeemed;

    constructor(uint256 supply, uint256 coverage, uint256 redeemed) {
        totalSupply = supply;
        minCoverageBps = coverage;
        totalRedeemed = redeemed;
    }
}

// Deliberately omits the two optional getters.
contract SupplyOnlySubject {
    uint256 public immutable totalSupply;

    constructor(uint256 supply) {
        totalSupply = supply;
    }
}
