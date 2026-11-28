"""Onchain check + timings of the 6 shielded USDr payments @alantest2 -> @alanxft (28 Nov 2026).
Wallet-side timings (ms after clicking Send) were logged in the page by a MutationObserver on the status line.
Writes bench_usdr.json. Usage: python bench_usdr.py"""
import json
import statistics as st
from web3 import Web3

w = Web3(Web3.HTTPProvider("https://testnet-rpc.rayls.com", request_kwargs={"timeout": 90}))
A, B = "4dd68cb50b9bb58dbf8dff0dda7fd217dcadf58c", "4463bea952b7399b5984cc4b0f1198bf22583324"
USDR = "0x0000000000000000000000000000000000000400"
T = "ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
PAY = [  # amount, hash, proof_s (wallet), timings ms after click: approved, proof_start, sent, done
    (2.4, "0x6b92b077438d36a1a640f8e4016fab9cf5f6207807712da43cb496d2d5cf5aab", 5.3, None),
    (0.11, "0x898d06d8b481ba1a690be7aa80ccafb0449e13b9eaa65851b1f93885c81ed4fd", 5.2, None),
    (0.12, "0x414a6c9efd8f1c396445219f98862ecb5f711767e7215c2bf2baaddb3cfbeee9", None, None),
    (0.13, "0x4b187226b2c5524bbd6c3be044d51140b241b1b6c6bd1c53dc74479ad22e6288", 4.3, (25226, 28982, 43820, 46165)),
    (0.14, "0xf184d0894779eb1e6aae8805727ef85bcd16ac227fa0a085ca85145ca5c4bf40", 4.9, (76494, 80359, 86845, 89314)),
    (0.15, "0xe0dbc11606443aaaa517db78a79e64ef4e7f86e735b31d28f3c62bfca0931801", 3.9, (101212, 105531, 111077, 113530)),
]
rows = []
for amt, h, proof, tm in PAY:
    tx, rc = w.eth.get_transaction(h), w.eth.get_transaction_receipt(h)
    inp = tx["input"].hex().lower()
    usdr_moves = [l for l in rc["logs"] if l["address"].lower() == USDR and l["topics"] and l["topics"][0].hex().endswith(T)]
    row = {"amount_usdr": amt, "hash": h, "block": rc["blockNumber"], "status": rc["status"], "tx_from": tx["from"],
           "gas_used": rc["gasUsed"], "sender_in_input": A in inp, "recipient_in_input": B in inp,
           "amount_in_input": format(round(amt * 10**18), "x") in inp, "usdr_transfer_events": len(usdr_moves),
           "proof_s": proof}
    if tm:
        row |= {"approve_to_done_s": round((tm[3] - tm[0]) / 1000, 1), "sent_to_done_s": round((tm[3] - tm[2]) / 1000, 1)}
    rows.append(row)
    print(row)
ok = [r for r in rows if r["status"] == 1]
summary = {"payments": len(rows), "succeeded": len(ok),
           "with_sender_recipient_or_amount_in_input": sum(r["sender_in_input"] or r["recipient_in_input"] or r["amount_in_input"] for r in rows),
           "with_any_usdr_transfer_event": sum(1 for r in rows if r["usdr_transfer_events"]),
           "gas_median": int(st.median(r["gas_used"] for r in rows)), "gas_min": min(r["gas_used"] for r in rows), "gas_max": max(r["gas_used"] for r in rows),
           "proof_s": [r["proof_s"] for r in rows if r["proof_s"]],
           "approve_to_done_s": [r["approve_to_done_s"] for r in rows if "approve_to_done_s" in r],
           "sent_to_done_s": [r["sent_to_done_s"] for r in rows if "sent_to_done_s" in r],
           "fee_rls_each": 152.94}
json.dump({"summary": summary, "rows": rows}, open("bench_usdr.json", "w"), indent=1)
print(json.dumps(summary, indent=1))
