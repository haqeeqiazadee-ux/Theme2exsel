"""Founder 2026-11-10: every published product except the 16 Set Prices products goes to "Ask for a quote" (store price emptied).
Same write rules as hold_quote.py (only regular_price and sale_price, both emptied; canary 10, batches of 50, read-back, rollback first).

  python hold_all.py plan
  python hold_all.py apply --stamp <backup>
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "C:/q/icqa/fms_sync")
import hide_stock as hs  # noqa: E402
import hold_quote as hq  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")
KEEP = set("U7-Pro,USW-Lite-8-PoE,USW-24-PoE,OC200,WD80EFPX,ST8000VN004,MZ-V9P2T0BW,CT32G48C40U5,100-100000910WOF,100-100001084WOF,"
           "100-100000719WOF,100-100001405WOF,100-100000927BOX,952-000085,BX8071514500,U6+".upper().split(","))
KEEP_IDS = {82370, 111265, 53215, 75013, 82914, 72382, 111308, 79676, 59819, 59823, 67150, 73863, 52910, 67224, 81723, 81847}


def kept(p):
    return (p.get("sku") or "").strip().upper() in KEEP or int(p["id"]) in KEEP_IDS


def listing(session, api):
    page, rows = 1, []
    while True:
        r = session.get(f"{api}/products", params={"status": "publish", "per_page": 100, "page": page,
                                                   "_fields": "id,sku,type,status,regular_price,sale_price"}, timeout=180)
        r.raise_for_status()
        got = r.json()
        rows += got
        if len(got) < 100:
            return rows
        page += 1


def plan() -> int:
    hs.moq_sync.moq_load_env()
    session, api = hs.moq_sync.woo()
    rows = listing(session, api)
    keep_rows = [p for p in rows if kept(p)]
    hold = [{"id": int(p["id"]), "sku": p.get("sku") or ""} for p in rows
            if not kept(p) and p.get("type") == "simple" and (p.get("regular_price") or p.get("sale_price"))]
    other = [int(p["id"]) for p in rows if p.get("type") != "simple" and not kept(p)]
    (OUT / "hold_all_plan.json").write_text(json.dumps({"generated_utc": datetime.now(timezone.utc).isoformat(), "hold": hold,
                                                         "non_simple": other}), encoding="utf-8")
    print(json.dumps({"published": len(rows), "kept_16_found": len(keep_rows), "to_hold": len(hold), "already_no_price": len(rows) - len(keep_rows) - len(hold) - len(other),
                      "non_simple": len(other)}))
    return 0 if len(keep_rows) == 16 else 1


def apply(stamp: str) -> int:
    hs.moq_sync.moq_load_env()
    data = json.loads((OUT / "hold_all_plan.json").read_text(encoding="utf-8"))
    if any(kept(h) for h in data["hold"]):
        raise SystemExit("refused: a protected product is in the plan")
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        if not live_ops.backup_verified(client, stamp):
            print(json.dumps({"refused": "no verified backup"}))
            return 2
        session, api = hs.moq_sync.woo()
        ids = [h["id"] for h in data["hold"]]
        prev = {}
        for i in range(0, len(ids), 100):
            r = session.get(f"{api}/products", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100, "status": "any",
                                                       "_fields": "id,sku,status,regular_price,sale_price"}, timeout=180)
            r.raise_for_status()
            prev |= {str(p["id"]): p for p in r.json()}
        (OUT / f"rollback_hold_all_{stamp}.json").write_text(json.dumps(prev), encoding="utf-8")
        ups = [{"id": i, "regular_price": "", "sale_price": ""} for i in ids
               if prev.get(str(i), {}).get("status") == "publish" and not kept(prev[str(i)])]
        bad = hq.write_batch(session, api, ups[:10])
        written, failed = (0, bad) if bad else (10, [])
        if not bad:
            for i in range(10, len(ups), 50):
                chunk = ups[i:i + 50]
                f = hq.write_batch(session, api, chunk)
                if f:
                    f = hq.write_batch(session, api, [u for u in chunk if u["id"] in f])
                failed += f
                written += len(chunk) - len(f)
                if len(failed) > 50:
                    break
        purge = live_ops.purge(client)["verdict"]
    finally:
        client.close()
    rec = {"step": "hold_all", "planned": len(ups), "written": written, "failed": len(failed), "purge": purge}
    (OUT / f"hold_all_receipt_{stamp}.json").write_text(json.dumps(rec | {"failed_ids": failed}), encoding="utf-8")
    print(json.dumps(rec))
    return 0 if not failed and purge == "PASS" else 1


if __name__ == "__main__":
    mode = sys.argv[1]
    sys.exit(plan() if mode == "plan" else apply(sys.argv[sys.argv.index("--stamp") + 1]))
