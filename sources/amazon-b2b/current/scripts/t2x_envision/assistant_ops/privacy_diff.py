"""Show what the privacy notice update removes and adds (line level)."""
import difflib
from pathlib import Path

D = Path("S:/q/envision-widget")
a = (D / "privacy_live_before.html").read_bytes().decode("utf-8").splitlines()
b = (D / "privacy_live_after.html").read_bytes().decode("utf-8").splitlines()
d = [x for x in difflib.unified_diff(a, b, lineterm="", n=0) if not x.startswith(("---", "+++", "@@"))]
print(len([x for x in d if x.startswith("+")]), "lines added;", len([x for x in d if x.startswith("-")]), "lines removed")
for x in d:
    if x.startswith("-"):
        print(x[:200].encode("ascii", "replace").decode())
