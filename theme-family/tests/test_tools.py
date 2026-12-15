"""Repository tools, reference lineage, parent inertness, CSS tokens, JS/PHP syntax."""
import copy
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, REPO, SITES, profile

sys.path.insert(0, str(ROOT / "tools"))
import validate_variants as vv  # noqa: E402


def run(*cmd):
    return subprocess.run(list(cmd), capture_output=True, text=True, timeout=300)


class Tools(unittest.TestCase):
    def test_verify_reference(self):
        r = run(sys.executable, str(ROOT / "tools" / "verify_reference.py"))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("176 files, 7666989 bytes", r.stdout)

    def test_validate_variants(self):
        r = run(sys.executable, str(ROOT / "tools" / "validate_variants.py"), "--all")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_validator_catches_violations(self):
        schema = json.loads((ROOT / "schemas" / "site-profile.schema.json").read_text())
        views = (ROOT / "plugins" / "theme2exsel-platform-bridge" / "includes" / "class-t2xb-views.php").read_text()
        cases = []
        p = {s: profile(s) for s in SITES}
        a = copy.deepcopy(p); a["P9"]["gates"]["payments"]["open"] = True; cases.append(("P9", a, "gate must be closed: payments"))
        b = copy.deepcopy(p); b["P10"]["pages"][0]["title"] = "Also at Envision Connect"; cases.append(("P10", b, "cross-brand leakage"))
        c = copy.deepcopy(p); c["P4"]["packages"][2]["state"] = "on_sale"; cases.append(("P4", c, "exactly 4352 and 4353"))
        d = copy.deepcopy(p); d["P9"]["market"]["public_languages"] = ["en", "fr"]; cases.append(("P9", d, "public languages"))
        e = copy.deepcopy(p); e["P9"]["gates"]["quote_intake"]["approval"] = None; cases.append(("P9", e, "lacks approval record"))
        h = copy.deepcopy(p); h["P10"]["commerce"] = {"mode": "unchanged"}; cases.append(("P10", h, "commerce mode"))
        i = copy.deepcopy(p); i["P1"]["pages"] = [{"slug": "x", "title": "x", "sections": [{"type": "hero"}]}]; cases.append(("P1", i, "parent_direct"))
        f = copy.deepcopy(p); f["P8"]["pages"][0]["sections"].append({"type": "module", "module": "ghost"}); cases.append(("P8", f, "not declared"))
        g = copy.deepcopy(p); g["P7"]["portfolio"]["public_allowlist"] = [{"name": "x"}]; cases.append(("P7", g, "public portfolio"))
        for sid, profs, needle in cases:
            errs = []
            vv.validate_site(sid, profs, schema, views, [], errs)
            self.assertTrue(any(needle in x for x in errs), "%s not caught: %s" % (needle, errs[:5]))

    def test_children_in_sync(self):
        r = run(sys.executable, str(ROOT / "tools" / "sync_variants.py"), "--check")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_family_css_uses_tokens(self):
        css = (ROOT / "base" / "theme2exsel" / "assets" / "css" / "family.css").read_text()
        parent = (ROOT / "base" / "theme2exsel" / "assets" / "css" / "theme.css").read_text()
        for colour in set(re.findall(r"#[0-9A-Fa-f]{3,8}\b", css)):
            self.assertIn(colour.upper(), parent.upper(), "family.css introduces colour " + colour)
        self.assertNotIn("font-family", css, "no new fonts")
        self.assertNotIn("@import", css)
        self.assertNotRegex(css, r"https?://", "no remote assets")

    def test_js_syntax(self):
        r = run("node", "--check", str(ROOT / "base" / "theme2exsel" / "assets" / "js" / "family.js"))
        self.assertEqual(r.returncode, 0, r.stderr)
        js = (ROOT / "base" / "theme2exsel" / "assets" / "js" / "family.js").read_text()
        self.assertNotRegex(js, r"https?://", "no third-party requests")

    def test_php_lint_new_code(self):
        files = list((ROOT / "plugins").rglob("*.php")) + list((ROOT / "variants").rglob("*.php")) + [ROOT / "base" / "theme2exsel" / f for f in ("functions.php", "inc/family.php", "template-parts/family-header.php", "template-parts/family-footer.php")] + list((ROOT / "tests" / "php").glob("*.php"))
        for f in files:
            r = run("php", "-l", str(f))
            self.assertEqual(r.returncode, 0, "%s: %s" % (f, r.stdout))

    def test_parent_inert_without_family(self):
        """The same request rendered with the unchanged reference parent and with the family
        base parent, through a child that does not declare family support, is byte-identical."""
        with tempfile.TemporaryDirectory() as tmp:
            child = pathlib.Path(tmp) / "plain-child"
            child.mkdir()
            (child / "style.css").write_text("/*\nTheme Name: plain\nTemplate: theme2exsel\n*/\n")
            (child / "functions.php").write_text("<?php\n")
            outs = []
            for parent in (REPO / "references" / "envision-connect" / "theme2exsel", ROOT / "base" / "theme2exsel"):
                for front in (True, False):
                    opts = {"slug": "plain-child", "child_dir": str(child), "parent_dir": str(parent), "front": front, "post_name": "about"}
                    r = run("php", str(ROOT / "tests" / "php" / "render.php"), json.dumps(opts))
                    self.assertEqual(r.stderr.strip(), "")
                    outs.append(r.stdout)
            self.assertGreater(len(outs[0]), 1000)
            self.assertEqual(outs[0], outs[2], "home differs between reference and family parent")
            self.assertEqual(outs[1], outs[3], "page differs between reference and family parent")


if __name__ == "__main__":
    unittest.main()
