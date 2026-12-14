"""UPI M14: envision-connect.com JSON-LD GTIN from UPI through the store link (scripts/seo/envision_upi_gtin)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "scripts" / "seo" / "envision_upi_gtin"
WORKER = PKG / "php" / "upi_gtin_meta.php"
MOCK = Path(__file__).resolve().parent / "wp_meta_mock.php"
HARNESS = Path(__file__).resolve().parent / "envision_seo_gtin_harness.php"
SEO = ROOT / "roadmap" / "phase2" / "amazon_own" / "envision-connect" / "mu-plugins" / "envision-seo.php"
sys.path.insert(0, str(PKG))

import upi_gtin as m  # noqa: E402

SITE = {"home": "https://envision-connect.com", "db": "u589424892_xtrm", "prefix": "wp_"}
G1, G2, G3 = "04006381333931", "05012345678900", "00012345678905"


def php():
    if not shutil.which("php"):
        pytest.skip("php CLI not installed")
    return shutil.which("php")


# ---------------------------------------------------------------------------------------------------------------- pure decisions
def test_choose_one_none_and_ties():
    assert m.choose([G1], set()) == (G1, "one_gtin")
    assert m.choose([], {G1}) == ("", "no_gtin")
    assert m.choose([G1, G2], {G2}) == (G2, "listing_gtin")
    assert m.choose([G1, G2], set()) == ("", "multi_gtin")
    assert m.choose([G1, G2], {G1, G2}) == ("", "multi_gtin")  # contract 4.7: never break a tie


def row(i, **meta):
    return {"id": i, "st": "publish", "gtin": meta.pop("gtin", None), "lookup": None, "ff_ean": meta.pop("ff_ean", None), "meta": meta}


def test_decide_rows_accepts_only_resolved_and_reports_effect():
    rows = [row(1, envision_gtin14=G1), row(2, envision_gtin14=G2), row(3), row(4, gtin="4006381333931"), row(5, envision_gtin14=G1)]
    link = {"1": (11, "RESOLVED"), "2": (22, "AMBIGUOUS"), "3": (33, "RESOLVED"), "4": (44, "RESOLVED"), "5": (None, "UNKNOWN")}
    norm = {G1: G1, G2: G2, "4006381333931": G1}
    out = m.decide_rows(rows, link, {11: [G1], 33: [G3], 44: [G1, G2]}, norm, "M14-T")
    got = {r["id"]: (r["gtin14"], r["state"]) for r in out["rows"]}
    assert got == {1: (G1, "gtin"), 2: ("", "none|ambiguous"), 3: (G3, "gtin"), 4: (G1, "gtin"), 5: ("", "none|unknown")}
    t = out["tally"]
    assert t["jsonld_keeps"] == 2 and t["jsonld_gains"] == 1 and t["jsonld_drops"] == 2 and "jsonld_changes" not in t
    # A listing whose own barcode differs from the one UPI holds is a change, not a gain.
    other = m.decide_rows([row(6, envision_gtin14=G2)], {"6": (66, "RESOLVED")}, {66: [G1]}, {G2: G2}, "R")
    assert other["tally"]["jsonld_changes"] == 1 and other["rows"][0]["gtin14"] == G1
    assert t["one_gtin"] == 2 and t["listing_gtin"] == 1


def test_resolved_without_product_or_unknown_status_fails_closed():
    with pytest.raises(m.CheckFailed):
        m.decide_rows([row(1)], {"1": (None, "RESOLVED")}, {}, {}, "R")
    with pytest.raises(m.CheckFailed):
        m.decide_rows([row(1)], {"1": (1, "MAYBE")}, {}, {}, "R")


# ------------------------------------------------------------------------------------------------------------ SQL (fake cursor)
class FakeCursor:
    def __init__(self, resolve=None, gtins=None, links=None, upis=None):
        self.upis = upis or {}
        self.sql = []
        self.resolve = resolve or {}
        self.gtins = gtins or {}
        self.links = links or {}
        self._rows = []

    def execute(self, sql, params=()):
        self.sql.append(sql)
        if "upi.resolve_store_listing" in sql:
            ids, site = params
            assert site == "envision-connect.com"
            self._rows = [(i, *self.links.get(i, (None, "UNKNOWN"))) for i in ids]
        elif "upi.resolve_product" in sql:
            vals, kind = params
            self._rows = [(v, *self.resolve.get((kind, v), (None, "UNKNOWN", None))) for v in vals]
        elif "upi.gtin14(v)" in sql:
            self._rows = [(v, v.zfill(14) if v.isdigit() else None) for v in params[0]]
        elif "upi.product_upi" in sql:
            self._rows = [(k, self.upis[k]) for k in params[0] if k in self.upis]
        elif "upi.v_product_identifier" in sql:
            assert "kind = 'gtin'" in sql
            self._rows = [(k, self.gtins[k]) for k in params[0] if k in self.gtins]
        else:
            self._rows = []
        return self

    def fetchall(self):
        return self._rows


def test_plan_live_link_uses_resolve_store_listing_and_registry_gtins():
    c = FakeCursor(links={"1": (11, "RESOLVED"), "2": (22, "CONFLICT")}, gtins={11: [G1]})
    out = m.plan(c, [row(1, envision_gtin14=G2), row(2, envision_gtin14=G1)], "live", "R")
    assert [(r["id"], r["gtin14"], r["state"]) for r in out["rows"]] == [(1, G1, "gtin"), (2, "", "none|conflict")]
    assert any("upi.resolve_store_listing" in s for s in c.sql)
    assert not any("universal_id" in s and "substr" in s for s in c.sql)  # contract 4.8: never parse the Universal ID


def test_plan_mock_link_is_j09s_rule():
    resolve = {("universal_id", "GTIN-" + G1): (11, "RESOLVED", None), ("gtin", G1): (11, "RESOLVED", None),
               ("gtin", G2): (22, "RESOLVED", None)}
    c = FakeCursor(resolve=resolve, gtins={11: [G1]})
    rows = [row(1, exsel_universal_id="GTIN-" + G1, envision_gtin14=G1),   # stamp and GTIN agree: linked
            row(2, exsel_universal_id="GTIN-" + G1, envision_gtin14=G2),   # they name two products: conflict
            row(3, envision_gtin14="05555555555550")]                        # unknown to UPI
    out = m.plan(c, rows, "mock", "R")
    assert [(r["id"], r["state"]) for r in out["rows"]] == [(1, "gtin"), (2, "none|conflict"), (3, "none|unknown")]


class FakeConn:
    def __init__(self, cur):
        self.cur, self.rolled_back, self.closed = cur, False, False

    def cursor(self):
        return self.cur

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def test_main_plan_reads_as_crm_runtime_read_only_and_keeps_keys_internal(tmp_path):
    export = tmp_path / "export.json"
    export.write_text(json.dumps({"site": "https://envision-connect.com", "products": [row(1, envision_gtin14=G1)]}), encoding="utf-8")
    cur = FakeCursor(links={"1": (987654, "RESOLVED")}, gtins={987654: [G1]})
    conn = FakeConn(cur)
    assert m.main(["plan", "--run", str(tmp_path / "run"), "--export", str(export)], connect=lambda: conn) == 0
    assert cur.sql[:2] == ["set transaction read only", "set role crm_runtime"] and conn.rolled_back and conn.closed
    body = json.loads((tmp_path / "run" / "plan.json").read_text(encoding="utf-8"))
    assert body["rows"][0]["gtin14"] == G1 and "987654" not in json.dumps(body)  # product_key never leaves the resolver


def test_main_plan_refuses_another_sites_export(tmp_path):
    export = tmp_path / "export.json"
    export.write_text(json.dumps({"site": "https://exsel.shop", "products": [row(1)]}), encoding="utf-8")
    assert m.main(["plan", "--run", str(tmp_path / "r"), "--export", str(export)], connect=lambda: None) == 2


def test_compare_readback():
    plan_rows = [{"id": 1, "gtin14": G1, "state": "gtin"}, {"id": 2, "gtin14": "", "state": "none|unknown"}]
    live = [{"id": 1, "gtin": [G1], "state": ["gtin"]}, {"id": 2, "gtin": None, "state": ["none|unknown"]}]
    assert m.compare_readback(plan_rows, live) == {"rows": 2, "match": 1, "mismatch_ids": [2], "mismatch": 1}  # key missing
    null = [{"id": 1, "gtin": [G1], "state": ["gtin"]}, {"id": 2, "gtin": [None], "state": ["none|unknown"]}]
    assert m.compare_readback(plan_rows, null)["mismatch"] == 0  # WordPress keeps '' as SQL NULL
    dup = [{"id": 1, "gtin": [G1, None], "state": ["gtin"]}, {"id": 2, "gtin": [None], "state": ["none|unknown"]}]
    assert m.compare_readback(plan_rows, dup)["mismatch_ids"] == [1]  # a duplicate row is still a mismatch


def test_link_live_batches_under_the_statement_timeout(monkeypatch):
    monkeypatch.setattr(m, "LINK_BATCH", 2)
    c = FakeCursor(links={str(i): (i, "RESOLVED") for i in range(5)})
    out = m.link_live(c, [str(i) for i in range(5)])
    assert len(out) == 5 and sum("resolve_store_listing" in s for s in c.sql) == 3

    class Short(FakeCursor):  # the function answers fewer listings than asked: fail closed
        def fetchall(self):
            return self._rows[:-1]
    with pytest.raises(m.CheckFailed):
        m.link_live(Short(), ["1", "2"])


# ---------------------------------------------------------------------------------------------------------- store worker (PHP)
def run_worker(tmp_path, state, rows, mode, journal=None, **plan_over):
    d = tmp_path / f"w{len(list(tmp_path.iterdir()))}"
    d.mkdir()
    shutil.copy(WORKER, d / WORKER.name)
    plan = {"site": "envision-connect.com", "db": SITE["db"], "prefix": SITE["prefix"], "run": "M14-20261130T120000Z", "rows": rows}
    (d / "plan_live.json").write_text(json.dumps({**plan, **plan_over}), encoding="utf-8")
    if journal is not None:
        (d / "journal_in.jsonl").write_text(journal, encoding="utf-8")
    (d / "in.json").write_text(json.dumps({**SITE, **state}), encoding="utf-8")
    cp = subprocess.run([php(), str(MOCK), str(d / "in.json"), str(d / WORKER.name), mode, str(d / "out.json")],
                        capture_output=True, text=True, timeout=120)
    assert cp.returncode == 0, cp.stderr[-500:]
    out = json.loads((d / "out.json").read_text(encoding="utf-8"))
    assert out["error"] is None, out["error"]
    out["dir"] = d
    return out


def pm(out):
    return sorted(map(tuple, out["state"]["postmeta"]))


BEFORE = {"products": [1, 2, 3, 4], "other_posts": [9],
          "postmeta": [[2, "exsel_upi_gtin14", G2], [2, "exsel_upi_gtin_state", "gtin"],
                       [3, "exsel_upi_gtin14", G1], [3, "exsel_upi_gtin_state", "gtin"],
                       [4, "exsel_upi_gtin_state", "gtin"], [4, "exsel_upi_gtin_state", "none|unknown"], [1, "_sku", "X"]]}
ROWS = [{"id": 1, "gtin14": G1, "state": "gtin"}, {"id": 2, "gtin14": "", "state": "none|ambiguous"},
        {"id": 3, "gtin14": G1, "state": "gtin"}, {"id": 4, "gtin14": G1, "state": "gtin"}, {"id": 9, "gtin14": G1, "state": "gtin"}]


def test_worker_refuses_another_site(tmp_path):
    for over in ({"site": "exsel.shop"}, {"db": "u589424892_shop"}, {"prefix": "ec_"}, {"run": ""}):
        out = run_worker(tmp_path, BEFORE, ROWS, "apply", **over)
        assert out["result"]["error"] and pm(out) == sorted(map(tuple, BEFORE["postmeta"]))


def test_worker_lock_and_dry_run_write_nothing(tmp_path):
    out = run_worker(tmp_path, {**BEFORE, "lock_held": True}, ROWS, "apply")
    assert out["result"]["error"] == "another run holds the lock" and pm(out) == sorted(map(tuple, BEFORE["postmeta"]))
    dry = run_worker(tmp_path, BEFORE, ROWS, "dry")
    c = dry["result"]["counts"]
    assert pm(dry) == sorted(map(tuple, BEFORE["postmeta"])) and dry["state"]["released"]
    assert (c["changed"], c["unchanged"], c["duplicate_meta"], c["not_a_product"], c["written"]) == (2, 1, 1, 1, 0)


def test_worker_apply_journals_before_writing_and_rollback_restores(tmp_path):
    out = run_worker(tmp_path, BEFORE, ROWS, "apply")
    c = out["result"]["counts"]
    assert (c["written"], c["failed"]) == (2, 0)
    got = {(r[0], r[1]): r[2] for r in out["state"]["postmeta"]}
    assert got[(1, "exsel_upi_gtin14")] == G1 and got[(1, "exsel_upi_gtin_state")] == "gtin"
    assert got[(2, "exsel_upi_gtin14")] == "" and got[(2, "exsel_upi_gtin_state")] == "none|ambiguous"
    assert not any(r[0] == 9 for r in out["state"]["postmeta"])  # a page is never touched
    assert [r for r in out["state"]["postmeta"] if r[0] == 4] == [r for r in BEFORE["postmeta"] if r[0] == 4]  # duplicate left alone
    lines = [json.loads(x) for x in (out["dir"] / out["result"]["journal"]).read_text(encoding="utf-8").splitlines()]
    assert lines[0]["phase"] == "header" and [x["phase"] for x in lines[1:]] == ["intent", "done", "intent", "done"]
    assert lines[1]["prev"] == {"gtin": None, "state": None} and lines[3]["prev"] == {"gtin": G2, "state": "gtin"}
    journal = (out["dir"] / out["result"]["journal"]).read_text(encoding="utf-8")

    # Someone changes product 2 after the run: rollback restores product 1 and leaves product 2's new value alone.
    after = {**BEFORE, "postmeta": [r for r in out["state"]["postmeta"] if not (r[0] == 2 and r[1] == "exsel_upi_gtin_state")]
             + [[2, "exsel_upi_gtin_state", "none|conflict"]]}
    rb = run_worker(tmp_path, after, ROWS, "rollback", journal=journal)
    rc = rb["result"]["counts"]
    got = {(r[0], r[1]): r[2] for r in rb["state"]["postmeta"]}
    assert (1, "exsel_upi_gtin14") not in got and (1, "exsel_upi_gtin_state") not in got
    assert got[(2, "exsel_upi_gtin14")] == G2 and got[(2, "exsel_upi_gtin_state")] == "none|conflict"
    assert (rc["restored"], rc["skipped_changed_since"], rc["failed"]) == (3, 1, 0)


def test_worker_rollback_refuses_another_sites_journal(tmp_path):
    j = json.dumps({"phase": "header", "site": "exsel.shop", "db": "x", "prefix": "wp_", "run": "R"}) + "\n"
    out = run_worker(tmp_path, BEFORE, ROWS, "rollback", journal=j)
    assert out["result"]["error"] == "journal is for another site" and out["state"]["released"]


def test_worker_fails_closed_on_a_failed_write(tmp_path):
    out = run_worker(tmp_path, {**BEFORE, "fail_update_ids": [1]}, ROWS, "apply")
    c = out["result"]["counts"]
    assert (c["failed"], c["written"]) == (1, 0)  # stops at the first failure; the journal holds its intent for rollback
    lines = (out["dir"] / out["result"]["journal"]).read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[-1])["phase"] == "intent"


def test_worker_journal_failures_never_leave_an_unrecorded_write(tmp_path):
    unchanged = sorted(map(tuple, BEFORE["postmeta"]))
    head = run_worker(tmp_path, {**BEFORE, "fail_journal_line": 1}, ROWS, "apply")       # header
    assert head["result"]["error"].startswith("journal header could not be written") and pm(head) == unchanged
    intent = run_worker(tmp_path, {**BEFORE, "fail_journal_line": 2}, ROWS, "apply")     # first intent
    c = intent["result"]["counts"]
    assert (c["failed"], c["written"]) == (1, 0) and pm(intent) == unchanged
    done = run_worker(tmp_path, {**BEFORE, "fail_journal_line": 3}, ROWS, "apply")       # first done: written, intent on disk
    c = done["result"]["counts"]
    assert (c["failed"], c["written"]) == (1, 1)
    raw = (done["dir"] / done["result"]["journal"]).read_text(encoding="utf-8").split("\n")
    lines = [json.loads(x) for x in raw[:-1]]  # the torn half-line of the failed "done" append is the last fragment
    assert [x["phase"] for x in lines] == ["header", "intent"] and lines[1]["id"] == 1 and raw[-1].startswith('{"phase":"do')
    assert not any(r[0] == 2 and r[2] == "none|ambiguous" for r in done["state"]["postmeta"])  # stopped after product 1


def test_worker_rollback_refuses_a_malformed_journal_and_skips_non_products(tmp_path):
    head = json.dumps({"phase": "header", "site": "envision-connect.com", "db": SITE["db"], "prefix": "wp_", "run": "R"}) + "\n"
    tail = json.dumps({"phase": "done", "id": 1}) + "\n"
    bad = run_worker(tmp_path, BEFORE, ROWS, "rollback", journal=head + "{not json\n" + tail)  # corruption inside the journal
    assert bad["result"]["error"] == "journal has a malformed line before its end: nothing restored"
    assert pm(bad) == sorted(map(tuple, BEFORE["postmeta"]))
    page = {**BEFORE, "postmeta": BEFORE["postmeta"] + [[9, "exsel_upi_gtin14", G1], [9, "exsel_upi_gtin_state", "gtin"]]}
    j = head + json.dumps({"phase": "intent", "id": 9, "prev": {"gtin": None, "state": None}, "new": {"gtin": G1, "state": "gtin"}}) + "\n"
    out = run_worker(tmp_path, page, ROWS, "rollback", journal=j)
    assert out["result"]["counts"]["not_a_product"] == 1 and pm(out) == sorted(map(tuple, page["postmeta"]))


def test_torn_journal_tail_after_a_completed_write_still_rolls_back(tmp_path):
    # Real torn appends (half a line on disk): at the first done (line 3), and at the second intent after product 1 completed (line 4).
    for line in (3, 4):
        run = run_worker(tmp_path, {**BEFORE, "fail_journal_line": line}, ROWS, "apply")
        assert run["result"]["counts"]["failed"] == 1 and run["result"]["counts"]["written"] == 1
        journal = (run["dir"] / run["result"]["journal"]).read_text(encoding="utf-8")
        assert not journal.endswith("\n")  # the torn bytes really are there
        rb = run_worker(tmp_path, {**BEFORE, "postmeta": run["state"]["postmeta"]}, ROWS, "rollback", journal=journal)
        assert rb["result"].get("error") is None and rb["result"]["journal_torn_tail"] == 1
        assert pm(rb) == sorted(map(tuple, BEFORE["postmeta"]))  # product 1 back to its prior (absent) keys


def test_rollback_after_a_partial_two_key_write(tmp_path):
    head = json.dumps({"phase": "header", "site": "envision-connect.com", "db": SITE["db"], "prefix": "wp_", "run": "R"}) + "\n"
    intent = json.dumps({"phase": "intent", "id": 3, "prev": {"gtin": G1, "state": "gtin"}, "new": {"gtin": "", "state": "none|unknown"}}) + "\n"
    half = {**BEFORE, "postmeta": [r for r in BEFORE["postmeta"] if not (r[0] == 3 and r[1] == "exsel_upi_gtin14")] + [[3, "exsel_upi_gtin14", ""]]}
    rb = run_worker(tmp_path, half, ROWS, "rollback", journal=head + intent)  # crash after the first key only
    c = rb["result"]["counts"]
    assert (c["restored"], c["already_prior"], c["skipped_changed_since"]) == (1, 1, 0)
    assert pm(rb) == sorted(map(tuple, BEFORE["postmeta"]))


def test_identifier_view_has_the_columns_the_plan_selects():
    ddl = ROOT / "research" / "catalogue" / "upi_v4_serving_views.sql"
    if not ddl.exists():
        pytest.skip("view DDL not in this checkout")
    block = ddl.read_text(encoding="utf-8").split("create or replace view upi.v_product_identifier", 1)[1].split(";", 1)[0]
    for col in ("r.product_key,", "r.kind,", "r.value,"):
        assert col in block  # upi_gtin.plan selects product_key and value where kind = 'gtin'


def test_worker_readback(tmp_path):
    out = run_worker(tmp_path, BEFORE, ROWS[:2], "readback")
    assert out["result"]["live"] == [{"id": 1, "gtin": None, "state": None, "upi": None}, {"id": 2, "gtin": [G2], "state": ["gtin"], "upi": None}]


# ------------------------------------------------------------------------------------------------------- envision-seo.php node
def test_envision_seo_product_node_gtin_from_upi():
    cp = subprocess.run([php(), str(HARNESS), str(SEO)], capture_output=True, text=True, timeout=120)
    assert cp.returncode == 0, cp.stdout[-2000:] + cp.stderr[-500:]
    assert cp.stdout.strip().splitlines()[-1].startswith("M14 ")


# ------------------------------------------------------------------------------------------------------------ the UPI itself
def test_plan_carries_the_upi_and_never_breaks_a_tie():
    links = {"1": (11, "RESOLVED"), "2": (22, "RESOLVED"), "3": (33, "CONFLICT")}
    c = FakeCursor(links=links, gtins={11: [G1]}, upis={11: ["GTIN-" + G1], 22: ["GTIN-" + G2, "GTIN-" + G3]})
    out = m.plan(c, [row(1), row(2), row(3)], "live", "R")
    assert [r["upi"] for r in out["rows"]] == ["GTIN-" + G1, "", ""]


def test_unreadable_upi_links_leave_the_stored_upi_alone():
    out = m.plan(FakeCursor(links={"1": (11, "RESOLVED")}, gtins={11: [G1]}), [row(1)], "live", "R")
    assert "upi" not in out["rows"][0]


def test_worker_writes_the_upi_and_rolls_it_back(tmp_path):
    rows = [{**ROWS[0], "upi": "GTIN-" + G1}]
    run = run_worker(tmp_path, BEFORE, rows, "apply")
    assert run["result"]["counts"]["failed"] == 0
    assert (rows[0]["id"], "exsel_upi", "GTIN-" + G1) in pm(run)
    journal = (run["dir"] / run["result"]["journal"]).read_text(encoding="utf-8")
    rb = run_worker(tmp_path, {**BEFORE, "postmeta": run["state"]["postmeta"]}, rows, "rollback", journal=journal)
    assert pm(rb) == sorted(map(tuple, BEFORE["postmeta"]))
    bad = run_worker(tmp_path, BEFORE, [{**ROWS[0], "upi": "B000000000"}], "apply")
    assert bad["result"]["counts"]["failed"] == 1 and pm(bad) == sorted(map(tuple, BEFORE["postmeta"]))
