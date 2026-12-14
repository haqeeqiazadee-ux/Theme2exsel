"""Give new T0-T2 pages a shipping weight + size so DHL can quote them (outside the repo). Run through via_uk.py.

    via_uk.py fill_weights.py [--execute]

For every page in lanes.json whose store weight is empty: a Set Prices source load with a live Keepa refresh (no DHL quote),
then Keepa's packageWeight (g) and package dimensions (mm) for the product's ASIN. Writes only empty weights, reads each
back, receipt in weights_<stamp>.json. Dry by default. One line out.
"""
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
sys.path.insert(0, "E:/t2x-env/moq-run/scripts/oneshot")
import moq_sync  # noqa: E402
import pricing_engine as pe  # noqa: E402
import set_prices as sp  # noqa: E402

HERE = Path(__file__).absolute().parent
KEEPA_TOKEN_CAP = 150.0


def main() -> int:
    execute = "--execute" in sys.argv
    moq_sync.moq_load_env()
    s, api = moq_sync.woo()
    lanes = json.loads((HERE / "lanes.json").read_text(encoding="utf-8"))
    # one list read per 100 pages (a GET per page tripped the store's rate limit at ~270 pages, 2026-11-25)
    weight_of = {}
    ids = [r["store_id"] for r in lanes]
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        resp = s.get(f"{api}/products", params={"include": ",".join(map(str, chunk)), "per_page": 100, "_fields": "id,weight",
                                                 "status": "any"}, timeout=120)
        resp.raise_for_status()
        weight_of.update({p["id"]: p.get("weight") for p in resp.json()})
    missing = [i for i in ids if i not in weight_of]
    if missing:
        raise SystemExit(f"store list read did not return {len(missing)} pages, e.g. {missing[:5]}; nothing written")
    need = [r for r in lanes if not str(weight_of.get(r["store_id"]) or "").strip()]
    # check-before-fetch (founder 2026-11-26): Keepa data already on this PC is used first; Keepa is asked only for the rest
    sys.path.insert(0, "C:/q/m360_t0t2")
    import stash_guard  # noqa: PLC0415
    local = {}
    for r in need:
        g, dims, src = stash_guard.keepa_package(r.get("asin"))
        if g:
            local[r["store_id"]] = (g, dims, src)
    # No bulk Keepa refresh (Codex-substitute QA 2026-11-26 P1): weights are read from Keepa data already on this PC
    # (stash_guard: E: and C: saved records, keepa_full_cache, UK keepa_rich_cache); only an ASIN with none of these is read
    # live, one product at a time, capped at 3 tokens.
    asin_of = {}
    no_asin = [r["ean13"] for r in need if not r.get("asin") and r["store_id"] not in local]
    if no_asin:   # ASIN only, from the local sources: no Amazon refresh, so no Keepa tokens are spent
        import os  # noqa: PLC0415
        os.environ["SET_PRICES_OFFER_SOURCE"] = "fms"   # supplier offers are not needed for an ASIN lookup
        try:
            inputs, _ = sp.load_inputs(no_asin, None, False)
            asin_of = {i.get("ean13"): i.get("asin") for i in inputs if i.get("asin")}
        except SystemExit:
            asin_of = {}
    out = []
    for r in need:
        asin = asin_of.get(r["ean13"]) or r.get("asin")
        if r["store_id"] in local:
            g0, d0, _src = local[r["store_id"]]
            rec = {"packageWeight": g0} | (dict(zip(("packageLength", "packageWidth", "packageHeight"), d0)) if d0 else {})
        else:
            try:
                rec = pe.load_keepa_record(sp.KEEPA_DIR, asin) or {}
            except Exception:  # noqa: BLE001
                rec = {}
        if not rec and asin and stash_guard.keepa_package(asin)[2] == "held_no_weight":
            rec = {}   # Keepa was already asked and has no package weight: asking again returns the same
        elif not rec and asin:   # no saved record: one direct Keepa product read (UK, no offers), capped at 3 tokens
            try:
                import keepa_system as ks  # noqa: PLC0415
                rec, _ = ks.keepa_product(asin, 2, ks._key(), offers=0, max_tokens=Decimal(3))
                rec = rec or {}
            except Exception as exc:  # noqa: BLE001
                rec = {}
                row_err = type(exc).__name__
        g = rec.get("packageWeight") or 0
        dims = [rec.get(k) or 0 for k in ("packageLength", "packageWidth", "packageHeight")]
        row = {"store_id": r["store_id"], "ean13": r["ean13"], "asin": asin, "weight_g": g, "dims_mm": dims}
        if g and g > 0:
            body = {"weight": f"{g / 1000:.3f}".rstrip("0").rstrip(".")}
            if all(d > 0 for d in dims):
                body["dimensions"] = {"length": f"{dims[0] / 10:.1f}", "width": f"{dims[1] / 10:.1f}", "height": f"{dims[2] / 10:.1f}"}
            row["write"] = body
            if execute:
                s.put(f"{api}/products/{r['store_id']}", json=body, timeout=60).raise_for_status()
                back = s.get(f"{api}/products/{r['store_id']}", params={"_fields": "id,weight"}, timeout=60).json()
                row["read_back_ok"] = back.get("weight") == body["weight"]
        else:
            row["skipped"] = "no Keepa package weight"
        out.append(row)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (HERE / f"weights_{stamp}.json").write_text(json.dumps({"execute": execute, "rows": out}, indent=1), encoding="utf-8")
    print(json.dumps({"execute": execute, "needed": len(need), "from_local_keepa": len(local), "with_weight": sum("write" in r for r in out),
                      "read_back_failures": [r["store_id"] for r in out if r.get("read_back_ok") is False],
                      "no_weight": [r["store_id"] for r in out if "skipped" in r]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
