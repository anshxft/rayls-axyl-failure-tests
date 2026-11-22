"""Recomputes every staking-reward number from the raw run files and checks the invariants.
Usage: python check_rewards.py [results_dir]  -> exit 0 when every invariant holds."""
import glob, json, re, sys

STAKE = 5_000_000 * 10**18
APY_BPS = 1800
YEAR = 365 * 24 * 3600
TOL = 10**3  # wei of rounding dust per epoch


def target_per_validator(epoch_secs):
    return STAKE * APY_BPS * epoch_secs // (YEAR * 10_000)


def parse_weights(s):
    """cast prints '([addr, ...], [w [1.2e21], ...], total [1e22])'; drop the bracketed short forms first."""
    s = re.sub(r" \[[0-9.]+e[0-9]+\]", "", s)
    m = re.fullmatch(r"\(\[(.*?)\], \[(.*?)\], (\d+)\)", s.strip())
    if not m:
        return {}, 0
    addrs = [a.strip().lower() for a in m.group(1).split(",") if a.strip()]
    weights = [int(x) for x in m.group(2).split(",") if x.strip()]
    return dict(zip(addrs, weights)), int(m.group(3))


def format_weights(w, total):
    return "([" + ", ".join(w) + "], [" + ", ".join(map(str, w.values())) + f"], {total})"


def check_run(run):
    errs, rows = [], []
    T, addrs = str(run["validator_under_test"]), run["addresses"]
    tgt = target_per_validator(run["epoch_secs"])
    for ep in run["epochs"]:
        r = {k: int(v) for k, v in ep["reward_wei"].items()}
        w, W = parse_weights(ep["weights_at_close"])
        listed = [i for i, a in addrs.items() if a.lower() in w]
        total = sum(r.values())
        lab = f"run {run['run']} {ep['label']}"
        # 1. the epoch pays exactly the APY target for every validator in the weight list
        if abs(total - tgt * len(listed)) > TOL * 4:
            errs.append(f"{lab}: paid {total} but target for {len(listed)} listed validators is {tgt * len(listed)}")
        # 2. each validator's reward is its weight share of the epoch total
        if W != sum(w.values()):
            errs.append(f"{lab}: totalWeight {W} != sum of weights {sum(w.values())}")
        for i, a in addrs.items():
            exp = total * w.get(a.lower(), 0) // W if W else 0
            if abs(r[i] - exp) > TOL:
                errs.append(f"{lab}: validator {i} got {r[i]}, weight share says {exp}")
        # 3. a validator left out of the weight list earns nothing, and its share stays in the accumulator
        for i, a in addrs.items():
            if a.lower() not in w and r[i] != 0:
                errs.append(f"{lab}: validator {i} not in weights but earned {r[i]}")
        if "accumulator_rls_start" in ep:
            pulled = ep["accumulator_rls_start"] - ep["accumulator_rls_end"]
            if abs(pulled - total) > TOL * 4:
                errs.append(f"{lab}: accumulator dropped {pulled} but validators were credited {total}")
        others = [r[i] for i in r if i != T]
        rows.append({"run": run["run"], "label": ep["label"], "test_share": r[T] / total if total else 0,
                     "test_vs_peers": r[T] / (sum(others) / len(others)), "total_rls": total / 1e18, "listed": len(listed),
                     "test_rls": r[T] / 1e18, "peer_mean_rls": sum(others) / len(others) / 1e18})
    # 4. the validator under test never diverged from the network
    if str(run["mismatches_test_validator"]).strip() not in ("0", ""):
        errs.append(f"run {run['run']}: {run['mismatches_test_validator']} block hash mismatches")
    return errs, rows


def check_all(d="results"):
    runs = [json.load(open(f)) for f in sorted(glob.glob(f"{d}/R_run*.json"))]
    errs, rows = [], []
    for run in runs:
        e, r = check_run(run); errs += e; rows += r
    return runs, errs, rows


def summary(rows):
    out = {}
    for r in rows:
        out.setdefault(r["label"], []).append(r)
    return {k: {"runs": len(v), "test_vs_peers": [round(x["test_vs_peers"], 3) for x in v],
                "test_rls": [round(x["test_rls"], 3) for x in v], "peer_mean_rls": [round(x["peer_mean_rls"], 3) for x in v],
                "total_rls": [round(x["total_rls"], 3) for x in v]} for k, v in out.items()}


if __name__ == "__main__":
    runs, errs, rows = check_all(sys.argv[1] if len(sys.argv) > 1 else "results")
    print(f"{len(runs)} runs, {len(rows)} epochs checked, target per validator per epoch {target_per_validator(120) / 1e18:.6f} RLS")
    for k, v in summary(rows).items():
        print(f"  {k:18s} {v}")
    print("ALL INVARIANTS HOLD" if not errs else "\n".join(["FAILED:"] + errs))
    sys.exit(1 if errs else 0)
