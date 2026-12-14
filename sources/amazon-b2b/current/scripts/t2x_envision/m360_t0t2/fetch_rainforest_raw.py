"""Fetch the Amazon UK product record (Rainforest API, prepaid credits) for UK T3 products Icecat could not supply
(founder 2026-11-26). Saves rainforest_raw/<product_key>.json; skips ones already saved. Stops before the account's credits
fall below FLOOR so the plan never runs into overage. One line out; the key is never printed.

    python fetch_rainforest_raw.py <eans file>

UPI B3 (30 Nov 2026): the wanted queue rows are resolved through the UPI first (research_identity.py). Only RESOLVED
products are fetched or saved; the rest are held (upi_held_rainforest_fetch.json) and AMBIGUOUS / CONFLICT / UNKNOWN are
filed in the UPI proposal inbox. The payload carries product_key and keeps the EAN and ASIN. A file saved before B3 under
the EAN (rainforest_raw/<ean>.json) still counts as already fetched, so no listing is bought twice.
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

HERE = Path(__file__).absolute().parent
OUT = HERE / "rainforest_raw"
ENV = Path("C:/Users/PC/Projects/amazon-dropship-scoring/.env.local")
FLOOR = 500   # keep 500 of the prepaid plan credits; the plan resets 11 Dec, overage never used
sys.path.insert(0, str(HERE))
import research_identity as ri  # noqa: E402


def key() -> str:
    return [ln.split("=", 1)[1].strip().strip('"').strip("'") for ln in ENV.read_text(encoding="utf-8-sig").splitlines()
            if ln.startswith("RAINFOREST_API_KEY=")][-1]


def main(resolver=None) -> int:
    OUT.mkdir(exist_ok=True)
    want = set(Path(sys.argv[1]).read_text(encoding="utf-8").split())
    rem = {r["ean"]: r for r in json.loads((HERE / os.environ.get("QUEUE_FILE", "t3_uk_remaining.json")).read_text(encoding="utf-8"))}
    # the whole queue is resolved so a wanted row also knows every other queue EAN of the same product (a record saved
    # before B3 under any of them is never bought again; Codex B3 r2 P2); only the wanted rows are fetched or held
    resolved, held = ri.split([rem[e] for e in sorted(rem)], resolver)
    resolved = [(r, pk) for r, pk in resolved if r["ean"] in want]
    held = [h for h in held if h["ean"] in want]
    receipt = ri.hold(held, HERE / "upi_held_rainforest_fetch.json", "rainforest-fetch")
    import stash_guard  # check-before-fetch (founder 2026-11-26): a listing held anywhere on this PC is never paid for again
    todo, reused = [], 0
    for r, pk in resolved:
        e = r["ean"]
        if ri.saved(OUT, r, pk):
            continue
        product, src = stash_guard.rainforest(e, r.get("asin") or "", product_key=pk)
        if product:
            ri.keyed(OUT, pk).write_text(json.dumps(ri.stamped({"ean": e, "asin": r.get("asin"), "status": 200, "product": product,
                                                                "error": None, "from_cache": src}, pk, r["upi"])), encoding="utf-8")
            reused += 1
        else:
            todo.append((r, pk))
    if not todo:
        print(json.dumps({"requested": 0, "with_product": 0, "reused_from_local": reused, **receipt}))
        return 0
    k = key()
    acct = requests.get("https://api.rainforestapi.com/account", params={"api_key": k}, timeout=60).json()["account_info"]
    budget = int(acct["credits_remaining"]) - FLOOR
    if budget <= 0:
        raise SystemExit(f"credits {acct['credits_remaining']} at or below floor {FLOOR}")
    todo = todo[:budget]

    def one(item):
        r, pk = item
        resp, body = None, {}
        for attempt in range(3):
            try:
                resp = requests.get("https://api.rainforestapi.com/request", timeout=120, params={
                    "api_key": k, "type": "product", "amazon_domain": "amazon.co.uk", "asin": r["asin"]})
                body = resp.json()
                break
            except Exception as exc:  # noqa: BLE001
                body = {"error": type(exc).__name__}
                time.sleep(5)
        ri.keyed(OUT, pk).write_text(json.dumps(ri.stamped({"ean": r["ean"], "asin": r["asin"], "status": resp.status_code
                                                            if resp is not None else 0, "product": body.get("product"),
                                                            "error": body.get("request_info", {}).get("message")
                                                            if not body.get("product") else None}, pk, r["upi"])), encoding="utf-8")
        return bool(body.get("product"))

    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(one, todo))
    print(json.dumps({"requested": len(todo), "with_product": sum(got), "reused_from_local": reused, **receipt}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
