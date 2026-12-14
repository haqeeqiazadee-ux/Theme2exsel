"""UPI migration step M11 + D3b: Envision pricing resolves identity through the UPI (dark until ENVISION_UPI_IDENTITY=1).

Contract docs/upi-v5/UPI-CONSUMER-CONTRACT.md. Listing state stays keyed by store_id and carries product_key (NULL with its status
unless RESOLVED). Source products take their UK ASINs and GTINs from the UPI instead of the EAN-to-ASIN tables. C1e is mocked here.
Fixtures only: no network, no database.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import envision_status_db as esd
import set_prices as sp
import set_prices_db as spdb
import set_prices_keepa as spk
import set_prices_sources as sps
import supplier_api_offers as apis
import upi_keys

MIGRATION = REPO / "supabase" / "migrations" / "20261130180000_envision_pricing_upi_product_key.sql"
MOQ_GS = REPO / "scripts" / "dhl_sheet" / "MOQ.gs"


@pytest.fixture
def upi_on(monkeypatch):
    monkeypatch.setenv(upi_keys.FLAG_ENV, "1")


@pytest.fixture
def upi_off(monkeypatch):
    monkeypatch.delenv(upi_keys.FLAG_ENV, raising=False)


# ---------- the flag -------------------------------------------------------------------------------------------------------

def test_the_flag_is_off_unless_set_to_a_true_word():
    assert not upi_keys.enabled({}) and not upi_keys.enabled({upi_keys.FLAG_ENV: "0"}) and not upi_keys.enabled({upi_keys.FLAG_ENV: "no"})
    assert all(upi_keys.enabled({upi_keys.FLAG_ENV: v}) for v in ("1", "true", "YES", " on "))


# ---------- resolver calls (fake cursor) -----------------------------------------------------------------------------------

class Cur:
    """Answers resolve_store_listing, resolve_product(kind, code) and v_product_identifier from tables, by input."""

    def __init__(self, listing=None, by_kind=None, idents=None, c1e=True, cols=2):
        self.listing, self.by_kind, self.idents, self.c1e, self.cols = listing or {}, by_kind or {}, idents or [], c1e, cols
        self.sql: list[str] = []
        self._rows: list = []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        if "to_regprocedure" in sql:
            self._rows = [(self.c1e,)]
        elif "resolve_store_listing" in sql:
            self._rows = [(lid, *ans) for lid in params[0] for ans in self.listing.get(lid, [])]
        elif "resolve_product" in sql:
            codes, kind = params
            self._rows = [(c, *ans) for c in codes for ans in (self.by_kind.get(kind, {}).get(c) or [(None, None)])]
        elif "v_product_identifier" in sql:
            keys, scope = params
            self._rows = [r for r in self.idents if r[0] in keys and (r[1] == "gtin" or (r[1] == "asin" and scope == "UK"))]
        elif "information_schema.columns" in sql:
            self._rows = [(self.cols,)]
        else:
            raise AssertionError(sql)

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0]


def test_a_listing_resolves_by_link_then_stamp_then_gtin_and_never_breaks_a_tie():
    cur = Cur(listing={"1": [(11, "RESOLVED")], "2": [(None, "UNKNOWN")], "3": [(None, "AMBIGUOUS")], "4": [(None, "UNKNOWN")],
                       "5": [(55, "RESOLVED"), (56, "RESOLVED")], "6": [(None, "UNKNOWN")]},
              by_kind={"universal_id": {"GTIN-00000000000017": [(22, "RESOLVED")]},
                       "gtin": {"5012345678900": [(33, "RESOLVED")], "4006381333931": [(None, "UNKNOWN")]}})
    got = upi_keys.listing_keys(cur, {1: {"gtin": "x"}, 2: {"universal_id": "GTIN-00000000000017", "gtin": "5012345678900"},
                                      3: {"gtin": "5012345678900"}, 4: "5012345678900", 5: {}, 6: {"gtin": "4006381333931"}})
    assert got[1] == {"product_key": 11, "upi_status": "RESOLVED", "upi_source": "listing"}
    assert got[2] == {"product_key": 22, "upi_status": "RESOLVED", "upi_source": "universal_id"}   # the stamp before the GTIN
    assert got[3]["product_key"] is None and got[3]["upi_status"] == "AMBIGUOUS"                    # no fallback past AMBIGUOUS
    assert got[4] == {"product_key": 33, "upi_status": "RESOLVED", "upi_source": "gtin"}
    assert got[5]["product_key"] is None and got[5]["upi_status"] == "AMBIGUOUS"                    # two rows: never the first
    assert got[6] == {"product_key": None, "upi_status": "UNKNOWN", "upi_source": "gtin"}


def test_before_c1e_is_live_a_listing_goes_straight_to_its_stamp_and_gtin():
    cur = Cur(c1e=False, by_kind={"gtin": {"5012345678900": [(33, "RESOLVED")]}})
    got = upi_keys.listing_keys(cur, {7: {"gtin": "5012345678900"}, 8: {}})
    assert got[7]["product_key"] == 33 and got[8] == {"product_key": None, "upi_status": "UNKNOWN", "upi_source": "listing"}
    assert not any("resolve_store_listing" in s for s in cur.sql)


def test_a_source_product_takes_its_uk_asins_and_gtins_from_the_upi():
    cur = Cur(by_kind={"gtin": {"00730143315289": [(9, "RESOLVED")], "04038986110723": [(None, "UNKNOWN")]}},
              idents=[(9, "asin", "B0CXYZ1234"), (9, "gtin", "00730143315289"), (9, "gtin", "07301433152896"), (9, "mpn", "X")])
    got = upi_keys.source_identities(cur, ["00730143315289", "04038986110723"])
    assert got["00730143315289"] == {"product_key": 9, "upi_status": "RESOLVED", "upi_source": "gtin", "asins": ["B0CXYZ1234"],
                                     "gtins": ["00730143315289", "07301433152896"]}
    assert got["04038986110723"]["product_key"] is None and got["04038986110723"]["asins"] == []


def test_a_key_is_stored_only_with_resolved():
    assert upi_keys.upi_fields({"product_key": 5, "upi_status": "AMBIGUOUS"}) == {"product_key": None, "upi_status": "AMBIGUOUS"}
    assert upi_keys.upi_fields({"product_key": 5, "upi_status": "RESOLVED"}) == {"product_key": 5, "upi_status": "RESOLVED"}
    assert upi_keys.upi_fields(None) == {"product_key": None, "upi_status": None}


def test_the_resolver_runs_read_only_as_crm_runtime_and_errors_carry_the_class_only():
    seen: list[str] = []

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def cursor(self):
            class C(Cur):
                def execute(self, sql, params=None):
                    seen.append(sql)
                    if sql.startswith("set "):
                        return
                    raise RuntimeError("postgresql://user:secret@host/db")

                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    return False
            return C()

        def rollback(self):
            seen.append("rollback")

    with pytest.raises(upi_keys.UpiUnavailable) as err:
        upi_keys.fetch_listing_keys({1: {"gtin": "5012345678900"}}, connector=Conn)
    assert "secret" not in str(err.value) and "RuntimeError" in str(err.value)
    assert seen[:2] == ["set transaction read only", "set role crm_runtime"]


# ---------- sources: UPI instead of EAN-to-ASIN ----------------------------------------------------------------------------

def test_build_product_carries_the_product_key_and_says_why_there_is_no_asin():
    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    key = "00730143315289"
    data = {"offers": {}, "run": {}, "amazon": [], "asins": {key: []},
            "upi": {key: {"product_key": 9, "upi_status": "RESOLVED", "asins": [], "gtins": [key]}}}
    got = sps.build_product("0730143315289", data, {"rate": 0.85}, now)
    assert got["product_key"] == 9 and got["upi_status"] == "RESOLVED" and "UPI: no UK ASIN for product" in got["problems"]
    data["upi"][key] = {"product_key": None, "upi_status": "UNKNOWN", "asins": [], "gtins": []}
    assert "UPI: EAN not resolved (UNKNOWN)" in sps.build_product("0730143315289", data, {"rate": 0.85}, now)["problems"]
    legacy = sps.build_product("0730143315289", {k: v for k, v in data.items() if k != "upi"}, {"rate": 0.85}, now)
    assert "product_key" not in legacy and "no ASIN for EAN" in legacy["problems"]            # flag off: unchanged
    assert all(p.startswith(sp.REDECIDED_PROBLEMS) for p in ("UPI: no UK ASIN for product", "UPI: EAN not resolved (UNKNOWN)"))


def test_a_upi_outage_refuses_the_run_instead_of_holding_every_price():
    def down(keys):
        raise upi_keys.UpiUnavailable("UPI read failed: OperationalError")

    with pytest.raises(SystemExit, match="refused: UPI identity unavailable"):
        sps.upi_identities(["00730143315289"], [], fetch=down)


def test_gather_under_the_flag_never_reads_the_ean_to_asin_tables(monkeypatch, upi_on):
    from contextlib import contextmanager

    @contextmanager
    def nothing(name, problems):
        yield None

    monkeypatch.setattr(sps, "connect", nothing)
    monkeypatch.setattr(sps, "offer_source", lambda: "fms")
    monkeypatch.setattr(sps, "fetch_master_asins", lambda *a: pytest.fail("master_product is an EAN-to-ASIN table"))
    monkeypatch.setattr(sps, "fetch_scraper_asins", lambda *a: pytest.fail("the Scraper ASIN table is an EAN-to-ASIN table"))
    monkeypatch.setattr(upi_keys, "fetch_source_identities", lambda keys: {
        k: {"product_key": 9, "upi_status": "RESOLVED", "asins": ["B0CXYZ1234"], "gtins": [k]} for k in keys})
    filed: list = []
    monkeypatch.setattr(upi_keys, "file_proposals", lambda items: (filed.extend(items), {"filed": len(items)})[1])
    data = sps.gather(["00730143315289"], [])
    assert data["asins"]["00730143315289"] == [{"asin": "B0CXYZ1234", "source": "upi:v_product_identifier", "mpn": None}]
    assert filed == [] and data["upi_proposals"] == {"filed": 0}                           # RESOLVED: nothing to propose


def test_an_unresolved_source_gtin_is_proposed_never_minted():
    items = upi_keys.proposal_items({"1": {"upi_status": "RESOLVED"}, "2": {"upi_status": "UNKNOWN"}, "3": {"upi_status": "INVALID"},
                                     "4": {"upi_status": "AMBIGUOUS"}}, "scope")
    assert [(k, v) for k, v, _s, _e in items] == [("gtin", "2"), ("gtin", "4")]          # INVALID is fixed at the source
    assert upi_keys.file_proposals([]) == {"filed": 0}


def test_keepa_code_search_is_not_an_identity_source_under_the_flag(upi_on):
    class Client:
        lookup_unit = unit = 1

        def lookup_asin(self, ean):
            pytest.fail("Keepa code= search must not resolve identity under UPI")

    note = spk._refresh_one({"ean13": "0730143315289", "asin": None, "upi_status": "UNKNOWN", "problems": []}, Client(), None,
                            lambda: datetime.now(timezone.utc))
    assert note["status"] == "NO_UPI_ASIN" and note["executed"] is False


def test_itscope_takes_the_products_other_upi_gtin_and_never_a_shared_one(upi_on):
    ryzen, other, wave_ean = "00730143315289", "00000000000017", "7301433152896"
    product = {"ean": wave_ean, "manufacturerSKU": "100-100001084WOF", "manufacturerName": "AMD",
               "supplierItems": [{"conditionId": "1", "supplierName": "Wave", "price": "318.49", "stock": "100", "externalStock": "0",
                                  "currencyCode": "EUR", "lastStockUpdate": "2026-11-12T18:30:00+01:00",
                                  "priceLastUpdate": "2026-11-12T18:30:00+01:00"}]}

    class Session:
        def get(self, url, headers=None, timeout=None):
            eans = url.split("ean=")[1].split("/")[0].split(",")

            class R:
                ok, status_code = True, 200

                def json(self):
                    return {"product": [product] if wave_ean in eans else []}

                def raise_for_status(self):
                    return None
            return R()

    now = datetime(2026, 11, 12, 18, 0, tzinfo=timezone.utc)
    got, notes = apis.fetch_itscope(Session(), [ryzen], {}, auth=lambda: "x", now=now, alternates={ryzen: ["07301433152896"]})
    assert [o["supplier"] for o in got[ryzen]] == ["ITScope API - Wave"] and "UPI GTIN of the same product" in notes[0]
    shared, _ = apis.fetch_itscope(Session(), [ryzen, other], {}, auth=lambda: "x", now=now,
                                   alternates={ryzen: ["07301433152896"], other: ["07301433152896"]})
    assert shared[ryzen] == [] and shared[other] == []                                      # one GTIN, two of our keys: neither
    none, _ = apis.fetch_itscope(Session(), [ryzen], {}, auth=lambda: "x", now=now, alternates={ryzen: []})
    assert none[ryzen] == []                                                                # the reviewed table is not used under UPI


# ---------- set_prices: the listing's key on the plan row, and a hold on a mismatch ------------------------------------------

def test_attach_listing_upi_is_a_no_op_with_the_flag_off(upi_off):
    items = [{"store_id": 5, "ean13": "0730143315289"}]
    assert sp.attach_listing_upi(items, fetch=lambda l: pytest.fail("no UPI call when dark")) == {} and items == [{"store_id": 5, "ean13": "0730143315289"}]


def test_a_listing_and_ean_resolving_to_different_products_holds(upi_on):
    items = [{"store_id": 5, "ean13": "1", "asin": "B0SAME0001", "product_key": 9, "upi_status": "RESOLVED", "store_upi_ids": {"gtin": "1"}},
             {"store_id": 6, "ean13": "2", "asin": "B0OTHER001", "product_key": 7, "upi_status": "RESOLVED"},
             {"store_id": 8, "ean13": "3", "upi_status": "UNKNOWN"}, {"ean13": "4"}]
    got = sp.attach_listing_upi(items, fetch=lambda l: {5: {"product_key": 9, "upi_status": "RESOLVED"},
                                                        6: {"product_key": 8, "upi_status": "RESOLVED"}})
    assert got == {"listings": 3, "resolved": 2, "mismatched": 1}
    assert sp.UPI_MISMATCH not in items[0].get("join_problems", []) and items[1]["join_problems"] == [sp.UPI_MISMATCH]
    assert items[2]["listing_upi"] == {"product_key": None, "upi_status": "UNKNOWN", "upi_source": "unavailable"}
    assert "listing_upi" not in items[3]
    # Codex M11 R1-002: only the listing's own product's ASIN may reach the sheet
    assert (items[0]["listing_upi_asin"], items[1]["listing_upi_asin"], items[2]["listing_upi_asin"]) == ("B0SAME0001", "", "")


def test_a_listing_lookup_failure_leaves_keys_null_and_never_holds(upi_on):
    def down(listings):
        raise upi_keys.UpiUnavailable("UPI read failed: OperationalError")

    items = [{"store_id": 5, "ean13": "1", "product_key": 9, "upi_status": "RESOLVED"}]
    got = sp.attach_listing_upi(items, fetch=down)
    assert got["error"] == "UpiUnavailable" and items[0]["listing_upi"]["product_key"] is None and "join_problems" not in items[0]


# ---------- tables: product_key + upi_status, only when the migration has run -----------------------------------------------

class DbConn:
    def __init__(self, cur):
        self.cur, self.committed = cur, False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        cur = self.cur

        class Ctx:
            def __enter__(self):
                return cur

            def __exit__(self, *exc):
                return False
        return Ctx()

    def commit(self):
        self.committed = True


class TableCur:
    def __init__(self, cols, held=0):
        self.cols, self.held, self.sql, self.many = cols, held, [], []
        self._row = None

    def execute(self, sql, params=None):
        self.sql.append(sql)
        if "to_regclass" in sql:
            self._row = ("t",)
        elif "information_schema.columns" in sql:
            self._row = (self.cols,)
        elif "count(*)" in sql:
            self._row = (self.held,)

    def fetchone(self):
        return self._row

    def executemany(self, sql, rows):
        self.many.append((sql, list(rows)))


ROW = {"store_id": 5, "sku": "OC200", "ean13": "0730143315289", "verdict": "price", "price_ex": "10.00", "ship_unit_ex": "1.00",
       "shelf_ex": "11.00", "shelf_inc": "13.20", "moq": 20, "stock": 100, "product_key": 9, "upi_status": "RESOLVED"}


def test_the_pricing_table_gets_product_key_only_when_the_flag_is_on_and_the_columns_exist(monkeypatch):
    monkeypatch.delenv(upi_keys.FLAG_ENV, raising=False)
    cur = TableCur(cols=2)
    assert spdb.record([ROW], "2026-11-30T18:00:00Z", "plan.json", connector=lambda: DbConn(cur)) == {"table": spdb.TABLE, "written": 1}
    sql, rows = cur.many[0]
    assert "product_key" not in sql and "product_key" not in rows[0]                       # dark: the same INSERT as before
    monkeypatch.setenv(upi_keys.FLAG_ENV, "1")
    cur = TableCur(cols=0)
    got = spdb.record([ROW], "2026-11-30T18:00:00Z", "plan.json", connector=lambda: DbConn(cur))
    assert got["upi"].startswith("columns pending migration") and "product_key" not in cur.many[0][0]
    cur = TableCur(cols=2)
    spdb.record([ROW, ROW | {"store_id": 6, "upi_status": "AMBIGUOUS"}], "2026-11-30T18:00:00Z", "plan.json", connector=lambda: DbConn(cur))
    sql, rows = cur.many[0]
    assert "product_key = EXCLUDED.product_key" in sql and [(r["product_key"], r["upi_status"]) for r in rows] == [(9, "RESOLVED"), (None, "AMBIGUOUS")]


def test_the_status_table_carries_each_listings_key_when_given(monkeypatch):
    products = [{"id": 5, "sku": "OC200", "meta_data": [{"key": "exsel_universal_id", "value": "GTIN-00730143315289"}]},
                {"id": 6, "sku": "X", "meta_data": []}]
    plain = esd.status_rows([["SKU", "Minimum Order Quantity", "MOQ Status"]], products, "2026-11-30T18:00:00Z", "p")
    assert "product_key" not in plain[0]
    rows = esd.status_rows([["SKU", "Minimum Order Quantity", "MOQ Status"]], products, "2026-11-30T18:00:00Z", "p", {5: {"product_key": 9, "upi_status": "RESOLVED"}})
    assert [(r["store_id"], r["product_key"], r["upi_status"]) for r in rows] == [(5, 9, "RESOLVED"), (6, None, "UNKNOWN")]
    assert esd.listing_ids(products[0])["universal_id"] == "GTIN-00730143315289"
    cur = TableCur(cols=0, held=2)
    esd.record(rows, connector=lambda: DbConn(cur))
    assert "product_key" not in cur.many[0][0] and "product_key" not in cur.many[0][1][0]    # columns absent: the old INSERT
    cur = TableCur(cols=2, held=2)
    esd.record(rows, connector=lambda: DbConn(cur))
    assert "product_key" in cur.many[0][0] and cur.many[0][1][0]["product_key"] == 9
    monkeypatch.delenv(upi_keys.FLAG_ENV, raising=False)
    assert esd.listing_upi(products, fetch=lambda l: pytest.fail("dark")) == (None, {})


def test_the_migration_is_additive_with_the_resolver_statuses_and_a_rollback():
    sql = MIGRATION.read_text(encoding="utf-8")
    body = sql.split("-- Rollback")[0]
    assert "DROP TABLE" not in body and "DELETE" not in body.upper().replace("ON DELETE", "")
    for table in ("app.envision_product_pricing", "app.envision_catalogue_status"):
        assert f"ALTER TABLE {table}\n  ADD COLUMN IF NOT EXISTS product_key bigint" in body
    listed = re.findall(r"upi_status IN \(([^)]*)\)", body)
    assert len(listed) == 2 and all(tuple(re.findall(r"'([A-Z]+)'", x)) == ("RESOLVED", "UNKNOWN", "AMBIGUOUS", "CONFLICT", "INVALID")
                                    for x in listed)
    assert body.count("product_key IS NULL OR upi_status = 'RESOLVED'") == 2 and "REFERENCES" not in body
    assert "DROP COLUMN IF EXISTS product_key" in sql.split("-- Rollback")[1]


def test_the_itscope_login_never_sees_product_key():
    """Codex M11 R2-001: the cross-project ITScope login keeps column-level SELECT on the legacy columns only, in the migration
    (before the columns are added) and in the script that (re)creates the login."""
    body = MIGRATION.read_text(encoding="utf-8").split("-- Rollback")[0]
    legacy = "GRANT SELECT (store_id, sku, ean13, status, synced_utc, source_plan) ON app.envision_catalogue_status TO itscope_funnel"
    assert "REVOKE SELECT ON app.envision_catalogue_status FROM itscope_funnel" in body and legacy in body
    assert body.index(legacy) < body.index("ALTER TABLE app.envision_catalogue_status\n  ADD COLUMN")
    login = (REPO / "scripts" / "operations" / "itscope_golive" / "create_funnel_login.py").read_text(encoding="utf-8")
    assert "GRANT SELECT ON app.envision_catalogue_status" not in login
    revoke, grant = "REVOKE SELECT ON app.envision_catalogue_status FROM {ROLE};", "GRANT SELECT (store_id, sku, ean13"
    block = login[login.index('sql(f"""\nBEGIN;'):]
    assert block.index(revoke) < block.index(grant) < block.index("COMMIT;")   # Codex R3-001: one transaction, revoke first
    assert "GRANT SELECT (store_id, sku, ean13, status, synced_utc, source_plan) ON app.envision_catalogue_status TO {ROLE}" in login


# ---------- D3b: the sheet gets the listing and the UPI ASIN; MOQ.gs reads them -------------------------------------------

def test_the_sheet_gets_store_id_and_upi_asin_only_under_the_flag(monkeypatch):
    values = [["SKU", "Name"], ["OC200", "x"]]
    row = {"sku": "OC200", "store_id": 5, "verdict": "hold", "upi_status": "RESOLVED", "upi_asin": "B0CXYZ1234",
           "sources": {"asin": "B0WRONG001"}}
    monkeypatch.delenv(upi_keys.FLAG_ENV, raising=False)
    data, counts = sp.sheet_cells(values, [row], "30/11/2026")
    assert counts["headers_created"] == len(sp.SET_PRICES_COLS) and not any("UPI" in str(d["values"]) for d in data)
    monkeypatch.setenv(upi_keys.FLAG_ENV, "1")
    data, counts = sp.sheet_cells(values, [row], "30/11/2026")
    cells = {d["values"][0][0] for d in data}
    assert counts["headers_created"] == len(sp.SET_PRICES_COLS) + 2 and {sp.COL_STORE_ID, sp.COL_UPI_ASIN, "5", "B0CXYZ1234"} <= cells
    assert sp.upi_sheet_asin(row | {"upi_status": "UNKNOWN"}) == ""                           # unresolved: no ASIN on the sheet
    assert sp.upi_sheet_asin(row | {"upi_asin": ""}) == "" and "B0WRONG001" not in cells          # never the EAN product's ASIN
    assert not any(str(row.get("product_key")) in c for c in cells if row.get("product_key"))  # product_key never on the sheet


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_moq_gs_takes_the_upi_asin_for_a_stamped_row_and_never_guesses_from_its_sku(tmp_path):
    src = MOQ_GS.read_text(encoding="utf-8")
    fn = re.search(r"function moqHeaderMap_\(headers\) \{.*?\n\}\n", src, re.DOTALL).group(0)
    asin = re.search(r"function moqRowAsin_\(row, map\) \{.*?\n\}\n", src, re.DOTALL).group(0)
    moq_in = re.search(r"var MOQ_IN = \{.*?\n\};\n", src, re.DOTALL).group(0)
    script = tmp_path / "t.js"
    script.write_text(moq_in + "var MOQ_ENV_OUT = [];\nvar MOQ_ASIN_RE = /^B0[A-Z0-9]{8}$/;\n" + fn + asin + """
var h = ['SKU', 'ASIN', 'Set Prices: Store ID', 'Set Prices: UPI ASIN'];
var m = moqHeaderMap_(h);
var out = [
  moqRowAsin_(['B0SKUSHAPE', '', '5', 'B0UPIASIN1'], m),
  moqRowAsin_(['B0SKUSHAPE', 'B0COLUMN01', '5', ''], m),
  moqRowAsin_(['B0SKUSHAPE', '', '', ''], m),
  moqRowAsin_(['B0SKUSHAPE', '', '', ''], moqHeaderMap_(['SKU']))
];
console.log(JSON.stringify(out));
""", encoding="utf-8")
    got = json.loads(subprocess.run(["node", str(script)], capture_output=True, check=True).stdout.decode("utf-8"))
    assert got == ["B0UPIASIN1", "", "B0SKUSHAPE", "B0SKUSHAPE"]   # stamped rows: UPI only; unstamped rows: the rule before D3b
