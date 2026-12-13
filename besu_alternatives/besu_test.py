"""What a bank gets from a default permissioned Besu network: run against the local 4-validator QBFT net
(net.sh up). Everything is local; the keys are the public throwaway keys 1, 2 and 3.
Usage: python besu_test.py [output name]   -> results/besu_test.json"""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from web3 import Web3

HERE = Path(__file__).parent
TOKEN = """pragma solidity ^0.8.24;
contract Deposit {
    mapping(address => uint256) public balanceOf;
    event Transfer(address indexed from, address indexed to, uint256 value);
    constructor() { balanceOf[msg.sender] = 1_000_000; }
    function transfer(address to, uint256 v) external returns (bool) {
        balanceOf[msg.sender] -= v; balanceOf[to] += v; emit Transfer(msg.sender, to, v); return true;
    }
}"""


def node(n):
    return Web3(Web3.HTTPProvider(f"http://127.0.0.1:{8544 + n}", request_kwargs={"timeout": 20}))


def wsl_out(*args):
    return subprocess.run(["wsl.exe", "-d", "Ubuntu", "--", *args], capture_output=True, text=True, check=True).stdout.strip()


def net(cmd, n, wait=True):
    script = subprocess.run(["wsl.exe", "-d", "Ubuntu", "--", "wslpath", "-a", (HERE / "net.sh").resolve().as_posix()],
                            capture_output=True, text=True, check=True).stdout.strip()
    full = ["wsl.exe", "-d", "Ubuntu", "--", "bash", script, cmd, str(n)]
    if wait:
        return subprocess.run(full, capture_output=True)
    return subprocess.Popen(full, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def key(i):
    return "0x" + f"{i:064x}"


def send(w, i, tx, wait=True):
    acct = w.eth.account.from_key(key(i))
    full = {"nonce": w.eth.get_transaction_count(acct.address), "gas": 1_000_000, "gasPrice": 0,
            "chainId": w.eth.chain_id, "value": 0, **tx}
    h = w.eth.send_raw_transaction(acct.sign_transaction(full).raw_transaction)
    return w.eth.wait_for_transaction_receipt(h, timeout=60) if wait else h


def blocks_in(w, seconds):
    before = w.eth.block_number
    time.sleep(seconds)
    return w.eth.block_number - before


def compile_token():
    std = {"language": "Solidity", "sources": {"d.sol": {"content": TOKEN}},
           "settings": {"evmVersion": "prague", "outputSelection": {"*": {"*": ["abi", "evm.bytecode.object"]}}}}
    res = json.loads(subprocess.run(["solc", "--standard-json"], input=json.dumps(std), capture_output=True, text=True, check=True).stdout)
    c = res["contracts"]["d.sol"]["Deposit"]
    return {"abi": c["abi"], "bin": c["evm"]["bytecode"]["object"]}


def accounts_and_reads(w1, w4):
    a, b, c = (w1.eth.account.from_key(key(i)).address for i in (1, 2, 3))
    out = {}
    ok = send(w1, 1, {"to": b, "value": 1})
    out["listed_account_tx"] = {"block": ok.blockNumber, "status": ok.status}
    try:
        send(w1, 3, {"to": b, "value": 1}, wait=False)
        out["unlisted_account_tx"] = {"accepted": True}
    except Exception as e:
        out["unlisted_account_tx"] = {"accepted": False, "error": str(e)[:200], "balance_wei": str(w1.eth.get_balance(c))}

    art = compile_token()
    dep = send(w1, 1, {"data": "0x" + art["bin"]})
    token = w1.eth.contract(address=dep.contractAddress, abi=art["abi"])
    pay = send(w1, 1, {"to": dep.contractAddress, "data": token.encode_abi("transfer", args=[b, 250_000])})
    time.sleep(4)  # let node 4 import the block
    t4 = w4.eth.contract(address=dep.contractAddress, abi=art["abi"])
    seen = w4.eth.get_transaction(pay.transactionHash)
    fn, args = t4.decode_function_input(seen["input"])
    out["read_from_node4"] = {
        "block": pay.blockNumber, "sender": seen["from"], "decoded_call": fn.fn_name, "receiver": args["to"],
        "amount": args["v"], "balance_sender": t4.functions.balanceOf(a).call(),
        "balance_receiver": t4.functions.balanceOf(b).call(),
        "events": len(w4.eth.get_transaction_receipt(pay.transactionHash)["logs"])}
    return out


def edit_permissions(n, add_account=None, add_node=None, restore=None):
    """Change one node's permissions file and ask that node to reload it. Returns the previous file text."""
    path = wsl_out("printenv", "HOME") + f"/w6/run/node{n}/permissions_config.toml"
    before = wsl_out("cat", path)
    text = restore if restore is not None else before
    if add_account:
        text = text.replace("accounts-allowlist=[", f'accounts-allowlist=["{add_account}",', 1)
    if add_node:
        text = text.replace("nodes-allowlist=[", f'nodes-allowlist=["{add_node}",', 1)
    subprocess.run(["wsl.exe", "-d", "Ubuntu", "--", "tee", path], input=text.encode(), capture_output=True, check=True)
    reply = node(n).provider.make_request("perm_reloadPermissionsFromFile", [])
    assert reply.get("result") == "Success", reply
    return before


def wait_for(cond, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(2)
    return cond()


def outsider_node(w1):
    """Node 5 is not on the validators' node allowlist. Control: add it, and the same node must connect and sync."""
    proc = net("start", 5, wait=False)
    time.sleep(45)
    w5 = node(5)
    res = {"not_listed": {"peers": w5.net.peer_count, "height": w5.eth.block_number, "network_height": w1.eth.block_number}}
    enode = w5.provider.make_request("admin_nodeInfo", [])["result"]["enode"]
    before = {n: edit_permissions(n, add_node=enode) for n in (1, 2, 3, 4)}
    synced = wait_for(lambda: w5.net.peer_count > 0 and w5.eth.block_number >= w1.eth.block_number - 2, 300)
    res["after_listing"] = {"synced": synced, "peers": w5.net.peer_count, "height": w5.eth.block_number,
                            "network_height": w1.eth.block_number}
    for n, text in before.items():
        edit_permissions(n, restore=text)
    net("stop", 5)
    proc.wait(timeout=30)
    return res


def uneven_allowlist(w1, w4):
    """List account C on node 4 only, send through node 4, and see whether the other nodes keep the block."""
    c = w1.eth.account.from_key(key(3)).address
    b = w1.eth.account.from_key(key(2)).address
    before = edit_permissions(4, add_account=c.lower())
    try:
        rec = send(w4, 3, {"to": b, "value": 1}, wait=False)
        got = w4.eth.wait_for_transaction_receipt(rec, timeout=180)
        time.sleep(6)
        seen = w1.eth.get_transaction_receipt(rec)
        out = {"mined_block": got.blockNumber, "node1_has_it": seen.blockNumber == got.blockNumber, "status": seen.status}
        try:
            send(w1, 3, {"to": b, "value": 1}, wait=False)
            out["node1_direct_submit"] = "accepted"
        except Exception as e:
            out["node1_direct_submit"] = str(e)[:120]
    finally:
        edit_permissions(4, restore=before)
    return out


def fault_tolerance(w1):
    f = {"four_up_blocks_in_60s": blocks_in(w1, 60)}
    net("stop", 4)
    time.sleep(10)
    f["one_down_blocks_in_60s"] = blocks_in(w1, 60)
    net("stop", 3)
    time.sleep(10)
    f["two_down_blocks_in_60s"] = blocks_in(w1, 60)
    start, height = time.time(), w1.eth.block_number
    procs = [net("start", 3, wait=False), net("start", 4, wait=False)]
    while w1.eth.block_number <= height and time.time() - start < 600:
        time.sleep(2)
    f["resumed"] = w1.eth.block_number > height
    f["seconds_to_first_block_after_restart"] = round(time.time() - start)
    return f, procs


def main():
    w1, w4 = node(1), node(4)
    out = {"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "client": w1.client_version,
           "chain_id": w1.eth.chain_id, "start_block": w1.eth.block_number,
           "validators": len(w1.provider.make_request("qbft_getValidatorsByBlockNumber", ["latest"])["result"]),
           "peers_node1": w1.net.peer_count}
    out.update(accounts_and_reads(w1, w4))
    out["allowlist_only_on_node4"] = uneven_allowlist(w1, w4)
    out["unlisted_node"] = outsider_node(w1)
    out["fault_tolerance"], procs = fault_tolerance(w1)
    out["end_block"] = w1.eth.block_number
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / (sys.argv[1] if len(sys.argv) > 1 else "besu_test.json")).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
