"""M10b exit tests (2026-11-30): the Media360 publish path resolves product_key through the UPI first and creates a Woo product
only for a RESOLVED product with no listing on that store. One test per operational path; every path refuses AMBIGUOUS and
CONFLICT identities, including create. The store workers find nothing by _global_unique_id, ff_ean or SKU."""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / "roadmap/phase2/amazon_own/prototype/publish"
OPS = ROOT / "reports/envision_bestseller_b2b/20261124_t0t2_b1/ops"   # the t0t2 batch tools (batches 2..N run these copies)
WORKERS = {"pick": (PUB / "exsel_pick_worker.php", "exsel_upi_target"), "meta": (PUB / "m360_meta_worker.php", "m360_upi_target"),
           "docs": (OPS / "docs_worker.php", "docw_upi_target"), "gapfill": (OPS / "gapfill" / "gapfill_worker.php", "gapw_upi_target")}
CENSUS = PUB / "upi_listing_census.php"
# a find = a query that selects products by an identifier value (meta_key/meta_value SQL, get_posts meta_query, the SKU
# lookup); reading the identity meta of the one UPI-decided post id (the fingerprint re-check) is not a find
LEGACY_FIND = re.compile(r"wc_get_product_id_by_sku|\$wpdb|meta_key'\s*=>\s*'(_sku|_global_unique_id|ff_ean|envision_gtin14|"
                         r"exsel_gtin14|exsel_universal_id)'")
STORE = "envision-connect.com"
P, OTHER = 101, 202


def load():
    spec = importlib.util.spec_from_file_location("upi_publish", PUB / "upi_publish.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["upi_publish"] = mod   # dataclasses resolve the module by name
    spec.loader.exec_module(mod)
    return mod


up = load()


class Fake:
    """Payload identity by (ean, asin); store listings by Woo id; store SKUs by SKU."""

    def __init__(self, payload, listings=None, skus=None):
        self.p, self.li, self.sk = payload, listings or {}, skus or {}

    def payload(self, ean, asin):
        return self.p

    def identifiers(self, key):
        return {"universal_ids": [f"GTIN-{key}"], "gtins": ["05000000000018"], "asins": ["B0OTHERASN"]}

    def store_listing(self, store, row):
        return self.li.get(row["id"], up.Ident(None, None, "UNKNOWN"))

    def store_sku(self, store, sku):
        return self.sk.get(sku, up.Ident(None, None, "UNKNOWN"))


RES = up.Ident(P, "GTIN-05000000000001", "RESOLVED")


ROW = {"sku": "B0TESTASIN", "stamp": "GTIN-05000000000001", "gtins": {"ff_ean": "5000000000001"}}


def run(fake, rows=(), mode="full", asin="B0TESTASIN", ean="5000000000001"):
    payload = up.annotate({"ean": ean, "asin": asin, "title": "x"}, fake)
    return up.decide(payload, [{"id": r, **ROW} for r in rows], fake, STORE, mode)


# -- create path -----------------------------------------------------------------------------------------------------
def test_create_only_for_resolved_product_without_listing():
    d = run(Fake(RES))
    assert (d.action, d.product_key, d.post_id) == ("create", P, 0)


@pytest.mark.parametrize("status", ["AMBIGUOUS", "CONFLICT", "UNKNOWN", "INVALID"])
@pytest.mark.parametrize("mode", up.MODES)
def test_unresolved_identity_never_writes_in_any_mode(status, mode):
    d = run(Fake(up.Ident(None, None, status, (P, OTHER))), mode=mode)
    assert d.action == "refuse" and d.product_key is None and d.status == status


# -- update paths ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", up.MODES)
def test_the_one_listing_of_the_product_is_updated(mode):
    d = run(Fake(RES, {7: up.Ident(P, "u", "RESOLVED")}), rows=[7], mode=mode)
    assert (d.action, d.post_id, d.product_key) == ("update", 7, P)
    assert d.fingerprint == ROW   # the identity evidence each worker re-checks before writing


@pytest.mark.parametrize("mode", ["meta-only", "rights-only", "update-only"])
def test_update_only_modes_never_create(mode):
    d = run(Fake(RES), mode=mode)
    assert d.action == "refuse" and "nothing created" in d.reason


@pytest.mark.parametrize("mode", up.MODES)
def test_two_listings_of_one_product_are_ambiguous(mode):
    d = run(Fake(RES, {7: up.Ident(P, "u", "RESOLVED"), 9: up.Ident(P, "u", "RESOLVED")}), rows=[7, 9], mode=mode)
    assert (d.action, d.status) == ("refuse", "AMBIGUOUS")


@pytest.mark.parametrize("mode", up.MODES)
@pytest.mark.parametrize("listing", [up.Ident(OTHER, "v", "RESOLVED"), up.Ident(None, None, "UNKNOWN"),
                                     up.Ident(None, None, "AMBIGUOUS", (P, OTHER)), up.Ident(None, None, "CONFLICT")])
def test_a_listing_carrying_the_identifier_but_not_this_product_is_a_conflict(mode, listing):
    # the old worker created a second product here ("sku_conflict: create a new one"); now nothing is written
    d = run(Fake(RES, {7: listing}), rows=[7], mode=mode)
    assert (d.action, d.status) == ("refuse", "CONFLICT")


def test_store_sku_conflict_refuses_and_sku_listing_is_found():
    assert run(Fake(RES, skus={"B0TESTASIN": up.Ident(OTHER, "v", "RESOLVED", (), ("8",))})).status == "CONFLICT"
    assert run(Fake(RES, skus={"B0TESTASIN": up.Ident(None, None, "AMBIGUOUS")})).status == "CONFLICT"
    sku = {"B0TESTASIN": up.Ident(P, "u", "RESOLVED", (), ("8",))}
    d = run(Fake(RES, {8: up.Ident(P, "u", "RESOLVED")}, sku), rows=[8])
    assert (d.action, d.post_id) == ("update", 8)
    assert run(Fake(RES, skus=sku)).status == "CONFLICT"   # a listing the census never saw is not written


@pytest.mark.parametrize("ean", ["", "0000000000000", "12345"])
def test_create_needs_a_usable_gtin(ean):
    d = run(Fake(RES), ean=ean)
    assert d.action == "refuse" and "no usable GTIN" in d.reason


def test_one_product_twice_in_a_batch_writes_neither(tmp_path):
    for e in ("5000000000001", "5000000000018"):
        (tmp_path / f"{e}.json").write_text(json.dumps(up.annotate({"ean": e, "asin": ""}, Fake(RES))))
    raw = "\n".join(json.dumps({"census": True, "ean": e, "rows": []}) for e in ("5000000000001", "5000000000018"))
    ds = up.decide_all(tmp_path, raw, Fake(RES), STORE, "full")
    assert [(d.action, d.status) for d in ds] == [("refuse", "AMBIGUOUS")] * 2
    assert all(json.loads(f.read_text())["upi"]["action"] == "refuse" for f in tmp_path.glob("*.json"))


# -- batch files carry product_key; the census fails closed ----------------------------------------------------------------
def test_decide_all_writes_product_key_and_refuses_on_missing_census(tmp_path):
    (tmp_path / "5000000000001.json").write_text(json.dumps(up.annotate({"ean": "5000000000001", "asin": ""}, Fake(RES))))
    raw = json.dumps({"census": True, "ean": "5000000000001", "rows": []})
    [d] = up.decide_all(tmp_path, raw, Fake(RES), STORE, "full")
    p = json.loads((tmp_path / "5000000000001.json").read_text())
    assert d.action == "create" and p["product_key"] == P and p["upi"]["action"] == "create"
    with pytest.raises(SystemExit):
        up.decide_all(tmp_path, json.dumps({"census": False, "ean": "5000000000001"}), Fake(RES), STORE, "full")


def test_refused_identities_go_to_the_proposal_inbox(tmp_path, monkeypatch):
    monkeypatch.setattr(up, "PROPOSAL_INBOX", tmp_path)
    ds = [run(Fake(up.Ident(None, None, s, (P, OTHER)))) for s in ("AMBIGUOUS", "INVALID")] + [run(Fake(RES))]
    items = json.loads(up.write_proposals(ds, STORE).read_text())["items"]
    assert [i["status_seen"] for i in items] == ["AMBIGUOUS"]


# -- the dry-run stand-in for C1e (contract section 6), and the live gate ---------------------------------------------------
class Cur:
    def __init__(self, answers):
        self.answers, self.last = answers, None

    def execute(self, sql, params=()):
        self.last = params

    def fetchone(self):
        return self.answers.get(tuple(self.last[:2]) if len(self.last) > 1 else self.last, (None, None, "UNKNOWN", []))


def test_stamp_stand_in_needs_stamp_and_gtins_to_agree():
    cur = Cur({("universal_id", "GTIN-1"): (P, "GTIN-1", "RESOLVED", []), ("gtin", "5000000000001"): (P, "GTIN-1", "RESOLVED", []),
               ("gtin", "5000000000002"): (OTHER, "GTIN-2", "RESOLVED", [])})
    r = up.StampResolver(cur)
    assert r.store_listing(STORE, {"id": 7, "stamp": "GTIN-1", "gtins": {"ff_ean": "5000000000001"}}).product_key == P
    assert r.store_listing(STORE, {"id": 7, "stamp": "GTIN-1", "gtins": {"ff_ean": "5000000000002"}}).status == "CONFLICT"
    assert r.store_listing(STORE, {"id": 7, "stamp": "", "gtins": {}}).status == "UNKNOWN"
    assert r.store_sku(STORE, "B0TESTASIN").status == "UNKNOWN"


def test_live_publish_needs_the_store_functions():
    class C:
        def __init__(self, n):
            self.n = n

        def execute(self, *a):
            pass

        def fetchone(self):
            return (self.n,)

    assert up.store_links_live(C(2)) and not up.store_links_live(C(0)) and not up.store_links_live(C(1))


# -- the store workers: no find by GTIN or SKU; they act only on the UPI decision ------------------------------------------
@pytest.mark.parametrize("name", sorted(WORKERS))
def test_workers_find_nothing_by_gtin_or_sku(name):
    src = WORKERS[name][0].read_text(encoding="utf-8")
    assert not LEGACY_FIND.search(src), LEGACY_FIND.search(src).group(0)
    assert WORKERS[name][1] in src


@pytest.mark.parametrize("driver", [PUB / "publish_envision_batch.py", PUB / "publish_pick_pages.py", OPS / "run_workers.py",
                                    OPS / "run_docs.py"])
def test_every_driver_decides_through_the_upi_before_its_worker(driver):
    src = driver.read_text(encoding="utf-8")
    assert "upi_publish.prepare(" in src and src.index("upi_publish.prepare(") < src.rindex("eval-file")


def test_annotate_hands_every_upi_identifier_to_the_census():
    upi = up.annotate({"ean": "5000000000001", "asin": ""}, Fake(RES))["upi"]
    assert (upi["gtins"], upi["asins"], upi["universal_ids"]) == (["05000000000018"], ["B0OTHERASN"], [f"GTIN-{P}"])
    src = CENSUS.read_text(encoding="utf-8")
    assert "$p['upi']['gtins']" in src and "$p['upi']['asins']" in src


def test_census_only_reads():
    src = CENSUS.read_text(encoding="utf-8")
    assert "last_error" in src   # a failed lookup fails the payload, never reads as "no listing"
    assert not re.search(r"update_post_meta|->save\(|wp_insert|wp_update|delete_post|->set_|wp_set_object_terms", src)


PHP = shutil.which("php") or next(iter(Path("C:/Users/PC/AppData/Local/Microsoft/WinGet/Packages").glob("PHP.PHP.*/php.exe")), None) \
    if Path("C:/Users/PC/AppData/Local/Microsoft/WinGet/Packages").exists() else shutil.which("php")


def php_function(path, name):
    src = path.read_text(encoding="utf-8")
    m = re.search(r"^function " + name + r"\(.*?^}\n", src, re.S | re.M)
    assert m, f"{name} not found in {path.name}"
    return m.group(0)


FP = {"sku": "B0TESTASIN", "stamp": "GTIN-1", "gtins": {"ff_ean": "5000000000001"}}
CASES = [  # (upi block, product_key, mode, post status, expected id or 'throw')
    ({"status": "RESOLVED", "action": "update", "post_id": 7, "fingerprint": FP}, P, "full", "publish", 7),
    ({"status": "RESOLVED", "action": "update", "post_id": 7, "fingerprint": FP}, P, "meta-only", "publish", 7),
    ({"status": "RESOLVED", "action": "update", "post_id": 7, "fingerprint": FP}, P, "full", "trash", "throw"),
    ({"status": "RESOLVED", "action": "update", "post_id": 7}, P, "full", "publish", "throw"),   # no fingerprint
    ({"status": "RESOLVED", "action": "update", "post_id": 7, "fingerprint": {**FP, "stamp": "GTIN-2"}}, P, "full", "publish", "throw"),
    ({"status": "RESOLVED", "action": "update", "post_id": 7, "fingerprint": {**FP, "gtins": {"ff_ean": "5000000000018"}}}, P,
     "full", "publish", "throw"),
    ({"status": "RESOLVED", "action": "create"}, P, "full", None, 0),
    ({"status": "RESOLVED", "action": "create"}, P, "meta-only", None, "throw"),
    ({"status": "RESOLVED", "action": "create"}, P, "update-only", None, "throw"),
    ({"status": "AMBIGUOUS", "action": "refuse"}, None, "full", None, "throw"),
    ({"status": "CONFLICT", "action": "refuse"}, None, "full", None, "throw"),
    ({"status": "RESOLVED", "action": "create"}, None, "full", None, "throw"),
    (None, None, "full", None, "throw"),
]


@pytest.mark.skipif(not PHP, reason="php not installed")
@pytest.mark.parametrize("name", sorted(WORKERS))
def test_worker_target_acts_only_on_the_upi_decision(name, tmp_path):
    path, fn = WORKERS[name]
    harness = ["<?php", "class WPPost { public $post_type = 'product'; public $post_status; }",
               "function get_post( $id ) { global $st; if ( null === $st ) { return null; } $p = new WPPost(); $p->post_status = $st; return $p; }",
               "function get_post_meta( $id, $k, $single ) { $m = array( '_sku' => 'B0TESTASIN', 'exsel_universal_id' => 'GTIN-1', "
               "'ff_ean' => '5000000000001' ); return $m[ $k ] ?? ''; }",
               php_function(path, fn), "$out = array();"]
    for i, (upi, key, mode, status, _) in enumerate(CASES):
        p = {"ean": "5000000000001", "product_key": key} | ({"upi": upi} if upi else {})
        harness.append(f"$st = {json.dumps(status) if status else 'null'}; try {{ $out[{i}] = {fn}( json_decode({json.dumps(json.dumps(p))}, true ), "
                       f"{json.dumps(mode)} ); }} catch ( Exception $e ) {{ $out[{i}] = 'throw'; }}")
    harness.append("echo json_encode( $out );")
    (tmp_path / "h.php").write_text("\n".join(harness), encoding="utf-8")
    got = json.loads(subprocess.run([str(PHP), str(tmp_path / "h.php")], capture_output=True, check=True).stdout)
    assert [got[str(i)] if isinstance(got, dict) else got[i] for i in range(len(CASES))] == [c[4] for c in CASES]


# -- UPI B3 batches: the builder reads research files by the product_key batch.json carries -----------------------------------
def test_builder_reads_research_by_product_key(tmp_path):
    spec = importlib.util.spec_from_file_location("publish_envision_batch", PUB / "publish_envision_batch.py")
    peb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(peb)
    (tmp_path / "manufacturer").mkdir()
    (tmp_path / "manufacturer" / "101.json").write_text("{}")
    (tmp_path / "manufacturer" / "5000000000001.json").write_text("{}")
    assert peb.research_path(tmp_path, "manufacturer", {"ean": "5000000000001", "product_key": 101}, True).name == "101.json"
    assert peb.research_path(tmp_path, "manufacturer", {"ean": "5000000000001"}).name == "5000000000001.json"   # pre-B3 batch
    with pytest.raises(SystemExit):   # a B3 item never falls back to its EAN-named file
        peb.research_path(tmp_path, "manufacturer", {"ean": "5000000000001", "product_key": 999}, True)


# -- Polylang: an en post and its LINKED nl translation are ONE product (2 Dec 2026) ----------------------------------------
def run_rows(fake, rows, mode="full"):
    payload = up.annotate({"ean": "5000000000001", "asin": "B0TESTASIN", "title": "x"}, fake)
    return up.decide(payload, [{**ROW, **r} for r in rows], fake, STORE, mode)


def test_en_post_and_its_linked_nl_translation_are_one_product_and_the_en_post_is_updated():
    fake = Fake(RES, listings={101: RES, 102: RES})
    d = run_rows(fake, [{"id": 101, "lang": "en", "translations": {"en": 101, "nl": 102}},
                        {"id": 102, "lang": "nl", "translations": {"en": 101, "nl": 102}}])
    assert (d.action, d.post_id) == ("update", 101) and d.listings["102"]["translation_of"] == 101


@pytest.mark.parametrize("rows", [
    [{"id": 101, "lang": "en", "translations": {"en": 101}}, {"id": 102, "lang": "nl", "translations": {"nl": 102}}],       # unlinked
    [{"id": 101, "lang": "en", "translations": {"en": 101, "nl": 102}}, {"id": 102, "lang": "nl", "translations": {"nl": 102}}],  # not reciprocal
    [{"id": 101, "lang": "en", "translations": {"en": 101}}, {"id": 103, "lang": "en", "translations": {"en": 103}}],       # two en copies
    [{"id": 101}, {"id": 102}],                                                                                              # no Polylang data
])
def test_anything_but_a_reciprocal_cross_language_link_still_refuses_as_ambiguous(rows):
    d = run_rows(Fake(RES, listings={101: RES, 102: RES, 103: RES}), rows)
    assert (d.action, d.status) == ("refuse", "AMBIGUOUS")


def test_a_translation_is_never_collapsed_onto_an_unseen_primary():
    fake = Fake(RES, listings={102: RES})
    d = run_rows(fake, [{"id": 102, "lang": "nl", "translations": {"en": 101, "nl": 102}}])
    assert (d.action, d.post_id) == ("update", 102)   # only the nl post exists in the census: it is the one listing


def test_a_sku_shared_by_the_en_post_and_its_linked_translation_does_not_refuse():
    shared = up.Ident(None, None, "AMBIGUOUS", (), ("101", "102"))
    rows = [{"id": 101, "lang": "en", "translations": {"en": 101, "nl": 102}},
            {"id": 102, "lang": "nl", "translations": {"en": 101, "nl": 102}}]
    d = run_rows(Fake(RES, listings={101: RES, 102: RES}, skus={"B0TESTASIN": shared}), rows)
    assert (d.action, d.post_id) == ("update", 101)


@pytest.mark.parametrize("rows", [
    [{"id": 101, "lang": "en", "translations": {"en": 101}}, {"id": 102, "lang": "nl", "translations": {"nl": 102}}],       # unlinked
    [{"id": 101, "lang": "en", "translations": {"en": 101}}, {"id": 103, "lang": "en", "translations": {"en": 103}}],       # two en
])
def test_a_shared_sku_without_a_translation_link_still_refuses(rows):
    ids = tuple(str(r["id"]) for r in rows)
    d = run_rows(Fake(RES, listings={101: RES, 102: RES, 103: RES}, skus={"B0TESTASIN": up.Ident(None, None, "AMBIGUOUS", (), ids)}), rows)
    assert d.action == "refuse"


def test_a_shared_sku_listing_the_census_never_saw_still_refuses():
    shared = up.Ident(None, None, "AMBIGUOUS", (), ("101", "102"))
    d = run_rows(Fake(RES, listings={101: RES}, skus={"B0TESTASIN": shared}), [{"id": 101, "lang": "en", "translations": {"en": 101, "nl": 102}}])
    assert d.action == "refuse"


def test_a_shared_sku_with_an_unparseable_listing_entry_still_refuses():
    rows = [{"id": 101, "lang": "en", "translations": {"en": 101, "nl": 102}},
            {"id": 102, "lang": "nl", "translations": {"en": 101, "nl": 102}}]
    for extra in ("unexpected", "", "10x"):
        shared = up.Ident(None, None, "AMBIGUOUS", (), ("101", "102", extra))
        d = run_rows(Fake(RES, listings={101: RES, 102: RES}, skus={"B0TESTASIN": shared}), rows)
        assert d.action == "refuse", extra


@pytest.mark.parametrize("ids", [("101",), ("101", "101")])
def test_an_ambiguous_sku_naming_one_listing_is_not_a_translation_collapse(ids):
    rows = [{"id": 101, "lang": "en", "translations": {"en": 101, "nl": 102}}, {"id": 102, "lang": "nl", "translations": {"en": 101, "nl": 102}}]
    d = run_rows(Fake(RES, listings={101: RES, 102: RES}, skus={"B0TESTASIN": up.Ident(None, None, "AMBIGUOUS", (), ids)}), rows)
    assert d.action == "refuse"
