"""Duplicate-listing criterion (2 Dec 2026): linked Polylang translations are never duplicates; brand + MPN + variant/pack/model
suffix + title overlap must agree. Cases are the real pairs Codex found wrong in the first plan, plus the safe ones."""
import importlib.util
import sys
from pathlib import Path

import pytest

PUB = Path(__file__).resolve().parents[2] / "roadmap/phase2/amazon_own/prototype/publish"
spec = importlib.util.spec_from_file_location("duplicate_listings", PUB / "duplicate_listings.py")
dl = importlib.util.module_from_spec(spec)
sys.modules["duplicate_listings"] = dl
spec.loader.exec_module(dl)


def L(i, title, sku, brand="", **kw):
    return {"id": i, "title": title, "sku": sku, "brand": brand, **kw}


SAFE = [
    (L(1, "Brother TN-248BK Black Toner. Prints up to 1,000 pages.", "TN-248BK", "Brother"), L(2, "Brother Toner TN-248BK Black", "TN248BK", "Brother")),
    (L(1, "Brother TN-2510XL The Brother TN2510XL Black Toner Cartridge. Prints up to 3,000 pages.", "TN-2510XL", "Brother"),
     L(2, "Brother Toner TN-2510XLschwarz", "TN2510XL", "Brother")),
    (L(1, "Dell U2724D Monitor", "DELL-U2724D", "Dell"), L(2, "Dell U2724D Monitor (DELL-U2724D)", "DELL-U2724D", "Dell")),
    (L(1, "Epson C13T16214012/16 Ink cartridge black 175 pages", "C13T16214012", "Epson"),
     L(2, "Epson 16 Pen and Crossword DURABrite Ultra Single Black Ink (C13T16214012)", "235M204", "Epson")),
]
UNSAFE = {
    "plus model": (L(1, "Synology DS423+ 4 Bay Desktop NAS", "DS423", "Synology"), L(2, "SYNOLOGY NAS 4-way DiskStation DS423", "DS423", "Synology")),
    "capacity": (L(1, "IBM 2TB SATA HDD", "00AJ137", "IBM"), L(2, "IBM HDD 600GB 10K SAS", "00AJ137", "IBM")),
    "different product type": (L(1, "IBM 1024 MB (2 X 512 MB) SDRAM", "46C0000", "IBM"), L(2, "IBM CABLE 06M", "46C0000", "IBM")),
    "pack size": (L(1, "Canon Twinpack PG-510 Black Printer Ink", "2970B010", "Canon"), L(2, "Canon PG510 Ink Cartridge - Black single", "2970B010", "Canon")),
    "xl vs standard": (L(1, "Brother TN-2510 Black Toner", "TN-2510", "Brother"), L(2, "Brother TN-2510XL Black Toner", "TN-2510XL", "Brother")),
    "brand": (L(1, "HP 106A toner", "W1106A", "HP"), L(2, "Canon 106A toner", "W1106A", "Canon")),
}


@pytest.mark.parametrize("a,b", SAFE)
def test_the_safe_pairs_are_duplicates(a, b):
    assert dl.classify([a, b])[0] == dl.DUPLICATE


@pytest.mark.parametrize("name", list(UNSAFE))
def test_the_unsafe_pairs_are_identity_conflicts(name):
    a, b = UNSAFE[name]
    cls, why = dl.classify([a, b])
    assert cls == dl.CONFLICT, (name, why)


def tr(i, lang, other_id, other_lang):
    return {"id": i, "lang": lang, "translations": {lang: i, other_lang: other_id}}


def test_a_linked_nl_translation_is_never_a_duplicate():
    en = L(10, "HP 142A Original Black LaserJet Toner Cartridge", "W1420A", "HP", **tr(10, "en", 20, "nl"))
    nl = L(20, "HP 142A originele zwarte LaserJet-tonercartridge", "W1420A", "HP", **tr(20, "nl", 10, "en"))
    assert dl.translation_linked(en, nl) and dl.translation_linked(nl, en)
    assert dl.classify([en, nl])[0] == dl.TRANSLATION   # titles share nothing but model: still not retired
    sv, retire = dl.retire_candidates([en, nl], advertised=set(), certified=set())
    assert retire == []


def test_a_link_must_be_reciprocal_and_cross_language():
    en = L(10, "x", "S1", "HP", **tr(10, "en", 20, "nl"))
    nl = {"id": 20, "lang": "nl", "translations": {"nl": 20}}              # does not name 10 back
    same = {"id": 21, "lang": "en", "translations": {"en": 21, "nl": 10}}  # same language
    assert not dl.translation_linked(en, nl) and not dl.translation_linked(en, same)
    assert not dl.translation_linked({"id": 1}, {"id": 2})                 # no Polylang data: nothing is a translation


def test_triple_keeps_the_translation_and_retires_only_the_unlinked_copy():
    en = L(10, "Brother LC3213 Value Pack", "LC3213VAL", "Brother", **tr(10, "en", 30, "nl"))
    other = L(20, "Brother LC-3213VAL Ink Cartridge", "LC3213VAL", "Brother")
    nl = L(30, "Brother LC3213VAL inktcartridge 4 stuk(s)", "LC3213VAL", "Brother", **tr(30, "nl", 10, "en"))
    cls, _ = dl.classify([en, other, nl])
    assert cls == dl.DUPLICATE
    sv, retire = dl.retire_candidates([en, other, nl], advertised=set(), certified=set())
    assert sv["id"] == 10 and [d["id"] for d in retire] == [20]


def test_survivor_order_advertised_priced_certified_orders_lower_id():
    a, b, c, d = (L(i, "t", "s") for i in (4, 3, 2, 1))
    c["orders"], b["reg"] = 5, "9.99"
    assert dl.retire_candidates([a, b, c, d], set(), set())[0]["id"] == 3                       # priced beats orders
    assert dl.retire_candidates([a, b, c, d], {"4"}, set())[0]["id"] == 4                       # advertised beats priced
    assert dl.retire_candidates([L(4, "t", "s"), L(3, "t", "s")], set(), {"4"})[0]["id"] == 4   # certified beats lower id
    assert dl.retire_candidates([L(4, "t", "s", orders=1), L(3, "t", "s")], set(), set())[0]["id"] == 4
    assert dl.retire_candidates([L(4, "t", "s"), L(3, "t", "s")], set(), set())[0]["id"] == 3   # lower id last


def test_multi_word_brand_words_are_not_shared_title_tokens():
    a = L(1, "Hewlett Packard RAM Module", "SK12345", "Hewlett Packard")
    b = L(2, "Hewlett Packard Network Cable", "SK12345", "Hewlett Packard")
    assert not dl.title_overlap_ok(a, b) and dl.classify([a, b])[0] == dl.CONFLICT
    c = L(3, "Hewlett Packard 16GB RAM Module", "SK12345", "Hewlett Packard")
    assert dl.title_overlap_ok(a, c)   # a real shared word (RAM / module) still passes


def test_a_linked_translation_whose_primary_is_not_the_survivor_is_refused_not_retired():
    """Codex final QA P1 (2 Dec 2026): another duplicate wins the survivor order, so the losing primary AND its linked
    translation both landed on the retire list - the mistake caught by hand that day. The code now refuses the cluster."""
    en = L(10, "Brother LC3213 Value Pack", "LC3213VAL", "Brother", **tr(10, "en", 30, "nl"))
    nl = L(30, "Brother LC3213VAL inktcartridge 4 stuk(s)", "LC3213VAL", "Brother", **tr(30, "nl", 10, "en"))
    winner = L(20, "Brother LC-3213VAL Ink Cartridge", "LC3213VAL", "Brother", reg="9.99")      # priced: wins the survivor order
    with pytest.raises(dl.TranslationRetirementRefused) as err:
        dl.retire_candidates([en, nl, winner], advertised=set(), certified=set())
    assert "10" in str(err.value) and "30" in str(err.value) and "20" in str(err.value)


def test_negative_control_same_cluster_with_the_primary_as_survivor_retires_only_the_unlinked_copy():
    en = L(10, "Brother LC3213 Value Pack", "LC3213VAL", "Brother", reg="9.99", **tr(10, "en", 30, "nl"))
    nl = L(30, "Brother LC3213VAL inktcartridge 4 stuk(s)", "LC3213VAL", "Brother", **tr(30, "nl", 10, "en"))
    other = L(20, "Brother LC-3213VAL Ink Cartridge", "LC3213VAL", "Brother")
    sv, retire = dl.retire_candidates([en, nl, other], advertised=set(), certified=set())
    assert sv["id"] == 10 and [d["id"] for d in retire] == [20]


def test_a_translation_survivor_keeps_its_primary_and_a_lone_translation_pair_never_refuses():
    en = L(10, "HP 142A Original Black LaserJet Toner Cartridge", "W1420A", "HP", **tr(10, "en", 20, "nl"))
    nl = L(20, "HP 142A originele zwarte LaserJet-tonercartridge", "W1420A", "HP", **tr(20, "nl", 10, "en"))
    sv, retire = dl.retire_candidates([en, nl], advertised={"20"}, certified=set())            # the Dutch post advertised: survives
    assert sv["id"] == 20 and retire == []
