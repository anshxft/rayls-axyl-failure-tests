# Claims and limits

## What the data supports

Local network: Axyl v1.5.1 built from source, 4 validators on one laptop (WSL2), default local config, fresh genesis per fault trial.

- No failure: 90/90 payments settled, median 1.05 s.
- One validator crashed (including the one authoring our blocks): 240/240 settled across 6 runs. Longest chain pause 2.58 s.
- Two of four crashed, so quorum was lost: the chain stopped in all 3 runs until the validators returned (61.8 to 67.5 s, which is how long we kept them down).
- During that stop, nodes accepted all 45 payments without an error. All 45 settled after recovery, 8 to 69 s after submission.
- No block-hash, balance or nonce disagreement in any counted fault run.
- Same-nonce conflict: in 24/24 trials one payment won. No double spend. Both submissions returned a hash, the loser had no receipt on any node after 20 s, and the balance moved by exactly one payment plus its fee.
- Restart: 8/8 trials had the same block hash as the network at their common height, after 10, 120 or 600 s of downtime. In one 600 s trial the node was still catching up when checked (1,125 vs 1,599), so that trial confirms agreement only up to height 1,125.

Public Rayls Testnet: 150/150 payments settled, median 2.44 s from submit to receipt, 0 under 1 s. RPC round trip was about 0.40 s, so about 2.05 s after subtracting one round trip. New blocks appeared every 0.48 s (median).

Read-only comparison, Rayls Testnet and Arc Testnet polled at the same time from the same machine for 90 s (`results/head_compare_rayls_vs_arc.json`): new-head gap median 0.485 s and 0.544 s, RPC round trip median 0.389 s and 0.477 s. No payments were sent on Arc, so its submit-to-receipt time is unmeasured and the 2.44 s above has no Arc equivalent here.

Mainnet, read-only: finalized equalled latest in every sample. Average block time 1.235 s over complete epochs. See `mainnet/`.

## What it does not show

- Local timings are not mainnet timings. Four nodes on one machine have almost no network delay and share one CPU.
- We did not send payments on mainnet, so mainnet submit-to-receipt time is unmeasured.
- Testnet latency was measured from one location through one public RPC. Polling adds some delay. Subtracting one round trip is an approximation.
- A 60-second outage says nothing about outages of hours, or about pending transactions being evicted from a pool.
- Crashes only. No Byzantine behaviour, network partitions or disk corruption were tested.
- "No receipt after 20 s" is the observation window, not proof that a receipt could never appear.
- One restarted validator diverged from the network early in testing, in a run that also had the script failure listed below. It did not recur in the 8 restart trials and is unexplained. It was reported privately to the Rayls maintainers, so its details are not in this repo.
- Small samples: 3 runs per fault condition and 24 conflict trials. These are not reliability estimates.
- Block authorship on mainnet is sampled every 2,000th block. Why one validator authors so few blocks is inference, not confirmed.

## Mistakes and failed runs

Kept in `docs_failures/` and excluded from the numbers above.

1. A timer started before a health check in the harness, adding about 8 s to every payment. All latency data from those runs was discarded and Test A was rerun.
2. A restart script failed because `cargo` was not on PATH inside tmux, which left a validator down for much longer than planned.
3. The default local setup would not start: genesis used chain ID 487 while `.env.example` selects `devnet` (503). We set `RAYLS_NETWORK="local"`.
4. An early quorum formula in the mainnet script was wrong and was corrected to floor(2n/3)+1.

## Week 2: frozen validators

What the data supports:

- Frozen behaves like crashed for the chain: one frozen (Z1, Z2) kept payments settling, two frozen (Z3) stopped the chain until resume, as with a crash.
- A payment sent straight to a frozen validator was lost in 5 of 5 trials on `main` and in the recorded run on `mainnet-v1.4.2`. The client got a timeout, not an error. After resume there was no receipt on any node within 120 s (90 s in the video run) and the account nonce did not move.
- On `main`, a validator frozen for 10 minutes did not catch up. Its blocks matched the network up to its own height (0 mismatches in sampled blocks). This matches the open issue raylsnetwork/axyl#369 about slow catch-up.
- On `mainnet-v1.4.2`, a validator frozen for 10 minutes caught up within 30 s. That build produced blocks more slowly on this machine, so its backlog was 146 blocks, not about 750. Larger backlogs on the mainnet release were not tested.

What it does not show:

- One laptop. The catch-up result may depend on this machine; a validator syncing on dedicated hardware may behave differently.
- Single runs for Z5 and Z5m. Z4 on `mainnet-v1.4.2` is one recorded run.
- I did not test resending a lost payment. Resending the same signed bytes should be safe because the nonce is unchanged, but that is analysis, not a result here.
- Rayls mainnet moved from 1.4.2 to 1.4.3 during testing. The 1.4.3 diff is a reth dependency backport and a version bump.
- A restart-related issue found during Z5 was reported privately to the Rayls maintainers. Its details are not in this repo.

Mistakes and failed runs:

1. The first Z5 run stopped because the harness used a 3 s RPC timeout and the resumed validator answered slowly. Its catch-up was recorded afterwards by a separate monitor, starting about 11 minutes after the resume.
2. I built `mainnet-v1.4.2` without the `target-cpu=native` flag that `local-testnet.sh` uses, so it compiled a second time.
3. The first take of the week 2 video printed a fixed version string instead of running the command. It was re-recorded with the real `git log` and `cast client` output.

## Week 3: staking rewards

What the data supports:

- Rayls mainnet and testnet pay validator rewards by stake only. Their RewardDistributor implementations (mainnet 0x368999d837b9f59a5c0ddb47270cc3173c364beb, testnet 0x69f9d3d5a6908b7cbee5ea5bf70c1c08c3ac2f5f) do not contain the selector of `getEpochPerformanceWeights()` (0x01b0d022). This matches raylsnetwork/axyl issue #178.
- On mainnet, the registry still records pre-hybrid weights (stake x rounds led). In epoch 205, seven validators led 8,052 to 9,832 rounds and one (0xBA74..2930) led 5.
- Live mainnet epoch close, epoch 206 (rewards are paid in the close block, 15,000,827): every one of the 8 validators was credited exactly 2,465.753424 RLS (5M RLS x 18% / 365), including 0xBA74..2930, which led 3 rounds that epoch while the others led 7,823 to 9,831. The delegation pool received 131,561.30 RLS and the accumulator released 151,287.32 RLS, the sum of the two. See `results/mainnet_epoch_close.json`.
- The local test network (`mainnet-v1.4.2` and `main`) deploys RewardDistributor from `rayls-contracts/artifacts/RewardDistributor.json`, last changed 2026-07-03. That version calls `getEpochPerformanceWeights()` and pays `totalRewards * weight / totalWeight`. Measured payouts matched the weights to within 1,000 wei in all 36 epochs.
- With HybridRewards active (local default from block 1), 18% target APY and a funded accumulator, validator 3's reward as a share of its peers' mean: half-epoch crash 51-69%, half-epoch freeze 65-68%, whole-epoch crash 10-14%, whole-epoch freeze 0-13%, 75 s crash under a 5000 bps participation floor 0% in 3 of 3 runs.
- When a validator stays on the weight list, its lost share goes to the other validators. When the floor removes it from the list, its target is not pulled from the accumulator (runs 2 and 3, where balances were recorded).
- In run 2, after a 57 s freeze, validator 3 was absent from the weight list for the next two epochs, then recovered. 0 block hash mismatches. Cause unknown; node logs were not kept.

What it does not show:

- The local network pays by weight only. PR #179 (open) would blend weight into a stake-based target; its effect is not measured here.
- 120 s epochs on one laptop, 3 runs per condition. Mainnet epochs are 24 h.
- Delegation was not tested. The effect on delegators is analysis from the contract code.
- Mainnet and testnet were only read, never written to.

Mistakes and failed runs:

1. From the source alone I first concluded the weights are never used for payouts. The local measurement contradicted this and led to the July artifact.
2. The first two background runs hung: `rewards_probe.py` read the runner's argument (`3`) as the RPC URL, so every `cast` call failed and the wait loop never ended. Fixed; those runs produced no data.
3. Run 1 did not record accumulator and distributor balances. Added for runs 2 and 3.
4. My first mainnet watcher stopped during the day, and the restarted one first compared the wrong blocks: rewards are paid in the last block of the epoch, not the first block of the next. Re-read from the close block while the RPC still held the state.

## Week 4: Enygma Public (testnet pilot)

What it shows:

- In my shielded send (`0xa94e…c13e`), neither my address, nor the recipient's, nor the amount appears in the transaction input or in any token transfer. The tx is sent by the relayer; the only token transfer is the 11.4 RLS fee commission. In my public send (`0x81b6…70ab`) all three appear.
- Across all 352 successful transactions to the Enygma relay (blocks 25,711,709 to 25,917,900), every one was sent by the same relayer address, and none of the 42 shielded payments contains any of the 551 registered user addresses (the relayer and fee receiver excluded) in its input or token transfers.
- All 552 registered accounts have an audit ciphertext in the UserRegistry; each is 1,088 bytes, and the auditor public key is 1,184 bytes, which are the ML-KEM-768 ciphertext and public-key sizes. I can see that the copies exist; I cannot decrypt them.
- The verified source of SharedVault, the RLS Erc20CoinVault and EnygmaRelay contains no freeze, pause or blacklist function. `lockCoin`, `unlockCoin` and `nullifyCoin` require the DvP role and a note's nullifier. Upgrades require the owner role, held by `OwnerMultisig` (threshold 2).

- Six shielded USDr payments from a second account of mine (@alantest2) to @alanxft all succeeded. None contains either address or the amount in its input, and none emits a USDr transfer event; only RLS gas moves (vault to relay to relayer and fee receiver).
- The recipient's wallet history shows "Received +X $USDr" with no sender, while the sender's shows "to @alanxft". I could compare both because I control both accounts.
- Counting every Commitment and Nullifier event of the USDr and RLS vaults since deployment, each of the 44 shielded payments in those vaults was made when the vault held at least 204 notes, at least 152 unspent. The older RLS vault (0x1edb) is left out: its event counts are inconsistent (more nullifiers than commitments).
- Timings come from the wallet's status line, logged in the page: proof 3.9 to 5.3 s (5 payments), relayer hand-off to confirmed 2.3 to 2.5 s (3 payments). Passkey approval time is excluded.

What it does not show:

- That the auditor can actually decrypt every payment: only Rayls holds the auditor key on testnet. The auditor screen I describe is the wallet's public demo with sample data.
- Anything about mainnet: Enygma Public is a testnet pilot.
- Linkability in general. Shields and unshields are public by design; my amount-matching check is one simple heuristic (1 of 105 unshields matched exactly one earlier shield from another address). Timing and other analysis were not tried.
- Who the OwnerMultisig owners are, or how many there are: the contract exposes the threshold (2) but my calls to list owners failed.

Classification notes and mistakes:

1. My first classifier counted the relayer and the fee receiver as users, because both are registered accounts, and treated gas paid from shielded RLS as unshields. Fixed by excluding the relayer, fee receiver and contracts.
2. It then flagged 9 "shielded payments" with a user address in the input. All 9 were test NFT mints or shields relayed through the gas forwarder (ERC-1155 `TransferSingle` or an ERC-721 mint in the same tx), not payments. They are now classified as NFT transactions.
3. USDr shields go through a different one-time deposit address each time before reaching the shared vault; the classifier treats user -> address -> vault as a shield.
4. My first attempt at a 10-payment benchmark used an in-page queue that clicked Send while a passkey prompt was still open; it stalled the wallet. Only payments that reached "Done" are counted (6). The first two have no relayer-to-confirmed timing.
