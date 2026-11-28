"""Privacy and cost metrics for Enygma Public on the Rayls testnet. Read-only (public RPC).

1. Anonymity set: for every shielded payment, how many notes (commitments) the vault already held,
   counted from ALL Commitment / Nullifier events of the vault contracts, not only relayed ones.
2. Gas used per kind of transaction (from receipts), for shielded vs public actions.
3. Amount + timing linking: for each unshield, earlier shields of the same token and exact amount,
   and how long before.
Inputs: relay_txs_classified.json (analyze_scan.py). Output: privacy_metrics.json
Usage: python analyze_privacy.py
"""
import json
import statistics as st
import time
from collections import defaultdict

from eth_utils import keccak
from web3 import Web3

RPC = "https://testnet-rpc.rayls.com"
VAULTS = {"0x9c5ad5e5ea5b5910e7fd1e1cc7b70ce0e4bf06c2": "SharedVault (USDr)",
          "0x97b5d78dbe06d8c8c843f87b5aa2d8587b890795": "Erc20CoinVault (RLS)",
          "0x1edb224cf8637f92efadaf47ef9e70c044d75584": "Erc20CoinVault (RLS, older)"}
COMMIT = "0x" + keccak(text="Commitment(uint256,uint256)").hex()
NULL = "0x" + keccak(text="Nullifier(uint256,uint256,uint256)").hex()
CHUNK = 99_000

w = Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 120}))


def logs(addr, topic, start, end):
    out = []
    for a in range(start, end + 1, CHUNK):
        for attempt in range(5):
            try:
                out += w.eth.get_logs({"address": Web3.to_checksum_address(addr), "topics": [topic],
                                       "fromBlock": a, "toBlock": min(a + CHUNK - 1, end)})
                break
            except Exception:
                time.sleep(3 * (attempt + 1))
        else:
            raise RuntimeError(f"get_logs failed {addr} {a}")
    return out


def main():
    rows = json.load(open("relay_txs_classified.json"))
    first = min(r["block"] for r in rows) - 50_000
    last = w.eth.block_number
    created = json.load(open("vault_creation_blocks.json"))  # count every note since each vault was deployed
    events = {}
    for v in VAULTS:
        c = sorted(l["blockNumber"] for l in logs(v, COMMIT, created[v], last))
        n = sorted(l["blockNumber"] for l in logs(v, NULL, created[v], last))
        events[v] = (c, n)
        print(VAULTS[v], "commitments", len(c), "nullifiers", len(n), flush=True)

    # 1. anonymity set per shielded payment: notes in the vault before it, and unspent before it
    anon = []
    for r in rows:
        if r["kind"] != "shielded payment":
            continue
        vs = {a.lower() for a, n in r["events"] if n in ("Nullifier", "Commitment")} & set(VAULTS)
        for v in vs:
            c, n = events[v]
            before_c = sum(1 for b in c if b < r["block"])
            before_n = sum(1 for b in n if b < r["block"])
            anon.append({"hash": r["hash"], "vault": VAULTS[v], "notes_before": before_c, "unspent_before": before_c - before_n})

    # 2. gas used per kind
    recs, hashes = {}, [r["hash"] for r in rows]
    for i in range(0, len(hashes), 40):
        with w.batch_requests() as b:
            for h in hashes[i:i + 40]:
                b.add(w.eth.get_transaction_receipt(h))
            for h, rc in zip(hashes[i:i + 40], b.execute()):
                recs[h] = rc["gasUsed"]
        print("receipts", len(recs), flush=True)
    gas = defaultdict(list)
    for r in rows:
        gas[r["kind"]].append(recs[r["hash"]])
    gas_stats = {k: {"n": len(v), "median": int(st.median(v)), "min": min(v), "max": max(v)} for k, v in gas.items()}

    # 3. amount + timing linking
    b0, b1 = w.eth.get_block(first + 50_000), w.eth.get_block(last)
    sec_per_block = (b1["timestamp"] - b0["timestamp"]) / (b1["number"] - b0["number"])
    reg = w.eth.contract(address=Web3.to_checksum_address("0xa473291ffb33e2276f364fae169f03c4406719e9"),
                         abi=json.load(open("registry_abi.json")))
    system = {"0xa5f0c684eb49866a9f62f901cd85f98a19da0ac8", "0x71af09966cbed4434cca97c40fa38b8083548b95"}
    users = {u.lower() for u in reg.functions.getAllUsers().call()} - system
    shields, links = [], []
    for r in sorted(rows, key=lambda x: x["block"]):
        hop = {t["from"].lower() for t in r["transfers"] if t["to"].lower() in VAULTS} - users  # one-time deposit addresses
        for t in r["transfers"]:
            f, to, val, tok = t["from"].lower(), t["to"].lower(), int(t["value"]), t["token"].lower()
            if r["kind"] == "shield" and f in users and (to in VAULTS or to in hop):
                shields.append((r["block"], f, tok, val))
            if r["kind"] == "unshield" and f in VAULTS and to in users:
                same = [s for s in shields if s[2] == tok and s[3] == val and s[0] < r["block"]]
                links.append({"unshield": r["hash"], "to": to, "token": tok, "amount": val / 1e18,
                              "matching_earlier_shields": len(same),
                              "same_address_shield": any(s[1] == to for s in same),
                              "minutes_since_latest_match": round((r["block"] - same[-1][0]) * sec_per_block / 60, 1) if same else None})
    out = {
        "blocks": [first, last], "seconds_per_block": round(sec_per_block, 3),
        "vault_totals": {VAULTS[v]: {"commitments": len(c), "nullifiers": len(n)} for v, (c, n) in events.items()},
        "anonymity_set": {"payments": len(anon), "notes_before_min": min(a["notes_before"] for a in anon),
                          "notes_before_median": int(st.median(a["notes_before"] for a in anon)),
                          "unspent_before_min": min(a["unspent_before"] for a in anon),
                          "unspent_before_median": int(st.median(a["unspent_before"] for a in anon))},
        "gas_by_kind": gas_stats,
        "linking": {"unshields": len(links),
                    "with_no_matching_shield": sum(1 for l in links if l["matching_earlier_shields"] == 0),
                    "with_exactly_one_matching_shield": sum(1 for l in links if l["matching_earlier_shields"] == 1),
                    "exactly_one_and_different_address": sum(1 for l in links if l["matching_earlier_shields"] == 1 and not l["same_address_shield"]),
                    "to_an_address_that_shielded_the_same_amount": sum(1 for l in links if l["same_address_shield"]),
                    "median_matching_shields": st.median(l["matching_earlier_shields"] for l in links)},
        "anon_rows": anon, "link_rows": links,
    }
    json.dump(out, open("privacy_metrics.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("anon_rows", "link_rows")}, indent=1))


if __name__ == "__main__":
    main()
