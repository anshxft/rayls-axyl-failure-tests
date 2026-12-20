"""Read-only probe of Zama's confidential USDT wrapper (cUSDT) on Ethereum mainnet.
Address comes from Zama's own protocol-registry repo (CONFIDENTIAL_USDT).
Asks: what can a member of the public see about a confidential transfer, what does it cost,
and which institution hooks (observer, block list, pause, disclosure) exist on-chain.
Only eth_getCode, eth_call, eth_getLogs (small ranges), receipts. Output: results/zama_cusdt.json
Usage: python probe_zama.py
"""
import json, statistics, time, urllib.request
from eth_utils import keccak

RPC = "https://ethereum-rpc.publicnode.com"
LOG_RPC = "https://rpc.flashbots.net"  # publicnode only serves recent logs, this one serves wider ranges
CUSDT = "0xAe0207C757Aa2B4019Ad96edD0092ddc63EF0c50"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
SPAN = 2000  # blocks per getLogs window
WANT_EVENTS = 400
MAX_WINDOWS = 45


def rpc(method, params, tries=4, url=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(url or RPC, body, {"content-type": "application/json", "User-Agent": "w7-probe/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                out = json.load(r)
            if "error" in out:
                raise RuntimeError(out["error"])
            return out["result"]
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(4 * (i + 1))


def either(method, params):
    """Ask the main RPC, and the second one when the first has no answer for an older transaction."""
    res = rpc(method, params)
    return res if res is not None else rpc(method, params, url=LOG_RPC)


def get_logs(lo, hi, topic):
    """getLogs for [lo, hi]; if the node refuses (403/limit) split the range in half, down to 250 blocks."""
    try:
        return rpc("eth_getLogs", [{"address": CUSDT, "fromBlock": hex(lo), "toBlock": hex(hi), "topics": [topic]}], tries=3, url=LOG_RPC)
    except Exception:
        if hi - lo < 250:
            raise
        mid = (lo + hi) // 2
        return get_logs(lo, mid, topic) + get_logs(mid + 1, hi, topic)


def sel(sig):
    return "0x" + keccak(text=sig).hex()[:8]


SEL_NAMES = {sel(n): n for n in ["confidentialTransfer(address,bytes32,bytes)", "confidentialTransferAndCall(address,bytes32,bytes,bytes)",
                                  "confidentialTransferFrom(address,address,bytes32,bytes)"]}


def call(sig, args=""):
    return rpc("eth_call", [{"to": CUSDT, "data": sel(sig) + args}, "latest"])


def word(i, h):
    return h[2 + 64 * i: 2 + 64 * (i + 1)]


def text(h):
    b = bytes.fromhex(h[2:])
    n = int.from_bytes(b[32:64], "big")
    return b[64:64 + n].decode()


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    out = {"chain": "Ethereum mainnet", "rpc": RPC, "log_rpc": LOG_RPC, "address": CUSDT, "head_block": head,
           "taken_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    out["code_bytes_proxy"] = (len(rpc("eth_getCode", [CUSDT, "latest"])) - 2) // 2
    impl = rpc("eth_getStorageAt", [CUSDT, "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc", "latest"])
    out["implementation"] = "0x" + impl[-40:]
    out["implementation_code_bytes"] = (len(rpc("eth_getCode", ["0x" + impl[-40:], "latest"])) - 2) // 2
    out["name"] = text(call("name()")); out["symbol"] = text(call("symbol()"))
    out["decimals"] = int(call("decimals()"), 16)
    out["underlying"] = "0x" + call("underlying()")[-40:]
    out["rate"] = int(call("rate()"), 16)
    out["owner"] = "0x" + call("owner()")[-40:]
    out["paused"] = int(call("paused()"), 16) == 1
    out["observer_count"] = int(call("observerCount()"), 16)
    out["inferred_total_supply_public"] = int(call("inferredTotalSupply()"), 16)
    out["confidential_total_supply_handle"] = call("confidentialTotalSupply()")
    out["max_total_supply"] = int(call("maxTotalSupply()"), 16)
    zero = "0" * 64
    out["is_blocked_zero_address"] = int(call("isBlocked(address)", zero), 16) == 1
    out["confidential_balance_of_zero_is_handle"] = call("confidentialBalanceOf(address)", zero)
    # logs
    topic = "0x" + keccak(text="ConfidentialTransfer(address,address,bytes32)").hex()
    wraps = "0x" + keccak(text="Wrap(address,address,uint256)").hex()
    rows, hi, windows = [], head, 0
    while len(rows) < WANT_EVENTS and windows < MAX_WINDOWS:
        rows += get_logs(hi - SPAN, hi, topic)
        hi -= SPAN + 1
        windows += 1
        time.sleep(1.5)
    out["log_blocks_scanned"] = head - hi
    out["log_windows"] = windows
    out["sample_events"] = len(rows)
    sample = rows[:800]
    txs, seen = [], set()
    for lg in sample:
        h = lg["transactionHash"]
        if h in seen:
            continue
        seen.add(h)
        txs.append(h)
        if len(txs) >= 250:
            break
    gas, direct, inputs, by_sel = [], 0, [], {}
    mint_burn = 0
    for lg in sample:
        f = lg["topics"][1][-40:]; t = lg["topics"][2][-40:]
        if f == "0" * 40 or t == "0" * 40:
            mint_burn += 1
    transfers = []
    for h in txs:
        rc = either("eth_getTransactionReceipt", [h]); tx = either("eth_getTransactionByHash", [h])
        if rc is None or tx is None:
            continue
        evs = [l for l in rc["logs"] if l["address"].lower() == CUSDT.lower() and l["topics"][0] == topic]
        has_mint = any(l["topics"][1][-40:] == "0" * 40 or l["topics"][2][-40:] == "0" * 40 for l in evs)
        if tx["to"] and tx["to"].lower() == CUSDT.lower() and not has_mint:
            sig = tx["input"][:10]
            g = int(rc["gasUsed"], 16)
            gas.append(g); direct += 1
            by_sel.setdefault(SEL_NAMES.get(sig, sig), []).append(g)
            inputs.append({"selector": sig, "input_bytes": (len(tx["input"]) - 2) // 2})
            transfers.append(h)
    out["txs_checked"] = len(txs)
    out["direct_transfer_txs"] = direct
    out["selectors_seen"] = sorted({i["selector"] for i in inputs})
    out["gas_by_function"] = {k: {"n": len(v), "median": int(statistics.median(v)), "min": min(v), "max": max(v)} for k, v in by_sel.items()}
    out["selector_names"] = {sel(s): s for s in ["confidentialTransfer(address,bytes32,bytes)", "confidentialTransferFrom(address,address,bytes32,bytes)",
                                                 "confidentialTransfer(address,bytes32)", "confidentialTransferFrom(address,address,bytes32)",
                                                 "wrap(address,uint256)", "unwrap(address,address,bytes32,bytes)", "finalizeUnwrap(bytes32,uint64,bytes)"]}
    if gas:
        out["gas_median"] = int(statistics.median(gas)); out["gas_min"] = min(gas); out["gas_max"] = max(gas)
        out["input_bytes_median"] = int(statistics.median(i["input_bytes"] for i in inputs))
    # amount field: is it a plaintext number or a 32-byte handle?
    plain = 0; handles = 0; zeros = 0
    for lg in sample:
        a = lg["topics"][3]
        v = int(a, 16)
        zeros += v == 0
        # a plaintext 6-decimal USDT amount would be a small integer; handles are full-width values
        if v < 2 ** 64:
            plain += 1
        else:
            handles += 1
    out["amount_topics_small_integer"] = plain
    out["amount_topics_full_width"] = handles
    out["amount_topics_zero"] = zeros
    out["from_to_visible_in_every_event"] = all(len(l["topics"]) == 4 for l in sample)
    out["mint_or_burn_events_in_sample"] = mint_burn
    json.dump(out, open("results/zama_cusdt.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("selector_names",)}, indent=1))


if __name__ == "__main__":
    main()
