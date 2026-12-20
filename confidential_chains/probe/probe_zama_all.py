"""Read-only: for every confidential wrapper that Zama lists for Ethereum mainnet in its protocol-registry repo,
read name, observer count, pause flag and public wrapped supply. Shows whether the compliance hooks are used.
Input: zama_registry_mainnet.md (copy of zama-ai/protocol-registry mainnet.md).  Output: results/zama_all.json
"""
import json, re, time, urllib.request
from eth_utils import keccak

RPC = "https://ethereum-rpc.publicnode.com"


def call(to, sig):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call", "params": [{"to": to, "data": "0x" + keccak(text=sig).hex()[:8]}, "latest"]}).encode()
    for i in range(4):
        try:
            req = urllib.request.Request(RPC, body, {"content-type": "application/json", "User-Agent": "w7-probe/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                out = json.load(r)
            return out.get("result")
        except Exception:
            time.sleep(3 * (i + 1))
    return None


def text(h):
    b = bytes.fromhex(h[2:]); n = int.from_bytes(b[32:64], "big")
    return b[64:64 + n].decode()


def main():
    md = open("zama_registry_mainnet.md", encoding="utf-8").read()
    eth = md[md.index("## Ethereum (`ethereum`)"):]
    eth = eth[:eth.find("\n## ", 5)] if "\n## " in eth[5:] else eth
    rows = re.findall(r"\| `(CONFIDENTIAL_[A-Z0-9_]+)` \| `confidential_wrapper` \| \[`(0x[0-9a-fA-F]{40})`\]", eth)
    out = []
    for name, addr in rows:
        o = call(addr, "observerCount()"); p = call(addr, "paused()"); s = call(addr, "symbol()"); d = call(addr, "decimals()"); t = call(addr, "inferredTotalSupply()")
        out.append({"registry_name": name, "address": addr, "symbol": text(s) if s else None,
                    "observers": int(o, 16) if o else None, "paused": (int(p, 16) == 1) if p else None,
                    "decimals": int(d, 16) if d else None, "public_wrapped_supply_raw": int(t, 16) if t else None})
        time.sleep(0.3)
    res = {"source": "zama-ai/protocol-registry mainnet.md (Ethereum, CONFIDENTIAL_* wrappers)", "taken_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
           "wrappers": len(out), "with_observer": sum(1 for x in out if x["observers"]), "paused": sum(1 for x in out if x["paused"]),
           "unreadable": sum(1 for x in out if x["observers"] is None), "rows": out}
    json.dump(res, open("results/zama_all.json", "w"), indent=1)
    print({k: v for k, v in res.items() if k != "rows"})


if __name__ == "__main__":
    main()
