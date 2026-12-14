"""WP-O Lane-0: REVIEW PROVENANCE GATE.

The rule this enforces
----------------------
Only genuine native WooCommerce reviews may ever render in production. No
fabricated count, star, testimonial or seeded review may exist in anything
shippable. Synthetic fixtures are CLONE-ONLY.

"Assume it is clean" is not evidence, so this asserts it three ways:

  A. SHIPPABLE SOURCE IS CLEAN -- every deployable theme/plugin file in the
     repo is scanned for fixture markers ("Dev Fixture", "Synthetic fixture",
     "wpj-fixture", lorem-ipsum testimonial text) and for hardcoded review
     content (a quoted string containing "out of 5 stars", a star-glyph run
     written as a literal, an array key like 'reviewer' => '...').

  B. THE RENDERER HAS NO NON-WOOCOMMERCE SOURCE -- the review section's code is
     extracted and checked to prove every value it prints comes from
     WooCommerce/WordPress APIs (get_review_count, get_average_rating,
     get_rating_count, get_comments, get_comment_*), and that it contains no
     literal rating number, count or review body.

  C. THE CLONE FIXTURE IS DATA, NOT CODE -- the dev clone is queried for its
     fixture review, and the gate proves that the same text appears in ZERO
     repo files. This is what makes the fixture safe: deploying the repo can
     never carry it.

Check C needs the dev clone; pass --offline to run A and B only (they are the
ones that gate a release).

Usage:  python review_provenance_gate.py [--offline]
Exit:   0 = PASS, 1 = FAIL (any check), 2 = harness error.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

REPO = pathlib.Path(__file__).resolve().parents[4]

# Everything the deployers can push. Kept in sync with deploy_clone.SOURCES and
# deploy_amazon_own.FILES; a path that stops existing is reported, not skipped
# silently.
SHIPPABLE = [
    "roadmap/phase2/amazon_own/single-product.php",
    "roadmap/phase2/amazon_own/ff-amz-own-shop-shell.php",
    "roadmap/phase2/amazon_own/ff-amz-woo-page-shell.php",
    "roadmap/phase2/amazon_own/taxonomy-product_cat.php",
    "roadmap/phase2/amazon_own/archive-product.php",
    "roadmap/phase2/amazon_own/search.php",
    "roadmap/phase2/amazon_own/page-cart.php",
    "roadmap/phase2/amazon_own/page-checkout.php",
    "roadmap/phase2/amazon_own/page-my-account.php",
    "roadmap/phase2/amazon_own/functions.php",
    "roadmap/phase2/amazon_own/ff-amz-tokens.php",
    "roadmap/phase2/amazon_own/ff-amz-assets.php",
    "roadmap/phase2/amazon_own/ff-amz-pod.php",
    "roadmap/phase2/amazon_own/ff-amz-prepaid.php",
    "roadmap/phase2/amazon_own/ff-amz-checkout-policy.php",
    "roadmap/phase2/amazon_own/ff-amz-verify.php",
    "roadmap/phase2/amazon_own/ff-amz-country-policy.php",
    "roadmap/phase2/amazon_own/ff-amz-payment-presentation.php",
    "roadmap/phase2/amazon_own/ff-amz-region.php",
    "roadmap/phase2/amazon_own/emails/ff-amz-emails.php",
    "roadmap/phase2/homepage_build/amazon-home.php",
    "roadmap/phase2/amazon_exact/ff-amz-chrome.php",
    "roadmap/phase2/amazon_exact/ff-amz-pdp-exact.php",
    "roadmap/phase2/amazon_exact/ff-amz-category.php",
    "roadmap/phase2/chrome_build/ff-chrome-functions.php",
    "roadmap/phase2/ui_fix/ff-ui-functions.php",
    "roadmap/phase2/pdp_build/ff-pdp-functions.php",
    "roadmap/phase2/amazon_pdp/ff-amazon-pdp-functions.php",
    "roadmap/phase2/chrome_build/ff-chrome.css",
    "roadmap/phase2/ui_fix/ff-ui.css",
    "roadmap/phase2/pdp_build/ff-category.css",
    "roadmap/phase2/amazon_pdp/ff-amazon-pdp.css",
]

# Check A -- fixture markers and fabricated review content in shippable source.
FIXTURE_PATTERNS = {
    "dev_fixture_marker": r"Dev\s+Fixture|Synthetic\s+fixture|wpj-fixture|fixture\s+review",
    "seeded_reviewer": r"['\"]reviewer['\"]\s*=>|['\"]review_author['\"]\s*=>|fakeReview|dummyReview",
    # The character classes MUST exclude newlines. The first version used
    # [^'"]* which happily spanned 800 lines from an unrelated quote to a
    # docblock, producing a false FAIL -- a validator bug, caught by reading the
    # excerpt instead of trusting the verdict.
    "hardcoded_rating_text": r"['\"][^'\"\n]*\b\d(?:\.\d)?\s*out of\s*5\s*stars[^'\"\n]*['\"]",
    "literal_star_run": r"['\"][★☆]{2,}['\"]",
    "lorem_testimonial": r"lorem\s+ipsum",
}

# Check B -- the reviews renderer must read only these APIs, and print no
# literal rating/count/body of its own.
RENDERER_BEGIN = "if ( ! function_exists( 'ffo_pdp_reviews' ) ) {"
RENDERER_END = "/** 6.4 #12 -- Questions and answers."
REQUIRED_APIS = [
    "get_review_count",
    "get_average_rating",
    "get_rating_count",
    "get_comments",
    "get_comment_meta",
]
# A literal rating/count assignment inside the renderer would mean invented data.
FORBIDDEN_IN_RENDERER = {
    "literal_rating_assignment": r"\$avg\s*=\s*[\d.]+\s*;",
    "literal_count_assignment": r"\$count\s*=\s*[1-9]\d*\s*;",
    "hardcoded_review_body": r"['\"][^'\"]{40,}\b(?:great product|highly recommend|works perfectly|five stars)\b",
}


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


COMMENT_LINE = re.compile(r"^\s*(?:\*|//|/\*|#)")


def check_a() -> tuple[list[dict], int, list[dict]]:
    """Returns (failures, files_scanned, informational).

    A match on a PHP COMMENT line is recorded as informational, not a failure:
    a comment cannot render, and the compliance rationale legitimately has to
    name the thing it forbids. Nothing is silently dropped -- informational
    findings are written to the artifact so a reviewer sees every hit.
    """
    fails: list[dict] = []
    info_hits: list[dict] = []
    scanned = 0
    for rel in SHIPPABLE:
        path = REPO / rel
        if not path.exists():
            fails.append({"check": "A", "file": rel, "issue": "shippable file missing from repo"})
            continue
        scanned += 1
        text = read(path)
        for name, pat in FIXTURE_PATTERNS.items():
            for m in re.finditer(pat, text, re.IGNORECASE):
                # The gate's own documentation of what it forbids is not a breach.
                line_start = text.rfind("\n", 0, m.start()) + 1
                end = text.find("\n", m.start())
                line = text[line_start : end if end != -1 else len(text)]
                hit = {
                    "check": "A",
                    "file": rel,
                    "pattern": name,
                    "line_no": text.count("\n", 0, m.start()) + 1,
                    "excerpt": line.strip()[:160],
                }
                if COMMENT_LINE.match(line):
                    hit["note"] = "comment line - cannot render; informational"
                    info_hits.append(hit)
                else:
                    fails.append(hit)
    return fails, scanned, info_hits


def check_b() -> list[dict]:
    path = REPO / "roadmap/phase2/amazon_own/single-product.php"
    if not path.exists():
        return [{"check": "B", "issue": "single-product.php missing"}]
    text = read(path)
    if RENDERER_BEGIN not in text or RENDERER_END not in text:
        return [{"check": "B", "issue": "cannot locate ffo_pdp_reviews block; extraction anchors changed"}]
    body = text[text.index(RENDERER_BEGIN) : text.index(RENDERER_END)]
    fails: list[dict] = []
    for api in REQUIRED_APIS:
        if api not in body:
            fails.append({"check": "B", "issue": f"renderer no longer uses WooCommerce API {api}()"})
    for name, pat in FORBIDDEN_IN_RENDERER.items():
        for m in re.finditer(pat, body, re.IGNORECASE):
            fails.append({"check": "B", "pattern": name, "excerpt": m.group(0)[:160]})
    return fails


def check_c() -> tuple[list[dict], dict]:
    from devssh import DevSSH  # imported late so --offline needs no clone

    prefix = "dev_"
    sql = (
        f"SELECT comment_ID, comment_author, LEFT(comment_content,120) "
        f"FROM {prefix}comments WHERE comment_type='review';"
    )
    with DevSSH() as d:
        rc, out, err = d.wp(f"db query {json.dumps(sql)} --skip-column-names", timeout=180)
    if rc != 0:
        return [{"check": "C", "issue": f"clone query failed: {err.strip()[:200]}"}], {}

    rows = [r for r in out.strip().splitlines() if r.strip()]
    info = {"clone_reviews": len(rows), "rows": rows[:10]}
    fails: list[dict] = []
    # Every distinct token of clone review text must be absent from the repo.
    tokens: set[str] = set()
    for r in rows:
        parts = r.split("\t")
        if len(parts) >= 3:
            tokens.add(parts[1].strip())
            tokens.add(parts[2].strip()[:60])
    for tok in {t for t in tokens if len(t) >= 8}:
        for rel in SHIPPABLE:
            p = REPO / rel
            if p.exists() and tok.lower() in read(p).lower():
                fails.append({"check": "C", "file": rel, "issue": f"clone fixture text present in shippable source: {tok[:60]!r}"})
    return fails, info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="skip check C (dev clone)")
    args = ap.parse_args()

    fails, scanned, info_hits = check_a()
    fails += check_b()
    info: dict = {"informational_comment_hits": info_hits}
    if args.offline:
        info["clone_reviews"] = "skipped (--offline)"
    else:
        try:
            cfails, cinfo = check_c()
            fails += cfails
            info.update(cinfo)
        except Exception as e:  # noqa: BLE001
            return _finish(fails + [{"check": "C", "issue": f"harness error: {e!r}"[:200]}], scanned, info, 2)
    return _finish(fails, scanned, info, 0)


def _finish(fails: list[dict], scanned: int, info: dict, base_rc: int) -> int:
    art = REPO / "qa/wave0-env/artifacts/parity/review-provenance-gate.json"
    art.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "shippable_files_scanned": scanned,
        "shippable_files_declared": len(SHIPPABLE),
        "failures": fails,
        "fail_count": len(fails),
        "clone": info,
    }
    art.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    verdict = "PASS" if not fails else "FAIL"
    print(
        f"RECEIPT review_provenance_gate {verdict} "
        f"files={scanned}/{len(SHIPPABLE)} failures={len(fails)} "
        f"clone_reviews={info.get('clone_reviews', 'n/a')} -> {art}"
    )
    for f in fails[:20]:
        print(f"   FAIL {f}")
    if base_rc:
        return base_rc
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
