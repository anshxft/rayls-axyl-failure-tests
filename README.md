# If Rayls validators fail mid-payment, does the payment settle, stall, or fork?

Independent test of Axyl, the Rayls Public Chain consensus client. Validators were crashed during live payments on a local network, and real payments were timed on the public testnet. Not affiliated with Rayls.

**Short answer on the tested setup:** it stalls rather than forks. With one of four validators down, payments kept settling. With two down, the chain stopped, then all pending payments settled after recovery. A returned transaction hash did not mean settled.

Read [CLAIMS_AND_LIMITS.md](CLAIMS_AND_LIMITS.md) before quoting any number.

## Check the results without running a network

```bash
python check_results.py   # recomputes every number from results/ and fails on a broken invariant
python test_tamper.py     # changes the data 11 ways and confirms the checker rejects each one
sha256sum -c SHA256SUMS.txt
```

Needs only Python 3.

## Reproduce

Requires Linux or WSL2, Rust, and [Foundry](https://getfoundry.sh) `cast`. The exact Axyl commit is in `AXYL_COMMIT.txt`. Create a throwaway key, never a real one, with `cast wallet new --json > lab/testkey.json`.

| Script | Test |
|---|---|
| `wsl_build.sh`, `lab_start.sh` | Build Axyl, start 4 validators |
| `harness.py A_control_run1 30 2` | A: no failure |
| `faults.py B 3` | B: crash one validator |
| `faults.py C 3` | C: crash the validator authoring our blocks |
| `faults.py DE 3` | D/E: crash two, lose quorum, recover |
| `conflict.py 24` | F: same-nonce payments sent to two validators |
| `repro.py` | Restart a validator after 10, 120 or 600 s |
| `testnet.py G_testnet_run1 50 2` | G: real testnet payments (needs faucet tokens) |
| `mainnet/verify_axyl.py` | Read-only mainnet measurements |
| `zombie.py Z1..Z5` | Week 2: validators frozen with SIGSTOP instead of crashed (see below) |
| `rewards_setup.py`, `rewards_test.py 3` | Week 3: staking rewards when a validator is down or frozen (see below) |
| `check_rewards.py`, `tamper_rewards.py` | Week 3: recompute every reward to the wei; reject 11 kinds of altered data |
| `rewards_show.py mainnet`, `mainnet_epoch_watch.py` | Week 3: read-only mainnet reward settings and a live epoch close |
| `demo.py` | The live demos shown in the video. Writes nothing to `results/` |
| `video/` | Scripts that recorded and assembled the video |

Scripts run from Windows and call into WSL. Paths may need adjusting elsewhere.

## Layout

`results/` raw data for every counted run · `mainnet/` read-only chain data · `figures/` charts built from `results/` · `docs_failures/` discarded runs and why

## Week 2: frozen validators

`zombie.py` freezes validators with `kill -STOP` and resumes them with `kill -CONT`. A frozen process keeps its sockets open, so clients and peers see a node that accepts connections and never answers.

| Test | Result |
|---|---|
| Z1: one frozen (3 runs) | 120/120 settled, longest pause 1.3 s |
| Z2: the validator authoring our blocks frozen (3 runs) | 120/120 settled, longest pause 2.3 s |
| Z3: two frozen, quorum lost (3 runs) | chain stopped 66 to 77 s, 120/120 settled after resume |
| Z4: payment sent straight to a frozen validator (5 runs) | 0/5 settled: client timeout after 5 s, no receipt within 120 s of resume, nonce unchanged |
| Z5: one frozen 10 minutes, main branch | never caught up: 748 blocks behind at first check, 3,184 behind 26 min later |
| Z5m: same, `mainnet-v1.4.2` (commit `b19896a`) | caught up within 30 s from a 146 block backlog |

Z1 to Z5 ran on the `main` branch build in `AXYL_COMMIT.txt`. Z5m and the week 2 video ran on `mainnet-v1.4.2`. Read the week 2 section of `CLAIMS_AND_LIMITS.md` before quoting any of these.

## Week 3: staking rewards

`rewards_setup.py` gives the local network mainnet's reward settings (18% target APY, a funded RLS accumulator; the local genesis ships with 0% and an empty one). `rewards_test.py` then stops validator 3 for part or all of a 120 s epoch and reads every validator's reward for every epoch back from the chain. The local network runs the HybridRewards fork from block 1.

| Test (3 runs each, local) | Validator 3's reward vs. its peers |
|---|---|
| Down half an epoch (kill -9, 57 s) | 51 to 69% |
| Frozen half an epoch (SIGSTOP, 57 s) | 65 to 68% |
| Down a whole epoch | 10 to 14% |
| Frozen a whole epoch | 0 to 13% |
| Down 75 s with a 5000 bps participation floor | 0% in 3 of 3 |

| Mainnet, read-only | Result |
|---|---|
| RewardDistributor reads performance weights? | No (implementation `0x3689..4beb`); same on testnet |
| Live close of epoch 206 (block 15,000,827) | all 8 validators credited exactly 2,465.75 RLS, including one that led 3 rounds |

The local network pays by weight because its genesis deploys a `RewardDistributor` artifact from July 2026; mainnet and testnet pay by stake. Read the week 3 section of `CLAIMS_AND_LIMITS.md` before quoting any of these.

## Week 4: Enygma Public, private but auditable payments

Read-only checks of Enygma Public, the shielded payments pilot on the Rayls Public Chain testnet (chain ID 7295799), plus four transactions from my own wallet (@alanxft) on 28 Nov 2026. Scripts and data are in `enygma/`.

| Check | Result |
|---|---|
| Public send vs shielded send to the same account (`show_e.py tx`) | public: both addresses and the amount in the tx; shielded: none of the three |
| Every successful tx to the Enygma relay, blocks 25,711,709 to 25,917,900 (`scan_relay.py`, `analyze_scan.py`) | 352 txs, all sent by one relayer address; 42 shielded payments, 0 with any of the 551 registered user addresses in input or token transfers |
| Auditor copies in the UserRegistry `0xa473…19e9` (`show_e.py registry`) | 552 of 552 accounts have one; each 1,088 bytes (ML-KEM-768 ciphertext size); auditor public key 1,184 bytes; 7 auditor accounts |
| Verified source of the shared vault, RLS vault and relay (`contracts_check.json`) | no freeze, pause or blacklist function; lock/unlock/nullify only for the DvP role; upgrades by `OwnerMultisig`, 2 confirmations |
| Edge linking: unshields whose amount matches exactly one earlier shield from another address | 1 of 105 |
| Six shielded USDr payments, @alantest2 to @alanxft (`bench_usdr.py`) | 6 of 6 succeeded; 0 with sender, recipient or amount in the tx; no USDr transfer event; proof 3.9 to 5.3 s; relayer to confirmed 2.3 to 2.5 s; gas 2.04M to 2.25M |
| Recipient side (wallet history of @alanxft) | "Received +X $USDr" with no sender; wallet breakdown: "Sender: No address is in it" |
| New account @alantest2 registered | its 1,088-byte auditor copy appeared in the registry right away (553 of 553) |
| Anonymity set (`analyze_privacy.py`, all vault events since deployment) | each of 44 shielded payments in the USDr/RLS vaults made with at least 204 notes in the vault, at least 152 unspent |
| Median gas by kind, 352 relayed txs | shielded payment 2.43M, unshield 2.71M, shield 1.43M, public send via relay 1.54M |

| My transactions | Hash |
|---|---|
| Shield 10 USDr | `0x3eda42ab6d328f43be7d7d864850026fde37da8a9899810e18df15f097eb1596` |
| Shielded send, 37 RLS to @ihor | `0xa94e201c9a050f6a0d25826113d1b568f5c27a9bbcee2c348e1eae7ec6fec13e` |
| Unshield 2 USDr | `0xae933e7b7bf0fcbfeb9433644a774638abbf5124ce970490813bff50712784b1` |
| Public send, 1.25 USDr to @ihor | `0x81b677f44d026d26205156c02ce4eb7e36ba225a48e92fc0ba7a0e24474070ab` |
| Shielded send, 2.4 USDr, @alantest2 to @alanxft | `0x6b92b077438d36a1a640f8e4016fab9cf5f6207807712da43cb496d2d5cf5aab` |
| Shielded sends, 0.11 to 0.15 USDr | see `enygma/bench_usdr.json` |

Rerun: `python scan_relay.py && python analyze_scan.py && python analyze_privacy.py && python bench_usdr.py` (needs `web3`), then `python show_e.py tx|scan|registry|contracts`. Read the week 4 section of `CLAIMS_AND_LIMITS.md` before quoting any of these.

## Week 6: Hyperledger Besu and its alternatives

Behaviour tests of a permissioned four-validator Besu 26.11.3 network (who can send, who can join, who can read, one loosened allowlist, stopped validators) and the same EVM probe on Besu, Rayls mainnet and Rayls testnet. Scripts, raw results, claims and limits are in `besu_alternatives/`; `python check_numbers.py` recomputes the measured claims. The other options named in the article were not run.

## Week 7: confidential transactions on EVM chains

Read-only checks of Zama's confidential USDT on Ethereum, Oasis Sapphire and Rayls Enygma Public (testnet): what an outsider can read, on-chain gas per transfer, and who can audit or stop it. Scripts, results, claims and limits are in `confidential_chains/`; `python check_numbers.py` checks the measured claims against the stored results. Avalanche eERC, Fhenix and the Rayls Private Network were not run.
