"""[week 7 copy, reads results/rayls_relay_txs.json] Classify every relayed Enygma Public testnet transaction (relay_txs.json, from scan_relay.py)
and check what each kind exposes to the public. Writes scan_summary.json.

Checks for every shielded payment (nullifier + new commitments, no user-facing token transfer):
  - the tx was sent by a relayer address, not by a user
  - no registered user's address (all 552 from the UserRegistry) appears in its raw input
  - no token transfer touches a registered user's address
Usage: python analyze_scan.py
"""
import json
from collections import Counter

from web3 import Web3

RPC = "https://testnet-rpc.rayls.com"
REGISTRY = "0xa473291ffb33e2276f364fae169f03c4406719e9"
VAULTS = {"0x9c5ad5e5ea5b5910e7fd1e1cc7b70ce0e4bf06c2", "0x97b5d78dbe06d8c8c843f87b5aa2d8587b890795",
          "0x1edb224cf8637f92efadaf47ef9e70c044d75584",
          "0xc4fb8dd9b7dfcdb77087557898deee94a715c349"}  # USDr goes user -> 0xc4fb -> shared vault on shield
NFT_CONTRACTS = {"0xe2ea4c1260fac5e27108b7550db7c82ecc30e1dc", "0xd55f0c8fa36787607bf6a1adf865f4a9a66068d4", "0x0f42ae1d9ccf7f46e3f0ab6bc501a7252146642e",
                 "0xc512afb1eb8a9547508ad232bb2042ad779dc27d"}  # test NFT collections
FEE_RECEIVER = "0x71af09966cbed4434cca97c40fa38b8083548b95"
USDR, RLS = "0x0000000000000000000000000000000000000400", "0x07e17e17e17e17e17e17e17e17e17e17e17e17ea"


def users_from_registry():
    w = Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 90}))
    abi = json.load(open("registry_abi.json"))
    reg = w.eth.contract(address=Web3.to_checksum_address(REGISTRY), abi=abi)
    return {u.lower() for u in reg.functions.getAllUsers().call()}


SWAP_DVP_EVENTS = {"CoinLocked", "CoinUnlocked"}
SWAP_CONTRACTS = {"0x6980b68ba0e43636deca7335360a8c2915acdd40", "0x2b9212d4ed97cc39476cf5b8b952b2dc3f4f78a3"}


def kind(r, users, contracts):
    """users = registered people (not relayer, fee receiver or contracts)."""
    names = Counter(n for _, n in r["events"])
    emitters = {a.lower() for a, _ in r["events"]}
    ut = [t for t in r["transfers"] if t["from"].lower() in users or t["to"].lower() in users]
    if REGISTRY in emitters:
        return "register"
    if r["raw_nft"]:
        return "NFT shield or unshield"
    if emitters & SWAP_CONTRACTS or names.keys() & SWAP_DVP_EVENTS:
        return "swap or DvP"
    hop = {t["from"].lower() for t in r["transfers"] if t["to"].lower() in VAULTS}  # one-time deposit addresses
    if any(t["from"].lower() in users and (t["to"].lower() in contracts or t["to"].lower() in hop) for t in ut):
        return "shield"
    if any(t["to"].lower() in users and t["from"].lower() in contracts for t in ut):
        return "unshield"
    if any(t["from"].lower() in users and t["to"].lower() in users for t in ut):
        return "public send"
    if names["Nullifier"] and names["Commitment"] and not ut:
        return "shielded payment"
    if not r["transfers"]:
        return "admin (config)"
    return "other"


def main():
    rows = [r for r in json.load(open("results/rayls_relay_txs.json")) if r["status"] == 1]
    registered = users_from_registry()
    relayers_set = {r["from"].lower() for r in rows}
    addrs = {a for r in rows for t in r["transfers"] for a in (t["from"].lower(), t["to"].lower())}
    w = Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 90}))
    contracts = {a for a in addrs if len(w.eth.get_code(Web3.to_checksum_address(a))) > 0}
    contracts |= VAULTS
    system = relayers_set | contracts | {FEE_RECEIVER}
    users = registered - system
    user_hex = [u[2:] for u in users]
    kinds = Counter()
    gas_by_kind = {}
    relayers = Counter(r["from"].lower() for r in rows)
    shielded = []
    edges = []  # (kind, user, token, amount) at shield / unshield
    for r in rows:
        r["raw_nft"] = any(n in ("0xc3d58168", "0x4a39dc06", "TransferSingle", "TransferBatch") or a.lower() in NFT_CONTRACTS
                           for a, n in r["events"])
        k = kind(r, users, contracts)
        r["kind"] = k
        r["gas_used"] = int(w.eth.get_transaction_receipt(r["hash"])["gasUsed"])
        gas_by_kind.setdefault(k, []).append(r["gas_used"])
        kinds[k] += 1
        if k == "shielded payment":
            inp = r["input"].lower()
            shielded.append({
                "hash": r["hash"],
                "sent_by_user": r["from"].lower() in users,
                "user_address_in_input": sum(1 for u in user_hex if u in inp),
                "user_in_transfers": sum(1 for t in r["transfers"] if t["from"].lower() in users or t["to"].lower() in users),
            })
        if k in ("shield", "unshield"):
            for t in r["transfers"]:
                f, to = t["from"].lower(), t["to"].lower()
                hop = {x["from"].lower() for x in r["transfers"] if x["to"].lower() in VAULTS}
                u = f if (f in users and (to in VAULTS or to in hop)) else to if (to in users and f in VAULTS) else None
                if u and t["token"].lower() in (USDR, RLS):
                    edges.append((k, u, t["token"].lower(), int(t["value"])))
    sh = [(u, tok, v) for k, u, tok, v in edges if k == "shield"]
    un = [(u, tok, v) for k, u, tok, v in edges if k == "unshield"]
    shield_amounts = Counter((tok, v) for _, tok, v in sh)
    exact = sum(1 for _, tok, v in un if (tok, v) in shield_amounts)
    same_user = sum(1 for u, tok, v in un if (u, tok, v) in set(sh))
    summary = {
        "relayed_txs_ok": len(rows),
        "blocks": [min(r["block"] for r in rows), max(r["block"] for r in rows)],
        "kinds": dict(kinds),
        "distinct_tx_senders": len(relayers),
        "tx_senders_that_are_registered_users": sum(1 for a in relayers if a in users),
        "registered_accounts": len(registered),
        "registered_accounts_excluding_relayer_and_fee_receiver": len(users),
        "system_addresses": sorted(system),
        "taken_at_utc": __import__("time").strftime("%Y-%m-%d %H:%M", __import__("time").gmtime()),
        "gas_by_kind": {k: {"n": len(v), "median": int(sorted(v)[len(v) // 2]), "min": min(v), "max": max(v)} for k, v in gas_by_kind.items()},
        "shielded_payments": len(shielded),
        "shielded_sent_by_user": sum(s["sent_by_user"] for s in shielded),
        "shielded_with_user_address_in_input": sum(1 for s in shielded if s["user_address_in_input"]),
        "shielded_with_user_in_transfers": sum(1 for s in shielded if s["user_in_transfers"]),
        "shield_events_public": len(sh),
        "unshield_events_public": len(un),
        "unshields_matching_some_shield_amount": exact,
        "unshields_matching_same_users_shield_amount": same_user,
    }
    json.dump(summary, open("results/rayls_summary.json", "w"), indent=1)
    json.dump(rows, open("results/rayls_relay_classified.json", "w"))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
