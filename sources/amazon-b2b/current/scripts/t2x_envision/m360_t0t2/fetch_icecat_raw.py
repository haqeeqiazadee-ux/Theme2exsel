"""Fetch the full Icecat product JSON (licensed account, api_token + content_token) for the UK T3 products not yet built.
Reuses the repo's roadmap/phase1/icecat_import_loop.fetch_icecat. Saves icecat_raw/<product_key>.json (hits and misses),
one line out.

    python fetch_icecat_raw.py [--limit N] [--brands Canon,Seagate]

UPI B3 (30 Nov 2026): every queue row is resolved through the UPI first (research_identity.py). Only RESOLVED products are
fetched or saved; the rest are held (upi_held_icecat_fetch.json) and AMBIGUOUS / CONFLICT / UNKNOWN are filed in the
UPI proposal inbox. The payload carries product_key and keeps the EAN. A file saved before B3 under the EAN
(icecat_raw/<ean>.json) still counts as already fetched, so nothing is bought twice.
"""
import json
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path("C:/Users/PC/Projects/amazon-dropship-scoring")
HERE = Path(__file__).absolute().parent
OUT = HERE / "icecat_raw"
sys.path.insert(0, str(HERE))
import research_identity as ri  # noqa: E402


def main(resolver=None) -> int:
    args = sys.argv[1:]
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else 0
    brands = set(args[args.index("--brands") + 1].lower().split(",")) if "--brands" in args else None
    rem = json.loads((HERE / os.environ.get("QUEUE_FILE", "t3_uk_remaining.json")).read_text(encoding="utf-8"))
    if brands:
        rem = [r for r in rem if (r.get("brand") or "").lower() in brands]
    resolved, held = ri.split(rem, resolver)
    receipt = ri.hold(held, HERE / "upi_held_icecat_fetch.json", "icecat-fetch")
    OUT.mkdir(exist_ok=True)
    import stash_guard  # check-before-fetch (founder 2026-11-26): data held anywhere on this PC is never fetched again
    todo, reused = [], 0
    for r, key in resolved:
        if ri.saved(OUT, r, key):
            continue
        payload, src = stash_guard.icecat(r["ean"], r.get("gtins") or (), r.get("asin") or "", product_key=key)
        if payload:
            ri.keyed(OUT, key).write_text(json.dumps(ri.stamped({"ean": r["ean"], "tried": [], "hit": True, "payload": payload,
                                                                 "from_cache": src}, key, r["upi"])), encoding="utf-8")
            reused += 1
        else:
            todo.append((r, key))
    if limit:
        todo = todo[:limit]
    hits = 0
    if todo:
        sys.path.insert(0, str(ROOT / "roadmap" / "phase1"))
        import icecat_import_loop as il  # noqa: PLC0415
        il.load_env_local()
        s = requests.Session()
        s.headers.update({"api_token": os.environ["ICECAT_API_ACCESS_TOKEN"].strip(),
                          "content_token": os.environ["ICECAT_CONTENT_ACCESS_TOKEN"].strip(),
                          "User-Agent": "fairfields-icecat-spine/1.0", "Accept": "application/json"})
    for r, key in todo:
        tried = []
        for g in [r["ean"]] + [x for x in (r.get("gtins") or []) if x != r["ean"]]:
            st, payload = il.fetch_icecat(s, str(g))
            tried.append({"gtin": str(g), "status": st})
            if st == 200 and (payload.get("data") or {}).get("GeneralInfo"):
                break
            time.sleep(0.4)
        ok = st == 200 and bool((payload.get("data") or {}).get("GeneralInfo"))
        hits += ok
        ri.keyed(OUT, key).write_text(json.dumps(ri.stamped({"ean": r["ean"], "tried": tried, "hit": ok,
                                                             "payload": payload if ok else {"msg": str(payload)[:300]}}, key, r["upi"])),
                                      encoding="utf-8")
        time.sleep(0.4)
    print(json.dumps({"fetched": len(todo), "hits": hits, "reused_from_local": reused, **receipt}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
