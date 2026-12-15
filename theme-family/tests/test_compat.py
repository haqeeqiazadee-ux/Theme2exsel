"""Backward compatibility with the existing site code in this repository: the real envision-connect
mu-plugins (P1), the real YouSell mu-plugins and Theme2Exsel Services child (P4), loaded with the
kit under the CLI harness, plus the static matrix (tools/compat_inventory.py)."""
import json
import subprocess
import sys
import unittest

from helpers import ROOT, REPO, probe, render, rest

P1_MU = "sources/amazon-b2b/current/roadmap/phase2/amazon_own/envision-connect/mu-plugins"
BASE = str(ROOT / "base" / "theme2exsel")


class Static(unittest.TestCase):
    def test_inventory_has_no_problems(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools/compat_inventory.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        data = json.loads((ROOT / "docs/compatibility.json").read_text())
        self.assertGreaterEqual(len(data["sites"]["P1"]["files"]), 40)
        self.assertGreaterEqual(len(data["sites"]["P4"]["files"]), 6)
        guards = [g for f in data["sites"]["P1"]["files"] for g in f["guards"]]
        self.assertTrue(guards and all(g["holds"] for g in guards))


class P1Runtime(unittest.TestCase):
    """All 40 live envision-connect mu-plugins + the shipped parent + the bridge."""

    def p1(self, **kw):
        base = {"child_dir": BASE, "mu_plugins": P1_MU, "host": "envision-connect.com"}
        base.update(kw)
        return base

    def test_home_renders_with_every_mu_plugin(self):
        h = render("P1", **self.p1())
        self.assertIn('<main id="main" class="home">', h)

    def test_enquiry_workflow_active(self):
        out = probe("P1", "calls", calls=[["envision_enquiries_on_live_host"], ["apply_filters", ["theme2exsel_person_url", "", "Quote request", ""]]], **self.p1())
        self.assertTrue(out["results"][0], "envision-enquiry-record.php live-host guard")
        self.assertIn("/trade-enquiry/", out["results"][1], "theme quote links go to the existing enquiry flow")
        self.assertIn("trade-enquiry", out["inserted"], "page seeding guard (envision-enquiries.php) ran")

    def test_a_child_theme_would_break_it(self):
        """Why P1 ships no child: the same request with any child active disables the workflow."""
        out = probe("P1", "calls", calls=[["envision_enquiries_on_live_host"]], child_dir=str(ROOT / "variants/theme2exsel-exsel-shop"), mu_plugins=P1_MU, host="envision-connect.com")
        self.assertFalse(out["results"][0])

    def test_existing_checkout_rules_untouched(self):
        """The bridge never narrows P1 purchasability; envision's own guards decide."""
        out = probe("P1", "calls", calls=[["t2xb_purchase_allowed", [101]], ["t2xb_site_ok"]], **self.p1())
        self.assertEqual(out["results"], [True, True])


class P4Runtime(unittest.TestCase):
    """Real Theme2Exsel Services child + real YouSell mu-plugins + the bridge."""

    def test_live_release_switch_and_bridge_agree(self):
        meta = {"4353": {"_ys_key": "profit-passports", "_ys_on_sale": "yes"}, "4351": {"_ys_key": "listing-gap-report", "_ys_on_sale": "no"}}
        g = rest("P4", commerce=[4353, 4351], product_meta=meta)[0]["commerce"]
        self.assertTrue(g["4353"]["purchasable"])
        self.assertFalse(g["4351"]["purchasable"])

    def test_existing_routes_and_contract_functions_present(self):
        out = probe("P4", "calls", calls=[["function_exists", ["ys_report_download"]], ["function_exists", ["ys_intake_load"]], ["function_exists", ["ys_search_require_owner"]], ["has_action", ["admin_post_ys_report_download"]]])
        self.assertEqual(out["results"], [True, True, True, True])


class ThemeMods(unittest.TestCase):
    def test_family_child_keeps_parent_customizer_values(self):
        opts = {"theme_mods_theme2exsel": {"custom_logo": 5, "nav_menu_locations": {"primary": 3}, "t2x_deliver_to": "United Kingdom"}}
        self.assertEqual(probe("P10", "mod", mod="custom_logo", options=opts), 5)
        self.assertEqual(probe("P10", "mod", mod="nav_menu_locations", options=opts), {"primary": 3})
        self.assertEqual(probe("P10", "mod", mod="t2x_deliver_to", options=opts), "United States", "market facts still follow the profile")
        own = dict(opts, **{"theme_mods_theme2exsel-exsel-shop": {"custom_logo": 9}})
        self.assertEqual(probe("P10", "mod", mod="custom_logo", options=own), 9, "the child's own value wins")


if __name__ == "__main__":
    unittest.main()
