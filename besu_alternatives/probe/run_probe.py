"""Runs the EVM probe on one chain with eth_call, pinned to one block, and saves results/<label>.json.
Usage: python run_probe.py <label> <rpc_url> [from_address]
Read-only: nothing is signed or sent. Every result records chain id, block number, block hash,
client version and UTC time, so each number in the article can be scoped to exactly this run."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from eth_abi import decode, encode
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

SIZES = [24576, 24577, 32768, 49152]
DEFAULT_FROM = "0x7E5F4552091A69125d5DfCb7b8C2659029395Bdf"


def initcode(name):
    art = json.loads(Path(f"out/{name}.sol/{name}.json").read_text())
    return art["bytecode"]["object"]


def call(w, frm, data, block):
    return w.eth.call({"from": frm, "data": data, "gas": 16_777_216}, block)


def funded_sender(w, head, depth=200):
    """Sender of the most recent tx, so the USDr balance row compares a real, non-zero balance."""
    for n in range(head, max(head - depth, 0), -1):
        txs = w.eth.get_block(n, full_transactions=True).transactions
        if txs:
            return txs[-1]["from"]
    return DEFAULT_FROM


def main(label, url, frm=None):
    w = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 60}))
    w.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)  # BFT chains put validator data in extraData
    blk = w.eth.get_block("latest")
    num = blk.number
    frm = Web3.to_checksum_address(frm or funded_sender(w, num))
    res = {
        "label": label, "rpc": url, "chain_id": w.eth.chain_id, "block": num, "block_hash": blk.hash.hex(),
        "client": w.provider.make_request("web3_clientVersion", []).get("result"),
        "from": frm, "from_balance_wei": w.eth.get_balance(frm, num), "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "checks": [],
    }
    raw = call(w, frm, initcode("Probe"), num)
    names, oks, gases, outs = decode(["string[]", "bool[]", "uint256[]", "bytes[]"], raw)
    for n, ok, g, o in zip(names, oks, gases, outs):
        res["checks"].append({"name": n, "ok": ok, "gas": g, "out": o.hex()})
    size_init = initcode("SizeProbe")
    for L in SIZES:
        try:
            created = decode(["bool"], call(w, frm, size_init + encode(["uint256"], [L]).hex(), num))[0]
            res["checks"].append({"name": f"CREATE with {L}-byte runtime", "ok": created, "gas": 0, "out": ""})
        except Exception as e:  # a revert here is itself a result
            res["checks"].append({"name": f"CREATE with {L}-byte runtime", "ok": False, "gas": 0, "out": f"error: {e}"[:200]})
    Path("results").mkdir(exist_ok=True)
    Path(f"results/{label}.json").write_text(json.dumps(res, indent=1))
    print(f"{label}: chain {res['chain_id']} block {num} client {res['client']}")
    for c in res["checks"]:
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {c['name']:<48} gas={c['gas']:<8} {c['out'][:70]}")


if __name__ == "__main__":
    main(*sys.argv[1:])
