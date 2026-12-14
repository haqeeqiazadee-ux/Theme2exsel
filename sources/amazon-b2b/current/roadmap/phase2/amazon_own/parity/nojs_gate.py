"""WP-O Lane-0: no-JS server-rendering parity gate.

Charter section 7/7.1 requires that structured data and core commerce surfaces
reflect what is ACTUALLY server-rendered, not what a JS runtime paints in
afterwards. This script loads a fixed route set on the dev clone with
JavaScript DISABLED in the browser context and asserts:
  * every route returns HTTP 200 with a non-empty <h1>/title;
  * primary nav links, the search form, and product links are real
    <a href>/<form action> elements (not JS-only handlers);
  * cart/account links resolve to server-rendered pages when followed
    directly (JS still off);
  * PDP breadcrumb/gallery/buy-box CTA are non-empty;
  * optional PDP specs are reported without requiring fabricated fallback data;
  * horizontal overflow (scrollWidth - clientWidth) at 320/375/1024/1920.

Uses Python Playwright directly (confirmed installed: `python -c "import
playwright"` succeeds and a chromium build is present) -- no Node subprocess
needed. Runs STRICTLY SERIALLY: one browser context / one page / one viewport
at a time. The shared dev host cannot sustain parallel browser jobs and
produces garbage numbers under load, so no threading/asyncio concurrency here.

Usage:
    python nojs_gate.py                 # all 5 routes x 4 viewports
    python nojs_gate.py --limit 2        # smoke: home + category only
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.parse
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ffenv  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[4]
OUT_DEFAULT = REPO / "qa/wave0-env/artifacts/parity/nojs-gate.json"

VIEWPORTS = [
    {"id": "w320", "width": 320, "height": 900},
    {"id": "w375", "width": 375, "height": 900},
    {"id": "w1024", "width": 1024, "height": 900},
    {"id": "w1920", "width": 1920, "height": 1080},
]
LANDMARK_VIEWPORT_ID = "w1024"  # deep landmark/emptiness checks run once, here

FALLBACK_CART_PATH = "/cart/"
FALLBACK_ACCOUNT_PATH = "/my-account/"
DEFAULT_CATEGORY_PATH = "/product-category/computers-accessories/"

JS_EVAL = r"""
() => {
  const bad = (h) => !h || h === '#' || h.startsWith('javascript:');
  const navLinks = Array.from(document.querySelectorAll('.ff-amz-nav a, nav a'))
    .map(a => ({ href: a.getAttribute('href'), text: (a.textContent || '').trim() }))
    .filter(a => !bad(a.href));
  const searchForm = document.querySelector('form.ff-amz-search, form[role="search"], form.search');
  const productLinks = Array.from(document.querySelectorAll('a.ffo-card__title, a.ffo-card__img'))
    .map(a => a.getAttribute('href'))
    .filter(h => !bad(h));
  const cartLink = document.querySelector('a.ff-amz-basket, a[href*="/cart/"]');
  const accountLink = document.querySelector('a.ff-amz-account, a[href*="/my-account/"]');
  const nonEmpty = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    return (el.textContent || '').trim().length > 0 || el.querySelectorAll('img,svg,button,input').length > 0;
  };
  return {
    title: document.title || '',
    h1: (document.querySelector('h1') || {}).textContent || '',
    navLinkCount: navLinks.length,
    navLinksSample: navLinks.slice(0, 8),
    searchFormPresent: !!searchForm,
    searchFormAction: searchForm ? (searchForm.getAttribute('action') || '') : null,
    productLinkCount: productLinks.length,
    productLinksSample: productLinks.slice(0, 5),
    cartHref: cartLink ? cartLink.getAttribute('href') : null,
    accountHref: accountLink ? accountLink.getAttribute('href') : null,
    breadcrumbNonEmpty: nonEmpty('.ffo-crumb__inner, .woocommerce-breadcrumb'),
    galleryNonEmpty: nonEmpty('.ffo-gallery'),
    buyboxNonEmpty: nonEmpty('.ffo-buybox'),
    specsNonEmpty: nonEmpty('#ffo-specs, .ffo-specs-preview'),
    overflowPx: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  };
}
"""

OVERFLOW_ONLY_JS = (
    "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
)


def load_one(
    playwright_mod,
    base_context_args: dict,
    url: str,
    timeout_ms: int,
    deep: bool,
    browser_executable: str | None,
):
    """Open one browser, one context, one page; navigate; collect metrics;
    close everything. Fully serial by construction -- nothing overlaps."""
    launch_args = {}
    if browser_executable:
        launch_args["executable_path"] = browser_executable
    browser = playwright_mod.chromium.launch(**launch_args)
    try:
        ctx = browser.new_context(**base_context_args)
        page = ctx.new_page()
        result = {"url": url}
        try:
            resp = page.goto(url, wait_until="load", timeout=timeout_ms)
            result["status"] = resp.status if resp else None
            if deep:
                result["metrics"] = page.evaluate(JS_EVAL)
            else:
                result["overflow_px"] = page.evaluate(OVERFLOW_ONLY_JS)
                result["title"] = page.title()
        except Exception as e:  # noqa: BLE001 -- never crash the whole run on one route
            result["error"] = f"{type(e).__name__}: {e}"
        finally:
            page.close()
            ctx.close()
        return result
    finally:
        browser.close()


def check_route_result(route_id: str, kind: str, res: dict) -> list[dict]:
    fails = []
    if res.get("error"):
        fails.append({"check": "navigation", "detail": res["error"]})
        return fails
    if res.get("status") != 200:
        fails.append({"check": "http_status", "detail": f"got {res.get('status')}, expected 200"})
    if "metrics" not in res:
        return fails
    m = res["metrics"]
    has_content = bool((m.get("h1") or "").strip()) or bool((m.get("title") or "").strip())
    if not has_content:
        fails.append({"check": "content_present", "detail": "no non-empty <h1> or <title>"})
    if kind in ("homepage", "category", "search"):
        if m.get("navLinkCount", 0) == 0:
            fails.append({"check": "nav_links", "detail": "no real <a href> nav links found"})
        if not m.get("searchFormPresent"):
            fails.append({"check": "search_form", "detail": "no <form> search element found"})
        elif not m.get("searchFormAction"):
            fails.append({"check": "search_form_action", "detail": "search form has no action attribute"})
    if kind == "category":
        if m.get("productLinkCount", 0) == 0:
            fails.append({"check": "product_links", "detail": "no real <a href> product links found on category page"})
    if kind == "product":
        for field, label in (
            ("breadcrumbNonEmpty", "breadcrumb"),
            ("galleryNonEmpty", "gallery"),
            ("buyboxNonEmpty", "buy-box CTA"),
        ):
            v = m.get(field)
            if v is None:
                fails.append({"check": f"pdp_{label}_present", "detail": f"{label} section not found in DOM"})
            elif v is False:
                fails.append({"check": f"pdp_{label}_nonempty", "detail": f"{label} section is empty with JS off"})
    return fails


def check_followed_page(kind: str, res: dict) -> list[dict]:
    fails = []
    if res.get("error"):
        fails.append({"check": "navigation", "detail": res["error"]})
        return fails
    if res.get("status") != 200:
        fails.append({"check": "http_status", "detail": f"got {res.get('status')}, expected 200"})
    m = res.get("metrics", {})
    has_content = bool((m.get("h1") or "").strip()) or bool((m.get("title") or "").strip())
    if not has_content:
        fails.append({"check": "content_present", "detail": f"{kind}: no non-empty <h1>/<title> when followed with JS off"})
    return fails


def main() -> None:
    ap = argparse.ArgumentParser(description="WP-O no-JS server-rendering parity gate")
    ap.add_argument("--limit", type=int, default=None, help="cap number of ROUTES processed (home,category,product,cart,account order); smoke-run safety valve")
    ap.add_argument("--category-path", default=DEFAULT_CATEGORY_PATH)
    ap.add_argument("--timeout", type=int, default=60000, help="per-navigation timeout in ms")
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    ap.add_argument(
        "--browser-executable",
        default=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"),
        help=(
            "optional Chromium executable; also read from "
            "PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH to decouple the gate from "
            "Python Playwright's bundled-browser revision"
        ),
    )
    args = ap.parse_args()
    if args.browser_executable and not pathlib.Path(args.browser_executable).is_file():
        raise SystemExit(
            f"BLOCKED: browser executable not found: {args.browser_executable}"
        )

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise SystemExit(f"BLOCKED: Python playwright not importable: {e}")

    env = ffenv.load_env()
    base = ffenv.dev_base(env)
    user, pwd = ffenv.require(env, "WP_DEV_HTTP_USER", "WP_DEV_HTTP_PASSWORD")
    ctx_args_base = {"java_script_enabled": False, "http_credentials": {"username": user, "password": pwd}}

    # Ordered route plan; "product" is inserted dynamically once discovered
    # from the category page (no hardcoded product slugs).
    plan = [
        {"id": "home", "kind": "homepage", "path": "/"},
        {"id": "category", "kind": "category", "path": args.category_path},
    ]
    if args.limit is None or args.limit > len(plan):
        plan.append({"id": "product", "kind": "product", "path": None})  # filled in below
    if args.limit is None or args.limit > len(plan):
        plan.append({"id": "cart", "kind": "cart", "path": FALLBACK_CART_PATH})
    if args.limit is None or args.limit > len(plan):
        plan.append({"id": "account", "kind": "account", "path": FALLBACK_ACCOUNT_PATH})
    if args.limit is not None:
        plan = plan[: args.limit]

    routes_out = []
    all_fails = []
    product_url = None
    cart_href_discovered = None
    account_href_discovered = None

    with sync_playwright() as pw:
        for entry in plan:
            rid, kind = entry["id"], entry["kind"]

            if kind == "product":
                if not product_url:
                    failure = {
                        "route": rid,
                        "check": "product_discovery",
                        "detail": (
                            "required PDP route could not be discovered from "
                            "the category page"
                        ),
                    }
                    all_fails.append(failure)
                    routes_out.append({
                        "route": rid,
                        "kind": kind,
                        "skipped": True,
                        "reason": failure["detail"],
                        "fails": [{k: v for k, v in failure.items() if k != "route"}],
                    })
                    continue
                path = urllib.parse.urlsplit(product_url).path
                url = product_url
            elif kind == "cart" and cart_href_discovered:
                url = urllib.parse.urljoin(base + "/", cart_href_discovered)
                path = urllib.parse.urlsplit(url).path
            elif kind == "account" and account_href_discovered:
                url = urllib.parse.urljoin(base + "/", account_href_discovered)
                path = urllib.parse.urlsplit(url).path
            else:
                path = entry["path"]
                url = base + path

            overflow = {}
            route_fails = []
            deep_metrics = None

            for vp in VIEWPORTS:
                ctx_args = {**ctx_args_base, "viewport": {"width": vp["width"], "height": vp["height"]}}
                deep = vp["id"] == LANDMARK_VIEWPORT_ID
                res = load_one(
                    pw,
                    ctx_args,
                    url,
                    args.timeout,
                    deep=deep,
                    browser_executable=args.browser_executable,
                )
                if deep:
                    deep_metrics = res
                    route_fails.extend(check_route_result(rid, kind, res))
                    if "metrics" in res:
                        overflow[vp["id"]] = res["metrics"].get("overflowPx")
                        if kind == "homepage":
                            cart_href_discovered = res["metrics"].get("cartHref") or cart_href_discovered
                            account_href_discovered = res["metrics"].get("accountHref") or account_href_discovered
                        if kind == "category" and not product_url:
                            sample = res["metrics"].get("productLinksSample") or []
                            if sample:
                                product_url = urllib.parse.urljoin(base + "/", sample[0])
                else:
                    overflow[vp["id"]] = res.get("overflow_px")
                    if res.get("error"):
                        route_fails.append({"check": f"navigation_{vp['id']}", "detail": res["error"]})
                    elif res.get("status") != 200:
                        route_fails.append({"check": f"http_status_{vp['id']}", "detail": f"got {res.get('status')}"})
                overflow_px = overflow.get(vp["id"])
                if isinstance(overflow_px, (int, float)) and overflow_px > 0:
                    route_fails.append({
                        "check": f"horizontal_overflow_{vp['id']}",
                        "detail": f"document overflows viewport by {overflow_px}px",
                    })

            rec = {
                "route": rid, "kind": kind, "path": path, "url": url,
                "status": (deep_metrics or {}).get("status"),
                "overflow_px": overflow,
                "landmarks": (deep_metrics or {}).get("metrics"),
                "fails": route_fails,
            }
            for f in route_fails:
                all_fails.append({"route": rid, **f})
            routes_out.append(rec)

        # ---- follow cart/account links directly (JS still off) -------------
        for kind, href, fallback in (
            ("cart_followed", cart_href_discovered, FALLBACK_CART_PATH),
            ("account_followed", account_href_discovered, FALLBACK_ACCOUNT_PATH),
        ):
            already_ran = any(r.get("kind") in ("cart", "account") for r in routes_out)
            if args.limit is not None and not already_ran:
                continue  # respect --limit smoke scope; don't add unplanned loads
            target = urllib.parse.urljoin(base + "/", href) if href else base + fallback
            ctx_args = {**ctx_args_base, "viewport": {"width": 1024, "height": 900}}
            res = load_one(
                pw,
                ctx_args,
                target,
                args.timeout,
                deep=True,
                browser_executable=args.browser_executable,
            )
            fails = check_followed_page(kind, res)
            for f in fails:
                all_fails.append({"route": kind, **f})
            routes_out.append({
                "route": kind, "kind": kind, "url": target,
                "discovered_href": href, "fallback_used": href is None,
                "status": res.get("status"), "landmarks": res.get("metrics"),
                "error": res.get("error"), "fails": fails,
            })

    max_overflow = max(
        (v for r in routes_out for v in (r.get("overflow_px") or {}).values() if isinstance(v, (int, float))),
        default=0,
    )

    out_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_host": urllib.parse.urlsplit(base).hostname,
        "js_enabled": False,
        "viewports": [v["id"] for v in VIEWPORTS],
        "routes": routes_out,
        "fails": all_fails,
        "max_overflow_px": max_overflow,
    }

    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_payload, indent=2), encoding="utf-8")

    print(
        f"nojs_gate: routes={len(routes_out)} fails={len(all_fails)} "
        f"max_overflow_px={max_overflow} -> {out_path.relative_to(REPO)}"
    )
    if all_fails:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
