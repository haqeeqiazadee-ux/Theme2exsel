"""assign_cats.py breadcrumb step (controller 2026-11-30): a reviewed Amazon UK breadcrumb -> store leaf table places only
products nothing else could place; ambiguous breadcrumbs are listed as held on purpose and never mapped.
UPI B3: the breadcrumb is read from rainforest_raw/<product_key>.json; a pre-B3 payload (EAN only) is resolved first."""
import importlib.util
import json
from pathlib import Path

import pytest

DIR = Path(__file__).resolve().parents[2] / "scripts/t2x_envision/m360_t0t2"
TABLE = json.loads((DIR / "category_breadcrumbs.json").read_text(encoding="utf-8"))
STORE_LEAVES = {32635}   # Health & Beauty (Consumer & Other), a leaf on the store 2026-11-30


@pytest.fixture()
def ac(tmp_path):
    spec = importlib.util.spec_from_file_location("assign_cats", DIR / "assign_cats.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.RAINFOREST_RAW = tmp_path
    mod.RESOLVER = lambda reqs: pytest.fail(f"no UPI lookup expected: {reqs}")
    return mod


def record(ac, key, crumbs, title="Plain Name 12g", category="Balms", source="rainforest"):
    (ac.RAINFOREST_RAW / f"{key}.json").write_text(json.dumps({"product": {"categories": [{"name": c} for c in crumbs]}}),
                                                   encoding="utf-8")
    return {"product_key": int(key), "ean": f"50{key}", "title": title, "category": category, "brand": "Somebrand",
            "source": source}


def test_table_shape():
    keys = list(TABLE["map"])
    assert keys == sorted(keys) and all(k == k.lower() and " > " in k for k in keys)
    assert set(TABLE["map"].values()) <= STORE_LEAVES
    assert not set(TABLE["map"]) & set(TABLE["held_on_purpose"])


def test_mapped_breadcrumb_places_a_product_nothing_else_places(ac):
    d = record(ac, "111", ["Beauty", "Skin Care", "Lips", "Balms"])
    assert ac.place(d, {}) == (32635, "breadcrumb:beauty > skin care > lips > balms")


def test_breadcrumb_held_on_purpose_stays_held(ac):
    d = record(ac, "222", ["Home & Kitchen", "Grocery", "Home Care & Cleaning", "Cleaning Tools", "Wet & Dry Mops",
                           "Flat Mops"], title="Vileda Flat Mop Set", category="Flat Mops")
    cid, why = ac.place(d, {})
    assert cid is None and why.startswith("no rule for")


def test_breadcrumb_is_last_earlier_rules_win(ac):
    d = record(ac, "333", ["Beauty", "Skin Care", "Lips", "Balms"], title="Logitech MX Keys keyboard", category="")
    assert ac.place(d, {})[1] == "title head noun"
    assert ac.place(dict(d, category="lip balms"), {"lip balms": 99})[1] == "learned:lip balms"


def test_needs_the_full_path_and_a_rainforest_source(ac):
    assert ac.place(record(ac, "444", ["Lips", "Balms"]), {})[0] is None                       # partial path
    assert ac.place(record(ac, "555", ["Beauty", "Skin Care", "Lips", "Balms"], source="icecat"), {})[0] is None
    assert ac.place({"product_key": 666, "ean": "666", "title": "Plain Name", "category": "Balms", "source": "rainforest"},
                    {})[0] is None


def test_breadcrumb_is_read_by_product_key_not_by_ean(ac):
    d = record(ac, "777", ["Beauty", "Skin Care", "Lips", "Balms"])
    (ac.RAINFOREST_RAW / f"{d['ean']}.json").write_text(json.dumps({"product": {"categories": [{"name": "Wrong"}]}}),
                                                        encoding="utf-8")
    assert ac.breadcrumb(d) == "beauty > skin care > lips > balms"


def test_pre_b3_payload_resolves_its_ean_through_the_upi(ac, tmp_path):
    asked = []

    def fake(reqs):
        asked.extend(reqs)
        return [(888, "RESOLVED", [888], "GTIN-00000000000888") if v == "5000888" else (None, "AMBIGUOUS", [1, 2], None)
                for _, v, _ in reqs]
    ac.RESOLVER = fake
    record(ac, "888", ["Beauty", "Skin Care", "Lips", "Balms"])
    legacy = {"ean": "5000888", "title": "Plain Name 12g", "category": "Balms", "source": "rainforest"}
    assert ac.place(legacy, {}) == (32635, "breadcrumb:beauty > skin care > lips > balms")
    # an unresolved EAN gets no breadcrumb, even when a record saved under that EAN exists
    (ac.RAINFOREST_RAW / "5000999.json").write_text(json.dumps({"product": {"categories": [
        {"name": n} for n in ["Beauty", "Skin Care", "Lips", "Balms"]]}}), encoding="utf-8")
    assert ac.place(dict(legacy, ean="5000999"), {})[0] is None
    assert asked == [("gtin", "5000888", ()), ("gtin", "5000999", ())]


def test_pre_b3_record_under_the_ean_is_still_read_for_a_resolved_product(ac):
    ac.RESOLVER = lambda reqs: [(444, "RESOLVED", [444], "GTIN-00000000000444") for _ in reqs]
    (ac.RAINFOREST_RAW / "5000444.json").write_text(json.dumps({"product": {"categories": [
        {"name": n} for n in ["Beauty", "Skin Care", "Lips", "Balms"]]}}), encoding="utf-8")
    docs = ac.with_keys([{"ean": "5000444", "source": "rainforest"}, {"ean": "5000445", "source": "icecat"}])
    assert docs[0]["product_key"] == 444 and "product_key" not in docs[1]   # icecat payloads never need the lookup
    assert ac.breadcrumb(docs[0]) == "beauty > skin care > lips > balms"
