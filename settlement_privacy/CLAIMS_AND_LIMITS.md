# Claims and limits

Measured on 25 December 2026. Nothing was sent from my own accounts.

- Plain DvP: Foundry 1.8.5, solc 0.8.24, a local chain, mock tokens. One `settle` call used 104,159 gas; 2 of its 3 logs are token transfers that carry the amount; both balances are readable with one `balanceOf` call. Gas on a local chain says nothing about cost on a live chain.
- Zama: cUSDT at 0xAe0207C757Aa2B4019Ad96edD0092ddc63EF0c50 on Ethereum. 120,060 blocks ending at block 26,706,136 (about 17 days), `ConfidentialTransfer` logs read in 2,000-block windows from rpc.flashbots.net. 287 transactions touched the token: 30 direct `confidentialTransfer`, 28 `confidentialTransferAndCall`, the rest other functions. All 28 calls succeeded and went to one contract that Sourcify names `VaultBatcherConfidentialRouter`. None emitted a plain ERC-20 `Transfer` log. In a transaction I decoded, the batcher's `Joined` event has the account indexed and the amount as a bytes32 handle. This is a deposit batcher, not a DvP; I found no live DvP contract on this token. The result shows that a call through a contract can keep the amount encrypted; it is not a settlement test.
- Not run: Rayls Enygma DvP (the Private Network Hub is a permissioned Besu chain with no public RPC; described from docs.rayls.com, updated 25 November 2026), Canton, DFNS swap contracts (no mainnet deployment verified), the J.P. Morgan Kinexys, Chainlink and Ondo test (2025 testnet), ZKsync Prividium (vendor talk).
- Privacy here means hidden from other network members and the public, not from the counterparty or the Private Network operator, who can read the terms by design.
- ERC-7984 is a draft standard. No price, investment or ranking view is given.
