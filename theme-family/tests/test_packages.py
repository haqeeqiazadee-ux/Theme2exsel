"""Packages: build is deterministic and verify_packages passes on the built dist/."""
import subprocess
import sys
import unittest

from helpers import ROOT


class Packages(unittest.TestCase):
    def test_build_and_verify(self):
        before = (ROOT / "dist" / "SHA256SUMS").read_text() if (ROOT / "dist" / "SHA256SUMS").exists() else None
        b = subprocess.run([sys.executable, str(ROOT / "tools" / "build_packages.py"), "--all"], capture_output=True, text=True)
        self.assertEqual(b.returncode, 0, b.stdout + b.stderr)
        v = subprocess.run([sys.executable, str(ROOT / "tools" / "verify_packages.py"), "--all"], capture_output=True, text=True)
        self.assertEqual(v.returncode, 0, v.stdout)
        after = (ROOT / "dist" / "SHA256SUMS").read_text()
        if before is not None:
            self.assertEqual(before, after, "rebuild from unchanged sources must produce identical checksums")


if __name__ == "__main__":
    unittest.main()
