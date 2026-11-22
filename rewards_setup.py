"""Gives the local lab the reward settings mainnet reads today: 18% target APY and a funded RLS accumulator.
Local genesis ships with APY 0 and an empty accumulator, so no rewards flow. Usage: python rewards_setup.py [apy_bps] [fund_rls]"""
import os, subprocess, sys
import harness as H

RPC = "http://127.0.0.1:8545"
DIST = "0x07e17e17e17e17e17e17e17e17e17e17e17e17e5"
RLS = "0x07e17e17e17e17e17e17e17e17e17e17e17e17eA"
ACC = "0x07e17e17e17e17e17e17e17e17e17e17e17e17ec"
KEY_ARGS = ["--private-key", H.KEY["private_key"]]  # local test key, passed to cast only, never printed


def send(to, sig, *args):
    p = subprocess.run(["cast", "send", to, sig, *map(str, args), "--rpc-url", RPC, "--json", *KEY_ARGS], capture_output=True, text=True)
    ok = p.returncode == 0 and '"status":"0x1"' in p.stdout.replace(" ", "")
    print(("ok  " if ok else "FAIL"), sig, *args[:1], "" if ok else p.stderr.strip()[-160:])
    if not ok:
        sys.exit(1)


def call(to, sig, *args):
    return subprocess.run(["cast", "call", to, sig, *map(str, args), "--rpc-url", RPC], capture_output=True, text=True).stdout.strip()


def setup(apy_bps=1800, fund_rls=2_000_000):
    me, wei = H.KEY["address"], fund_rls * 10**18
    send(RLS, "mint(address,uint256)", me, wei)
    send(RLS, "approve(address,uint256)", ACC, wei)
    send(ACC, "deposit(uint256)", wei)
    send(DIST, "setTargetApyBps(uint256)", apy_bps)
    print("targetApyBps", call(DIST, "targetApyBps()(uint256)"), "| accumulator RLS", call(RLS, "balanceOf(address)(uint256)", ACC))


if __name__ == "__main__":
    setup(*map(int, sys.argv[1:3]))
