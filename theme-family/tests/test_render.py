"""Render every family page through the real parent + child + bridge code and check structure,
gates, leakage, languages and module states."""
import re
import sys
import unittest

from helpers import SITES, profile, render, probe

sys.path.insert(0, str(__import__("helpers").ROOT / "tools"))
from validate_variants import ALLOWED_FOREIGN, BRAND_TERMS  # noqa: E402

PRIVATE_MARKERS = ["fixture-private-key-never-shown", "data-upi", '"upi"', "product_key", "identity_ref", "IDREF-SECRET", "supplier_name", "supplier_cost", "supplier_id", "score_weights"]
TRACKERS = ["googletagmanager", "gtag(", "fbq(", "connect.facebook.net", "google-analytics.com", "hotjar", "clarity.ms"]

RESOLVED = {"_t2xb_identity_status": "RESOLVED", "_t2xb_identity_ref": "IDREF-SECRET", "_t2xb_moq": 24, "_t2xb_demand_band": "Example band (preview)", "_t2xb_lead_time_days": 7,
            "_t2xb_offer": {"currency": "GBP", "fetched_at": 1765670000, "tiers": [{"min_qty": 1, "unit_price": 9.99}]}}
PRODUCTS = [
    {"id": 11, "name": "Resolved lot product", "meta": dict(RESOLVED, _global_unique_id="04006381333931")},
    {"id": 12, "name": "Unresolved product", "meta": dict(RESOLVED, _t2xb_identity_status="UNRESOLVED")},
    {"id": 13, "name": "Resolved without registry key", "meta": dict(RESOLVED, _t2xb_identity_ref="")},
    {"id": 14, "name": "Lot without MOQ", "meta": dict(RESOLVED, _t2xb_moq=0)},
]


def all_pages(sid):
    p = profile(sid)
    yield None, render(sid)
    for pg in p["pages"]:
        yield pg["slug"], render(sid, pg["slug"])


class Structure(unittest.TestCase):
    def test_every_page_every_site(self):
        for sid in SITES:
            p = profile(sid)
            for page, html in all_pages(sid):
                with self.subTest(site=sid, page=page):
                    if p["home"]["template"] == "existing_child":
                        for m in PRIVATE_MARKERS:
                            self.assertNotIn(m, html)
                        continue
                    self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1, "exactly one h1")
                    self.assertIn('<main id="main"', html)
                    self.assertIn('class="skip" href="#main"', html)
                    self.assertIn('role="banner"', html)
                    self.assertIn('role="contentinfo"', html)
                    self.assertIn('id="toast"', html)
                    if p["home"]["template"] == "family":
                        self.assertIn(p["brand"]["wordmark"][0], html)
                        for n in p["nav"]:
                            self.assertIn(">" + n["label"] + "<", html)
                    for m in PRIVATE_MARKERS:
                        self.assertNotIn(m, html, "private marker %s" % m)
                    for t in TRACKERS:
                        self.assertNotIn(t, html)
                    if p["home"]["template"] == "family":
                        self.assertNotIn("hreflang=\"nl", html)
                    for other, terms in BRAND_TERMS.items():
                        if other == sid or other in ALLOWED_FOREIGN.get(sid, set()):
                            continue
                        for t in terms:
                            self.assertNotIn(t.lower(), html.lower(), "cross-brand %s" % t)
                    # every disabled control explains itself
                    for m in re.finditer(r"<button[^>]*\sdisabled[^>]*>", html):
                        self.assertIn("aria-describedby", m.group(0))
                    for m in re.finditer(r"<fieldset disabled[^>]*>", html):
                        self.assertIn("aria-describedby", m.group(0))
                    for m in re.finditer(r'<input type="(text|email|file|search)" id="([^"]+)"', html):
                        if m.group(1) != "search":
                            self.assertIn('for="%s"' % m.group(2), html, "label for " + m.group(2))

    def test_without_bridge(self):
        for sid in [s for s in SITES if profile(s)["home"]["template"] == "family"]:
            p = profile(sid)
            for pg in [None] + [x["slug"] for x in p["pages"]]:
                with self.subTest(site=sid, page=pg):
                    html = render(sid, pg, bridge=False)
                    if 'data-module="' in html:
                        self.assertIn("This feature is not connected yet.", html)
                    self.assertNotIn("<fieldset>", html, "forms stay disabled without the bridge")

    def test_site_mismatch(self):
        html = render("P9", "request-a-quote", site_id="P1")
        self.assertIn("This site is not configured yet.", html)
        self.assertIn("<fieldset disabled", html)

    def test_family_assets_only_for_family(self):
        a = probe("P8", "assets")
        self.assertIn("theme2exsel-family", a["styles"])
        self.assertIn("theme2exsel", a["styles"])

    def test_market_theme_mods(self):
        self.assertEqual(probe("P9", "mods")["deliver"], "United States")
        self.assertEqual(probe("P9", "mods")["email"], "buy@exsel.trade")
        self.assertEqual(probe("P8", "mods")["deliver"], "")
        self.assertFalse(probe("P1", "mods")["prices"])
        self.assertFalse(probe("P10", "mods")["terms"])

    def test_structured_data_market(self):
        self.assertIn('"areaServed":"US"', render("P10"))
        self.assertIn('"areaServed":"PK"', render("P6"))
        self.assertIn('"areaServed":"GB"', render("P1"))
        self.assertNotIn("application/ld+json", render("P7"))
        self.assertNotIn('"areaServed":"GB"', render("P9"))

    def test_noindex(self):
        for sid in SITES:
            r = probe(sid, "robots")
            self.assertEqual(bool(r.get("noindex")), profile(sid)["market"]["noindex"], sid)


class Languages(unittest.TestCase):
    def test_p6_rtl(self):
        html = render("P6", "trends", lang="ur")
        self.assertIn('dir="rtl"', html)
        self.assertIn('lang="ur-PK"', html)
        self.assertIn("رجحانات", html)
        self.assertIn("t2x-rtl", html)
        self.assertIn('dir="ltr"', render("P6", "trends"))

    def test_languages(self):
        html = render("P9", None, lang="ur")
        self.assertIn('dir="ltr"', html)
        self.assertNotIn("اردو", html)
        self.assertNotIn("hreflang=", html)


class Sites(unittest.TestCase):
    def test_p4_old_report_survives_many_newer_orders(self):
        orders = [{"id": 100, "customer": 7, "paid": True, "status": "completed", "items": [4353], "meta": {"_ys_reports": {"p": {"title": "Oldest authorised report", "html": "", "file": "e" * 32 + ".xlsx"}}}}]
        orders += [{"id": 200 + i, "customer": 7, "paid": True, "status": "completed", "items": [4353], "meta": {}} for i in range(120)]
        h = render("P4", shortcode="t2xb_reports", user=7, ys_orders=orders)
        self.assertIn("Oldest authorised report", h)

    def test_legacy_catalogue_meta(self):
        now = 1765670000
        legacy = [
            {"id": 21, "name": "Legacy UPI product", "regular_price": "19.99", "modified": now, "manage_stock": True, "stock_quantity": 4,
             "meta": {"_exsel_upi": "GTIN-04006381333931", "_global_unique_id": "4006381333931", "_wcmmq_min_qty": 12, "_tiered_price_rules_type": "percentage", "_percentage_price_rules": {"24": "5"}}},
            {"id": 22, "name": "Stamp only product", "regular_price": "5.00", "modified": now, "meta": {"envision_gtin14": "04006381333931"}},
            {"id": 23, "name": "Malformed UPI product", "regular_price": "5.00", "modified": now, "meta": {"_exsel_upi": "guess-123"}},
            {"id": 24, "name": "M14 GTIN product", "regular_price": "", "modified": now, "meta": {"exsel_upi_gtin_state": "gtin", "exsel_upi_gtin14": "00012345678905", "_wcmmq_min_qty": 6}},
        ]
        h = render("P9", "opportunities", products=legacy)
        self.assertIn("Legacy UPI product", h)
        self.assertIn("M14 GTIN product", h)
        self.assertNotIn("Stamp only product", h)
        self.assertNotIn("Malformed UPI product", h)
        self.assertIn("<dd>12</dd>", h)
        self.assertNotIn("GTIN-04006381333931", h, "the registry key never reaches HTML")
        s = render("P10", None, products=legacy)
        self.assertIn("Legacy UPI product", s)
        self.assertIn("Price on request", s, "prices stay gated even with valid legacy prices")

    def test_p1_parent_home(self):
        html = render("P1")
        self.assertIn('<main id="main" class="home">', html)
        self.assertIn("hd__nav", html)
        self.assertNotIn("t2x-family", html)
        self.assertNotIn("t2x-family-data", html)

    def test_p1_existing_enquiry_workflow_guard(self):
        """envision-enquiries.php and envision-enquiry-record.php only run when
        get_stylesheet() === 'theme2exsel' (Codex QA finding on c14fc14)."""
        s = probe("P1", "stylesheet")
        self.assertEqual(s["stylesheet"], "theme2exsel")
        self.assertFalse(s["family"])
        self.assertEqual(probe("P1", "mods")["deliver"], "United Kingdom", "P1 Customizer values are not overridden")
        self.assertFalse((__import__("helpers").ROOT / "variants" / "theme2exsel-envision-connect").exists())

    def test_p4_existing_services_theme_kept(self):
        """YouSell keeps its approved Theme2Exsel Services child (report finder, checkout hand-off)."""
        s = probe("P4", "stylesheet")
        self.assertEqual(s["stylesheet"], "theme2exsel-services")
        self.assertFalse(s["family"])
        h = render("P4")
        self.assertIn("ys-search-app", h, "the live report finder shortcode still renders")
        self.assertIn('class="hero', h)
        self.assertNotIn("t2x-family", h)
        self.assertFalse((__import__("helpers").ROOT / "variants" / "theme2exsel-yousell-online").exists())

    def test_p4_upload_shortcode(self):
        self.assertIn("Sign in to the account that placed the order", render("P4", shortcode="t2xb_order_upload"))
        h = render("P4", shortcode="t2xb_order_upload", user=7)
        for field in ('name="order_number"', 'name="market"', 'name="establishment"', 'type="file"', 'role="status"'):
            self.assertIn(field, h)
        self.assertRegex(h, r'<label for="(t2xb-up-\d+-o)">')
        mismatch = render("P4", shortcode="t2xb_order_upload", user=7, child_dir=str(__import__("helpers").ROOT / "variants" / "theme2exsel-exsel-trade"))
        self.assertIn("Uploads are not available here.", mismatch)

    def test_p4_existing_reports_listed(self):
        orders = [
            {"id": 501, "customer": 7, "paid": True, "status": "completed", "items": [4353], "meta": {"_ys_reports": {"passports": {"title": "Existing passport report", "html": "<p>x</p>", "file": "a" * 32 + ".xlsx"}}}},
            {"id": 502, "customer": 7, "paid": True, "status": "completed", "items": [4100], "meta": {"_ys_reports": {"audit": {"title": "Older package report", "html": "", "file": "b" * 32 + ".xlsx"}}}},
            {"id": 503, "customer": 7, "paid": False, "status": "pending", "items": [4353], "meta": {"_ys_reports": {"x": {"title": "Unpaid order report", "html": "", "file": "c" * 32 + ".xlsx"}}}},
            {"id": 504, "customer": 8, "paid": True, "status": "completed", "items": [4353], "meta": {"_ys_reports": {"y": {"title": "Another customer's report", "html": "", "file": "d" * 32 + ".xlsx"}}}},
        ]
        h = render("P4", shortcode="t2xb_reports", user=7, ys_orders=orders)
        self.assertIn("Existing passport report", h)
        self.assertIn("Older package report", h)
        self.assertIn("admin-post.php?action=ys_report_download&amp;order=501&amp;report=passports&amp;_wpnonce=", h)
        self.assertNotIn("Unpaid order report", h)
        self.assertNotIn("Another customer", h)

    def test_p10(self):
        h = render("P10", None, products=PRODUCTS)
        self.assertIn("Checkout is not open yet.", h)
        self.assertIn("Resolved lot product", h)
        self.assertNotIn("Unresolved product", h)
        self.assertNotIn("Resolved without registry key", h)
        self.assertIn("Price on request", h)
        self.assertNotIn("9.99", h)
        d = render("P10", "delivery-and-tax")
        self.assertIn("Estimated sales tax will be shown before checkout", d)
        self.assertIn("not published yet", render("P10", "returns"))

    def test_p5(self):
        self.assertIn("Sign in to see this.", render("P5", "workspace"))
        w = render("P5", "workspace", user=7, grants={"P5": {"unit.compound": 0}})
        self.assertIn(">Active<", w)
        self.assertIn(">No access<", w)
        self.assertIn("never signs in to, attaches to or changes your merchant accounts", w)
        self.assertIn("has expired", render("P5", "predictive-ai", user=7, grants={"P5": {"unit.predictive": 5}}))
        self.assertIn("You do not have access to this unit", render("P5", "prescriptive-ai", user=7, grants={"P8": {"unit.prescriptive": 0}}))
        self.assertIn("Price not set", render("P5", "full-stack"))
        self.assertIn("not connected yet", render("P5", "predictive-ai", user=7, grants={"P5": {"unit.predictive": 0}}))

    def test_p5_preview(self):
        h = render("P5", "prescriptive-ai", user=7, grants={"P5": {"unit.bundle": 0}}, mode="preview")
        self.assertIn("Preview data: example records", h)
        self.assertIn("Needs human approval", h)
        self.assertRegex(h, r"<button[^>]*disabled[^>]*>Apply to my store</button>")

    def test_preview_only_outside_production(self):
        live = render("P6", "trends", mode="preview", env="production")
        self.assertNotIn("Example trend", live)
        self.assertIn("not connected yet", live)
        self.assertIn("Example trend A", render("P6", "trends", mode="preview"))

    def test_p6_preview(self):
        h = render("P6", "trends", mode="preview")
        self.assertIn("Preview data: example records", h)
        self.assertIn("Unavailable", h)
        self.assertIn("Manipulation risk", h)
        self.assertIn("Unlinked trend", h)
        self.assertRegex(h, r"<button[^>]*disabled[^>]*>Create pin</button>")
        self.assertNotRegex(h, r"<dd>0</dd>")
        u = render("P6", "unlinked-trends", mode="preview")
        self.assertIn("Example trend B", u)
        self.assertNotIn("Example trend A", u)
        self.assertIn("Pin creation is closed", render("P6", "pin-preview", mode="preview"))

    def test_p7(self):
        h = render("P7", "projects")
        self.assertIn("Project cards are not published yet.", h)
        e = render("P7", "projects", user=3, can=["edit_pages"])
        self.assertIn("Private preview, not public", e)
        w = render("P7", "work-with-us")
        self.assertIn("<fieldset disabled", w)
        self.assertIn("Nothing you type here is sent or stored.", w)
        self.assertNotIn("mailto:", w)
        self.assertIn("No figures are published", render("P7", "about"))

    def test_p8(self):
        self.assertIn("not sold until it passes acceptance", render("P8", "watch"))
        self.assertIn("Proposed price, not final", render("P8", "plans"))
        api = render("P8", "match-api")
        self.assertIn("POST /v1/match", api)
        self.assertNotIn("product_id", api)

    def test_p8_results(self):
        res = {"lines": [
            {"line": 2, "gtin": "04006381333931", "status": "RESOLVED", "offers": [{"marketplace": "amazon_us", "price": 12.5, "margin": 3.1}, {"marketplace": "walmart_us", "price": None}]},
            {"line": 3, "gtin": "00012345678905", "status": "UNRESOLVED"},
            {"line": 4, "asin": "B000000000", "status": "NOT_CHECKED"}], "skipped": 1}
        h = render("P8", "profit-sheet", user=9, results=res)
        self.assertIn(">Matched<", h)
        self.assertIn(">Unmatched<", h)
        self.assertIn("Not checked: matching service not connected", h)
        self.assertIn("Not calculated", h)
        self.assertNotIn("3.10", h, "no margin without an accepted fee model")
        self.assertIn("3 rows read: 0 could not be read (listed below), 1 blank rows skipped.", h)
        bad = render("P8", "profit-sheet", user=9, results={"lines": [{"line": 5, "status": "INVALID", "reason": "invalid_gtin", "raw": "999"}], "skipped": 0, "invalid": 1})
        self.assertIn("Not read: GTIN/EAN/UPC check digit is wrong", bad)
        self.assertIn("<dd>999</dd>", bad)

    def test_p9(self):
        h = render("P9")
        self.assertIn("public-review drafts", h)
        self.assertNotIn("GBP", h)
        q = render("P9", "request-a-quote")
        self.assertIn("<fieldset disabled", q)
        self.assertIn("buy@exsel.trade", render("P9", "contact"))

    def test_p9_lots(self):
        h = render("P9", "opportunities", products=PRODUCTS)
        self.assertIn("Resolved lot product", h)
        self.assertNotIn("Lot without MOQ", h)
        self.assertNotIn("Unresolved product", h)
        self.assertIn("Not shown until a US fee model is accepted", h)
        self.assertIn("Price on request", h)
        self.assertNotIn("GBP", h)
        self.assertIn('data-fam-action="save"', h)
        self.assertRegex(h, r"<button[^>]*disabled[^>]*>Request a quote</button>")
        self.assertIn('data-fam-filter="', h)


if __name__ == "__main__":
    unittest.main()
