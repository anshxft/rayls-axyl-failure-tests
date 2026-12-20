"""Read-only probe of Inco's confidential token (cToken) wrappers on Base mainnet.
The factory address comes from Inco's own SDK package (@inco/ctoken, network "base"); wrapper addresses come from
factory.getWrapper(token). Asks the same three questions as the Zama probe: what an outsider can read in a transfer,
what a transfer costs in gas, and which institution hooks exist. Only eth_getCode, eth_call, eth_getLogs, receipts.
Output: results/inco.json     Usage: python probe_inco.py
"""
import json, statistics, time, urllib.request
from eth_utils import keccak

RPC = "https://base-rpc.publicnode.com"
FACTORY = "0x6f9a0ECD77C3Dade8Dc14a507cAbABFD746575f8"
TOKENS = {"USDC": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", "WETH": "0x4200000000000000000000000000000000000006",
          "cbBTC": "0xcbB7C0000aB88B473b1f5aFd9ef808440eed33Bf"}
SPAN = 20000
MAX_WINDOWS = 40
WANT_EVENTS = 300


def rpc(method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"content-type": "application/json", "User-Agent": "w7-probe/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                out = json.load(r)
            if "error" in out:
                raise RuntimeError(out["error"])
            return out["result"]
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(4 * (i + 1))


def sel(sig):
    return "0x" + keccak(text=sig).hex()[:8]


def call(to, sig, args=""):
    return rpc("eth_call", [{"to": to, "data": sel(sig) + args}, "latest"])


def text(h):
    b = bytes.fromhex(h[2:])
    n = int.from_bytes(b[32:64], "big")
    return b[64:64 + n].decode()


def get_logs(addr, lo, hi, topic):
    try:
        return rpc("eth_getLogs", [{"address": addr, "fromBlock": hex(lo), "toBlock": hex(hi), "topics": [topic]}], tries=2)
    except Exception:
        if hi - lo < 500:
            raise
        mid = (lo + hi) // 2
        return get_logs(addr, lo, mid, topic) + get_logs(addr, mid + 1, hi, topic)


def abi_selectors():
    """selector -> signature for every function in Inco's own cToken ABI (cTokenAbi.json, from @inco/ctoken)."""
    def t(i):
        return "(" + ",".join(t(c) for c in i["components"]) + ")" if i["type"] == "tuple" else i["type"]
    return {sel(x["name"] + "(" + ",".join(t(i) for i in x["inputs"]) + ")"): x["name"] + "(" + ",".join(t(i) for i in x["inputs"]) + ")"
            for x in json.load(open("cTokenAbi.json")) if x["type"] == "function"}


def probe_wrapper(symbol, token, head):
    w = "0x" + call(FACTORY, "getWrapper(address)", "0" * 24 + token[2:].lower())[-40:]
    if int(w, 16) == 0:
        return {"underlying_symbol": symbol, "wrapper": None}
    o = {"underlying_symbol": symbol, "wrapper": w, "wrapper_code_bytes": (len(rpc("eth_getCode", [w, "latest"])) - 2) // 2}
    o["name"] = text(call(w, "name()")); o["symbol"] = text(call(w, "symbol()")); o["decimals"] = int(call(w, "decimals()"), 16)
    o["underlying"] = "0x" + call(w, "underlying()")[-40:]
    o["inferred_total_supply_public"] = int(call(w, "inferredTotalSupply()"), 16)
    o["wrapper_factory_matches"] = ("0x" + call(w, "wrapperFactory()")[-40:]).lower() == FACTORY.lower()
    topic = "0x" + keccak(text="ConfidentialTransfer(address,address,bytes32)").hex()
    rows, hi, windows = [], head, 0
    while len(rows) < WANT_EVENTS and windows < MAX_WINDOWS:
        rows += get_logs(w, hi - SPAN, hi, topic)
        hi -= SPAN + 1
        windows += 1
        time.sleep(1)
    o["log_blocks_scanned"] = head - hi
    o["sample_events"] = len(rows)
    o["amount_topics_small_integer"] = sum(1 for l in rows if int(l["topics"][3], 16) < 2 ** 64)
    o["amount_topics_full_width"] = sum(1 for l in rows if int(l["topics"][3], 16) >= 2 ** 64)
    o["from_to_visible_in_every_event"] = all(len(l["topics"]) == 4 for l in rows)
    o["mint_or_burn_events"] = sum(1 for l in rows if l["topics"][1][-40:] == "0" * 40 or l["topics"][2][-40:] == "0" * 40)
    names = abi_selectors()
    by, fees, seen = {}, {}, set()
    for lg in rows[:400]:
        h = lg["transactionHash"]
        if h in seen or len(seen) >= 150:
            continue
        seen.add(h)
        tx, rc = rpc("eth_getTransactionByHash", [h]), rpc("eth_getTransactionReceipt", [h])
        if tx and rc and tx["to"] and tx["to"].lower() == w.lower():
            by.setdefault(names.get(tx["input"][:10], tx["input"][:10]), []).append(int(rc["gasUsed"], 16))
            fees.setdefault(names.get(tx["input"][:10], tx["input"][:10]), []).append(int(tx["value"], 16))
    o["txs_checked"] = len(seen)
    o["gas_by_function"] = {k: {"n": len(v), "median": int(statistics.median(v)), "min": min(v), "max": max(v)} for k, v in by.items()}
    o["value_wei_by_function"] = {k: sorted(set(v)) for k, v in fees.items()}  # native fee sent with each call (the ABI has ERC7984InsufficientFeePayment)
    return o


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    out = {"chain": "Base mainnet", "rpc": RPC, "factory": FACTORY, "head_block": head, "taken_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    out["factory_code_bytes"] = (len(rpc("eth_getCode", [FACTORY, "latest"])) - 2) // 2
    out["factory_owner"] = "0x" + call(FACTORY, "owner()")[-40:]
    out["factory_owner_is_contract"] = len(rpc("eth_getCode", [out["factory_owner"], "latest"])) > 2
    out["blocklist_contract"] = "0x" + call(FACTORY, "blocklist()")[-40:]
    out["blocklist_contract_code_bytes"] = (len(rpc("eth_getCode", [out["blocklist_contract"], "latest"])) - 2) // 2
    out["factory_paused"] = int(call(FACTORY, "paused()"), 16) == 1
    out["blocklist_enforced"] = int(call(FACTORY, "blocklistEnabled()"), 16) == 1
    out["wrappers"] = [probe_wrapper(s, t, head) for s, t in TOKENS.items()]
    json.dump(out, open("results/inco.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
