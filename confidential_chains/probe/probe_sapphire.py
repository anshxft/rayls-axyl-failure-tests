"""Read-only probe of Oasis Sapphire mainnet (confidential EVM, chain id 23294).
Asks the same questions as the other probes: what does a member of the public see about a
transaction, what does it cost, and is the calldata readable?
Reads the last BLOCKS blocks through the public RPC in batches. Output: results/sapphire.json
Usage: python probe_sapphire.py
"""
import json, statistics, time, urllib.request

RPC = "https://sapphire.oasis.io"
BLOCKS = 6000
BATCH = 50
ENVELOPE_PREFIX = "0xa264626f6479"  # CBOR map with the key "body": the encrypted-call envelope


def rpc_batch(calls, tries=4):
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p} for i, (m, p) in enumerate(calls)]).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"content-type": "application/json", "User-Agent": "w7-probe/1.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                res = json.load(r)
            return [x.get("result") for x in sorted(res, key=lambda x: x["id"])]
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def main():
    head = int(rpc_batch([("eth_blockNumber", [])])[0], 16)
    out = {"chain": "Oasis Sapphire mainnet", "rpc": RPC, "head_block": head,
           "taken_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
           "chain_id": int(rpc_batch([("eth_chainId", [])])[0], 16)}
    txs = []
    for lo in range(head - BLOCKS + 1, head + 1, BATCH):
        nums = list(range(lo, min(lo + BATCH, head + 1)))
        for blk in rpc_batch([("eth_getBlockByNumber", [hex(n), True]) for n in nums]):
            if blk:
                txs += [{"hash": t["hash"], "to": t["to"], "from": t["from"], "input": t["input"], "value": int(t["value"], 16),
                         "gas": int(t["gas"], 16)} for t in blk["transactions"]]
        time.sleep(0.5)
    first = rpc_batch([("eth_getBlockByNumber", [hex(head - BLOCKS + 1), False]), ("eth_getBlockByNumber", [hex(head), False])])
    out["window_hours"] = round((int(first[1]["timestamp"], 16) - int(first[0]["timestamp"], 16)) / 3600, 1)
    out["blocks_read"] = BLOCKS
    out["txs"] = len(txs)
    calls = [t for t in txs if len(t["input"]) > 2]
    env = [t for t in calls if t["input"].startswith(ENVELOPE_PREFIX)]
    plain = [t for t in calls if not t["input"].startswith(ENVELOPE_PREFIX)]
    out["txs_with_calldata"] = len(calls)
    out["txs_with_encrypted_envelope"] = len(env)
    out["txs_with_plain_calldata"] = len(plain)
    out["envelope_share_of_calls"] = round(len(env) / len(calls), 4) if calls else None
    out["plain_selectors_top"] = sorted({t["input"][:10] for t in plain})[:10]
    out["distinct_senders"] = len({t["from"] for t in txs})
    out["distinct_receivers"] = len({t["to"] for t in txs if t["to"]})
    out["envelope_median_bytes"] = int(statistics.median((len(t["input"]) - 2) // 2 for t in env)) if env else None
    out["value_nonzero_txs"] = sum(1 for t in txs if t["value"] > 0)
    # receipts for a bounded sample of envelope txs: gas used, whether the contract emitted public logs
    sample = env[:150]
    recs = []
    for i in range(0, len(sample), BATCH):
        recs += rpc_batch([("eth_getTransactionReceipt", [t["hash"]]) for t in sample[i:i + BATCH]])
        time.sleep(0.5)
    recs = [r for r in recs if r]
    gas = [int(r["gasUsed"], 16) for r in recs]
    out["envelope_receipts_checked"] = len(recs)
    out["envelope_gas_median"] = int(statistics.median(gas)) if gas else None
    out["envelope_gas_min"] = min(gas) if gas else None
    out["envelope_gas_max"] = max(gas) if gas else None
    out["envelope_txs_emitting_logs"] = sum(1 for r in recs if r["logs"])
    out["envelope_txs_status_ok"] = sum(1 for r in recs if int(r["status"], 16) == 1)
    # is the sender and receiver in an envelope tx plain text? (yes if the RPC returns addresses)
    out["envelope_from_to_present"] = all(t["from"] and t["to"] for t in env[:50])
    json.dump(out, open("results/sapphire.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
