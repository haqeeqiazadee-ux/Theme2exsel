#!/usr/bin/env python3
"""Envision page gate: every new or re-published product page on envision-connect.com must pass it.

Two layers, one verdict per product:
  data   - catalogue integrity learned in the 2026-11-26 clean-up: one category, a real department leaf in the product's
           own language, no beauty product under an IT category ("Revlon Satin Ink Lipstick" in Ink Cartridges), one
           canonical brand, no services on sale, valid GTIN, unique SKU, clean title, Dutch copy in the matching
           category, no zero price, a photo.
  page   - the guest-rendered page against Product page structure v2 (founder spec, 2026-11-08): blocks in spec order,
           required blocks present, empty blocks left out, breadcrumb = category, byline = brand, EAN shown = GTIN,
           similar products never from another department, "More from" only the same brand, no ratings or reviews,
           no off-site links, no Amazon mentions, videos load on click only, staff panel never public, alt text on
           every photo, working "On this page" links, at most 8 key facts.

  python page_gate.py --ids 79676,122267          check these products
  python page_gate.py --batch <batch folder>      the products of the batch's newest live publish (receipts.jsonl)
  python page_gate.py --since "2026-11-26 18:00"  every published product modified since (UTC)
  python page_gate.py --since-state <file>        same, from the time stored in <file>; the file is advanced only
                                                  when the run completes
Writes the full report to --out (default reports/t2x_envision/page_gate/<stamp>.json) and prints one receipt line.
Exit 0 = every product PASS (warnings allowed), 1 = at least one FAIL, 2 = the gate could not run.
Read-only: it never changes the store. With --upi and --icecat-dir the UPI wins over Icecat for a GTIN's identity; a saved
Icecat record that disagrees is filed as a UPI register proposal (--no-propose: listed in the report only).
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import html as H
import json
import os
import re
import sys
import zlib
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# The SSH login module (live_theme_sync) reads .env.local next to its own checkout. A worktree has no .env.local, so
# PAGE_GATE_PUBLISH_DIR may point at a checkout that has one; credentials are never copied.
PUBLISH = Path(os.environ.get("PAGE_GATE_PUBLISH_DIR") or ROOT / "roadmap" / "phase2" / "amazon_own" / "prototype" / "publish")
sys.path[:0] = [str(HERE), str(PUBLISH)]
import brand_identity  # noqa: E402
import catrules  # noqa: E402
import claims  # noqa: E402

SITE_HOST = "envision-connect.com"
DOCROOT = "domains/xtreme-sols.com/public_html"
WP = "wp --skip-plugins=one-click-demo-import"
CHUNK = 20  # products per collector call (each carries its rendered page)

# Product page structure v2, top to bottom (block ids as the theme renders them).
ORDER = ["crumb", "col-gallery", "col-head", "versions", "at-a-glance", "about", "col-buybox", "accessories", "similar",
         "jump", "specs", "box", "docs", "compliance", "sustainability", "care", "security", "licence", "frommaker",
         "description", "videos", "morebrand", "trust", "buying", "faq", "recent", "freshness"]
ALWAYS = ["crumb", "col-gallery", "gallery", "col-head", "col-buybox", "trust", "freshness"]
# block id -> collector data key: renderable data present => the block must be on the page (FAIL if missing).
# Documents count only when hosted on this site: the theme opens documents on our site and drops off-site links.
DATA_BLOCKS = {"about": "bullets", "specs": "specs", "frommaker": "reasons", "faq": "faq", "videos": "videos",
               "docs": "documents_onsite", "box": "box"}
EXPECT_BLOCKS = ["versions", "at-a-glance", "about", "specs", "box", "docs", "frommaker", "description", "videos"]
NOT_CHECKED_EMPTY ={"recent", "col-buybox", "col-gallery", "col-head", "crumb", "jump", "freshness"}
STAFF = re.compile(r"m360[-_]staff|t2x-staff|Staff only|_t2x_m360_staff", re.I)
REVIEWS = re.compile(r'"aggregateRating"|"@type"\s*:\s*"Review"|class="[^"]*star-rating|out of 5 stars|\bcustomer reviews\b', re.I)
IFRAME_VIDEO = re.compile(r'<iframe[^>]+src="[^"]*(youtube|youtu\.be|vimeo)', re.I)
ZERO_PRICE = re.compile(r"£\s?0[.,]00\b")
PRICE = re.compile(r"[£€]\s?\d")


def link_host(href: str) -> str | None:
    """Host of an absolute or protocol-relative link; None for on-page, relative, mailto: and tel: links."""
    href = H.unescape(href).strip()
    if href.startswith("//"):
        href = "https:" + href
    if not re.match(r"https?://", href, re.I):
        return None
    return (urlparse(href).hostname or "").lower().rstrip(".")


def on_site(host: str) -> bool:
    return host == SITE_HOST or host.endswith("." + SITE_HOST)


# ---------- helpers -------------------------------------------------------------------------------------------------

def text_of(fragment: str) -> str:
    fragment = re.sub(r"<(script|style)\b.*?</\1>", " ", fragment, flags=re.S | re.I)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def block_positions(page: str) -> dict[str, int]:
    """Where each spec block opens (first element carrying that id)."""
    pos = {}
    for bid in ORDER + ["gallery"]:
        m = re.search(r'<[a-z0-9]+\b[^>]*\bid="%s"' % re.escape(bid), page)
        if m:
            pos[bid] = m.start()
    return pos


def block_html(page: str, pos: dict[str, int], bid: str) -> str:
    """A block's markup: from its opening tag to the next spec block (the theme renders them as siblings)."""
    start = pos[bid]
    later = [p for k, p in pos.items() if p > start and k in ORDER]
    end = min(later) if later else len(page)
    return page[start:end]


def chain(cats: dict[str, Any], cid: int) -> list[int]:
    out, seen = [], set()
    while cid and cid not in seen and str(cid) in cats:
        seen.add(cid)
        out.insert(0, cid)
        cid = cats[str(cid)]["parent"]
    return out


def dept_of(cats: dict[str, Any], cid: int) -> int:
    c = chain(cats, cid)
    return c[0] if c else 0


QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', " ": " "})


def norm(s: str) -> str:
    """Compare text the way a buyer reads it: entities decoded, typographic quotes and spaces folded, case ignored."""
    return re.sub(r"\s+", " ", H.unescape(s or "").translate(QUOTES)).strip().lower()


# ---------- data layer -----------------------------------------------------------------------------------------------

def check_data(p: dict[str, Any], cats: dict[str, Any], dup_skus: dict[str, int],
               terms: brand_identity.BrandTerms | None = None, identity: dict[str, Any] | None = None) -> tuple[list, list]:
    fails, warns = [], []
    f = lambda code, msg: fails.append({"check": code, "msg": msg})  # noqa: E731
    w = lambda code, msg: warns.append({"check": code, "msg": msg})  # noqa: E731
    title = p.get("title") or ""
    if p.get("status") != "publish":
        f("D01", f"status is {p.get('status')}, not publish")
    pc = p.get("cats") or []
    has_child = {v["parent"] for v in cats.values()}
    if len(pc) != 1:
        f("D02", f"{len(pc)} categories (exactly one expected)")
    for c in pc:
        info = cats.get(str(c))
        if not info:
            f("D03", f"category {c} does not exist")
            continue
        root = dept_of(cats, c)
        if c in has_child:
            f("D03", f"category '{info['name']}' is a department, not a leaf")
        elif info["parent"] == 0 and c not in catrules.CHILDLESS_DEPARTMENTS:
            f("D03", f"category '{info['name']}' is a legacy flat category outside the department tree")
        elif set(chain(cats, c)) & catrules.LEGACY_BRANCHES:
            f("D03", f"category '{info['name']}' sits under a retired duplicate branch")
        if p.get("lang") and info.get("lang") and info["lang"] != p["lang"]:
            f("D04", f"category '{info['name']}' is in language {info['lang']}, the product is {p['lang']}")
        if catrules.is_beauty_title(title) and c != catrules.BEAUTY and cats.get(str(c), {}).get("name") != "Health & Beauty":
            f("D05", f"beauty product filed under '{info['name']}'")
        if c in catrules.SERVICE_CATS:
            f("D09", f"published in the services category '{info['name']}' (services are not sold)")
        rule = catrules.head_rule(title) if p.get("lang") in ("en", "", None) else None   # rules are English
        if rule and str(rule) in cats and dept_of(cats, rule) != root and not catrules.is_beauty_title(title):
            w("D05", f"title head noun suggests '{cats[str(rule)]['name']}', filed under '{info['name']}'")
    brands = p.get("brands") or []
    if len(brands) != 1:
        (f if len(brands) > 1 else w)("D06", f"{len(brands)} brands (exactly one expected): {brands}")
    for b in brands:
        if b.strip().lower() in catrules.BRAND_ALIASES:
            f("D07", f"brand '{b}' is an alias; use '{catrules.BRAND_ALIASES[b.strip().lower()]}'")
        if b.strip().lower() in catrules.NON_BRANDS:
            f("D07", f"'{b}' is not a brand")
    if catrules.is_service(title):
        f("D09", "service, software or licence on sale (not sold on this store)")
    # D17/D18 (2026-11-30): a title must lead with the product's own brand, and the page brand must be the brand Icecat or the
    # UPI holds for its GTIN ("Canon CAMBRIONIX ..." passed every other check)
    # D17 is judged against the page brand; D18 makes the page brand answer to the identity, so a wrong page brand cannot
    # make a wrong title look consistent
    own = brands[0] if len(brands) == 1 else ""
    if terms is not None and own:
        other = brand_identity.title_conflict(title, own, terms, catrules.BRAND_ALIASES, identity)
        if other:
            f("D17", f"title leads with brand {other}, not the product brand '{own}'")
    elif terms is None:
        w("D17", "no store brand list collected; title brand not checked")
    if identity and len(brands) == 1 and brand_identity.upi_brand_verdict(brands[0], identity) == "unknown":
        w("D18", f"page brand '{brands[0]}': the UPI records this product's brand as unknown (no evidence either way)")
    elif identity and identity.get("brand") and len(brands) == 1 \
            and not brand_identity.brand_agrees(brands[0], identity, catrules.BRAND_ALIASES):
        # controller 2026-11-30: an Icecat brand is strong evidence (FAIL); a UPI-only brand is listed for review (WARN) until
        # the UPI brand keys are cleaned - its keys still hold product lines, parent companies and spelling variants
        (w if identity.get("source") == "UPI" else f)(
            "D18", f"page brand '{brands[0]}' but {identity.get('source', 'identity')} says '{identity['brand']}' for this GTIN")
    g = p.get("gtin") or ""
    if g and not catrules.gtin_ok(g):
        f("D10", f"GTIN '{g}' fails the GS1 check digit")
    if not g:
        w("D10", "no GTIN")
    if p.get("sku") and dup_skus.get(p["sku"], 0) > 1:
        f("D11", f"SKU '{p['sku']}' is on {dup_skus[p['sku']]} published products")
    if not title.strip():
        f("D12", "empty title")
    if catrules.MOJIBAKE.search(title):
        f("D12", "title has broken characters (mojibake)")
    if len(title) > 200:
        w("D12", f"title is {len(title)} characters")
    if re.search(r"\bIT Hardware\s*(\(|$)", title):
        w("D12", "placeholder title ('IT Hardware')")
    if p.get("nl") and "nl_cats" in p:
        want = sorted({p.get("cat_translations", {}).get(str(c)) or c for c in pc})
        if sorted(p["nl_cats"]) != want:
            f("D13", f"Dutch copy {p['nl']} is in categories {p['nl_cats']}, expected {want}")
    price = (p.get("price") or "").strip()
    if price and re.fullmatch(r"0+(\.0+)?", price):
        f("D14", "price is 0")
    if price and not (p.get("regular") or "").strip():
        w("D14", "sale price set without a regular price")
    if not p.get("image"):
        f("D15", "no main photo")
    # D16 (2026-11-27): one row per price key. 178 products carried two _price rows (same value, so nothing showed
    # wrong yet); rows that disagree can put the wrong price on the page.
    for m in p.get("price_meta") or []:
        if m.get("rows", 0) > 1:
            real = [v for v in m.get("values", []) if v.strip()]
            if len(real) > 1:
                f("D16", f"{m['key']} stored {m['rows']} times with different values {real}")
            else:
                w("D16", f"{m['key']} stored {m['rows']} times (same value)")
    return fails, warns


# ---------- page layer -----------------------------------------------------------------------------------------------

def product_area(page: str, pos: dict[str, int]) -> str:
    start = pos.get("crumb", pos.get("col-gallery", 0))
    m = re.search(r'id="freshness"', page)
    end = page.find("</footer>", m.start()) if m else -1
    return page[start:end if end > 0 else len(page)]


def check_page(p: dict[str, Any], page: str, cats: dict[str, Any], cards: dict[str, Any],
               show_prices: bool | None = True) -> tuple[list, list]:
    fails, warns = [], []
    f = lambda code, msg: fails.append({"check": code, "msg": msg})  # noqa: E731
    w = lambda code, msg: warns.append({"check": code, "msg": msg})  # noqa: E731
    if p.get("http") not in (200, None) or not page:
        f("S01", f"page did not render (HTTP {p.get('http')})")
        return fails, warns
    if 'pdp pdp--v2' not in page or f'id="product-{p["id"]}"' not in page:
        f("S01", "not the v2 product template")
        return fails, warns
    pos = block_positions(page)
    for bid in ALWAYS:
        if bid not in pos:
            f("S02", f"required block '{bid}' missing")
    seen = [b for b in ORDER if b in pos]
    by_pos = sorted(seen, key=lambda b: pos[b])
    if by_pos != seen:
        f("S03", "blocks out of spec order: " + " > ".join(by_pos))
    area = product_area(page, pos)
    # breadcrumb = the product's category path
    if "crumb" in pos and p.get("cats"):
        crumb = block_html(page, pos, "crumb").split("</nav>", 1)[0]
        names = [norm(x) for x in re.findall(r"<a [^>]*>(.*?)</a>", crumb, re.S)][1:]
        want = [norm(cats[str(c)]["name"]) for c in chain(cats, p["cats"][0])]
        if names != want:
            f("S04", f"breadcrumb {names} does not match the category path {want}")
        if "uncategori" in norm(crumb):
            f("S04", "breadcrumb shows Uncategorized")
    # byline = brand, codes = GTIN
    head = block_html(page, pos, "col-head") if "col-head" in pos else ""
    brands = p.get("brands") or []
    expect = p.get("expect") or {}
    if brands:
        # language-independent: the byline must link to the brand's own page (theme2exsel_brand_url); the English
        # wording is only the fallback when the collector could not ask the theme
        by = re.search(r'class="byline"[^>]*>(.*?)</p>', head, re.S)
        link = re.search(r'<a\b[^>]*\bhref="([^"]+)"', by.group(1)) if by else None
        if expect.get("brand_url"):
            ok = bool(link) and norm(link.group(1)).rstrip("/") == norm(expect["brand_url"]).rstrip("/")
        else:
            named = re.match(r"brand:\s*(.+?)\s*(?:·|•|\|\s|more from|$)", norm(text_of(by.group(1)))) if by else None
            ok = bool(named) and named.group(1) == norm(brands[0])
        if not ok or (by and norm(brands[0]) not in norm(text_of(by.group(1)))):   # brand names are not translated
            f("S05", f"byline does not name and link the brand '{brands[0]}'")
    g = (p.get("gtin") or "").lstrip("0")
    if g:
        m = re.search(r"<b>EAN</b>\s*([0-9]+)", head)
        if not m:
            w("S06", "EAN not shown in the title block")
        elif m.group(1).lstrip("0") != g:
            f("S06", f"EAN shown {m.group(1)} is not the product's GTIN {p['gtin']}")
    h1 = re.findall(r"<h1\b[^>]*>(.*?)</h1>", area, re.S)
    if len(h1) != 1:
        f("S20", f"{len(h1)} h1 headings in the product area (one expected)")
    elif norm(text_of(h1[0])) != norm(p.get("title")):
        w("S20", "h1 differs from the product title (display name or content gate)")
    # Conditional blocks. The collector asks the theme's own builders which blocks this product's data fills
    # (expect[block] = True/False). Theme says yes but the page lacks it -> fail; page shows it but the theme says
    # there is nothing -> fail; theme could not be asked -> fall back to the raw data counts.
    conditional = [k for k in EXPECT_BLOCKS if k in expect]
    for bid in conditional:
        want = expect[bid]
        if want is None:
            w("S07", f"could not ask the theme whether '{bid}' has content")
        elif want and bid not in pos:
            f("S07", f"'{bid}' has content to show but is not on the page")
        elif not want and bid in pos:
            f("S08", f"'{bid}' is on the page but the theme has nothing for it")
    data = dict(p.get("meta") or {}, bullets=p.get("bullets", 0), documents_onsite=p.get("documents_onsite", 0))
    for bid, key in DATA_BLOCKS.items():
        if bid not in conditional and data.get(key) and bid not in pos:
            f("S07", f"'{bid}' has data ({key}) but is not on the page")
    for bid in seen:
        if bid in NOT_CHECKED_EMPTY:
            continue
        body = block_html(page, pos, bid)
        heading = re.search(r"<(h2|h3|summary)\b[^>]*>(.*?)</\1>", body, re.S)
        rest = body.replace(heading.group(0), "", 1) if heading else body
        if len(text_of(rest)) < 3 and "<img" not in rest and "v2card" not in rest and "<iframe" not in rest and "<button" not in rest:
            f("S08", f"block '{bid}' is empty (should be left out)")
    if "at-a-glance" in pos:
        rows = len(re.findall(r"<tr\b", block_html(page, pos, "at-a-glance")))
        if rows > 8:
            f("S08", f"key facts has {rows} rows (at most 8)")
    # product rows: similar = same department, more-from = same brand
    my_dept = dept_of(cats, p["cats"][0]) if p.get("cats") else 0
    for bid in ("similar", "morebrand"):
        if bid not in pos:
            continue
        urls = re.findall(r'<a class="v2card" href="([^"]+)"', block_html(page, pos, bid))
        if len(urls) != len(set(urls)):
            f("S09", f"'{bid}' repeats a product")
        for u in urls:
            c = cards.get(u) or {}
            if not c.get("id"):
                w("S09", f"'{bid}' card {u} does not resolve to a product")
                continue
            if c["id"] == p["id"]:
                f("S09", f"'{bid}' shows the product itself")
            if bid == "similar" and my_dept and not any(dept_of(cats, x) == my_dept for x in c.get("cats", [])):
                f("S09", f"similar product {c['id']} is from another department")
            if bid == "morebrand" and brands and norm(brands[0]) not in [norm(b) for b in c.get("brands", [])]:
                f("S10", f"'More from {brands[0]}' shows product {c['id']} of brand {c.get('brands')}")
    # site rules
    if REVIEWS.search(page):
        f("S11", "ratings or reviews on the page")
    offsite = sorted({h for h in (link_host(u) for u in re.findall(r'<a\b[^>]*\bhref=["\']([^"\']+)["\']', area))
                      if h is not None and not on_site(h)})
    if offsite:
        f("S12", "links send the buyer off the site: " + ", ".join(offsite))
    if IFRAME_VIDEO.search(page):
        f("S13", "a video player loads before the buyer clicks")
    if STAFF.search(page):
        f("S14", "staff-only content in the public page")
    if "gallery" in pos:
        gal = block_html(page, pos, "gallery")
        thumbs = re.findall(r'<button[^>]*class="gal__thumb[^"]*"[^>]*>', gal)
        n = len(thumbs) or len(re.findall(r"<img\b", gal))
        if n == 0:
            f("S15", "gallery has no photo")
        elif n < 6:
            w("S15", f"gallery has {n} photos (target 6 or more)")
        # thumbnails are decorative images inside labelled buttons; the label and the main photo carry the text
        no_alt = [t for t in thumbs if not re.search(r'data-alt="[^"]+"', t) or not re.search(r'aria-label="[^"]+"', t)]
        main = re.search(r'<img\b[^>]*\bid="gal-main"[^>]*>', gal)
        if not main or not re.search(r'\bsrc="[^"]+"', main.group(0)):
            f("S15", "no main product photo")
        elif not re.search(r'\balt="[^"]+"', main.group(0)):
            no_alt.append(main.group(0))
        if no_alt:
            f("S15", f"{len(no_alt)} photo(s) without alt text")
    if "col-buybox" in pos:
        # the buy box must offer the buyer a next step: a basket / quote / sign-in control, not an empty wrapper
        bb = block_html(page, pos, "col-buybox")
        controls = re.findall(r'<(?:button|a|input)\b[^>]*class="[^"]*\b(?:btn|button|single_add_to_cart_button)\b', bb)
        if not controls or len(text_of(bb)) < 20:
            f("S21", "buy box has no buying control")
    if re.search(r"\bamazon\b", text_of(area), re.I):
        f("S16", "the page names Amazon")
    if ZERO_PRICE.search(text_of(area)):
        f("S17", "the page shows a £0.00 price")
    # C01 (2026-12-02, board B24): no returns, delivery, price or market promise the Terms of Sale do not back, on the meta
    # description, the JSON-LD or the visible product copy. A JSON-LD block that cannot be parsed fails too.
    for hit in claims.check_page_claims(page, area):
        f("C01", f"{hit['surface']}: {hit['category']} promise the Terms do not back: ...{hit['match']}... ({hit['why']})")
    # Guest price rule. Spec v2 (2026-11-08) hid prices from guests; the founder made prices public on 2026-11-11,
    # recorded as the theme setting theme2exsel_show_prices(). The gate follows the live setting: when it is off,
    # a guest must see no price anywhere in the product area. Unknown setting = fail closed.
    if show_prices is None:
        f("S18", "could not read the store's guest-price setting")
    elif show_prices is False and PRICE.search(text_of(area)):
        f("S18", "a guest sees a price while prices are switched off for guests")
    if "jump" in pos:
        for t in re.findall(r'href="#([^"]+)"', block_html(page, pos, "jump").split("</nav>", 1)[0]):
            if f'id="{t}"' not in page:
                f("S19", f"'On this page' link #{t} has no target")
    return fails, warns


class IncompleteRun(RuntimeError):
    """The collector did not return every requested product: the run proves nothing and must not pass."""


def judge(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    cats = bundle.get("cats")
    if not cats:
        raise IncompleteRun("no category tree in the collected data")
    if not isinstance(bundle.get("requested"), list):
        raise IncompleteRun("no manifest of requested products (a bundle cannot vouch for itself)")
    got = [int(p["id"]) for p in bundle["products"]]
    want = [int(x) for x in bundle["requested"]]
    if sorted(got) != sorted(want):
        raise IncompleteRun(f"asked for {len(want)} products, got {len(got)}")
    terms = brand_identity.BrandTerms(bundle["brand_terms"]) if bundle.get("brand_terms") else None
    out = []
    for p in bundle["products"]:
        if p.get("status") == "missing":
            out.append({"id": p["id"], "verdict": "FAIL", "fails": [{"check": "D01", "msg": "not a product"}], "warns": []})
            continue
        page = zlib.decompress(base64.b64decode(p["html_gz"])).decode("utf-8", "replace") if p.get("html_gz") else ""
        gk = (p.get("gtin") or "").lstrip("0")
        df, dw = check_data(p, cats, bundle.get("dup_skus") or {}, terms, (bundle.get("identity") or {}).get(gk) if gk else None)
        pf, pw = (check_page(p, page, cats, bundle.get("cards") or {}, bundle.get("show_prices"))
                  if p.get("status") == "publish" else ([], []))
        fails, warns = df + pf, dw + pw
        out.append({"id": p["id"], "title": p.get("title"), "url": p.get("url"), "gtin": p.get("gtin") or "",
                    "verdict": "FAIL" if fails else "PASS", "fails": fails, "warns": warns})
    return out


# ---------- transport ------------------------------------------------------------------------------------------------

def _run(client: Any, cmd: str, timeout: int = 1800) -> str:
    _, so, se = client.exec_command(cmd, timeout=timeout)
    out = so.read().decode("utf-8", "replace")
    se.read()
    return out


def _push(client: Any, data: bytes, remote: str) -> None:
    b = base64.b64encode(data).decode()
    _run(client, f"rm -f {remote}.b64")
    for i in range(0, len(b), 60000):
        _run(client, f"printf '%s' '{b[i:i + 60000]}' >> {remote}.b64")
    _run(client, f"base64 -d {remote}.b64 > {remote} && rm -f {remote}.b64")


def collect(request: dict[str, Any]) -> dict[str, Any]:
    import live_theme_sync  # noqa: PLC0415 - only needed for live runs
    client = live_theme_sync.client()
    try:
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        php, req = f"pgate_{stamp}.php", f"pgate_{stamp}.json"
        _push(client, (HERE / "collect.php").read_bytes(), php)
        ids = request.get("ids")
        merged: dict[str, Any] = {"cats": {}, "products": [], "cards": {}, "dup_skus": {}, "requested": list(ids or []),
                                  "show_prices": None}
        batches = [dict(request, ids=ids[i:i + CHUNK]) for i in range(0, len(ids), CHUNK)] if ids else [request]
        for part in batches:
            _push(client, json.dumps(part).encode(), req)
            raw = _run(client, f"cd {DOCROOT} && {WP} eval-file ~/{php} ~/{req} 2>/dev/null")
            if "@@JSON@@" not in raw:
                raise RuntimeError("collector returned no data")
            got = json.loads(raw.split("@@JSON@@", 1)[1])
            merged["cats"] = got["cats"]
            merged["show_prices"] = got.get("show_prices")
            if not ids:   # --since: the store decides which products are in scope
                merged["requested"] += got.get("requested") or []
            merged["products"] += got["products"]
            merged["cards"].update(got.get("cards") or {})
            merged["brand_terms"] = got.get("brand_terms") or merged.get("brand_terms")
            merged["dup_skus"].update(got.get("dup_skus") or {})
        _run(client, f"rm -f ~/{php} ~/{req}")
        return merged
    finally:
        client.close()


def icecat_identities(folder: Path, gtins: list[str]) -> dict[str, Any]:
    """{gtin without leading zeros: identity} for the GTINs that have a saved Icecat hit (EAN-13 or GTIN-14 file names)."""
    out: dict[str, Any] = {}
    for g in {x.lstrip("0") for x in gtins if x and x.strip("0")}:
        for name in (g.zfill(13), g.zfill(14), g.zfill(12)):
            ident = brand_identity.icecat_identity(folder / f"{name}.json")
            if ident:
                out[g] = ident
                break
    return out


def brands_to_judge(bundle: dict[str, Any], icecat: dict[str, Any]) -> dict[str, list[str]]:
    """{gtin without leading zeros: brand strings} that the UPI judges through upi.canonical_brand (UPI M10c): each page's
    brand, the store brands leading its title (D17) and the saved Icecat brand (the M10a dispute check)."""
    terms = brand_identity.BrandTerms(bundle["brand_terms"]) if bundle.get("brand_terms") else None
    out: dict[str, list[str]] = {}
    for p in bundle["products"]:
        g = (p.get("gtin") or "").strip().lstrip("0")
        if not g:
            continue
        names = [*(p.get("brands") or []), *(terms.leading(p.get("title") or "") if terms else []),
                 (icecat.get(g) or {}).get("brand") or ""]
        seen = out.setdefault(g, [])
        for n in names:
            if n and n not in seen:
                seen.append(n)
    return out


def merge_identities(upi: dict[str, Any], icecat: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """{gtin: identity} with the UPI winning over Icecat (brand_identity.pick_identity, UPI contract rule 4.6), and
    {gtin: {fields, upi, icecat}} for the GTINs whose saved Icecat record disagrees with the UPI. No local brand aliases
    decide a dispute (that is M10c, through upi.canonical_brand): a textual disagreement is filed for review."""
    ident: dict[str, Any] = {}
    disputes: dict[str, Any] = {}
    for g in sorted(set(upi) | set(icecat)):
        chosen, fields = brand_identity.pick_identity(upi.get(g), icecat.get(g))
        ident[g] = chosen
        if fields:
            disputes[g] = {"fields": fields, "upi": upi[g], "icecat": icecat[g]}
    return ident, disputes


def dispute_items(bundle: dict[str, Any], disputes: dict[str, Any], at: str) -> dict[str, tuple[str, Any, dict[str, Any]]]:
    """{gtin: (code to file, UPI product_key, evidence)} for upi.file_register_proposal: what each side says and the pages
    showing it. The code is filed as GTIN-14 (zero padding keeps the check digit); the zero-stripped map key of a 12-digit
    UPC would be 11 digits, which the function refuses as INVALID (Codex r1)."""
    pages: dict[str, list[dict[str, Any]]] = {}
    for p in bundle["products"]:
        g = (p.get("gtin") or "").lstrip("0")
        if g in disputes:
            pages.setdefault(g, []).append({"store_id": p.get("id"), "title": (p.get("title") or "")[:200],
                                            "brands": p.get("brands") or []})
    return {g: (g.zfill(14), d["upi"].get("product_key"),
                {"status_seen": "CONFLICT", "fields": d["fields"], "source": "Icecat saved record (page gate --icecat-dir)",
                 "icecat": {"brand": d["icecat"].get("brand"), "mpns": d["icecat"].get("mpns") or [],
                            "names": (d["icecat"].get("names") or [])[:2]},
                 "upi": {"brand": d["upi"].get("brand"), "mpns": d["upi"].get("mpns") or []},
                 "store": SITE_HOST, "pages": pages.get(g, [])[:5], "captured_utc": at})
            for g, d in sorted(disputes.items())}


def batch_ids(batch: Path) -> list[int]:
    runs = [r for r in sorted((batch / "publish").glob("envision_*/receipts.jsonl"))
            if '"dry_run": false' in r.read_text(encoding="utf-8")]
    if not runs:
        raise SystemExit("no live publish receipts in " + str(batch))
    return [int(json.loads(line)["post_id"]) for line in runs[-1].read_text(encoding="utf-8").splitlines()
            if line.strip() and json.loads(line).get("post_id")]


def write_certificates(path: Path, rows: list[dict[str, Any]], at: str) -> dict[str, int]:
    """Merge this run's verdicts into the certificate file the ads engine reads, then replace it atomically.

    Format (owned by the Envision ads engine): {"products": [{"store_id": int, "certified": bool, "certified_at": str}]};
    with --product-keys each row also carries the listing's UPI product_key and upi_status (internal: never sent on to a
    pixel, feed or other third party, contract rule 4.10).
    PASS -> certified true (keeps the first certification time while it stays certified); FAIL -> certified false.
    Products not checked in this run keep their row. An unreadable existing file is not trusted: it is rebuilt from
    this run only, so a failure it held cannot turn into a pass.
    """
    rows_by: dict[int, dict[str, Any]] = {}
    if path.exists():
        try:
            for r in json.loads(path.read_text(encoding="utf-8")).get("products", []):
                if isinstance(r.get("store_id"), int):
                    rows_by[r["store_id"]] = r
        except (ValueError, AttributeError):
            rows_by = {}
    for r in rows:
        sid = int(r["id"])
        ok = r["verdict"] == "PASS"
        prev = rows_by.get(sid) or {}
        since = prev.get("certified_at") if ok and prev.get("certified") is True else at
        rows_by[sid] = {"store_id": sid, "certified": ok, "certified_at": since if ok else None,
                        "checked_at": at, "failed_checks": sorted({x["check"] for x in r["fails"]})}
        # UPI M10: every row carries the listing's product_key, NULL with its status when unresolved. A run that did not
        # resolve keys keeps the last resolved ones rather than erasing them; a row with none yet says so (NOT_RESOLVED)
        src = r if "upi_status" in r else prev if "upi_status" in prev else {"product_key": None, "upi_status": NOT_RESOLVED}
        rows_by[sid].update(product_key=src.get("product_key"), upi_status=src["upi_status"])
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"generated_at": at, "products": [rows_by[k] for k in sorted(rows_by)]}, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    vals = list(rows_by.values())
    return {"certified": sum(v["certified"] is True for v in vals), "held": sum(v["certified"] is not True for v in vals)}


VERDICT_COLUMNS = ["store_id", "ean", "verdict", "rules_failed", "date_utc", "product_key"]
NOT_RESOLVED = "NOT_RESOLVED"   # certificate rows from runs without --product-keys, until a run resolves the listing


def csv_header(path: Path) -> list[str] | None:
    """The header of a CSV log, or None when the file is missing or empty (the writer then starts it)."""
    if not path.exists() or path.stat().st_size == 0:
        return None
    with path.open("rb") as fh:
        return fh.readline().rstrip(b"\r\n").decode("utf-8-sig").split(",")


def append_verdicts(path: Path, rows: list[dict[str, Any]], at: str) -> int:
    """Append one line per checked product to the verdict log the page builder reads (header written once). The
    product_key column is the listing's UPI key (empty when unresolved or not asked for); rows stay keyed by store_id.
    A log still in the pre-M10 layout is refused: it is widened once by migrate_csv_headers.py, never here, because
    other writers append to it without a lock (Codex M10 r1)."""
    import csv  # noqa: PLC0415
    path.parent.mkdir(parents=True, exist_ok=True)
    have = csv_header(path)
    if have is not None and have != VERDICT_COLUMNS:
        raise ValueError(f"{path.name}: header {have} is not {VERDICT_COLUMNS}; run migrate_csv_headers.py")
    new = have is None
    with path.open("a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(VERDICT_COLUMNS)
        for r in rows:
            w.writerow([r["id"], r.get("gtin", ""), r["verdict"], " ".join(sorted({x["check"] for x in r["fails"]})), at,
                        r.get("product_key") or ""])
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ids")
    g.add_argument("--batch", type=Path)
    g.add_argument("--since")
    g.add_argument("--since-state", type=Path)
    g.add_argument("--from-dump", type=Path, help="judge a bundle saved with PAGE_GATE_DUMP (no store access)")
    ap.add_argument("--out", type=Path, help="report file")
    ap.add_argument("--out-dir", type=Path, help="report folder (one stamped file per run)")
    ap.add_argument("--certify-file", type=Path, help="merge PASS/FAIL into this certificate file (ads engine input)")
    ap.add_argument("--verdicts-csv", type=Path, help="append one line per product to this verdict log (page builder input)")
    ap.add_argument("--icecat-dir", type=Path, help="saved Icecat records (<ean>.json): their brand is the GTIN's identity (D18)")
    ap.add_argument("--upi", action="store_true", help="also take each GTIN's identity from the UPI, read-only (D18; fails closed)")
    ap.add_argument("--no-propose", action="store_true", help="list UPI/Icecat disagreements in the report without filing them")
    ap.add_argument("--product-keys", action="store_true",
                    help="resolve each listing's UPI product_key (upi.resolve_store_listing, GTIN fallback); fails closed")
    a = ap.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    started = now.strftime("%Y-%m-%d %H:%M:%S")
    if a.from_dump:
        req: dict[str, Any] = {"from_dump": str(a.from_dump)}
    elif a.ids:
        req: dict[str, Any] = {"ids": [int(x) for x in a.ids.split(",") if x.strip()]}
    elif a.batch:
        req = {"ids": batch_ids(a.batch)}
    elif a.since:
        req = {"since": a.since}
    else:
        last = a.since_state.read_text(encoding="utf-8").strip() if a.since_state.exists() else ""
        req = {"since": last or (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")}
    if "ids" in req and not req["ids"]:
        print(json.dumps({"gate": "ERROR", "error": "NoProducts", "detail": "nothing to check"}))
        return 2
    have = csv_header(a.verdicts_csv) if a.verdicts_csv else None
    if have is not None and have != VERDICT_COLUMNS:   # checked before any output changes (UPI M10 layout)
        print(json.dumps({"gate": "ERROR", "error": "VerdictLayout",
                          "detail": f"{a.verdicts_csv.name} header is {have}; run migrate_csv_headers.py"}))
        return 2
    try:
        bundle = json.loads(a.from_dump.read_text(encoding="utf-8")) if a.from_dump else collect(req)
        if os.environ.get("PAGE_GATE_DUMP") and not a.from_dump:
            Path(os.environ["PAGE_GATE_DUMP"]).write_text(json.dumps(bundle), encoding="utf-8")
        gtins = [p.get("gtin") or "" for p in bundle["products"]]
        icecat = icecat_identities(a.icecat_dir, gtins) if a.icecat_dir else {}
        upi_ids: dict[str, Any] = {}
        if a.upi:   # fails closed: a UPI that cannot be read stops the gate (ERROR), it never passes unchecked
            import gate_upi_identity as upi_identity  # noqa: PLC0415 - needs the database only when asked
            upi_ids = upi_identity.fetch(gtins, brands_to_judge(bundle, icecat))
        ident, disputes = merge_identities(upi_ids, icecat)
        filed: dict[str, Any] = {}
        if disputes and not a.no_propose:   # fails closed too: a disagreement that cannot be filed stops the gate
            filed = upi_identity.file_disputes(dispute_items(bundle, disputes, now.strftime("%Y-%m-%dT%H:%M:%SZ")))
        if a.upi or a.icecat_dir:
            bundle["identity"] = ident
        rows = judge(bundle)
        if a.product_keys and rows:   # UPI M10: verdicts stay keyed by store_id; each carries its listing's product_key
            import upi_listing  # noqa: PLC0415 - needs the database only when asked
            keyed = upi_listing.fetch(SITE_HOST, {int(p["id"]): p.get("gtin") or "" for p in bundle["products"]})
            rows = [{**r, **keyed[int(r["id"])]} for r in rows]
    except Exception as exc:  # noqa: BLE001 - a gate that cannot run must say so, never pass
        print(json.dumps({"gate": "ERROR", "error": type(exc).__name__, "detail": str(exc)[:200]}))
        return 2
    if not rows:
        # nothing checked is never a PASS: a --since window with no changed product is NONE (state still advances,
        # certificates untouched); anything else that checked nothing is an ERROR
        if "since" in req:
            if a.since_state:
                a.since_state.parent.mkdir(parents=True, exist_ok=True)
                a.since_state.write_text(started, encoding="utf-8")
            print(json.dumps({"gate": "NONE", "products": 0, "since": req["since"]}))
            return 0
        print(json.dumps({"gate": "ERROR", "error": "NoProducts", "detail": "nothing was checked"}))
        return 2
    stamp =started.replace(" ", "T").replace(":", "").replace("-", "") + "Z.json"
    out = a.out or (a.out_dir or ROOT / "reports" / "t2x_envision" / "page_gate") / stamp
    out.parent.mkdir(parents=True, exist_ok=True)
    listed = [{"gtin": g, "fields": d["fields"], "upi_brand": d["upi"].get("brand"), "icecat_brand": d["icecat"].get("brand"),
               "proposal_id": (filed.get(g) or {}).get("proposal_id"), "created": (filed.get(g) or {}).get("created")}
              for g, d in sorted(disputes.items())]
    out.write_text(json.dumps({"started_utc": started, "request": req, "products": rows, "identity_disputes": listed},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    failed = [r["id"] for r in rows if r["verdict"] == "FAIL"]
    certs = write_certificates(a.certify_file, rows, now.strftime("%Y-%m-%dT%H:%M:%SZ")) if a.certify_file else None
    if a.verdicts_csv:
        append_verdicts(a.verdicts_csv, rows, now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    if a.since_state:
        a.since_state.parent.mkdir(parents=True, exist_ok=True)
        a.since_state.write_text(started, encoding="utf-8")
    counts: dict[str, int] = {}
    for r in rows:
        for x in r["fails"]:
            counts[x["check"]] = counts.get(x["check"], 0) + 1
    print(json.dumps({"gate": "FAIL" if failed else "PASS", "products": len(rows), "failed": failed[:50],
                      "fail_checks": counts, "warns": sum(len(r["warns"]) for r in rows), "report": str(out),
                      "certificates": certs, "identity_disputes": len(listed),
                      "proposals_created": sum(1 for f in filed.values() if f.get("created")),
                      "product_keys": ({"resolved": sum(r.get("product_key") is not None for r in rows),
                                        "unresolved": sum(r.get("product_key") is None for r in rows)}
                                       if a.product_keys else None)}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
