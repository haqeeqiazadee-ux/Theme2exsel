"""WP-X Lane-0: WCAG contrast gate for the CRM control room.

Same method and thresholds as the storefront's own harness
(roadmap/phase2/amazon_own/parity/contrast_gate.py) applied to the theme2exsel token
set (shop.exsel.ai) mirrored in apps/crm_web/app/styles.css. The CRM is a dense data UI, so every muted
/ small-text pair that lands on a TINTED ground (table header, zebra row, hover
row, filter bar) is checked explicitly — those are the pairs a storefront never
has to face and the ones most likely to drift toward the 4.5:1 floor.

Exit code 1 if any pair is below its WCAG minimum.

    python apps/crm_web/scripts/contrast_gate.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from datetime import datetime, timezone

OUT = pathlib.Path(__file__).resolve().parent.parent / "reports"


def srgb_to_lin(channel: float) -> float:
    channel = channel / 255.0
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def luminance(hexcol: str) -> float:
    raw = hexcol.lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    red, green, blue = (int(raw[i: i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * srgb_to_lin(red) + 0.7152 * srgb_to_lin(green) + 0.0722 * srgb_to_lin(blue)


def contrast(fore: str, back: str) -> float:
    high, low = sorted((luminance(fore), luminance(back)), reverse=True)
    return round((high + 0.05) / (low + 0.05), 2)


# ---------------------------------------------------------------- the tokens --
# Keep this gate tied to the CSS actually shipped to the browser: every hex is
# read from the :root block of app/styles.css (theme2exsel 1.2.0-dev tokens),
# so a palette drift in the stylesheet fails here instead of passing silently.
CSS = (pathlib.Path(__file__).resolve().parent.parent / "app" / "styles.css").read_text(encoding="utf-8")
ROOT = CSS.split(":root {", 1)[1].split("\n}", 1)[0]


def token(name: str) -> str:
    """Hex value of --ff-<name>, or of the theme's bare --<name> token."""
    for prefix in ("--ff-", "--"):
        match = re.search(rf"{prefix}{re.escape(name)}:\s*(#[0-9a-fA-F]{{6}})\b", ROOT)
        if match:
            return match.group(1)
    raise ValueError(f"Missing hex token --ff-{name} / --{name} in styles.css :root")


T = {
    "ink": token("ink"),
    "ink2": token("ink-2"),
    "link": token("link"),
    "linkH": token("linkH"),
    "green": token("green"),
    "red": token("red"),
    "muted": token("muted"),
    "muted_strong": token("muted-strong"),   # theme --muted-aa
    "bg": token("bg"),
    "card": token("card"),
    "ground": token("ground"),               # theme --ground-2, the home ground
    "ground_soft": token("ground-soft"),     # theme --surface-2
    "tint": token("tint"),
    "tint_deep": token("tint-deep"),
    "hdr": token("hdr"),                     # belt
    "sub": token("sub"),                     # department strip
    "belt3": token("belt-3"),
    "foot2": token("foot2"),                 # legal band
    "on_belt2": token("on-belt-2"),
    "belt_teal": token("belt-teal"),
    "cta": token("cta"),
    "ctaH": token("ctaB"),
    "line": token("line"),
    "div": token("div"),
    "line_strong": token("line-strong"),
    "focus_in": token("focus-in"),
    "white": "#FFFFFF",
}

# (label, foreground, background, minimum, kind)
PAIRS: list[tuple[str, str, str, float, str]] = [
    # ---- chrome: belt + department strip + footer ----
    ("belt wordmark / belt", T["white"], T["hdr"], 4.5, "text"),
    ("belt wordmark suffix teal / belt", T["belt_teal"], T["hdr"], 4.5, "text"),
    ("belt small label on-belt-2 / belt", T["on_belt2"], T["hdr"], 4.5, "text"),
    ("belt amber count / belt", T["cta"], T["hdr"], 4.5, "text"),
    ("search placeholder muted-aa / search field", T["muted_strong"], T["white"], 4.5, "text"),
    ("search category select ink / div", T["ink"], T["div"], 4.5, "text"),
    ("search button ink / amber", T["ink"], T["cta"], 4.5, "text"),
    ("nav link / department strip", T["white"], T["sub"], 4.5, "text"),
    ("primary CTA label / amber fill", T["ink"], T["cta"], 4.5, "text"),
    ("primary CTA label / amber hover", T["ink"], T["ctaH"], 4.5, "text"),
    ("footer link on-belt-2 / footer", T["on_belt2"], T["hdr"], 4.5, "text"),
    ("footer term link teal / footer", T["belt_teal"], T["hdr"], 4.5, "text"),
    ("footer back-to-top / strip", T["white"], T["sub"], 4.5, "text"),
    ("footer legal on-belt-2 / legal band", T["on_belt2"], T["foot2"], 4.5, "text"),
    ("footer provenance bold / legal band", T["white"], T["foot2"], 4.5, "text"),

    # ---- body text on every ground the layout actually uses ----
    ("ink / card", T["ink"], T["card"], 4.5, "text"),
    ("ink / page ground", T["ink"], T["ground"], 4.5, "text"),
    ("ink / surface-2", T["ink"], T["ground_soft"], 4.5, "text"),
    ("ink / tint", T["ink"], T["tint"], 4.5, "text"),
    ("ink-2 / card", T["ink2"], T["card"], 4.5, "text"),
    ("ink-2 / tint", T["ink2"], T["tint"], 4.5, "text"),

    # ---- muted text: the data-density risk set ----
    ("muted-aa / card", T["muted_strong"], T["card"], 4.5, "text"),
    ("muted-aa / surface-2", T["muted_strong"], T["ground_soft"], 4.5, "text"),
    ("muted-aa / page ground", T["muted_strong"], T["ground"], 4.5, "text"),
    ("muted-aa / tint", T["muted_strong"], T["tint"], 4.5, "text"),
    ("muted / card", T["muted"], T["card"], 4.5, "text"),
    ("muted / surface-2", T["muted"], T["ground_soft"], 4.5, "text"),
    ("muted / page ground", T["muted"], T["ground"], 4.5, "text"),
    ("muted / tint", T["muted"], T["tint"], 4.5, "text"),

    # ---- semantic colour on the white surfaces (links never sit on the bare ground) ----
    ("link / card", T["link"], T["card"], 4.5, "text"),
    ("link / surface-2", T["link"], T["ground_soft"], 4.5, "text"),
    ("link / tint", T["link"], T["tint"], 4.5, "text"),
    ("link hover / card", T["linkH"], T["card"], 4.5, "text"),
    ("positive / card", T["green"], T["card"], 4.5, "text"),
    ("positive / surface-2", T["green"], T["ground_soft"], 4.5, "text"),
    ("negative / card", T["red"], T["card"], 4.5, "text"),
    ("negative / surface-2", T["red"], T["ground_soft"], 4.5, "text"),

    # ---- status chips ----
    ("chip amazon / tint", "#044E53", T["tint"], 4.5, "text"),
    ("chip b2b / div", "#2F4A66", T["div"], 4.5, "text"),
    ("chip amber / wiring / guardrail", "#6A4B16", "#FBF0D8", 4.5, "text"),
    ("chip good", "#04521F", "#DCEDE1", 4.5, "text"),
    ("chip bad", "#7C1A08", "#F7E1DC", 4.5, "text"),
    ("outline chip ink / card", T["ink"], T["card"], 4.5, "text"),
    ("status dot done / card", T["green"], T["card"], 4.5, "text"),

    # ---- systems drawer (belt palette) ----
    ("systems heading / drawer", T["white"], T["hdr"], 4.5, "text"),
    ("systems link / drawer", T["on_belt2"], T["hdr"], 4.5, "text"),
    ("sheet table header / strip", T["on_belt2"], T["sub"], 4.5, "text"),
    ("sheet table link / drawer", T["cta"], T["hdr"], 4.5, "text"),
    ("drawer input text / legal band", T["white"], T["foot2"], 4.5, "text"),
    ("drawer placeholder / legal band", T["on_belt2"], T["foot2"], 4.5, "text"),

    # ---- non-text UI (WCAG 1.4.11, 3:1) ----
    ("form control border / card", T["line_strong"], T["card"], 3.0, "ui"),
    ("form control border / surface-2", T["line_strong"], T["ground_soft"], 3.0, "ui"),
    ("form control border / page ground", T["line_strong"], T["ground"], 3.0, "ui"),
    ("focus ring halo / card", T["focus_in"], T["card"], 3.0, "ui"),
    ("focus ring outline / belt", T["cta"], T["hdr"], 3.0, "ui"),
    ("current-page amber rule / strip", T["cta"], T["sub"], 3.0, "ui"),
    ("KPI accent rule / card", T["hdr"], T["card"], 3.0, "ui"),
    ("share bar fill / track", T["link"], T["div"], 3.0, "ui"),
]


def main() -> None:
    results = []
    failures = []
    for label, fore, back, minimum, kind in PAIRS:
        ratio = contrast(fore, back)
        ok = ratio >= minimum
        results.append({
            "pair": label, "fg": fore, "bg": back,
            "ratio": ratio, "min": minimum, "kind": kind, "pass": ok,
        })
        if not ok:
            failures.append(f"{label}: {ratio}:1 < {minimum}:1  ({fore} on {back})")

    OUT.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "surface": "apps/crm_web/app/styles.css",
        "method": "WCAG 2.x relative luminance, same harness as roadmap/phase2/amazon_own/parity/contrast_gate.py",
        "total": len(results),
        "passed": sum(1 for row in results if row["pass"]),
        "failed": len(failures),
        "results": results,
    }
    report = OUT / "contrast-gate.json"
    report.write_text(json.dumps(payload, indent=1), encoding="utf-8")

    for row in results:
        mark = "PASS" if row["pass"] else "FAIL"
        print(f"{mark}  {row['ratio']:>6}:1  (min {row['min']})  {row['pair']}")

    print(f"\n{payload['passed']}/{payload['total']} pairs pass -> {report}")
    if failures:
        print("\nFAILURES:")
        for line in failures:
            print(f"  - {line}")
        sys.exit(1)


if __name__ == "__main__":
    main()
