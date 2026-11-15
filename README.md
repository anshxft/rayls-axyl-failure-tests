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
