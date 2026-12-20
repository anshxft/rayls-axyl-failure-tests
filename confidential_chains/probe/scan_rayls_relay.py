"""Read every transaction sent to the Enygma Public relay contract on the Rayls testnet
and record what a member of the public can see: sender of the tx, raw input,
token transfers and event names.

Read-only. Tx list from the public Blockscout API, receipts and inputs from the public RPC.
Output: relay_txs.json      Usage: python scan_relay.py
"""
import json
import time
import urllib.request

from eth_utils import keccak

API = "https://testnet-explorer.rayls.com/api/v2"
RPC = "https://testnet-rpc.rayls.com"
RELAY = "0x57029f958917C80Db8cce0ab02d380fE9778B6c3"
ABI_SOURCES = [  # verified contracts whose event names we decode
    "0x937471B6aCDaD0c77d6874D0546d6009e09CD3f0",  # SharedVault impl
    "0x97b5d78DBe06D8c8c843f87b5Aa2d8587b890795",  # Erc20CoinVault (RLS)
    RELAY,
]
TRANSFER = "0x" + keccak(text="Transfer(address,address,uint256)").hex()
OUT = "results/rayls_relay_txs.json"
BATCH = 40


def http_json(url, body=None, tries=5):
    for i in range(tries):
        try:
            data = json.dumps(body).encode() if body is not None else None
            req = urllib.request.Request(url, data, {"content-type": "application/json", "User-Agent": "enygma-scan/1.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def tx_list():
    items, params = [], ""
    while True:
        page = http_json(f"{API}/addresses/{RELAY}/transactions{params}")
        items += page.get("items", [])
        nxt = page.get("next_page_params")
        if not nxt:
            return items
        params = "?" + "&".join(f"{k}={v}" for k, v in nxt.items())


def event_topics():
    names = {TRANSFER: "Transfer"}
    for a in ABI_SOURCES:
        abi = http_json(f"{API}/smart-contracts/{a}").get("abi") or []
        for e in abi:
            if e.get("type") == "event":
                sig = f"{e['name']}({','.join(i['type'] for i in e['inputs'])})"
                names["0x" + keccak(text=sig).hex()] = e["name"]
    return names


def rpc_batch(method, hashes):
    body = [{"jsonrpc": "2.0", "id": i, "method": method, "params": [h]} for i, h in enumerate(hashes)]
    res = http_json(RPC, body)
    return [r.get("result") for r in sorted(res, key=lambda r: r["id"])]


def main():
    txs = tx_list()
    print("txs to relay:", len(txs), flush=True)
    names = event_topics()
    hashes = [t["hash"] for t in txs]
    try:
        rows = json.load(open(OUT))
    except (OSError, ValueError):
        rows = []
    done = {r["hash"] for r in rows}
    hashes = [h for h in hashes if h not in done]
    for i in range(0, len(hashes), BATCH):
        chunk = hashes[i:i + BATCH]
        recs = rpc_batch("eth_getTransactionReceipt", chunk)
        txd = rpc_batch("eth_getTransactionByHash", chunk)
        for h, rc, tx in zip(chunk, recs, txd):
            if rc is None or tx is None:  # receipt not available yet; skip, counted in the log
                print("skip (no receipt)", h, flush=True)
                continue
            transfers, events = [], []
            for lg in rc["logs"]:
                t0 = lg["topics"][0] if lg["topics"] else ""
                events.append([lg["address"], names.get(t0, t0[:10])])
                if t0 == TRANSFER and len(lg["topics"]) == 3:
                    transfers.append({"token": lg["address"], "from": "0x" + lg["topics"][1][-40:],
                                      "to": "0x" + lg["topics"][2][-40:], "value": str(int(lg["data"], 16))})
            rows.append({"hash": h, "block": int(rc["blockNumber"], 16), "status": int(rc["status"], 16),
                         "from": tx["from"], "input": tx["input"], "transfers": transfers, "events": events})
        with open(OUT, "w") as f:  # save every batch so a stop can resume
            json.dump(rows, f)
        print(len(rows), "done", flush=True)
    print("saved", OUT, len(rows))


if __name__ == "__main__":
    main()
