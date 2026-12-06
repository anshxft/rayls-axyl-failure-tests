"""Recomputes the article's claims from the raw files in this folder. Standard library only.
Not covered, because their files are not published (they contain the privately reported rows): the counts
"3 of 40 checks / 4 of 23 RPC calls held back" and "all 40 results the same in the second run".
Exit code 0 = every claim holds; 1 = at least one does not.
Usage: python verify_research.py [folder]        (add --sums to also check SHA256SUMS.txt)"""
import hashlib
import json
import re
import sys
from pathlib import Path

# The article's claims, written once here. The data files must reproduce each of them.
CLAIMS = {
    "rayls_mainnet": {"chain_id": 72957, "block": 15898760},
    "rayls_testnet": {"chain_id": 7295799, "block": 27191092},
    "eth_mainnet": {"chain_id": 1, "block": 26570109},
    "evm_checks": 33, "same_as_ethereum": 31, "osaka_only": ["0x100 P256VERIFY", "CLZ (Osaka)"], "usdr_checks": 4,
    "rpc": {"rpc_rayls_mainnet": 15897880, "rpc_rayls_testnet": 27189038}, "rpc_methods": 19, "rpc_failed": ["eth_getProof"],
    "tests": {"passed": 1168, "failed": 0, "suites": 101, "commit": "ed88638"}, "precompiles": 17,
    "named_suites": {"TokenFreezeManagerV1_FreezeFlow": 21, "EndpointV1_SendGating": 14,
                     "ParticipantStorageV1_Governance_Access": 18, "AuditManagerV1_AccessControl": 6},
    "deploys": {"T1": (27195659, 1), "T2": (27195664, 1), "T3": (27195669, 0)},
}


def checks(root, label):
    return {c["name"]: c["ok"] for c in json.loads((root / f"probe/results/{label}.json").read_text())["checks"]}


def verify(root):
    """Returns a list of failed claims (empty = all hold)."""
    root, bad = Path(root), []
    need = lambda ok, msg: ok or bad.append(msg)
    R = root / "probe/results"
    rows = {k: checks(root, k) for k in ("rayls_mainnet", "rayls_testnet", "eth_mainnet", "anvil_prague", "anvil_osaka")}
    evm = [n for n in rows["eth_mainnet"] if not n.startswith("USDr")]
    need(len(evm) == CLAIMS["evm_checks"], f"EVM checks: {len(evm)}")
    for k in ("rayls_mainnet", "rayls_testnet", "eth_mainnet"):
        j = json.loads((R / f"{k}.json").read_text())
        need((j["chain_id"], j["block"]) == (CLAIMS[k]["chain_id"], CLAIMS[k]["block"]), f"{k}: chain/block {j['chain_id']}/{j['block']}")
    for k in ("rayls_mainnet", "rayls_testnet"):
        need(set(evm) <= set(rows[k]), f"{k}: missing EVM rows")
        diff = sorted(n for n in evm if rows[k].get(n) != rows["eth_mainnet"][n])
        need(len(evm) - len(diff) == CLAIMS["same_as_ethereum"] and diff == CLAIMS["osaka_only"], f"{k}: differs from Ethereum on {diff}")
        need(all(rows[k].get(n) == rows["anvil_prague"][n] for n in evm), f"{k}: not identical to the Prague reference")
        usdr = [v for n, v in rows[k].items() if n.startswith("USDr")]
        need(len(usdr) == CLAIMS["usdr_checks"] and all(usdr), f"{k}: USDr {sum(usdr)}/{len(usdr)}")
    need(all(rows["eth_mainnet"][n] == rows["anvil_osaka"][n] for n in evm), "Ethereum mainnet not identical to the Osaka reference")
    ref_diff = sorted(n for n in evm if rows["anvil_prague"][n] != rows["anvil_osaka"][n])
    need(ref_diff == CLAIMS["osaka_only"], f"Prague vs Osaka references differ on {ref_diff}")

    for k, block in CLAIMS["rpc"].items():
        j = json.loads((R / f"{k}.json").read_text())
        failed = [m["method"] for m in j["methods"] if not m["ok"]]
        need(j["block"] == block and len(j["methods"]) == CLAIMS["rpc_methods"] and failed == CLAIMS["rpc_failed"],
             f"{k}: block {j['block']}, {len(j['methods'])} methods, failed {failed}")

    t = json.loads((root / "figs/tests.json").read_text())
    c = CLAIMS["tests"]
    need((t["passed"], t["failed"], t["files"], t["commit"]) == (c["passed"], c["failed"], c["suites"], c["commit"]), f"tests.json {t['passed']}/{t['failed']}/{t['files']}")
    log = (root / "research/forge_test.log").read_text("utf-8", errors="replace")
    suites = [tuple(map(int, s)) for s in re.findall(r"Suite result: \w+\. (\d+) passed; (\d+) failed", log)]
    got = (len(suites), sum(p for p, _ in suites), sum(f for _, f in suites))
    need(got == (c["suites"], c["passed"], c["failed"]), f"forge log: {got}")
    per = re.findall(r"Ran \d+ tests? for src/test/unit/([\w-]+)/(\S+?):\w+\n.*?Suite result: \w+\. (\d+) passed; (\d+) failed", log, re.S)
    areas = {}
    for area, _, p, f in per:
        a = areas.setdefault(area, [0, 0, 0])
        a[0], a[1], a[2] = a[0] + int(p), a[1] + int(f), a[2] + 1
    need(areas == {a["area"]: [a["passed"], a["failed"], a["files"]] for a in t["areas"]}, "tests.json areas differ from the log")
    for stem, n in CLAIMS["named_suites"].items():
        found = [int(p) for _, path, p, _ in per if stem in path]
        need(found == [n], f"suite {stem}: {found}")
    need(all(len([n for n in rows[k] if n.startswith("0x") and not n.startswith("0x100") and rows[k][n]]) == CLAIMS["precompiles"]
             for k in ("rayls_mainnet", "rayls_testnet")), "precompiles passing on Rayls")

    d = json.loads((R / "testnet_deploys.json").read_text())
    need(d["chain_id"] == CLAIMS["rayls_testnet"]["chain_id"], "deploys not on Rayls testnet")
    by = {x["name"][:2]: x for x in d["trials"]}
    for k, (block, status) in CLAIMS["deploys"].items():
        need(k in by and (by[k]["block"], by[k]["status"]) == (block, status), f"{k}: block/status {by.get(k, {}).get('block')}/{by.get(k, {}).get('status')}")
    if "T1" in by:
        t1 = by["T1"].get("checks", {})
        need(len(t1) == 33 and all(rows["rayls_testnet"].get(n) == v for n, v in t1.items()), "T1: on-chain results differ from eth_call")
    if "T2" in by and "T3" in by:
        need(by["T2"]["code_size"] == 24576 and by["T3"]["code_size"] == 0 and by["T3"]["contract"] is None, "T2/T3: code sizes")
    return bad


def check_sums(root):
    root, bad = Path(root), []
    for line in (root / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            bad.append(f"checksum: {name}")
    return bad


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--sums"]
    folder = Path(args[0]) if args else Path(__file__).parent
    failures = verify(folder) + (check_sums(folder) if "--sums" in sys.argv else [])
    for f in failures:
        print("FAIL", f)
    print("all claims hold" if not failures else f"{len(failures)} claim(s) failed")
    sys.exit(1 if failures else 0)
