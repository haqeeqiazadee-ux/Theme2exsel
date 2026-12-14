"""One-off (founder 2026-11-10): the Set Prices rule for the FMS-backed catalogue products with a known Amazon UK listing.

Rule = scripts/t2x_envision/set_prices.price_product, unchanged: at least 10% below Amazon incl. VAT with our DHL delivery per unit
at the MOQ included, MOQ = proven smallest quantity reaching GBP 250 net margin under the cost rule (EU xthe compulsory real-price factor + 20% import VAT,
UK xthe UK price factor + 20% VAT, the flat-rate VAT share). Amazon = a fresh Keepa live price (keepa_refresh.py, today); several listings -> the lowest.
A product the rule cannot price is held: price removed ("ask for a quote"), as the founder chose ("Strict: enquiry only").

  python price_catalogue.py --self-test
  python price_catalogue.py plan [--limit N]         read-only + DHL quotes through the site engine; catalogue_plan.json
  python price_catalogue.py apply --stamp <backup>    canary 10, then batches; rollback file first; then the MOQ sheet columns
Store writes per product: price (or empty price when held), stock + tracking, tier rules emptied, and for a priced product its MOQ
(ff_moq, _wcmmq_min_qty, _wcmmq_enable, ff_moq_status ok, envision_enquiry_only empty) in the SAME write, so a price is never live
without its MOQ. The 16 Set Prices products, hidden, private and quote-held-without-Amazon products are not in the input.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hide_stock as hs  # noqa: E402

sp, sps, moq_sync = hs.sp, hs.sps, hs.moq_sync
OUT = Path("C:/q/icqa/fms_sync")
THREADS = 3                     # concurrent wp eval-file quote workers on the shared host
MAX_PLAN_AGE_H = 6
MOQ_KEYS = ("ff_moq", "_wcmmq_min_qty", "_wcmmq_enable", "ff_moq_status", "envision_enquiry_only")
ALLOWED = {"id", "regular_price", "sale_price", "manage_stock", "stock_quantity", "meta_data"}


# ------------------------------------------------------------------ pure ----

def amazon_for(asins: list[str], live: dict[str, dict[str, Any]], now: datetime) -> dict[str, Any] | None:
    """The lowest Keepa price among the product's Amazon listings (10% below the cheapest is below every one). Its age is Keepa's
    OWN last update of the product, not our fetch time (Codex R1 P1), so Set Prices' 7-day rule holds an old price; the source is
    not 'keepa_live', which Set Prices would treat as fresh whatever its age. No last-update time = no age = stale."""
    priced = [live[a] for a in asins if a in live and live[a].get("price_inc_vat")]
    if not priced:
        return None
    best = min(priced, key=lambda o: o["price_inc_vat"])
    updated = datetime.fromisoformat(best["keepa_last_update_utc"]) if best.get("keepa_last_update_utc") else None
    return {"price_inc_vat": round(best["price_inc_vat"], 2), "observed_utc": updated.isoformat() if updated else None, "source": "keepa_batch",
            "age_days": sps.age_days(updated, now) if updated else None, "asin": best["asin"], "basis": best.get("basis")}


def offer_blocks(rows: list[dict[str, Any]], fx: dict[str, Any], now: datetime, run: dict[str, Any]) -> list[dict[str, Any]]:
    """Set Prices supplier blocks (sps.supplier_block, ECB FX) for every priced, stocked offer; the location normalised to EU/UK first."""
    out = []
    for r in rows:
        for o in r.get("suppliers") or []:
            if (sps.to_float(o.get("price")) or 0) > 0 and (sps.to_float(o.get("stock")) or 0) > 0:
                block, _problems = sps.supplier_block(dict(o, location=hs.offer_location(o.get("location")), product_id=r.get("product_id")), fx, now, run)
                if block:
                    out.append(block)
    return out


def item_for(product: dict[str, Any], found: dict[str, Any], asins: list[str], live: dict[str, dict[str, Any]],
             fx: dict[str, Any], now: datetime, run: dict[str, Any]) -> dict[str, Any]:
    offers = offer_blocks(found["rows"], fx, now, run)
    amazon = amazon_for(asins, live, now)
    problems = [] if amazon else ["no Amazon price"]
    return {"ean13": hs.store_gtin(product), "sku": product.get("sku"), "store_id": int(product["id"]), "asin": (amazon or {}).get("asin"),
            "supplier": offers[0] if offers else None, "offers": offers, "amazon": amazon, "problems": problems, "join_problems": [],
            "store": {k: product.get(k) for k in ("regular_price", "sale_price", "manage_stock", "stock_quantity", "weight", "dimensions")}}


def moq_meta(moq: int) -> list[dict[str, Any]]:
    return [{"key": "ff_moq", "value": str(moq)}, {"key": "_wcmmq_min_qty", "value": str(moq)}, {"key": "_wcmmq_enable", "value": "yes"},
            {"key": "ff_moq_status", "value": "ok"}, {"key": "envision_enquiry_only", "value": ""}]


def update_for(row: dict[str, Any]) -> dict[str, Any]:
    """price + stock + tier clear + MOQ for a priced row; an empty price (tier clear too) for a held one."""
    up = sp.store_update(row)
    if row["verdict"] == "price":
        up["meta_data"] = up["meta_data"] + moq_meta(int(row["moq"]))
    return up


def assert_allowed(payload: dict[str, Any]) -> None:
    if set(payload) != {"update"}:
        raise SystemExit("refused: only batch updates are sent")
    for item in payload["update"]:
        if set(item) - ALLOWED or "id" not in item:
            raise SystemExit(f"refused: a batch item holds {sorted(set(item) - ALLOWED)}")
        keys = sorted(m["key"] for m in item.get("meta_data", []))
        tier = sorted(sp.TIER_RULE_KEYS)
        if keys not in (tier, sorted(tier + list(MOQ_KEYS))):
            raise SystemExit("refused: meta must be the tier clear, plus the MOQ keys on a priced item")
        if any(m["value"] != [] for m in item["meta_data"] if m["key"] in sp.TIER_RULE_KEYS):
            raise SystemExit("refused: tier rules may only be emptied")
        priced = item.get("regular_price") not in ("", None)
        if priced != (len(keys) > len(tier)):
            raise SystemExit("refused: a price must travel with its MOQ, and a held item carries none")
        if priced and int(next(m["value"] for m in item["meta_data"] if m["key"] == "ff_moq")) < 1:
            raise SystemExit("refused: MOQ must be at least 1")


def read_back_failures(chunk: list[dict[str, Any]], products: list[dict[str, Any]]) -> list[int]:
    got = {int(p["id"]): p for p in products}
    bad = set(sp.store_read_back_failures([{k: v for k, v in u.items()} for u in chunk], products))
    for u in chunk:
        p = got.get(u["id"])
        if p is None:
            bad.add(u["id"])
            continue
        want = {m["key"]: m["value"] for m in u["meta_data"] if m["key"] in MOQ_KEYS}
        for k, v in want.items():               # every copy of the key must hold the value (no duplicate left with another one)
            copies = [m.get("value") for m in p.get("meta_data", []) if m.get("key") == k]
            if (copies or [""]) and any(str(c or "") != str(v) for c in (copies or [""])):
                bad.add(u["id"])
    return sorted(bad)


# --------------------------------------------------------------- outside ----

def load_live() -> dict[str, dict[str, Any]]:
    """ASINs Keepa has ANSWERED today: a line with a price, or a line under the fallback rule (stats.current kept) that has none.
    A first-pass line without a price and without stats.current is still waiting for its fallback re-fetch, so it is left out
    (its product waits for a later batch instead of being held for want of a price it may still get). A priced line wins."""
    live: dict[str, dict[str, Any]] = {}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for line in (OUT / "amazon_live.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if not r.get("fetched_utc", "").startswith(today) or not (r.get("price_inc_vat") or "current" in r):
            continue
        if r.get("price_inc_vat") or not live.get(r["asin"], {}).get("price_inc_vat"):
            live[r["asin"]] = r
    return live


def applied_ids() -> set[int]:
    """Products a price receipt from today already wrote (priced or held), so a later batch never re-quotes them."""
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    out: set[int] = set()
    for path in OUT.glob(f"price_receipt_{today}T*.json"):
        out |= {int(i) for i in json.loads(path.read_text(encoding="utf-8")).get("ids", [])}
    return out


MAX_QTYS = 60                   # DHL quantities quoted per product (10 worker calls), like MOQ.gs's 24-quote budget: beyond it, held


def coverage() -> dict[int, dict[str, Any]]:
    """Amazon listings per store product: the database (amazon_coverage.json), plus the founder's BSR file for products it had none."""
    cov = {p["id"]: p for p in json.loads((OUT / "amazon_coverage.json").read_text(encoding="utf-8"))["per"]}
    extra_path = OUT / "bsr_asins.json"
    if extra_path.exists():
        for pid, asins in json.loads(extra_path.read_text(encoding="utf-8")).items():
            if not cov.get(int(pid), {}).get("asins"):
                cov[int(pid)] = {"id": int(pid), "asins": asins, "route": "founder BSR file 2026-11-09"}
    return cov


class Budget:
    """Per-product cap on quoted quantities; past it the quote callable answers nothing, so moq_search holds the product."""

    def __init__(self, quoter: Any, store_id: int, cap_ex: Decimal) -> None:
        self.quoter, self.store_id, self.cap_ex, self.used, self.over = quoter, store_id, cap_ex, set(), False

    def __call__(self, qs: list[int]) -> dict[int, Any]:
        new = [q for q in qs if q not in self.used]
        if len(self.used) + len(new) > MAX_QTYS:
            self.over = True
            return {}
        self.used |= set(new)
        return self.quoter.quotes(self.store_id, self.cap_ex, qs)


def run_plan(limit: int | None, shard: tuple[int, int] = (0, 1)) -> int:
    sp.get_factor("real_price_factor_eu")
    moq_sync.moq_load_env()
    now = datetime.now(timezone.utc)
    protected = hs.set_prices_skus()
    cov = coverage()
    live = load_live()
    session, api = moq_sync.woo()
    store = hs.fetch_store(session, api)
    extra = {}
    for i in range(0, len(store), 100):            # weight and dimensions for the quote engine and the sheet size cells
        ids = [p["id"] for p in store[i:i + 100]]
        r = session.get(f"{api}/products", params={"include": ",".join(map(str, ids)), "per_page": 100, "status": "any",
                                                   "_fields": "id,weight,dimensions,sale_price"}, timeout=180)
        r.raise_for_status()
        extra |= {int(p["id"]): p for p in r.json()}
    for p in store:
        p |= {k: extra.get(int(p["id"]), {}).get(k) for k in ("weight", "dimensions", "sale_price")}
    fms, meta, problems = hs.fetch_fms(store)
    problems += hs.fms_problems(meta, now) if meta else ["FMS unreadable"]
    index = hs.build_index(fms)
    batch: list[str] = []
    fx = sps.resolve_fx(None, now, batch)
    problems += batch if not fx.get("rate") else []
    run = {"run_id": meta.get("run_id"), "built_at": meta.get("built")}
    items = []
    done = applied_ids()
    for p in store:
        asins = cov.get(p["id"], {}).get("asins") or []
        # only products every listing of which Keepa has answered today (a later batch takes the rest); never one priced earlier today
        if p.get("status") != "publish" or not asins or any(a not in live for a in asins) or int(p["id"]) in done:
            continue
        if int(p["id"]) % shard[1] != shard[0]:
            continue
        found = hs.match(p, index)
        if hs.classify(p, found, protected)["cls"] != "stock":
            continue
        items.append(item_for(p, found, asins, live, fx, now, run))
    if limit:
        items = items[:limit]
    if problems:
        print(json.dumps({"step": "price_catalogue", "mode": "plan", "refused": problems}))
        return 2
    tag = f"{shard[0]}of{shard[1]}"
    progress = OUT / f"price_progress_{tag}.json"
    quoter = sp.QuoteClient()
    try:
        finished = {"n": 0}

        def one(item: dict[str, Any]) -> dict[str, Any]:
            amz = sp.dec((item.get("amazon") or {}).get("price_inc_vat") or 0)
            if not amz:
                row = sp.price_product(item, lambda qs: {})
            else:
                budget = Budget(quoter, item["store_id"], sp.prices_for_cap(amz * (1 - sp.UNDERCUT))[0])
                row = sp.price_product(item, budget)
                if budget.over and row["verdict"] != "price":
                    row["reason"] = f"MOQ not proven within {MAX_QTYS} quoted quantities"
            finished["n"] += 1
            if finished["n"] % 10 == 0:
                progress.write_text(json.dumps({"done": finished["n"], "of": len(items), "dhl_calls": quoter.calls,
                                                "utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}), encoding="utf-8")
            return row
        started = time.time()
        with ThreadPoolExecutor(THREADS) as pool:
            rows = list(pool.map(one, items))
        calls, elapsed = quoter.calls, int(time.time() - started)
    finally:
        quoter.close()
    for row, item in zip(rows, items):
        row |= {"current_ex": item["store"].get("regular_price"), "store_size": sp.store_size_cells(item["store"]),
                "asin": item.get("asin"), "amazon_basis": (item.get("amazon") or {}).get("basis")}
    plan = {"created_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "fms_run": {k: str(v) for k, v in run.items()}, "fx": {k: str(v) for k, v in fx.items()},
            "rows": rows, "hash": sp.rows_hash(rows)}
    (OUT / f"catalogue_plan_{tag}.json").write_text(json.dumps(plan, indent=0, default=str), encoding="utf-8")
    reasons: dict[str, int] = {}
    for r in rows:
        if r["verdict"] != "price":
            key = r["reason"].split(" (")[0].split(";")[0]
            key = "no DHL quote" if key.startswith("no DHL quote") else ("MOQ > stock" if key.startswith("MOQ > stock") else key)
            reasons[key] = reasons.get(key, 0) + 1
    print(json.dumps({"step": "price_catalogue", "mode": "plan", "products": len(rows), "priced": sum(r["verdict"] == "price" for r in rows),
                      "held": sum(r["verdict"] != "price" for r in rows), "held_reasons": reasons, "dhl_calls": calls, "elapsed_s": elapsed,
                      "hash": plan["hash"][:12]}))
    return 0


def write_batch(session: Any, api: str, chunk: list[dict[str, Any]]) -> list[int]:
    payload = {"update": chunk}
    assert_allowed(payload)
    try:
        session.post(f"{api}/products/batch", json=payload, timeout=420).raise_for_status()
    except Exception as exc:  # noqa: BLE001 - a timeout may still have written: the read-back decides
        print(f"batch post {type(exc).__name__}; reading back", file=sys.stderr)
        time.sleep(20)
    back = session.get(f"{api}/products", params={"include": ",".join(str(u["id"]) for u in chunk), "per_page": 100, "status": "any",
                                                  "_fields": "id,regular_price,sale_price,manage_stock,stock_quantity,meta_data"}, timeout=180)
    back.raise_for_status()
    return read_back_failures(chunk, back.json())


def run_apply(stamp: str, plan_file: str) -> int:
    sp.get_factor("real_price_factor_eu")
    moq_sync.moq_load_env()
    now = datetime.now(timezone.utc)
    plan = json.loads((OUT / plan_file).read_text(encoding="utf-8"))
    refused = []
    if (now - datetime.strptime(plan["created_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).total_seconds() > MAX_PLAN_AGE_H * 3600:
        refused.append("plan older than 6 h")
    if sp.rows_hash(plan["rows"]) != plan["hash"]:
        refused.append("plan rows edited")
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        if not live_ops.backup_verified(client, stamp):
            refused.append("no verified backup under --stamp")
        if refused:
            print(json.dumps({"step": "price_catalogue", "mode": "apply", "refused": refused}))
            return 2
        rows = [r for r in plan["rows"] if r.get("store_id")]
        updates = [update_for(r) for r in rows]
        session, api = moq_sync.woo()
        ids = [u["id"] for u in updates]
        previous = {}
        for i in range(0, len(ids), 100):
            r = session.get(f"{api}/products", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100, "status": "any",
                                                       "_fields": "id,sku,global_unique_id,status,regular_price,sale_price,manage_stock,stock_quantity,meta_data"}, timeout=180)
            r.raise_for_status()
            previous |= {str(p["id"]): {"sku": p.get("sku"), "gtin": hs.store_gtin(p), "status": p.get("status"),
                                        "regular_price": p.get("regular_price"), "sale_price": p.get("sale_price"),
                                        "manage_stock": p.get("manage_stock"), "stock_quantity": p.get("stock_quantity"),
                                        "meta": {m["key"]: m["value"] for m in p.get("meta_data", []) if m.get("key") in MOQ_KEYS + sp.TIER_RULE_KEYS}}
                         for p in r.json()}
        (OUT / f"rollback_price_{stamp}.json").write_text(json.dumps({"stamp": stamp, "previous": previous}), encoding="utf-8")
        # identity re-checked at write time (Codex R1 P1): still published, same SKU as planned, never one of the 16
        protected = hs.set_prices_skus()
        sku_of = {int(r["store_id"]): r.get("sku") for r in rows}
        gtin_of = {int(r["store_id"]): r.get("ean13") for r in rows}       # the store barcode at plan time (None when it had none)
        skipped = [u["id"] for u in updates if previous.get(str(u["id"]), {}).get("status") != "publish"
                   or hs.norm(previous.get(str(u["id"]), {}).get("sku")) != hs.norm(sku_of.get(u["id"]))
                   or previous.get(str(u["id"]), {}).get("gtin") != gtin_of.get(u["id"])        # barcode changed since the plan (Codex R2 P1)
                   or hs.norm(sku_of.get(u["id"])) in protected]
        updates = [u for u in updates if u["id"] not in set(skipped)]
        priced = [u for u in updates if u["regular_price"]]
        held = [u for u in updates if not u["regular_price"]]
        order = priced[:10] + held[:10] + priced[10:] + held[10:]
        receipt = {"step": "price_catalogue", "mode": "apply", "backup": stamp, "plan_hash": plan["hash"][:12], "planned": len(order),
                   "priced": len(priced), "held": len(held), "written": 0, "failed": [], "started_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "skipped_identity": skipped, "ids": []}
        path = OUT / f"price_receipt_{now.strftime('%Y%m%dT%H%M%SZ')}.json"
        canary = order[:20]
        receipt["canary_failed"] = write_batch(session, api, canary)
        path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
        if receipt["canary_failed"]:
            print(json.dumps(receipt))
            return 1
        receipt["written"] = len(canary)
        receipt["ids"] += [u["id"] for u in canary]          # only what was written and read back (Codex R1 P2)
        for i in range(20, len(order), 50):
            chunk = order[i:i + 50]
            failed = write_batch(session, api, chunk)
            if failed:
                time.sleep(10)
                failed = write_batch(session, api, [u for u in chunk if u["id"] in failed])
            receipt["failed"] += failed
            receipt["written"] += len(chunk) - len(failed)
            receipt["ids"] += [u["id"] for u in chunk if u["id"] not in set(failed)]
            path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
            if len(receipt["failed"]) > 50:
                receipt["stopped"] = "over 50 read-back failures"
                break
        receipt["purge"] = live_ops.purge(client)["verdict"]
    finally:
        client.close()
    if not receipt["failed"] and "stopped" not in receipt:     # MOQ.gs reads the Set Prices columns; it recomputes the cleared rows itself
        try:
            receipt["sheet"] = sp.write_sheet([r for r in plan["rows"] if r.get("store_id")], now.strftime("%Y-%m-%d %H:%M UTC"))
        except Exception as exc:  # noqa: BLE001
            receipt["sheet"] = {"error": type(exc).__name__, "retry": "sheet stage only"}
    receipt["finished_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if k != "failed" else len(v)) for k, v in receipt.items()}))
    return 0 if not receipt["failed"] and receipt.get("purge") == "PASS" and "stopped" not in receipt and "error" not in receipt.get("sheet", {}) else 1


# -------------------------------------------------------------- self-test ----

def self_test() -> int:
    now = datetime(2026, 11, 10, 12, tzinfo=timezone.utc)
    live = {"B0A": {"asin": "B0A", "price_inc_vat": 120.0, "keepa_last_update_utc": "2026-11-10T11:00:00+00:00", "basis": "bb"},
            "B0B": {"asin": "B0B", "price_inc_vat": 99.5, "keepa_last_update_utc": "2026-11-10T11:30:00+00:00", "basis": "bb"},
            "B0O": {"asin": "B0O", "price_inc_vat": 50.0, "keepa_last_update_utc": "2026-09-01T00:00:00+00:00", "basis": "bb"},
            "B0N": {"asin": "B0N", "price_inc_vat": 50.0, "basis": "bb"},
            "B0C": {"asin": "B0C", "status": "OK"}}
    fx = {"rate": 0.86, "source": "ECB", "observed_utc": None, "notes": []}
    fms_rows = [{"product_id": 1, "suppliers": [{"supplier": "S", "price": 100, "currency": "EUR", "stock": 30, "location": "HAMBURG, 22525, DE"},
                                                {"supplier": "T", "price": 0, "currency": "EUR", "stock": 5, "location": "EU"},
                                                {"supplier": "U", "price": 70, "currency": "GBP", "stock": 0, "location": "UK"}]}]
    blocks = offer_blocks(fms_rows, fx, now, {})
    priced_row = {"store_id": 7, "verdict": "price", "price_ex": "82.90", "stock": 30, "moq": 12}
    held_row = {"store_id": 8, "verdict": "hold", "stock": 5}
    up_p, up_h = update_for(priced_row), update_for(held_row)
    checks = {
        "lowest_amazon_listing": amazon_for(["B0A", "B0B", "B0C", "B0X"], live, now)["asin"] == "B0B",
        "no_price_no_amazon": amazon_for(["B0C"], live, now) is None,
        "fresh_by_keepa_update_time": sp.amazon_problem(amazon_for(["B0A"], live, now)) is None,
        "old_keepa_update_is_stale": sp.amazon_problem(amazon_for(["B0O"], live, now)) == "stale Amazon price",
        "no_keepa_update_time_is_stale": sp.amazon_problem(amazon_for(["B0N"], live, now)) == "stale Amazon price",
        "only_priced_stocked_offers_kept": len(blocks) == 1,
        "address_location_becomes_eu_cost_basis": blocks[0]["country"] == "EU" and sp.cost_basis(blocks[0]["country"])["factor"] == sp.REAL_PRICE_FACTOR,
        "eur_offer_converted_at_ecb": abs(blocks[0]["price_gbp"] - 86.0) < 1e-9,
        "priced_update_carries_moq": {m["key"]: m["value"] for m in up_p["meta_data"]}.get("ff_moq") == "12" and up_p["regular_price"] == "82.90",
        "held_update_empties_price_no_moq": up_h["regular_price"] == "" and sorted(m["key"] for m in up_h["meta_data"]) == sorted(sp.TIER_RULE_KEYS),
    }
    assert_allowed({"update": [up_p, up_h]})
    bad_items = [dict(up_p, meta_data=[m for m in up_p["meta_data"] if m["key"] != "ff_moq"]),
                 dict(up_h, meta_data=up_h["meta_data"] + moq_meta(3)), dict(up_p, status="private"),
                 dict(up_p, meta_data=[m if m["key"] != "ff_moq" else {"key": "ff_moq", "value": "0"} for m in up_p["meta_data"]])]
    for n, bad in enumerate(bad_items):
        try:
            assert_allowed({"update": [bad]})
            checks[f"refuses_bad_{n}"] = False
        except (SystemExit, StopIteration, ValueError):
            checks[f"refuses_bad_{n}"] = True
    back_ok = {"id": 7, "regular_price": "82.90", "sale_price": "", "manage_stock": True, "stock_quantity": 30,
               "meta_data": [{"key": k, "value": []} for k in sp.TIER_RULE_KEYS] + [{"key": m["key"], "value": m["value"]} for m in moq_meta(12)]}
    checks["read_back_ok"] = read_back_failures([up_p], [back_ok]) == []
    checks["read_back_catches_moq"] = read_back_failures([up_p], [dict(back_ok, meta_data=back_ok["meta_data"][:2])]) == [7]
    failed = [k for k, v in checks.items() if v is not True]
    print(json.dumps({"self_test": "PASS" if not failed else "FAIL", "checks": len(checks), "failed": failed}))
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    try:
        sp.get_factor("real_price_factor_eu")
    except sp.PrivateFactorsError as exc:
        print(json.dumps({"step": "price_catalogue", "error": str(exc)}))
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", choices=("plan", "apply"))
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--stamp")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--shard", default="0/1", help="i/n: this process prices store ids with id mod n == i")
    ap.add_argument("--plan", default="catalogue_plan_0of1.json", help="apply: the plan file in C:/q/icqa/fms_sync")
    a = ap.parse_args(argv)
    i, n = (int(x) for x in a.shard.split("/"))
    return self_test() if a.self_test else run_plan(a.limit, (i, n)) if a.mode == "plan" else run_apply(a.stamp, a.plan)


if __name__ == "__main__":
    sys.exit(main())
