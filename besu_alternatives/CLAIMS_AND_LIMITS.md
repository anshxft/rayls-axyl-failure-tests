# Claims, evidence and limits

## Measured here (13 December 2026, Besu 26.11.3, 4 QBFT validators on one PC)
| Claim | Evidence |
|---|---|
| Account not on the allowlist is refused | `results/besu_test.json`, `besu_test_repeat.json` |
| Another member's node shows sender, receiver, amount (250,000) and balances | same, `read_from_node4` |
| Account listed on node 4 only: refused by node 1 directly, mined via node 4, present in node 1's ledger | same, `allowlist_only_on_node4` |
| Unlisted node gets no peers and no new blocks, then syncs once listed | same, `unlisted_node` |
| 30 / 18 / 0 blocks per minute with 4 / 3 / 2 validators up; first block after restart 136 to 140 s | the four result files with `fault` data |
| Old privacy and on-chain permissioning flags are unknown options | `results/removed_flags.txt` |
| 33 of 33 EVM checks match between this Besu network (Prague rules) and Rayls mainnet and testnet | `results/besu_local.json`, `rayls_mainnet.json`, `rayls_testnet.json` |

## From documentation only (not run here)
- Besu: [25.6.0 release](https://github.com/besu-eth/besu/releases/tag/25.6.0), [why Tessera was removed](https://lfdecentralizedtrust.org/blog/sunsetting-tessera-and-simplifying-hyperledger-besu), [local permissioning](https://docs.besu-eth.org/private-networks/how-to/use-local-permissioning), [QBFT](https://docs.besu-eth.org/private-networks/how-to/configure/consensus/qbft)
- Paladin: [architecture](https://lfdt-paladin.github.io/paladin/head/architecture/overview/), [project page](https://www.lfdecentralizedtrust.org/projects/paladin), [releases](https://github.com/LFDT-Paladin/paladin/releases)
- ZKsync Prividium: [overview](https://docs.zksync.io/zk-stack/prividium/overview)
- Avalanche L1: [transaction allowlist](https://build.avax.network/docs/avalanche-l1s/precompiles/transaction-allowlist), [deployer allowlist](https://build.avax.network/docs/avalanche-l1s/precompiles/deployer-allowlist)
- Hyperledger Fabric: [private data](https://hyperledger-fabric.readthedocs.io/en/latest/private-data/private-data.html), [languages](https://hyperledger-fabric.readthedocs.io/en/latest/whatis.html), [v3.0 BFT](https://hyperledger-fabric.readthedocs.io/en/latest/whatsnew.html)
- R3 Corda: [repository](https://github.com/corda/corda)
- Canton: [protocol](https://www.canton.network/protocol)
- GoQuorum: [archived repository](https://github.com/Consensys-inc-archive/quorum)
- Rayls: [privacy](https://docs.rayls.com/docs/evm-privacy), [hub](https://docs.rayls.com/docs/private-network-hub), [Sovereign architecture](https://docs.rayls.com/docs/rayls-sovereign-architecture), [auditing](https://docs.rayls.com/docs/auditing)

## Not tested
Paladin, Prividium, Avalanche L1, Fabric, Corda, Canton, a Rayls Private Network or its hub. No dishonest validator, network split, load test or security audit. The Rayls EVM comparison covers the public chain only.
