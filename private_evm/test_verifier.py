"""Negative tests: the verifier must accept the real data and reject 8 deliberately altered copies.
Each test changes one thing in a temporary copy, never the files themselves. Usage: python test_verifier.py"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from verify_research import verify

HERE = Path(__file__).parent


def edit_json(root, rel, fn):
    p = root / rel
    j = json.loads(p.read_text())
    fn(j)
    p.write_text(json.dumps(j))


def set_check(name, value):
    def fn(j):
        next(c for c in j["checks"] if c["name"] == name)["ok"] = value
    return fn


def drop_first_usdr(j):
    first = next(c["name"] for c in j["checks"] if c["name"].startswith("USDr"))
    j["checks"] = [c for c in j["checks"] if c["name"] != first]


TAMPERS = {
    "Rayls mainnet CLZ flipped to pass": ("probe/results/rayls_mainnet.json", set_check("CLZ (Osaka)", True)),
    "Rayls testnet block number changed": ("probe/results/rayls_testnet.json", lambda j: j.update(block=j["block"] + 1)),
    "one USDr check removed": ("probe/results/rayls_mainnet.json", drop_first_usdr),
    "eth_getProof marked as answered": ("probe/results/rpc_rayls_mainnet.json",
                                        lambda j: [m.update(ok=True) for m in j["methods"] if m["method"] == "eth_getProof"]),
    "test count inflated": ("figs/tests.json", lambda j: j.update(passed=j["passed"] + 1)),
    "24,577-byte deploy marked successful": ("probe/results/testnet_deploys.json", lambda j: j["trials"][2].update(status=1)),
    "on-chain probe result changed": ("probe/results/testnet_deploys.json",
                                      lambda j: j["trials"][0]["checks"].update({"PUSH0": False})),
    "Prague reference altered": ("probe/results/anvil_prague.json", set_check("0x100 P256VERIFY", True)),
}


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for d in ("probe/results", "figs", "research"):
            shutil.copytree(HERE / d, self.tmp / d)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_real_data_passes(self):
        self.assertEqual(verify(self.tmp), [])


def make(name, rel, fn):
    def test(self):
        edit_json(self.tmp, rel, fn)
        self.assertNotEqual(verify(self.tmp), [], f"verifier accepted: {name}")
    test.__doc__ = name
    return test


for i, (name, (rel, fn)) in enumerate(TAMPERS.items(), 1):
    setattr(VerifierTests, f"test_tamper_{i}", make(name, rel, fn))

if __name__ == "__main__":
    unittest.main(verbosity=2)
