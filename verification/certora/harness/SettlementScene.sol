// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {IdentityRegistry} from "../../../contracts/src/IdentityRegistry.sol";
import {TokenizedCurrency} from "../../../contracts/src/TokenizedCurrency.sol";
import {CompliantToken} from "../../../contracts/src/CompliantToken.sol";

// Fixture only. The observer is a separate call, so Solidity cannot remove
// its store when the payment token later reverts.
contract SettlementTrace {
    uint8 public mark;

    function canonicalCurrencyCodeHash() external pure returns (bytes32) {
        return keccak256(type(TokenizedCurrency).runtimeCode);
    }

    function runtimeCodeHash(address target) external view returns (bytes32) {
        return target.codehash;
    }

    function record(uint8 point) external {
        mark = point;
    }
}

abstract contract SettlementLedger is ERC20 {
    IdentityRegistry public immutable identity;
    SettlementTrace public immutable trace;
    uint32 public constant policyVersion = 1;
    bytes32 public constant policyHash = keccak256("Settlement fixture");

    constructor(IdentityRegistry registry, SettlementTrace observer) ERC20("Scene", "SCENE") {
        identity = registry;
        trace = observer;
    }

    function decimals() public pure override returns (uint8) {
        return 2;
    }

    function fund(address wallet, uint256 amount) external {
        _mint(wallet, amount);
    }

    function actualBalance(address wallet) external view returns (uint256) {
        return super.balanceOf(wallet);
    }

    function unlockedBalanceOf(address wallet) external view returns (uint256) {
        return balanceOf(wallet);
    }

    function canTransferFrom(address operator, address from, address to, uint256 amount)
        external view virtual returns (bool, CompliantToken.Reason)
    {
        return _preview(operator, from, to, amount);
    }

    function _preview(address operator, address from, address to, uint256 amount)
        internal view returns (bool, CompliantToken.Reason)
    {
        if (from == address(0) || to == address(0)) return (false, CompliantToken.Reason.INVALID_ADDRESS);
        if (amount > balanceOf(from)) return (false, CompliantToken.Reason.INSUFFICIENT_BALANCE);
        if (amount > allowance(from, operator)) return (false, CompliantToken.Reason.INSUFFICIENT_ALLOWANCE);
        return (true, CompliantToken.Reason.OK);
    }
}

contract FaultAsset is SettlementLedger {
    enum Mode { Deliver, NoMovement, ReportOnly }

    Mode private _mode;
    mapping(address => uint256) private _reported;

    constructor(IdentityRegistry registry, SettlementTrace observer) SettlementLedger(registry, observer) {}

    function currencyCode() external pure returns (bytes3) { return "EUR"; }

    function configure(Mode mode, address seller, address buyer, uint256 amount) external {
        _mode = mode;
        _reported[seller] = amount;
        _reported[buyer] = 0;
    }

    function balanceOf(address wallet) public view override returns (uint256) {
        return _mode == Mode.ReportOnly ? _reported[wallet] : super.balanceOf(wallet);
    }

    function transferFrom(address from, address to, uint256 amount) public override returns (bool) {
        if (_mode == Mode.Deliver) {
            super.transferFrom(from, to, amount);
            trace.record(1);
        } else if (_mode == Mode.ReportOnly) {
            _reported[from] -= amount;
            _reported[to] += amount;
        }
        return true;
    }
}

contract FaultPayment is SettlementLedger {
    uint8 private _failAt;
    uint8 private _nextLeg;

    error InjectedFailure(uint8 leg);

    constructor(IdentityRegistry registry, SettlementTrace observer) SettlementLedger(registry, observer) {}

    function currencyCode() external pure returns (bytes3) { return "BRL"; }

    function configure(uint8 failAt) external {
        _failAt = failAt;
        _nextLeg = 2;
    }

    function transferFrom(address from, address to, uint256 amount) public override returns (bool) {
        uint8 leg = _nextLeg;
        if (leg == _failAt) {
            trace.record(leg + 2);
            revert InjectedFailure(leg);
        }
        super.transferFrom(from, to, amount);
        trace.record(leg);
        ++_nextLeg;
        return true;
    }
}
