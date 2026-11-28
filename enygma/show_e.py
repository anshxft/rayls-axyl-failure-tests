"""Short, readable printouts of the Enygma Public checks, for the video and the README.
  python show_e.py tx         public send vs shielded send, read live from the testnet RPC
  python show_e.py scan       summary of every relayed tx (from scan_relay.py + analyze_scan.py)
  python show_e.py registry   auditor key copies in the UserRegistry, read live
  python show_e.py contracts  freeze / pause / upgrade check of the verified source (contracts_check.json)
"""
import json
import sys

from web3 import Web3

RPC = "https://testnet-rpc.rayls.com"
ALANXFT, IHOR, ALANTEST2 = ("4463bea952b7399b5984cc4b0f1198bf22583324", "0d3654e9c8382a63a4c78b8d8193f38671121a7b",
                            "4dd68cb50b9bb58dbf8dff0dda7fd217dcadf58c")
TXS = [  # label, hash, sender, recipient, amount in USDr
    ("public send   1.25 USDr", "0x81b677f44d026d26205156c02ce4eb7e36ba225a48e92fc0ba7a0e24474070ab", ALANXFT, IHOR, 1.25),
    ("shielded send 2.4 USDr ", "0x6b92b077438d36a1a640f8e4016fab9cf5f6207807712da43cb496d2d5cf5aab", ALANTEST2, ALANXFT, 2.4)]
w3 = lambda: Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 90}))
yn = lambda b: "FOUND" if b else "not found"


def tx():
    w = w3()
    for name, h, frm, to, amount in TXS:
        t = w.eth.get_transaction(h)
        inp = t["input"].hex().lower()
        print(f"{name}  {h[:10]}...{h[-6:]}")
        print(f"   sent by          relayer {t['from'][:6]}...{t['from'][-4:]}")
        print(f"   sender address   {yn(frm in inp)}")
        print(f"   recipient addr   {yn(to in inp)}")
        print(f"   amount           {yn(format(round(amount * 10**18), 'x') in inp)}\n")


def scan():
    s = json.load(open("scan_summary.json"))
    k = s["kinds"]
    print(f"relayed txs read       {s['relayed_txs_ok']}   (blocks {s['blocks'][0]:,} - {s['blocks'][1]:,})")
    print(f"sent by a user         {s['tx_senders_that_are_registered_users']}   (all by 1 relayer address)")
    for name in ["shield", "unshield", "shielded payment", "register", "swap or DvP"]:
        print(f"  {name:<20} {k.get(name, 0)}")
    print(f"\nshielded payments      {s['shielded_payments']}")
    print(f"  with a user address in input      {s['shielded_with_user_address_in_input']}   (searched all 551 users)")
    print(f"  with a user address in transfers  {s['shielded_with_user_in_transfers']}")


def registry():
    w = w3()
    reg = w.eth.contract(address=Web3.to_checksum_address("0xa473291ffb33e2276f364fae169f03c4406719e9"),
                         abi=json.load(open("registry_abi.json")))
    users = reg.functions.getAllUsers().call()
    lens = []
    for i in range(0, len(users), 50):
        with w.batch_requests() as b:
            for u in users[i:i + 50]:
                b.add(reg.functions.getAuditCiphertexts(u))
            lens += [len(a) for a, _ in b.execute()]
    print(f"registered accounts                 {len(users)}")
    print(f"with an auditor copy of view key    {sum(1 for x in lens if x)}")
    print(f"copy size (ML-KEM-768 ciphertext)   {sorted(set(lens))} bytes")
    print(f"auditor public key                  {len(reg.functions.auditorPublicKey().call())} bytes")
    print(f"auditor accounts                    {len(reg.functions.getAuditorAccounts().call())}")


def contracts():
    c = json.load(open("contracts_check.json"))
    for name, d in c.items():
        if not d["write_functions"]:
            continue
        print(f"{name:<22} freeze/pause/blacklist: {'FOUND' if d['freeze_words_in_source_or_abi'] else 'none'}")
    print("\nlockCoin / nullifyCoin    onlyRole(DvpRole), need the note's nullifier")
    print("upgrade (_authorizeUpgrade) onlyRole(ownerRole) = OwnerMultisig, 2 confirmations")


if __name__ == "__main__":
    {"tx": tx, "scan": scan, "registry": registry, "contracts": contracts}[sys.argv[1]]()
