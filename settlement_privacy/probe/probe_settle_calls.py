"""Read-only probe: what does a contract-mediated settlement leg look like on Zama's cUSDT (Ethereum mainnet)?
When cUSDT is sent with confidentialTransferAndCall, the receiving contract can do a second leg (a swap, a deposit).
Question: is the second leg's amount public? We read recent transactions, take the call target, and look at
(a) what code the target is, (b) which logs the transaction emitted besides the confidential transfer.
Only eth_getLogs (small windows), eth_getTransactionByHash, eth_getTransactionReceipt, eth_getCode, Sourcify.
User addresses are never written to the output: only the target contract, counts and amount shapes.
Usage: python probe_settle_calls.py   Output: results/settle_calls.json
"""
import json, time, urllib.request
from eth_utils import keccak

RPC = "https://ethereum-rpc.publicnode.com"
LOG_RPC = "https://rpc.flashbots.net"
CUSDT = "0xAe0207C757Aa2B4019Ad96edD0092ddc63EF0c50"
SPAN, MAX_WINDOWS, MAX_TXS = 2000, 60, 400
T_CONF = "0x" + keccak(text="ConfidentialTransfer(address,address,bytes32)").hex()
T_ERC20 = "0x" + keccak(text="Transfer(address,address,uint256)").hex()
SEL_CALL = "0x" + keccak(text="confidentialTransferAndCall(address,bytes32,bytes,bytes)").hex()[:8]
SEL_DIRECT = "0x" + keccak(text="confidentialTransfer(address,bytes32,bytes)").hex()[:8]


def rpc(method, params, url=RPC, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(url, body, {"content-type": "application/json", "User-Agent": "w8-probe/1.0"})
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
    res = rpc(method, params)
    return res if res is not None else rpc(method, params, url=LOG_RPC)


def get_logs(lo, hi):
    try:
        return rpc("eth_getLogs", [{"address": CUSDT, "fromBlock": hex(lo), "toBlock": hex(hi), "topics": [T_CONF]}], url=LOG_RPC, tries=3)
    except Exception:
        if hi - lo < 250:
            raise
        mid = (lo + hi) // 2
        return get_logs(lo, mid) + get_logs(mid + 1, hi)


def sourcify_name(addr):
    try:
        with urllib.request.urlopen(urllib.request.Request(
                f"https://sourcify.dev/server/v2/contract/1/{addr}?fields=compilation", headers={"User-Agent": "w8-probe/1.0"}), timeout=30) as r:
            return json.load(r).get("compilation", {}).get("name")
    except Exception:
        return None


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    out = {"chain": "Ethereum mainnet", "token": CUSDT, "head_block": head, "taken_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    rows, hi, windows = [], head, 0
    while len({l["transactionHash"] for l in rows}) < MAX_TXS and windows < MAX_WINDOWS:
        rows += get_logs(hi - SPAN, hi)
        hi -= SPAN + 1
        windows += 1
        time.sleep(1.2)
    out["log_blocks_scanned"] = head - hi
    hashes = list(dict.fromkeys(l["transactionHash"] for l in rows))[:MAX_TXS]
    out["txs_seen"] = len(hashes)
    direct = called = other = no_receipt = 0
    targets, plain_amounts_per_call_tx, conf_events_per_call_tx, call_txs = {}, [], [], 0
    shapes = {}  # (topic0, n_topics, data_bytes) -> count, for logs from contracts other than cUSDT
    for h in hashes:
        tx = either("eth_getTransactionByHash", [h])
        if not tx or (tx.get("to") or "").lower() != CUSDT.lower():
            other += 1
            continue
        s = tx["input"][:10]
        if s == SEL_DIRECT:
            direct += 1
            continue
        if s != SEL_CALL:
            other += 1
            continue
        called += 1
        target = "0x" + tx["input"][10 + 24: 10 + 64]
        rc = either("eth_getTransactionReceipt", [h])
        if rc is None:
            no_receipt += 1
            continue
        plain = [int(l["data"], 16) for l in rc["logs"] if l["topics"][0] == T_ERC20 and len(l["topics"]) == 3 and len(l["data"]) == 66]
        conf = sum(1 for l in rc["logs"] if l["topics"][0] == T_CONF)
        t = targets.setdefault(target, {"txs": 0, "status_ok": 0, "other_log_addresses": set()})
        t["txs"] += 1
        t["status_ok"] += int(rc["status"], 16)
        t["other_log_addresses"].update(l["address"] for l in rc["logs"] if l["address"].lower() != CUSDT.lower())
        for g in rc["logs"]:
            if g["address"].lower() != CUSDT.lower():
                k = f'{g["topics"][0]}|topics={len(g["topics"])}|data_bytes={(len(g["data"]) - 2) // 2}'
                shapes[k] = shapes.get(k, 0) + 1
        plain_amounts_per_call_tx.append(len(plain))
        conf_events_per_call_tx.append(conf)
        time.sleep(0.4)
    out.update(call_txs_without_receipt=no_receipt, direct_confidential_transfer_txs=direct, confidential_transfer_and_call_txs=called, other_selector_txs=other)
    tl = []
    for a, t in sorted(targets.items(), key=lambda kv: -kv[1]["txs"]):
        code = rpc("eth_getCode", [a, "latest"])
        tl.append({"target": a, "txs": t["txs"], "status_ok": t["status_ok"], "code_bytes": (len(code) - 2) // 2,
                   "is_contract": len(code) > 2, "sourcify_name": sourcify_name(a),
                   "log_emitters_besides_cusdt": len(t["other_log_addresses"])})
        time.sleep(0.4)
    out["call_targets"] = tl
    out["log_shapes_from_other_contracts"] = dict(sorted(shapes.items(), key=lambda kv: -kv[1]))
    out["call_txs_with_a_plain_erc20_transfer_log"] = sum(1 for n in plain_amounts_per_call_tx if n > 0)
    out["call_txs_total"] = len(plain_amounts_per_call_tx)
    out["median_confidential_transfer_events_per_call_tx"] = sorted(conf_events_per_call_tx)[len(conf_events_per_call_tx) // 2] if conf_events_per_call_tx else None
    json.dump(out, open("results/settle_calls.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "call_targets"}, indent=1))
    for t in tl[:12]:
        print(t)


if __name__ == "__main__":
    main()
