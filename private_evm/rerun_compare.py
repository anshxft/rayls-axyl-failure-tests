"""Compares a fresh probe run on a newer block with the saved run: same check names, same pass/fail.
Usage: python rerun_compare.py <saved.json> <rerun.json>   (rerun.json comes from: python run_probe.py rerun_x <rpc>)
Outputs that depend on the block or sender (balances, block fields) may differ; pass/fail must not."""
import json
import sys


def compare(saved, rerun):
    a = {c["name"]: c for c in saved["checks"]}
    b = {c["name"]: c for c in rerun["checks"]}
    flips = [n for n in a if n in b and a[n]["ok"] != b[n]["ok"]]
    missing = sorted(set(a) ^ set(b))
    same_out = sum(a[n]["out"] == b[n]["out"] for n in a if n in b)
    return flips, missing, same_out, len(a)


def main(p_saved, p_rerun):
    s, r = (json.load(open(p, encoding="utf-8")) for p in (p_saved, p_rerun))
    flips, missing, same_out, n = compare(s, r)
    print(f"saved: block {s['block']:,}   rerun: block {r['block']:,}   ({r['block'] - s['block']:,} blocks later)")
    print(f"pass/fail identical on {n - len(flips) - len(missing)} of {n} checks; byte-identical output on {same_out}")
    for x in flips:
        print("  FLIPPED", x)
    for x in missing:
        print("  ONLY IN ONE RUN", x)
    print("rerun matches the saved run" if not flips and not missing else "rerun DIFFERS")
    return 1 if flips or missing else 0


if __name__ == "__main__":
    a, b = {"ok": True, "out": "aa", "name": "x"}, {"ok": False, "out": "aa", "name": "x"}
    assert compare({"checks": [a]}, {"checks": [a]})[0] == [] and compare({"checks": [a]}, {"checks": [b]})[0] == ["x"]
    sys.exit(main(*sys.argv[1:]))
