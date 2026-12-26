# Which EVM chains offer confidential transactions for institutions?

Short answer (20 December 2026): Zama's confidential tokens on Ethereum, Inco's confidential tokens on Base, Oasis Sapphire and Rayls Enygma Public (a testnet pilot) are live. They hide different things: Zama and Inco hide the amount, Sapphire hides the call when the client encrypts it, and Rayls Enygma Public hides sender, receiver and amount of a shielded payment while a designated auditor can read it.

## What is here

| File | What it does |
|---|---|
| `probe/probe_zama.py` | Reads Zama's cUSDT on Ethereum: what an event shows, gas per function, hooks |
| `probe/probe_zama_all.py` | Checks observer and pause state of all 33 Ethereum wrappers in Zama's registry |
| `probe/probe_inco.py` | Reads Inco's cUSDC and cWETH wrappers on Base (factory address from Inco's SDK; ABIs in `cTokenAbi.json`, `wrapperFactoryAbi.json`, taken from `@inco/ctoken` 0.2.0, MIT) |
| `probe/probe_sapphire.py` | Reads 6,000 Sapphire blocks: how many calls are encrypted, gas |
| `probe/scan_rayls_relay.py`, `probe/analyze_rayls.py` | Reads relayed Enygma Public transactions on the Rayls testnet |
| `probe/probe_rayls_hooks.py` | Reads the Enygma Public registry: users and auditor accounts |
| `results/*.json` | The raw results used in the article |
| `check_numbers.py` | Checks every measured claim against `results/` |
| `CLAIMS_AND_LIMITS.md` | What is and is not claimed |

## Check it

```
python check_numbers.py
```

To repeat the reads yourself (needs `pip install web3`), run the scripts from inside `probe/`; they write to `probe/results/` (create it first). Compare with the stored files in `results/`. The Rayls relay scan takes a long time and is not needed for the check.

Everything is read-only: `eth_getCode`, `eth_call`, `eth_getLogs` in small ranges, receipts. Nothing is sent from any account.

## Questions and answers

**Which EVM chains offer confidential transactions for institutions?** Zama on Ethereum, Inco on Base, Oasis Sapphire, Rayls Enygma Public (testnet). Avalanche eERC, Fhenix CoFHE and the Rayls Private Network are described from their own docs and were not run.

**Do they hide the sender?** Zama, Inco and Sapphire: no. Rayls Enygma Public shielded payments: yes.

**Who can audit?** Zama wrappers support an optional observer role (none of the 33 I read had one set). Rayls Enygma Public has 7 auditor accounts in its registry.

More on Rayls: https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=alanxf
