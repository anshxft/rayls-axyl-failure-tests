"""Staking-reward tests on the local 4-validator network (120 s epochs, hybrid rewards on, 18% target APY).
One validator (index 3) is crashed or frozen for part or all of an epoch; every validator's reward for every
epoch is read back from the chain afterwards. Usage: python rewards_test.py [runs]  ->  results/R_run<N>.json"""
import faulthandler, json, os, sys, time
import faults as F, harness as H, rewards_probe as P, rewards_setup as S

T = 3           # validator under test
LEAD = 3        # seconds after an epoch starts before acting
FLOOR_BPS = 5000

# (label, actions as (verb, seconds after epoch start); a negative time means "seconds after the NEXT epoch starts")
PLAN = [
    ("control",         []),
    ("crash_full",      [("kill", LEAD), ("start", -LEAD)]),
    ("after_crash",     []),
    ("control_2",       []),
    ("crash_half",      [("kill", LEAD), ("start", 60)]),
    ("after_half",      []),
    ("freeze_half",     [("freeze", LEAD), ("thaw", 60)]),
    ("after_freeze",    []),
    ("freeze_full",     [("freeze", LEAD), ("thaw", -LEAD)]),
    ("after_freeze_full", []),
    ("floor_crash_75s", [("floor", 0), ("kill", LEAD), ("start", 78)]),
    ("floor_control",   [("unfloor", -1)]),
]


def epoch_now():
    return P.num(P.call(P.REG, "getCurrentEpoch()(uint32)"))


def epoch_start_block():
    s = P.call(P.REG, "getCurrentEpochInfo()((address[],uint64,uint32,uint8))")
    return int(s.split("], ")[1].split(",")[0].split()[0])


def wait_epoch_change(e):
    t0 = time.time()
    while True:
        n = epoch_now()
        if isinstance(n, int) and n > e:
            return n, time.time(), epoch_start_block()
        if time.time() - t0 > 30:
            print("   waiting for epoch >", repr(e), "now", repr(n), flush=True); t0 = time.time()
        time.sleep(0.5)


def act(verb, log):
    if verb == "floor":
        S.send(P.REG, "setParticipationFloorBps(uint256)", FLOOR_BPS); out = f"floor {FLOOR_BPS}"
    elif verb == "unfloor":
        S.send(P.REG, "setParticipationFloorBps(uint256)", 0); out = "floor 0"
    else:
        out = F.ctl(verb, T)
    log.append({"t": round(time.time(), 1), "verb": verb, "out": out})
    print("   ", verb, out, flush=True)


def run(r):
    faulthandler.dump_traceback_later(2400, exit=True)  # a run takes ~30 min; dump the stack if one hangs
    F.ctl("reset", H.KEY["address"]); time.sleep(60); F.wait_all_up()
    S.setup()
    print("setup done", flush=True)
    addrs = {int(l.split()[0]): l.split()[1].strip('"') for l in F.ctl("addr").splitlines()}
    e, _, _ = wait_epoch_change(epoch_now())  # align to a fresh epoch boundary
    epochs, log, pending_next = [], [], []
    e_start, t_start, b_start = e, time.time(), epoch_start_block()
    for i, (label, actions) in enumerate(PLAN):
        print(f"run {r} epoch {e_start} {label}", flush=True)
        now_acts = sorted([a for a in actions if a[1] >= 0], key=lambda a: a[1])
        for verb, at in now_acts:
            time.sleep(max(0, t_start + at - time.time())); act(verb, log)
        pending_next += [(verb, -at) for verb, at in actions if at < 0]
        e_next, t_next, b_next = wait_epoch_change(e_start)
        epochs.append({"epoch": e_start, "label": label, "start_block": b_start, "end_block": b_next, "t_start": round(t_start, 1)})
        for verb, at in pending_next:
            time.sleep(max(0, t_next + at - time.time())); act(verb, log)
        pending_next = []
        e_start, t_start, b_start = e_next, t_next, b_next
    time.sleep(5)
    for ep in epochs:  # reward earned in epoch e = pending at the next epoch's first block minus at this epoch's first block
        ep["reward_wei"] = {}
        for idx, a in addrs.items():
            p0 = P.num(P.call(P.DIST, "getPendingRewards(address)(uint256)", a, block=ep["start_block"]))
            p1 = P.num(P.call(P.DIST, "getPendingRewards(address)(uint256)", a, block=ep["end_block"]))
            ep["reward_wei"][str(idx)] = p1 - p0
        for side in ("start", "end"):  # where the RLS sits, to see whether an excluded share is paid out or left behind
            b = ep[f"{side}_block"]
            ep[f"accumulator_rls_{side}"] = P.num(P.call(S.RLS, "balanceOf(address)(uint256)", S.ACC, block=b))
            ep[f"distributor_rls_{side}"] = P.num(P.call(S.RLS, "balanceOf(address)(uint256)", S.DIST, block=b))
            ep[f"total_pending_{side}"] = P.num(P.call(S.DIST, "totalPendingRewards()(uint256)", block=b))
        ep["weights_at_close"] = P.call(P.REG, "getEpochPerformanceWeights()((address[],uint256[],uint256))", block=ep["end_block"])
    out = {"run": r, "validator_under_test": T, "addresses": addrs, "floor_bps": FLOOR_BPS, "epoch_secs": 120,
           "mismatches_test_validator": F.ctl("mismatches", T), "log": log, "epochs": epochs}
    os.makedirs("results", exist_ok=True)
    json.dump(out, open(f"results/R_run{r}.json", "w"), indent=1)
    for ep in epochs:
        print(f"  {ep['label']:18s}", {k: round(v / 1e18, 4) for k, v in ep["reward_wei"].items()}, flush=True)


if __name__ == "__main__":
    for r in range(int(os.environ.get("START", 1)), int(sys.argv[1] if len(sys.argv) > 1 else 3) + 1):
        run(r)
