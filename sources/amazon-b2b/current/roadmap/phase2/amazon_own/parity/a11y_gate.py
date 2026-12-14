"""WP-N Lane-0: WCAG 2.2 gate verdict from the axe + geometry captures.

The browser spec collects raw results; the verdict is computed here so it is
reproducible without a browser and so one failing route cannot hide the rest of
the matrix.

Charter accessibility acceptance, as enforced here:
  * axe-core: ZERO serious/critical violation nodes            -> blocking
  * WCAG 2.2 SC 2.4.11 focus-not-obscured                      -> blocking
  * visible focus indicator on every focusable control         -> blocking
  * WCAG 2.2 SC 2.5.8 target size (24x24 CSS px)               -> reported, with
        the spacing exception acknowledged (axe/geometry cannot prove the
        exception, so these are NOT auto-failed -- they are listed for manual
        review, exactly as the charter demands)
  * 320px reflow: zero horizontal document overflow            -> blocking
"""
from __future__ import annotations

import argparse
import json
import pathlib
from collections import Counter
from datetime import datetime, timezone

# LR-02 (2026-08-11): the capture matrix covered cart/category/home/myaccount/
# pdp and NOT checkout -- the payment surface, and the one page where an
# accessibility failure blocks a purchase outright. A gate that only judges the
# captures it is handed cannot notice a route nobody captured, which is the same
# shared-omission class as the deploy-manifest gap. So the required set is
# declared HERE and its absence is a BLOCKING failure, not silence.
REQUIRED_ROUTES = ("checkout", "cart", "myaccount")

REPO = pathlib.Path(__file__).resolve().parents[4]
DEFAULT = REPO / "qa/wave0-env/artifacts/parity/a11y"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(DEFAULT))
    args = ap.parse_args()
    d = pathlib.Path(args.dir)
    files = sorted(d.glob("*--w*.json"))
    if not files:
        raise SystemExit(f"BLOCKED: no a11y captures under {d}")

    captured = {f.name.split("--")[0].lower() for f in files}
    missing_routes = [r for r in REQUIRED_ROUTES
                      if not any(r in c for c in captured)]
    if missing_routes:
        raise SystemExit(
            f"BLOCKED: no accessibility capture for {missing_routes}. "
            f"Captured: {sorted(captured)}. Checkout is the payment surface -- "
            "an unaudited route is not a passing route (WCAG 2.2 AA, strategy 8).")

    rows, blocking, rule_counter = [], [], Counter()
    for f in files:
        r = json.loads(f.read_text(encoding="utf-8"))
        axe, geom, kb = r["axe"], r["geometry"], r["keyboard"]
        sc = axe["serious_critical"]
        obsc = kb["focus_obscured_count"]
        nofocus = kb["no_visible_focus_count"]
        ovf = geom["document_overflow_px"]
        tgt = geom["target_size_violations"]

        for v in axe["violations"]:
            rule_counter[f"{v['id']} ({v['impact']})"] += v["nodes"]

        row = {
            "route": r["route"], "viewport": r["viewport"]["id"],
            "axe_rules": axe["violation_rules"], "serious_critical": sc,
            "impacts": axe["nodes_by_impact"], "passes": axe["passes"],
            "incomplete": axe["incomplete"],
            "focus_obscured": obsc, "no_visible_focus": nofocus,
            "keyboard_walked": kb["walked"],
            "target_size_under_24px": tgt,
            "document_overflow_px": ovf,
        }
        rows.append(row)

        tag = f"{r['route']}@{r['viewport']['id']}"
        if sc:
            blocking.append(f"{tag}: {sc} serious/critical axe nodes")
        if obsc:
            blocking.append(f"{tag}: {obsc} focused elements obscured by sticky chrome (SC 2.4.11)")
        if nofocus:
            blocking.append(f"{tag}: {nofocus} focusable elements with no visible focus indicator")
        if ovf:
            blocking.append(f"{tag}: {ovf}px horizontal document overflow (reflow)")

    verdict = "PASS" if not blocking else "FAIL"
    out = {
        "schema": "wpn-a11y-gate/1",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "standard": "WCAG 2.2 AA (axe tags wcag2a/2aa/21a/21aa/22aa)",
        "verdict": verdict,
        "records": len(rows),
        "blocking": blocking,
        "axe_rules_by_frequency": rule_counter.most_common(20),
        "note_target_size": "SC 2.5.8 has a spacing/inline exception that geometry "
        "alone cannot prove, so sub-24px controls are REPORTED for manual review, "
        "not auto-failed.",
        "rows": rows,
    }
    p = REPO / "reports/qa/WP-N-a11y-gate.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2), encoding="utf-8")

    hdr = f"{'route':12s} {'vp':7s} {'axeRules':>8s} {'ser/crit':>8s} {'passes':>7s} {'obscured':>8s} {'noFocus':>7s} {'tgt<24':>7s} {'ovf':>4s}"
    print(hdr); print("-" * len(hdr))
    for r in rows:
        print(f"{r['route']:12s} {r['viewport']:7s} {r['axe_rules']:>8d} {r['serious_critical']:>8d} "
              f"{r['passes']:>7d} {r['focus_obscured']:>8d} {r['no_visible_focus']:>7d} "
              f"{r['target_size_under_24px']:>7d} {r['document_overflow_px']:>4.0f}")
    print(f"\nverdict={verdict}  blocking={len(blocking)}")
    for b in blocking[:12]:
        print("   BLOCK:", b)
    print("\ntop axe rules:", rule_counter.most_common(8))
    print(f"wrote {p.relative_to(REPO)}")
    if blocking:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
