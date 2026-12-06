# Private EVM blockchains: Rayls EVM probe and test data

Scripts and raw results behind my article "What is a private EVM blockchain, and who offers one?" (Rayls community quest, week 5).

Mainnet was only read. The probe runs with `eth_call` pinned to one block. The only transactions are three contract deployments on Rayls testnet, listed with their hashes in `probe/results/testnet_deploys.json`.

## Check it yourself

```bash
python verify_research.py --sums   # checksums + the article's numbers, recomputed from the raw files
python test_verifier.py            # the verifier must reject 8 deliberately altered copies of the data
python verify_live_chain.py        # read-only: saved blocks, receipts and deployed code still match the live chains
python rerun_compare.py probe/results/rayls_mainnet.json probe/results/rerun_rayls_mainnet.json   # same pass/fail on a newer block
```

All three use only the Python standard library. `CLAIMS_AND_LIMITS.md` lists each claim, its evidence and what it does not show.

## What is in here

| Path | What it is |
|---|---|
| `verify_research.py`, `test_verifier.py`, `verify_live_chain.py` | The three checks above. |
| `rerun_compare.py` | Compares a rerun on a newer block with the saved run (`probe/results/rerun_*.json`). |
| `CLAIMS_AND_LIMITS.md` | Claim-by-claim evidence and limits. |
| `SHA256SUMS.txt` | SHA-256 of every file here. |
| `probe/deploy_trials.py` | The three real deployments on Rayls testnet (refuses any other chain). |
| `probe/gen_probe.py` | Writes `src/Probe.sol` and `src/SizeProbe.sol`. The Probe constructor runs every EVM check and returns the results. |
| `probe/run_probe.py` | Runs the probe on one chain and saves `results/<label>.json`, with chain ID, block number, block hash, client version and UTC time. |
| `probe/make_table.py` | Compares each chain with two local reference EVMs (anvil on Prague, anvil on Osaka) and writes `results/published/`. |
| `probe/rpc_check.py` | Calls standard JSON-RPC methods once each and records whether each answers. |
| `probe/results/` | Raw JSON for Rayls mainnet, Rayls testnet, Ethereum mainnet and the two anvil references, plus the RPC runs. |
| `figs/` | The article's figures (PNG) and the data in them: `group_rows.py` builds `groups.json` from the probe results; `tests.json` is the summary of the forge log. |
| `research/forge_test.log` | Full output of `forge test` on rayls-sovereign-contracts at commit ed88638. |
| `research/forge_test_fresh_clone.log` | The same `forge test` run again from a fresh clone and clean install, same commit. |
| `research/providers.md` | Provider facts with source links. |

## Reproduce

```bash
pip install web3 eth-abi eth-keys requests
cd probe
python gen_probe.py && forge build
anvil --hardfork prague --port 8546 &
anvil --hardfork osaka --port 8547 &
python run_probe.py anvil_prague http://127.0.0.1:8546
python run_probe.py anvil_osaka http://127.0.0.1:8547
python run_probe.py rayls_mainnet https://mainnet-rpc.rayls.com
python run_probe.py rayls_testnet https://testnet-rpc.rayls.com
python run_probe.py eth_mainnet https://ethereum-rpc.publicnode.com
python make_table.py
python rpc_check.py rayls_mainnet https://mainnet-rpc.rayls.com
```

By default `run_probe.py` uses a recently active address from the chain as the `eth_call` sender. Pass a third argument to choose your own.

A rerun reads a newer block, so block numbers and hashes will differ from mine. Check names and pass/fail results should match unless a chain has upgraded since.

## Scope and limits

- Each result holds only for the block, client version and time recorded in its JSON file.
- I ran 40 probe checks and 23 RPC calls. 3 checks and 4 calls relate to one compatibility observation I am reporting privately to the Rayls moderators, as the quest rules ask. They are left out of this repo's code and data until the team replies. The published JSON came from the full probe with those rows removed.
- Rayls Sovereign chains are private. I could not test one, so nothing here describes Sovereign behaviour.
- The contract tests are Rayls' own suite, run on my machine. Passing tests show the contracts do what their tests expect. They are not an audit.

Tools: forge 1.8.5, anvil 1.8.5, Python 3.12, web3.py.
