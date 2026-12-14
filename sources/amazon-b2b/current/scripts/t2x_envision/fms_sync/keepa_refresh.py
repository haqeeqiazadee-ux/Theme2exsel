"""Fresh Amazon UK prices from Keepa for the FMS-backed products with a known Amazon listing (founder 2026-11-10).

Batched: one Keepa /product call for up to 100 ASINs (stats=1, history=0, no offers: 1 token per ASIN), through the repo's own
keepa_system.http_json and key loader. The 2026-11-09 per-ASIN client manages ~3 ASINs a minute here; this reaches Keepa's real limit
(the bucket, then 15 tokens a minute). Weighted products first (DHL can only quote those). Holds the shared Keepa lease (the
pump/media360_daily StateLock) for each call only, never takes the bucket below the shared floor, waits for refill outside the lease.
Price = set_prices_keepa.buy_box_from_record (Buy Box incl. shipping, else Amazon's own offer). One JSON line per ASIN in
amazon_live.jsonl (flushed per batch); ASINs already fetched today are skipped. The key is never written or printed."""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

T2X = Path("C:/Users/PC/Projects/amazon-dropship-scoring/scripts/t2x_envision")
sys.path.insert(0, str(T2X))
sys.path.insert(0, str(T2X.parents[1] / "scripts" / "oneshot"))
import keepa_system as ks  # noqa: E402
import set_prices_keepa as spk  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")
LIVE = OUT / "amazon_live.jsonl"
BATCH = 100
FLOOR = spk.KEEPA_TOKEN_FLOOR
REFILL_PER_MIN = 15          # measured 2026-11-10 (token endpoint refillRate)


def targets() -> list[str]:
    sys.path.insert(0, str(OUT))
    import price_catalogue  # noqa: PLC0415 - one coverage rule: database listings plus the founder's BSR file
    cov = price_catalogue.coverage()
    store = {p["id"]: p for p in json.loads((OUT / "store.json").read_text(encoding="utf-8"))}
    plan = json.loads((OUT / "plan.json").read_text(encoding="utf-8"))
    stock_ids = {r["id"] for r in plan["rows"] if r["cls"] == "stock"}

    def weighted(pid):
        try:
            return float(store.get(pid, {}).get("weight") or 0) > 0
        except ValueError:
            return False
    first, later = [], []
    for pid, p in cov.items():
        if pid in stock_ids and p["asins"]:
            (first if weighted(pid) else later).extend(p["asins"])
    return list(dict.fromkeys(first + later))


def done_today() -> set[str]:
    """Fetched today with a price, or fetched today under the fallback rule (stats.current kept) and still without one."""
    if not LIVE.exists():
        return set()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = [json.loads(line) for line in LIVE.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {r["asin"] for r in rows if r.get("fetched_utc", "").startswith(today) and (r.get("price_inc_vat") or "current" in r)}


NEW_FBM_SHIPPING, NEW_FBA = 7, 10


def price_of(rec: dict, fetched: datetime) -> dict | None:
    """Set Prices' basis (Buy Box incl. shipping, else Amazon's own offer); without either, the lowest new offer incl. shipping
    (FBM incl. shipping, FBA), which is what a customer then pays on Amazon. Pricing 10% below it is never above any listed offer."""
    obs = spk.buy_box_from_record(rec, fetched)
    if obs:
        return obs
    pence = [p for p in (spk.keepa_current(rec, NEW_FBM_SHIPPING), spk.keepa_current(rec, NEW_FBA)) if p]
    if not pence:
        return None
    last = spk.keepa_minute_to_utc(rec.get("lastUpdate"))
    return {"asin": rec.get("asin"), "price_inc_vat": min(pence) / 100, "observed": max(fetched, last) if last else fetched,
            "basis": "lowest new offer incl. shipping (csv 7/10, no Buy Box)", "keepa_last_update_utc": spk.iso(last)}


def tokens_left() -> tuple[int | None, str | None]:
    try:
        body = ks.http_json("https://api.keepa.com/token?" + urlencode({"key": ks._key()}))
        return int(body.get("tokensLeft")), None
    except Exception as exc:  # noqa: BLE001 - never echo the message (the URL carries the key)
        return None, f"{type(exc).__name__}{' ' + str(exc.code) if hasattr(exc, 'code') else ''}"


def fetch(batch: list[str]) -> tuple[list[dict], int | None]:
    url = "https://api.keepa.com/product?" + urlencode({"key": ks._key(), "domain": spk.KEEPA_UK_DOMAIN, "asin": ",".join(batch),
                                                        "stats": 1, "history": 0})
    body = ks.http_json(url, timeout=180)
    return body.get("products") or [], body.get("tokensConsumed")


def main() -> int:
    ks._load_env()
    todo = [a for a in targets() if a not in done_today()]
    receipt = {"targets": len(todo), "fetched": 0, "priced": 0, "tokens": 0, "calls": 0,
               "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    rp = OUT / "keepa_refresh_receipt.json"
    i = 0
    while i < len(todo):
        batch, room, err = None, 0, None
        try:
            with spk.shared_keepa_lease():                       # balance read and spend under the same lease (Codex R1 P2)
                left, err = tokens_left()
                room = (left - FLOOR) if left is not None else 0
                if left is not None and room >= 20:
                    batch = todo[i:i + min(BATCH, room)]
                    fetched = datetime.now(timezone.utc)
                    products, consumed = fetch(batch)
        except Exception as exc:  # noqa: BLE001 - lease busy or a transport error: wait and retry the same batch
            receipt["retries"] = receipt.get("retries", 0) + 1
            receipt["last_error"] = type(exc).__name__
            rp.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
            if receipt["retries"] > 30:
                receipt["stopped"] = "too many retries"
                break
            time.sleep(60)
            continue
        if err is not None:
            receipt["stopped"] = f"token balance unknown ({err})"
            break
        if batch is None:                                        # too few tokens: wait for refill outside the lease
            time.sleep(60 * (min(BATCH, len(todo) - i) - max(room, 0)) / REFILL_PER_MIN)
            continue
        receipt["calls"] += 1
        receipt["tokens"] += consumed or 0
        by_asin = {p.get("asin"): p for p in products}
        with LIVE.open("a", encoding="utf-8") as out:
            for asin in batch:
                rec = by_asin.get(asin)
                line = {"asin": asin, "status": "OK" if rec else "NO_PRODUCT", "fetched_utc": fetched.isoformat()}
                if rec:
                    line |= {"package_weight_g": rec.get("packageWeight"), "package_mm": [rec.get(k) for k in ("packageLength", "packageWidth", "packageHeight")],
                             "current": (rec.get("stats") or {}).get("current")}
                    obs = price_of(rec, fetched)
                    if obs:
                        line |= {"price_inc_vat": obs["price_inc_vat"], "observed_utc": obs["observed"].isoformat(), "basis": obs["basis"],
                                 "keepa_last_update_utc": obs["keepa_last_update_utc"]}
                        receipt["priced"] += 1
                out.write(json.dumps(line) + "\n")
                receipt["fetched"] += 1
        i += len(batch)
        receipt["updated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rp.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    receipt["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rp.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    print(json.dumps(receipt))
    return 0 if "stopped" not in receipt else 1


if __name__ == "__main__":
    sys.exit(main())
