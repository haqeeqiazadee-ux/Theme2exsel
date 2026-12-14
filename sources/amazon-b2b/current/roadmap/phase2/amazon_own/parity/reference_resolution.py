"""WP-N Wave-1 Lane-0: reviewed resolution of the reference-capture geometry.

The automatic detector (container_edges.py) emits candidates. This module records
the MANUALLY REVIEWED decision for each capture (charter forensics step 6: "manually
review low-confidence segmentation") together with the corroborating evidence and an
explicit confidence. Nothing here is invented: every number traces to a detector
cluster, and every unproven quantity stays null.

Key finding driving the scale resolution
----------------------------------------
The category capture's dominant content edges are x=312 and x=1811, i.e. a content
width of EXACTLY 1500 image px. Amazon's desktop results container is a documented
`max-width: 1500px`. An exact integer landing on a documented CSS max-width is
corroborating evidence that css_px_per_image_px = 1.0 (device scale factor 1) for the
1912-wide captures. It is evidence, not proof, so it carries a confidence < 1.0 and
absolute-CSS-px comparison against the reference REMAINS `NOT_APPLICABLE` per charter
section 6.5. Normalized ratios stay the primary gate.
"""
from __future__ import annotations

import json
import pathlib
from datetime import datetime, timezone

REPO = pathlib.Path(__file__).resolve().parents[4]
OUT = REPO / "roadmap/phase2/amazon_own/prototype/shots/parity/reference"

RESOLUTION = {
    "home": {
        "image": {"width": 1912, "height": 6664},
        "container": {
            "left_edge_px": 172,
            "right_edge_px": 1739,
            "content_width_px": 1568,
            "left_margin_px": 172,
            "right_margin_px": 172,
            "centred": True,
            "centre_offset_px": 0,
            "content_width_normalized": round(1568 / 1912, 6),
            "detector_row_share": {"left": 0.411, "right": 0.296},
            "confidence": 0.85,
            "basis": "detector dominant inset pair, perfectly symmetric (172/172); "
            "visually confirmed against the above-the-fold review crop",
        },
        "full_bleed_share": 0.356,
        "layout_note": "Chrome (utility bar, main header, department strip) is "
        "full-bleed; all merchandising sits inside the 1568 px container.",
    },
    "category": {
        "image": {"width": 1912, "height": 5874},
        "container": {
            "left_edge_px": 312,
            "right_edge_px": 1811,
            "content_width_px": 1500,
            "left_margin_px": 312,
            "right_margin_px": 100,
            "centred": False,
            "centre_offset_px": 212,
            "content_width_normalized": round(1500 / 1912, 6),
            "detector_row_share": {"left": 0.219, "right": 0.305},
            "confidence": 0.80,
            "basis": "detector DOMINANT pair (not the symmetric runner-up). The page "
            "is deliberately asymmetric: a narrow left taxonomy link rail occupies the "
            "left margin OUTSIDE the main container. Visually confirmed on the review "
            "crop. Width lands on exactly 1500 px.",
        },
        "left_taxonomy_rail": {
            "left_edge_px": 15,
            "right_edge_px": 210,
            "width_px": 195,
            "width_normalized": round(195 / 1912, 6),
            "confidence": 0.55,
            "basis": "detector left cluster 230 marks the rail's right boundary/gutter; "
            "visually confirmed. Rail is text links only, no cards.",
        },
        "full_bleed_share": 0.104,
        "layout_note": "Chrome plus the category sub-navigation strip are full-bleed. "
        "The left link rail is NOT inside the 1500 px container.",
    },
    "pdp": {
        "image": {"width": 1744, "height": 14327},
        "container": {
            "left_edge_px": 207,
            "right_edge_px": 1536,
            "content_width_px": 1330,
            "left_margin_px": 207,
            "right_margin_px": 207,
            "centred": True,
            "centre_offset_px": 0,
            "content_width_normalized": round(1330 / 1744, 6),
            "detector_row_share": {"left": 0.218, "right": 0.196},
            "confidence": 0.82,
            "basis": "detector dominant inset pair, perfectly symmetric (207/207); "
            "visually confirmed against the above-the-fold review crop",
        },
        "above_fold_columns": {
            "thumbnail_rail": {"approx_width_px": 44, "confidence": 0.5},
            "gallery": {"approx_width_px": 387, "confidence": 0.5},
            "information": {"approx_width_px": 591, "confidence": 0.5},
            "buy_box": {"approx_width_px": 241, "confidence": 0.5},
            "basis": "detector left cluster 609 and right cluster 1275 bound the "
            "information column; remaining columns derived from the review crop. "
            "Treated as APPROXIMATE - refine with a band-scoped column pass before "
            "any geometry gate uses these.",
        },
        "full_bleed_share": 0.111,
        "layout_note": "Chrome plus a brand (Fire TV) strip are full-bleed. The "
        "three-column decision surface sits inside the 1330 px container.",
    },
}

# Chrome tier heights, measured from the far-left pixel column of each capture
# (the left edge is always chrome/page background, never content).
CHROME_TIERS = {
    "home": {"belt_px": 60, "belt_hex": "#131921", "nav_px": 39, "nav_hex": "#232F3E", "total_px": 99},
    "category": {
        "belt_px": 60,
        "belt_hex": "#131921",
        "nav_px": 39,
        "nav_hex": "#232F3E",
        "total_px": 99,
        "subnav_px": 48,
        "subnav_hex": "#FFFFFF",
        "note": "category adds a THIRD tier: a white category sub-navigation strip "
        "(48 px) that home and pdp do not have",
    },
    "pdp": {
        "belt_px": 54,
        "belt_hex": "#131921",
        "nav_px": 34,
        "nav_hex": "#232F3E",
        "total_px": 88,
        "brand_strip_px": 7,
        "brand_strip_hex": "#FC4C02",
        "note": "pdp adds a brand (Fire TV) accent strip; its chrome measures SMALLER "
        "than home/category, which is the key to the scale resolution below",
    },
}

SCALE = {
    "css_px_per_image_px": {
        "home": {"value": 1.0, "confidence": 0.75},
        "category": {"value": 1.0, "confidence": 0.8},
        "pdp": {"value": 1.125, "confidence": 0.7},
        "method": "Amazon's global chrome is fixed-height CSS and identical on every "
        "page type, so its measured height is a per-capture RULER. Home and category "
        "both measure belt=60 / nav=39; the PDP measures belt=54 / nav=34. The chrome "
        "cannot actually shrink between page types, so the PDP capture is scaled: "
        "99/88 = 1.125.",
        "evidence": [
            "home belt 60 px == category belt 60 px == a plausible integer CSS height",
            "category container measures EXACTLY 1500 image px, matching Amazon's "
            "documented desktop `max-width: 1500px` results container - an exact "
            "integer landing on a documented value at ratio 1.0",
            "applying the 1.125 chrome-derived ratio to the PDP container gives "
            "1330 * 1.125 = 1496 CSS px, i.e. the SAME ~1500 px container as category. "
            "Two independent measurements converging on 1500 is strong corroboration.",
            "home and category share an identical 1912 px capture width, implying one "
            "capture session and one device scale factor",
        ],
        "counter_evidence": [
            "a screenshot cannot distinguish browser zoom from device pixel ratio; "
            "1.0 at 100% zoom on a 1.0-DPR display is indistinguishable from an "
            "equivalent zoom/DPR product",
            "belt 60->54 gives 1.111 while nav 39->34 gives 1.147; the two disagree by "
            "3%, so 1.125 (from the 99->88 total) carries rounding uncertainty of "
            "roughly +/-2%",
            "Amazon's homepage container measures 1568, NOT 1500 - the gateway layout "
            "genuinely uses a wider container than the results/detail pages. This is a "
            "measured fact, not an error, but it means '1500' is not universal.",
        ],
        "verdict": "corroborated-but-unproven",
    },
    "chrome_tiers_image_px": CHROME_TIERS,
    "chrome_tiers_css_px_derived": {
        "belt": 60,
        "nav": 39,
        "total": 99,
        "category_subnav": 48,
        "confidence": 0.75,
        "note": "home/category measured directly at ratio 1.0; the PDP corroborates "
        "after applying its 1.125 scale (54*1.125=60.8, 34*1.125=38.3).",
    },
    "assumed_viewport": {
        "home": {"width_css": 1912, "confidence": 0.6, "note": "capture width at ratio 1.0; a vertical scrollbar may make the CSS viewport ~1895"},
        "category": {"width_css": 1912, "confidence": 0.6, "note": "same as home"},
        "pdp": {"width_css": 1962, "confidence": 0.5, "note": "1744 image px * 1.125; the widest inference here and the least certain"},
    },
    "gate_status": {
        "normalized_ratio_parity": "PRIMARY GATE - ACTIVE",
        "absolute_css_px_vs_reference": "NOT_APPLICABLE",
        "absolute_css_px_vs_fairfields_baseline": "ACTIVE once the Fairfields baseline is frozen",
    },
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    doc = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reviewed_by": "claude-omniforge (WP-N Wave 1)",
        "review_status": "DRAFT - awaiting Codex structural review",
        "scale": SCALE,
        "pages": RESOLUTION,
        "parity_targets_normalized": {
            page: {
                "container_width_normalized": d["container"]["content_width_normalized"],
                "tolerance": 0.005,
                "gate": "normalized container width of the Fairfields build must fall "
                "within +/-0.005 of this ratio at the same normalized viewport",
            }
            for page, d in RESOLUTION.items()
        },
    }
    p = OUT / "reference-resolution.json"
    p.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(f"wrote {p.relative_to(REPO)}")
    for page, d in RESOLUTION.items():
        c = d["container"]
        print(
            f"  {page:9s} container={c['content_width_px']:5d}px "
            f"norm={c['content_width_normalized']:.4f} "
            f"L={c['left_margin_px']:3d} R={c['right_margin_px']:3d} "
            f"centred={str(c['centred']):5s} conf={c['confidence']}"
        )


if __name__ == "__main__":
    main()
