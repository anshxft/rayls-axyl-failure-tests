"""Checks every measured claim of the week 8 article against probe/results. Reads only stored files.
Usage: python check_numbers.py"""
import json
from pathlib import Path

R = Path(__file__).parent / "probe" / "results"
S = json.loads((R / "settle_calls.json").read_text(encoding="utf-8"))
DB = json.loads((R / "dvp_baseline.json").read_text(encoding="utf-8"))
D = DB["values"]
fails = []


def check(label, ok):
    print(("OK   " if ok else "FAIL ") + label)
    if not ok:
        fails.append(label)


check("dvp: all 6 local tests passed", sorted(DB["tests_passed"]) == sorted(["test_either_leg_fails_then_nothing_moves", "test_settle_and_what_an_outsider_reads", "test_private_keyword_does_not_hide_balance", "test_unsalted_hash_is_brute_forced", "test_salted_commitment_resists_the_same_search", "test_commit_reveal_leaks_amount_in_settlement_calldata"]))
check(f"dvp: one settlement used {D['gas_settle']:,} gas", D["gas_settle"] == 104159)
check("dvp: 2 of 3 logs are token transfers with the amount in clear text", (D["logs_with_plain_amount"], D["logs_total"]) == (2, 3))
check("dvp: seller bond balance 1,000,000 to 600,000, buyer deposit 5,000,000 to 4,590,000, readable before and after",
      (D["bankA_bond_before"], D["bankA_bond_after"], D["bankB_deposit_before"], D["bankB_deposit_after"]) == (1000000, 600000, 5000000, 4590000))
check("dvp: first logged amount is the 400,000 traded", D["first_logged_amount"] == 400000)
check("diy 1: a `private` balance of 1,234,567 was read straight from storage", D["private_keyword_value_read"] == 1234567)
check("diy 2: an unsalted hash of a 410,000 amount was reversed in 410,000 guesses", (D["hash_bruteforce_found"], D["hash_bruteforce_trials"]) == (410000, 410000))
check("diy 3a: with a salt the same kind of search found 0 matches in 1,000,000 guesses", (D["salted_search_trials"], D["salted_search_matches"]) == (1000000, 0))
check("diy 3b: commit-reveal settled, its event carried no amount, but the settlement call input decoded to 410,000", (D["reveal_settle_ok"], D["reveal_logs_total"], D["reveal_amount_decoded_from_calldata"]) == (1, 1, 410000))
check(f"zama: {S['txs_seen']} transactions over {S['log_blocks_scanned']:,} blocks, {S['direct_confidential_transfer_txs']} direct transfers",
      (S["txs_seen"], S["log_blocks_scanned"], S["direct_confidential_transfer_txs"]) == (287, 120060, 30))
check("zama: 28 transfer-and-call transactions, all receipts read, none with a plain ERC-20 transfer log",
      (S["confidential_transfer_and_call_txs"], S["call_txs_total"], S["call_txs_without_receipt"], S["call_txs_with_a_plain_erc20_transfer_log"]) == (28, 28, 0, 0))
check("zama: one call target, a contract named VaultBatcherConfidentialRouter, 28 of 28 succeeded",
      len(S["call_targets"]) == 1 and S["call_targets"][0]["sourcify_name"] == "VaultBatcherConfidentialRouter" and S["call_targets"][0]["status_ok"] == 28 and S["call_targets"][0]["is_contract"])
check("zama: median 6 confidential transfer events per call transaction", S["median_confidential_transfer_events_per_call_tx"] == 6)
print("all measured claims hold" if not fails else f"{len(fails)} check(s) failed")
raise SystemExit(1 if fails else 0)
