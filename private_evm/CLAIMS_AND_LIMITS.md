# Claims and limits

Each claim in the article, the evidence for it, and what it does not show. `verify_research.py` recomputes the numbers in rows 1 to 7 and 9 from the files named. Row 8 and the held-back counts can't be recomputed here, because their files contain the privately reported rows.

| # | Claim | Evidence | Does not show |
|---|---|---|---|
| 1 | On Rayls mainnet (block 15,898,760) and testnet (block 27,191,092), 31 of 33 EVM checks behaved the same as on Ethereum mainnet (block 26,570,109). | `probe/results/rayls_mainnet.json`, `rayls_testnet.json`, `eth_mainnet.json` | Behaviour at other blocks or client versions; Sovereign chains. |
| 2 | The 2 differences are P256VERIFY (0x100) and CLZ, both Osaka additions. | Same files, plus `anvil_osaka.json` | Whether or when Rayls plans to adopt Osaka. |
| 3 | On all 33 EVM checks, Rayls matched a local node on Prague rules. | `anvil_prague.json` (anvil 1.8.5) | That every Prague behaviour was tested: only the 33 listed checks were. |
| 4 | The Prague and Osaka references differ on exactly those 2 checks, so the probe can detect the upgrade. | `anvil_prague.json`, `anvil_osaka.json` | n/a |
| 5 | USDr answered as an ERC-20 at 0x...0400: 4 of 4 checks on each Rayls network. | `rayls_mainnet.json`, `rayls_testnet.json` | Any transfer of USDr; only reads were checked. |
| 6 | Real deployments on Rayls testnet: the probe (block 27,195,659) gave the same results as eth_call on the 33 checks it runs while deploying (29 EVM + 4 USDr); a 24,576-byte contract deployed (block 27,195,664); a 24,577-byte one failed with status 0 (block 27,195,669). | `probe/results/testnet_deploys.json`, transaction hashes inside it | Mainnet deployments: mainnet was only read. |
| 7 | 18 of 19 JSON-RPC methods answered on Rayls mainnet (block 15,897,880) and testnet (block 27,189,038); eth_getProof refused the pinned block. | `probe/results/rpc_rayls_*.json` | eth_getProof with the `latest` tag, which I did not try. |
| 8 | A second run with a funded sender gave the same results on all 40 checks, on both Rayls networks. | Stated in the article; the first-run files are not published, because they also contain the held rows (see below). | n/a |
| 9 | Rayls' contract test suite at commit ed88638 passed 1,168 of 1,168 tests in 101 suites (forge 1.8.5), including the per-area and named-suite counts in the article. | `research/forge_test.log`, `figs/tests.json` | That the contracts are free of bugs. Tests are not an audit. |

## Held back

3 of 40 probe checks and 4 of 23 RPC calls relate to one compatibility observation being reported privately to the Rayls moderators. They are removed from the code and data here until the team replies.

## Not tested

- Rayls Sovereign chains and live Private Networks, which run inside institutions.
- Static analysis: Slither did not complete on these contracts with my toolchain.
- Performance, privacy of the Private Network, and anything on mainnet beyond read-only calls.
