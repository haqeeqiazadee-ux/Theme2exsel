"""One-off (founder 2026-11-10): put FMS-backed products on "ask for a quote" (store price removed) when the Set Prices rule cannot
price them yet:
  - no Amazon UK listing known ("Strict: enquiry only"), or
  - priced today below the FMS real cost before delivery ("find the latest prices from FMS, otherwise put them on ask for a quote");
    these are priced again by the Set Prices run when it can.
Inputs: price_vs_cost.json (live store + today's FMS, same hour). Only regular_price and sale_price are written, both emptied.
The 16 Set Prices products, hidden and private products are never in the input.

  python hold_quote.py --self-test
  python hold_quote.py plan
  python hold_quote.py apply --stamp <backup>      canary 10, then batches of 50; rollback file first
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, "C:/q/icqa/fms_sync")
import hide_stock as hs  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")
ALLOWED = {"id", "regular_price", "sale_price"}
MAX_INPUT_AGE_H = 3


def to_hold(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        if r.get("price") in (None, ""):
            continue                                   # no store price already
        loss = r.get("gp_unit") is not None and Decimal(r["gp_unit"]) <= 0
        if not r["amazon"] or loss:
            out.append({"id": int(r["id"]), "sku": r["sku"], "why": "no Amazon listing" if not r["amazon"] else "below FMS real cost"})
    return out


def assert_allowed(payload: dict[str, Any]) -> None:
    if set(payload) != {"update"}:
        raise SystemExit("refused: only batch updates are sent")
    for item in payload["update"]:
        if set(item) != ALLOWED or item["regular_price"] != "" or item["sale_price"] != "":
            raise SystemExit("refused: this script only empties regular_price and sale_price")


def read_back_failures(chunk: list[dict[str, Any]], products: list[dict[str, Any]]) -> list[int]:
    got = {int(p["id"]): p for p in products}
    return [u["id"] for u in chunk if u["id"] not in got or str(got[u["id"]].get("regular_price") or "") != ""
            or str(got[u["id"]].get("sale_price") or "") != ""]


def run_plan() -> int:
    src = OUT / "price_vs_cost.json"
    age_h = (time.time() - src.stat().st_mtime) / 3600
    hold = to_hold(json.loads(src.read_text(encoding="utf-8")))
    plan = {"generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "input": str(src), "input_age_h": round(age_h, 2),
            "hold": hold, "hash": hashlib.sha256(json.dumps(hold, sort_keys=True).encode()).hexdigest()}
    (OUT / "hold_plan.json").write_text(json.dumps(plan), encoding="utf-8")
    why = {}
    for h in hold:
        why[h["why"]] = why.get(h["why"], 0) + 1
    print(json.dumps({"step": "hold_quote", "mode": "plan", "hold": len(hold), "by_reason": why, "input_age_h": plan["input_age_h"], "hash": plan["hash"][:12]}))
    return 0 if age_h <= MAX_INPUT_AGE_H else 1


def write_batch(session: Any, api: str, chunk: list[dict[str, Any]]) -> list[int]:
    payload = {"update": chunk}
    assert_allowed(payload)
    try:
        session.post(f"{api}/products/batch", json=payload, timeout=420).raise_for_status()
    except Exception as exc:  # noqa: BLE001 - a timeout may still have written: the read-back decides
        print(f"batch post {type(exc).__name__}; reading back", file=sys.stderr)
        time.sleep(20)
    back = session.get(f"{api}/products", params={"include": ",".join(str(u["id"]) for u in chunk), "per_page": 100, "status": "any",
                                                  "_fields": "id,regular_price,sale_price"}, timeout=180)
    back.raise_for_status()
    return read_back_failures(chunk, back.json())


def run_apply(stamp: str) -> int:
    hs.moq_sync.moq_load_env()
    plan = json.loads((OUT / "hold_plan.json").read_text(encoding="utf-8"))
    refused = []
    if plan["input_age_h"] > MAX_INPUT_AGE_H:
        refused.append("input older than 3 h")
    if hashlib.sha256(json.dumps(plan["hold"], sort_keys=True).encode()).hexdigest() != plan["hash"]:
        refused.append("plan edited")
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        if not live_ops.backup_verified(client, stamp):
            refused.append("no verified backup under --stamp")
        if refused:
            print(json.dumps({"step": "hold_quote", "mode": "apply", "refused": refused}))
            return 2
        session, api = hs.moq_sync.woo()
        ids = [h["id"] for h in plan["hold"]]
        previous = {}
        for i in range(0, len(ids), 100):          # the prices as they are right now, for the rollback
            r = session.get(f"{api}/products", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100, "status": "any",
                                                       "_fields": "id,status,regular_price,sale_price"}, timeout=180)
            r.raise_for_status()
            previous |= {str(p["id"]): {"status": p.get("status"), "regular_price": p.get("regular_price"), "sale_price": p.get("sale_price")} for p in r.json()}
        (OUT / f"rollback_hold_{stamp}.json").write_text(json.dumps({"stamp": stamp, "previous": previous}), encoding="utf-8")
        updates = [{"id": i, "regular_price": "", "sale_price": ""} for i in ids
                   if previous.get(str(i), {}).get("status") == "publish" and previous[str(i)].get("regular_price")]
        now = datetime.now(timezone.utc)
        receipt = {"step": "hold_quote", "mode": "apply", "backup": stamp, "plan_hash": plan["hash"][:12], "planned": len(updates), "written": 0,
                   "failed": [], "started_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
        path = OUT / f"hold_receipt_{now.strftime('%Y%m%dT%H%M%SZ')}.json"
        bad = write_batch(session, api, updates[:10])
        receipt |= {"canary_failed": bad}
        path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
        if bad:
            print(json.dumps(receipt))
            return 1
        receipt["written"] = 10
        for i in range(10, len(updates), 50):
            chunk = updates[i:i + 50]
            failed = write_batch(session, api, chunk)
            if failed:
                time.sleep(10)
                failed = write_batch(session, api, [u for u in chunk if u["id"] in failed])
            receipt["failed"] += failed
            receipt["written"] += len(chunk) - len(failed)
            path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
            if len(receipt["failed"]) > 50:
                receipt["stopped"] = "over 50 read-back failures"
                break
        receipt["purge"] = live_ops.purge(client)["verdict"]
        receipt["finished_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    finally:
        client.close()
    print(json.dumps({k: (v if k != "failed" else len(v)) for k, v in receipt.items()}))
    return 0 if not receipt["failed"] and receipt.get("purge") == "PASS" and "stopped" not in receipt else 1


def self_test() -> int:
    rows = [{"id": 1, "sku": "A", "price": "10", "gp_unit": "2", "amazon": True}, {"id": 2, "sku": "B", "price": "10", "gp_unit": "-1", "amazon": True},
            {"id": 3, "sku": "C", "price": "10", "gp_unit": "3", "amazon": False}, {"id": 4, "sku": "D", "price": None, "amazon": False},
            {"id": 5, "sku": "E", "price": "10", "gp_unit": "0", "amazon": True}]
    checks = {"selects_loss_and_no_amazon": [h["id"] for h in to_hold(rows)] == [2, 3, 5],
              "reasons": [h["why"] for h in to_hold(rows)] == ["below FMS real cost", "no Amazon listing", "below FMS real cost"]}
    assert_allowed({"update": [{"id": 1, "regular_price": "", "sale_price": ""}]})
    for bad in ({"id": 1, "regular_price": "5", "sale_price": ""}, {"id": 1, "regular_price": "", "sale_price": "", "status": "private"}, {"id": 1, "regular_price": ""}):
        try:
            assert_allowed({"update": [bad]})
            checks[f"refuses_{sorted(bad)}"] = False
        except SystemExit:
            checks[f"refuses_{sorted(bad)}"] = True
    checks["read_back"] = read_back_failures([{"id": 1}, {"id": 2}], [{"id": 1, "regular_price": "", "sale_price": ""}, {"id": 2, "regular_price": "9.99"}]) == [2]
    failed = [k for k, v in checks.items() if v is not True]
    print(json.dumps({"self_test": "PASS" if not failed else "FAIL", "checks": len(checks), "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", choices=("plan", "apply"))
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--stamp")
    a = ap.parse_args()
    sys.exit(self_test() if a.self_test else run_plan() if a.mode == "plan" else run_apply(a.stamp))
