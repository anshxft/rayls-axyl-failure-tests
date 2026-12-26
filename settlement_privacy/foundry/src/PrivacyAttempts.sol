// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/// Three "simple" ways someone might try to hide a settlement amount on a public EVM chain.
/// They are here to be tested, not to be used. Each one fails in a different, measurable way.

/// 1. A ledger with a `private` balance variable. `private` only stops other contracts compiling against it.
contract PrivateKeywordLedger {
    mapping(address => uint256) private bal; // storage slot 0
    function credit(address who, uint256 v) external { bal[who] += v; }
    function move(address from, address to, uint256 v) external { bal[from] -= v; bal[to] += v; }
}

/// 2. Only a hash of the amount is stored and logged. An unsalted hash of a small number can be brute-forced.
contract HashedAmountDvP {
    event Committed(bytes32 indexed tradeId, bytes32 amountHash);
    mapping(bytes32 => bytes32) public hashOf;
    function commit(bytes32 tradeId, uint256 amount) external {
        bytes32 h = keccak256(abi.encode(amount));
        hashOf[tradeId] = h;
        emit Committed(tradeId, h);
    }
}

/// 3. Salted commit then reveal. The commitment cannot be brute-forced, but the settlement call must reveal the amount.
contract CommitRevealDvP {
    event Committed(bytes32 indexed tradeId, bytes32 commitment);
    event Settled(bytes32 indexed tradeId); // no amount in the event
    mapping(bytes32 => bytes32) public commitmentOf;
    mapping(address => uint256) internal cash;

    function fund(address who, uint256 v) external { cash[who] += v; }
    function commit(bytes32 tradeId, bytes32 commitment) external { commitmentOf[tradeId] = commitment; emit Committed(tradeId, commitment); }
    function settle(bytes32 tradeId, address from, address to, uint256 amount, bytes32 salt) external {
        require(keccak256(abi.encode(amount, salt)) == commitmentOf[tradeId], "bad reveal");
        cash[from] -= amount; cash[to] += amount;
        emit Settled(tradeId);
    }
}
