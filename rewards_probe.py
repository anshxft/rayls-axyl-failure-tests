"""Reads reward state from the local Axyl system contracts (read-only). Usage: python rewards_probe.py [rpc]"""
import json, subprocess, sys

RPC = "http://127.0.0.1:8545"
REG = "0x07e17e17e17e17e17e17e17e17e17e17e17e17e1"
DIST = "0x07e17e17e17e17e17e17e17e17e17e17e17e17e5"


def call(to, sig, *args, block=None):
    cmd = ["cast", "call", to, sig, *map(str, args), "--rpc-url", RPC] + (["--block", str(block)] if block is not None else [])
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        return "ERR " + (p.stderr.strip().splitlines() or ["?"])[-1][:120]
    return p.stdout.strip()


def num(s):
    return int(s.split()[0]) if s and not s.startswith("ERR") else s


def snapshot(block=None):
    epoch = num(call(REG, "getCurrentEpoch()(uint32)", block=block))
    info = call(REG, "getCurrentEpochInfo()((address[],uint64,uint32,uint8))", block=block)
    committee = info[info.index("[") + 1:info.index("]")].replace(" ", "").split(",")
    w = call(REG, "getEpochPerformanceWeights()((address[],uint256[],uint256))", block=block)
    vals = {}
    for v in committee:
        vals[v] = {
            "registry_rewards": num(call(REG, "getRewards(address)(uint256)", v, block=block)),
            "pending_rewards": num(call(DIST, "getPendingRewards(address)(uint256)", v, block=block)),
            "balance_breakdown": call(REG, "getBalanceBreakdown(address)(uint256,uint256,uint256)", v, block=block).split("\n"),
        }
    return {"block": block, "epoch": epoch, "epoch_info": info, "weights": w, "total_pending": num(call(DIST, "totalPendingRewards()(uint256)", block=block)), "validators": vals}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        RPC = sys.argv[1]
    print(json.dumps(snapshot(), indent=1))
