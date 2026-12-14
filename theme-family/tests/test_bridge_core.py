"""Bridge production classes: prices, identity, fields, tokens, uploads, replay, entitlements, adapters."""
import json
import subprocess
import unittest

from helpers import ROOT


class BridgeCore(unittest.TestCase):
    def test_php_unit_suite(self):
        res = subprocess.run(["php", str(ROOT / "tests" / "php" / "unit.php")], capture_output=True, text=True, timeout=60)
        self.assertEqual(res.stderr.strip(), "")
        out = json.loads(res.stdout)
        self.assertEqual(out["failures"], [])
        self.assertGreaterEqual(out["pass"], 70)


if __name__ == "__main__":
    unittest.main()
