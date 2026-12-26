# How can two banks settle tokenized assets on-chain without revealing their balances to each other?

Short answer (25 December 2026): five approaches exist: Canton, Zama's ERC-7984 confidential tokens with swap contracts such as DFNS's, Rayls Enygma DvP, Chainlink with Kinexys and Ondo (instructions only cross between ledgers), and ZKsync Prividium. Rayls Enygma DvP swaps an Enygma token for an ERC-721 or fungible ERC-1155 token in one Hub transaction, keeps amounts hidden from other members, and lets the network operator read the terms. I measured three things myself: a plain on-chain DvP (everything public), three do-it-yourself ways to hide an amount (all three leaked), and a live read of Zama's cUSDT call transactions on Ethereum. The rest is from each project's documentation.

## What is here

| File | What it does |
|---|---|
| `foundry/src/PlainDvP.sol`, `foundry/test/PlainDvP.t.sol` | A plain atomic DvP with mock tokens, and two tests: what an outsider can read after a settlement, and that nothing moves when the cash leg fails |
| `foundry/src/PrivacyAttempts.sol`, `foundry/test/PrivacyAttempts.t.sol` | Three do-it-yourself ways to hide an amount (a `private` variable, an unsalted hash, a salted commit-reveal) and four tests that show how each one leaks |
| `probe/run_dvp_baseline.py` | Runs the Foundry tests and stores the numbers in `probe/results/dvp_baseline.json` |
| `probe/probe_settle_calls.py` | Reads Zama's cUSDT on Ethereum: transfer-and-call transactions, their targets and logs |
| `probe/results/*.json` | The raw results used in the article |
| `check_numbers.py` | Checks every measured claim against the stored results |
| `CLAIMS_AND_LIMITS.md` | What is and is not claimed |

## Check it

```
python check_numbers.py
```

To repeat the local test you need Foundry 1.8.5 and forge-std v1.9.7 in `foundry/lib/forge-std`, then `python probe/run_dvp_baseline.py`. To repeat the live read (needs `pip install web3`), run `python probe/probe_settle_calls.py`; it only reads, in small log ranges, and writes to `probe/results/`.

Nothing is sent from any account.

## Questions and answers

**How can two banks settle tokenized assets without revealing balances?** Keep each leg in a private ledger, confidential token or shielded coin, and settle both legs atomically. The five approaches above do this differently and let different parties read the terms.

**Where does Rayls fit?** Enygma DvP on a Rayls Private Network: one Hub transaction exchanges the two coins; amounts are hidden from other members; the counterparty and the network operator can read the terms. Payment against payment is not in the production release, per the docs.

**Why not just hide the amount myself?** I tried three simple ways on a local chain. A `private` variable was read straight from storage. An unsalted hash of the amount was reversed in 410,000 guesses. A salted commit-reveal resisted guessing, but the settlement call had to reveal the amount in its input. See `foundry/test/PrivacyAttempts.t.sol`.

**What did I not measure?** Rayls Enygma DvP (the Hub is permissioned, no public RPC), Canton, DFNS swap contracts, the Kinexys test and ZKsync Prividium.

More on Rayls: https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=alanxf
