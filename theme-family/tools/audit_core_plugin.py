#!/usr/bin/env python3
"""Audit the existing theme2exsel Core plugin (plugin/theme2exsel-core, 2.0.0) against the pinned
1.2.5-dev parent: which theme functions/hooks it expects that the parent does not define, and
which plugin functions would collide with parent functions. Read-only; prints a report."""
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
CORE = REPO / "plugin" / "theme2exsel-core"
PARENT = REPO / "theme-family" / "base" / "theme2exsel"

DEF = re.compile(r"^\s*function\s+&?\s*([A-Za-z0-9_]+)\s*\(", re.M)
CALL = re.compile(r"(?<![>:$\w])(theme2exsel_[a-z0-9_]+)\s*\(")
EXISTS = re.compile(r"function_exists\(\s*'(theme2exsel_[a-z0-9_]+)'")


def scan(root):
    defs, calls, guarded = set(), set(), set()
    for f in root.rglob("*.php"):
        t = f.read_text(encoding="utf-8", errors="replace")
        defs |= set(DEF.findall(t))
        calls |= set(CALL.findall(t))
        guarded |= set(EXISTS.findall(t))
    return defs, calls, guarded


def main():
    core_defs, core_calls, core_guarded = scan(CORE)
    par_defs, _, _ = scan(PARENT)
    missing = sorted(c for c in core_calls - core_defs if c not in par_defs)
    unguarded = [m for m in missing if m not in core_guarded]
    collide = sorted(core_defs & par_defs)
    header = (CORE / "theme2exsel-core.php").read_text()
    print("Core plugin version:", re.search(r"Version:\s*(\S+)", header).group(1))
    print("theme2exsel_* functions the plugin calls that neither it nor the 1.2.5-dev parent defines: %d" % len(missing))
    for m in missing:
        print("  %s%s" % (m, "" if m in core_guarded else "  (NOT function_exists-guarded)"))
    print("functions defined by both plugin and parent (fatal redeclare on activation): %d" % len(collide))
    for c in collide:
        print("  " + c)
    absent_guarded = sorted(g for g in core_guarded if g not in par_defs and g not in core_defs)
    print("theme functions the plugin probes with function_exists that the 1.2.5-dev parent lacks (plugin silently degrades): %d" % len(absent_guarded))
    for g in absent_guarded:
        print("  " + g)
    verdict = "NOT VERIFIED COMPATIBLE" if (unguarded or collide) else ("no static conflict found (%d probed theme functions absent); the plugin was built and tested with the held 2.0.0 theme and overlaps parent features (SEO, consent, checkout), so activation still needs a WordPress runtime test" % len(absent_guarded))
    print("verdict:", verdict)
    return 0


if __name__ == "__main__":
    sys.exit(main())
