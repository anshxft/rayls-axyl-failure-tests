"""Runs the local plain-DvP test (Foundry) and stores the printed numbers in results/dvp_baseline.json.
Needs forge on PATH and forge-std in ../foundry/lib/forge-std (see README). No network access to a chain.
Usage: python run_dvp_baseline.py"""
import json, re, subprocess, time
from pathlib import Path

HERE = Path(__file__).parent
out = subprocess.run(["forge", "test", "-vv", "--root", str(HERE.parent / "foundry")], capture_output=True, text=True, check=True).stdout
res = {k: int(v) for k, v in re.findall(r"RESULT (\w+) (\d+)", out)}
tests = re.findall(r"\[PASS\] (\w+)\(\)", out)
res_doc = {"taken_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "tests_passed": tests, "values": res,
           "note": "mock tokens on a local chain; balances in whole tokens; gas is one PlainDvP.settle call"}
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results" / "dvp_baseline.json").write_text(json.dumps(res_doc, indent=1), encoding="utf-8")
print(json.dumps(res_doc, indent=1))
