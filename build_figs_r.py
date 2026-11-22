"""Builds figs_r_built.html from the checked data and renders fig_r_*.png (2400 px wide). Usage: python build_figs_r.py"""
import json, os, re, statistics as st, subprocess
import check_rewards as C

runs, errs, rows = C.check_all()
assert not errs, errs
by = {}
for r in rows:
    by.setdefault(r["label"], []).append(r)

HY = [("control", "Normal", "all four validators up"),
      ("crash_half", "Down for half an epoch", "kill -9 for 57 s, then restart"),
      ("freeze_half", "Frozen for half an epoch", "SIGSTOP for 57 s, then resume"),
      ("crash_full", "Down for a whole epoch", "kill -9 from 3 s in to 3 s after the end"),
      ("freeze_full", "Frozen for a whole epoch", "SIGSTOP for the same window"),
      ("floor_crash_75s", "Down 75 s, 50% floor on", "participation floor set to 5000 bps")]
hybrid = [{"name": n, "note": note, "runs": [x["test_vs_peers"] for x in by[k]], "mean": st.mean(x["test_vs_peers"] for x in by[k])} for k, n, note in HY]

full = C.target_per_validator(120) * 4 / 1e18
cf, fl = by["crash_full"], by["floor_crash_75s"]
where = {"full": full, "rows": [
    {"name": "Down a whole epoch", "note": "its share goes to the other three", "parts": [
        {"v": 3 * st.mean(x["peer_mean_rls"] for x in cf), "c": "#8D66FF", "label": "three peers"},
        {"v": st.mean(x["test_rls"] for x in cf), "c": "#C2410C", "label": "down validator"}]},
    {"name": "Under the 50% floor", "note": "its share is never paid out", "parts": [
        {"v": 3 * st.mean(x["peer_mean_rls"] for x in fl), "c": "#8D66FF", "label": "three peers (unchanged)"},
        {"v": full - 3 * st.mean(x["peer_mean_rls"] for x in fl), "c": "#DDD3F3", "dark": True, "label": "stays in the accumulator"}]}]}

nets = [["Mainnet", "0x3689..4beb", "11,775 bytes, upgraded implementation", False, "Never (not scheduled)"],
        ["Testnet", "0x69f9..2f5f", "11,775 bytes, upgraded implementation", False, "Never (not scheduled)"],
        ["Local test network", "genesis artifact", "11,708 bytes, artifact from July 2026", True, "Block 1"]]

mainnet = None
if os.path.exists("results/mainnet_epoch_close.json"):
    m = json.load(open("results/mainnet_epoch_close.json"))
    b, a = m["before"], m["at"]
    exp = 5_000_000 * 10**18 * 1800 * 86400 // (365 * 86400 * 10_000)
    w = {k.lower(): v for k, v in C.parse_weights(a["weights"])[0].items()}  # weights written in the close block = the closed epoch
    rws = []
    for v, x in b["validators"].items():
        d = a["validators"][v]["pending_rewards"] - x["pending_rewards"]
        led = w.get(v.lower(), 0) // (5_000_000 * 10**18)
        rws.append({"addr": f"{v[:6]}..{v[-4:]}", "led": led, "ratio": d / exp, "paid_rls": d / 1e18, "low": led < 100})
    mainnet = {"rows": rws, "weight_epoch": m["closed_epoch"],
               "sub": f"Epoch {m['closed_epoch']} closed in block {m['close_block']:,}. Each validator's own reward, read from the live chain before and after.",
               "src": f"Read-only from https://mainnet-rpc.rayls.com, results/mainnet_epoch_close.json. Expectation: 5M RLS own stake x 18% x 1 day = {exp / 1e18:,.2f} RLS. Weights = stake x rounds led (pre-hybrid registry)."}

data = {"hybrid": hybrid, "where": where, "nets": nets, "mainnet": mainnet}
html = open("figs_r.html", encoding="utf-8").read().replace("__DATA__", json.dumps(data))
open("figs_r_built.html", "w", encoding="utf-8").write(html)
json.dump(data, open("results/figs_r_data.json", "w"), indent=1)
figs = ["hybrid", "where", "nets"] + (["mainnet"] if mainnet else [])
subprocess.run(["node", "video/shoot_figs.js", "figs_r_built.html", *figs], check=True)
print("built", figs)
