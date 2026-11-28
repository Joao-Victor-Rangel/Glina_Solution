// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";

/// @dev Apenas para benchmarks: os pontos de entrada expoem o mint e burn da OZ.
contract PureERC20 is ERC20 {
    constructor() ERC20("Baseline OpenZeppelin", "OZ") {}

    function mint(address to, uint256 amount) external {
        _mint(to, amount);
    }

    function burn(address from, uint256 amount) external {
        _burn(from, amount);
    }
}

/// @dev O mesmo operador faz as tres pernas para ambos os tipos de token.
/// Assim o pagamento e a tarifa compartilham saldo, allowance e endereco aquecidos.
contract ThreeTransfers {
    function move(
        IERC20 asset,
        IERC20 payment,
        address seller,
        address buyer,
        address treasury,
        uint256 quantity,
        uint256 gross,
        uint256 fee
    ) external {
        require(asset.transferFrom(seller, buyer, quantity));
        require(payment.transferFrom(buyer, seller, gross));
        require(payment.transferFrom(buyer, treasury, fee));
    }
}
