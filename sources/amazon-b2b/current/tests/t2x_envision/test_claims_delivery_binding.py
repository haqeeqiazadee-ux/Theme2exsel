"""Board B24 follow-up (3 Dec 2026): a delivery claim is shipping wording BOUND to a destination, time, speed or guarantee.

Six public pages tripped the geography rules although they promise nothing about delivery: "One Touch delivers a fuss-free ... backup
experience that lets you work anywhere", "this 26TB EMEA model ... ships with a USB-A cable", and the page template's "Product reference: X/EU Sold by
Envision Connect BV Delivery delivers across the whole UK". The rules now bind the verb to the place (delivery verb, a destination preposition,
the place; or the place right before the verb) instead of any place within a loose window. No phrase allow-list was added.

Mutation check: the old rule texts are kept below; the six phrases MUST be flagged by them, so a test that passes proves the new rule is what
lets them through. Real promises (next-day, within 24 hours, guaranteed dispatch, other countries) MUST still be flagged."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision" / "page_gate"))
import claims  # noqa: E402

OLD_VERBS = (r"(?:deliver(?:y|ies|s|ing|ed)?|ships?|shipped|shipments?|shipping|dispatch(?:ed|es)?|we\s+suppl(?:y|ies)|"
             r"suppl(?:y|ies|ying)\s+(?:to|across|throughout)|serves?|serving)")
OLD_VERB_AFTER = r"(?:deliver(?:y|ies|s|ing|ed)?|ships?|shipped|shipments?|shipping|dispatch(?:ed|es)?)"
OLD_RULES = [
    r"\b" + OLD_VERBS + r"\b[^.!?\n<>]{0,90}?(?<!northern )\b(?:" + claims.OTHER_PLACES + r")\b",
    r"(?<!northern )\b(?:" + claims.OTHER_PLACES + r")\b[^.!?\n<>]{0,60}?\b" + OLD_VERB_AFTER + r"\b",
]

# the wording on the six pages (as the page prints it), not a claim about delivery
NOT_CLAIMS = [
    "Product reference: MU-PH2T0S/EU Sold by Envision Connect BV Delivery delivers across the whole UK",
    "Product reference: MU-PH8T0S/EU Sold by Envision Connect BV Delivery delivers across the whole UK",
    "Keep confidential files simple. This 26TB EMEA model is black and ships with a USB-A cable and AC adapter.",
    "With USB-C connectivity, One Touch delivers a fuss-free, clutter-free backup experience that lets you work anywhere, anytime. Built to perform with",
    "USB-C connectivity, One Touch delivers a fuss-free, clutter-free backup experience that lets you work anywhere, anytime. More from Seagate",
    "The drive ships with a USB cable. Available in the EMEA region.",
    "Ideal for teams across the world: the app delivers reports to your phone.",
]

# real promises that must still fail the claims check
STILL_CLAIMS = [
    "We offer next-day delivery on all orders.",
    "Your order is delivered in 2 days.",
    "Guaranteed dispatch today.",
    "Ships within 24 hours.",
    "We deliver anywhere in the world.",
    "We ship worldwide.",
    "We deliver to Germany.",
    "We deliver across the whole UK, the Netherlands and Germany.",
    "Delivery to Canada and Australia in 5 days.",
    "Germany delivery included.",
    "Orders to Spain ship free.",
    "Delivers worldwide.",
    "We ship to the EU.",
    "We deliver your order anywhere.",
    "We ship every parcel worldwide.",
    "Delivery available for customers in France.",
    "Fast delivery to Ireland.",
    "Germany is among the countries where we deliver.",
    "Customers in Germany can have their orders delivered.",
    "For Germany customers, orders can be shipped.",
    "We deliver très quickly to Germany.",
    "UK/EU delivery is available.",
]


def _delivery(text: str) -> list[dict[str, str]]:
    return [f for f in claims.scan_text(text) if f["category"] == "delivery"]


@pytest.mark.parametrize("text", NOT_CLAIMS)
def test_wording_that_promises_no_delivery_passes(text):
    assert _delivery(text) == []


@pytest.mark.parametrize("text", STILL_CLAIMS)
def test_real_delivery_promises_still_fail(text):
    assert _delivery(text), text


@pytest.mark.parametrize("text", NOT_CLAIMS[:5])
def test_mutation_the_old_rules_flagged_the_six_pages(text):
    t = claims._strip_allowed(text)
    assert any(re.search(rx, t, re.I) for rx in OLD_RULES), "the old geography rules no longer flag this: the test proves nothing"


def test_the_two_rules_are_the_ones_the_php_guard_mirrors():
    texts = [pat for cat, pat, _w in claims.RULES if cat == "delivery"]
    assert OLD_RULES[0] not in texts and OLD_RULES[1] not in texts
    assert any(r"ships?(?!\s+with\b)" in pat for pat in texts)


def test_a_place_that_is_part_of_a_product_reference_is_not_a_place():
    assert _delivery("Product reference: MU-PH2T0S/EU Sold by Envision Connect BV Delivery delivers across the whole UK") == []


PHP_TEXTS = NOT_CLAIMS + STILL_CLAIMS + ["We deliver très quickly to Germany", "Customers in Zürich can have their orders delivered"]


def test_php_guard_and_python_agree_on_the_two_tightened_rules():
    import json
    import shutil
    import subprocess
    php = shutil.which("php")
    if not php:
        pytest.skip("php CLI not installed")
    idx = [i for i, (cat, pat, _w) in enumerate(claims.RULES) if cat == "delivery" and "OTHER_PLACES" not in pat
           and (r"ships?(?!\s+with\b)" in pat)]
    assert len(idx) == 2
    pats = [claims.RULES[i][1] for i in idx]
    texts = [claims._strip_allowed(t) for t in PHP_TEXTS]
    want = [[bool(re.search(pt, t, re.I)) for pt in pats] for t in texts]
    f = ROOT / "tests" / "seo" / "_delivery_binding_tmp.json"
    f.write_text(json.dumps({"p": pats, "t": texts}), encoding="utf-8")
    code = ("$d = json_decode(file_get_contents($argv[1]), true); $o = array();"
            "foreach ($d['t'] as $t) { $r = array(); foreach ($d['p'] as $p) { $r[] = preg_match('~' . $p . '~i', $t) === 1; } $o[] = $r; }"
            "echo json_encode($o);")
    try:
        cp = subprocess.run([php, "-r", code, str(f)], capture_output=True, text=True)
    finally:
        f.unlink(missing_ok=True)
    got = json.loads(cp.stdout)
    assert got == want, [(t, g, w) for t, g, w in zip(texts, got, want) if g != w]
