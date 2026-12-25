// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/// Minimal ERC-20, enough to stand in for a tokenised bond and a tokenised deposit.
contract MockToken {
    string public name;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;
    event Transfer(address indexed from, address indexed to, uint256 value);
    event Approval(address indexed owner, address indexed spender, uint256 value);

    constructor(string memory n) { name = n; }
    function mint(address to, uint256 v) external { balanceOf[to] += v; emit Transfer(address(0), to, v); }
    function approve(address s, uint256 v) external returns (bool) { allowance[msg.sender][s] = v; emit Approval(msg.sender, s, v); return true; }
    function transferFrom(address f, address t, uint256 v) external returns (bool) {
        allowance[f][msg.sender] -= v; balanceOf[f] -= v; balanceOf[t] += v; emit Transfer(f, t, v); return true;
    }
}

/// Plain atomic delivery-versus-payment between two banks on one EVM chain: both transfers happen or neither does.
/// This is the baseline the privacy options are compared with. Nothing here is hidden.
contract PlainDvP {
    event Settled(address indexed seller, address indexed buyer, address asset, address cash, uint256 assetAmount, uint256 cashAmount);

    function settle(MockToken asset, MockToken cash, address seller, address buyer, uint256 assetAmount, uint256 cashAmount) external {
        asset.transferFrom(seller, buyer, assetAmount);
        cash.transferFrom(buyer, seller, cashAmount);
        emit Settled(seller, buyer, address(asset), address(cash), assetAmount, cashAmount);
    }
}
