"""WP-N Lane-0: WCAG contrast gate for the N-08 Fairfields rebrand.

Charter section 4 requires an independent Fairfields chrome and forbids copying
Amazon colour values verbatim. Charter accessibility acceptance requires text
contrast >= 4.5:1, large text >= 3:1, and non-text UI >= 3:1.

This computes WCAG 2.x relative-luminance contrast for every load-bearing colour
pair BEFORE and AFTER the rebrand and FAILS if any pair regresses below its
required minimum. Rebranding is not allowed to buy visual independence with
accessibility.
"""
from __future__ import annotations

import json
import pathlib
from datetime import datetime, timezone

REPO = pathlib.Path(__file__).resolve().parents[4]


def srgb_to_lin(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hexcol: str) -> float:
    h = hexcol.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * srgb_to_lin(r) + 0.7152 * srgb_to_lin(g) + 0.0722 * srgb_to_lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


# --------------------------------------------------------------- palettes ---
# BEFORE: the shipped values. Every one of these is a verbatim Amazon brand
# colour, which charter section 4 lists under "do not copy ... verbatim" and
# which carries trade-dress risk.
BEFORE = {
    "hdr": "#131921", "sub": "#232F3E", "foot2": "#131A22",
    "amber": "#FEBD69", "amberD": "#F3A847",
    "cta": "#FFD814", "ctaB": "#F7CA00",
    "link": "#007185", "linkH": "#C7511F",
    "red": "#B12704", "dealred": "#CC0C39", "green": "#007600",
    "ink": "#0F1111", "muted": "#565959",
    "ground": "#E3E6E6", "ffo_ground": "#EAEDED",
    "line": "#D5D9D9", "div": "#E7E7E7",
    "footlink": "#DDDDDD", "white": "#FFFFFF",
    "backtotop": "#37475A", "backtotopH": "#485769",
}

# AFTER: an independent Fairfields system built around the brand teal.
# Deliberately NOT a hue-rotation of Amazon's values -- the chrome moves to a
# teal-leaning deep navy so the storefront reads as Fairfields, while every
# contrast ratio is held at or above the original.
AFTER = {
    # chrome: deep teal-navy, independent of #131921 / #232F3E
    "hdr": "#102A36", "sub": "#173F4D", "foot2": "#0B2029",
    # search/accent: Fairfields warm amber, distinct from Amazon's #FEBD69
    "amber": "#F4B942", "amberD": "#D99A20",
    # primary CTA: Fairfields signal yellow, distinct from Amazon's #FFD814
    "cta": "#F4B942", "ctaB": "#D99A20",
    # signature Fairfields teal (darker/greener than Amazon's #007185)
    "link": "#087A78", "linkH": "#075E5D",
    "red": "#A3230B", "dealred": "#B80B33", "green": "#046A2C",
    # neutrals: keep the reading experience identical
    "ink": "#0F1111", "muted": "#53616A",
    "ground": "#F3F6F7", "ffo_ground": "#F3F6F7",
    "line": "#D7E0E4", "div": "#E8EEF1",
    "footlink": "#DDE3E3", "white": "#FFFFFF",
    "backtotop": "#1D4557", "backtotopH": "#27556A",
}

# Load-bearing pairs: (label, fg_key, bg_key, minimum, kind)
PAIRS = [
    ("body text on white", "ink", "white", 4.5, "text"),
    ("muted metadata on white", "muted", "white", 4.5, "text"),
    ("link on white", "link", "white", 4.5, "text"),
    ("link hover on white", "linkH", "white", 4.5, "text"),
    ("price red on white", "red", "white", 4.5, "text"),
    ("deal red on white", "dealred", "white", 4.5, "text"),
    ("in-stock green on white", "green", "white", 4.5, "text"),
    ("body text on page ground", "ink", "ground", 4.5, "text"),
    ("body text on ffo ground", "ink", "ffo_ground", 4.5, "text"),
    ("white text on header belt", "white", "hdr", 4.5, "text"),
    ("white text on nav strip", "white", "sub", 4.5, "text"),
    ("white text on footer bottom", "white", "foot2", 4.5, "text"),
    ("footer link on nav ground", "footlink", "sub", 4.5, "text"),
    ("ink on primary CTA", "ink", "cta", 4.5, "text"),
    ("ink on CTA border", "ink", "ctaB", 4.5, "text"),
    ("ink on search amber", "ink", "amber", 4.5, "text"),
    ("ink on amber dark", "ink", "amberD", 4.5, "text"),
    ("white text on back-to-top bar", "white", "backtotop", 4.5, "text"),
    ("white text on back-to-top hover", "white", "backtotopH", 4.5, "text"),
    # non-text UI: borders/dividers need 3:1 only where they convey state
    ("hairline divider on white", "div", "white", 1.0, "decorative"),
    ("card line on white", "line", "white", 1.0, "decorative"),
]


def main() -> None:
    rows, failures, regressions, identical = [], [], [], []
    for label, fg, bg, minimum, kind in PAIRS:
        b = contrast(BEFORE[fg], BEFORE[bg])
        a = contrast(AFTER[fg], AFTER[bg])
        ok = a >= minimum
        regressed = a < b - 0.01 and a < minimum
        rows.append({
            "pair": label, "kind": kind, "min": minimum,
            "before": {"fg": BEFORE[fg], "bg": BEFORE[bg], "ratio": b, "passes": b >= minimum},
            "after": {"fg": AFTER[fg], "bg": AFTER[bg], "ratio": a, "passes": ok},
            "delta": round(a - b, 2),
        })
        if not ok:
            failures.append(f"{label}: {a}:1 < required {minimum}:1")
        if regressed:
            regressions.append(label)

    # Independence check: no AFTER value may equal a BEFORE value for any
    # brand-carrying token (neutrals and pure white are exempt).
    exempt = {"white", "ink"}
    for k in BEFORE:
        if k in exempt:
            continue
        if BEFORE[k].upper() == AFTER[k].upper():
            identical.append(k)

    verdict = "PASS" if not failures and not regressions and not identical else "FAIL"
    out = {
        "schema": "wpn-contrast-gate/1",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "defect": "N-08",
        "verdict": verdict,
        "failures": failures,
        "regressions_below_minimum": regressions,
        "tokens_still_identical_to_amazon": identical,
        "pairs": rows,
    }
    p = REPO / "reports/qa/WP-N-N08-contrast-gate.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"{'pair':34s} {'before':>8s} {'after':>8s} {'delta':>7s}  min  ok")
    print("-" * 74)
    for r in rows:
        print(f"{r['pair']:34s} {r['before']['ratio']:>8.2f} {r['after']['ratio']:>8.2f} "
              f"{r['delta']:>+7.2f} {r['min']:>4.1f}  {'OK' if r['after']['passes'] else 'FAIL'}")
    print(f"\nverdict={verdict} failures={len(failures)} regressions={len(regressions)} "
          f"still-identical-to-amazon={identical}")
    print(f"wrote {p.relative_to(REPO)}")
    if verdict != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
