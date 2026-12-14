"""Store package weight (kg) and dimensions (cm) from the founder's Keepa export, ONLY for FMS-backed Amazon-listed products whose store
weight is empty (DHL cannot quote without it). Never overwrites an existing weight or dimension. Allow-list: weight, dimensions.
Rollback file first, canary 10, read-back per batch.

  python fill_sizes.py plan
  python fill_sizes.py apply --stamp <backup>
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "C:/q/icqa/fms_sync")
import hide_stock as hs  # noqa: E402
import price_catalogue as pc  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")


def plan() -> int:
    hs.moq_sync.moq_load_env()
    session, api = hs.moq_sync.woo()
    sizes = json.loads((OUT / "export_sizes.json").read_text(encoding="utf-8"))
    cov = pc.coverage()
    stock = {r["id"] for r in json.loads((OUT / "plan.json").read_text(encoding="utf-8"))["rows"] if r["cls"] == "stock"}
    ids = sorted(pid for pid in stock if cov.get(pid, {}).get("asins"))
    updates, prev = [], {}
    for i in range(0, len(ids), 100):
        r = session.get(f"{api}/products", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100, "status": "any",
                                                   "_fields": "id,status,weight,dimensions"}, timeout=180)
        r.raise_for_status()
        for p in r.json():
            if p.get("status") != "publish" or hs.sps.to_float(p.get("weight")):
                continue
            size = next((sizes[a] for a in cov[int(p["id"])]["asins"] if a in sizes), None)
            if not size:
                continue
            up = {"id": int(p["id"]), "weight": f"{size['weight_kg']:g}"}
            d = p.get("dimensions") or {}
            if size["dims_cm"] and not any(hs.sps.to_float(d.get(k)) for k in ("length", "width", "height")):
                up["dimensions"] = {k: f"{v:g}" for k, v in zip(("length", "width", "height"), size["dims_cm"])}
            updates.append(up)
            prev[str(p["id"])] = {"weight": p.get("weight"), "dimensions": d}
    (OUT / "sizes_plan.json").write_text(json.dumps({"updates": updates, "previous": prev}), encoding="utf-8")
    print(json.dumps({"step": "fill_sizes", "mode": "plan", "candidates": len(ids), "updates": len(updates),
                      "with_dimensions": sum("dimensions" in u for u in updates)}))
    return 0


def check(chunk, back):
    got = {int(p["id"]): p for p in back}
    bad = []
    for u in chunk:
        p = got.get(u["id"])
        ok = p is not None and abs((hs.sps.to_float(p.get("weight")) or 0) - float(u["weight"])) < 1e-6
        if ok and "dimensions" in u:
            ok = all(abs((hs.sps.to_float((p.get("dimensions") or {}).get(k)) or 0) - float(v)) < 1e-6 for k, v in u["dimensions"].items())
        if not ok:
            bad.append(u["id"])
    return bad


def apply(stamp: str) -> int:
    hs.moq_sync.moq_load_env()
    data = json.loads((OUT / "sizes_plan.json").read_text(encoding="utf-8"))
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        if not live_ops.backup_verified(client, stamp):
            print(json.dumps({"refused": "no verified backup"}))
            return 2
        (OUT / f"rollback_sizes_{stamp}.json").write_text(json.dumps(data["previous"]), encoding="utf-8")
        session, api = hs.moq_sync.woo()
        ups, written, failed = data["updates"], 0, []
        for i, size in [(0, 10)] + [(j, 50) for j in range(10, len(ups), 50)]:
            chunk = ups[i:i + size]
            if not chunk:
                continue
            if any(set(u) - {"id", "weight", "dimensions"} for u in chunk):
                raise SystemExit("refused: only weight and dimensions")
            try:
                session.post(f"{api}/products/batch", json={"update": chunk}, timeout=420).raise_for_status()
            except Exception as exc:  # noqa: BLE001
                print(f"post {type(exc).__name__}", file=sys.stderr)
                time.sleep(20)
            back = session.get(f"{api}/products", params={"include": ",".join(str(u["id"]) for u in chunk), "per_page": 100, "status": "any",
                                                          "_fields": "id,weight,dimensions"}, timeout=180).json()
            bad = check(chunk, back)
            failed += bad
            written += len(chunk) - len(bad)
            if i == 0 and bad:
                break
        purge = live_ops.purge(client)["verdict"]
    finally:
        client.close()
    print(json.dumps({"step": "fill_sizes", "mode": "apply", "planned": len(ups), "written": written, "failed": len(failed), "purge": purge}))
    return 0 if not failed and purge == "PASS" else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("plan", "apply"))
    ap.add_argument("--stamp")
    a = ap.parse_args()
    sys.exit(plan() if a.mode == "plan" else apply(a.stamp))
