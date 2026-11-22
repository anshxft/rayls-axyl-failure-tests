"""Read-only: waits for the next Rayls mainnet epoch close and records each validator's pending-reward change
across it, next to the performance weights. The public RPC prunes old state, so this has to run live.
Usage: python mainnet_epoch_watch.py  ->  results/mainnet_epoch_close.json"""
import json, os, time
import rewards_probe as P

P.RPC = "https://mainnet-rpc.rayls.com"
OUT = "results/mainnet_epoch_close.json"


def epoch_start(e=None):
    s = P.call(P.REG, "getEpochInfo(uint32)((address[],uint64,uint32,uint8))", e) if e is not None else P.call(P.REG, "getCurrentEpochInfo()((address[],uint64,uint32,uint8))")
    return int(s.split("], ")[1].split(",")[0].split()[0])


def state(block):
    s = P.snapshot(block)
    s["accumulator_rls"] = P.num(P.call("0x07e17e17e17e17e17e17e17e17e17e17e17e17eA", "balanceOf(address)(uint256)", "0x07e17e17e17e17e17e17e17e17e17e17e17e17ec", block=block))
    s["pool_rls"] = P.num(P.call("0x07e17e17e17e17e17e17e17e17e17e17e17e17eA", "balanceOf(address)(uint256)", "0x07e17e17e17e17e17e17e17e17e17e17e17e17e2", block=block))
    s["block_timestamp"] = int(os.popen(f"cast block {block} -f timestamp --rpc-url {P.RPC}").read().strip() or 0)
    return s


def main():
    e0 = P.num(P.call(P.REG, "getCurrentEpoch()(uint32)"))
    print("watching mainnet, current epoch", e0, flush=True)
    while True:
        try:
            e = P.num(P.call(P.REG, "getCurrentEpoch()(uint32)"))
            if isinstance(e, int) and e > e0:
                break
        except Exception as ex:  # transient RPC failure: keep waiting
            print("rpc error", ex, flush=True)
        time.sleep(30)
    b = epoch_start()
    print("epoch", e, "started at block", b, flush=True)
    close = b - 1  # rewards are paid in the last block of the closing epoch
    rec = {"closed_epoch": e0, "new_epoch": e, "new_epoch_start_block": b, "close_block": close,
           "before": state(close - 1), "at": state(close), "after": state(b + 3)}
    os.makedirs("results", exist_ok=True)
    json.dump(rec, open(OUT, "w"), indent=1)
    print("saved", OUT, flush=True)


if __name__ == "__main__":
    main()
