#!/usr/bin/env python3
"""Write docs/MODULE-COVERAGE.csv and docs/REQUIREMENTS-TRACEABILITY.csv (deterministic)."""
import csv
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import module_inventory  # noqa: E402

FAM = "base/theme2exsel/inc/family.php"
VIEWS = "plugins/theme2exsel-platform-bridge/includes/class-t2xb-views.php"
CORE = "plugins/theme2exsel-platform-bridge/includes/class-t2xb-core.php"
WPI = "plugins/theme2exsel-platform-bridge/includes/wp-integration.php"
CFG = "config/sites/{}.json"

# (id, site, citation, requirement, implementation, test)
REQS = [
    ("F-01", "ALL", "START §4", "Common parent is an exact copy of the pinned reference plus a recorded delta", "base/theme2exsel; base/PARENT-DELTA.json", "tools/verify_reference.py; tests/test_tools.py"),
    ("F-02", "ALL", "START §4", "Thin child per site with Template: theme2exsel; no redeclared parent functions", "variants/*; tools/sync_variants.py", "tools/validate_variants.py; tests/test_packages.py"),
    ("F-03", "ALL", "START §5", "Parent tokens, Mulish + system stack, belt/teal/amber preserved; family CSS uses parent variables only", "base/theme2exsel/assets/css/family.css", "tests/test_tools.py::test_family_css_uses_tokens"),
    ("F-04", "ALL", "START §5", "Landmarks, skip link, one h1, labelled forms, live status regions, disabled controls with reasons", FAM, "tests/test_render.py"),
    ("F-05", "ALL", "START §7", "Public field allowlist; upi/product_key/cost/supplier never rendered", CORE + "; " + FAM, "tests/test_bridge_core.py; tests/test_render.py::test_no_private_fields"),
    ("F-06", "ALL", "START §7", "Site id from server config only; theme/profile mismatch fails closed", WPI, "tests/test_rest.py::test_forged_site; tests/test_render.py::test_site_mismatch"),
    ("F-07", "ALL", "START §7", "Production mode never uses fixtures; preview labelled and needs non-production env", WPI + "; plugins/.../class-t2xb-adapters.php", "tests/test_render.py::test_preview_only_outside_production"),
    ("F-08", "ALL", "START §9", "Disabling any module does not crash a theme (bridge absent)", FAM, "tests/test_render.py::test_without_bridge"),
    ("F-09", "ALL", "START §9", "Replay/double submit returns the first reference; bad nonce refused", WPI + "; " + CORE, "tests/test_rest.py"),
    ("F-10", "ALL", "START §5", "Public languages per profile; parent 31-locale hreflang removed for family sites", FAM, "tests/test_render.py::test_languages"),
    ("P1-01", "P1", "P1 §6 MVP 1; §10", "Invalid/zero/stale tier price shows Price on request, never free", CORE + " T2XB_Price; " + FAM + " (show_prices gate)", "tests/test_bridge_core.py"),
    ("P1-02", "P1", "P1 §2", "UK GBP default; EU/EUR gated off", CFG.format("P1") + " eu_routes", "tests/test_render.py::test_p1"),
    ("P1-03", "P1", "P1 §6", "Trade quote path end to end (local record, consent, replay-safe)", WPI + " t2xb_rest_submit", "tests/test_rest.py::test_p1_quote"),
    ("P1-04", "P1", "START §6", "Reference home/PDP/search unchanged (parent templates)", "variants/theme2exsel-envision-connect (no header/footer/front-page override)", "tests/test_render.py::test_p1_parent_home"),
    ("P1-05", "P1", "P1 §10 avoid-list", "No card checkout claim; no supplier names", CFG.format("P1"), "tools/validate_variants.py"),
    ("P10-01", "P10", "P10 §1", "US/USD retail, single and multiple units, Ejobber LLC seller", CFG.format("P10"), "tools/validate_variants.py"),
    ("P10-02", "P10", "P10 §6; §11", "Checkout/card visibly closed until payment, pricing, tax gates", VIEWS + " m_checkout/m_basket", "tests/test_render.py::test_p10"),
    ("P10-03", "P10", "P10 §2; §6", "Delivery and estimated sales tax shown before checkout (gated states)", VIEWS + " m_tax_estimate/m_shipping", "tests/test_render.py::test_p10"),
    ("P10-04", "P10", "P10 §6", "Only RESOLVED listings shown", VIEWS + " products()", "tests/test_bridge_core.py"),
    ("P10-05", "P10", "P10 §1", "Ambition features remain proposals", CFG.format("P10") + " ambition_features", "tools/validate_variants.py"),
    ("P4-01", "P4", "P4 §6 MVP", "Exactly products 4353 and 4352 orderable under the founder exception; not described as licensed", VIEWS + " m_service_packages", "tests/test_render.py::test_p4"),
    ("P4-02", "P4", "P4 §11 item 3", "Class C closed; other packages gated", CFG.format("P4"), "tests/test_render.py::test_p4"),
    ("P4-03", "P4", "START §6 P4", "Safe upload intake (type, size, content), private storage", CORE + " T2XB_Upload; " + WPI, "tests/test_bridge_core.py"),
    ("P4-04", "P4", "P4 §3 Provides", "Protected, expiring, user-bound downloads", CORE + " T2XB_Tokens; " + WPI + " t2xb_rest_download", "tests/test_bridge_core.py; tests/test_rest.py::test_download_negative"),
    ("P4-05", "P4", "P4 §10", "No earnings claims, no naming other businesses", CFG.format("P4"), "tools/validate_variants.py (leakage)"),
    ("P5-01", "P5", "P5 §1", "Three separately entitled units plus bundle", CFG.format("P5") + " units; " + VIEWS + " unit()", "tests/test_render.py::test_p5"),
    ("P5-02", "P5", "P5 §1", "No merchant-account login/OAuth/mutation (hard-closed)", CORE + " HARD_CLOSED; " + VIEWS + " m_merchant_connection", "tests/test_bridge_core.py; tests/test_render.py::test_p5"),
    ("P5-03", "P5", "P5 §6", "Output packages, job receipts, forecasts (shadow) as adapter-backed panels", VIEWS, "tests/test_render.py::test_p5_preview"),
    ("P5-04", "P5", "P5 §11 item 4", "No prices for units until set", VIEWS + " m_unit_plans", "tests/test_render.py::test_p5"),
    ("P6-01", "P6", "P6 §2", "Mobile, English/Urdu with RTL", FAM + " lang/rtl; family.css", "tests/test_render.py::test_p6_rtl"),
    ("P6-02", "P6", "P6 §3; §10", "Confidence and manipulation risk separate; missing channels Unavailable not zero", VIEWS + " trend_row", "tests/test_render.py::test_p6_preview"),
    ("P6-03", "P6", "P6 §6", "Unlinked trends researchable, never pinned; pins gated on feed acceptance", VIEWS + " m_unlinked_trends/m_pin_preview", "tests/test_render.py::test_p6_preview"),
    ("P6-04", "P6", "P6 §6", "Internal only: noindex, no subscriptions/sharing", CFG.format("P6"), "tests/test_render.py::test_noindex"),
    ("P7-01", "P7", "P7 §1", "Showcase first; agency secondary", CFG.format("P7") + " home sections", "tests/test_render.py::test_p7"),
    ("P7-02", "P7", "P7 §11 item 1", "No public named cross-brand cards/links; editors-only labelled preview", VIEWS + " m_portfolio", "tests/test_render.py::test_p7"),
    ("P7-03", "P7", "P7 §3 gap 4", "Enquiry form never claims capture without an intake", FAM + " form; " + CFG.format("P7"), "tests/test_render.py::test_p7; tests/test_rest.py"),
    ("P7-04", "P7", "P7 §6 MVP 2; §11 item 3", "No trackers, no Prime links", CFG.format("P7"), "tests/test_render.py::test_no_trackers"),
    ("P8-01", "P8", "P8 §6", "Profit Sheet upload: local parse, unmatched lines returned, not guessed", WPI + "; " + CORE, "tests/test_render.py::test_p8_results"),
    ("P8-02", "P8", "P8 §6", "Margin only for accepted fee models, else Not calculated", VIEWS + " m_profit_sheet_results", "tests/test_render.py::test_p8_results"),
    ("P8-03", "P8", "P8 §11 D7", "No product id field; no raw UPI", VIEWS + " m_api_docs; T2XB_Identity", "tests/test_render.py::test_p8_results"),
    ("P8-04", "P8", "P8 §6", "Watch/webhooks not sold; USD prices proposed", VIEWS + " m_watch/m_plans", "tests/test_render.py::test_p8"),
    ("P8-05", "P8", "P8 §6", "Formula-safe CSV export behind signed link", CORE + " safe_cell; " + WPI, "tests/test_bridge_core.py"),
    ("P9-01", "P9", "P9 §1", "Quote-only, USD, US English only, Ejobber LLC, buy@exsel.trade", CFG.format("P9"), "tools/validate_variants.py; tests/test_render.py::test_p9"),
    ("P9-02", "P9", "P9 §11 items 2, 7", "Trading hold banner; prices hidden, never converted GBP; quote form closed while trading closed", CFG.format("P9") + "; " + VIEWS, "tests/test_render.py::test_p9; tests/test_rest.py::test_p9_closed"),
    ("P9-03", "P9", "P9 §2; §6", "Curated lots with MOQ and demand evidence; resale margin hidden until accepted US model", VIEWS + " m_opportunity_lots", "tests/test_render.py::test_p9_lots"),
    ("P9-04", "P9", "P9 §6 Next", "Saved lists (browser-local)", "base/theme2exsel/assets/js/family.js", "tests/test_tools.py::test_js_syntax"),
    ("P9-05", "P9", "P9 §10", "noindex until differentiated", CFG.format("P9") + " market.noindex", "tests/test_render.py::test_noindex"),
]

FIELDS = ["site", "module", "name", "brief_citation", "repo_evidence", "reusable_capability", "adapter_contract", "ui_surface", "configuration", "status", "dependencies", "test_evidence", "owner_decision"]


def main():
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    with open(docs / "MODULE-COVERAGE.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for r in module_inventory.ROWS:
            w.writerow(r)
    with open(docs / "REQUIREMENTS-TRACEABILITY.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["id", "site", "brief_citation", "requirement", "implementation", "test_evidence"])
        for r in REQS:
            w.writerow(r)
    counts = {}
    for r in module_inventory.ROWS:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("module rows:", len(module_inventory.ROWS), counts, "requirements:", len(REQS))


if __name__ == "__main__":
    main()
