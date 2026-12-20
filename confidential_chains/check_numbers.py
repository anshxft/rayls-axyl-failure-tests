"""Checks every measured claim in the article against the stored results/. Usage: python check_numbers.py"""
import json
from pathlib import Path

R = Path(__file__).parent / "results"
load = lambda n: json.loads((R / n).read_text(encoding="utf-8"))
Z, ZA, S, RS, RH = load("zama_cusdt.json"), load("zama_all.json"), load("sapphire.json"), load("rayls_summary.json"), load("rayls_hooks.json")
INC = load("inco.json")
IW = INC["wrappers"][0]
IT = IW["gas_by_function"]["confidentialTransfer(address,bytes)"]
bad = []


def check(name, ok):
    print("OK  " if ok else "FAIL", name)
    if not ok:
        bad.append(name)


g = Z["gas_by_function"]
check("zama: 408 events over 80,040 blocks", Z["sample_events"] == 408 and Z["log_blocks_scanned"] == 80040)
check("zama: amount is full-width handle in 408 of 408", Z["amount_topics_full_width"] == 408 and Z["amount_topics_small_integer"] == 0)
check("zama: sender and receiver indexed in every event", Z["from_to_visible_in_every_event"])
check("zama: public inferred supply 3,928,712.85 cUSDT", round(Z["inferred_total_supply_public"] / 10 ** Z["decimals"], 2) == 3928712.85)
check("zama: median gas 568,211 (n=18) and 3,330,952 (n=17)",
      (g["confidentialTransfer(address,bytes32,bytes)"]["median"], g["confidentialTransfer(address,bytes32,bytes)"]["n"],
       g["confidentialTransferAndCall(address,bytes32,bytes,bytes)"]["median"], g["confidentialTransferAndCall(address,bytes32,bytes,bytes)"]["n"]) == (568211, 18, 3330952, 17))
check("zama: owner is the protocol DAO address in Zama's registry", Z["owner"].lower() == "0xb6d69d5f334d8b97b194617b53c6ab62f8681ef3" and "0xB6D69D5F334d8B97B194617B53c6aB62f8681Ef3".lower() in Path(__file__).parent.joinpath("probe/zama_registry_mainnet.md").read_text(encoding="utf-8").lower())
check("zama: 33 wrappers, 0 with observer, 0 paused", (ZA["wrappers"], ZA["with_observer"], ZA["paused"], ZA["unreadable"]) == (33, 0, 0, 0))
check("sapphire: 44 txs in 6000 blocks (9.7 h), 42 with calldata, 13 encrypted, 29 plain",
      (S["txs"], S["blocks_read"], S["window_hours"], S["txs_with_calldata"], S["txs_with_encrypted_envelope"], S["txs_with_plain_calldata"]) == (44, 6000, 9.7, 42, 13, 29))
check("sapphire: 10 of 13 encrypted calls emitted logs, median gas 167,854",
      (S["envelope_txs_emitting_logs"], S["envelope_receipts_checked"], S["envelope_gas_median"]) == (10, 13, 167854))
check("rayls: 31 txs, one sender, none a registered user", RS["relayed_txs_ok"] == 31 and RS["distinct_tx_senders"] == 1 and RS["tx_senders_that_are_registered_users"] == 0)
check("rayls: blocks 29,130,406 to 29,391,918", RS["blocks"] == [29130406, 29391918])
check("rayls: 5 shielded payments, none with a user sender, address in input or transfers",
      (RS["shielded_payments"], RS["shielded_sent_by_user"], RS["shielded_with_user_address_in_input"], RS["shielded_with_user_in_transfers"]) == (5, 0, 0, 0))
check("rayls: 10 shield and 11 unshield events public", (RS["shield_events_public"], RS["unshield_events_public"]) == (10, 11))
check("rayls: median gas 2,043,023 shielded payment, 1,228,260 public send",
      (RS["gas_by_kind"]["shielded payment"]["median"], RS["gas_by_kind"]["public send"]["median"]) == (2043023, 1228260))
check("rayls registry: 597 users, 7 auditor accounts, auditor key set", (RH["registered_users"], RH["auditor_accounts"], RH["auditor_public_key_set"]) == (597, 7, True))
check("inco: factory from @inco/ctoken, wrapper matches, cUSDC on Base USDC",
      INC["factory"] == "0x6f9a0ECD77C3Dade8Dc14a507cAbABFD746575f8" and IW["wrapper_factory_matches"] and IW["underlying"] == "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913")
check("inco: 25 events over 800,040 blocks, amount is a handle in 25 of 25, parties indexed",
      (IW["sample_events"], IW["log_blocks_scanned"], IW["amount_topics_full_width"], IW["amount_topics_small_integer"], IW["from_to_visible_in_every_event"]) == (25, 800040, 25, 0, True))
check("inco: public inferred supply 81.85 cUSDC; cWETH wrapper has 0 events", round(IW["inferred_total_supply_public"] / 10 ** IW["decimals"], 2) == 81.85 and INC["wrappers"][1]["sample_events"] == 0)
check("inco: confidentialTransfer median gas 496,300 (n=12)", (IT["median"], IT["n"]) == (496300, 12))
check("inco: every one of the 12 transfers sent 1,000,000,000,000 wei as value", IW["value_wei_by_function"]["confidentialTransfer(address,bytes)"] == [1000000000000])
check("inco: block list enforced, factory not paused, owner is a contract", INC["blocklist_enforced"] and not INC["factory_paused"] and INC["factory_owner_is_contract"])
print("all measured claims hold" if not bad else f"{len(bad)} FAILED")
raise SystemExit(bool(bad))
