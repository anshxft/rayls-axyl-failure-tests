"""Real-transaction trials on Rayls TESTNET (never mainnet). Three contract deployments, each with a receipt:
  T1  the probe contract itself: its constructor runs every check inside a mined transaction and the
      encoded results become the contract's code, readable afterwards with eth_getCode
  T2  a contract with a 24,576-byte runtime (EIP-170 maximum): expected to deploy
  T3  a contract with a 24,577-byte runtime: expected to fail (receipt status 0)
Usage: python deploy_trials.py <key_json> [rpc_url]  -> results/testnet_deploys.json
The key file is read in memory only; its private key is never printed or saved."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from eth_abi import decode
from eth_account import Account
from web3 import Web3

RPC = "https://testnet-rpc.rayls.com"
TESTNET_CHAIN_ID = 7295799


def runtime_of(n):
    """Initcode that returns n zero bytes as runtime: PUSH3 n, PUSH1 0, RETURN."""
    return "0x62" + f"{n:06x}" + "6000f3"


def send(w, acct, data, gas):
    tx = {"from": acct.address, "data": data, "gas": gas, "gasPrice": w.eth.gas_price,
          "nonce": w.eth.get_transaction_count(acct.address), "chainId": w.eth.chain_id}
    h = w.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction)
    return w.eth.wait_for_transaction_receipt(h, timeout=180)


def main(key_file, url=RPC):
    w = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 60}))
    assert w.eth.chain_id == TESTNET_CHAIN_ID, "testnet only"
    acct = Account.from_key(json.loads(Path(key_file).read_text())["data"][0]["private_key"])
    probe = json.loads(Path("out/Probe.sol/Probe.json").read_text())["bytecode"]["object"]
    trials = [("T1 probe contract deployed for real", probe, None),
              ("T2 24,576-byte runtime", runtime_of(24576), True),
              ("T3 24,577-byte runtime", runtime_of(24577), False)]
    out = {"chain_id": w.eth.chain_id, "rpc": url, "from": acct.address,
           "client": w.provider.make_request("web3_clientVersion", []).get("result"),
           "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "trials": []}
    for name, data, expect in trials:
        gas = 12_000_000 if expect is not False else 6_000_000  # a failed deploy burns its whole gas limit
        r = send(w, acct, data, gas)
        addr = r.contractAddress if r.status == 1 else None
        code = w.eth.get_code(addr, r.blockNumber) if addr else b""
        t = {"name": name, "tx": r.transactionHash.hex(), "block": r.blockNumber,
             "block_hash": r.blockHash.hex(), "status": r.status, "gas_used": r.gasUsed,
             "contract": addr, "code_size": len(code), "expected_deploy": expect}
        if name.startswith("T1") and code:
            names, oks, _, _ = decode(["string[]", "bool[]", "uint256[]", "bytes[]"], code)
            t["checks"] = {n: ok for n, ok in zip(names, oks)}
        out["trials"].append(t)
        print(f"{name}: status {r.status} block {r.blockNumber} gas {r.gasUsed} code {len(code)} tx {t['tx']}")
    Path("results/testnet_deploys.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
