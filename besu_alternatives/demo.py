"""Short live demo of the checks in besu_test.py, printing as it goes. Usage: python demo.py send|read|uneven|fault"""
import sys
import time

import besu_test as t

w1, w4 = t.node(1), t.node(4)
A, B, C = (w1.eth.account.from_key(t.key(i)).address for i in (1, 2, 3))


def say(*a):
    print(*a, flush=True)


def attempt(w, who):
    try:
        h = t.send(w, who, {"to": B, "value": 1}, wait=False)
    except Exception as e:
        return None, str(e.args[0] if e.args else e).split("'message': ")[-1].strip("}'\"")
    return h, "accepted"


def send():
    say(f"besu: {w1.client_version}   peers of node 1: {w1.net.peer_count}")
    rec = t.send(w1, 1, {"to": B, "value": 1})
    say(f"account on the allowlist  -> mined in block {rec.blockNumber}")
    say(f"account NOT on the list   -> {attempt(w1, 3)[1]}")


def read():
    token_abi = t.compile_token()
    dep = t.send(w1, 1, {"data": "0x" + token_abi["bin"]})
    token = w1.eth.contract(address=dep.contractAddress, abi=token_abi["abi"])
    pay = t.send(w1, 1, {"to": dep.contractAddress, "data": token.encode_abi("transfer", args=[B, 250_000])})
    say(f"sent through node 1       -> 250,000 units, block {pay.blockNumber}")
    time.sleep(4)
    t4 = w4.eth.contract(address=dep.contractAddress, abi=token_abi["abi"])
    seen = w4.eth.get_transaction(pay.transactionHash)
    fn, args = t4.decode_function_input(seen["input"])
    say("asking node 4:")
    say(f"  sender    {seen['from']}")
    say(f"  receiver  {args['to']}")
    say(f"  amount    {args['v']:,}")
    say(f"  balances  sender {t4.functions.balanceOf(A).call():,}   receiver {t4.functions.balanceOf(B).call():,}")


def uneven():
    before = t.edit_permissions(4, add_account=C.lower())
    try:
        say("node 4's file now lists account C. Nodes 1-3 do not.")
        say(f"C sends to node 1         -> {attempt(w1, 3)[1]}")
        h, result = attempt(w4, 3)
        say(f"C sends to node 4         -> {result}")
        rec = w4.eth.wait_for_transaction_receipt(h, timeout=180)
        time.sleep(6)
        say(f"mined in block {rec.blockNumber}; node 1's copy of the ledger has it: {w1.eth.get_transaction_receipt(h).blockNumber == rec.blockNumber}")
    finally:
        t.edit_permissions(4, restore=before)


def fault():
    for label, stop in (("4 of 4 validators up", None), ("node 4 stopped", 4), ("node 3 stopped too", 3)):
        if stop:
            t.net("stop", stop)
            time.sleep(10)
        say(f"{label:<24} -> {t.blocks_in(w1, 60)} blocks in 60 s")
    start, height = time.time(), w1.eth.block_number
    for n in (3, 4):
        t.net("start", n, wait=False)
    say("restarting both ...")
    while w1.eth.block_number <= height and time.time() - start < 600:
        time.sleep(2)
    say(f"first new block after {round(time.time() - start)} s")


if __name__ == "__main__":
    {"send": send, "read": read, "uneven": uneven, "fault": fault}[sys.argv[1]]()
