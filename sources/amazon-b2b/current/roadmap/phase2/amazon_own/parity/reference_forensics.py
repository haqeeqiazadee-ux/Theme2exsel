"""WP-N Wave-1 Lane-0: reference-capture forensics.

Turns the three founder reference captures into machine-readable manifests per
the execution charter section 6.5. Deterministic, Python-first, no network.

Method (charter "Forensics method" 1-12):
  1. verify dimensions + SHA-256 against the charter's frozen values;
  2. row-profile segmentation -> horizontal separators and content bands (zones);
  3. column-profile segmentation inside each band -> gutters, columns, card width/gap;
  4. dominant-colour extraction per band (quantised, mass-ranked);
  5. cluster repeated widths / gaps / radii candidates;
  6. every measurement carries a confidence and a provenance tag;
  7. clipped rails are flagged so item COUNT is never inferred from a crop;
  8. annotated overlays are emitted for manual review;
  9. no OCR text is retained (annotation aid only -- we do not run OCR here);
 10. absolute CSS-px is NEVER asserted: viewport/DPR are unproven, so geometry
     is emitted in image px + normalized ratios only.

Usage:
    python reference_forensics.py --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
from datetime import datetime, timezone

import numpy as np
from PIL import Image, ImageDraw

REPO = pathlib.Path(__file__).resolve().parents[4]
REFDIR = REPO / "research" / "reference-captures"

# Frozen provenance from the execution charter section 1.
EXPECTED = {
    "home": {
        "file": "amazon-homepage-reference-2026-07-26.png",
        "width": 1912,
        "height": 6664,
        "sha256": "E0C60349E988B8C4460CDE26178FF74026927C895C7F11F59A78FD5D080B5A6A",
    },
    "category": {
        "file": "amazon-category-reference-2026-07-26.png",
        "width": 1912,
        "height": 5874,
        "sha256": "DA7613C82F7C709636F37088C7E5FD0F9A5E006560F87E4437BFB1C5128A5CFB",
    },
    "pdp": {
        "file": "amazon-pdp-reference-2026-07-26.png",
        "width": 1744,
        "height": 14327,
        "sha256": "D353458D0E9866305D5B745DBBE1C7C7C4D18EF491186E6EC2D3B91393AA625F",
    },
}

# A row is "quiet" when its colour spread is below this (near-flat separator/gutter).
QUIET_STD = 6.0
# Minimum consecutive quiet rows to count as a band separator.
MIN_SEP_ROWS = 8
# Minimum band height to be reported as a zone.
MIN_BAND_ROWS = 24
# Column gutter detection threshold (as fraction of band height that must be flat).
GUTTER_FLAT_FRAC = 0.985
MIN_GUTTER_COLS = 6


def sha256_of(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def load_rgb(path: pathlib.Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"), dtype=np.uint8)


# ---------------------------------------------------------------- row profile


def row_profile(arr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (per-row mean RGB, per-row std scalar)."""
    f = arr.astype(np.float32)
    mean = f.mean(axis=1)  # (H,3)
    # spread of a row = mean over channels of the per-row std
    std = f.std(axis=1).mean(axis=1)  # (H,)
    return mean, std


def find_bands(std: np.ndarray, mean: np.ndarray) -> list[dict]:
    """Segment the page into content bands separated by runs of quiet rows."""
    quiet = std < QUIET_STD
    height = len(quiet)

    # Collect runs of quiet rows that are long enough to be separators.
    seps: list[tuple[int, int]] = []
    i = 0
    while i < height:
        if quiet[i]:
            j = i
            while j < height and quiet[j]:
                j += 1
            if j - i >= MIN_SEP_ROWS:
                seps.append((i, j))
            i = j
        else:
            i += 1

    # Bands are the gaps between separators (plus leading/trailing content).
    bands: list[dict] = []
    cursor = 0
    for s0, s1 in seps:
        if s0 - cursor >= MIN_BAND_ROWS:
            bands.append({"y0": cursor, "y1": s0, "sep_after_px": s1 - s0})
        cursor = s1
    if height - cursor >= MIN_BAND_ROWS:
        bands.append({"y0": cursor, "y1": height, "sep_after_px": 0})

    for b in bands:
        seg = mean[b["y0"] : b["y1"]]
        b["mean_rgb"] = [round(float(x), 1) for x in seg.mean(axis=0)]
    return bands


# ------------------------------------------------------------- column profile


def column_analysis(arr: np.ndarray, y0: int, y1: int) -> dict:
    """Detect vertical gutters inside a band -> columns, card width, gap."""
    band = arr[y0:y1].astype(np.float32)
    h = band.shape[0]
    if h < 8:
        return {"columns": 0, "gutters": [], "confidence": 0.0}

    # A column is "flat" where its vertical colour variation is tiny.
    col_std = band.std(axis=0).mean(axis=1)  # (W,)
    flat = col_std < QUIET_STD

    # Runs of flat columns wide enough to be gutters / margins.
    gutters: list[tuple[int, int]] = []
    w = len(flat)
    i = 0
    while i < w:
        if flat[i]:
            j = i
            while j < w and flat[j]:
                j += 1
            if j - i >= MIN_GUTTER_COLS:
                gutters.append((i, j))
            i = j
        else:
            i += 1

    # Content runs between gutters = candidate cards/columns.
    content: list[tuple[int, int]] = []
    cursor = 0
    for g0, g1 in gutters:
        if g0 - cursor >= MIN_GUTTER_COLS:
            content.append((cursor, g0))
        cursor = g1
    if w - cursor >= MIN_GUTTER_COLS:
        content.append((cursor, w))

    widths = [c1 - c0 for c0, c1 in content]
    inner_gaps = [
        gutters[k][1] - gutters[k][0]
        for k in range(len(gutters))
        if gutters[k][0] > 0 and gutters[k][1] < w
    ]

    return {
        "columns": len(content),
        "content_runs": content,
        "content_widths_px": widths,
        "inner_gap_px": inner_gaps,
        "left_margin_px": content[0][0] if content else None,
        "right_margin_px": (w - content[-1][1]) if content else None,
    }


def cluster_1d(values: list[int], tol: int) -> list[dict]:
    """Greedy 1-D clustering. Returns [{value, count, spread}] sorted by count."""
    if not values:
        return []
    vals = sorted(values)
    clusters: list[list[int]] = [[vals[0]]]
    for v in vals[1:]:
        if v - clusters[-1][-1] <= tol:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    out = [
        {
            "value": int(round(float(np.median(c)))),
            "count": len(c),
            "spread": int(max(c) - min(c)),
        }
        for c in clusters
    ]
    out.sort(key=lambda d: (-d["count"], d["value"]))
    return out


# ------------------------------------------------------------------- colours


def dominant_colors(arr: np.ndarray, y0: int, y1: int, top: int = 6) -> list[dict]:
    """Quantised dominant colours by pixel mass (research input, not a token)."""
    seg = arr[y0:y1]
    # Subsample for speed on very tall bands.
    step = max(1, seg.shape[0] // 400)
    seg = seg[::step, ::4]
    q = (seg.astype(np.uint16) // 8 * 8).astype(np.uint8)
    flat = q.reshape(-1, 3)
    uniq, counts = np.unique(flat, axis=0, return_counts=True)
    order = np.argsort(-counts)[:top]
    total = float(counts.sum())
    return [
        {
            "hex": "#%02X%02X%02X" % tuple(int(x) for x in uniq[i]),
            "share": round(float(counts[i]) / total, 4),
        }
        for i in order
    ]


# ------------------------------------------------------------------ manifest


def build_manifest(page: str, spec: dict, outdir: pathlib.Path) -> dict:
    path = REFDIR / spec["file"]
    digest = sha256_of(path)
    arr = load_rgb(path)
    height, width = arr.shape[:2]

    integrity = {
        "sha256_expected": spec["sha256"],
        "sha256_actual": digest,
        "sha256_match": digest == spec["sha256"],
        "dims_expected": [spec["width"], spec["height"]],
        "dims_actual": [width, height],
        "dims_match": [width, height] == [spec["width"], spec["height"]],
    }
    if not (integrity["sha256_match"] and integrity["dims_match"]):
        raise SystemExit(f"BLOCKED: reference integrity mismatch for {page}: {integrity}")

    mean, std = row_profile(arr)
    bands = find_bands(std, mean)

    zones = []
    all_card_widths: list[int] = []
    all_gaps: list[int] = []
    for idx, b in enumerate(bands):
        y0, y1 = b["y0"], b["y1"]
        col = column_analysis(arr, y0, y1)
        # A band is "rail-like" when it has >=3 repeated near-equal content runs.
        wclusters = cluster_1d(col.get("content_widths_px", []), tol=6)
        repeated = [c for c in wclusters if c["count"] >= 3]
        is_rail = bool(repeated)
        if is_rail:
            all_card_widths.extend(
                [w for w in col["content_widths_px"] if any(abs(w - c["value"]) <= 6 for c in repeated)]
            )
            all_gaps.extend(col.get("inner_gap_px", []))

        # Clipping: a rail whose right-most content run touches the right edge
        # with no trailing margin is likely cut off by the capture.
        clipped = "unknown"
        if col.get("content_runs"):
            rm = col.get("right_margin_px") or 0
            lm = col.get("left_margin_px") or 0
            if is_rail and rm < MIN_GUTTER_COLS:
                clipped = "clipped"
            elif rm > 0 and lm > 0:
                clipped = "complete"

        zones.append(
            {
                "zone_id": f"{page}-z{idx:02d}",
                "label": "",
                "bbox_px": {"x": 0, "y": y0, "width": width, "height": y1 - y0},
                "bbox_normalized": {
                    "x": 0.0,
                    "y": round(y0 / height, 6),
                    "width": 1.0,
                    "height": round((y1 - y0) / height, 6),
                },
                "background": dominant_colors(arr, y0, y1, top=1)[0]["hex"],
                "palette": dominant_colors(arr, y0, y1, top=5),
                "columns": col.get("columns", 0),
                "content_widths_px": col.get("content_widths_px", []),
                "content_width_clusters": wclusters,
                "inner_gap_px": col.get("inner_gap_px", []),
                "left_margin_px": col.get("left_margin_px"),
                "right_margin_px": col.get("right_margin_px"),
                "separator_after_px": b["sep_after_px"],
                "rail_like": is_rail,
                "overflow_state": clipped,
                "items_visible": len(col.get("content_runs", [])) if is_rail else None,
                "items_total": None,
                "component_hypothesis": "",
                "content_type": "",
                "interaction_hypothesis": [],
                "provenance": "reference_observed",
                "confidence": 0.6 if is_rail else 0.45,
                "fairfields_counterpart": "",
                "exclusion_reason": "",
            }
        )

    # Content-width detection: the widest repeated left/right margin pair across
    # bands is the strongest evidence for the page container.
    lefts = [z["left_margin_px"] for z in zones if z["left_margin_px"] not in (None, 0)]
    rights = [z["right_margin_px"] for z in zones if z["right_margin_px"] not in (None, 0)]
    left_clusters = cluster_1d(lefts, tol=4)
    right_clusters = cluster_1d(rights, tol=4)
    container = None
    if left_clusters and right_clusters:
        lm, rm = left_clusters[0]["value"], right_clusters[0]["value"]
        container = {
            "left_margin_px": lm,
            "right_margin_px": rm,
            "content_width_px": width - lm - rm,
            "content_width_normalized": round((width - lm - rm) / width, 6),
            "evidence_bands": left_clusters[0]["count"],
            "confidence": round(min(1.0, left_clusters[0]["count"] / max(1, len(zones))), 3),
        }

    manifest = {
        "reference_id": f"{page}-2026-07-26",
        "source_path": str(path.relative_to(REPO)).replace("\\", "/"),
        "sha256": digest,
        "integrity": integrity,
        "image": {"width": width, "height": height},
        # Viewport/DPR are NOT proven from a screenshot alone. Charter forbids
        # inventing them; we record the unknown with an explicit confidence.
        "assumed_viewport": {"width": None, "height": None, "confidence": 0.0},
        "device_scale_factor": {"value": None, "confidence": 0.0},
        "css_px_per_image_px": {"value": None, "confidence": 0.0},
        "page_type": page,
        "container": container,
        "zone_count": len(zones),
        "zones": zones,
        "tokens": {
            "colors": dominant_colors(arr, 0, height, top=12),
            "type_clusters": [],
            "spacing_clusters_px": cluster_1d([z["separator_after_px"] for z in zones if z["separator_after_px"]], tol=3),
            "card_width_clusters_px": cluster_1d(all_card_widths, tol=6),
            "rail_gap_clusters_px": cluster_1d(all_gaps, tol=3),
            "radius_clusters_px": [],
            "border_clusters": [],
        },
        "unknowns": [
            "source viewport width (screenshot may be scaled or stitched)",
            "device pixel ratio",
            "css px per image px",
            "total item count in any clipped rail",
            "typography sizes (no OCR/type metrology performed)",
            "interaction, hover, focus, mobile, a11y and performance behaviour",
        ],
        "method": {
            "quiet_std": QUIET_STD,
            "min_separator_rows": MIN_SEP_ROWS,
            "min_band_rows": MIN_BAND_ROWS,
            "min_gutter_cols": MIN_GUTTER_COLS,
            "note": "Geometry is image-px + normalized only. Absolute CSS-px "
            "comparison against this capture is NOT_APPLICABLE until viewport "
            "and DPR are proven.",
        },
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reviewed_by": "",
        "review_status": "DRAFT",
    }
    return manifest


def draw_overlay(page: str, spec: dict, manifest: dict, outdir: pathlib.Path) -> pathlib.Path:
    """Annotated, downscaled overlay for manual band review."""
    path = REFDIR / spec["file"]
    with Image.open(path) as im:
        im = im.convert("RGB")
        w, h = im.size
        scale = 480 / w
        small = im.resize((480, max(1, int(h * scale))), Image.LANCZOS)
    d = ImageDraw.Draw(small)
    for z in manifest["zones"]:
        y0 = int(z["bbox_px"]["y"] * scale)
        y1 = int((z["bbox_px"]["y"] + z["bbox_px"]["height"]) * scale)
        colour = (255, 64, 64) if z["rail_like"] else (64, 160, 255)
        d.rectangle([1, y0, 478, max(y0 + 1, y1)], outline=colour, width=1)
        d.text((4, y0 + 1), z["zone_id"].split("-")[-1], fill=colour)
    out = outdir / f"overlay-{page}.png"
    small.save(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "roadmap/phase2/amazon_own/prototype/shots/parity/reference"))
    args = ap.parse_args()
    outdir = pathlib.Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    summary = []
    for page, spec in EXPECTED.items():
        m = build_manifest(page, spec, outdir)
        mp = outdir / f"reference-manifest-{page}.json"
        mp.write_text(json.dumps(m, indent=2), encoding="utf-8")
        ov = draw_overlay(page, spec, m, outdir)
        rails = sum(1 for z in m["zones"] if z["rail_like"])
        clipped = sum(1 for z in m["zones"] if z["overflow_state"] == "clipped")
        summary.append(
            {
                "page": page,
                "zones": m["zone_count"],
                "rail_like": rails,
                "clipped": clipped,
                "container": m["container"],
                "card_width_clusters": m["tokens"]["card_width_clusters_px"][:4],
                "manifest": str(mp.relative_to(REPO)).replace("\\", "/"),
                "overlay": str(ov.relative_to(REPO)).replace("\\", "/"),
            }
        )

    (outdir / "reference-forensics-summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    for s in summary:
        c = s["container"]
        cw = f"{c['content_width_px']}px (conf {c['confidence']})" if c else "UNRESOLVED"
        print(
            f"{s['page']:9s} zones={s['zones']:3d} rails={s['rail_like']:3d} "
            f"clipped={s['clipped']:2d} container={cw}"
        )


if __name__ == "__main__":
    main()
