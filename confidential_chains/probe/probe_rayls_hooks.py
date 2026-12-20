"""Read-only: what compliance hooks does the Enygma Public UserRegistry expose on the Rayls testnet?
Uses view calls only. Output: results/rayls_hooks.json     Usage: python probe_rayls_hooks.py
"""
import json, time
from web3 import Web3

RPC = "https://testnet-rpc.rayls.com"
REGISTRY = "0xa473291ffb33e2276f364fae169f03c4406719e9"


def main():
    w = Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 90}))
    reg = w.eth.contract(address=Web3.to_checksum_address(REGISTRY), abi=json.load(open("registry_abi.json")))
    f = reg.functions
    auditors = f.getAuditorAccounts().call()
    out = {"chain": "Rayls testnet (Enygma Public)", "rpc": RPC, "registry": REGISTRY,
           "head_block": w.eth.block_number, "taken_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
           "registry_code_bytes": len(w.eth.get_code(Web3.to_checksum_address(REGISTRY))),
           "registered_users": f.getUserCount().call(),
           "registration_fee": f.registrationFee().call(),
           "auditor_accounts": len(auditors),
           "auditor_public_key_set": any(int(x) != 0 for x in f.auditorPublicKey().call()),
           "is_auditor_of_first_listed": (f.isAuditor(auditors[0]).call() if auditors else None),
           "registry_functions_for_compliance": sorted(a["name"] for a in reg.abi if a["type"] == "function" and any(k in a["name"] for k in ("uditor", "register", "Register")))}
    json.dump(out, open("results/rayls_hooks.json", "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
