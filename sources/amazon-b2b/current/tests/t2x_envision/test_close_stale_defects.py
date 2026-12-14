"""Board S19: the defect log's stale open rows are closed with a reason; nothing is deleted and no other byte changes."""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision" / "page_gate"))
if sys.platform != "win32":
    sys.modules.setdefault("msvcrt", types.ModuleType("msvcrt"))
import close_stale_defects as c  # noqa: E402

WINDOWS_ONLY = pytest.mark.skipif(sys.platform != "win32", reason="the exclusive open is Windows-only")
HEAD = "store_id,ean,batch,rule_broken,what_is_wrong,severity,status,product_key"
LOG = (HEAD + "\r\n"
       "1,111,b1,S20 (warning),h1 differs from the title,low,open,\r\n"                          # S20 gone -> closed
       "2,222,b1,S15 (warning),gallery has 3 photos,low,open,\r\n"                               # S15 still shown -> live
       "3,333,b1,D05 category fits the product,wrong category,high,open (sweep 20261130T091002Z),\r\n"   # D05 gone -> closed
       "4,444,b1,S20 (warning),h1 differs,low,open,\r\n"                                         # store not in the report
       "5,555,b1,something odd,no rule id here,low,open,\r\n"                                    # no rule id
       "6,666,b1,D05 category fits the product,\"moved to 'Mice', fixed\",high,fixed 2026-11-26 (live store),\r\n"   # not open
       "7,777,b1,D01 D03,not public,info,not public (2026-11-28 10:00),\n"                       # status not 'open': untouched
       "8,888,b1,D01 D03,\"hidden, then fixed\",high,open,\n"                                    # LF row, D01/D03 gone -> closed
       "broken line without enough fields\r\n")


def report(tmp_path: Path, shown: dict[int, list[tuple[str, str]]]) -> Path:
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"started_utc": "2026-12-02 20:00:00", "products": [
        {"id": sid, "fails": [{"check": k} for k, kind in rules if kind == "f"],
         "warns": [{"check": k} for k, kind in rules if kind == "w"]} for sid, rules in shown.items()]}), encoding="utf-8")
    return p


def test_reconcile_closes_only_the_stale_open_rows_and_keeps_every_other_byte(tmp_path):
    now, stamp = c.current_rules([report(tmp_path, {1: [("S16", "w")], 2: [("S15", "w")], 3: [], 5: [], 6: [], 7: [], 8: []})])
    new, n = c.reconcile(LOG, now, "2026-12-02", stamp)
    assert n == {"rows": 8, "open_before": 6, "closed": 3, "live": 1, "store_not_in_report": 1, "no_rule": 1, "unparsed": 1,
                 "newer_than_report": 0, "open_after": 3}
    old, upd = LOG.splitlines(keepends=True), new.splitlines(keepends=True)
    assert len(old) == len(upd)
    changed = [i for i in range(len(old)) if old[i] != upd[i]]
    assert changed == [1, 3, 8]                                                  # exactly the three stale rows, none deleted
    assert upd[1].startswith("1,111,b1,S20 (warning),h1 differs from the title,low,closed 2026-12-02 (was: open; not in the")
    assert "2026-12-02 20:00:00 re-gate" in upd[1] and upd[1].endswith("\r\n")      # reason names the report; CRLF kept
    assert "was: open (sweep 20261130T091002Z)" in upd[3]                           # the old status text is kept in the reason
    assert upd[8].endswith("\n") and not upd[8].endswith("\r\n")                    # an LF row stays LF
    assert upd[0] == old[0] and upd[6] == old[6] and upd[7] == old[7]              # header, fixed and not-public rows untouched
    # run twice: a closed row is not "open" any more, so nothing changes again
    assert c.reconcile(new, now, "2026-12-02", stamp)[1]["closed"] == 0


def test_a_rule_still_shown_as_a_fail_or_a_warning_keeps_the_row_open():
    log = HEAD + "\n9,1,b,D05 category fits,wrong,high,open,\n"
    for kind in ("f", "w"):
        now = {9: {"D05"}}
        assert c.reconcile(log, now, "2026-12-02", "")[1]["live"] == 1, kind


def test_the_row_text_still_parses_as_a_csv_row(tmp_path):
    import csv
    import io
    now, stamp = c.current_rules([report(tmp_path, {3: []})])
    new, _ = c.reconcile(LOG, now, "2026-12-02", stamp)
    row = next(csv.reader(io.StringIO(new.splitlines()[3])))
    assert len(row) == 8 and row[6].startswith("closed 2026-12-02 (was: open (sweep 20261130T091002Z); not in the")


@WINDOWS_ONLY
@pytest.mark.parametrize("frozen", ["2026-12-02", "2031-07-19"])   # two different days: the result must follow the injected date, never the real one
def test_apply_backs_up_rewrites_in_place_and_is_refused_while_the_log_is_open(tmp_path, monkeypatch, capsys, frozen):
    monkeypatch.setattr(c, "utc_today", lambda: frozen)
    log = tmp_path / "DEFECTS.csv"
    log.write_bytes(LOG.encode("utf-8"))
    rep = report(tmp_path, {1: [], 2: [("S15", "w")], 3: [], 8: []})
    monkeypatch.setattr(sys, "argv", ["close_stale_defects.py", "--report", str(rep), "--defects", str(log)])
    assert c.main() == 0 and json.loads(capsys.readouterr().out)["s19"] == "DRY_RUN"
    assert log.read_bytes() == LOG.encode("utf-8")                                  # a dry run changes nothing
    monkeypatch.setattr(sys, "argv", ["close_stale_defects.py", "--report", str(rep), "--defects", str(log), "--apply"])
    assert c.main() == 1 and json.loads(capsys.readouterr().out)["why"].startswith("--apply needs --log-size-at-report")
    monkeypatch.setattr(sys, "argv", ["close_stale_defects.py", "--report", str(rep), "--defects", str(log), "--apply",
                                      "--log-size-at-report", str(len(LOG.encode("utf-8")))])
    with log.open("a", encoding="utf-8"):                                           # an appender holds it open: refused
        assert c.main() == 1
    assert json.loads(capsys.readouterr().out)["s19"] == "REFUSED" and log.read_bytes() == LOG.encode("utf-8")
    assert c.main() == 0
    out = json.loads(capsys.readouterr().out)
    assert out["s19"] == "OK" and out["closed"] == 3
    backups = list(tmp_path.glob("DEFECTS.csv.bak-*-pre-s19"))
    assert len(backups) == 1 and backups[0].read_bytes() == LOG.encode("utf-8")
    assert log.read_text(encoding="utf-8").count(f"closed {frozen}") == 3
    assert c.main() == 0 and not list(tmp_path.glob("DEFECTS.csv.bak-*-pre-s19.2"))   # idempotent: nothing left to close
    assert len(list(tmp_path.glob("DEFECTS.csv.bak-*-pre-s19"))) == 1                 # and no second backup was made


def test_overlapping_reports_resolve_by_freshness_not_by_command_line_order(tmp_path):
    def rep(name, stamp, rules):
        q = tmp_path / name
        q.write_text(json.dumps({"started_utc": stamp, "products": [{"id": 2, "fails": [{"check": r} for r in rules], "warns": []}]}),
                     encoding="utf-8")
        return q
    newer, older = rep("n.json", "2026-12-02 21:00:00", ["S15"]), rep("o.json", "2026-12-02 19:00:00", [])
    for order in ([newer, older], [older, newer]):             # the older report listed last must not win
        now, _ = c.current_rules(order)
        assert now[2] == {"S15"}, order
    same_a, same_b = rep("a.json", "2026-12-02 20:00:00", ["S15"]), rep("b.json", "2026-12-02 20:00:00", ["S20"])
    assert c.current_rules([same_a, same_b])[0][2] == {"S15", "S20"}   # same stamp: union, the safe side


def test_only_the_status_field_changes_even_with_unusual_quoting_and_extra_columns():
    log = (HEAD + "\r\n"
           '"9",111,"b1","S20 (warning)","what, with a comma",low,open,key9,extra,"more"\r\n'
           '10,222,b1,S20 (warning),plain,low,"open (sweep x)",\r\n')
    new, n = c.reconcile(log, {9: set(), 10: set()}, "2026-12-02", "stamp")
    assert n["closed"] == 2
    a, b = new.splitlines(keepends=True)[1:]
    assert a.startswith('"9",111,"b1","S20 (warning)","what, with a comma",low,closed 2026-12-02 (was: open; not in the stamp re-gate),key9,extra,"more"')
    assert a.endswith('"more"\r\n')                                   # every other byte, including the quoting, is as written
    assert b.startswith('10,222,b1,S20 (warning),plain,low,closed 2026-12-02 (was: open (sweep x); not in the stamp re-gate),')


def test_rows_appended_after_the_regate_began_are_never_closed():
    first = "1,111,b1,S20 (warning),h1,low,open,\r\n"
    later = "2,222,b1,S20 (warning),h1,low,open,\r\n"
    log = HEAD + "\r\n" + first + later
    boundary = len((HEAD + "\r\n" + first).encode("utf-8"))      # the log size when the re-gate started
    new, n = c.reconcile(log, {1: set(), 2: set()}, "2026-12-02", "stamp", boundary)
    assert n["closed"] == 1 and n["newer_than_report"] == 1 and new.endswith(later)
