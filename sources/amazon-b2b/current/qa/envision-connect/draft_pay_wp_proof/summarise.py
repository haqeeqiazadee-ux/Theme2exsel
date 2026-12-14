"""Fold one proof pass (proof.sh out dir) into receipt.json and check it: on old (origin/main) the draft exploit pays on both pay paths;
on new it is refused on both, and every legitimate case pays on both sets. Prints one receipt line; exit 1 on any failed expectation."""
import json
import sys
from pathlib import Path

PAID = {"processing", "on-hold", "completed"}


def main(out: Path) -> int:
    setup = json.loads((out / "setup.json").read_text(encoding="utf-8"))
    cases = list({(c["set"], c["case"]): c for c in (json.loads(line) for line in (out / "cases.jsonl").read_text(encoding="utf-8").splitlines()
                                                     if line.strip())}.values())
    unit = {s: json.loads((out / f"unit_{s}.json").read_text(encoding="utf-8")) for s in ("old", "new")}
    checks = []

    def expect(name, ok):
        checks.append({"check": name, "ok": bool(ok)})

    by = {(c["set"], c["case"]): c for c in cases}
    for path in ("storeapi", "orderpay"):
        old, new = by.get(("old", f"exploit_{path}")), by.get(("new", f"exploit_{path}"))
        zero = old and (old["order_before"] or {}).get("country") == "NL" and any(float(line[2]) in (0.0, 1200.0) for line in old["order_before"]["lines"])
        expect(f"old {path}: refused checkout left a draft left NL-delivered with GB-priced or zero lines", old and old["order_before"]["status"] == "checkout-draft" and zero)
        expect(f"old {path}: the draft was paid (exploit reproduces)", old and old["order_after"]["status"] in PAID)
        expect(f"new {path}: the draft was not paid", new and new["order_after"]["status"] == "checkout-draft")
    for case, unpaid in (("exploit_orderpay_nonce", "checkout-draft"),):
        old, new = by.get(("old", case)), by.get(("new", case))
        expect(f"old {case}: NL-delivered order paid (exploit reproduces)", old and old["order_before"]["country"] == "NL" and old["order_after"]["status"] in PAID)
        expect(f"new {case}: not paid", new and new["order_after"]["status"] == unpaid)
    for s in ("old", "new"):
        for c in ("gb", "nl", "gb_coupon"):
            r = by.get((s, c))
            expect(f"{s} {c}: checkout pays", r and r["checkout"].startswith("200") and r["order_after"]["status"] in PAID)
        for c in ("retry_storeapi", "retry_orderpay", "admin_storeapi", "admin_orderpay"):
            r = by.get((s, c))
            expect(f"{s} {c}: pays", r and r["order_after"]["status"] in PAID)
    for s in ("old", "new"):
        for c in ("classic_gb", "classic_nl"):
            r = by.get((s, c))
            o = (r or {}).get("order_after") or {}
            expect(f"{s} {c}: classic checkout pays", r and r["result"] == "success" and o.get("status") in PAID)
            expect(f"{s} {c}: create-order hook saw the line items", int(o.get("lines_at_create") or 0) >= 1)
            if s == "new":
                expect(f"new {c}: order stamped by the create-order check", o.get("stamped") is True)
        r = by.get((s, "classic_nl_no_nl_price"))
        expect(f"{s} classic_nl_no_nl_price: refused, no order", r and r["result"] == "failure" and r["order_after"] is None)
    old_f, new_f = by.get(("old", "classic_gb_cart_fault")), by.get(("new", "classic_gb_cart_fault"))
    expect("old classic_gb_cart_fault: wrong-priced basket order placed (no order-level check on main)", old_f and old_f["result"] == "success")
    expect("new classic_gb_cart_fault: refused by the create-order price check", new_f and new_f["result"] == "failure" and new_f["order_after"] is None
           and "listed price" in new_f.get("message", ""))
    want = {"eu_de_at_proven_price": "accepted", "eu_de_at_uk_price": "refused", "eu_de_zero": "refused", "eu_de_unproven_product": "refused",
            "nl_at_nl_price": "accepted", "nl_at_uk_price": "refused", "nl_no_nl_price": "refused", "gb_at_uk_price": "accepted",
            "gb_below_uk_price": "refused", "admin_order_any_price": "accepted"}
    for k, v in want.items():
        expect(f"new in-process {k}: {v}", unit["new"].get("unit", {}).get(k) == v)
    failed = [c["check"] for c in checks if not c["ok"]]
    receipt = {"wp": setup.get("wp"), "wc": setup.get("wc"), "synthetic": True, "checks": checks, "failed": failed,
               "cases": cases, "unit": unit}
    (out / "receipt.json").write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    print(f"WP {setup.get('wp')} WC {setup.get('wc')}: {len(checks) - len(failed)}/{len(checks)} checks pass" + (f"; FAILED: {failed}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
