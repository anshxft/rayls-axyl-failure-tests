# Claims and limits

Measured on 20 December 2026 through public RPCs. Nothing was sent from my own accounts.

- Zama: address taken from zama-ai/protocol-registry (mainnet.md, copy in `probe/`). ABI from Sourcify. 408 `ConfidentialTransfer` events over 80,040 blocks; 202 transactions checked, 35 called cUSDT directly (18 `confidentialTransfer`, 17 `confidentialTransferAndCall`). Logs were read from a second public RPC (rpc.flashbots.net) because the first only serves recent logs.
- Inco: factory address from the `@inco/ctoken` 0.2.0 SDK (network `base`); the USDC and WETH wrappers come from `factory.getWrapper`. 25 `ConfidentialTransfer` events over 800,040 blocks (about 18 days), 12 direct `confidentialTransfer` transactions for gas. Every one of the 12 transfers also sent 0.000001 ETH as `value`, a fee the ABI requires. The USDC wrapper is small (81.85 cUSDC public supply). I did not read the block list contents. Logs were read from base-rpc.publicnode.com.
- Sapphire: last 6,000 blocks (9.7 hours), 44 transactions. "Encrypted" means the calldata starts with the CBOR envelope prefix `0xa264626f6479`. Sapphire was quiet; do not read this as typical load.
- Rayls Enygma Public: testnet pilot. The explorer lists 891 relayed transactions; the RPC returned receipts for 31 of them (blocks 29,130,406 to 29,391,918). Only those 31 were analysed. The per-transaction file is not published, to avoid profiling testnet users; the scripts recreate it.
- Gas medians come from small samples (n shown in the article). Gas prices differ between chains: compare size, not cost.
- Not tested: Rayls Private Network, Avalanche eERC (no official mainnet address found; its README lists a gas table (average 947,313 for a transfer) that I did not reproduce), Fhenix CoFHE (mainnet allowlisted at launch).
- No price, investment or ranking view is given. ERC-7984 is a draft standard.
