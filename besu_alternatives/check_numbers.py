"""Recomputes the measured claims in the article from results/. Usage: python check_numbers.py"""
import json
from pathlib import Path

R = Path(__file__).parent / "results"
load = lambda n: json.loads((R / n).read_text(encoding="utf-8"))
runs = [load("besu_test.json"), load("besu_test_repeat.json")]
bad = []


def check(name, ok):
    print("OK  " if ok else "FAIL", name)
    if not ok:
        bad.append(name)


for i, t in enumerate(runs, 1):
    f, a = t["fault_tolerance"], t["allowlist_only_on_node4"]
    check(f"run {i}: besu 26.11.3, 4 validators", t["client"].startswith("besu/v26.11.3") and t["validators"] == 4)
    check(f"run {i}: listed account mined", t["listed_account_tx"]["status"] == 1)
    check(f"run {i}: unlisted account refused", not t["unlisted_account_tx"]["accepted"] and "not authorized" in t["unlisted_account_tx"]["error"])
    check(f"run {i}: node 4 reads 250,000 and balances", t["read_from_node4"]["amount"] == 250000 and t["read_from_node4"]["balance_receiver"] == 250000)
    check(f"run {i}: loosened node 4 tx on node 1's ledger, node 1 refuses it directly",
          a["node1_has_it"] and a["status"] == 1 and "not authorized" in a["node1_direct_submit"])
    u = t["unlisted_node"]
    # run 1 starts node 5 empty (block 0); run 2 restarts it with run 1's data, so it must stay where run 1 left it
    at = 0 if i == 1 else runs[0]["unlisted_node"]["after_listing"]["height"]
    n = u["not_listed"]
    check(f"run {i}: unlisted node 0 peers, no new blocks (block {n['height']})", n["peers"] == 0 and n["height"] == at < n["network_height"])
    check(f"run {i}: same node syncs once listed", u["after_listing"]["synced"])
    check(f"run {i}: blocks per minute 30 / 18 / 0",
          (f["four_up_blocks_in_60s"], f["one_down_blocks_in_60s"], f["two_down_blocks_in_60s"]) == (30, 18, 0) and f["resumed"])
faults = [t["fault_tolerance"] for t in runs] + [load("besu_test_run1.json")["fault_tolerance"], load("fault_run2.json")]
check("4 runs of the fault test: 30 / 18 / 0 every time", all(
    (f["four_up_blocks_in_60s"], f["one_down_blocks_in_60s"], f["two_down_blocks_in_60s"]) == (30, 18, 0) for f in faults))
secs = sorted(f["seconds_to_first_block_after_restart"] for f in faults)
check(f"first block after restart 136 to 140 s (got {secs})", (secs[0], secs[-1]) == (136, 140))

besu = {c["name"]: c["ok"] for c in load("besu_local.json")["checks"] if not c["name"].startswith("USDr")}
for net in ("rayls_mainnet", "rayls_testnet"):
    r = {c["name"]: c["ok"] for c in load(net + ".json")["checks"]}
    same = sum(besu[n] == r[n] for n in besu)
    check(f"Besu (Prague) vs {net}: {same} of {len(besu)} same", same == len(besu) == 33)
check("removed privacy flag rejected", "Unknown option: '--privacy-enabled'" in (R / "removed_flags.txt").read_text())
print("all measured claims hold" if not bad else f"{len(bad)} FAILED")
raise SystemExit(bool(bad))
