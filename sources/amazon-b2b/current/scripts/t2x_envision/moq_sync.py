#!/usr/bin/env python3
"""Sync the Envision-connect.com tab of Product Metadata to Woo: MOQ for display and enforcement, enquiry-only for everything else.

The tab is written by scripts/dhl_sheet/MOQ.gs (the MOQ itself comes from moq_for_route's formula there). This script never computes an
MOQ. It joins tab to store by SKU, because the tab's ID column holds another store's IDs, and writes only:
  ff_moq, ff_moq_status        what the theme shows
  _wcmmq_enable, _wcmmq_min_qty  what wc-min-max-quantities enforces server-side at add-to-cart and in the cart
  envision_enquiry_only        read by envision-cart-price-guard.php: no MOQ, so not purchasable
  weight, dimensions           Woo's own fields, on an OK row with a full package size: envision-shipping.php sends them to DHL
A product with no row is left alone and listed in the plan. Price and stock are never sent, and a guard asserts it before every request.

  python moq_sync.py                     dry run: writes the plan JSON, prints one receipt line, no store writes
  python moq_sync.py --execute --limit 10 --plan <path> --stamp <backup>                 canary, read back, purge
  python moq_sync.py --execute --plan <path> --stamp <backup> --canary <canary receipt>  all batches, each read back, purge
A write needs a verified backup (live_ops.backup_verified). A full write also needs today's clean canary receipt of exactly 10 rows.
--record-status, in any mode, also replaces app.envision_catalogue_status (envision_status_db.py) with every product's MOQ status
from the same tab read and product fetch, for the ITScope planner; moq_daily.py passes it once per executed cycle.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[2]
BATCH_CAP = 100
CANARY_SIZE = 10
TAB = "Envision-connect.com"
MOQ_GS = ROOT / "scripts" / "dhl_sheet" / "MOQ.gs"
META_KEYS = ("ff_moq", "ff_moq_status", "_wcmmq_enable", "_wcmmq_min_qty", "envision_enquiry_only")
SIZE_HEADERS = {"length": "package: length (cm)", "width": "package: width (cm)", "height": "package: height (cm)", "weight_g": "package: weight (g)"}
FORBIDDEN_FIELDS = {"price", "regular_price", "sale_price", "stock_quantity", "stock_status", "status", "manage_stock"}
STATUS_CLASSES = (
    ("OK", "ok"), ("Needs supplier price", "needs_supplier_price"), ("Needs package size", "needs_size"), ("Needs selling price", "needs_selling_price"),
    ("Not viable", "not_viable"), ("DHL:", "dhl_error"),
)


# A Set Prices row whose ONLY open point is unpriced import duty (MOQ.gs found the MOQ; DHL had no HS code to price duty).
# Founder 2026-11-09: Set Prices prices must meet the MOQ, so this MOQ is enforced; every other PROVISIONAL row stays unenforced.
SET_PRICES_DUTY_ONLY = re.compile(r"^PROVISIONAL - \w+ to \w+ target [A-Z]{3} [\d.]+ - cost: Set Prices \(FMS (EU|UK) supplier\)"
                                  r" - provisional: duty not included \(add HS Code\)$")


def status_class(text: str) -> str:
    for prefix, name in STATUS_CLASSES:
        if text.startswith(prefix):
            return name
    if SET_PRICES_DUTY_ONLY.match(text.strip()):
        return "provisional_duty"
    return "unknown"


def whole_moq(raw: str) -> int | None:
    """A positive whole number, as the tab writes it, or None. Never rounds a figure into an MOQ."""
    text = str(raw).strip().replace(",", "")
    if not re.fullmatch(r"\d+(\.0+)?", text):
        return None
    value = int(float(text))
    return value if value >= 1 else None


def desired_meta(moq_raw: str, status_text: str) -> dict[str, str]:
    """What the store must hold for one tab row. Only an OK row with a whole MOQ can be bought."""
    kind = status_class(status_text)
    moq = whole_moq(moq_raw)
    if kind in ("ok", "provisional_duty") and moq:
        return {"ff_moq": str(moq), "ff_moq_status": kind, "_wcmmq_enable": "yes", "_wcmmq_min_qty": str(moq), "envision_enquiry_only": ""}
    return {"ff_moq": "", "ff_moq_status": kind, "_wcmmq_enable": "", "_wcmmq_min_qty": "", "envision_enquiry_only": "yes"}


SET_PRICES_KIND = "ok"   # a Set Prices row: MOQ proven with real DHL quotes. Founder 2026-11-14: "Mark duty as zero. But don't mark
#                          VAT as zero" - duty is priced at zero, so it is no longer an open point (was "provisional_duty")
# The status the Set Prices check gives a Set Prices product instead of the MOQ tab's (status_class -> SET_PRICES_KIND). The cost
# comes from the ITScope API best-source offer (set_prices_sources / supplier_api_offers), not FMS (founder 2026-11-14: label fixed).
SET_PRICES_STATUS_TEXT = ("OK - target GBP 250 - cost: ITScope API (best source offer) - duty: zero (founder 2026-11-14), "
                          "import VAT included")


def set_prices_meta(moq: int) -> dict[str, str]:
    """What the store must hold for a product Set Prices priced: its own proven MOQ, purchasable at that MOQ."""
    return {"ff_moq": str(moq), "ff_moq_status": SET_PRICES_KIND, "_wcmmq_enable": "yes", "_wcmmq_min_qty": str(moq),
            "envision_enquiry_only": ""}


def set_prices_moqs(receipts: list[tuple[str, dict[str, Any]]] | None = None) -> dict[int, int]:
    """{store id: MOQ} for every product whose latest Set Prices write priced it. The MOQ is Set Prices' own: the smallest
    quantity proven, with real DHL quotes, to reach the GBP 250 net margin (founder 2026-11-13: it wins over MOQ.gs's).
    A later check reprice that carries no MOQ keeps the last proven one; a later hold drops the product."""
    import set_prices_check as spc  # noqa: PLC0415 - imported lazily: it imports this module

    receipts = spc.load_receipts() if receipts is None else receipts
    active, _problems = spc.active_rows(receipts, spc.read_json)
    proven: dict[int, int] = {}
    for stamp, receipt in sorted(receipts, key=lambda pair: pair[0]):
        rows, _why = spc.receipt_rows(receipt, stamp, spc.read_json)
        for row in rows:
            if row.get("verdict") == "price" and row.get("moq") and row.get("store_id"):
                proven[int(row["store_id"])] = int(row["moq"])
    return {int(r["store_id"]): proven[int(r["store_id"])] for r in active if r.get("store_id") and int(r["store_id"]) in proven}


def norm_sku(sku: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(sku or "").lower())


def moq_tab_rows(values: list[list[Any]]) -> dict[str, dict[str, str]]:
    """Normalised SKU -> row. A SKU that appears twice with different answers is dropped and reported by plan()."""
    head = [str(h).strip() for h in values[0]]
    want = {"sku": "SKU", "moq": "Minimum Order Quantity", "status": "MOQ Status"}
    ix = {k: head.index(v) for k, v in want.items()}
    lowered = [h.lower() for h in head]
    ix |= {k: lowered.index(v) for k, v in SIZE_HEADERS.items() if v in lowered}
    out: dict[str, dict[str, Any]] = {}
    for row in values[1:]:
        cell = lambda k: str(row[ix[k]]).strip() if k in ix and ix[k] < len(row) else ""  # noqa: B023, E731
        key = norm_sku(cell("sku"))
        if not key:
            continue
        item: dict[str, Any] = {"moq": cell("moq"), "status": cell("status"), "size": {k: cell(k) for k in SIZE_HEADERS}}
        if key not in out:
            out[key] = item
        elif (out[key]["moq"], out[key]["status"]) != (item["moq"], item["status"]):
            out[key] = {"moq": "", "status": "CONFLICT", "size": {}}
        elif out[key]["size"] != item["size"]:
            out[key]["size"] = {}
    return out


def size_number(raw: Any) -> float:
    """A positive number from a tab cell or a store field, else 0."""
    try:
        value = float(str(raw).strip().replace(",", ""))
    except ValueError:
        return 0.0
    return value if 0 < value < float("inf") else 0.0


def size_text(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def desired_size(size: dict[str, str]) -> dict[str, Any] | None:
    """Woo's weight (kg) and dimensions (cm) from the tab's package columns. None unless all four are positive: a guessed size would be a wrong DHL price."""
    numbers = {k: size_number(size.get(k, "")) for k in SIZE_HEADERS}
    if not all(numbers.values()):
        return None
    return {"weight": size_text(numbers["weight_g"] / 1000), "dimensions": {k: size_text(numbers[k]) for k in ("length", "width", "height")}}


def size_matches(product: dict[str, Any], want: dict[str, Any]) -> bool:
    held = product.get("dimensions") or {}
    pairs = [(product.get("weight"), want["weight"])] + [(held.get(k), want["dimensions"][k]) for k in ("length", "width", "height")]
    return all(abs(size_number(have) - float(target)) < 0.0005 for have, target in pairs)


def moq_current_meta(product: dict[str, Any]) -> dict[str, str]:
    found = {m.get("key"): str(m.get("value") or "") for m in product.get("meta_data", []) if m.get("key") in META_KEYS}
    return {k: found.get(k, "") for k in META_KEYS}


def plan(values: list[list[Any]], products: Iterable[dict[str, Any]], sp_moqs: dict[int, int] | None = None) -> dict[str, Any]:
    """Store MOQ meta from the MOQ tab, except for products Set Prices priced (sp_moqs): those take Set Prices' proven MOQ."""
    tab = moq_tab_rows(values)
    updates: list[dict[str, Any]] = []
    counts = {"matched": 0, "unchanged": 0, "no_row": 0, "conflict": 0}
    by_status: dict[str, int] = {}
    size_writes = 0
    matched: set[str] = set()
    sp_moqs = sp_moqs or {}
    for product in products:
        key = norm_sku(product.get("sku"))
        if int(product["id"]) in sp_moqs:
            counts["set_prices"] = counts.get("set_prices", 0) + 1
            matched.add(key)
            want = set_prices_meta(sp_moqs[int(product["id"])])
            have = moq_current_meta(product)
            update = {"id": int(product["id"]), "meta_data": [{"key": k, "value": v} for k, v in want.items() if have.get(k) != v]}
            row = tab.get(key)   # the tab still owns package size: it feeds the real DHL quotes (Codex PR 249 R1 P2)
            if row and row["status"] != "CONFLICT" and status_class(str(row["status"])) == "ok":
                size = desired_size(row["size"])
                if size and not size_matches(product, size):
                    update |= size
                    size_writes += 1
            if update["meta_data"] or "weight" in update:
                updates.append(update)
            else:
                counts["unchanged"] += 1
            continue
        row = tab.get(key)
        if not row:
            counts["no_row"] += 1
            continue
        matched.add(key)
        if row["status"] == "CONFLICT":
            counts["conflict"] += 1
            continue
        counts["matched"] += 1
        if not str(row["status"]).strip():
            # moq_feed.py added or filled this row and MOQ.gs has not priced it yet: no answer means no change.
            counts["awaiting_moq"] = counts.get("awaiting_moq", 0) + 1
            continue
        want = desired_meta(row["moq"], row["status"])
        by_status[want["ff_moq_status"]] = by_status.get(want["ff_moq_status"], 0) + 1
        have = moq_current_meta(product)
        update: dict[str, Any] = {"id": int(product["id"]), "meta_data": [{"key": k, "value": v} for k, v in want.items() if have.get(k) != v]}
        size = desired_size(row["size"]) if want["ff_moq_status"] == "ok" else None
        if size and not size_matches(product, size):
            update |= size
            size_writes += 1
        if not update["meta_data"] and "weight" not in update:
            counts["unchanged"] += 1
            continue
        updates.append(update)
    updates.sort(key=lambda u: u["id"])
    return {"counts": counts, "by_status": by_status, "size_writes": size_writes, "moq_tab_rows": len(tab), "tab_rows_not_in_store": len(tab) - len(matched), "updates": updates}


def moq_plan_hash(report: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(report["updates"], sort_keys=True).encode("utf-8")).hexdigest()


def assert_meta_only(payload: dict[str, Any]) -> None:
    for item in payload.get("update", []):
        extra = set(item) - {"id", "meta_data", "weight", "dimensions"}
        if extra or FORBIDDEN_FIELDS & set(item):
            raise SystemExit(f"refused: a batch item holds {sorted(extra)}; this sync sends meta only, plus package size")
        if "dimensions" in item and set(item["dimensions"]) != {"length", "width", "height"}:
            raise SystemExit("refused: dimensions must be length, width and height")
        for meta in item["meta_data"]:
            if meta["key"] not in META_KEYS:
                raise SystemExit(f"refused: meta key {meta['key']} is outside this sync")


def canary_problems(receipt: dict[str, Any], today: str) -> list[str]:
    """Why this canary receipt cannot open a full write. Empty means it can."""
    problems = []
    if receipt.get("step") != "moq_sync" or receipt.get("mode") != "execute":
        problems.append("not a moq_sync write receipt")
    if str(receipt.get("date")) != today:
        problems.append("not from today")
    if receipt.get("written") != CANARY_SIZE:
        problems.append(f"did not write exactly {CANARY_SIZE} rows")
    if receipt.get("read_back_failures") != []:
        problems.append("read-back failed or is missing")
    return problems


def env_local_value(key: str, root: Path = ROOT) -> str:
    """One key from <root>/.env.local, without loading the rest; '' when the file or the key is absent."""
    path = root / ".env.local"
    if not path.is_file():
        return ""
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        name, sep, value = line.partition("=")
        if sep and not line.lstrip().startswith("#") and name.strip() == key:
            return value.strip().strip('"').strip("'")
    return ""


def moq_load_env() -> None:
    path = ROOT / ".env.local"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def woo() -> tuple[Any, str]:
    import requests  # noqa: PLC0415

    session = requests.Session()
    session.auth = (os.environ["WOO_EU_CONSUMER_KEY"], os.environ["WOO_EU_CONSUMER_SECRET"])
    session.mount("https://", rate_limit_adapter())
    session.mount("http://", rate_limit_adapter())
    return session, os.environ["WOO_EU_BASE_URL"].rstrip("/") + "/wp-json/wc/v3"


# 9 Dec 2026 (429 fix b): the store's Exsel Shield answers HTTP 429 with Retry-After 600 while it bans the shared proxy IP. A 429 is refused before
# the store does any work, so one retry after the stated wait is safe for every method. Fail-closed limits: ONLY 429 is ever retried (not 413/503);
# the wait is capped; the process spends at most RATE_LIMIT_BUDGET_S waiting in total; no wait that would end after :58 (the :59 Keepa-lease
# watchdog kills the run); and when a retry is refused or a second 429 arrives the 429 response itself comes back, so raise_for_status()
# fails and the caller stays fail-closed (no write is claimed).
RETRY_AFTER_CAP_S = 610.0
RATE_LIMIT_RETRIES = 1
RATE_LIMIT_BUDGET_S = 700.0
LEASE_DEADLINE_MIN = 58
_WAITED = [0.0]


def seconds_to_lease_deadline(now: Any = None) -> float:
    from datetime import datetime, timezone  # noqa: PLC0415

    t = now or datetime.now(timezone.utc)
    return LEASE_DEADLINE_MIN * 60 - (t.minute * 60 + t.second)   # negative from :58 on


def rate_limit_adapter() -> Any:
    from requests.adapters import HTTPAdapter  # noqa: PLC0415
    from urllib3.exceptions import MaxRetryError, ResponseError  # noqa: PLC0415
    from urllib3.util.retry import Retry  # noqa: PLC0415

    class CappedRetry(Retry):
        RETRY_AFTER_STATUS_CODES = frozenset({429})

        def get_retry_after(self, response: Any) -> float | None:
            wait = super().get_retry_after(response)
            return None if wait is None else min(wait, RETRY_AFTER_CAP_S)

        def increment(self, method=None, url=None, response=None, error=None, _pool=None, _stacktrace=None):  # noqa: ANN001
            if response is not None and response.status == 429:
                wait = self.get_retry_after(response)
                wait = RETRY_AFTER_CAP_S if wait is None else wait
                if wait > seconds_to_lease_deadline() or _WAITED[0] + wait > RATE_LIMIT_BUDGET_S:
                    raise MaxRetryError(_pool, url, ResponseError("429: wait refused (lease deadline or wait budget)"))
                _WAITED[0] += wait
            return super().increment(method, url, response, error, _pool, _stacktrace)

        def sleep(self, response: Any = None) -> None:
            # re-checked immediately before sleeping: draining the response can take time after increment() accepted the wait
            if response is not None and response.status == 429:
                wait = self.get_retry_after(response)
                if wait is not None and wait > seconds_to_lease_deadline():
                    raise MaxRetryError(None, getattr(response, "url", None), ResponseError("429: wait refused at sleep (lease deadline)"))
            super().sleep(response)

    return HTTPAdapter(max_retries=CappedRetry(total=RATE_LIMIT_RETRIES, connect=0, read=0, other=0, status=RATE_LIMIT_RETRIES, status_forcelist=[429],
                                               allowed_methods=None, respect_retry_after_header=True, backoff_factor=0, raise_on_status=False))


def moq_fetch_products(session: Any, api: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    page = 1
    while True:
        resp = session.get(f"{api}/products", params={"per_page": BATCH_CAP, "page": page, "status": "publish", "_fields": "id,sku,meta_data,weight,dimensions,global_unique_id"}, timeout=120)
        resp.raise_for_status()
        rows = resp.json()
        out += rows
        if len(rows) < BATCH_CAP:
            return out
        page += 1


def moq_read_tab() -> list[list[Any]]:
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    import google_sheets_io as sheets  # noqa: PLC0415

    sheet_id = re.search(r"META_ID:\s*'([^']+)'", MOQ_GS.read_text(encoding="utf-8")).group(1)
    service, _sid, errors = sheets.build_sheets_service("input", sheet_id)
    if not service:
        raise SystemExit("no sheets access: " + "; ".join(str(e) for e in errors)[:200])
    return service.spreadsheets().values().get(spreadsheetId=sheet_id, range=f"'{TAB}'!A1:ZZ").execute().get("values", [])


def read_back_failures(chunk: list[dict[str, Any]], products: list[dict[str, Any]]) -> list[int]:
    """Ids of written items whose store row does not hold what was sent. A row missing from the read-back fails."""
    got = {int(p["id"]): p for p in products}
    bad: list[int] = []
    for update in chunk:
        product = got.get(update["id"])
        if product is None:
            bad.append(update["id"])
            continue
        have = moq_current_meta(product)
        wrong_meta = any(have.get(m["key"]) != str(m["value"]) for m in update["meta_data"])
        wrong_size = "weight" in update and not size_matches(product, update)
        if wrong_meta or wrong_size:
            bad.append(update["id"])
    return bad


def moq_write_batches(session: Any, api: str, updates: list[dict[str, Any]], receipt: dict[str, Any]) -> list[int]:
    bad: list[int] = []
    for start in range(0, len(updates), BATCH_CAP):
        chunk = updates[start:start + BATCH_CAP]
        payload = {"update": chunk}
        assert_meta_only(payload)
        resp = session.post(f"{api}/products/batch", json=payload, timeout=180)
        resp.raise_for_status()
        ids = [u["id"] for u in chunk]
        back = session.get(f"{api}/products", params={"include": ",".join(map(str, ids)), "per_page": BATCH_CAP, "_fields": "id,sku,meta_data,weight,dimensions"}, timeout=120)
        back.raise_for_status()
        bad += read_back_failures(chunk, back.json())
        receipt["written"] = receipt.get("written", 0) + len(chunk)
        receipt["read_back_failures"] = bad
        time.sleep(1)
    return bad


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--plan", help="the dry-run plan to execute; must still equal a fresh plan")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--stamp", help="the verified live backup this write relies on")
    parser.add_argument("--canary", help="today's clean canary receipt; a full write needs it")
    parser.add_argument("--record-status", action="store_true",
                        help="also write every product's MOQ status to app.envision_catalogue_status (envision_status_db.py)")
    parser.add_argument("--out", default=str(ROOT / "reports" / "t2x_envision" / "moq"))
    args = parser.parse_args()
    moq_load_env()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session, api = woo()
    values, products = moq_read_tab(), moq_fetch_products(session, api)
    report = plan(values, products, set_prices_moqs())
    digest = moq_plan_hash(report)
    path = out / f"moq_plan_{stamp}.json"
    path.write_text(json.dumps({"hash": digest, **report}, indent=0), encoding="utf-8")
    receipt: dict[str, Any] = {"step": "moq_sync", "mode": "execute" if args.execute else "dry_run", "plan": str(path), "hash": digest, "deltas": len(report["updates"]), **report["counts"], "by_status": report["by_status"]}
    if args.record_status:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import envision_status_db

        synced =datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        upi, upi_receipt = envision_status_db.listing_upi(products)   # UPI M11: off unless ENVISION_UPI_IDENTITY=1
        receipt["status_table"] = envision_status_db.record(envision_status_db.status_rows(values, products, synced, str(path), upi))
        if upi_receipt:
            receipt["status_table"]["upi"] = upi_receipt
    code = 0
    if args.execute:
        if not args.plan or json.loads(Path(args.plan).read_text(encoding="utf-8"))["hash"] != digest:
            print(json.dumps({**receipt, "refused": "the plan named by --plan is not the current plan"}))
            return 2
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if args.limit != CANARY_SIZE:
            problems = canary_problems(json.loads(Path(args.canary).read_text(encoding="utf-8")) if args.canary and Path(args.canary).exists() else {}, today)
            if problems:
                print(json.dumps({**receipt, "refused": problems}))
                return 2
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import live_ops  # noqa: PLC0415

        client = live_ops.live_theme_sync.client()
        try:
            if not live_ops.backup_verified(client, args.stamp):
                print(json.dumps({**receipt, "refused": ["no verified backup under --stamp"]}))
                return 2
            todo = report["updates"][: args.limit] if args.limit else report["updates"]
            bad = moq_write_batches(session, api, todo, receipt)
            receipt.update(date=today, written=len(todo) if not bad else receipt.get("written", 0), read_back_failures=bad, purge=live_ops.purge(client)["verdict"])
        finally:
            client.close()
        (out / f"moq_receipt_{stamp}.json").write_text(json.dumps(receipt, indent=1), encoding="utf-8")
        code = 1 if bad or receipt["purge"] != "PASS" else 0
    print(json.dumps(receipt))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
