"""Paced Keepa weight filler for pages fill_weights.py left without a weight (outside the repo). Run through via_uk.py.

fill_weights.py reads one ASIN at a time inside a single run and the Keepa token pool runs dry part-way, so later pages
get no package weight. This reads the newest weights_*.json receipt, takes its "no Keepa package weight" rows, asks
Keepa for up to 10 ASINs per request (UK domain, no offers), waits for tokens to refill between requests, and writes
weight + dimensions only to pages whose store weight is still empty, reading each back.

    via_uk.py fill_weights_slow.py [--execute]

Receipt weights_slow_<stamp>.json; one line out. The Keepa key is never printed.
"""
import glob
import json
import os
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
sys.path.insert(0, "E:/t2x-env/moq-run/scripts/oneshot")
import moq_sync  # noqa: E402
import keepa_system as ks  # noqa: E402

HERE = Path(__file__).absolute().parent
PER_CALL = 10
MIN_TOKENS = PER_CALL + 2
MAX_WAIT_S = 30 * 60


def keepa_batch(asins: list[str]) -> tuple[dict, int | None]:
    url = "https://api.keepa.com/product?" + urllib.parse.urlencode({"key": ks._key(), "domain": 2, "asin": ",".join(asins)})
    body = ks.http_json(url, timeout=120)
    return {p.get("asin"): p for p in body.get("products") or []}, body.get("tokensLeft")


def main() -> int:
    execute = "--execute" in sys.argv
    moq_sync.moq_load_env()
    ks._load_env()
    last = sorted(glob.glob(str(HERE / "weights_2*.json")), key=os.path.getmtime)[-1]
    todo = [r for r in json.loads(Path(last).read_text(encoding="utf-8"))["rows"] if r.get("skipped") and r.get("asin")]
    sys.path.insert(0, "C:/q/m360_t0t2")
    import stash_guard  # noqa: PLC0415  (check-before-fetch: never pay Keepa tokens for a weight this PC already holds)
    local = {}
    for r in todo:   # rows whose weight this PC already holds are written from that copy, with no Keepa call
        g0, d0, _src = stash_guard.keepa_package(r["asin"])
        if g0:
            local[r["asin"]] = {"asin": r["asin"], "packageWeight": g0} | (
                dict(zip(("packageLength", "packageWidth", "packageHeight"), d0)) if d0 else {})
    todo = [r for r in todo if r["asin"] in local or stash_guard.keepa_package(r["asin"])[2] != "held_no_weight"]
    todo = [r for r in todo if r["asin"] in local] + [r for r in todo if r["asin"] not in local]
    s, api = moq_sync.woo()
    out, waited = [], 0
    for i in range(0, len(todo), PER_CALL):
        chunk = todo[i:i + PER_CALL]
        remote = [r["asin"] for r in chunk if r["asin"] not in local]
        got, left = {a: local[a] for a in (r["asin"] for r in chunk) if a in local}, None
        while remote:
            try:
                fetched, left = keepa_batch(remote)
                got |= fetched
                break
            except Exception as exc:  # noqa: BLE001  (429 = no tokens: wait for the refill)
                if waited >= MAX_WAIT_S:
                    raise SystemExit(f"Keepa still refusing after {waited} s: {type(exc).__name__}")
                time.sleep(60)
                waited += 60
        for r in chunk:
            p = got.get(r["asin"]) or {}
            g = p.get("packageWeight") or 0
            dims = [p.get(k) or 0 for k in ("packageLength", "packageWidth", "packageHeight")]
            row = {"store_id": r["store_id"], "asin": r["asin"], "weight_g": g, "dims_mm": dims}
            if g and g > 0:
                body = {"weight": f"{g / 1000:.3f}".rstrip("0").rstrip(".")}
                if all(d > 0 for d in dims):
                    body["dimensions"] = {"length": f"{dims[0] / 10:.1f}", "width": f"{dims[1] / 10:.1f}", "height": f"{dims[2] / 10:.1f}"}
                row["write"] = body
                if execute:
                    cur = s.get(f"{api}/products/{r['store_id']}", params={"_fields": "id,weight"}, timeout=60).json()
                    if str(cur.get("weight") or "").strip():
                        row["skipped"] = "store already has a weight"
                    else:
                        s.put(f"{api}/products/{r['store_id']}", json=body, timeout=60).raise_for_status()
                        back = s.get(f"{api}/products/{r['store_id']}", params={"_fields": "id,weight"}, timeout=60).json()
                        row["read_back_ok"] = back.get("weight") == body["weight"]
                    time.sleep(0.6)   # stay far below the store firewall's 240 requests/min
            else:
                row["skipped"] = "Keepa has no package weight for this ASIN"
            out.append(row)
        if remote and i + PER_CALL < len(todo):
            # pace: ~10 tokens per 3 minutes, so the hourly Set Prices refresh keeps its Keepa budget
            time.sleep(300 if (left is not None and left < MIN_TOKENS) else 180)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (HERE / f"weights_slow_{stamp}.json").write_text(json.dumps({"execute": execute, "from": Path(last).name, "rows": out}, indent=1),
                                                    encoding="utf-8")
    print(json.dumps({"execute": execute, "rows": len(out), "written": sum(1 for r in out if r.get("read_back_ok")),
                      "read_back_failures": [r["store_id"] for r in out if r.get("read_back_ok") is False],
                      "no_keepa_weight": sum(1 for r in out if r.get("skipped", "").startswith("Keepa"))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
