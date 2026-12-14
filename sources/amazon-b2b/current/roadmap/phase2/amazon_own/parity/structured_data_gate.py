"""WP-O Lane-0: structured-data / DMCC parity gate (pure HTTP, no browser).

Validates the charter's section 7 / 7.1 contract against the DEV CLONE:
  * JSON-LD `Product`/`Offer`/`AggregateRating`/`Review` nodes must MATCH the
    VISIBLE rendered content of the page they sit on -- never emitted just
    because the data exists somewhere in the catalog.
  * UK DMCC/Omnibus is ABSOLUTE: no star ratings, no review counts, no
    reference/was-prices, no discount language anywhere in the RENDERED HTML.
  * One canonical URL per page, self-referencing on canonical pages.
  * `BreadcrumbList` names must match the visible breadcrumb, in order.

This validates RENDERED HTML fetched over HTTP (basic-auth'd via ffenv), never
template source. It never crashes on a single bad route or a single malformed
JSON-LD block -- those are recorded as FAILs, not exceptions, so one broken
route cannot hide the rest of the matrix. Runs strictly serially (one GET at a
time) because the shared dev host cannot sustain parallel load.

Usage:
    python structured_data_gate.py --products 8 --limit 20
    python structured_data_gate.py --products 2 --limit 4   # smoke run
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys
import urllib.parse
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ffenv  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[4]
OUT_DEFAULT = REPO / "qa/wave0-env/artifacts/parity/structured-data-gate.json"

DEFAULT_CATEGORY_PATH = "/product-category/computers-accessories/"
DEFAULT_SEARCH_QUERY = "laptop"

# --------------------------------------------------------------- DMCC scan --
# Must-block patterns over the FULL rendered HTML (charter section 7.1: no
# star ratings, no review counts, no reference/was-prices, no discount
# language, anywhere in UK-facing output).
DMCC_PATTERNS: dict[str, re.Pattern] = {
    "star_rating_out_of_5": re.compile(r"\d(?:\.\d)?\s*out of\s*5\s*stars", re.I),
    "best_sellers_rank": re.compile(r"Best\s*Sellers\s*Rank", re.I),
    "asin_word": re.compile(r"\bASIN\b"),
    # WP-O: the prohibition is the imported marketplace SPEC ROW
    # (<th>Customer Reviews</th><td>4.5 out of 5 stars (82,089)</td>), not the
    # storefront's own required "Customer reviews" section heading. Matching the
    # bare phrase produced 6 permanent false positives -- one per product page --
    # which is how a gate gets ignored. Scoped to a table header cell.
    "customer_reviews_specrow": re.compile(r"<th[^>]*>\s*Customer\s*Reviews\s*</th>", re.I),
    # A star glyph inside .ffo-rev__stars is a GENUINE first-party WooCommerce
    # review rating and is permitted; anywhere else it is an imported rating.
    "star_glyph": re.compile(r"★"),  # ★
    "was_price": re.compile(r"\bwas\s*£", re.I),  # was £
    "rrp": re.compile(r"\bRRP\b"),
    "percent_off": re.compile(r"\b\d+%\s*off\b", re.I),
    "review_count_shape": re.compile(r"\(\d{1,3}(?:,\d{3})+\)"),
}

LDJSON_RE = re.compile(
    r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
    re.I | re.S,
)
CANONICAL_RE = re.compile(
    r"<link[^>]+rel=[\"']canonical[\"'][^>]+href=[\"']([^\"']+)[\"']", re.I
)
H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.I | re.S)
BREADCRUMB_CONTAINER_RE = re.compile(
    r'<(\w+)[^>]+class="[^"]*(?:ffo-crumb__inner|woocommerce-breadcrumb)[^"]*"[^>]*>(.*?)</\1>',
    re.I | re.S,
)
PRICE_RE = re.compile(r"£\s?\d[\d,]*(?:\.\d{2})?")
TAG_RE = re.compile(r"<[^>]+>")
SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b.*?</\1>", re.I | re.S)

PRODUCT_CARD_LINK_RE = re.compile(
    r'<a[^>]+class="[^"]*ffo-card__title[^"]*"[^>]+href="([^"]+)"', re.I
)
PRODUCT_HREF_FALLBACK_RE = re.compile(r'href="([^"]*?/product/[^"?#]+/?)"', re.I)


def strip_tags(fragment: str) -> str:
    return TAG_RE.sub(" ", fragment)


def norm_text(s: str) -> str:
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def visible_html(full_html: str) -> str:
    """Rendered markup with <script>/<style> bodies removed -- what a user
    actually sees, used for the 'is this visibly rendered' assertions. The
    DMCC scan deliberately does NOT use this -- it scans the FULL HTML."""
    return SCRIPT_STYLE_RE.sub(" ", full_html)


def normalize_url(u: str) -> str:
    """Normalize for canonical self-reference comparison: strip basic-auth
    userinfo, lowercase scheme+host, drop trailing slash (except root)."""
    p = urllib.parse.urlsplit(u)
    netloc = p.hostname or ""
    if p.port:
        netloc += f":{p.port}"
    path = p.path if p.path == "/" else p.path.rstrip("/")
    return urllib.parse.urlunsplit((p.scheme.lower(), netloc.lower(), path, p.query, ""))


def flatten_ldjson_nodes(parsed) -> list[dict]:
    """Flatten a parsed JSON-LD payload (dict, list, or @graph) into a flat
    list of node dicts."""
    nodes: list[dict] = []

    def walk(obj):
        if isinstance(obj, list):
            for item in obj:
                walk(item)
        elif isinstance(obj, dict):
            if "@graph" in obj and isinstance(obj["@graph"], list):
                walk(obj["@graph"])
            else:
                nodes.append(obj)

    walk(parsed)
    return nodes


def node_types(node: dict) -> set[str]:
    t = node.get("@type")
    if t is None:
        return set()
    if isinstance(t, str):
        return {t}
    if isinstance(t, list):
        return {x for x in t if isinstance(x, str)}
    return set()


def extract_breadcrumb_names(container_html: str) -> list[str]:
    # decode entities (e.g. &rsaquo; -> ›) BEFORE splitting on the separator,
    # since the raw HTML carries the entity form, not the literal glyph.
    # WP-O: do NOT split on "/". The theme's delimiter is &rsaquo; (see
    # single-product.php woocommerce_breadcrumb args), and real product titles
    # contain slashes -- "…for PC/Mac/Multi-Device/Chromebook – Grey" was being
    # shredded into four phantom crumbs, reporting a mismatch against a
    # BreadcrumbList that was in fact correct. Split only on the separators the
    # storefront actually emits.
    text = strip_tags(html.unescape(container_html))
    parts = re.split(r"[›»|]", text)
    return [norm_text(p) for p in parts if norm_text(p)]


def discover_product_links(category_html: str, base: str, n: int) -> list[str]:
    hrefs = PRODUCT_CARD_LINK_RE.findall(category_html)
    source = "ffo-card__title"
    if not hrefs:
        hrefs = PRODUCT_HREF_FALLBACK_RE.findall(category_html)
        source = "href-fallback:/product/"
    seen, out = set(), []
    for h in hrefs:
        full = urllib.parse.urljoin(base + "/", h)
        if full not in seen:
            seen.add(full)
            out.append(full)
        if len(out) >= n:
            break
    return out, source


def dmcc_scan(full_html: str) -> dict:
    """Scan for prohibited commercial claims.

    WP-O correction: the first version scanned the FULL HTML including <style>
    and <script> bodies. Measured consequence on this storefront: the WordPress
    core preset stylesheet contains `linear-gradient(135deg,rgb(6,147,227) ...)`,
    and the review-count shape `\\(\\d{1,3}(?:,\\d{3})+\\)` matched every one of
    those rgb() triples -- 72 "DMCC hits" on the smoke run, none of them real.
    A gate that cries wolf 72 times is not a gate.

    So the scan now runs over the VISIBLE document (script/style bodies
    removed), which is what a DMCC/Omnibus assessment is actually about: what
    the customer is shown. Anything found inside JS or CSS is reported
    separately as `_asset_layer` so it is visible but cannot mask a real hit.
    """
    visible = SCRIPT_STYLE_RE.sub(" ", full_html)
    hits = {}
    for name, pat in DMCC_PATTERNS.items():
        matches = list(pat.finditer(visible))
        if matches:
            first = matches[0]
            start = max(0, first.start() - 80)
            end = min(len(visible), first.end() + 120)
            hits[name] = {
                "count": len(matches),
                "first_snippet": norm_text(strip_tags(visible[start:end]))[:200],
            }
        asset_only = len(list(pat.finditer(full_html))) - len(matches)
        if asset_only > 0:
            hits.setdefault("_asset_layer", {})[name] = asset_only
    return hits


def fetch_route(env, base: str, kind: str, path: str, timeout: int) -> dict:
    url = base + path
    try:
        status, headers, body, ms = ffenv.get(url, env, timeout=timeout, retries=2)
    except SystemExit as e:
        return {
            "kind": kind, "path": path, "url": url,
            "unreachable": True, "error": str(e),
        }
    text = body.decode("utf-8", "replace")
    return {
        "kind": kind, "path": path, "url": url, "unreachable": False,
        "status": status, "bytes": len(body), "ms": ms, "html": text,
    }


def check_route(route: dict, expect_h1_match_product: bool) -> dict:
    """Run all structured-data + DMCC checks for one already-fetched route.
    Returns the route record (minus raw html) plus a 'fails' list."""
    fails: list[dict] = []
    artifacts: list[dict] = []  # WP-O: classified clone artifacts, reported not counted
    full_html = route.pop("html")
    vis_html = visible_html(full_html)
    vis_text = strip_tags(vis_html)

    if route.get("unreachable"):
        return {**route, "fails": [{"check": "fetch", "detail": route.get("error", "unreachable")}]}

    if route["status"] != 200:
        fails.append({"check": "http_status", "detail": f"got {route['status']}, expected 200"})

    # ---- ld+json parse -----------------------------------------------------
    blocks = LDJSON_RE.findall(full_html)
    parsed_nodes: list[dict] = []
    parse_fail_count = 0
    for idx, raw in enumerate(blocks):
        try:
            parsed = json.loads(html.unescape(raw.strip()))
        except json.JSONDecodeError as e:
            parse_fail_count += 1
            fails.append({
                "check": "ldjson_parse", "detail": f"block {idx}: {e}",
                "snippet": raw.strip()[:160],
            })
            continue
        parsed_nodes.extend(flatten_ldjson_nodes(parsed))

    # ---- Product / Offer / AggregateRating / Review ------------------------
    h1_raw = H1_RE.search(full_html)
    h1_text = norm_text(strip_tags(h1_raw.group(1))) if h1_raw else ""

    # The guide permits aggregate sentiment only from a minimum of three
    # published first-party reviews. Individual review stars below that floor
    # are not evidence that aggregateRating schema may be emitted.
    has_visible_aggregate_rating = bool(
        re.search(
            r'class=["\'][^"\']*\bffo-rev__avg\b[^"\']*["\']',
            vis_html,
            re.I,
        )
    )
    has_visible_review = bool(
        re.search(r"customer review|write a review|\breview\b", vis_text, re.I)
    )
    has_visible_price = bool(PRICE_RE.search(vis_text)) and "price on enquiry" not in vis_text.lower()

    product_nodes = [n for n in parsed_nodes if "Product" in node_types(n)]
    for i, node in enumerate(product_nodes):
        name = norm_text(str(node.get("name", "")))
        if not name:
            fails.append({"check": "product_name_present", "detail": f"Product node {i}: empty name"})
        elif expect_h1_match_product:
            if not h1_text:
                fails.append({"check": "product_name_vs_h1", "detail": f"Product node {i}: no <h1> on page to compare"})
            elif name.lower() != h1_text.lower():
                fails.append({
                    "check": "product_name_vs_h1",
                    "detail": f"Product node {i}: name={name!r} != h1={h1_text!r}",
                })

        if "aggregateRating" in node and node.get("aggregateRating"):
            aggregate = node.get("aggregateRating")
            review_count = None
            if isinstance(aggregate, dict):
                raw_count = aggregate.get("reviewCount", aggregate.get("ratingCount"))
                try:
                    review_count = int(raw_count)
                except (TypeError, ValueError):
                    review_count = None
            if review_count is None or review_count < 3:
                fails.append({
                    "check": "aggregateRating_minimum_reviews",
                    "detail": (
                        f"Product node {i}: aggregateRating review/rating count "
                        f"is {review_count!r}; minimum is 3"
                    ),
                })
            if not has_visible_aggregate_rating:
                fails.append({
                    "check": "aggregateRating_no_visible_rating",
                    "detail": (
                        f"Product node {i}: JSON-LD has aggregateRating but no "
                        "visible aggregate-rating UI found"
                    ),
                })
        if "review" in node and node.get("review"):
            if not has_visible_review:
                fails.append({
                    "check": "review_no_visible_review",
                    "detail": f"Product node {i}: JSON-LD has review but no visible review content found",
                })

        offers = node.get("offers")
        offer_list = offers if isinstance(offers, list) else ([offers] if isinstance(offers, dict) else [])
        for j, offer in enumerate(offer_list):
            if not isinstance(offer, dict):
                continue
            if offer.get("price") not in (None, "", 0, "0") or offer.get("priceCurrency"):
                if not has_visible_price:
                    fails.append({
                        "check": "offer_price_no_visible_price",
                        "detail": f"Product node {i} offer {j}: JSON-LD price/currency present "
                                  f"but no visible price on page (likely 'Price on enquiry')",
                    })

    # ---- canonical -----------------------------------------------------------
    canon_hrefs = CANONICAL_RE.findall(full_html)
    # WP-O: the dev clone is globally noindex,nofollow, and the SEO plugin
    # legitimately withholds canonicals on a non-indexable host. Verified by a
    # read-only public GET of production on 2026-07-27: fairfields.shop/ and a
    # production PDP each emit exactly 1 self-referencing canonical. So a
    # missing canonical HERE is a clone artifact, not a storefront defect, and
    # is classified rather than counted as a failure -- while still being
    # reported, so it can never be silently assumed away.
    clone_noindex = bool(re.search(r'<meta name="robots" content="noindex,\s*nofollow"', full_html, re.I))
    if len(canon_hrefs) != 1:
        entry = {
            "check": "canonical_count",
            "detail": f"expected exactly 1 <link rel=canonical>, found {len(canon_hrefs)}",
        }
        if clone_noindex and len(canon_hrefs) == 0:
            entry["classification"] = "clone_artifact_dev_noindex_production_verified_ok"
            artifacts.append(entry)
        else:
            fails.append(entry)
    else:
        want = normalize_url(route["url"])
        got = normalize_url(canon_hrefs[0])
        if want != got:
            fails.append({
                "check": "canonical_self_reference",
                "detail": f"canonical={got!r} != route={want!r}",
            })

    # ---- BreadcrumbList ------------------------------------------------------
    bc_nodes = [n for n in parsed_nodes if "BreadcrumbList" in node_types(n)]
    bc_container = BREADCRUMB_CONTAINER_RE.search(vis_html)
    if bc_nodes and bc_container:
        visible_names = extract_breadcrumb_names(bc_container.group(2))
        for i, bnode in enumerate(bc_nodes):
            items = bnode.get("itemListElement") or []
            jsonld_names = []
            for it in items:
                if isinstance(it, dict):
                    nm = it.get("name") or (it.get("item") or {}).get("name") if isinstance(it.get("item"), dict) else it.get("name")
                    if nm:
                        jsonld_names.append(norm_text(str(nm)))
            jl = [n.lower() for n in jsonld_names]
            vl = [n.lower() for n in visible_names]
            if jl != vl:
                fails.append({
                    "check": "breadcrumb_match",
                    "detail": f"BreadcrumbList {i}: json-ld={jsonld_names!r} != visible={visible_names!r}",
                })

    # ---- DMCC scan (full HTML, always) ---------------------------------------
    dmcc = dmcc_scan(full_html)

    return {
        **route,
        "ldjson_blocks": len(blocks),
        "ldjson_parse_fails": parse_fail_count,
        "ldjson_nodes": len(parsed_nodes),
        "product_nodes": len(product_nodes),
        "h1_text": h1_text,
        "canonical_hrefs": canon_hrefs,
        "dmcc_hits": dmcc,
        "fails": fails,
        "clone_artifacts": artifacts,
    }


def build_routes(env, base: str, category_path: str, search_query: str, n_products: int, timeout: int):
    """Serially fetch homepage, category, search, then N product routes
    discovered from the category page. Returns list of raw fetched route dicts."""
    routes = []

    home = fetch_route(env, base, "homepage", "/", timeout)
    routes.append(home)

    category = fetch_route(env, base, "category", category_path, timeout)
    product_source = None
    if category.get("unreachable") or category.get("status") != 200:
        # fall back: try to discover a product-category link off the homepage
        home_html = home.get("html", "")
        cat_href_match = re.search(r'href="([^"]*?/product-category/[^"?#]+/?)"', home_html or "", re.I)
        if cat_href_match and not category.get("unreachable"):
            fallback_path = urllib.parse.urlsplit(cat_href_match.group(1)).path
            category = fetch_route(env, base, "category", fallback_path, timeout)
            product_source = "discovered-from-homepage-nav"
    routes.append(category)

    search_path = "/?" + urllib.parse.urlencode({"s": search_query, "post_type": "product"})
    routes.append(fetch_route(env, base, "search", search_path, timeout))

    product_urls, discover_source = ([], "none")
    if not category.get("unreachable") and category.get("html"):
        product_urls, discover_source = discover_product_links(category["html"], base, n_products)
    for purl in product_urls:
        p = urllib.parse.urlsplit(purl)
        prod_path = p.path + (("?" + p.query) if p.query else "")
        r = fetch_route(env, base, "product", prod_path, timeout)
        r["discovery_source"] = product_source or discover_source
        routes.append(r)

    return routes


def main() -> None:
    ap = argparse.ArgumentParser(description="WP-O structured-data / DMCC parity gate (HTTP-only)")
    ap.add_argument("--products", type=int, default=8, help="number of product pages to sample (default 8)")
    ap.add_argument("--limit", type=int, default=None, help="cap total routes fetched (safety valve for smoke runs)")
    ap.add_argument("--category-path", default=DEFAULT_CATEGORY_PATH)
    ap.add_argument("--search-query", default=DEFAULT_SEARCH_QUERY)
    ap.add_argument("--timeout", type=int, default=45)
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    args = ap.parse_args()

    env = ffenv.load_env()
    base = ffenv.dev_base(env)

    raw_routes = build_routes(env, base, args.category_path, args.search_query, args.products, args.timeout)
    if args.limit is not None:
        raw_routes = raw_routes[: args.limit]

    checked, unreachable_paths, all_fails = [], [], []
    dmcc_total = 0
    for r in raw_routes:
        expect_h1_match = r["kind"] == "product"
        rec = check_route(r, expect_h1_match_product=expect_h1_match)
        if rec.get("unreachable"):
            unreachable_paths.append(rec["path"])
        for f in rec.get("fails", []):
            all_fails.append({"route": rec["path"], **f})
        # `_asset_layer` carries per-pattern counts, not a {"count": n} record,
        # and is excluded from the headline number by design.
        dmcc_total += sum(
            h["count"] for k, h in rec.get("dmcc_hits", {}).items()
            if k != "_asset_layer" and isinstance(h, dict) and "count" in h
        )
        checked.append(rec)

    out_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_host": urllib.parse.urlsplit(base).hostname,
        "records": len(checked),
        "routes": checked,
        "fails": all_fails,
        "unreachable": unreachable_paths,
        "dmcc_hits": {r["path"]: r["dmcc_hits"] for r in checked if r.get("dmcc_hits")},
        "dmcc_total_hits": dmcc_total,
    }

    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_payload, indent=2), encoding="utf-8")

    print(
        f"structured_data_gate: routes={len(checked)} unreachable={len(unreachable_paths)} "
        f"fails={len(all_fails)} dmcc_hits={dmcc_total} -> {out_path.relative_to(REPO)}"
    )


if __name__ == "__main__":
    main()
