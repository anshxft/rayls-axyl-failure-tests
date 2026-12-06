"""Groups the published probe rows per chain, for figures and the article.
Every count printed here comes from probe/results/*.json. Usage: python group_rows.py -> figs/groups.json"""
import json
from pathlib import Path

RES = Path(__file__).resolve().parent.parent / "probe" / "results"
RUNS = {"eth_mainnet": "Ethereum mainnet", "rayls_mainnet": "Rayls mainnet",
        "rayls_testnet": "Rayls testnet"}
GROUPS = [  # (label, predicate on row name)
    ("Precompiles 0x01–0x11 (incl. KZG, BLS12-381)", lambda n: n.startswith("0x") and not n.startswith("0x100")),
    ("Shanghai + Cancun opcodes (PUSH0, TSTORE, MCOPY, BLOBHASH, BLOBBASEFEE)",
     lambda n: n.split(" ")[0] in ("PUSH0", "TSTORE/TLOAD", "MCOPY", "BLOBHASH", "BLOBBASEFEE")),
    ("Block context opcodes (BASEFEE, CHAINID, PREVRANDAO, COINBASE, GASLIMIT)",
     lambda n: n in ("BASEFEE", "CHAINID", "PREVRANDAO", "COINBASE", "GASLIMIT")),
    ("24,576-byte contract deploys", lambda n: n == "CREATE with 24576-byte runtime"),
    ("24,577 / 32,768 / 49,152-byte contracts rejected (EIP-170)", lambda n: n.startswith("CREATE with") and n != "CREATE with 24576-byte runtime"),
    ("Osaka additions: P256VERIFY (0x100), CLZ", lambda n: n.startswith("0x100") or n.startswith("CLZ")),
    ("USDr gas token readable as ERC-20 at 0x…0400", lambda n: n.startswith("USDr")),
]


def main():
    out = {"runs": {}, "groups": [g[0] for g in GROUPS]}
    for label, name in RUNS.items():
        j = json.loads((RES / f"{label}.json").read_text())
        rows = {c["name"]: c["ok"] for c in j["checks"]}
        cells = []
        for g, pred in GROUPS:
            names = [n for n in rows if pred(n)]
            ok = sum(rows[n] for n in names)
            if g.startswith("24,577"):  # a rejection is the expected, Ethereum-like result
                ok = sum(not rows[n] for n in names)
            cells.append([ok, len(names)])
        assert sum(c[1] for c in cells) == len(rows), f"{label}: every row in exactly one group"
        out["runs"][label] = {"name": name, "chain_id": j["chain_id"], "block": j["block"],
                              "client": j["client"].split(" ")[0], "utc": j["utc"], "cells": cells,
                              "rows_total": len(rows)}
    Path(__file__).with_name("groups.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for r in out["runs"].values():
        print(r["name"], r["block"], r["client"], r["cells"], r["rows_total"])


if __name__ == "__main__":
    main()
