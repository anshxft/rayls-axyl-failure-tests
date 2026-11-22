"""Alters copies of the reward data in 11 ways and confirms check_rewards rejects every one. Usage: python tamper_rewards.py"""
import copy, glob, json, re, sys
import check_rewards as C

RLS = 10**18


def ep(run, label):
    return next(e for e in run["epochs"] if e["label"] == label)


def bump(run, label, idx, d):
    e = ep(run, label); e["reward_wei"][idx] = int(e["reward_wei"][idx]) + d


def drop_from_weights(run, label, addr):
    e = ep(run, label); w, total = C.parse_weights(e["weights_at_close"])
    total -= w.pop(addr.lower())
    e["weights_at_close"] = C.format_weights(w, total)


def edit_weight(run, label):
    e = ep(run, label); w, total = C.parse_weights(e["weights_at_close"])
    k = next(iter(w)); w[k] *= 2
    e["weights_at_close"] = C.format_weights(w, total)


def move(run, label, a, b, d):
    bump(run, label, a, -d); bump(run, label, b, d)


ALTERATIONS = [
    ("crashed validator paid 1 RLS more", lambda r: bump(r, "crash_full", "3", RLS)),
    ("peer paid 0.001 RLS less", lambda r: bump(r, "control", "0", -RLS // 1000)),
    ("excluded validator paid 0.001 RLS", lambda r: bump(r, "floor_crash_75s", "3", RLS // 1000)),
    ("0.5 RLS moved from a peer to the crashed validator", lambda r: move(r, "crash_full", "0", "3", RLS // 2)),
    ("two validators' rewards swapped", lambda r: move(r, "crash_half", "0", "3", int(ep(r, "crash_half")["reward_wei"]["0"]) - int(ep(r, "crash_half")["reward_wei"]["3"]))),
    ("all rewards scaled up 1%", lambda r: [bump(r, "control_2", i, int(v) // 100) for i, v in list(ep(r, "control_2")["reward_wei"].items())]),
    ("a weight doubled", lambda r: edit_weight(r, "control")),
    ("an earning validator removed from the weight list", lambda r: drop_from_weights(r, "after_crash", r["addresses"]["1"])),
    ("block hash mismatches reported", lambda r: r.__setitem__("mismatches_test_validator", "3")),
    ("epoch length changed to 60 s", lambda r: r.__setitem__("epoch_secs", 60)),
    ("accumulator drop altered", lambda r: ep(r, "control").__setitem__("accumulator_rls_end", ep(r, "control").get("accumulator_rls_end", 0) - RLS)),
]


def main():
    base = [json.load(open(f)) for f in sorted(glob.glob("results/R_run*.json"))]
    ok = sum(1 for run in base if not C.check_run(run)[0])
    print(f"original data: {ok}/{len(base)} runs pass")
    if ok != len(base):
        sys.exit(1)
    target = next((r for r in base if "accumulator_rls_end" in r["epochs"][0]), base[0])
    rejected = 0
    for name, f in ALTERATIONS:
        run = copy.deepcopy(target); f(run)
        if "accumulator_rls_end" not in target["epochs"][0] and name.startswith("accumulator"):
            print(f"  skip   {name} (run {target['run']} has no balance data)"); continue
        errs = C.check_run(run)[0]
        rejected += bool(errs)
        print(f"  {'REJECT' if errs else 'MISSED'} {name}: {errs[0] if errs else ''}"[:170])
    print(f"{rejected}/{len(ALTERATIONS)} altered copies rejected")
    sys.exit(0 if rejected == len(ALTERATIONS) else 1)


if __name__ == "__main__":
    main()
