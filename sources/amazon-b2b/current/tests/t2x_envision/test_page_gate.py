"""Envision page gate: the real captured page passes, and every rule fires on a deliberately broken copy.

The fixture is the live guest render of product 79676 (Crucial 32 GB DDR5-4800 UDIMM, the page the v2 spec was drawn
from) with its catalogue data, captured 2026-11-26. Each negative control changes one thing and must fail on exactly
the check that guards it, so a rule that stops firing shows up here.
"""
from __future__ import annotations

import base64
import copy
import gzip
import json
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision" / "page_gate"))
import catrules  # noqa: E402
import page_gate  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "t2x_envision" / "page_gate_79676.json.gz"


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


def test_real_page_passes(base):
    row = page_gate.judge(base)[0]
    assert row["verdict"] == "PASS", row["fails"]


# ---- data layer ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("change,check", [
    (lambda p: p.update(title="Revlon Colorstay Satin Ink Long Lasting Lipstick", cats=[30192]), "D05"),
    (lambda p: p.update(title="Murad Essential-C Toner Face Serum", cats=[29826]), "D05"),
    (lambda p: p.update(cats=[29897, 29964]), "D02"),
    (lambda p: p.update(cats=[26813]), "D03"),          # legacy flat bucket "Accessories"
    (lambda p: p.update(cats=[29896]), "D03"),          # department root "Memory (RAM)"
    (lambda p: p.update(lang="nl"), "D04"),
    (lambda p: p.update(brands=["Crucial", "Micron"]), "D06"),
    (lambda p: p.update(brands=["Logitech G"]), "D07"),
    (lambda p: p.update(brands=["Diverse Hersteller"]), "D07"),
    (lambda p: p.update(title="Microsoft Windows 11 Pro 64-bit OEM"), "D09"),
    (lambda p: p.update(cats=[30250]), "D09"),
    (lambda p: p.update(gtin="0649528905636"), "D10"),
    (lambda p: p.update(title="Crucial 32 GB DDR5 � UDIMM"), "D12"),
    (lambda p: p.update(nl=99999999, nl_cats=[29897], cat_translations={"29897": 51111}), "D13"),
    (lambda p: p.update(price="0"), "D14"),
    (lambda p: p.update(image=0), "D15"),
])
def test_data_rule_fires(base, change, check):
    b = copy.deepcopy(base)
    change(b["products"][0])
    assert check in fails(b)


def test_duplicate_sku_fires(base):
    b = copy.deepcopy(base)
    b["dup_skus"] = {b["products"][0]["sku"]: 2}
    assert "D11" in fails(b)


def test_unpublished_fires(base):
    b = copy.deepcopy(base)
    b["products"][0]["status"] = "draft"
    assert "D01" in fails(b)


# ---- page layer ------------------------------------------------------------------------------------------------------

def _first_card(html: str, section: str) -> str:
    i = html.index(f'id="{section}"')
    j = html.index('<a class="v2card" href="', i) + len('<a class="v2card" href="')
    return html[j:html.index('"', j)]


@pytest.mark.parametrize("mutate,check", [
    (lambda h: h.replace('id="crumb"', 'id="crumb-x"', 1), "S02"),
    (lambda h: h.replace('id="freshness"', 'id="fresh-x"', 1), "S02"),
    (lambda h: h[:h.index('id="crumb"')] + h[h.index('id="crumb"'):].replace("Desktop &amp; Laptop Memory</a>", "Mice</a>", 1), "S04"),
    (lambda h: h.replace("Brand: Crucial · more from Crucial", "Brand: Kingston · more from Kingston", 1), "S05"),
    (lambda h: h.replace("<b>EAN</b> 0649528905635", "<b>EAN</b> 0649528905642", 1), "S06"),
    (lambda h: h.replace("</head>", '<script type="application/ld+json">{"aggregateRating":{"ratingValue":5}}</script></head>', 1), "S11"),
    (lambda h: h.replace('<h2 class="sec__h" id="similar-h">', '<a href="https://www.amazon.co.uk/dp/B0">buy</a><h2 class="sec__h" id="similar-h">', 1), "S12"),
    (lambda h: h.replace('id="videos-h">', 'id="videos-h"><iframe src="https://www.youtube.com/embed/x"></iframe>', 1), "S13"),
    (lambda h: h.replace('id="freshness">', 'id="freshness"><div class="t2x-staff">Staff only</div>', 1), "S14"),
    (lambda h: h.replace('alt="Crucial DDR5 UDIMM module product shot" sizes', 'alt="" sizes', 1), "S15"),
    (lambda h: h.replace('<h2 class="sec__h" id="similar-h">Similar products</h2>', '<h2 class="sec__h" id="similar-h">Similar products</h2><p>Also on Amazon</p>', 1), "S16"),
    (lambda h: h.replace('<h2 class="sec__h" id="similar-h">Similar products</h2>', '<h2 class="sec__h" id="similar-h">Similar products</h2><p>£0.00</p>', 1), "S17"),
    (lambda h: h.replace('<a href="#specs">Details</a>', '<a href="#nowhere">Details</a>', 1), "S19"),
    (lambda h: h.replace('<h1 class="ttl">', '<h1>Extra</h1><h1 class="ttl">', 1), "S20"),
])
def test_page_rule_fires(base, mutate, check):
    html = page_of(base)
    broken = mutate(html)
    assert broken != html, "mutation did not apply"
    assert check in fails(with_page(base, broken))


def test_blocks_out_of_order_fire(base):
    html = page_of(base)
    i = html.index('<section class="sec" id="similar"')
    j = html.index("</section>", i) + len("</section>")
    sim = html[i:j]
    html = html[:i] + html[j:]
    k = html.index('<footer class="fresh" id="freshness"')
    assert "S03" in fails(with_page(base, html[:k] + sim + html[k:]))


def test_empty_block_fires(base):
    html = page_of(base)
    i = html.index('<section class="sec" id="description"')
    j = html.index("</section>", i) + len("</section>")
    empty = '<section class="sec" id="description" aria-labelledby="description-h"><h2 class="sec__h" id="description-h">Product description</h2></section>'
    assert "S08" in fails(with_page(base, html[:i] + empty + html[j:]))


def test_similar_from_another_department_fires(base):
    b = copy.deepcopy(base)
    u = _first_card(page_of(b), "similar")
    b["cards"][u] = dict(b["cards"][u], cats=[29819])  # Peripherals > Mice
    assert "S09" in fails(b)


def test_more_from_brand_other_brand_fires(base):
    b = copy.deepcopy(base)
    u = _first_card(page_of(b), "morebrand")
    b["cards"][u] = dict(b["cards"][u], brands=["Kingston"])
    assert "S10" in fails(b)


def test_not_rendered_fires(base):
    b = copy.deepcopy(base)
    b["products"][0].update(http=500, html_gz="")
    assert "S01" in fails(b)


# ---- rule units ------------------------------------------------------------------------------------------------------

def test_gtin_check_digit():
    assert catrules.gtin_ok("0649528905635") and catrules.gtin_ok("4006381333931")
    assert not catrules.gtin_ok("0649528905636") and not catrules.gtin_ok("12345") and not catrules.gtin_ok("06495289O5635")


def test_beauty_words_do_not_hit_it_products():
    for t in ("HP 26X High Yield Black Original LaserJet Toner Cartridge", "Epson 503XL Ink", "WD Elements 2TB External Hard Drive",
              "Samsung Odyssey G5 27 inch monitor", "Logitech MX Master 3S mouse"):
        assert not catrules.is_beauty_title(t), t
    for t in ("Revlon Colorstay Satin Ink Long Lasting Lipstick", "Armaf Odyssey Oud Eau de Parfum 100ml", "Wella Elements Renewing Shampoo"):
        assert catrules.is_beauty_title(t), t


# ---- certificate file (read by the Envision ads engine) --------------------------------------------------------------

def _row(pid: int, ok: bool) -> dict:
    return {"id": pid, "verdict": "PASS" if ok else "FAIL", "fails": [] if ok else [{"check": "D05", "msg": "x"}], "warns": []}


def test_certificates_pass_fail_and_withdrawal(tmp_path):
    f = tmp_path / "certified_pages.json"
    page_gate.write_certificates(f, [_row(1, True), _row(2, False)], "2026-11-26T21:00:00Z")
    rows = {r["store_id"]: r for r in json.loads(f.read_text())["products"]}
    assert rows[1]["certified"] is True and rows[1]["certified_at"] == "2026-11-26T21:00:00Z"
    assert rows[2]["certified"] is False and rows[2]["failed_checks"] == ["D05"]
    # still passing: first certification time kept; now failing: withdrawn; unchecked rows kept
    page_gate.write_certificates(f, [_row(1, True), _row(3, True)], "2026-11-26T22:00:00Z")
    page_gate.write_certificates(f, [_row(3, False)], "2026-11-26T23:00:00Z")
    rows = {r["store_id"]: r for r in json.loads(f.read_text())["products"]}
    assert rows[1]["certified_at"] == "2026-11-26T21:00:00Z"
    assert rows[3]["certified"] is False and rows[2]["certified"] is False
    assert not list(tmp_path.glob("*.tmp"))


def test_certificates_never_trust_a_corrupt_file(tmp_path):
    f = tmp_path / "certified_pages.json"
    f.write_text('{"products": [{"store_id": 9, "certified": true', encoding="utf-8")
    page_gate.write_certificates(f, [_row(1, True)], "2026-11-26T21:00:00Z")
    ids = [r["store_id"] for r in json.loads(f.read_text())["products"]]
    assert ids == [1]


# ---- Codex round 1 regressions ---------------------------------------------------------------------------------------

def test_incomplete_collection_cannot_pass(base):
    b = copy.deepcopy(base)
    b["products"] = []
    with pytest.raises(page_gate.IncompleteRun):
        page_gate.judge(b)
    b = copy.deepcopy(base)
    b["requested"] = [79676, 79677]
    with pytest.raises(page_gate.IncompleteRun):
        page_gate.judge(b)


def _drop_block(html: str, opener: str, closer: str) -> str:
    i = html.index(opener)
    return html[:i] + html[html.index(closer, i) + len(closer):]


def test_block_with_data_but_missing_fails(base):
    html = _drop_block(page_of(base), '<section class="sec" id="specs"', "</section>")
    assert "S07" in fails(with_page(base, html))
    html = _drop_block(page_of(base), '<details class="v2line" id="docs"', "</details>")
    assert "S07" in fails(with_page(base, html))


def test_offsite_documents_do_not_require_the_docs_block(base):
    b = copy.deepcopy(base)
    b["products"][0]["documents_onsite"] = 0
    b["products"][0]["expect"]["docs"] = False   # the theme drops off-site documents
    html = _drop_block(page_of(b), '<details class="v2line" id="docs"', "</details>")
    assert "S07" not in fails(with_page(b, html))


@pytest.mark.parametrize("href,bad", [
    ("https://evilenvision-connect.com/x", True), ("//evil.example/x", True), ("HTTPS://Evil.Example/x", True),
    ("https://www.envision-connect.com/x", False), ("https://envision-connect.com/x", False), ("#specs", False),
    ("mailto:sales@envision-connect.com", False),
])
def test_offsite_link_host_matching(base, href, bad):
    html = page_of(base).replace('<h2 class="sec__h" id="similar-h">', f'<a href="{href}">x</a><h2 class="sec__h" id="similar-h">', 1)
    assert ("S12" in fails(with_page(base, html))) is bad


def test_guest_price_follows_the_store_setting(base):
    b = copy.deepcopy(base)
    html = page_of(b).replace('<h2 class="sec__h" id="similar-h">', "<p>Price: £123.45</p>" + '<h2 class="sec__h" id="similar-h">', 1)
    b = with_page(b, html)
    assert "S18" not in fails(b)          # prices public (founder 2026-11-11)
    b["show_prices"] = False
    assert "S18" in fails(b)
    b["show_prices"] = None
    assert "S18" in fails(b)              # unknown setting fails closed


def test_hardware_is_not_beauty_or_a_service():
    assert not catrules.is_beauty_title("Daikin Air Conditioner 2.5 kW wall unit")
    assert not catrules.is_beauty_title("Screen cleanser spray 250 ml for monitors")
    assert catrules.is_beauty_title("label.m Amaranth Thickening Conditioner 300 ml")
    assert not catrules.is_service("Lenovo ThinkPad E14 laptop with 3-year warranty")
    assert not catrules.is_service("Dell OptiPlex 7020 with Microsoft Windows 11 Pro")
    assert catrules.is_service("HP 3-year Care Pack next business day")
    assert catrules.is_service("Microsoft Windows 11 Pro 64-bit, German language, OEM")


# ---- Codex round 2 regressions ---------------------------------------------------------------------------------------

def test_bundle_without_manifest_or_products_cannot_pass(base):
    b = copy.deepcopy(base)
    del b["requested"]
    with pytest.raises(page_gate.IncompleteRun):
        page_gate.judge(b)
    b = copy.deepcopy(base)
    b.update(products=[], requested=[])
    assert page_gate.judge(b) == []          # main() turns an empty result into NONE (--since) or ERROR, never PASS


def test_empty_buy_box_fails(base):
    html = page_of(base)
    i = html.index('<div class="pdp__bb" id="col-buybox">')
    j = html.index('<div class="pdp__below" id="below">')
    broken = html[:i] + '<div class="pdp__bb" id="col-buybox"></div>\n\t' + html[j:]
    assert "S21" in fails(with_page(base, broken))


def test_missing_main_photo_fails(base):
    html = page_of(base)
    i = html.index('<img id="gal-main"')
    broken = html[:i] + html[html.index(">", i) + 1:]
    assert "S15" in fails(with_page(base, broken))


def test_description_the_theme_would_show_must_be_on_the_page(base):
    html = _drop_block(page_of(base), '<section class="sec" id="description"', "</section>")
    assert "S07" in fails(with_page(base, html))


def test_block_the_theme_has_nothing_for_must_not_show(base):
    b = copy.deepcopy(base)
    b["products"][0]["expect"]["videos"] = False
    assert "S08" in fails(b)


def test_unknown_theme_answer_is_only_a_warning_and_raw_data_still_counts(base):
    b = copy.deepcopy(base)
    b["products"][0]["expect"]["specs"] = None
    row = page_gate.judge(b)[0]
    assert row["verdict"] == "PASS" and any(w["check"] == "S07" for w in row["warns"])


def test_localised_byline_passes_and_wrong_brand_link_fails(base):
    html = page_of(base)
    nl = html.replace("Brand: Crucial · more from Crucial", "Merk: Crucial · meer van Crucial", 1)
    assert nl != html and "S05" not in fails(with_page(base, nl))
    wrong = html.replace('class="byline"><a href="https://envision-connect.com/brand/crucial/"',
                         'class="byline"><a href="https://envision-connect.com/brand/kingston/"', 1)
    assert wrong != html and "S05" in fails(with_page(base, wrong))


# ---- D16 duplicate price meta (2026-11-27) ---------------------------------------------------------------------------

def test_duplicate_price_rows(base):
    b = copy.deepcopy(base)
    b["products"][0]["price_meta"] = [{"key": "_price", "rows": 2, "values": ["54.83", "49.99"]}]
    assert "D16" in fails(b)
    b["products"][0]["price_meta"] = [{"key": "_price", "rows": 2, "values": ["54.83"]},
                                      {"key": "_sale_price", "rows": 2, "values": [""]}]
    row = page_gate.judge(b)[0]
    assert "D16" not in {x["check"] for x in row["fails"]} and sum(x["check"] == "D16" for x in row["warns"]) == 2
