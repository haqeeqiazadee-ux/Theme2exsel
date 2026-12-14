"""Board S19 (2 Dec 2026): close the stale rows of the defect log. Marks them closed with a reason; deletes nothing.

    python close_stale_defects.py --report <gate report.json> [--report ...]      dry run (default): the counts
    python close_stale_defects.py --report ... --apply                           back up, then close

C:/q/page-qa/DEFECTS.csv is append-only: the sweep and the batch certifier add a row per failure or warning and nothing ever
closes it, so "open" (1,463 of 1,802 rows on 2 Dec) is not a count of live defects. A row is LIVE while the page still shows
its rule. A row is STALE, and is closed, when a gate report taken now covers its store and the store's fails and warns no
longer contain any of the row's rule ids (D05, S20 ...). A store that is not in the report (private, deleted) keeps its row
open and is counted apart. Only the status field of a closed row changes (the old text is kept in the reason); every other
byte of the file stays as written. The rewrite runs under an exclusive open (no other process can append meanwhile).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

DEFECTS = Path("C:/q/page-qa/DEFECTS.csv")
RULE = re.compile(r"\b[DS]\d{2}\b")
STATUS = 6   # store_id, ean, batch, rule_broken, what_is_wrong, severity, status[, product_key]


def current_rules(report_paths: list[Path]) -> tuple[dict[int, set[str]], str]:
    """{store_id: rule ids shown now (fails + warns)} from gate reports, and the newest report stamp.

    Where reports overlap, a store takes the rules of the NEWEST report that holds it (the report's started_utc), never the
    command-line order; reports with the same stamp are merged by union (the safe side: more rules, fewer closes). A report
    without a stamp counts as the oldest."""
    best: dict[int, tuple[str, set[str]]] = {}
    stamp = ""
    for path in report_paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        st = str(data.get("started_utc") or "")
        stamp = max(stamp, st)
        for p in data["products"]:
            sid, rules = int(p["id"]), {x["check"] for x in (p.get("fails") or []) + (p.get("warns") or [])}
            have = best.get(sid)
            if have is None or st > have[0]:
                best[sid] = (st, rules)
            elif st == have[0]:
                best[sid] = (st, have[1] | rules)
    return {sid: r for sid, (_, r) in best.items()}, stamp


def field_span(body: str, index: int) -> tuple[int, int] | None:
    """Character span of the raw `index`-th CSV field of one line (quotes honoured), or None when the line has fewer fields."""
    start, i, field, in_q = 0, 0, 0, False
    while i < len(body):
        ch = body[i]
        if in_q:
            if ch == '"':
                if body[i + 1:i + 2] == '"':
                    i += 1
                else:
                    in_q = False
        elif ch == '"':
            in_q = True
        elif ch == ",":
            if field == index:
                return start, i
            field, start = field + 1, i + 1
        i += 1
    return (start, len(body)) if field == index else None


def quote(value: str) -> str:
    return '"' + value.replace('"', '""') + '"' if any(c in value for c in (",", '"', "\r", "\n")) else value


def utc_today() -> str:
    """The date written into a closed row; one place, so a test can freeze it."""
    return time.strftime("%Y-%m-%d", time.gmtime())


def reconcile(text: str, now: dict[int, set[str]], today: str, stamp: str, max_bytes: int | None = None) -> tuple[str, dict[str, int]]:
    """The log text with its stale open rows closed, and the counts. Lines that do not parse as one row are left alone.
    Only the status field of a closed row is rewritten (its raw span); every other byte of the line stays as written.
    With max_bytes, rows that start at or after that byte offset of the file (appended after the re-gate began) are never closed."""
    out: list[str] = []
    n = {"rows": 0, "open_before": 0, "closed": 0, "live": 0, "store_not_in_report": 0, "no_rule": 0, "unparsed": 0, "newer_than_report": 0}
    offset = 0
    for i, line in enumerate(text.splitlines(keepends=True)):
        at, offset = offset, offset + len(line.encode("utf-8"))
        if i == 0:
            out.append(line)
            continue
        body = line.rstrip("\r\n")
        try:
            row = next(csv.reader(io.StringIO(body)))
        except (csv.Error, StopIteration):
            n["unparsed"] += 1
            out.append(line)
            continue
        if len(row) <= STATUS:
            n["unparsed"] += 1
            out.append(line)
            continue
        n["rows"] += 1
        if not row[STATUS].startswith("open"):
            out.append(line)
            continue
        n["open_before"] += 1
        if max_bytes is not None and at >= max_bytes:
            n["newer_than_report"] += 1
            out.append(line)
            continue
        sid = int(row[0]) if row[0].isdigit() else None
        rules = set(RULE.findall(row[3]))
        if sid is None or sid not in now:
            n["store_not_in_report"] += 1
            out.append(line)
        elif not rules:
            n["no_rule"] += 1
            out.append(line)
        elif rules & now[sid]:
            n["live"] += 1
            out.append(line)
        else:
            span = field_span(body, STATUS)
            reason = f"closed {today} (was: {row[STATUS]}; not in the {stamp or 'latest'} re-gate)"
            if span is None:
                n["unparsed"] += 1
                out.append(line)
                continue
            out.append(body[:span[0]] + quote(reason) + body[span[1]:] + line[len(body):])
            n["closed"] += 1
    n["open_after"] = n["open_before"] - n["closed"]
    return "".join(out), n


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--report", type=Path, action="append", required=True, help="gate report (--out of page_gate.py); repeatable")
    ap.add_argument("--defects", type=Path, default=DEFECTS)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--log-size-at-report", type=int, default=None,
                    help="size in bytes of DEFECTS.csv when the re-gate started; rows after it are never closed (required with --apply)")
    a = ap.parse_args()
    if a.apply and a.log_size_at_report is None:
        print(json.dumps({"s19": "REFUSED", "why": "--apply needs --log-size-at-report (the log size when the re-gate started)"}))
        return 1
    now, stamp = current_rules(a.report)
    today = utc_today()
    if not a.apply:
        _, counts = reconcile(a.defects.read_text(encoding="utf-8"), now, today, stamp, a.log_size_at_report)
        print(json.dumps({"s19": "DRY_RUN", "stores_in_report": len(now), **counts}))
        return 0
    import migrate_csv_headers as m  # noqa: PLC0415 - Windows only: the exclusive open

    try:
        with m.exclusive(a.defects) as fh:
            data = fh.read()
            new, counts = reconcile(data.decode("utf-8"), now, today, stamp, a.log_size_at_report)
            if counts["closed"]:
                backup = a.defects.with_name(f"{a.defects.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}-pre-s19")
                backup.write_bytes(data)
                fh.seek(0)
                fh.write(new.encode("utf-8"))
                fh.truncate()
                fh.flush()
                os.fsync(fh.fileno())   # the backup written above keeps the original bytes if the process dies mid-write
    except PermissionError:
        print(json.dumps({"s19": "REFUSED", "why": "DEFECTS.csv is open in another process; retry when it is idle"}))
        return 1
    print(json.dumps({"s19": "OK", "stores_in_report": len(now), **counts}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
