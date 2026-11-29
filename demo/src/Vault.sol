// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title Vault — demo target for Hermes Mesh v1
/// @notice Deliberately vulnerable: withdraw() makes the external call
///         BEFORE updating balances, enabling classic reentrancy.
///         This is a DEMO contract. Never deploy with real funds.
contract Vault {
    mapping(address => uint256) public balances;

    function deposit() external payable {
        balances[msg.sender] += msg.value;
    }

    function withdraw() external {
        uint256 amount = balances[msg.sender];
        require(amount > 0, "nothing to withdraw");
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok, "transfer failed");
        // BUG: state updated AFTER the external call.
        balances[msg.sender] = 0;
    }

    function totalDeposits() external view returns (uint256) {
        return address(this).balance;
    }
}
