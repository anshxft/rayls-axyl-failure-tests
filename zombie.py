"""Zombie validators: frozen with SIGSTOP instead of crashed, then resumed with SIGCONT.

A frozen process keeps its sockets open, so peers and clients see a node that accepts connections and never answers.
Z1: freeze one validator that neither receives nor authors our payments, then resume it.
Z2: freeze the validator that authors our payment blocks.
Z3: freeze two validators, so quorum is lost, then resume both.
Z4: send a payment straight to a frozen validator. The client times out; does the payment still happen after the thaw?
Z5: freeze one validator for 10 minutes, then resume it and check it rejoins the same chain.
Z6: as Z4, then watch every node for 10 minutes, then resend the same signed payment to a live validator.
Usage: python zombie.py Z1|Z2|Z3|Z4|Z5|Z6 [repeats]
"""
import json, os, sys, time
import faults as F
import harness as H

FREEZE = ("freeze", "thaw")


def fresh():
    """New genesis per trial, so one trial's damage cannot leak into the next."""
    F.ctl("reset", H.KEY["address"])
    time.sleep(60)
    F.wait_all_up()
    a, _, _ = F.author_index()
    return a, [i for i in range(4) if i != a]


def timed(fn):
    t = time.time()
    try:
        return {"ok": fn(), "s": round(time.time() - t, 3)}
    except Exception as e:
        return {"error": type(e).__name__ + ": " + str(e)[:120], "s": round(time.time() - t, 3)}


def stuck_payment(label, target, live, frozen_for):
    """Z4: the client gives up on the frozen node; we record what the chain does with that payment later."""
    url, ref = H.NODES[target], H.NODES[live]
    nonce = int(H.rpc(ref, "eth_getTransactionCount", H.KEY["address"], "latest"), 16)
    (raw, h), = H.presign(ref, nonce, 1)
    print(F.ctl("freeze", target), flush=True)
    time.sleep(2)
    probe = timed(lambda: H.rpc(url, "eth_blockNumber", timeout=5))
    t_submit = time.time()
    send = timed(lambda: H.rpc(url, "eth_sendRawTransaction", raw, timeout=5))
    seen_while_frozen = H.rpc(ref, "eth_getTransactionReceipt", h)
    heights_frozen = [H.alive(u) for u in H.NODES]
    time.sleep(frozen_for)
    t_thaw = time.time()
    print(F.ctl("thaw", target), flush=True)
    receipt, t_receipt = None, None
    while time.time() - t_thaw < 120 and not receipt:
        receipt = H.rpc(ref, "eth_getTransactionReceipt", h)
        t_receipt = time.time()
        time.sleep(0.25)
    F.wait_all_up()
    nonce_after = {u[-4:]: int(H.rpc(u, "eth_getTransactionCount", H.KEY["address"], "latest"), 16) for u in H.NODES}
    top = min(H.alive(u) for u in H.NODES)
    out = {"label": label, "target": target, "live_node": live, "frozen_for_s": frozen_for, "probe_while_frozen": probe, "send_while_frozen": send,
           "receipt_while_frozen": bool(seen_while_frozen), "heights_while_frozen": heights_frozen, "hash": h, "nonce_before": nonce,
           "settled_after_thaw": bool(receipt), "settle_s_after_thaw": round(t_receipt - t_thaw, 2) if receipt else None,
           "settle_s_after_submit": round(t_receipt - t_submit, 2) if receipt else None, "status": int(receipt["status"], 16) if receipt else None,
           "nonce_after": nonce_after, "fork_check": F.fork_check(1, top)}
    json.dump(out, open(f"results/{label}.json", "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("label", "probe_while_frozen", "send_while_frozen", "settled_after_thaw", "settle_s_after_thaw", "nonce_after")}), flush=True)


def stuck_then_resend(label, target, live, frozen_for, watch_min):
    """Z6: like Z4, then ask every node about the lost payment for watch_min minutes, then resend the same signed bytes to a live node."""
    url, ref = H.NODES[target], H.NODES[live]
    nonce = int(H.rpc(ref, "eth_getTransactionCount", H.KEY["address"], "latest"), 16)
    (raw, h), = H.presign(ref, nonce, 1)
    print(F.ctl("freeze", target), flush=True)
    time.sleep(2)
    send = timed(lambda: H.rpc(url, "eth_sendRawTransaction", raw, timeout=5))
    time.sleep(frozen_for)
    print(F.ctl("thaw", target), flush=True)
    t_thaw, seen = time.time(), []
    while time.time() - t_thaw < watch_min * 60:
        row = {"t": round(time.time() - t_thaw, 1)}
        for u in H.NODES:
            known = timed(lambda: H.rpc(u, "eth_getTransactionByHash", h, timeout=3))
            rcpt = timed(lambda: H.rpc(u, "eth_getTransactionReceipt", h, timeout=3))
            row[u[-4:]] = {"known": bool(known.get("ok")), "receipt": bool(rcpt.get("ok"))}
        seen.append(row)
        if any(v["receipt"] for k, v in row.items() if k != "t"):
            break
        time.sleep(15)
    settled_by_itself = any(v["receipt"] for k, v in seen[-1].items() if k != "t")
    t_resend = time.time()
    resend = timed(lambda: H.rpc(ref, "eth_sendRawTransaction", raw)) if not settled_by_itself else None
    receipt = None
    while not settled_by_itself and time.time() - t_resend < 60 and not receipt:
        receipt = H.rpc(ref, "eth_getTransactionReceipt", h)
        time.sleep(0.25)
    F.wait_all_up()
    out = {"label": label, "target": target, "live_node": live, "frozen_for_s": frozen_for, "watch_min": watch_min, "send_while_frozen": send, "hash": h,
           "nonce_before": nonce, "seen_after_thaw": seen, "settled_by_itself": settled_by_itself, "resend": resend,
           "settled_after_resend": bool(receipt), "resend_settle_s": round(time.time() - t_resend, 2) if receipt else None,
           "nonce_after": {u[-4:]: int(H.rpc(u, "eth_getTransactionCount", H.KEY["address"], "latest"), 16) for u in H.NODES},
           "fork_check": F.fork_check(1, min(H.alive(u) for u in H.NODES))}
    json.dump(out, open(f"results/{label}.json", "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("label", "send_while_frozen", "settled_by_itself", "resend", "settled_after_resend", "resend_settle_s", "nonce_after")}), flush=True)
    print("last check:", json.dumps(seen[-1]), flush=True)


def long_freeze(label, target, minutes, watch_min=40):
    """Z5: a validator frozen for a long time, then resumed; it must rejoin the same chain, not build its own."""
    t0 = time.time()
    h0 = [H.alive(u) for u in H.NODES]
    print(F.ctl("freeze", target), flush=True)
    time.sleep(minutes * 60)
    h1 = [H.alive(u) for u in H.NODES]
    print(F.ctl("thaw", target), flush=True)
    t_thaw, curve = time.time(), []
    slow = lambda u: (lambda s: (int(s, 16) if s else None))(timed(lambda: H.rpc(u, "eth_blockNumber", timeout=30)).get("ok"))
    while time.time() - t_thaw < watch_min * 60:  # a thawed node answers slowly while it catches up, so it gets 30 s per call
        s = time.time(); me = slow(H.NODES[target]); rpc_s = round(time.time() - s, 2)
        net = max(x for x in (H.alive(u) for i, u in enumerate(H.NODES) if i != target) if x is not None)
        curve.append({"t": round(time.time() - t_thaw, 1), "target": me, "network": net, "rpc_s": rpc_s})
        print(curve[-1], flush=True)
        if me is not None and net - me <= 3:
            break
        time.sleep(30)
    top = min(slow(u) for u in H.NODES)
    bad = [n for n in range(1, top, max(1, top // 200)) if len({H.rpc(u, "eth_getBlockByNumber", hex(n), False, timeout=30)["hash"] for u in H.NODES}) > 1]
    out = {"label": label, "target": target, "frozen_min": minutes, "heights_before": h0, "heights_at_thaw": h1, "catchup_curve": curve,
           "caught_up_after_s": curve[-1]["t"] if curve and curve[-1]["target"] is not None and curve[-1]["network"] - curve[-1]["target"] <= 3 else None,
           "hash_mismatches": bad, "heights_checked_up_to": top, "mismatch_log_lines": F.ctl("mismatches", target), "total_s": round(time.time() - t0, 1)}
    json.dump(out, open(f"results/{label}.json", "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("label", "heights_at_thaw", "caught_up_after_s", "hash_mismatches", "mismatch_log_lines")}), flush=True)


if __name__ == "__main__":
    kind, reps = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3
    for r in range(int(os.environ.get("START", 1)), reps + 1):
        a, others = fresh()
        print(f"run {r}: author of our payments is validator {a}", flush=True)
        if kind == "Z1":
            F.trial(f"Z1_one_frozen_run{r}", [others[1]], others[0], 40, 10, 30, 60, FREEZE)
        elif kind == "Z2":
            F.trial(f"Z2_author_frozen_run{r}", [a], others[0], 40, 10, 30, 60, FREEZE)
        elif kind == "Z3":
            F.trial(f"Z3_two_frozen_run{r}", [a, others[1]], others[0], 40, 10, 25, 240, FREEZE)
        elif kind == "Z4":
            stuck_payment(f"Z4_send_to_frozen_run{r}", others[1], others[0], 60)
        elif kind == "Z5":
            long_freeze(f"Z5_long_freeze_run{r}", others[1], 10)
        elif kind == "Z6":
            stuck_then_resend(f"Z6_lost_then_resend_run{r}", others[1], others[0], 60, 10)
