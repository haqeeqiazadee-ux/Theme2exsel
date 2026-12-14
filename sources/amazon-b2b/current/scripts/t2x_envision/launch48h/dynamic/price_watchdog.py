"""R44 price watchdog (Lane 0, hourly). The live store page is the one source of truth; this compares everything that carries a price with it:

  1. the ad text the Ads script serves (R45, 3 Dec 2026, "no prices in search ads": every headline and description of every advertised row
     must carry NO price, so an ad can never disagree with the website; the page itself must also be readable),
  2. the Merchant feed endpoint (theme2exsel builds it: `?set=canary` and the full feed), when `price_watchdog.feed_url` is set,
  3. Merchant Center's own diagnostics, when PPC has dropped the latest export at `price_watchdog.merchant_diagnostics`.

Any difference holds that product (price_hold.json: the engine stops advertising it and the Ads script pauses its group) and is reported by
store id and reason code. A source that cannot be read is reported as unreadable, never as 'matches'. One receipt line is printed and written
to price_watchdog_last.json (the engine reads its age: once armed it advertises nothing while the watchdog has not run in 3 hours).

Run (hourly, after the ads engine and Set Prices; through the same UK route as the engine):
    python C:/q/envision-hourly-stock/via_uk.py C:/q/envision-48h-launch/dynamic/price_watchdog.py
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import live_price  # noqa: E402
import price_gate  # noqa: E402

DIAG_MAX_AGE_H = 26.0
PRICE_ISSUE = re.compile(r"price|mismatch|value", re.I)


def _money(text: object) -> Decimal | None:
    m = re.search(r"[\d,]+\.\d{1,2}|\d+", str(text or ""))
    try:
        return Decimal(m.group(0).replace(",", "")) if m else None
    except InvalidOperation:
        return None


def advertised_rows(control: list[dict]) -> list[dict]:
    """The control rows the Ads script will serve: include TRUE, with the first description (the one carrying the price)."""
    out = []
    for r in control:
        sid = str(r.get("store_id") or "").strip()
        if sid.isdigit() and str(r.get("include")).upper() == "TRUE":
            out.append({"store_id": sid, "url": price_gate.page_url(str(r.get("final_url") or "")),
                        "ad_text": str(r.get("headlines") or "") + "||" + str(r.get("descriptions") or "")})
    return out


def check_ads(rows: list[dict], fetch: Callable[[str], str]) -> tuple[dict[str, str], dict[str, live_price.PageFigures], int]:
    """(diffs store_id -> reason code, live figures per id, pages unreadable). An advertised row whose page cannot be read is a diff, and so is
    one whose ad text carries a price (R45: ad copy is price-free, the page and the feed are the only places a price appears)."""
    diffs: dict[str, str] = {}
    live: dict[str, live_price.PageFigures] = {}
    for r in rows:
        figs, why = live_price.read_live(r["url"], fetch)
        if figs is None:
            diffs[r["store_id"]] = "page unreadable: the landing page cannot be confirmed"
        elif live_price.carries_price(r["ad_text"]):
            diffs[r["store_id"]] = "ad text carries a price (R45: search ads carry no price)"
            live[r["store_id"]] = figs
        else:
            live[r["store_id"]] = figs
    return diffs, live, sum("unreadable" in v for v in diffs.values())


def parse_feed(text: str) -> dict[str, Decimal] | None:
    """Feed rows (CSV or TSV with 'id' and 'price' columns, price like '855.56 GBP') -> {id: price}. None when it is not such a feed."""
    sample = text[:4096]
    delim = "\t" if sample.count("\t") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), delimiter=delim)
    if not reader.fieldnames or "id" not in [f.strip().lower() for f in reader.fieldnames]:
        return None
    out: dict[str, Decimal] = {}
    for row in reader:
        row = {k.strip().lower(): v for k, v in row.items() if k}
        raw = str(row.get("price") or "").strip()
        if not row.get("id") or not raw:
            continue
        m = re.fullmatch(r"([\d,]+(?:\.\d+)?)\s*GBP", raw, re.I)
        if not m:   # a missing, mixed or unsupported currency makes the whole feed unusable: it is compared to a GBP page price
            return None
        key, price = live_price.norm(row["id"]), Decimal(m.group(1).replace(",", ""))
        if key in out and out[key] != price:   # two different prices for one item id: the feed is ambiguous, whichever row wins
            return None
        out[key] = price
    return out or None


def item_id_of(store_id: str, figs: live_price.PageFigures) -> str:
    """The item-id key (UPI contract section 6: the live SKU, else the store id), normalised: the page's JSON-LD sku is the part number, the
    store may hold the same SKU without punctuation."""
    return live_price.norm(figs.sku) or live_price.norm(store_id)


def check_feed(rows: list[dict], live: dict[str, live_price.PageFigures], feed_url: str, fetch: Callable[[str], str]) -> tuple[dict[str, str], str]:
    """Compare the feed endpoint (full, and its canary set) with the page's lot price incl. VAT. (diffs, source state)."""
    if not feed_url:
        return {}, "not_configured"
    diffs: dict[str, str] = {}
    for label, url in (("full", feed_url), ("canary", feed_url + ("&" if "?" in feed_url else "?") + "set=canary")):
        try:
            feed = parse_feed(fetch(url))
        except Exception:  # noqa: BLE001 - type only
            return diffs, "unreadable"
        if feed is None:
            return diffs, "unreadable"
        for r in rows:
            figs = live.get(r["store_id"])
            if not figs:
                continue
            got = feed.get(item_id_of(r["store_id"], figs))
            if got is None:
                if label == "full":
                    diffs[r["store_id"]] = "advertised item is not in the feed"
            elif got != figs.lot_inc:
                diffs[r["store_id"]] = f"feed ({label}) price differs from the live page"
    return diffs, "ok"


def check_merchant(path: Path | None, now: datetime) -> tuple[dict[str, str], str]:
    """PPC's latest Merchant diagnostics export: JSON {"exported_utc", "items": [{"id", "issue"}]} or CSV with id and issue columns and at least
    one row. Price issues hold the item. Anything malformed, empty-looking, missing or stale is unreadable/stale (held), never clean."""
    if not path:
        return {}, "not_configured"
    if not Path(path).is_file():
        return {}, "unreadable"   # a path was configured but nothing is there: the check cannot run, which is not a clean result
    p = Path(path)
    age_h = (now.timestamp() - p.stat().st_mtime) / 3600
    if age_h > DIAG_MAX_AGE_H or age_h < 0:   # older than a day, or dated in the future (a wrong clock is not a fresh export; no skew tolerance: it fails closed)
        return {}, "stale"
    try:
        text = p.read_text(encoding="utf-8-sig")
        if text.lstrip().startswith("{"):
            # contract: {"exported_utc": <ISO time, within 26 h>, "items": [{"id": ..., "issue": ...}, ...]}; no issues = "items": []
            doc = json.loads(text)
            exported = datetime.fromisoformat(str(doc["exported_utc"]).replace("Z", "+00:00"))
            if exported.tzinfo is None:
                return {}, "unreadable"
            if not 0 <= (now - exported).total_seconds() / 3600 <= DIAG_MAX_AGE_H:
                return {}, "stale"
            recs = doc["items"]
            if not isinstance(recs, list):
                return {}, "unreadable"
        elif text.lstrip().startswith("["):
            return {}, "unreadable"   # a bare list carries no export time and cannot be told from a truncated file
        else:
            reader = csv.DictReader(io.StringIO(text))
            if not reader.fieldnames or not {"id", "issue"} <= {f.strip().lower() for f in reader.fieldnames}:
                return {}, "unreadable"
            recs = [{k.strip().lower(): v for k, v in r.items() if k} for r in reader]
            if not recs:   # header only: an export with issues has rows; "no issues" is the JSON form with items []
                return {}, "unreadable"
        diffs = {}
        for rec in recs:
            rid = rec.get("id") if isinstance(rec, dict) and rec.get("id") is not None else (rec.get("store_id") if isinstance(rec, dict) else None)
            if (not isinstance(rec, dict) or not isinstance(rec.get("issue"), str) or not rec["issue"].strip()
                    or not isinstance(rid, str) or not live_price.norm(rid)):   # both must be real, non-blank strings (an int id is not an identifier here)
                return {}, "unreadable"
            ident, issue = live_price.norm(rid), rec["issue"]
            if PRICE_ISSUE.search(issue):
                diffs[ident] = "Merchant Center reports a price issue"
        return diffs, "ok"
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return {}, "unreadable"


def run(control: list[dict], fetch: Callable[[str], str], cfg: dict, now: datetime, merchant_path: Path | None = None,
        candidates: list[dict] | None = None) -> dict:
    """The whole check; pure apart from `fetch`. Returns the receipt (diffs hold the store ids to stop)."""
    rows = advertised_rows(control)
    seen = {price_gate.fingerprint(r["store_id"], r["url"], r["ad_text"]) for r in rows}
    for c in candidates or []:   # a candidate is a distinct snapshot even when the control sheet holds the same id with other text: both are validated
        fp = price_gate.fingerprint(c["store_id"], c["url"], c["ad_text"])
        if fp not in seen:
            seen.add(fp)
            rows.append({"store_id": c["store_id"], "url": c["url"], "ad_text": c["ad_text"]})
    ad_diffs, live, unreadable = check_ads(rows, fetch)
    wcfg = cfg.get("price_watchdog") or {}
    feed_diffs, feed_state = check_feed(rows, live, str(wcfg.get("feed_url") or ""), fetch)
    # items are keyed by the control row's store id; Merchant exports may use the item id (sku): map both
    merch_diffs, merch_state = check_merchant(merchant_path, now)
    sku_to_id = {item_id_of(sid, f): sid for sid, f in live.items()}
    advertised = {r["store_id"] for r in rows}
    sku_to_id |= {live_price.norm(r["store_id"]): r["store_id"] for r in rows}   # a Merchant export may also use the numeric store id
    merch = {sku_to_id.get(k, k): v for k, v in merch_diffs.items() if sku_to_id.get(k, k) in advertised}
    items: dict[str, str] = {}
    for src in (ad_diffs, feed_diffs, merch):
        for k, v in src.items():
            items[k] = (items.get(k, "") + "; " if k in items else "") + v
    needed = set(wcfg.get("require_sources") or [])   # once configured as required, an unconfigured/not-provided source is not a clean check either
    unread = [n for n, s in (("feed", feed_state), ("merchant", merch_state)) if s in ("unreadable", "stale") or (n in needed and s == "not_configured")]
    if unread:   # a configured source that cannot be read is not a clean check: every advertised item is held until it can be (fail closed)
        for r in rows:
            items.setdefault(r["store_id"], "price check source unreadable: " + ", ".join(unread))
    status = "source_unreadable" if unread else ("diffs" if items else "ok")   # an unreadable source takes precedence: it is the more severe state
    return {"utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": status, "advertised": len(rows), "page_unreadable": unreadable,
            "ad_text_diffs": len(ad_diffs) - unreadable, "feed": {"state": feed_state, "diffs": len(feed_diffs)},
            "merchant": {"state": merch_state, "diffs": len(merch)}, "held": len(items), "unread_sources": unread, "items": items,
            "validated_ids": sorted({r["store_id"] for r in rows}),
            "validated_fp": sorted(price_gate.fingerprint(r["store_id"], r["url"], r["ad_text"]) for r in rows)}


def write_outputs(receipt: dict, folder: Path) -> None:
    hold = {"generated_utc": receipt["utc"], "items": receipt["items"]}
    for name, doc in ((price_gate.HOLD_NAME, hold), (price_gate.WATCHDOG_NAME, {k: v for k, v in receipt.items() if k != "items"})):
        tmp = folder / (name + ".tmp")
        tmp.write_text(json.dumps(doc, indent=1), encoding="utf-8")
        os.replace(tmp, folder / name)   # atomic: the engine never reads a half-written hold list


def read_control(service, sid: str) -> list[dict]:
    """google_control as the Ads script reads it: header row, product rows, '#end' trailer. Rows without a store id are skipped."""
    vals = service.spreadsheets().values().get(spreadsheetId=sid, range="google_control").execute().get("values", [])
    head = vals[0] if vals else []
    if not {"store_id", "include", "final_url", "descriptions", "generation"} <= set(head):
        raise ValueError("google_control has no valid header")
    gen = head.index("generation")
    rows = [dict(zip(head, r)) for r in vals[1:] if r and str(r[0]).isdigit()]
    trailer = [r for r in vals[1:] if r and r[0] == "#end"]
    # the engine closes every complete publish with an '#end' row carrying the generation; every product row carries the same one.
    # An empty, truncated or mid-publish snapshot is not "nothing advertised": the check cannot run
    if len(trailer) != 1 or len(trailer[0]) <= gen or not trailer[0][gen] or any(r.get("generation") != trailer[0][gen] for r in rows):
        raise ValueError("google_control snapshot is incomplete or mixed")
    return rows


def enforce(held: int, armed: bool, republish: Callable[[], bool], halt: Callable[[str], None]) -> str:
    """A detected parity failure must reach the Ads script. Armed: republish the control tabs now; if that fails, write a halting stop to
    control_meta (the script then pauses every group). Unarmed: nothing is published as a go (the engine publishes only a halting heartbeat)."""
    if not held:
        return ""
    if not armed:
        return "unarmed"
    try:
        if republish():
            return "republished"
    except Exception:  # noqa: BLE001 - fall through to the halt
        pass
    try:
        halt("price watchdog: a parity hold could not be published")
        return "halted"
    except Exception:  # noqa: BLE001
        return "halt_failed"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    import ads_engine  # noqa: PLC0415 - heavy imports (moq_sync, sheets) only when really run

    cfg = ads_engine.load_cfg()
    ads_engine.moq_sync.moq_load_env()
    now = datetime.now(timezone.utc)
    sid = cfg.get("spreadsheet_id")
    if not sid:
        print(json.dumps({"utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": "error", "why": "no control sheet configured"}))
        return 2
    try:
        service = ads_engine.sheets()
        control = read_control(service, sid)
    except Exception as exc:  # noqa: BLE001 - type only
        # the receipt file is NOT refreshed: the engine sees the old timestamp age and, once armed, stops advertising
        print(json.dumps({"utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": "error", "why": f"control sheet unreadable ({type(exc).__name__})"}))
        return 2
    merchant = (cfg.get("price_watchdog") or {}).get("merchant_diagnostics")
    receipt = run(control, price_gate.make_fetcher(), cfg, now, Path(merchant) if merchant else None, price_gate.read_candidates(HERE, now))
    armed = price_gate.is_armed(HERE, cfg)
    halt = lambda why: ads_engine.write_control_meta(service, sid, why, "unreadable")  # noqa: E731
    try:
        write_outputs(receipt, HERE)
    except Exception as exc:  # noqa: BLE001 - type only
        # the hold list and heartbeat could not be written: a detected parity failure must still stop the ads at once
        outcome = enforce(1, armed, lambda: False, halt) if (receipt["held"] or receipt["status"] != "ok") else "not_needed"
        print(json.dumps({"utc": receipt["utc"], "status": "error", "why": f"outputs not written ({type(exc).__name__})", "enforced": outcome}))
        return 3
    def republish() -> bool:
        rc = subprocess.call([sys.executable, "-X", "utf8", str(HERE / "ads_engine.py"), "--execute"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return rc == 0

    outcome = enforce(receipt["held"], armed, republish, halt)
    print(json.dumps({k: v for k, v in receipt.items() if k not in ("items", "validated_ids", "validated_fp")} | {"validated_n": len(receipt["validated_ids"]), "held_ids": sorted(receipt["items"])[:40], "enforced": outcome}))
    if outcome == "halt_failed":
        return 3
    return 0 if receipt["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
