"""Hourly ads decision engine for the Envision 48-hour test (founder 2026-11-25: products go in and out of every ad
platform automatically, on demand, supplier stock and PPC cost).

Each run:
  1. Universe = every product on a pricing lane (hourly scope + every <LAUNCH48H_TIER_DIR>/*_scope.json), so new
     Media360 batches join as soon as they are laned.
  2. Reads the newest pricing-run row per product (price, MOQ, margin at the MOQ, supplier route, Amazon demand signals),
     the live store page (price, MOQ, stock, tags) and, from the control sheet, Google's own cost per product.
  3. Decides include / exclude per product, with every reason, and an affordable max CPC from its own margin.
  4. With --execute: writes the control sheet (google_control for the Google Ads script, meta_feed for the Meta catalog,
     chatgpt_pages, decisions) and moves the ads-* product tags that drive the ChatGPT landing pages.
Read-only without --execute. Run through via_uk.py (the store refuses this PC's own IP). One receipt line.

    via_uk.py <checkout>/scripts/t2x_envision/launch48h/dynamic/ads_engine.py [--execute] [--init]

Configuration (README.md): dyn_config.json (tracked rules) merged with dyn_config.local.json (git-ignored: the control
sheet ID, the profit-list folder, the certification file), plus LAUNCH48H_TIER_DIR (the tier-pricing lane folder).
Repository copy since 2026-11-28 (PROVENANCE.md): paths are relative to this file, not fixed drive locations.
"""
import html
from copy import deepcopy
import json
import math
import os
import re
import sys
import threading
import time
import unicodedata
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent                    # scripts/t2x_envision/launch48h/dynamic
T2X_DIR = HERE.parents[1]                                 # scripts/t2x_envision: moq_sync, live_ops, the hourly scope
REPO_ROOT = HERE.parents[3]
sys.path.insert(0, str(T2X_DIR))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "cloud"))
import moq_sync  # noqa: E402

CFG_PATH = HERE / "dyn_config.json"
sys.path.insert(0, str(HERE))
import ad_bids  # noqa: E402
import ad_copy  # noqa: E402
import live_price  # noqa: E402
import price_gate  # noqa: E402
import s0_stop  # noqa: E402
import ten_to_one  # noqa: E402
import ledger_producer  # noqa: E402
LOCAL_CFG_PATH = HERE / "dyn_config.local.json"           # git-ignored; see dyn_config.local.example.json
PLANS = Path(os.environ.get("LAUNCH48H_PLANS_DIR") or REPO_ROOT / "reports" / "t2x_envision" / "set_prices")
HOURLY_SCOPE = Path(os.environ.get("LAUNCH48H_HOURLY_SCOPE") or T2X_DIR / "set_prices_hourly_scope.json")


def load_cfg() -> dict:
    """dyn_config.json with dyn_config.local.json laid over it (one level deep for dict sections). The local file holds
    every machine- or account-specific value; a run that needs one and lacks it stops here with the key named."""
    cfg = json.loads(CFG_PATH.read_text(encoding="utf-8"))
    local = json.loads(LOCAL_CFG_PATH.read_text(encoding="utf-8")) if LOCAL_CFG_PATH.is_file() else {}
    merged = dict(cfg)
    for key, value in local.items():
        merged[key] = {**cfg[key], **value} if isinstance(value, dict) and isinstance(cfg.get(key), dict) else value
    if merged.get("ad_list") and not merged["ad_list"].get("dir"):
        raise SystemExit(f"ad_list.dir missing: set it in {LOCAL_CFG_PATH.name} (see dyn_config.local.example.json)")
    return merged


def save_local_cfg(updates: dict) -> None:
    """Write account-specific values (the control sheet ID) to the git-ignored local file, never to dyn_config.json."""
    local = json.loads(LOCAL_CFG_PATH.read_text(encoding="utf-8")) if LOCAL_CFG_PATH.is_file() else {}
    LOCAL_CFG_PATH.write_text(json.dumps({**local, **updates}, indent=1, ensure_ascii=False), encoding="utf-8")


def tier_dir() -> Path:
    """The tier-pricing lane folder (LAUNCH48H_TIER_DIR). Unset -> stop: a silently smaller universe would drop products."""
    value = os.environ.get("LAUNCH48H_TIER_DIR", "").strip()
    if not value:
        raise SystemExit("LAUNCH48H_TIER_DIR not set: point it at the tier-pricing lane folder (*_scope.json files)")
    return Path(value)


def scope_files() -> list[Path]:
    """The hourly scope first, then every tier lane file in name order: new Media360 lanes join without code changes."""
    return [HOURLY_SCOPE, *sorted(tier_dir().glob("*_scope.json"))]
SITE = "https://envision-connect.com"
UPI_STORE = SITE.removeprefix("https://")
GERMAN_ONLY = re.compile(r"german|qwertz|deutsch|\bDE layout\b", re.I)
SEGMENT_RULES = [
    ("salon_beauty", re.compile(r"wella|koleston|illumina|color touch|redken|label\.m|fanola|christophe robin|oil reflections|"
                                r"sp classic|elemis|clarins|isdin|lancaster|sonicare|shampoo|conditioner|serum|cream|mask|"
                                r"hair colou?r|skincare|cleansing", re.I)),
    ("fragrance", re.compile(r"parfum|toilette|aftershave|deodorant|cologne|haramain|khadlaj|fragrance|perfume", re.I)),
    ("trade_it", re.compile(r".")),
]
# R47 (founder, 3 Dec 2026): the ONLY text a product search ad carries besides line 1 (the product name) is the approved list in ad_copy.py
# (no price, currency, number that looks like money, "from", percentage, "below", lot total, "trade prices", "official/authorised/partner").
# The names below keep older tests and the script's marker line working: they are views of the approved lists.
SHARED_IT = ad_copy.headline_texts()
SHARED_BEAUTY = ad_copy.headline_texts()          # one approved list for every segment (IT only is the strategy; G2 stays inert)
DESC1_STATIC = ad_copy.description_texts()[0]
DESC_SHARED = ad_copy.description_texts()[1:]
CONSUMER_HOT = re.compile(r"ryzen|core i[3579]|garmin|instax|dji|playstation|xbox", re.I)


# ---------- inputs ----------
def ad_list(cfg: dict) -> tuple[set[int] | None, set[int], str]:
    """Founder 2026-11-26 (12:02): advertise products on the newest profit list's "Priced for ads" sheet.
    Founder 2026-11-26 (18:18): pages built after that list (not on its "Active products" sheet at all) join automatically;
    they still pass every engine check (published, priced by the engine, stock, margin, route, demand, CPC).
    Returns (priced-for-ads ids, every id the list knew about, list file name)."""
    src = cfg.get("ad_list")
    if not src:
        return None, set(), ""
    files = sorted(Path(src["dir"]).glob(src["glob"]))
    if not files:
        raise SystemExit(f"ad list missing: no {src['glob']} in {src['dir']}")
    import openpyxl
    wb = openpyxl.load_workbook(files[-1], read_only=True)

    def ids(sheet: str, need: str | None = None) -> set[int]:
        rows = wb[sheet].iter_rows(values_only=True)
        h = next(rows)
        i, j = h.index("Store ID"), (h.index(need) if need else None)
        return {int(r[i]) for r in rows if r and r[i] and (j is None or r[j])}

    try:
        priced = ids(src["sheet"])
        # The list's judgement binds only products it actually priced (a plan file behind the row). Pages it showed as
        # "not priced yet" count as new: once a lane run prices them they join on the engine's own checks.
        known = ids(src.get("known_sheet", "Active products"), "Plan file") | priced
    finally:
        wb.close()   # read_only workbooks hold the file open (Windows lock on the founder's list) until closed
    return priced, known, files[-1].name


def certified_ids(cfg: dict) -> set[int]:
    """Store ids the data-integrity session has certified to go online. Missing or unreadable file -> empty set."""
    src = cfg.get("certified") or {}
    path = Path(src.get("path", ""))
    if not src.get("path") or not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    rows = data.get("products") if isinstance(data, dict) else None
    out = set()
    for r in rows if isinstance(rows, list) else []:
        # Codex R1 F1: only an object row with an explicit JSON true counts; bare ids and missing flags fail closed.
        if not isinstance(r, dict) or r.get("certified") is not True:
            continue
        sid = r.get("store_id")
        if not isinstance(sid, (int, str)) or not str(sid).isdigit() or int(sid) <= 0:   # True -> "True": not digits
            continue
        out.add(int(sid))
    return out


def universe(allowed: set[int] | None = None, known: set[int] | None = None) -> dict[int, str]:
    """Every pricing-lane product that is on the founder's ads list, or is a new page the list has not seen yet."""
    out: dict[int, str] = {}
    for f in scope_files():
        for p in json.loads(f.read_text(encoding="utf-8")).get("products", []):
            sid = int(p["store_id"])
            if allowed is None or sid in allowed or sid not in (known or set()):
                out.setdefault(sid, f.stem)
    return out


def certification_gate(uni: dict[int, str], allowed: set[int] | None, known: set[int],
                       certified: set[int]) -> tuple[dict[int, str], list[int], list[int]]:
    """Founder 2026-11-26 ~21:00: a new page (one the founder's list never priced) goes to the ads only after the
    'Product Page data integrity issues' session has certified it; without that session's list every new page is held
    (fail closed). Returns (universe kept, new page ids, held uncertified ids); the input dict is not modified."""
    new_pages = sorted(pid for pid in uni if allowed is not None and pid not in known)
    held = [pid for pid in new_pages if pid not in certified]
    kept = {pid: lane for pid, lane in uni.items() if pid not in set(held)}
    return kept, new_pages, held


def latest_plan_rows(max_age_h: float) -> dict[int, dict]:
    cutoff = datetime.now().timestamp() - max_age_h * 3600
    rows: dict[int, dict] = {}
    for f in sorted((p for p in PLANS.glob("plan_*.json") if p.stat().st_mtime >= cutoff), key=lambda p: p.stat().st_mtime):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in data.get("rows", []):
            if r.get("store_id"):
                rows[int(r["store_id"])] = r | {"_plan": f.name}
    return rows


def store_read(ids: list[int]) -> dict[int, dict]:
    s, api = moq_sync.woo()
    out: dict[int, dict] = {}
    fields = "id,sku,name,permalink,status,regular_price,stock_quantity,images,tags,categories,meta_data"
    for i in range(0, len(ids), 100):
        r = s.get(f"{api}/products", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100, "_fields": fields},
                  timeout=180)
        r.raise_for_status()
        for p in r.json():
            meta = {m["key"]: m["value"] for m in p.get("meta_data", []) if m.get("key") in ("ff_moq", "envision_enquiry_only", "exsel_universal_id", "envision_gtin14")}
            out[int(p["id"])] = {"sku": str(p.get("sku") or ""), "name": html.unescape(p.get("name") or ""), "url": p.get("permalink") or "",
                                 "status": p.get("status"), "price": p.get("regular_price") or "",
                                 "stock": p.get("stock_quantity"), "moq": meta.get("ff_moq") or "",
                                 "enquiry_only": meta.get("envision_enquiry_only") == "yes",
                                 "stamps": {k: meta.get(k) for k in ("exsel_universal_id", "envision_gtin14")},
                                 "image": ((p.get("images") or [{}])[0] or {}).get("src", ""),
                                 "tags": [{"id": t["id"], "slug": t["slug"]} for t in p.get("tags", [])],
                                 "category": html.unescape(((p.get("categories") or [{}])[0] or {}).get("name", ""))}
    return out


# ---------- product identity ----------
UPI_CHUNK = 100
UPI_BUDGET_S = 90.0   # hard cap on the whole lookup: it runs before every price-hold republish


def attach_upi(decisions: list[dict], pages: dict[int, dict]) -> dict:
    """Founder 12 Dec 2026: the product is its UPI; store_id stays the listing key (ad group, landing page). Sets d["upi"] ('' when not
    resolved). price_gate then stops every decision without one, so an unreachable registry advertises nothing."""
    for d in decisions:
        d["upi"] = ""
    answer: dict = {}
    metas = [(d["store_id"], pages[d["store_id"]].get("stamps") or {}) for d in decisions]   # the thread never touches decisions

    def look_up() -> None:
        try:
            import upi_consumer  # noqa: PLC0415
            import upi_listing  # noqa: PLC0415

            conn = upi_consumer.crm_connect(statement_timeout_ms=10_000)
            try:
                conn.execute("select set_config('statement_timeout', '10000', false)")   # the pooler drops the startup option
                found = {}
                for start in range(0, len(metas), UPI_CHUNK):   # one statement over the whole universe would hit the timeout
                    if time.monotonic() > deadline:
                        break
                    found |= upi_listing.listing_upis(conn, dict(metas[start:start + UPI_CHUNK]), UPI_STORE)
                answer["found"] = found
            finally:
                conn.close()
        except Exception as exc:  # noqa: BLE001 - type only, the DSN is never printed
            answer["error"] = exc

    try:
        deadline = time.monotonic() + UPI_BUDGET_S
        worker = threading.Thread(target=look_up, daemon=True)   # the hard cap: a slow connect or statement cannot overrun it
        worker.start()
        worker.join(max(0.0, UPI_BUDGET_S))
        if worker.is_alive() or time.monotonic() > deadline:
            raise TimeoutError("UPI lookup over its budget")
        if "error" in answer:
            raise answer["error"]
        found = answer["found"]
    except Exception as exc:  # noqa: BLE001 - type only, the DSN is never printed
        return {"error": type(exc).__name__, "resolved": 0, "unresolved": len(decisions)}
    for d in decisions:
        d["upi"] = found.get(d["store_id"], ("", "UNKNOWN"))[0]
    n = sum(bool(d["upi"]) for d in decisions)
    return {"resolved": n, "unresolved": len(decisions) - n}


# ---------- decision ----------
def num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None   # Codex R1: nan/inf are not numbers here


def segment_of(name: str, category: str) -> str:
    text = f"{name} {category}"
    return next(seg for seg, rx in SEGMENT_RULES if rx.search(text))


def decide(sid: int, page: dict, plan: dict, perf: dict, cfg: dict) -> dict:
    """One product's decision. include only when every check passes; reasons lists each failed check."""
    seg = segment_of(page.get("name", ""), page.get("category", ""))
    scfg = cfg["segments"][seg]
    reasons: list[str] = []
    price, moq, stock = num(page.get("price")), int(num(page.get("moq")) or 0), page.get("stock")
    if page.get("status") != "publish":
        reasons.append("page not published")
    if GERMAN_ONLY.search(page.get("name", "")):
        reasons.append("German-only item, not for UK buyers")
    if not price or not moq or page.get("enquiry_only"):
        reasons.append("no live price and minimum order on the page")
    elif price <= 0 or moq <= 0:   # Codex R1 F2: a negative price or MOQ must never advertise
        reasons.append("price or minimum order is not positive")
    if plan.get("verdict") != "price":
        reasons.append(f"last pricing run held it: {(plan.get('reason') or 'no pricing row in 40 h')[:70]}")
    elif moq and int(plan.get("moq") or 0) != moq:
        reasons.append("page MOQ and the last pricing run disagree")
    # supplier stock
    if stock is None or not moq or int(stock) < cfg["stock_multiple"] * moq:
        reasons.append(f"supplier stock {stock} below {cfg['stock_multiple']} x MOQ {moq}")
    # route
    route = (((plan.get("supplier_choice") or {}).get("chosen") or {}).get("country")
             or plan.get("supplier_location") or "").upper()
    if not cfg["route_cleared"].get(route, False):
        reasons.append(f"supplier route {route or 'unknown'} not cleared in writing")
    # money
    contribution = num(plan.get("margin_total"))
    if contribution is None or contribution <= 0:
        reasons.append("no positive margin at the MOQ")
    m = cfg["money"]
    target_cpa = round((contribution or 0) * m["target_cpa_share_of_contribution"], 2)
    cap = cfg["cpc_cap"].get(scfg["google"], 1.0)
    # R47 item 3: a paid bid is 10% x lot margin x GBP-to-EUR x the order share of its class (Shopping start 0.5%); only a lot on Pricing's paid
    # eligibility list (margin >= GBP 100 and >= 6%, stock >= 2 lots, steady price, >= 2 suppliers) may carry one. It never excludes a free listing.
    lot = (cfg.get("_paid_eligible") or {}).get(str(sid))
    paid_ok = lot is not None
    st = (cfg.get("_class_stats") or {}).get("shopping") or {}
    max_cpc = ad_bids.bid_eur("shopping", lot.get("margin_gbp"), st.get("delivered_orders", 0), st.get("clicks", 0)) if paid_ok else 0.0   # the lot margin that made it eligible
    # demand
    sig = ((plan.get("engine") or {}).get("signals")) or {}
    d = cfg["demand"]
    monthly, units, drops = num(sig.get("monthly_sold")) or 0, num(sig.get("units_30d")) or 0, num(sig.get("rank_drops_30")) or 0
    demand_ok = monthly >= d["min_monthly_sold"] or units >= d["min_units_30d"] or drops >= d["min_rank_drops_30"]
    if not sig:
        reasons.append("no Amazon demand data in the pricing run")
    elif not demand_ok:
        reasons.append(f"weak Amazon demand (sold {monthly:g}/month, {units:g} units 30d, {drops:g} rank drops 30d)")
    # PPC cost, from Google's own numbers for this product
    p = perf.get(sid) or {}
    clicks, cost, conv, avg_cpc = (num(p.get(k)) or 0 for k in ("clicks", "cost", "conversions", "avg_cpc"))
    pc = cfg["performance"]
    # Google reports in the account currency (EUR); margin, max_cpc and target_cpa are GBP. Convert at the recorded rate, never compare
    # raw numbers; without a dated rate a product that has any Google cost cannot be judged, so it stays out.
    fx = ten_to_one.exchange_rate(cfg.get("ten_to_one"), datetime.now(timezone.utc))[0]
    if (clicks or cost) and fx is None:
        reasons.append("Google EUR cost cannot be compared with the GBP margin: the exchange rate or its date is not set")
    else:
        avg_cpc_gbp, cost_gbp = avg_cpc * (fx or 0), cost * (fx or 0)
        if clicks >= pc["min_clicks_for_cpc_check"] and max_cpc > 0 and avg_cpc > max_cpc * pc["cpc_tolerance"]:   # both EUR: the bid is a EUR figure
            reasons.append(f"Google clicks cost EUR {avg_cpc:.2f}, above the EUR {max_cpc:.2f} its margin allows")
        if target_cpa and cost_gbp >= target_cpa and conv == 0:
            reasons.append(f"spent EUR {cost:.2f} (GBP {cost_gbp:.2f}) on Google with no order (limit GBP {target_cpa:.2f})")
    return {"store_id": sid, "item_id": item_id(sid, page.get("sku")), "sku": str(page.get("sku") or ""), "include": not reasons, "segment": seg,
            "google": scfg["google"], "meta": scfg["meta"],
            "chatgpt": scfg["chatgpt"], "tag": scfg["tag"], "name": page.get("name", ""), "url": page.get("url", ""),
            "meta_candidate": bool(page.get("status") == "publish" and not GERMAN_ONLY.search(page.get("name", ""))
                                   and price is not None and price > 0 and moq > 0
                                   and not page.get("enquiry_only") and page.get("image")),
            "image": page.get("image", ""), "price_ex": price, "moq": moq, "stock": stock, "order_ex": round((price or 0) * moq, 2),
            "route": route, "contribution": contribution, "target_cpa": target_cpa, "max_cpc": max_cpc, "paid_eligible": paid_ok,
            "demand": {"monthly_sold": monthly, "units_30d": units, "rank_drops_30": drops, "sales_rank": sig.get("sales_rank")},
            "google_perf": {"clicks": clicks, "cost": cost, "conversions": conv, "avg_cpc": avg_cpc},
            "reasons": reasons, "plan": plan.get("_plan", "")}


# ---------- platform rows ----------
def short(name: str, limit: int = 30) -> str:
    base = re.split(r"[,(]", name)[0].strip()
    base = re.sub(r"\s+(Eau de (Parfum|Toilette)|Extrait de Parfum|Processor|Original)\b.*$", "", base, flags=re.I)
    out = ""
    for w in base.split():
        if len(out) + len(w) + (1 if out else 0) > limit:
            break
        out = f"{out} {w}".strip()
    return out


def keywords(name: str, sku: str) -> list[str]:
    """R47 item 3: no product keyword is built. Part numbers, "bulk", "wholesale", "trade price" and product names stay unbought until free search-word
    data and earned margin support one named phrase (a founder decision); only the exact own-brand terms of the own-name campaign exist
    (ten_to_one brand_exact_terms, checked by ad_bids.keyword_allowed)."""
    return []


def google_row(d: dict, sku: str) -> list:
    name_head = short(d["name"])
    heads, descs, why = ad_copy.build(name_head, d.get("moq"))
    include = d["include"] and not why
    if d["include"] and why:
        d["reasons"].append(why)
    url = f"{d['url']}?utm_source=google&utm_medium=paid&utm_campaign={d['google'].lower()}&utm_content={d['store_id']}"
    return [d["store_id"], d["google"], "TRUE" if include else "FALSE", d["max_cpc"], d["target_cpa"],
            f"{short(d['name'], 60)} [{d['store_id']}]", url, "|".join(keywords(d["name"], sku)), "|".join(heads[:15]),
            "|".join(descs[:4]), "; ".join(d["reasons"]) or ("ok" if include else "ad text not allowed"), d.get("upi", "")]


def ad_text_of(d: dict) -> str:
    """The whole text of the ad the Ads script would build for this decision (headlines || descriptions): what the price watchdog validates
    and what its receipt fingerprints."""
    row = google_row(d, d["sku"])
    return row[8] + "||" + row[9]


def item_id(store_id: int, live_sku: str | None) -> str:
    """UPI contract section 6 (M12/M13b): the public item id is the LIVE Woo SKU verbatim, else the Woo product id. Same rule as
    envision_meta_pixel_content_id() and envision_gtag_item_id(); never read from scope or plan files. A missing (None) SKU is
    treated as empty (Codex PR604-R1-01)."""
    sku = "" if live_sku is None else str(live_sku)
    return sku if sku != "" else str(int(store_id))


def meta_row(d: dict, sku: str = "") -> list:
    # id must equal the pixel's content_id (envision-meta-pixel.php: SKU, else WooCommerce product id) so Meta
    # matches ViewContent/AddToCart/Purchase to catalogue items for retargeting. The id comes only from the live store read
    # (d["item_id"]); the sku argument is ignored for the id (M13b: scope-file SKUs were stale in case).
    on = d["include"]
    brand = d["name"].split()[0] if d["name"] else ""
    link = f"{d['url']}?utm_source=meta&utm_medium=paid&utm_campaign={(d['meta'] or 'm3').lower()}&utm_content={d['store_id']}"
    avail = "in stock" if d["stock"] and d["moq"] and int(d["stock"]) >= d["moq"] else "out of stock"
    price_inc = f"{d['unit_inc']:.2f} GBP" if d.get("live") else ""   # R44: the page's own printed incl-VAT unit figure, never price x 1.2
    return [d["item_id"], d["name"][:150], f"{d['name']}."[:5000], avail, "new",
            price_inc, link, d["image"], brand, "ads_on" if on else "ads_off", d["segment"], ""]


META_FEED_READ_DEADLINE_SECONDS = 300


def meta_feed_fetcher():
    """Stop starting extra page reads once the off-feed read budget expires."""
    deadline = time.monotonic() + META_FEED_READ_DEADLINE_SECONDS
    fetch = price_gate.make_fetcher()

    def read(url):
        if time.monotonic() >= deadline:
            raise TimeoutError("meta feed read deadline exceeded")
        return fetch(url)

    return read


def meta_feed_rows(decisions: list[dict], halted: bool, heartbeat_only: bool = False,
                   expected_count: int | None = None,
                   live_read: dict | None = None) -> tuple[list, dict, str]:
    """Build live rows or a verified off feed; unsafe replacements leave decisions unchanged.

    R22 exception: while Meta is halted no ad can serve, so ads_off + out of stock
    has no page-mismatch exposure. Before any unhalt, availability MUST match the
    live page; the non-halted live path derives it from stock and MOQ in meta_row.
    """
    live = [d for d in decisions if d.get("live") and d["image"]]
    candidates = [d for d in decisions if d.get("meta_candidate")]
    state = {"mode": "held", "candidates": len(candidates), "rows": 0, "unreadable": 0}
    if heartbeat_only:
        return [], state, ""
    if expected_count is not None and len(decisions) * 100 < expected_count * 98:
        return [], state, "meta_feed held: decisions cover less than 98% of universe"
    # live_read: this run's page-read counts. Unread pages would be deleted from the catalogue by a replacement.
    if not halted and live_read and live_read["unreadable"] * 10 > live_read["checked"]:
        state.update(candidates=live_read["checked"], unreadable=live_read["unreadable"])
        return [], state, "meta_feed held: more than 10% of advertised pages unreadable"
    if not halted and live:
        # A product with no UPI is not advertised, and not deleted from the catalogue either: it stays as an out-of-stock row.
        unknown = [dict(deepcopy(d), include=True, live=False) for d in candidates if not d.get("upi")]
        try:
            if unknown:
                price_gate.live_price_gate(unknown, meta_feed_fetcher(), require_upi=False)
        except Exception as exc:  # a failed read must not replace a deletion-enabled feed
            return [], state, f"meta_feed held: {type(exc).__name__}"
        off = [meta_row(dict(d, include=False, stock=0)) for d in unknown if d.get("live")]
        if (len(unknown) - len(off)) * 10 > len(candidates):   # the halted path's tolerance: one bad page must not freeze live prices
            return [], state, "meta_feed held: more than 10% of products with no UPI could not be kept as out of stock"
        rows = [meta_row(d) for d in live] + off
        return rows, {**state, "mode": "live", "candidates": len(rows), "rows": len(rows)}, ""
    copies = [dict(deepcopy(d), include=True, live=False) for d in candidates]
    try:
        checked = price_gate.live_price_gate(copies, meta_feed_fetcher(), require_upi=False)   # out-of-stock rows only
    except Exception as exc:  # a failed read must not replace a deletion-enabled feed
        return [], {**state, "unreadable": len(candidates)}, f"meta_feed held: {type(exc).__name__}"
    rows = [meta_row(dict(d, include=False, stock=0)) for d in copies if d.get("live")]
    state.update(rows=len(rows), unreadable=checked["unreadable"])
    if not rows or checked["unreadable"] * 10 > len(candidates):
        return [], state, "meta_feed held: zero rows or more than 10% unreadable candidates"
    return rows, {**state, "mode": "off"}, ""


# ---------- sheet ----------
def sheets():
    import google_sheets_io as gs  # noqa: PLC0415

    sheet_id = re.search(r"META_ID:\s*'([^']+)'", moq_sync.MOQ_GS.read_text(encoding="utf-8")).group(1)
    service, _sid, errors = gs.build_sheets_service("input", sheet_id)
    if not service:
        raise SystemExit("no sheets access: " + "; ".join(str(e) for e in errors)[:200])
    return service


TABS = ["google_control", "google_perf", "meta_feed", "chatgpt_pages", "decisions", "control_meta"]


def init_sheet(service, cfg: dict) -> str:
    body = {"properties": {"title": "Envision 48h ads control"}, "sheets": [{"properties": {"title": t}} for t in TABS]}
    sid = service.spreadsheets().create(body=body, fields="spreadsheetId").execute()["spreadsheetId"]
    cfg["spreadsheet_id"] = sid
    save_local_cfg({"spreadsheet_id": sid})   # account-specific: the git-ignored local file, never dyn_config.json
    return sid


PERF_MAX_AGE_HOURS = 3.0   # the in-account script rewrites google_perf hourly; older than this is not a spend figure


def read_perf(service, sid: str) -> dict[int, dict]:
    """The per-product numbers only; see read_perf_checked for the integrity verdict."""
    return read_perf_checked(service, sid)[0]


def read_perf_checked(service, sid: str, now: datetime | None = None, committed_through: str | None = None) -> tuple[dict[int, dict], str | None]:
    """Google's own numbers per product. Codex R3-F1: a product can have a group in more than one campaign, so clicks, cost,
    conversions and impressions are summed per store id and the average CPC is recomputed from the sums."""
    vals = service.spreadsheets().values().get(spreadsheetId=sid, range="google_perf!A1:K").execute().get("values", [])
    now = now or datetime.now(timezone.utc)
    problem = None
    if len(vals) < 2:
        return {}, "google_perf has no rows"
    head = vals[0]
    out: dict[int, dict] = {}
    for r in vals[1:]:
        if not r or not any(str(c).strip() for c in r):
            continue   # a wholly blank row is padding
        if not str(r[0]).isdigit():   # Codex FINAL P1: a malformed row is unknown spend, never silently skipped
            problem = problem or "google_perf has a row with no numeric store id"
            continue
        row = dict(zip(head, r))
        try:   # the Ads script stamps London time 'yyyy-MM-dd HH:mm'; read it as UTC and allow the one-hour offset (Codex R1)
            age = now - datetime.strptime(str(row.get("updated")), "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
            if not -timedelta(hours=1.5) <= age <= timedelta(hours=PERF_MAX_AGE_HOURS):
                problem = problem or "google_perf is stale or future-dated"
        except ValueError:
            problem = problem or "google_perf row has no readable updated stamp"
        if committed_through:   # the committed pre-seed spend is added on top, so Google's window must start after the day it covers
            ws = str(row.get("window_start") or "")
            expected_ws = (datetime.strptime(str(committed_through)[:10], "%Y-%m-%d") + timedelta(days=1)).strftime("%Y%m%d")
            if ws != expected_ws:   # Codex FINAL P2: exactly the day after the committed period; earlier counts spend twice, later (or future) drops accrued spend
                problem = problem or f"google_perf window_start is not the day after the committed pre-seed period ({expected_ws}): spend would be counted twice or missed"
        if any(num(row.get(k)) is None for k in ("clicks", "cost", "conversions", "impressions")):
            problem = problem or "google_perf has a cell that is not a number"
        agg = out.setdefault(int(r[0]), {"store_id": str(r[0]), "clicks": 0.0, "cost": 0.0, "conversions": 0.0, "impressions": 0.0,
                                         "cost_today": 0.0, "today_ok": True})
        ct = num(row.get("cost_today"))   # Google's own cost today (R47 daily cap); a missing column or cell makes today_ok False: the ledger producer then writes nothing
        if ct is None or ct < 0:
            agg["today_ok"] = False
        else:
            agg["cost_today"] += ct
        for k in ("clicks", "cost", "conversions", "impressions"):
            agg[k] += num(row.get(k)) or 0
    if not out:
        problem = problem or "google_perf has no accepted performance rows"
    for agg in out.values():
        agg["avg_cpc"] = round(agg["cost"] / agg["clicks"], 4) if agg["clicks"] else 0.0
    return out, problem


def ensure_tab(service, sid: str, tab: str) -> None:
    titles = {s["properties"]["title"] for s in service.spreadsheets().get(spreadsheetId=sid, fields="sheets.properties.title")
              .execute(num_retries=4).get("sheets", [])}
    if tab not in titles:
        service.spreadsheets().batchUpdate(spreadsheetId=sid, body={"requests": [{"addSheet": {"properties": {"title": tab}}}]}) \
            .execute(num_retries=4)


def google_stop_text(perf_ok: bool, s0: dict, t2o: dict) -> str:
    """Why Google must not run right now, in words the Ads script shows; empty means no engine-side reason to stop. Read by the in-account
    script through the control_meta tab (B19, Codex P1): the script halts the whole pilot on any text here, on a missing tab and on a stale stamp."""
    why: list[str] = []
    unarmed = t2o.get("armed") is False
    if unarmed:   # say so first and plainly, with the EUR limits and the committed pre-seed spend the founder will see in the Ads log
        why.append("not armed (no start date). EUR limits: ceiling %s (floor 75 or 10%% of counted margin), reservations %s, daily cap %s, product pause %s; billed before the pilot EUR %s"
                   % (t2o.get("ceiling_eur"), t2o.get("reservations"), t2o.get("daily_cap_eur"), t2o.get("entity_pause_eur"),
                      t2o.get("committed_pre_seed_eur")))
    if not perf_ok:
        why.append("Google performance could not be read cleanly")
    if s0.get("state") != "ok" and not (unarmed and s0.get("state") == "not_armed"):   # Codex B19P-R2-02: not_armed / not_started are not a go either
        why.append(f"S0 stop ({s0.get('state')}): committed EUR {s0.get('committed_eur') if s0.get('committed_eur') is not None else t2o.get('committed_pre_seed_eur')}")
    reasons = [str(r) for r in (t2o.get("global_halt") or []) if not unarmed or not str(r).startswith("not_armed")]
    halted = bool(reasons) or t2o.get("google_account") in (t2o.get("halted_accounts") or [])
    if halted:
        why.append("10-to-1 stop: " + "; ".join(r[:80] for r in (reasons or ["account halted"]))[:200])
    return " | ".join(why)


PUBLISH_IN_PROGRESS = "publish in progress"


def brand_total_eur(t2o: dict):
    """The euro-ledger reservation for the own-name campaign (R47): the campaign TOTAL budget it may carry. '' when the ledger has none (not armed,
    a config error): the Ads script reads a blank as 'no reservation' and keeps the brand campaign paused."""
    v = ((t2o or {}).get("reservations") or {}).get("own_name")
    return round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else ""


def brand_stop_text(t2o: dict) -> str:
    """Why the brand campaign alone must pause (no order tied to it at the pause spend, or its class has no room); empty = no brand-specific stop."""
    b = (t2o or {}).get("brand") or {}
    return str(b.get("reason") or "") if b.get("pause") else ""


def publish_heartbeat_only(service, sid: str, perf_ok: bool, s0: dict, t2o: dict) -> tuple[list[str], list[str]]:
    """Unarmed hourly run: write ONLY the control_meta tab (stop text, stamp, generation) so the Ads script reports why it halts. It can
    never publish a go: when the engine has no stop text the write is refused (a go needs a full --execute publish)."""
    stop_text = google_stop_text(perf_ok, s0, t2o)
    if not stop_text:
        return [], ["heartbeat-only refused: there is no stop text, so nothing to publish without --execute"]
    try:
        write_control_meta(service, sid, stop_text, "ok" if perf_ok else "unreadable", None, "heartbeat-only", brand_stop_text(t2o),
                           brand_total_eur(t2o), (t2o or {}).get("ceiling_eur") if (t2o or {}).get("ceiling_eur") is not None else "")
    except Exception as exc:  # noqa: BLE001 - type only
        return [], [f"sheet control_meta: {type(exc).__name__}"]
    return ["control_meta"], []


def write_control_meta(service, sid: str, stop: str, perf_read: str, now: datetime | None = None, generation: str | None = None,
                       brand_stop: str = "", brand_total: float | str = "", ceiling: float | str = "") -> None:
    ensure_tab(service, sid, "control_meta")
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    # the generation makes every publish distinguishable, so a reader can tell that the engine published between its two reads
    # brand_total_eur = the own-name campaign's ledger reservation (its total budget may not exceed it); ceiling_eur = the money ceiling (information)
    write_tab(service, sid, "control_meta", [["updated_utc", "stop", "perf_read", "generation", "brand_stop", "brand_total_eur", "ceiling_eur"],
                                              [stamp, stop, perf_read, generation or uuid.uuid4().hex[:12], brand_stop, brand_total, ceiling]])


def publish_control(service, sid: str, tabs: list[tuple[str, list[list]]], stop: str, perf_read: str,
                    now: datetime | None = None, brand_stop: str = "", brand_total: float | str = "",
                    ceiling: float | str = "") -> tuple[list[str], list[str]]:
    """Publish the control tabs so the Ads script can never act on a half-written generation (Codex B19P-01).
    1. The previous heartbeat is replaced by a stop ('publish in progress') BEFORE any control tab is touched; if that write fails
       nothing is published at all.
    2. The tabs are written; a failure stops the run and the stop stays in place, so a reader halts instead of trusting old all-clear.
    3. Only after every tab is written is the real heartbeat (with its stop text, possibly empty) written, with a new generation.
    4. Every google_control row carries this publish's generation (Codex B19P-R2-01), and the Ads script acts on a row only when its generation equals the
       heartbeat's: two overlapping publishers can never certify each other's rows, whichever finishes last.
    Returns (tabs written, errors)."""
    gen = uuid.uuid4().hex[:12]
    try:
        write_control_meta(service, sid, PUBLISH_IN_PROGRESS, perf_read, now, gen)
    except Exception as exc:  # noqa: BLE001 - type only
        return [], [f"sheet control_meta: {type(exc).__name__}"]
    written: list[str] = []
    errors: list[str] = []
    for tab, vals in tabs:
        if tab == "google_control" and vals:
            # Codex B19P-R3-01: a closing row ('#end' in store_id) carries the generation too, so a snapshot with zero product rows, or one a
            # second publisher has cleared and not yet refilled, is still recognisably complete or not: no trailer, no run
            width = len(vals[0])
            vals = ([list(vals[0]) + ["generation"]] + [list(r) + [gen] for r in vals[1:]]
                    + [["#end"] + [""] * (width - 1) + [gen]])
        try:
            write_tab(service, sid, tab, vals)
            written.append(tab)
        except Exception as exc:  # noqa: BLE001 - type only; a half-written tab is rewritten next run, and the stop stays meanwhile
            errors.append(f"sheet {tab}: {type(exc).__name__}")
            return written, errors
    try:
        write_control_meta(service, sid, stop, perf_read, now, gen, brand_stop, brand_total, ceiling)
        written.append("control_meta")
    except Exception as exc:  # noqa: BLE001 - type only; the stop text stays, which is the safe direction
        errors.append(f"sheet control_meta: {type(exc).__name__}")
    return written, errors


def write_tab(service, sid: str, tab: str, values: list[list]) -> None:
    service.spreadsheets().values().clear(spreadsheetId=sid, range=tab).execute()
    service.spreadsheets().values().update(spreadsheetId=sid, range=f"{tab}!A1", valueInputOption="RAW",
                                           body={"values": values}).execute()


# ---------- store tags (ChatGPT landing pages) ----------
def tag_updates(decisions: list[dict], pages: dict[int, dict], slugs: dict, tag_ids: dict[str, int]) -> list[dict]:
    """Tag changes for products in this run: an included product carries exactly its segment's ads-* tag, an excluded one none."""
    updates = []
    for d in decisions:
        have = pages[d["store_id"]]["tags"]
        keep = [t for t in have if t["slug"] not in slugs]
        want_slug = d["tag"] if d["include"] else None
        if want_slug and want_slug in tag_ids:
            keep = keep + [{"id": tag_ids[want_slug], "slug": want_slug}]
        if sorted(t["slug"] for t in have) != sorted(t["slug"] for t in keep):
            updates.append({"id": d["store_id"], "tags": [{"id": t["id"]} for t in keep]})
    return updates


def stray_tag_updates(tagged: list[dict], seen: set[int], slugs: dict) -> list[dict]:
    """Products carrying an ads-* tag but absent from this run: drop every ads-* tag, keep their other tags."""
    out = []
    for p in tagged:
        if int(p["id"]) in seen:
            continue
        keep = [t for t in p.get("tags", []) if t.get("slug") not in slugs]
        if len(keep) != len(p.get("tags", [])):
            out.append({"id": int(p["id"]), "tags": [{"id": t["id"]} for t in keep]})
    return out


def sync_tags(decisions: list[dict], pages: dict[int, dict], cfg: dict, execute: bool) -> dict:
    s, api = moq_sync.woo()
    slugs = {seg["tag"]: seg["tag_name"] for seg in cfg["segments"].values()}
    tag_ids: dict[str, int] = {}
    for slug, name in slugs.items():
        r = s.get(f"{api}/products/tags", params={"slug": slug}, timeout=60)
        r.raise_for_status()
        found = r.json()
        if found:
            tag_ids[slug] = found[0]["id"]
        elif execute:
            c = s.post(f"{api}/products/tags", json={"name": name, "slug": slug, "lang": "en"}, timeout=60)
            c.raise_for_status()
            tag_ids[slug] = c.json()["id"]
    updates = tag_updates(decisions, pages, slugs, tag_ids)
    # Products that left the universe (dropped from the list, held uncertified, unlaned) are not in `decisions`, so their
    # ads-* tag would otherwise stay and keep them on the ChatGPT landing pages: read each tag's members and strip strays.
    seen = {d["store_id"] for d in decisions}
    for slug, tid in tag_ids.items():
        page_no = 1
        while True:
            r = s.get(f"{api}/products", params={"tag": tid, "per_page": 100, "page": page_no, "status": "any",
                                                  "_fields": "id,tags"}, timeout=180)
            r.raise_for_status()
            batch = r.json()
            updates += stray_tag_updates(batch, seen, slugs)
            if len(batch) < 100:
                break
            page_no += 1
    failed: list[int] = []
    if execute and updates:
        for i in range(0, len(updates), 50):
            r = s.post(f"{api}/products/batch", json={"update": updates[i:i + 50]}, timeout=180)
            r.raise_for_status()
            # Codex R2-F1: a batch can return 200 with per-product errors; those products keep their old tags. They are
            # reported here and retried by the next hourly run, which recomputes the same updates from the live store.
            failed += [int(x.get("id") or 0) for x in (r.json() or {}).get("update", []) if isinstance(x, dict) and x.get("error")]
    purge = None
    if execute and updates:   # the landing pages are cached: purge as the pricing apply step does after its writes
        import live_ops  # noqa: PLC0415

        client = live_ops.live_theme_sync.client()
        try:
            purge = live_ops.purge(client)["verdict"]
        finally:
            client.close()
    return {"tag_changes": len(updates), "written": bool(execute and updates) and not failed, "failed": failed, "purge": purge,
            "tags": tag_ids}


# ---------- main ----------
def main() -> int:
    execute, init = "--execute" in sys.argv, "--init" in sys.argv
    heartbeat_only = "--heartbeat-only" in sys.argv   # unarmed hourly run: publishes ONLY a halting heartbeat (control_meta), never a go
    if execute and heartbeat_only:
        raise SystemExit("--execute and --heartbeat-only are mutually exclusive")
    cfg = load_cfg()
    moq_sync.moq_load_env()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    service = sheets() if (execute or cfg.get("spreadsheet_id")) else None
    if init and execute and not cfg.get("spreadsheet_id"):
        init_sheet(service, cfg)
    sid = cfg.get("spreadsheet_id")
    errors: list[str] = []
    perf_ok = bool(service and sid)
    try:
        perf, perf_problem = read_perf_checked(service, sid, committed_through=(cfg.get("ten_to_one") or {}).get("committed_through")) if (service and sid) else ({}, None)
        if perf_problem:   # stale, empty or malformed spend data is not zero spend: S0 and the 10-to-1 stop read it as unknown
            perf_ok = False
            errors.append(f"google_perf: {perf_problem}")
    except Exception as exc:  # noqa: BLE001 - type only; S0 treats an unreadable cost as unknown and fails closed
        perf, perf_ok = {}, False
        errors.append(f"google_perf read: {type(exc).__name__}")
    if execute or heartbeat_only:   # R47: the order ledger is produced here from Google's own cost and the store-order record. Any failure REMOVES the old file (a fresh old ledger must never stand in for unknown spend)
        led_problem = ledger_producer.refresh(HERE / "return_ledger.json", HERE / "store_orders.json", perf if perf_ok else None,
                                              {**ten_to_one.DEFAULTS, **(cfg.get("ten_to_one") or {})}, datetime.now(timezone.utc))
        if led_problem:
            errors.append(f"return_ledger: {led_problem}")
    allowed, known, list_name = ad_list(cfg)
    uni = universe(allowed, known)
    uni, new_pages, held_uncertified = certification_gate(uni, allowed, known, certified_ids(cfg))
    plans = latest_plan_rows(cfg["plan_max_age_hours"])
    pages = store_read(sorted(uni))
    pe = cfg.get("paid_eligibility") or {}
    pre_ledger = ten_to_one.load_ledger(HERE / "return_ledger.json")
    cfg["_class_stats"] = ad_bids.class_stats((pre_ledger or {}).get("orders"), perf, datetime.now(timezone.utc))
    cfg["_paid_eligible"] = ad_bids.load_paid_eligibility(pe.get("top_csv"), pe.get("risky_csv")) if pe.get("top_csv") and pe.get("risky_csv") else {}
    decisions = [decide(i, pages[i], plans.get(i, {}), perf, cfg) for i in sorted(uni) if i in pages]
    upi_state = attach_upi(decisions, pages)   # heartbeat runs too: the price gate needs it for the watchdog's candidates
    # R44 (founder, 3 Dec 2026): the ads carry the price the LIVE store page prints, read now; no stored copy anywhere. A page that cannot be
    # read, or disagrees with the store record, does not advertise. The watchdog's hold list and (once armed) its heartbeat gate come first.
    now_utc = datetime.now(timezone.utc)
    hold_state = price_gate.apply_price_holds(decisions, HERE / price_gate.HOLD_NAME)
    live_gate = price_gate.live_price_gate(decisions, price_gate.make_fetcher())
    # the products this run would advertise go to the watchdog first; the watchdog's receipt must cover a product before it may advertise
    cand_err = price_gate.write_candidates(decisions, HERE, now_utc, ad_text_of)
    wd_state = price_gate.watchdog_gate(decisions, price_gate.is_armed(HERE, cfg), HERE / price_gate.WATCHDOG_NAME, now_utc,
                                         ad_text_of)
    wd_state["candidates_write_error"] = cand_err
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    t2o_cfg = {**ten_to_one.DEFAULTS, **(cfg.get("ten_to_one") or {})}   # the seed and the committed pre-seed spend live here only
    pilot = {**(cfg.get("pilot") or {}), "cap_eur": t2o_cfg["seed_total_eur"], "other_committed_eur": t2o_cfg["committed_pre_seed_eur"]}
    s0 = s0_stop.s0_check(pilot, sum(p["cost"] for p in perf.values()) if perf_ok else None,
                          datetime.now(timezone.utc))
    s0_included_before = s0_stop.apply_s0(decisions, s0)
    # R14 (founder, 2 Dec 2026): 10 pennies back for every penny spent. Reduces what is advertised, never enables anything.
    t2o = ten_to_one.evaluate(cfg.get("ten_to_one"), ten_to_one.load_ledger(HERE / "return_ledger.json"),
                              sum(p["cost"] for p in perf.values()) if perf_ok else None, perf, datetime.now(timezone.utc),
                              crm_brand=ten_to_one.load_qualified_brand(HERE / "qualified_brand.json", datetime.now(timezone.utc)))
    t2o_included_before = ten_to_one.apply_to_decisions(decisions, t2o)
    g_head = ["store_id", "campaign", "include", "max_cpc", "target_cpa", "ad_group", "final_url", "keywords", "headlines",
              "descriptions", "reason", "upi"]
    m_head = ["id", "title", "description", "availability", "condition", "price", "link", "image_link", "brand",
              "custom_label_0", "custom_label_1", "custom_label_2"]
    google = [g_head] + [google_row(d, d["sku"]) for d in decisions]
    meta_rows, meta_state, meta_error = meta_feed_rows(decisions, ten_to_one.meta_halted(t2o), heartbeat_only,
                                                       expected_count=len(uni), live_read=live_gate)
    meta = [m_head] + meta_rows
    if meta_error:
        meta_state["held_reason"] = meta_error
    chat = [["segment", "chatgpt_campaign", "landing_page", "products_on", "action", "updated"]]
    for seg, sc in cfg["segments"].items():
        n = sum(d["include"] and d["segment"] == seg for d in decisions)
        chat.append([seg, sc["chatgpt"], f"{SITE}/product-tag/{sc['tag']}/?utm_source=chatgpt&utm_medium=paid&utm_campaign="
                     f"{sc['chatgpt'].lower()}", n, "run" if n else "PAUSE: no product qualifies", ts])
    dec = [["store_id", "include", "segment", "name", "price_ex", "moq", "stock", "route", "contribution", "target_cpa",
            "max_cpc", "monthly_sold", "units_30d", "rank_drops_30", "google_clicks", "google_cost", "reasons", "updated", "upi"]]
    dec += [[d["store_id"], d["include"], d["segment"], d["name"], d["price_ex"], d["moq"], d["stock"], d["route"],
             d["contribution"], d["target_cpa"], d["max_cpc"], d["demand"]["monthly_sold"], d["demand"]["units_30d"],
             d["demand"]["rank_drops_30"], d["google_perf"]["clicks"], d["google_perf"]["cost"], "; ".join(d["reasons"]), ts, d.get("upi", "")]
            for d in decisions]
    # Publish the spend-bearing outputs first (the Google and Meta tabs), then the landing-page tags. A failure part-way is
    # recorded (type only) and makes the run exit 1; the next hourly run recomputes and rewrites everything.
    sheet_written: list[str] = []
    if execute and sid and service:
        # The heartbeat is invalidated first and rewritten last (publish_control): a dead engine, a failed Google login or a half-written
        # publish makes the Ads script halt the whole pilot instead of acting on old or partial control rows.
        sheet_written, publish_errors = publish_control(
            service, sid, [("google_control", google)] + ([("meta_feed", meta)] if meta_rows else [])
            + [("chatgpt_pages", chat), ("decisions", dec)],
            google_stop_text(perf_ok, s0, t2o), "ok" if perf_ok else "unreadable", brand_stop=brand_stop_text(t2o),
            brand_total=brand_total_eur(t2o), ceiling=t2o.get("ceiling_eur") if t2o.get("ceiling_eur") is not None else "")
        errors += publish_errors
    elif heartbeat_only and sid and service:
        # While unarmed the Ads script must still see WHY it halts, not a missing tab. This writes the control_meta tab only (stop text,
        # stamp, generation); it can never publish a go: it is refused when the engine has no stop text to publish.
        sheet_written, hb_errors = publish_heartbeat_only(service, sid, perf_ok, s0, t2o)
        errors += hb_errors
    try:
        tags = sync_tags(decisions, pages, cfg, execute)
    except Exception as exc:  # noqa: BLE001 - type only
        tags = {"error": type(exc).__name__}
        errors.append(f"tags: {type(exc).__name__}")
    if tags.get("failed"):
        errors.append(f"tags: {len(tags['failed'])} product updates rejected by the store")
    out = HERE / "runs"
    out.mkdir(exist_ok=True)
    reasons: dict[str, int] = {}
    for d in decisions:
        for r in d["reasons"]:
            key = re.sub(r"[\d.]+", "#", r.split(":")[0])[:60]
            reasons[key] = reasons.get(key, 0) + 1
    would = sum(1 for d in decisions if [r for r in d["reasons"] if "not cleared" not in r] == [])
    receipt = {"utc": stamp, "execute": execute, "heartbeat_only": heartbeat_only, "ad_list": list_name, "ad_list_n": len(allowed or ()), "new_pages": len(new_pages), "new_pages_certified": len(new_pages) - len(held_uncertified), "new_pages_held_uncertified": len(held_uncertified), "universe": len(uni), "pages": len(pages), "included": sum(d["include"] for d in decisions),
               "included_if_routes_cleared": would, "by_segment": {s: sum(d["include"] and d["segment"] == s for d in decisions)
                                                                 for s in cfg["segments"]},
               "reasons": dict(sorted(reasons.items(), key=lambda kv: -kv[1])), "tags": tags, "sheet": sid,
               "sheet_written": sheet_written, "errors": errors, "meta_feed": meta_state, "upi": upi_state,
               "s0": {**s0, "included_before_stop": s0_included_before},
               "ten_to_one": {**t2o, "included_before_controller": t2o_included_before},
               "live_price": {**live_gate, "holds": hold_state, "watchdog": wd_state}}
    (out / f"engine_{stamp}.json").write_text(json.dumps({"receipt": receipt, "decisions": decisions}, indent=1, default=str),
                                              encoding="utf-8")
    print(json.dumps(receipt, default=str)[:1500])
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
