"""Builds the published comparison from results/*.json.
Each row is compared with a local reference EVM (anvil on Prague, anvil on Osaka) instead of a raw
pass count, because some rows are meant to fail (e.g. a 24,577-byte contract on Ethereum).
Usage: python make_table.py  -> results/published/summary.json, results/published/table.md"""
import json
from pathlib import Path

CHAINS = ["rayls_mainnet", "rayls_testnet", "eth_mainnet"]
REFS = ["anvil_prague", "anvil_osaka"]
RAYLS_ONLY = ("USDr",)  # Rayls-specific precompile; not expected on Ethereum or anvil


def load(label):
    p = Path(f"results/{label}.json")
    return json.loads(p.read_text()) if p.exists() else None


def rows(run):
    return {c["name"]: c["ok"] for c in run["checks"]}


def main():
    refs = {r: rows(load(r)) for r in REFS}
    out, md = {"chains": {}}, []
    for label in CHAINS:
        run = load(label)
        if not run:
            continue
        got = rows(run)
        shared = [n for n in got if not n.startswith(RAYLS_ONLY)]
        info = {k: run[k] for k in ("chain_id", "block", "block_hash", "client", "utc")}
        for r, ref in refs.items():
            diff = [n for n in shared if got[n] != ref[n]]
            info[f"matches_{r}"] = f"{len(shared) - len(diff)}/{len(shared)}"
            info[f"differs_from_{r}"] = diff
        usdr = [n for n in got if n.startswith(RAYLS_ONLY)]
        info["usdr_rows_pass"] = f"{sum(got[n] for n in usdr)}/{len(usdr)}"
        out["chains"][label] = info
        md.append(f"| {label} | {run['chain_id']} | {run['block']} | {run['client'].split(' ')[0][:24]} | "
                  f"{info['matches_anvil_prague']} | {info['matches_anvil_osaka']} | {info['usdr_rows_pass']} |")
    Path("results/published").mkdir(parents=True, exist_ok=True)
    Path("results/published/summary.json").write_text(json.dumps(out, indent=1))
    head = ("| run | chain id | block | client | same as Prague ref | same as Osaka ref | USDr rows |\n"
            "|---|---|---|---|---|---|---|\n")
    Path("results/published/table.md").write_text(head + "\n".join(md) + "\n")
    print(head + "\n".join(md))
    for k, v in out["chains"].items():
        print(k, "differs from Prague:", v["differs_from_anvil_prague"], "| from Osaka:", v["differs_from_anvil_osaka"])


if __name__ == "__main__":
    main()
