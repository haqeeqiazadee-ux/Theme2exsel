"""UPI migration step B3: the m360_t0t2 Icecat / Rainforest research files are keyed by the UPI product_key (file name and
payload). Offline: every test uses a fake resolver in place of upi.resolve_product / upi.resolve_listing."""
import importlib
import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DIR = REPO / "scripts/t2x_envision/m360_t0t2"
os.environ.setdefault("M360_GATE_DIR", str(REPO / "scripts/t2x_envision/page_gate"))   # never the deployed gate copy
sys.path.insert(0, str(DIR))

ri = importlib.import_module("research_identity")

# fake UPI: EAN 1 -> key 101, EAN 2 AMBIGUOUS, EAN 3 UNKNOWN, ASIN B0CONFLICT -> CONFLICT, EAN 5 -> key 105 via its ASIN,
# EAN 6 -> key 101 again (a second barcode of product 101), EAN 7 INVALID
E1, E2, E3, E4, E5, E6, E7 = "5012345678900", "5012345678917", "5012345678924", "5012345678931", "5012345678948", \
    "5012345678955", "123"
TABLE = {("gtin", E1): (101, "RESOLVED", [101]), ("gtin", E2): (None, "AMBIGUOUS", [201, 202]),
         ("gtin", E3): (None, "UNKNOWN", []), ("listing", "B0CONFLICT"): (None, "CONFLICT", [301, 302]),
         ("listing", "B0RESOLVED"): (105, "RESOLVED", [105]), ("gtin", E6): (101, "RESOLVED", [101]),
         ("gtin", E7): (None, "INVALID", [])}
KEYS = {101, 105}
ALL_EANS = {E1, E2, E3, E4, E5, E6, E7}


def U(key):
    return f"GTIN-{key:014d}" if key is not None else None


class FakeUPI:
    def __init__(self, table=None):
        self.table, self.calls = table or TABLE, []

    def __call__(self, reqs):
        self.calls.extend(reqs)
        got = [self.table.get((kind, value), (None, "UNKNOWN", [])) for kind, value, _ in reqs]
        return [a if len(a) == 4 else (*a, U(a[0])) for a in got]


QUEUE = [{"ean": E1, "brand": "Acme", "title": "Acme One"}, {"ean": E2, "brand": "Acme", "title": "Acme Two"},
         {"ean": E3, "brand": "Acme", "title": "Acme Three"}, {"ean": E4, "asin": "B0CONFLICT", "brand": "Acme", "title": "Four"},
         {"ean": E5, "asin": "B0RESOLVED", "gtins": [E5, "05012345678948"], "brand": "Acme", "title": "Five"},
         {"ean": E6, "brand": "Acme", "title": "Acme One again"}, {"ean": E7, "brand": "Acme", "title": "Bad code"}]


@pytest.fixture()
def inbox(tmp_path, monkeypatch):
    box = tmp_path / "inbox"
    monkeypatch.setenv("M360_UPI_INBOX", str(box))
    return box


def _mod(name):
    return importlib.import_module(name)


def _json_files(root: Path):
    return sorted(p for p in root.rglob("*.json"))


def assert_no_crosswalk(root: Path, pre_b3=()):
    """No file maps an EAN to a product_key: no JSON object anywhere with an EAN key whose value is or holds a key, and no
    hold or proposal file carries a product_key. pre_b3: fixture files saved under an EAN before B3 (inputs, not outputs)."""
    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if str(k).lstrip("0") in {e.lstrip("0") for e in ALL_EANS}:
                    flat = json.dumps(v)
                    assert not any(str(key) in flat for key in KEYS), f"EAN {k} maps to a product_key"
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    for f in _json_files(root):
        data = json.loads(f.read_text(encoding="utf-8"))
        walk(data)
        if "upi_held" in f.name or f.parent.name == "inbox":
            assert "product_key" not in f.read_text(encoding="utf-8"), f
        # every new research / raw file is named by a product_key, never by an EAN
        if f.parent.name in ("manufacturer", "m360_facts", "gapfill", "icecat_raw", "rainforest_raw") and f not in pre_b3:
            assert f.stem not in ALL_EANS, f


# ------------------------------------------------------------------------------------------- research_identity ---

def test_one_resolution_rule():
    assert ri.request({"ean": E1}) == ("gtin", E1, ())
    assert ri.request({"ean": E5, "asin": "B0X", "gtins": [E5, "4006381333931", ""]}) == ("listing", "B0X", (E5, "4006381333931"))
    assert ri.request({}) == ("gtin", "", ())


def test_split_accepts_only_resolved_and_holds_the_rest():
    fake = FakeUPI()
    ok, held = ri.split(QUEUE + [{"title": "no identifier"}], fake)
    assert [(r["ean"], k) for r, k in ok] == [(E1, 101), (E5, 105)]
    by = {h["ean"]: h["status"] for h in held}
    assert by == {E2: "AMBIGUOUS", E3: "UNKNOWN", E4: "CONFLICT", E6: "DUPLICATE", E7: "INVALID", None: "INVALID"}
    assert all("product_key" not in h for h in held)
    assert ("listing", "B0RESOLVED", (E5, "05012345678948")) in fake.calls      # ASIN first, its barcodes as evidence
    assert all(q[1] for q in fake.calls)                                         # an empty identifier is never looked up


def test_a_short_resolver_answer_fails_closed():
    with pytest.raises(RuntimeError, match="answers"):
        ri.split(QUEUE, lambda reqs: [(101, "RESOLVED", [101], U(101))])


def test_resolved_without_a_key_is_not_resolved():
    ok, held = ri.split([{"ean": E1}], FakeUPI({("gtin", E1): (None, "RESOLVED", [])}))
    assert not ok and held[0]["status"] == "UNKNOWN"


def test_resolved_without_a_upi_is_held():
    ok, held = ri.split([{"ean": E1}], FakeUPI({("gtin", E1): (101, "RESOLVED", [101], None)}))
    assert not ok and held[0]["status"] == "NO_UPI"
    assert ri.split([{"ean": E1}], FakeUPI())[0][0][0]["upi"] == U(101)


def test_proposals_only_for_ambiguous_conflict_unknown(tmp_path, inbox):
    _, held = ri.split(QUEUE, FakeUPI())
    receipt = ri.hold(held, tmp_path / "upi_held.json", "test")
    assert receipt["upi_held"] == 5 and receipt["upi_proposed"] == 3
    batch = json.loads(Path(receipt["proposal_file"]).read_text(encoding="utf-8"))
    assert batch["component"] == "scripts/t2x_envision/m360_t0t2"
    items = {(i["kind"], i["value"]): i for i in batch["items"]}
    assert set(items) == {("gtin", E2), ("gtin", E3), ("asin", "B0CONFLICT")}
    assert items[("asin", "B0CONFLICT")]["scope"] == "GB" and items[("gtin", E2)]["scope"] is None
    assert items[("gtin", E2)]["candidates"] == [201, 202] and items[("gtin", E2)]["status_seen"] == "AMBIGUOUS"
    assert ri.file_proposals([h for h in held if h["status"] in ("INVALID", "DUPLICATE")], "test") is None
    assert_no_crosswalk(tmp_path)


def test_stamped_is_a_new_payload_with_the_key_first():
    body = {"ean": E1, "title": "x", "product_key": 999}
    out = ri.stamped(body, 101, U(101))
    assert list(out)[:2] == ["upi", "product_key"] and out == {"upi": U(101), "product_key": 101, "ean": E1, "title": "x"}
    with pytest.raises(ValueError):
        ri.stamped(body, 101, None)
    assert body["product_key"] == 999


# ----------------------------------------------------------------------------------------------- converters ---

def _fake_convert(sel, payload):
    e = sel["ean"]
    return {"manufacturer": {"ean": e, "mpn": "P1", "title": f"T {e}", "brand": "Acme", "source": "x"},
            "m360_facts": {"ean": e, "facts": {}}, "gapfill": {"ean": e, "reasons": []}}, "ok"


def _run_converter(mod, tmp_path, monkeypatch, raw_name, record, sel_rows):
    raw = tmp_path / raw_name
    raw.mkdir()
    monkeypatch.setattr(mod, "RAW", raw)
    monkeypatch.setattr(mod, "convert", _fake_convert)
    for name, rec in record.items():
        (raw / f"{name}.json").write_text(json.dumps(rec), encoding="utf-8")
    batch, sel = tmp_path / "batch", tmp_path / "sel.json"
    sel.write_text(json.dumps(sel_rows), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(batch), str(sel)])
    assert mod.main(FakeUPI()) == 0
    return batch


@pytest.mark.parametrize("name,raw_name,hit,held_file", [
    ("icecat_to_research", "icecat_raw", {"hit": True, "payload": {}}, "icecat_held.json"),
    ("rainforest_to_research", "rainforest_raw", {"product": {"link": "https://www.amazon.co.uk/dp/B0RESOLVED"}},
     "rainforest_held.json")])
def test_converter_names_and_stamps_by_product_key(name, raw_name, hit, held_file, tmp_path, monkeypatch, inbox):
    mod = _mod(name)
    # product 101 saved after B3 under its key; product 105 saved before B3 under its EAN (still read, never renamed)
    batch = _run_converter(mod, tmp_path, monkeypatch, raw_name, {"101": hit, E5: hit}, QUEUE)
    for sub in ("manufacturer", "m360_facts", "gapfill"):
        files = sorted(p.name for p in (batch / "research_raw" / sub).glob("*.json"))
        assert files == ["101.json", "105.json"], (sub, files)          # held rows: no file under ANY key
        body = json.loads((batch / "research_raw" / sub / "105.json").read_text(encoding="utf-8"))
        assert body["product_key"] == 105 and body["ean"] == E5        # key in the payload, EAN kept as content
    held = json.loads((batch / "ops" / held_file).read_text(encoding="utf-8"))
    assert held == {E2: "upi: AMBIGUOUS", E3: "upi: UNKNOWN", E4: "upi: CONFLICT", E6: "upi: DUPLICATE", E7: "upi: INVALID"}
    legacy = tmp_path / raw_name / f"{E5}.json"
    assert legacy.exists()                                              # the pre-B3 record is left where it is
    assert len(list(inbox.glob("*.json"))) == 1
    assert_no_crosswalk(tmp_path, pre_b3={legacy})


def test_converter_does_not_read_a_raw_file_for_a_held_product(tmp_path, monkeypatch, inbox):
    mod = _mod("icecat_to_research")
    # an EAN-named record exists for the AMBIGUOUS product: it must not become a research file under any name
    batch = _run_converter(mod, tmp_path, monkeypatch, "icecat_raw", {E2: {"hit": True, "payload": {}}}, [QUEUE[1]])
    assert not (batch / "research_raw").exists()


def test_rainforest_identity_reads_icecat_record_by_product_key(tmp_path, monkeypatch):
    mod = _mod("rainforest_to_research")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    (tmp_path / "icecat_raw").mkdir()
    seen = []
    monkeypatch.setattr(mod.bi, "icecat_identity", lambda path: seen.append(Path(path).name) or None)
    monkeypatch.setattr(mod, "UPI", {})
    (tmp_path / "icecat_raw" / "101.json").write_text("{}", encoding="utf-8")
    mod._identity(E1, 101)
    mod._identity(E5, 105)      # no key file yet: the record saved before B3 under the EAN
    assert seen == ["101.json", f"{E5}.json"]


def test_upi_identity_wins_over_a_disagreeing_icecat_record(tmp_path, monkeypatch):
    """Consumer contract rule 4.6 (UPI lead, B3 scope addition): the converter's identity is page_gate pick_identity's."""
    mod = _mod("rainforest_to_research")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    monkeypatch.setattr(mod, "DISPUTES", [])
    (tmp_path / "icecat_raw").mkdir()
    (tmp_path / "icecat_raw" / "101.json").write_text(json.dumps({"hit": True, "payload": {"data": {"GeneralInfo": {
        "Brand": "Canon", "BrandPartCode": "5227B004", "ProductName": "CL-541"}}}}), encoding="utf-8")
    upi = {"brand": "cambrionix", "mpns": ["cbrx1098s"], "source": "UPI"}
    monkeypatch.setattr(mod, "UPI", {E1.lstrip("0"): upi})
    assert mod._identity(E1, 101) == upi
    assert mod.DISPUTES == [{"ean": E1, "fields": ["brand", "mpn"]}]
    monkeypatch.setattr(mod, "UPI", {})          # the UPI holds no identity: Icecat alone still gives one
    assert mod._identity(E1, 101)["brand"] == "Canon" and len(mod.DISPUTES) == 1


# ------------------------------------------------------------------------------------------------- fetchers ---

def _queue(tmp_path, monkeypatch, mod):
    monkeypatch.setattr(mod, "HERE", tmp_path)
    (tmp_path / "queue.json").write_text(json.dumps(QUEUE), encoding="utf-8")
    monkeypatch.setenv("QUEUE_FILE", "queue.json")


def test_fetch_icecat_saves_by_product_key_and_skips_held(tmp_path, monkeypatch, inbox):
    mod = _mod("fetch_icecat_raw")
    _queue(tmp_path, monkeypatch, mod)
    out = tmp_path / "icecat_raw"
    out.mkdir()
    monkeypatch.setattr(mod, "OUT", out)
    asked = []

    class Guard:
        @staticmethod
        def icecat(ean, gtins=(), asin="", product_key=None):
            asked.append((ean, product_key))
            return {"data": {"GeneralInfo": {"GTIN": [ean]}}}, "icecat_rich_cache"
    monkeypatch.setitem(sys.modules, "stash_guard", Guard)
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mod.main(FakeUPI()) == 0
    assert asked == [(E1, 101), (E5, 105)]                       # held products are never looked up nor bought
    assert sorted(p.name for p in out.glob("*.json")) == ["101.json", "105.json"]
    d = json.loads((out / "105.json").read_text(encoding="utf-8"))
    assert d["product_key"] == 105 and d["ean"] == E5 and d["hit"] is True
    held = json.loads((tmp_path / "upi_held_icecat_fetch.json").read_text(encoding="utf-8"))["held"]
    assert {h["ean"] for h in held} == {E2, E3, E4, E6, E7}
    assert_no_crosswalk(tmp_path)


def test_fetch_icecat_counts_a_pre_b3_file_as_fetched(tmp_path, monkeypatch, inbox):
    mod = _mod("fetch_icecat_raw")
    _queue(tmp_path, monkeypatch, mod)
    out = tmp_path / "icecat_raw"
    out.mkdir()
    (out / f"{E1}.json").write_text(json.dumps({"ean": E1, "hit": False, "tried": [{"gtin": E1}]}), encoding="utf-8")
    monkeypatch.setattr(mod, "OUT", out)
    asked = []

    class Guard:
        @staticmethod
        def icecat(ean, gtins=(), asin="", product_key=None):
            asked.append(ean)
            return {"data": {"GeneralInfo": {}}}, "icecat_content"
    monkeypatch.setitem(sys.modules, "stash_guard", Guard)
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mod.main(FakeUPI()) == 0
    assert asked == [E5] and not (out / "101.json").exists()      # a saved miss is never bought again


@pytest.mark.parametrize("order", [(0, 5), (5, 0)])
@pytest.mark.parametrize("fetcher,saved_rec", [
    ("fetch_icecat_raw", {"ean": E6, "hit": False, "tried": [{"gtin": E6}]}),
    ("fetch_rainforest_raw", {"ean": E6, "asin": "", "product": None, "error": "no listing"})])
def test_a_record_saved_under_a_same_product_ean_is_never_bought_again(fetcher, saved_rec, order, tmp_path, monkeypatch,
                                                                       inbox):
    """Codex B3 r1 P2: E1 and E6 resolve to product 101; only E6 has a pre-B3 record (a saved miss). Whichever row the
    queue lists first, product 101 counts as fetched: no lookup, no paid call, no new file."""
    mod = _mod(fetcher)
    monkeypatch.setattr(mod, "HERE", tmp_path)
    (tmp_path / "queue.json").write_text(json.dumps([QUEUE[i] for i in order]), encoding="utf-8")
    monkeypatch.setenv("QUEUE_FILE", "queue.json")
    out = tmp_path / ("icecat_raw" if "icecat" in fetcher else "rainforest_raw")
    out.mkdir()
    (out / f"{E6}.json").write_text(json.dumps(saved_rec), encoding="utf-8")
    monkeypatch.setattr(mod, "OUT", out)

    class Guard:
        icecat = rainforest = staticmethod(lambda *a, **k: pytest.fail("product 101 is already saved"))
    monkeypatch.setitem(sys.modules, "stash_guard", Guard)
    if hasattr(mod, "key"):
        monkeypatch.setattr(mod, "key", lambda: pytest.fail("no paid call"))
    want = tmp_path / "eans.txt"
    want.write_text(f"{E1} {E6}", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(want)])
    assert mod.main(FakeUPI()) == 0
    assert sorted(p.name for p in out.glob("*.json")) == [f"{E6}.json"]


def test_converter_reads_a_record_saved_under_a_same_product_ean(tmp_path, monkeypatch, inbox):
    mod = _mod("icecat_to_research")
    batch = _run_converter(mod, tmp_path, monkeypatch, "icecat_raw", {E6: {"hit": True, "payload": {}}}, [QUEUE[0], QUEUE[5]])
    assert sorted(p.name for p in (batch / "research_raw" / "manufacturer").glob("*.json")) == ["101.json"]
    body = json.loads((batch / "research_raw" / "manufacturer" / "101.json").read_text(encoding="utf-8"))
    assert body["product_key"] == 101 and body["ean"] == E1


def test_fetch_rainforest_saves_by_product_key(tmp_path, monkeypatch, inbox):
    mod = _mod("fetch_rainforest_raw")
    _queue(tmp_path, monkeypatch, mod)
    out = tmp_path / "rainforest_raw"
    monkeypatch.setattr(mod, "OUT", out)
    want = tmp_path / "eans.txt"
    want.write_text("\n".join([E1, E2, E4, E5, "9999999999999"]), encoding="utf-8")

    class Guard:
        @staticmethod
        def rainforest(ean, asin, product_key=None):
            return {"asin": asin, "link": "https://www.amazon.co.uk/dp/x"}, "rainforest_qa_cache"
    monkeypatch.setitem(sys.modules, "stash_guard", Guard)
    monkeypatch.setattr(mod, "key", lambda: pytest.fail("no paid call when everything is held locally"))
    monkeypatch.setattr(sys, "argv", ["x", str(want)])
    assert mod.main(FakeUPI()) == 0
    assert sorted(p.name for p in out.glob("*.json")) == ["101.json", "105.json"]
    d = json.loads((out / "105.json").read_text(encoding="utf-8"))
    assert (d["product_key"], d["ean"], d["asin"]) == (105, E5, "B0RESOLVED")
    assert_no_crosswalk(tmp_path)


def test_stash_guard_own_file_prefers_the_product_key(tmp_path, monkeypatch):
    sg = _mod("stash_guard")
    monkeypatch.setattr(sg, "HERE", tmp_path)
    (tmp_path / "icecat_raw").mkdir()
    assert sg._own("icecat", E1, 101).name == f"{E1}.json"            # nothing saved under the key: the pre-B3 name
    (tmp_path / "icecat_raw" / "101.json").write_text("{}", encoding="utf-8")
    assert sg._own("icecat", E1, 101).name == "101.json"
    assert sg._own("icecat", E1, None).name == f"{E1}.json"


# -------------------------------------------------------------------------------------------- batch readers ---

def test_make_batch_data_reads_product_key_files(tmp_path, monkeypatch):
    mod = _mod("make_batch_data")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    (tmp_path / "store_match.json").write_text(json.dumps({"hits": [{"gtin14": "0" + E5, "id": 7}],
                                                           "products": [{"id": 7, "sku": "STORE-7"}]}), encoding="utf-8")
    batch = tmp_path / "b"
    for sub in ("research_raw/manufacturer", "manufacturer"):
        (batch / sub).mkdir(parents=True)
    for key, ean, mpn in ((101, E1, ""), (105, E5, "P5")):
        doc = {"upi": U(key), "product_key": key, "ean": ean, "mpn": mpn, "title": f"T{key}", "brand": "Acme", "specs": []}
        for sub in ("research_raw/manufacturer", "manufacturer"):
            (batch / sub / f"{key}.json").write_text(json.dumps(doc), encoding="utf-8")
    (batch / "categories.json").write_text(json.dumps({"101": [1], "105": [2]}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(batch)])
    assert mod.main() == 0
    rows = {p["product_key"]: p for p in json.loads((batch / "batch.json").read_text(encoding="utf-8"))["products"]}
    assert rows[101]["ean"] == E1 and rows[101]["sku"] == E1 and rows[101]["create"] is True   # SKU never the key
    assert rows[105]["ean"] == E5 and rows[105]["sku"] == "STORE-7" and rows[105]["category_ids"] == [2]
    assert [rows[k]["upi"] for k in (101, 105)] == [U(101), U(105)]


def test_make_batch_data_refuses_a_keyed_payload_without_ean(tmp_path, monkeypatch):
    mod = _mod("make_batch_data")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    (tmp_path / "store_match.json").write_text(json.dumps({"hits": [], "products": []}), encoding="utf-8")
    batch = tmp_path / "b"
    for sub in ("research_raw/manufacturer", "manufacturer"):
        (batch / sub).mkdir(parents=True)
        (batch / sub / "101.json").write_text(json.dumps({"product_key": 101, "title": "T", "brand": "A"}), encoding="utf-8")
    (batch / "categories.json").write_text(json.dumps({"101": [1]}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(batch)])
    with pytest.raises(SystemExit, match="not a B3 file"):
        mod.main()
    assert not (batch / "batch.json").exists()


def test_make_batch_data_refuses_a_file_named_by_neither_key_nor_ean(tmp_path, monkeypatch):
    """Codex B3 r2 P1: product_key lost from both copies must not turn the key file name into an EAN or a SKU."""
    mod = _mod("make_batch_data")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    (tmp_path / "store_match.json").write_text(json.dumps({"hits": [], "products": []}), encoding="utf-8")
    batch = tmp_path / "b"
    for sub in ("research_raw/manufacturer", "manufacturer"):
        (batch / sub).mkdir(parents=True)
        (batch / sub / "101.json").write_text(json.dumps({"ean": E1, "title": "T", "brand": "A"}), encoding="utf-8")
    (batch / "categories.json").write_text(json.dumps({"101": [1]}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(batch)])
    with pytest.raises(SystemExit, match="neither a product_key"):
        mod.main()
    for sub in ("research_raw/manufacturer", "manufacturer"):   # a pre-B3 file has no UPI: held, never built
        (batch / sub / "101.json").rename(batch / sub / f"{E1}.json")
    (batch / "categories.json").write_text(json.dumps({E1: [1]}), encoding="utf-8")
    with pytest.raises(SystemExit, match="no UPI"):
        mod.main()
    assert not (batch / "batch.json").exists()


def test_fetch_rainforest_finds_a_saved_record_under_an_alias_it_was_not_asked_for(tmp_path, monkeypatch, inbox):
    """Codex B3 r2 P2: only E1 is wanted; its same-product alias E6 (not wanted) has the pre-B3 saved miss."""
    mod = _mod("fetch_rainforest_raw")
    _queue(tmp_path, monkeypatch, mod)
    out = tmp_path / "rainforest_raw"
    out.mkdir()
    (out / f"{E6}.json").write_text(json.dumps({"ean": E6, "product": None, "error": "no listing"}), encoding="utf-8")
    monkeypatch.setattr(mod, "OUT", out)

    class Guard:
        rainforest = staticmethod(lambda *a, **k: pytest.fail("product 101 is already saved"))
    monkeypatch.setitem(sys.modules, "stash_guard", Guard)
    monkeypatch.setattr(mod, "key", lambda: pytest.fail("no paid call"))
    want = tmp_path / "eans.txt"
    want.write_text(E1, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(want)])
    assert mod.main(FakeUPI()) == 0
    assert sorted(p.name for p in out.glob("*.json")) == [f"{E6}.json"]
    held = json.loads((tmp_path / "upi_held_rainforest_fetch.json").read_text(encoding="utf-8"))["held"]
    assert held == [] and not list(inbox.glob("*.json"))      # rows nobody asked for are not held or proposed here


def test_make_batch_data_takes_identity_from_the_research_file(tmp_path, monkeypatch):
    """Codex B3 r1 P1: a cleaned copy that lost product_key must not turn the key file name into an EAN or a SKU."""
    mod = _mod("make_batch_data")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    (tmp_path / "store_match.json").write_text(json.dumps({"hits": [], "products": []}), encoding="utf-8")
    batch = tmp_path / "b"
    for sub in ("research_raw/manufacturer", "manufacturer"):
        (batch / sub).mkdir(parents=True)
    (batch / "research_raw/manufacturer/101.json").write_text(json.dumps({"upi": U(101), "product_key": 101, "ean": E1}),
                                                      encoding="utf-8")
    (batch / "manufacturer/101.json").write_text(json.dumps({"ean": E1, "title": "T", "brand": "A"}), encoding="utf-8")
    (batch / "categories.json").write_text(json.dumps({"101": [1]}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(batch)])
    assert mod.main() == 0
    row = json.loads((batch / "batch.json").read_text(encoding="utf-8"))["products"][0]
    assert (row["ean"], row["product_key"], row["sku"]) == (E1, 101, E1)
    (batch / "manufacturer/101.json").write_text(json.dumps({"ean": E2, "title": "T", "brand": "A"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="disagrees"):
        mod.main()


def test_make_source_batches_finds_the_queue_row_by_payload_ean(tmp_path, monkeypatch):
    mod = _mod("make_source_batches")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    monkeypatch.setattr(mod, "ROOT", tmp_path / "out")
    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: None)
    (tmp_path / "queue.json").write_text(json.dumps(QUEUE), encoding="utf-8")
    monkeypatch.setenv("QUEUE_FILE", "queue.json")
    stage = tmp_path / "stage"
    for sub in ("manufacturer", "m360_facts", "gapfill"):
        (stage / "research_raw" / sub).mkdir(parents=True)
        for key, ean in ((101, E1), (105, E5)):
            (stage / "research_raw" / sub / f"{key}.json").write_text(json.dumps(
                {"upi": U(key), "product_key": key, "ean": ean, "brand": "Acme", "documents": [], "reasons": [], "source_urls": []}),
                encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(stage), "1"])
    assert mod.main() == 0
    b = tmp_path / "out" / "20261126_t3_b1"
    assert sorted(p.name for p in (b / "research_raw" / "manufacturer").glob("*.json")) == ["101.json", "105.json"]
    sel = json.loads((b / "selection.json").read_text(encoding="utf-8"))
    assert [(r["ean"], r["upi"]) for r in sel] == [(E1, U(101)), (E5, U(105))]


def test_make_source_batches_writes_nothing_when_a_payload_has_no_upi(tmp_path, monkeypatch):
    mod = _mod("make_source_batches")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    monkeypatch.setattr(mod, "ROOT", tmp_path / "out")
    (tmp_path / "queue.json").write_text(json.dumps(QUEUE), encoding="utf-8")
    monkeypatch.setenv("QUEUE_FILE", "queue.json")
    stage = tmp_path / "stage"
    for sub in ("manufacturer", "m360_facts", "gapfill"):
        (stage / "research_raw" / sub).mkdir(parents=True)
        for key, ean in ((101, E1), (105, E5)):
            body = {"product_key": key, "ean": ean, "brand": "Acme", **({"upi": U(key)} if (sub, key) != ("gapfill", 105) else {})}
            (stage / "research_raw" / sub / f"{key}.json").write_text(json.dumps(body), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(stage), "1"])
    with pytest.raises(SystemExit, match="no UPI"):
        mod.main()
    assert not (tmp_path / "out").exists()
