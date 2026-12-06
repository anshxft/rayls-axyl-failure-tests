"""Read-only JSON-RPC conformance check: calls standard Ethereum methods once each and records
whether each answers.
Usage: python rpc_check.py <label> <rpc_url>   -> results/rpc_<label>.json"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ADDR = "0x7E5F4552091A69125d5DfCb7b8C2659029395Bdf"


def rpc(url, method, params):
    r = requests.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=40)
    return r.json()


def main(label, url):
    head = rpc(url, "eth_getBlockByNumber", ["latest", False])["result"]
    n = head["number"]
    methods = [
        ("web3_clientVersion", []), ("net_version", []), ("eth_chainId", []), ("eth_syncing", []),
        ("eth_gasPrice", []), ("eth_maxPriorityFeePerGas", []), ("eth_blobBaseFee", []),
        ("eth_feeHistory", ["0x4", n, [25, 75]]), ("eth_getBalance", [ADDR, n]),
        ("eth_getTransactionCount", [ADDR, n]),
        ("eth_getBlockReceipts", [n]), ("eth_getLogs", [{"fromBlock": n, "toBlock": n}]),
        ("eth_estimateGas", [{"from": ADDR, "to": ADDR, "value": "0x0"}, n]),
        ("eth_createAccessList", [{"from": ADDR, "to": ADDR}, n]), ("eth_getProof", [ADDR, [], n]),
        ("eth_simulateV1", [{"blockStateCalls": [{"calls": [{"from": ADDR, "to": ADDR}]}]}, n]),
        ("eth_getUncleCountByBlockNumber", [n]), ("net_listening", []), ("net_peerCount", []),
    ]
    out = {"label": label, "rpc": url, "block": int(n, 16), "block_hash": head["hash"],
           "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "header_fields": sorted(head.keys()), "methods": []}
    for m, p in methods:
        try:
            j = rpc(url, m, p)
            ok = "result" in j
            res = json.dumps(j.get("result"))[:120] if ok else json.dumps(j.get("error"))[:160]
        except Exception as e:
            ok, res = False, f"exception: {e}"[:160]
        out["methods"].append({"method": m, "params": json.dumps(p)[:80], "ok": ok, "result": res})
        print(f"  {'OK ' if ok else 'ERR'} {m:<32} {res[:90]}")
    Path("results").mkdir(exist_ok=True)
    Path(f"results/rpc_{label}.json").write_text(json.dumps(out, indent=1))
    print(label, "block", out["block"])


if __name__ == "__main__":
    main(*sys.argv[1:])
