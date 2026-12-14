"""Board B24: pages must not promise what the Terms of Sale do not back. The old live wording must be found (negative
control), the Terms wording must pass, the page gate must fail a page that carries either, and the PHP render guard in
envision-seo.php must catch the same wording as claims.py."""
from __future__ import annotations

import base64
import copy
import gzip
import json
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision" / "page_gate"))
import claims  # noqa: E402
import page_gate  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "t2x_envision" / "page_gate_79676.json.gz"
SEO = ROOT / "roadmap" / "phase2" / "amazon_own" / "envision-connect" / "mu-plugins" / "envision-seo.php"
HARNESS = ROOT / "tests" / "seo" / "envision_seo_claims_harness.php"

# What the live store printed on 2 Dec 2026 (stored Yoast descriptions, Code Snippets #55 FAQ answers, stored product copy).
BAD = [
    "Buy Microsoft Surface Dock Docking Station at Envision Connect. Free delivery over €50, fast EU dispatch & 365-day returns.",
    "Buy Cherry mouse in bulk. Ex-VAT B2B pricing, fast delivery, volume discounts on 5+.",
    "We ship EU-wide from our Netherlands hub, with parcel and pallet options. Free shipping applies above per-region thresholds.",
    "VAT-registered EU businesses can enter a valid VAT ID at checkout for reverse-charge (0% VAT, Art. 138 EU VAT Directive).",
    "Yes. We supply EU businesses in volume with tiered discounts (typically -3% at 5 units, -6% at 10, -10% at 25).",
    "Supplied in bulk to EU businesses by Envision Connect at ex-VAT B2B pricing with volume discounts and fast delivery.",
    "We offer a 365-day hassle-free returns policy on eligible products.",
    "99% Positive Feedbacks",
    "We deliver across the whole UK, the Netherlands and Germany.",
    "We deliver to the UK, the Netherlands and Europe.",
    "We deliver to the UK, the Netherlands and the EU.",
    "We deliver to the US.",
    "We deliver to US.",
    "We deliver to US-based businesses.",
    "We ship to US-based customers.",
    "We ship to US business addresses.",
    "We deliver to US trade customers.",
    "US delivery is available.",
    "In Germany, we deliver to business addresses.",
    "For customers in France we also ship.",
    "We deliver to US and UK businesses.",
    "We ship to US/UK.",
    "Delivery to US is available.",
    "We deliver to the UK, NL and US.",
    "We deliver to the UK, the Netherlands & US",
    "We deliver to the U.S.",
    "We offer deliveries to Germany.",
    "Goods are shipped to the USA.",
    "We deliver to all countries; contact us for enquiries.",
    "Delivers across the whole UK and the Netherlands and the rest of Europe.",
]
# Wording the Terms back (each quotes its clause).
GOOD = [
    "Contact us for delivery details; ask us to deliver your order to your site.",
    "The online store serves the United Kingdom, and delivery charges are shown at checkout (Terms 6.2).",
    "Delivery terms and lead times are indicative, not strict deadlines (Terms 6.1).",
    "Prices are in pounds sterling and exclude VAT. UK VAT at 20% is shown separately at checkout (Terms 3.1, 4.1).",
    "Where a product offers lower unit prices for larger quantities, the quantity breaks are shown on the product page (Terms 3.3).",
    "Faulty, dead-on-arrival and wrongly supplied goods go through our RMA process; other returns are at our discretion (Terms 7).",
    "Microsoft Surface Dock for trade buyers. Minimum order 6 units. Request a trade quote by part number. UK delivery; other destinations on quotation.",
    "Business customers only. Products carry the applicable manufacturer's warranty (Terms 1.2, 8.1).",
    "The order and VAT invoice show the GBP amounts and VAT charged. EU VIES reverse-charge validation is not used for this UK launch.",
    "EU reverse-charge validation is not used (Terms 4.3).",
    "Volume discounts never exceed 10% and apply per line item (Terms 3.3).",
    "Volume discounts never exceed 10% discount per product; quantity breaks are shown on the product page.",
    "Report incorrect items within 5 business days of delivery (Terms 6.5).",
    "Delivers across the whole UK and the Netherlands",
    "Single pack. Country of origin Japan Logistics data Harmonized System (HS) code 8443.",
    "We deliver across the whole UK and the Netherlands; for other countries, ask for a quotation.",
    "Delivery country: choose United Kingdom, Netherlands or Another country",
    "Supply type single pack. Country of origin Japan. Ships with a UK plug.",
    "Delivers to Northern Ireland and the Scottish Highlands, remote postcodes may pay a supplement.",
    "We deliver across the whole UK and the Netherlands. Delivery charges are shown at checkout; for other destinations, ask for a quotation (Terms 6.2).",
    "Brands supplied to trade, delivered to the UK and the Netherlands",
]
# Each kind of promise on its own: no single-claim string may slip through a narrower pattern.
SINGLES = [
    "Reverse-charge VAT available with a valid VAT ID at checkout.",
    "Free returns on all orders.",
    "Delivered within 3 days.",
    "Fast delivery.",
    "Delivers worldwide.",
    "We ship to Belgium and France.",
    "We deliver to China.",
    "We deliver to all countries; contact us for delivery updates.",
    "Germany: delivery available.",
    "Germany delivery is available.",
    "Belgium and France shipping included.",
    "Delivery is available for other countries.",
    "We deliver to other countries.",
    "We deliver to all countries.",
    "Global logistics.",
    "International fulfilment.",
    "Global delivery.",
    "International shipping available.",
    "We deliver to Samoa.",
    "We serve Germany.",
    "We supply Norway and Sweden.",
    "Delivery to the Isle of Man and Jersey.",
    "Best price guaranteed.",
    "Get 10% off orders over 100.",
    "Ships across Europe.",
    "We ship to the EU.",
    "99% positive feedback",
    "Returns accepted for 30 days.",
    "Delivery guaranteed tomorrow.",
    "Save 25% on all orders.",
    "Orders delivered tomorrow",
]


@pytest.mark.parametrize("text", BAD)
def test_old_wording_is_found(text):
    assert claims.scan_text(text), text


@pytest.mark.parametrize("text", SINGLES)
def test_each_single_claim_is_found(text):
    assert claims.scan_text(text), text


@pytest.mark.parametrize("text", GOOD)
def test_terms_wording_passes(text):
    assert claims.scan_text(text) == [], claims.scan_text(text)


def test_module_negative_control_runs():
    cp = subprocess.run([sys.executable, str(ROOT / "scripts" / "t2x_envision" / "page_gate" / "claims.py")], capture_output=True, text=True)
    assert cp.returncode == 0, cp.stdout + cp.stderr


def test_allowed_phrase_needs_the_exact_text():
    assert claims.scan_text("Free delivery: the price includes delivery.") == []
    assert claims.scan_text("Free delivery over €50.")


def test_each_surface_is_read_and_unparsable_json_ld_fails_closed():
    meta = '<meta name="description" content="365-day returns" />'
    assert claims.check_page_claims(meta)[0]["surface"] == "meta:description"
    og = '<meta property="og:description" content="Fast EU dispatch" />'
    assert claims.check_page_claims(og)[0]["surface"] == "meta:og:description"
    ld = '<script type="application/ld+json">{"mainEntity":[{"acceptedAnswer":{"text":"We ship EU-wide"}}]}</script>'
    assert claims.check_page_claims(ld)[0]["surface"] == "jsonld"
    broken = '<script type="application/ld+json">{"a": </script>'
    assert claims.check_page_claims(broken)[0]["category"] == "unparsed"
    spaced = '<script type = "application/ld+json">{"broken": </script><main>Trade supply.</main>'
    assert claims.check_page_claims("<main>Trade supply.</main>" + spaced)[0]["category"] == "unparsed"
    unquoted = '<script type=application/ld+json>{"broken": </script>'
    assert claims.check_page_claims(unquoted)[0]["category"] == "unparsed"
    single_quoted = "<script data-x=\"1\" type='application/ld+json' >{\"broken\": </script>"
    assert claims.check_page_claims(single_quoted)[0]["category"] == "unparsed"
    assert claims.check_page_claims("<main>Free returns on everything</main>")[0]["surface"] == "visible"


# ---- the page gate ----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def base() -> dict:
    return json.loads(gzip.decompress(FIXTURE.read_bytes()).decode("utf-8"))


def page_of(bundle: dict) -> str:
    return zlib.decompress(base64.b64decode(bundle["products"][0]["html_gz"])).decode("utf-8")


def with_page(bundle: dict, html: str) -> dict:
    b = copy.deepcopy(bundle)
    b["products"][0]["html_gz"] = base64.b64encode(zlib.compress(html.encode("utf-8"))).decode()
    return b


def fails(bundle: dict) -> set[str]:
    return {f["check"] for f in page_gate.judge(bundle)[0]["fails"]}


def test_real_page_has_no_claims_finding(base):
    assert "C01" not in fails(base)


@pytest.mark.parametrize("inject", [
    '<meta name="description" content="Buy X. Free delivery over &euro;50, fast EU dispatch &amp; 365-day returns." />',
    '<meta property="og:description" content="We ship EU-wide" />',
    '<script type="application/ld+json">{"@type":"FAQPage","mainEntity":[{"@type":"Question","acceptedAnswer":{"text":"We ship EU-wide from our hub."}}]}</script>',
    '<script type="application/ld+json">{"broken": </script>',
])
def test_gate_fails_a_page_with_an_unbacked_head_claim(base, inject):
    page = page_of(base)
    assert "</head>" in page
    assert "C01" in fails(with_page(base, page.replace("</head>", inject + "</head>", 1)))


def test_gate_fails_a_page_with_an_unbacked_visible_claim(base):
    page = page_of(base)
    area_marker = 'id="freshness"'
    assert area_marker in page
    broken = page.replace(area_marker, '><p>Fast EU-wide delivery and 365-day returns.</p><div ' + area_marker, 1)
    assert "C01" in fails(with_page(base, broken))


# ---- the PHP render guard ---------------------------------------------------------------------------------------------

def test_php_render_guard_catches_what_claims_py_catches(tmp_path):
    php = shutil.which("php")
    if not php:
        pytest.skip("php CLI not installed")
    strings = tmp_path / "strings.json"
    strings.write_text(json.dumps({"bad": BAD[:7] + SINGLES, "good": GOOD[:5] + GOOD[6:]}), encoding="utf-8")
    cp = subprocess.run([php, str(HARNESS), str(SEO), str(strings)], capture_output=True, text=True, timeout=120)
    assert cp.returncode == 0, cp.stdout + cp.stderr
    assert "B24 " in cp.stdout


# ---- the stored-copy worker -------------------------------------------------------------------------------------------

WORKER = ROOT / "scripts" / "seo" / "claims_audit" / "php" / "stored_copy.php"
WORKER_HARNESS = ROOT / "tests" / "seo" / "stored_copy_harness.php"


def _php_strings(text: str, marker: str) -> list[str]:
    import re
    m = re.search(marker, text, flags=re.S)
    assert m, marker
    return re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(1))


def test_worker_and_render_guard_use_the_same_rules_as_claims_py():
    want_rx = ["~" + pat + "~i" for _cat, pat, _why in claims.RULES]
    want_allowed = list(claims.ALLOWED)
    seo = SEO.read_text(encoding="utf-8")
    worker = WORKER.read_text(encoding="utf-8")
    assert _php_strings(seo, r"function envision_seo_unbacked_claim_patterns\(\) \{\s*return array\((.*?)\);\s*\}") == want_rx
    assert _php_strings(seo, r"function envision_seo_allowed_claim_phrases\(\) \{\s*return array\((.*?)\);\s*\}") == want_allowed
    assert _php_strings(worker, r"const SC_CLAIMS = array\((.*?)\);") == want_rx
    assert _php_strings(worker, r"const SC_ALLOWED = array\((.*?)\);") == want_allowed


def test_every_worker_write_is_a_compare_and_write():
    """Codex B24 round 1 P1: no write may rest on a stale scan. Every statement that changes data carries a value guard."""
    import re
    worker = WORKER.read_text(encoding="utf-8")
    for banned in ("->update(", "delete_post_meta(", "add_post_meta(", "update_post_meta("):
        assert banned not in worker, banned
    writes = re.findall(r'\$wpdb->query\( \$wpdb->prepare\( "((?:UPDATE|DELETE|INSERT)[^"]*)"', worker)
    assert len(writes) == 4, writes  # meta delete, content/excerpt apply, meta restore, content/excerpt restore
    for sql in writes:
        assert "MD5(" in sql or "NOT EXISTS" in sql, sql
        assert "post_type = 'product'" in sql or "NOT EXISTS" in sql, sql


def test_worker_library_harness():
    php = shutil.which("php")
    if not php:
        pytest.skip("php CLI not installed")
    cp = subprocess.run([php, str(WORKER_HARNESS), str(WORKER)], capture_output=True, text=True, timeout=120)
    assert cp.returncode == 0, cp.stdout + cp.stderr
    assert "SC " in cp.stdout


def test_driver_refuses_apply_without_a_dry_run_and_rollback_without_a_journal(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts" / "seo" / "claims_audit"))
    import fix_stored
    with pytest.raises(SystemExit):
        fix_stored.main(["apply", "--run", str(tmp_path / "B24-run-1")])
    with pytest.raises(SystemExit):
        fix_stored.main(["rollback", "--run", str(tmp_path / "B24-run-2")])


def test_driver_reports_a_failed_write_with_exit_1(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts" / "seo" / "claims_audit"))
    import fix_stored
    monkeypatch.setattr(fix_stored, "run_worker", lambda run_dir, mode, journal_in=None: {"mode": mode, "meta_deleted": 3, "failed": 1})
    d = tmp_path / "B24-run-3"
    d.mkdir()
    (d / "dry_result_1.json").write_text("{}")
    assert fix_stored.main(["apply", "--run", str(d)]) == 1
    monkeypatch.setattr(fix_stored, "run_worker", lambda run_dir, mode, journal_in=None: {"mode": mode, "meta_deleted": 3, "failed": 0})
    assert fix_stored.main(["apply", "--run", str(d)]) == 0


def test_every_territory_outside_the_uk_and_the_netherlands_is_a_wider_promise():
    """R21: the place list is derived from CLDR territory names (babel); any delivery sentence naming one must be flagged."""
    babel = pytest.importorskip("babel")
    import re
    terr = babel.Locale("en").territories
    skip = {"GB", "NL", "XA", "XB", "ZZ", "QO", "EU", "UN", "EZ"}
    missed = [n for code, n in terr.items() if re.fullmatch(r"[A-Z]{2}", code) and code not in skip
              and not claims.scan_text(f"We deliver to {n}.")]
    assert missed == []
    for ok in ("We deliver across the whole UK and the Netherlands.", "Delivers to Northern Ireland and the Scottish Highlands."):
        assert claims.scan_text(ok) == [], ok


def test_php_geography_rule_matches_python_on_accented_and_noun_first_wording():
    php = shutil.which("php")
    if not php:
        pytest.skip("php CLI not installed")
    pats = [r for _, r, _ in claims.RULES]
    code = ("$p = json_decode(file_get_contents($argv[1]), true); $hits = 0;"
            "foreach (array('We deliver to Côte d’Ivoire.', 'Global delivery.', 'We deliver to Samoa.', 'We serve Germany.') as $t) {"
            " foreach ($p as $r) { if (preg_match('~' . $r . '~i', $t)) { $hits++; break; } } } echo $hits;")
    f = ROOT / "tests" / "seo" / "_rules_tmp.json"
    f.write_text(json.dumps(pats), encoding="utf-8")
    try:
        cp = subprocess.run([php, "-r", code, str(f)], capture_output=True, text=True)
    finally:
        f.unlink(missing_ok=True)
    assert cp.stdout.strip() == "4", cp.stdout + cp.stderr
