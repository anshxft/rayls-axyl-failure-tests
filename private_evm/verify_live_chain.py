"""Read-only live check: asks the public RPCs again for every block and transaction the saved results name.
A saved JSON file proves nothing by itself; this confirms the block hashes, receipts and deployed code
exist on the real chains. About 20 RPC reads in total, nothing is sent. Standard library only.
Usage: python verify_live_chain.py [folder]"""
import json
import sys
import urllib.request
from pathlib import Path


def rpc(url, method, params):
    req = urllib.request.Request(url, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                 {"Content-Type": "application/json", "User-Agent": "verify-live-chain"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["result"]


def norm(h):
    return h.lower() if h.startswith("0x") else "0x" + h.lower()


def main(root):
    R, bad = Path(root) / "probe/results", []
    for name in ("rayls_mainnet", "rayls_testnet", "eth_mainnet", "rpc_rayls_mainnet", "rpc_rayls_testnet", "rpc_eth_mainnet"):
        j = json.loads((R / f"{name}.json").read_text())
        live = rpc(j["rpc"], "eth_getBlockByNumber", [hex(j["block"]), False])
        ok = live and norm(live["hash"]) == norm(j["block_hash"])
        print(f"{'OK ' if ok else 'BAD'} {name}: block {j['block']} hash {norm(j['block_hash'])[:18]}...")
        ok or bad.append(name)
    d = json.loads((R / "testnet_deploys.json").read_text())
    for t in d["trials"]:
        r = rpc(d["rpc"], "eth_getTransactionReceipt", [t["tx"]])
        ok = r and int(r["status"], 16) == t["status"] and int(r["blockNumber"], 16) == t["block"] \
            and norm(r["blockHash"]) == norm(t["block_hash"])
        if ok and t["contract"]:
            ok = (len(rpc(d["rpc"], "eth_getCode", [t["contract"], "latest"])) - 2) // 2 == t["code_size"]
        print(f"{'OK ' if ok else 'BAD'} {t['name']}: status {t['status']} block {t['block']} code {t['code_size']}")
        ok or bad.append(t["name"])
    print("live chain matches the saved results" if not bad else f"{len(bad)} mismatch(es): {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent))
