"""Prints reward facts in plain numbers, for the video and for readers to rerun.
  python rewards_show.py mainnet   read-only: settings, last epoch's lead rounds, whether the live distributor reads weights
  python rewards_show.py local     the last closed epoch on the local lab: each validator's reward and hybrid weight"""
import re, subprocess, sys
import rewards_probe as P

SEL = "01b0d022"  # getEpochPerformanceWeights()
IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"


def cast(*a):
    return subprocess.run(["cast", *a, "--rpc-url", P.RPC], capture_output=True, text=True).stdout.strip()


def weights(block=None):
    s = re.sub(r" \[[0-9.]+e[0-9]+\]", "", P.call(P.REG, "getEpochPerformanceWeights()((address[],uint256[],uint256))", block=block))
    m = re.fullmatch(r"\(\[(.*?)\], \[(.*?)\], (\d+)\)", s)
    return dict(zip([a.strip() for a in m.group(1).split(",")], map(int, m.group(2).split(",")))), int(m.group(3))


def mainnet():
    P.RPC = "https://mainnet-rpc.rayls.com"
    e = P.num(P.call(P.REG, "getCurrentEpoch()(uint32)"))
    secs = int(P.call(P.REG, "getCurrentEpochInfo()((address[],uint64,uint32,uint8))").split(", ")[-2].split()[0])
    print(f"epoch {e}, length {secs // 3600} h, target APY {int(P.num(P.call(P.DIST, 'targetApyBps()(uint256)'))) / 100:.0f}%")
    w, W = weights()
    stake = 5_000_000 * 10**18
    print(f"last epoch's weights = stake x rounds led ({W // stake:,} rounds in total):")
    for a, x in w.items():
        print(f"  {a[:6]}..{a[-4:]}  led {x // stake:>6,} rounds  ({100 * x / W:5.2f}% of weight)")
    impl = "0x" + cast("storage", P.DIST, IMPL_SLOT)[-40:]
    code = cast("code", impl)
    print(f"RewardDistributor implementation {impl[:6]}..{impl[-4:]}: {len(code) // 2 - 1:,} bytes, reads performance weights: {SEL in code}")


def local():
    e = P.num(P.call(P.REG, "getCurrentEpoch()(uint32)"))
    b1 = int(P.call(P.REG, "getEpochInfo(uint32)((address[],uint64,uint32,uint8))", e).split("], ")[1].split(",")[0].split()[0])
    b0 = int(P.call(P.REG, "getEpochInfo(uint32)((address[],uint64,uint32,uint8))", e - 1).split("], ")[1].split(",")[0].split()[0])
    w, W = weights(b1)
    import faults as F
    addrs = [l.split()[1].strip('"') for l in F.ctl("addr").splitlines() if l.strip()]
    print(f"epoch {e - 1} (blocks {b0}-{b1}), hybrid weights set at its close:")
    for i, a in enumerate(addrs):
        r = P.num(P.call(P.DIST, "getPendingRewards(address)(uint256)", a, block=b1)) - P.num(P.call(P.DIST, "getPendingRewards(address)(uint256)", a, block=b0))
        wa = next((v for k, v in w.items() if k.lower() == a.lower()), 0)
        print(f"  validator {i}  reward {r / 1e18:7.4f} RLS   weight {100 * wa / W:5.2f}%" + ("" if wa else "   (not in the weight list)"))


if __name__ == "__main__":
    {"mainnet": mainnet, "local": local}[sys.argv[1] if len(sys.argv) > 1 else "mainnet"]()
