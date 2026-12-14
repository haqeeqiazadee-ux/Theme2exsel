"""package_theme.py - build, self-test and zip the theme2exsel WordPress + WooCommerce theme.

    python -X utf8 scripts/package_theme.py            # build + self-test + zip
    python -X utf8 scripts/package_theme.py --no-zip   # build + self-test only

Source tree: roadmap/phase2/amazon_own/theme2exsel/ (hand-written PHP, JS and docs).
Built here, into that tree:
  assets/css/theme.css        pdp_v2_styles + catalogue + home + commerce styles, one :root,
                              PDP-only rules scoped to the product page and catalogue overrides
                              scoped away from it (so each page type renders as certified)
  assets/css/theme.min.css    the same, comments and indentation out
  assets/css/critical.min.css tokens + base + header, inlined in wp_head by inc/enqueue.php
  assets/js/theme.min.js      theme.js with comment lines and indentation out
  assets/fonts/mulish-{400,800}.woff2   from roadmap/phase2/homepage_build/assets/fonts/
  screenshot.png              1200x900: the theme's own stubbed home render, served locally and
                              shot by headless Chrome (so the preview shows exactly what the
                              gated theme renders - no promotion-named department)
  languages/theme2exsel.pot   every gettext call in the PHP (PHP's own tokenizer)
  manifest.json               files, sizes, sha256 (of the bytes the zip ships), PHP version,
                              the php -l count
Then: `php -l` on every PHP file (hard gate), the DMCC gate regression suite
(inc/dmcc-tests.php, run by PHP; any miss stops the build before the zip), a stub smoke run of
every template (scripts/theme_stubs.php: WordPress/WooCommerce API stubs, hooks that really
run), behaviour probes (no enquiry recipient, a title that fails the gate, a manufacturer-hosted
document, exclusive tax display, a search with a space), the structure self-test, and the zip at
dist/theme2exsel-<version>.zip with theme2exsel/ at its root (Envato layout), then every zip
member re-hashed against the manifest embedded in it. Prints ONE receipt line; the full receipt
is JSON next to the zip.
"""
from __future__ import annotations

import argparse
import ast
import csv
import datetime as dt
import hashlib
import html
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import zipfile

import polib

HERE = pathlib.Path(__file__).resolve().parent                      # prototype/scripts
PROTO = HERE.parent                                                  # prototype/
THEME = PROTO.parent / "theme2exsel"                                 # amazon_own/theme2exsel
ROOT = PROTO.parents[3]                                              # repo root
DIST = ROOT / "dist"
BUILD = DIST / "_build_theme2exsel"
FONTS_SRC = ROOT / "roadmap" / "phase2" / "homepage_build" / "assets" / "fonts"
SHOT_SRC = ROOT / "reports" / "catalogue_qa" / "site_f" / "home.png"
PDP_CSS = PROTO / "pdp_v2_styles.css"
CAT_CSS = PROTO / "catalogue" / "catalogue_styles.css"
HOME_CSS = PROTO / "catalogue" / "home_styles.css"
COMMERCE_CSS = PROTO / "catalogue" / "commerce_styles.css"
EXTRA_CSS = THEME / "assets" / "css" / "src" / "theme-extra.css"
PDP_PY = PROTO / "build_pdp_v2.py"
STUBS = HERE / "theme_stubs.php"
WINGET_PHP = pathlib.Path(r"C:\Users\PC\AppData\Local\Microsoft\WinGet\Packages\PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe\php.exe")
TEXT_DOMAIN = "theme2exsel"
ZIP_LIMIT = 5 * 1024 * 1024
BUILT = {"assets/css/theme.css", "assets/css/theme.min.css", "assets/css/critical.min.css", "assets/js/theme.min.js",
         "assets/fonts/mulish-400.woff2", "assets/fonts/mulish-800.woff2", "screenshot.png", "languages/theme2exsel.pot",
         "manifest.json"}
SKIP_PARTS = {"__pycache__", ".git", "node_modules", ".DS_Store", "tests"}
# NL-LOC-THEME-G4: dev/QA-only functions the theme calls behind a function_exists() guard (or,
# for ff_region_price_presentation(), behind theme2exsel_region_available()'s own
# function_exists() check) for optional cross-plugin/WP-core integration - Polylang
# (pll_current_language), WordPress core (get_locale, wp_timezone) and the region layer
# (ff_region_*, roadmap/phase2/amazon_own/ff-amz-region.php, read-only). theme_stubs.php (the
# harness this resolver treats as the known API surface) is out of this card's mutation
# boundary, so these are named here instead of stubbed there; every call site is guarded, so
# they legitimately never resolve during the static/stub-driven smoke run.
KNOWN_OPTIONAL_API = {"get_locale", "wp_timezone", "pll_current_language", "pll_get_post", "pll_home_url", "pll_the_languages", "ff_region_destination",
                       "ff_region_locale_default_destination", "ff_region_locale_from_request",
                       "ff_region_price_presentation", "determine_locale", "did_action"}
# NL-LOC-FIX-M2A-20260925 (NLQ2-003): wc_get_price_excluding_tax() is now stubbed in
# theme_stubs.php alongside its sibling wc_get_price_including_tax() (both hard WooCommerce-core
# calls from inc/price-presentation.php's theme2exsel_store_view()), so this allowlist is empty -
# kept as a named, checked set rather than deleted, so a future hard-call stub gap fails the
# build instead of silently reusing this exception.
KNOWN_HARNESS_STUB_GAPS = set()
TEXT_EXT = {".php", ".css", ".js", ".md", ".txt", ".json", ".pot", ".po", ""}

TOP_TEMPLATES = ["front-page.php", "index.php", "page.php", "search.php", "archive-product.php", "taxonomy-product_cat.php",
                 "404.php", "page-cart.php", "page-checkout.php", "page-account.php", "woocommerce/single-product.php"]
REQUIRED = (["style.css", "functions.php", "screenshot.png", "header.php", "footer.php", "searchform.php", "comments.php", "readme.txt",
             "template-parts/product-listing.php", "woocommerce/content-single-product.php", "woocommerce/content-product.php",
             "inc/setup.php", "inc/enqueue.php", "inc/customizer.php", "inc/dmcc.php", "inc/seo.php", "inc/template-tags.php",
             "inc/assistant.php", "inc/quote.php", "inc/checkout-fields.php", "assets/css/theme.css", "assets/css/theme.min.css",
             "assets/css/critical.min.css", "assets/js/theme.js", "assets/js/theme.min.js", "assets/fonts/mulish-400.woff2",
             "assets/fonts/mulish-800.woff2", "README.md", "CHANGELOG.md", "LICENSE", "docs/DMCC-compliance.md",
             "docs/theme-anatomy.md", "docs/locale-registry.json", "docs/locale-content.json", "docs/content-output-map.json",
             "inc/locale-registry.php", "inc/locale-content.php", "languages/theme2exsel.pot"] + TOP_TEMPLATES)
STYLE_HEADER = {"Theme Name": "theme2exsel", "Theme URI": "https://exsel.ai/theme2exsel/", "Author": "Exsel AI Inc.",
                "Author URI": "https://exsel.ai/", "Version": "2.0.0", "Requires at least": "6.5", "Tested up to": "7.1",
                "Requires PHP": "8.1", "WC requires at least": "9.0", "License": "GPL-2.0-or-later",
                "License URI": "https://www.gnu.org/licenses/gpl-2.0.html", "Text Domain": "theme2exsel",
                "Tags": "e-commerce, wide-blocks, custom-menu, custom-logo, featured-images, translation-ready, block-patterns, editor-style, threaded-comments"}
# Hosts a URL in the shipped files may name: the store (copy defaults), schema.org (JSON-LD
# vocabulary), gnu.org (licence), example.test never ships.
URL_ALLOW = ("exsel.ai", "shop.exsel.ai", "fairfields.shop", "schema.org", "www.gnu.org", "gnu.org")
WP_BODY_CLASSES = ("home", "blog", "archive", "search", "page", "single", "error404", "sticky", "attachment", "paged",
                   "logged-in", "admin-bar", "woocommerce", "product", "category", "tag", "author", "date", "post")
SMOKE = [  # (label, template, context flags, loop size, theme mods)
    ("home", "front-page.php", {"front": 1, "page": 1, "singular": 1}, 1, {}),
    ("blog-index", "index.php", {"home": 1}, 2, {}),
    ("page", "page.php", {"page": 1, "singular": 1}, 1, {}),
    ("search", "search.php", {"search": 1}, 2, {}),
    ("search-zero", "search.php", {"search": 1}, 0, {}),
    ("shop", "archive-product.php", {"shop": 1, "archive": 1}, 2, {}),
    ("category", "taxonomy-product_cat.php", {"tax": 1, "archive": 1}, 2, {}),
    ("category-page-2", "taxonomy-product_cat.php", {"tax": 1, "archive": 1, "paged": 2}, 2, {}),
    ("category-priced", "taxonomy-product_cat.php", {"tax": 1, "archive": 1}, 2, {"t2x_show_prices": True}),
    ("product", "woocommerce/single-product.php", {"product": 1, "singular": 1}, 1, {}),
    ("product-priced", "woocommerce/single-product.php", {"product": 1, "singular": 1}, 1, {"t2x_show_prices": True}),
    ("cart", "page-cart.php", {"page": 1, "singular": 1, "cart": 1}, 1, {}),
    ("checkout", "page-checkout.php", {"page": 1, "singular": 1, "checkout": 1}, 1, {}),
    ("account", "page-account.php", {"page": 1, "singular": 1, "account": 1, "logged_in": 1}, 1, {}),
    ("404", "404.php", {"404": 1}, 0, {}),
    # founder VAT-inclusive lock: with cart / checkout prices displayed excluding tax the shells fail closed
    ("cart-tax-exclusive", "page-cart.php", {"page": 1, "singular": 1, "cart": 1, "excl": 1}, 1, {}),
    ("checkout-tax-exclusive", "page-checkout.php", {"page": 1, "singular": 1, "checkout": 1, "excl": 1}, 1, {}),
    # WooCommerce tax calculation off, both display options 'incl': still fail closed (T2X-015)
    ("cart-tax-disabled", "page-cart.php", {"page": 1, "singular": 1, "cart": 1, "notax": 1}, 1, {}),
    ("checkout-tax-disabled", "page-checkout.php", {"page": 1, "singular": 1, "checkout": 1, "notax": 1}, 1, {}),
]


# --------------------------------------------------------------------------- helpers --
def rel(p: pathlib.Path) -> str:
    return p.relative_to(THEME).as_posix()


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def find_php() -> str:
    configured = os.environ.get("EXSEL_PHP_BIN", "").strip()
    exe = configured or shutil.which("php") or (str(WINGET_PHP) if WINGET_PHP.exists() else "")
    if not exe:
        raise SystemExit("package_theme: no php binary (PATH or the WinGet install) - cannot lint")
    if configured and not pathlib.Path(configured).is_file():
        raise SystemExit(f"package_theme: EXSEL_PHP_BIN does not exist: {configured}")
    return exe


def theme_files() -> list[pathlib.Path]:
    return sorted(p for p in THEME.rglob("*") if p.is_file() and not (set(p.relative_to(THEME).parts) & SKIP_PARTS))


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def write(p: pathlib.Path, s: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8", newline="\n")


# ------------------------------------------------------------------------------- CSS --
def _match_brace(s: str, i: int) -> int:
    """Index of the '}' closing the '{' at s[i] (comments and strings skipped)."""
    depth, n = 0, len(s)
    while i < n:
        c = s[i]
        if s.startswith("/*", i):
            i = s.index("*/", i + 2) + 2
            continue
        if c in "\"'":
            j = i + 1
            while s[j] != c:
                j += 2 if s[j] == "\\" else 1
            i = j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("unbalanced CSS")


def _match_php_brace(s: str, i: int) -> int:
    """Index of the '}' closing the '{' at s[i] in PHP source - _match_brace's CSS-only comment
    handling (only /* */) mishandles a `//` line comment containing an apostrophe (e.g. "the
    store's rates"), so NL-LOC-FIX-M2A-20260925's control-flow check (NLQ2-003) uses this
    PHP-aware sibling instead of widening the CSS walker's own contract.
    """
    depth, n = 0, len(s)
    while i < n:
        c = s[i]
        if s.startswith("/*", i):
            i = s.index("*/", i + 2) + 2
            continue
        if c == "/" and i + 1 < n and s[i + 1] == "/" or c == "#":
            i = s.index("\n", i) if "\n" in s[i:] else n
            continue
        if c in "\"'":
            j = i + 1
            while s[j] != c:
                j += 2 if s[j] == "\\" else 1
            i = j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("unbalanced PHP")


def _condition_is_positive(cond: str, condition_substr: str) -> bool:
    """True if `condition_substr` (a guard call or variable) appears inside `cond` - the
    text of one `if ( ... ) {` statement - as a POSITIVE predicate, not merely present
    somewhere in the text (NL-LOC-FIX-M2D-20260925, NLQ2-003 residual 1). Guards against
    the false-green mutants the QA re-audit found: negating the call
    (`if ( ! theme2exsel_show_prices() )`), comparing it to false/not-true
    (`theme2exsel_show_prices() === false`), or inverting the `$price` comparator
    (`if ( $price <= 0 )` instead of the real `$price > 0`). Checks every occurrence of
    the substring in `cond`, not just the first, and requires WORD-boundary matches for
    `$`-prefixed variables so `$price` does not also match a longer name.
    """
    pattern = re.compile(re.escape(condition_substr) + (r"\b" if condition_substr.startswith("$") else ""))
    for occ in pattern.finditer(cond):
        before = cond[:occ.start()].rstrip()
        if before.endswith("!"):
            continue
        after = cond[occ.end():]
        if re.match(r"\s*(===|==)\s*false\b", after) or re.match(r"\s*(!==|!=)\s*true\b", after):
            continue
        if condition_substr == "$price":
            m = re.match(r"\s*(<=|>=|<|>|===|==|!==|!=)\s*", after)
            if not m or m.group(1) != ">":
                continue
        return True
    return False


def _seo_offers_gated_by(seo_fn_body: str, condition_substr: str) -> bool:
    """True if `$item['offers']` in `seo_fn_body` (the body of theme2exsel_ld_product())
    is lexically inside an `if ( ... ) { ... }` whose condition POSITIVELY tests
    `condition_substr` (see _condition_is_positive). NL-LOC-FIX-M2A-20260925 added the
    brace-matched "lexically inside" requirement; NL-LOC-FIX-M2D-20260925 added the
    polarity requirement so a negated/inverted guard no longer counts as gating.
    """
    offers_idx = seo_fn_body.find("$item['offers']")
    if offers_idx < 1:
        return False
    for m in re.finditer(r"if\s*\((?:[^()]|\([^()]*\))*\)\s*\{", seo_fn_body):
        cond = m.group(0)
        if not _condition_is_positive(cond, condition_substr):
            continue
        open_b = m.end() - 1
        try:
            close_b = _match_php_brace(seo_fn_body, open_b)
        except ValueError:
            continue
        if open_b < offers_idx < close_b:
            return True
    return False


def _seo_ld_product_fn_body(seo_src: str) -> str:
    """Extract the brace-matched body of theme2exsel_ld_product() from `seo_src` PHP text,
    or '' if the function or its closing brace cannot be found."""
    fn_start = seo_src.find("function theme2exsel_ld_product(")
    fn_open = seo_src.find("{", fn_start) if fn_start >= 0 else -1
    try:
        fn_close = _match_php_brace(seo_src, fn_open) if fn_open >= 0 else -1
    except ValueError:
        fn_close = -1
    return seo_src[fn_start:fn_close + 1] if fn_close > 0 else ""


def _seo_offers_properly_gated(seo_src: str) -> bool:
    """True iff theme2exsel_ld_product() in `seo_src` gates the $item['offers'] write with
    BOTH a positive theme2exsel_show_prices() check and a positive $price check. Shared by
    the real inc/seo.php self-test and the in-memory mutant self-tests below - a mutant
    (negated call, inverted comparator, or condition removed) must make this return False.
    """
    fn_body = _seo_ld_product_fn_body(seo_src)
    return bool(fn_body) and _seo_offers_gated_by(fn_body, "theme2exsel_show_prices()") and _seo_offers_gated_by(fn_body, "$price")


_L10N_CATALOG_PATH_RE = re.compile(r"^languages/[A-Za-z0-9_-]+\.l10n\.php$")


def _is_generated_l10n_php(rel_path: str, src: str) -> bool:
    """True only for the exact generated shape AND filename (NL-LOC-FIX-M2A-20260925
    narrowed content; NL-LOC-FIX-M2D-20260925 / NLQ2-003 residual adds the filename check):
    the path must match `languages/<locale>.l10n.php` exactly - compile_po.py's own output
    pattern, e.g. `languages/nl_NL.l10n.php` - AND the content must be a bare
    `<?php return array( ... );` translation catalog with no function calls other than the
    array() literal itself and no ABSPATH guard. Both conditions are required: a correctly
    shaped array under a wrong filename (e.g. `languages/config.php`), or a correctly named
    file holding something else, no longer inherits the exemption. Callers use this to
    narrow the old blanket `languages/*` exemption to files that actually look like this,
    not the whole directory.
    """
    if not _L10N_CATALOG_PATH_RE.match(rel_path):
        return False
    body = src.strip()
    if not body.startswith("<?php"):
        return False
    body = body[len("<?php"):].strip()
    if not (body.startswith("return array(") and body.endswith(");")):
        return False
    # Function-call scan only over CODE, not string content - the catalogue's own values are
    # prose ("draft (static); native review pending") that reads as a call to a naive regex.
    code_only = re.sub(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"", "", body)
    return all(c == "array" for c in re.findall(r"\b([A-Za-z_]\w*)\s*\(", code_only))


def _split_selectors(sel: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for c in sel:
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        if c == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += c
    parts.append(cur)
    return parts


def css_walk(css: str, fn) -> str:
    """Rewrite every style rule's selector list with fn(part) -> part, recursing into
    @media / @supports / @container / @layer; other at-rules and comments are copied."""
    out, i, n = [], 0, len(css)
    while i < n:
        if css.startswith("/*", i):
            j = css.index("*/", i + 2) + 2
            out.append(css[i:j])
            i = j
            continue
        if css[i].isspace():
            out.append(css[i])
            i += 1
            continue
        k = i
        while k < n and css[k] not in "{;":
            if css.startswith("/*", k):
                k = css.index("*/", k + 2) + 2
                continue
            k += 1
        if k >= n:
            out.append(css[i:])
            break
        head = css[i:k]
        if css[k] == ";":
            out.append(css[i:k + 1])
            i = k + 1
            continue
        end = _match_brace(css, k)
        body = css[k + 1:end]
        h = head.strip()
        if h.startswith("@"):
            if re.match(r"@(media|supports|container|layer)\b", h):
                out.append(head + "{" + css_walk(body, fn) + "}")
            else:
                out.append(css[i:end + 1])
        else:
            parts = _split_selectors(head)
            new = []
            for p in parts:
                lead = p[:len(p) - len(p.lstrip())]
                core = p.strip()
                new.append(lead + (fn(core) if core else core))
            out.append(",".join(new) + "{" + body + "}")
        i = end + 1
    return "".join(out)


def css_selectors(css: str) -> set[str]:
    found: set[str] = set()

    def grab(p: str) -> str:
        found.add(re.sub(r"\s+", " ", p))
        return p
    css_walk(css, grab)
    return found


def _slice(css: str, start: str, end: str | None) -> tuple[int, int]:
    i = css.index(start)
    return i, (css.index(end, i) if end else len(css))


def font_faces(prefix: str) -> str:
    return "\n".join(f"@font-face{{font-family:Mulish;font-style:normal;font-weight:{w};font-display:swap;"
                     f"src:url('{prefix}/mulish-{w}.woff2') format('woff2')}}" for w in ("400", "800"))


def minify_css(css: str) -> str:
    """Comments (except /*! banners) and indentation out, declarations untouched - the same
    minification the certified pages ship (catalogue_shell.minify_css)."""
    css = re.sub(r"/\*(?!!).*?\*/", "", css, flags=re.S)
    css = re.sub(r"\n\s*", "\n", css)
    css = re.sub(r"\n{2,}", "\n", css)
    return css.strip() + "\n"


def merge_root(css: str) -> tuple[str, int]:
    """One :root block: every top-level `:root{...}` merged into the first (later wins)."""
    blocks = list(re.finditer(r"(?m)^:root\{", css))
    if len(blocks) <= 1:
        return css, len(blocks)
    decls: dict[str, str] = {}
    spans = []
    for m in blocks:
        end = _match_brace(css, m.end() - 1)
        body = re.sub(r"/\*.*?\*/", "", css[m.end():end], flags=re.S)
        for d in body.split(";"):
            if ":" in d:
                k, v = d.split(":", 1)
                decls[k.strip()] = v.strip()
        spans.append((m.start(), end + 1))
    merged = ":root{\n  " + ";\n  ".join(f"{k}:{v}" for k, v in decls.items()) + ";\n}"
    out = css[:spans[0][0]] + merged
    prev = spans[0][1]
    for s, e in spans[1:]:
        out += css[prev:s]
        prev = e
    return out + css[prev:], len(blocks)


def compile_css(rec: dict) -> None:
    raw = read(PDP_CSS)
    start = raw.index(":root{")
    body = raw[start:]
    # the slices the catalogue pages share with the PDP (catalogue_shell.shared_css)
    shared_spans = [_slice(body, ":root{", "/* ---- product grid"), _slice(body, ".btn{", "/* ---- sections"),
                    _slice(body, "/* ---- sections", ".reasons{"), _slice(body, "/* ---- mobile sticky CTA", "/* ---- comparison table"),
                    _slice(body, "/* ---- quote panel", "/* ---- lightbox"), _slice(body, "/* ---- print", None)]
    mask = [False] * len(body)
    for a, b in shared_spans:
        for x in range(a, b):
            mask[x] = True
    shared_txt, pdp_only_txt = [], []
    for a, b in shared_spans:
        shared_txt.append(body[a:b])
    only, cur = [], []
    for idx, ch in enumerate(body):
        if not mask[idx]:
            cur.append(ch)
        elif cur:
            only.append("".join(cur))
            cur = []
    if cur:
        only.append("".join(cur))
    pdp_only = "\n".join(only)
    fresh = "\n".join(l for l in pdp_only.splitlines() if l.startswith(".fresh"))
    pdp_only = "\n".join(l for l in pdp_only.splitlines() if not l.startswith(".fresh"))
    shared = "\n".join(shared_txt[:3]) + "\n" + fresh + "\n" + "\n".join(shared_txt[3:])

    def scope_pdp(p: str) -> str:
        if p.startswith((":root", "html", "@", "from", "to")) or re.match(r"^\d+%$", p):
            return p
        if re.match(r"^body\b", p):
            return "body:where(.single-product)" + p[4:]
        return ":where(.single-product) " + p
    pdp_scoped = css_walk(pdp_only, scope_pdp)

    pdp_sels = css_selectors(shared) | css_selectors(pdp_only)
    cat = read(CAT_CSS)
    scoped_cat = []

    def scope_cat(p: str) -> str:
        if re.sub(r"\s+", " ", p) in pdp_sels and not re.match(r"^(html|body|:root)\b", p):
            scoped_cat.append(p)
            return ":where(body:not(.single-product)) " + p
        return p
    cat_scoped = css_walk(cat, scope_cat)
    home = read(HOME_CSS)
    home_fixed = re.sub(r"(?m)^\.home\{", "main.home{", home)      # WordPress puts .home on <body> too
    # the commerce stylesheet loaded on the three commerce pages only; its one page-wide rule
    # (in-text link underline, `main p a`) is kept to the commerce <main class="cx">
    commerce = css_walk(read(COMMERCE_CSS), lambda p: re.sub(r"^main\b", ":where(main.cx)", p))
    extra = read(EXTRA_CSS) if EXTRA_CSS.exists() else ""
    banner = ("/*! theme2exsel " + rec["version"] + " | GPL-2.0-or-later | compiled by package_theme.py from pdp_v2_styles.css, "
              "catalogue_styles.css, home_styles.css, commerce_styles.css and src/theme-extra.css. Do not edit: edit the sources. */\n")
    parts = [banner, font_faces("../fonts"), "\n/* ===== shared: tokens, base, DMCC backstops, header, footer, buttons, sections, sticky bar, quote panel, print ===== */\n",
             shared, "\n/* ===== product page only (scoped to body.single-product) ===== */\n", pdp_scoped,
             "\n/* ===== catalogue: listing, rows, refinements, helper, bands ===== */\n", cat_scoped,
             "\n/* ===== home ===== */\n", home_fixed, "\n/* ===== commerce: basket, checkout, account ===== */\n", commerce,
             "\n/* ===== theme glue: WordPress content, pagination, forms ===== */\n", extra]
    full = "".join(parts)
    full, roots = merge_root(full)
    write(THEME / "assets" / "css" / "theme.css", full)
    write(THEME / "assets" / "css" / "theme.min.css", minify_css(full))
    crit_a, crit_b = _slice(body, ":root{", "/* ---- site footer")
    critical = font_faces("__T2X_FONTS__").split("\n")[1] + "\n" + body[crit_a:crit_b]
    write(THEME / "assets" / "css" / "critical.min.css", minify_css(critical))
    rec["css"] = {"root_blocks_merged": roots, "catalogue_rules_scoped_off_pdp": len(scoped_cat),
                  "theme_css_bytes": len(full.encode()), "min_bytes": (THEME / "assets/css/theme.min.css").stat().st_size,
                  "critical_bytes": (THEME / "assets/css/critical.min.css").stat().st_size}


# -------------------------------------------------------------------------------- JS --
def minify_js() -> None:
    src = read(THEME / "assets" / "js" / "theme.js")
    out, in_block = [], False
    for line in src.splitlines():
        s = line.strip()
        if in_block:
            if "*/" in s:
                in_block = False
            continue
        if s.startswith("/*") and not s.startswith("/*!"):
            if "*/" not in s:
                in_block = True
            continue
        if not s:
            continue
        out.append(s)
    write(THEME / "assets" / "js" / "theme.min.js", "\n".join(out) + "\n")


# ----------------------------------------------------------------------- media, fonts --
def copy_fonts() -> None:
    for w in ("400", "800"):
        dst = THEME / "assets" / "fonts" / f"mulish-{w}.woff2"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FONTS_SRC / f"mulish-{w}.woff2", dst)


WINDOWS_CHROME = pathlib.Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
LINUX_CHROME_NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")


def find_chrome() -> str:
    """Headless Chrome: EXSEL_CHROME_BIN, then the Windows install, then Chrome/Chromium on PATH (Linux pods)."""
    configured = os.environ.get("EXSEL_CHROME_BIN", "").strip()
    if configured:
        if not pathlib.Path(configured).exists():
            raise SystemExit(f"package_theme: EXSEL_CHROME_BIN does not exist: {configured}")
        return configured
    if WINDOWS_CHROME.exists():
        return str(WINDOWS_CHROME)
    for name in LINUX_CHROME_NAMES:
        found = shutil.which(name)
        if found:
            return found
    return ""
STUB_HOME = "https://example.test"                                  # theme_stubs.php T2X_STUB_HOME
STUB_IMG = PROTO / "assets" / "0196337379985" / "img-01-800.jpg"   # the stub's one product photo


class LocalSite:
    """Serve rendered pages with the theme's assets on 127.0.0.1 (the stub site's URLs rewritten)."""

    def __init__(self, root: pathlib.Path):
        import http.server
        import threading
        import urllib.parse
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

        class H(http.server.SimpleHTTPRequestHandler):
            def translate_path(self, path: str) -> str:
                path = urllib.parse.unquote(path.split("?", 1)[0].split("#", 1)[0])
                if path.startswith("/theme/"):
                    return str(THEME / path[len("/theme/"):])
                if path.startswith("/wp-content/uploads/"):
                    return str(STUB_IMG)
                return str(root / (path.lstrip("/") or "index.html"))

            def log_message(self, *args) -> None:
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def page(self, name: str, html_: str, head_js: str = "", tail_js: str = "") -> str:
        h = html_.replace(STUB_HOME + "/wp-content/themes/theme2exsel/", "/theme/").replace(STUB_HOME + "/", "/")
        # the stub's wp_enqueue_* only record; print what WordPress would: the theme's own two files
        h = h.replace("</head>", '<link rel="stylesheet" href="/theme/assets/css/theme.min.css">'
                      '<script defer src="/theme/assets/js/theme.min.js"></script></head>', 1)
        if head_js:
            h = h.replace("<head>", "<head><script>" + head_js + "</script>", 1)
        if tail_js:
            h = h.replace("</body>", "<script>" + tail_js + "</script></body>", 1)
        write(self.root / name, h)
        return f"http://127.0.0.1:{self.port}/{name}"

    def close(self) -> None:
        self.srv.shutdown()


def chrome(args: list[str]) -> subprocess.CompletedProcess:
    exe = find_chrome()
    if not exe:
        raise SystemExit("package_theme: headless Chrome not found (set EXSEL_CHROME_BIN, install Chrome, or put "
                         "google-chrome/chromium on PATH) - cannot build screenshot.png")
    prof = BUILD / "chrome-profile"
    # Chrome refuses to start as root without --no-sandbox (RunPod containers run as root).
    root_flags = ["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []
    return subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                           "--no-default-browser-check", "--disable-extensions", f"--user-data-dir={prof}"]
                          + root_flags + args,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)


def dept_strip_names(html_: str) -> list[str]:
    m = re.search(r'<nav class="hd__nav"[^>]*>(.*?)</nav>', html_, re.S)
    return [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<a\b[^>]*>(.*?)</a>", m.group(1), re.S)] if m else []


PROMO_NAME = re.compile(r"\b(?:deals?|best\w*|offers?|sale|bargains?|clearance|trending|popular)\b", re.I)    # = theme2exsel_is_promo_name()


def make_screenshot(home_html: str, site: LocalSite) -> dict:
    """screenshot.png from the theme's own stubbed home render (1200x900, headless Chrome)."""
    from PIL import Image
    url = site.page("home.html", home_html)
    out = BUILD / "screenshot-raw.png"
    if out.exists():
        out.unlink()
    r = chrome([f"--screenshot={out}", "--window-size=1200,900", "--virtual-time-budget=5000", url])
    if not out.exists():
        raise SystemExit(f"package_theme: headless Chrome made no screenshot: {(r.stdout + r.stderr)[-400:]}")
    im = Image.open(out).convert("RGB")
    if im.size != (1200, 900):
        im = im.resize((1200, 900), Image.LANCZOS)
    im.save(THEME / "screenshot.png", optimize=True)
    return {"source": "smoke-home render (theme_stubs.php) via headless Chrome", "strip": dept_strip_names(home_html), "chrome_rc": r.returncode}


# helper-submission harness: records any uncaught error, then submits the helper form if present
JS_ERR = "window.__t2xErr='';window.addEventListener('error',function(e){window.__t2xErr+=(e.message||'error')+';';});"
JS_SUBMIT = ("window.addEventListener('load',function(){setTimeout(function(){var r='no-form';try{var f=document.getElementById('as-form'),"
             "q=document.getElementById('as-q');if(f&&q){q.value='What is your returns policy for a faulty item?';"
             "f.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));r='submitted';}}catch(e){window.__t2xErr+=e.message+';';}"
             "setTimeout(function(){document.body.setAttribute('data-t2x-probe',r+(window.__t2xErr?' error:'+window.__t2xErr:' ok'));},300);},400);});")


# copy-button harness: click the first [data-copy] and report the status line it writes
JS_COPY = ("window.addEventListener('load',function(){setTimeout(function(){var r='no-button';try{var b=document.querySelector('[data-copy]');"
           "if(b&&!b.hidden){b.click();r='clicked';}}catch(e){window.__t2xErr+=e.message+';';}"
           "setTimeout(function(){var st=document.getElementById('qa-copy-status');document.body.setAttribute('data-t2x-probe',"
           "r+'|'+(st?st.textContent.trim():'')+(window.__t2xErr?'|error:'+window.__t2xErr:'|ok'));},1000);},400);});")


def copy_click(site: LocalSite, name: str, html_: str) -> str:
    """Click the reference copy button in a real browser (headless: the fallback path selects the text)."""
    url = site.page(name, html_, JS_ERR, JS_COPY)
    r = chrome(["--dump-dom", "--virtual-time-budget=5000", url])
    m = re.search(r'data-t2x-probe="([^"]*)"', r.stdout)
    return html.unescape(m.group(1)) if m else "no result: " + (r.stderr or "")[-200:]


def helper_submit(site: LocalSite, name: str, html_: str) -> str:
    """Submit the helper form in a real browser; returns 'no-form ok' / 'submitted ok' / '... error:...'."""
    url = site.page(name, html_, JS_ERR, JS_SUBMIT)
    r = chrome(["--dump-dom", "--virtual-time-budget=5000", url])
    m = re.search(r'data-t2x-probe="([^"]*)"', r.stdout)
    return m.group(1) if m else "no result: " + (r.stderr or "")[-200:]


def png_size(p: pathlib.Path) -> tuple[int, int]:
    b = p.read_bytes()[:24]
    return struct.unpack(">II", b[16:24]) if b[:8] == b"\x89PNG\r\n\x1a\n" else (0, 0)


# ------------------------------------------------------------------ PHP (via PHP itself) --
PHP_SCAN = r'''<?php
// Token scan for package_theme.py: function calls, definitions, gettext calls, echo statements.
$out = array();
foreach ( array_slice( $argv, 1 ) as $file ) {
	$src  = file_get_contents( $file );
	$toks = token_get_all( $src );
	$n    = count( $toks );
	$sig  = array();
	foreach ( $toks as $t ) {
		if ( is_array( $t ) && in_array( $t[0], array( T_WHITESPACE, T_COMMENT, T_DOC_COMMENT ), true ) ) { continue; }
		$sig[] = $t;
	}
	$calls = array(); $defs = array(); $gettext = array(); $echoes = array(); $comments = array();
	foreach ( $toks as $t ) {
		if ( is_array( $t ) && T_COMMENT === $t[0] && false !== stripos( $t[1], 'translators:' ) ) { $comments[] = array( $t[2], trim( preg_replace( '#^/\*+|\*+/$|^//#', '', $t[1] ) ) ); }
	}
	$m = count( $sig );
	for ( $i = 0; $i < $m; $i++ ) {
		$t = $sig[ $i ];
		if ( ! is_array( $t ) ) { continue; }
		if ( T_FUNCTION === $t[0] && isset( $sig[ $i + 1 ] ) && is_array( $sig[ $i + 1 ] ) && T_STRING === $sig[ $i + 1 ][0] ) { $defs[] = $sig[ $i + 1 ][1]; }
		if ( T_ECHO === $t[0] || T_PRINT === $t[0] ) {
			$j = $i + 1; $buf = ''; $depth = 0;
			while ( $j < $m ) { $u = $sig[ $j ]; $txt = is_array( $u ) ? $u[1] : $u; if ( ';' === $txt && 0 === $depth ) { break; } if ( is_array( $u ) && T_CLOSE_TAG === $u[0] ) { break; } if ( '(' === $txt ) { $depth++; } if ( ')' === $txt ) { $depth--; } $buf .= $txt . ' '; $j++; }
			$line = $t[2];
			$tail = '';
			for ( $k = 0; $k < $n; $k++ ) { if ( is_array( $toks[ $k ] ) && T_COMMENT === $toks[ $k ][0] && $toks[ $k ][2] >= $line && $toks[ $k ][2] <= $line + substr_count( $buf, "\n" ) + 3 ) { $tail .= $toks[ $k ][1]; } }
			$echoes[] = array( $line, $buf, $tail );
		}
		if ( T_STRING !== $t[0] ) { continue; }
		$next = isset( $sig[ $i + 1 ] ) ? $sig[ $i + 1 ] : null;
		if ( '(' !== $next ) { continue; }
		$prev = $i > 0 ? $sig[ $i - 1 ] : null;
		if ( is_array( $prev ) && in_array( $prev[0], array( T_FUNCTION, T_NEW, T_OBJECT_OPERATOR, T_DOUBLE_COLON, T_NULLSAFE_OBJECT_OPERATOR ), true ) ) { continue; }
		$calls[] = array( $t[1], $t[2] );
		if ( in_array( $t[1], array( '__', '_e', 'esc_html__', 'esc_html_e', 'esc_attr__', 'esc_attr_e', '_x', '_ex', 'esc_html_x', 'esc_attr_x', '_n', '_nx' ), true ) ) {
			$args = array(); $cur = array(); $depth = 0; $j = $i + 2;
			while ( $j < $m ) {
				$u = $sig[ $j ]; $txt = is_array( $u ) ? $u[1] : $u;
				if ( in_array( $txt, array( '(', '[' ), true ) ) { $depth++; }
				if ( in_array( $txt, array( ')', ']' ), true ) ) { if ( 0 === $depth ) { break; } $depth--; }
				if ( ',' === $txt && 0 === $depth ) { $args[] = $cur; $cur = array(); $j++; continue; }
				$cur[] = $u; $j++;
			}
			$args[] = $cur;
			$vals = array();
			foreach ( $args as $a ) {
				if ( 1 === count( $a ) && is_array( $a[0] ) && T_CONSTANT_ENCAPSED_STRING === $a[0][0] ) { $vals[] = eval( 'return ' . $a[0][1] . ';' ); }
				else { $vals[] = null; }
			}
			$gettext[] = array( 'fn' => $t[1], 'line' => $t[2], 'args' => $vals, 'nargs' => count( $args ) );
		}
	}
	$out[ $file ] = array( 'calls' => $calls, 'defs' => $defs, 'gettext' => $gettext, 'echoes' => $echoes, 'translators' => $comments );
}
$out['__internal'] = get_defined_functions()['internal'];
$out['__version']  = PHP_VERSION;
echo json_encode( $out );
'''

SMOKE_RUNNER = r'''<?php
// Smoke runner: argv = theme dir, template, context JSON, loop size, mods JSON.
error_reporting( E_ALL );
ini_set( 'display_errors', '1' );
define( 'T2X_THEME', $argv[1] );
$GLOBALS['__t2x_ctx']  = json_decode( $argv[3], true );
$GLOBALS['__t2x_mods'] = json_decode( $argv[5], true );
require __T2X_STUBS__;
global $wp_query, $post, $product;
$wp_query              = new WP_Query();
$wp_query->posts       = array();
for ( $i = 1; $i <= (int) $argv[4]; $i++ ) { $wp_query->posts[] = new WP_Post( $i, get_post_type() ); }
$wp_query->found_posts = (int) $argv[4] ? 120 : 0;
$wp_query->max_num_pages = (int) $argv[4] ? 3 : 0;
require T2X_THEME . '/functions.php';
do_action( 'after_setup_theme' );
do_action( 'init' );
do_action( 'widgets_init' );
do_action( 'wp' );
do_action( 'wp_enqueue_scripts' );
$chosen = apply_filters( 'template_include', T2X_THEME . '/' . $argv[2] );
ob_start();
include T2X_THEME . '/' . $argv[2];
$html = ob_get_clean();
if ( 'extras' === ( $GLOBALS['__t2x_ctx']['run'] ?? '' ) ) {
	$m = new T2X_Stub_Customizer();
	theme2exsel_customize_register( $m );
	$html .= "\n<!--T2X-EXTRAS " . json_encode( array(
		'customizer_calls' => $m->n,
		'robots_txt'       => apply_filters( 'robots_txt', "User-agent: *\nDisallow: /wp-admin/\n", true ),
		'wp_robots'        => apply_filters( 'wp_robots', array( 'index' => true, 'follow' => true ) ),
		'enqueued'         => $GLOBALS['__t2x_enqueued'] ?? array(),
		'supports'         => array_keys( $GLOBALS['__t2x_supports'] ?? array() ),
		'menus'            => array_keys( $GLOBALS['__t2x_menus'] ?? array() ),
		'template_include' => basename( $chosen ),
	) ) . " -->";
}
echo $html;
'''


DMCC_RUNNER = r"""<?php
// DMCC gate regression runner: argv = theme dir. Loads the stubs, the gate, dmcc.php and the suite.
require __T2X_STUBS__;
require $argv[1] . '/inc/locale-content.php';
require $argv[1] . '/inc/locale-registry.php';
require $argv[1] . '/inc/dmcc-gate.php';
require $argv[1] . '/inc/dmcc.php';
require $argv[1] . '/inc/dmcc-tests.php';
echo json_encode( theme2exsel_dmcc_run_tests(), JSON_UNESCAPED_UNICODE );
"""

# Behaviour probes (not smoke runs): (label, template, context, loop size, theme mods).
PROBES = [
    ("no-recipient-pdp", "woocommerce/single-product.php", {"product": 1, "singular": 1, "no_email": 1}, 1, {"t2x_enquiry_email": "not-an-email"}),
    ("no-recipient-category", "taxonomy-product_cat.php", {"tax": 1, "archive": 1, "no_email": 1}, 2, {"t2x_enquiry_email": ""}),
    ("no-recipient-home", "front-page.php", {"front": 1, "page": 1, "singular": 1, "no_email": 1}, 1, {}),
    ("no-recipient-cart", "page-cart.php", {"page": 1, "singular": 1, "cart": 1, "no_email": 1}, 1, {}),
    ("title-fails-category", "taxonomy-product_cat.php", {"tax": 1, "archive": 1, "bad_title": 1}, 2, {}),
    ("title-fails-pdp", "woocommerce/single-product.php", {"product": 1, "singular": 1, "bad_title": 1}, 1, {}),
    ("title-fails-pdp-admin", "woocommerce/single-product.php", {"product": 1, "singular": 1, "bad_title": 1, "admin": 1}, 1, {}),
    ("external-document", "woocommerce/single-product.php", {"product": 1, "singular": 1, "ext_doc": 1}, 1, {}),
    ("contact-route-home", "front-page.php", {"front": 1, "page": 1, "singular": 1, "no_email": 1}, 1, {"t2x_contact_page": 42}),
    ("email-route-home", "front-page.php", {"front": 1, "page": 1, "singular": 1}, 1, {}),
    ("contact-route-pdp", "woocommerce/single-product.php", {"product": 1, "singular": 1, "no_email": 1}, 1, {"t2x_contact_page": 42}),
    ("email-route-pdp", "woocommerce/single-product.php", {"product": 1, "singular": 1}, 1, {}),
    ("unapproved-terms-home", "front-page.php", {"front": 1, "page": 1, "singular": 1}, 1, {"t2x_terms_approved": False}),
    ("custom-logo-home", "front-page.php", {"front": 1, "page": 1, "singular": 1}, 1, {"custom_logo": 7}),
    ("blog-comments", "index.php", {"singular": 1, "comments": 1}, 1, {}),
    ("tax-disabled-priced", "taxonomy-product_cat.php", {"tax": 1, "archive": 1, "notax": 1}, 2, {"t2x_show_prices": True}),
    ("tax-exclusive-priced", "woocommerce/single-product.php", {"product": 1, "singular": 1, "excl": 1}, 1, {"t2x_show_prices": True}),
    # NL-LOC-FIX-M2A-20260925 (NLQ2-003): region-aware priced happy path. A real, contract-valid
    # offer (theme_stubs.php's theme2exsel_destination_offer fixtures) so the priced branch of
    # theme2exsel_price_view_html() actually renders, not just the enquiry fallback every other
    # probe above exercises.
    ("offer-net-plus-vat-pdp", "woocommerce/single-product.php", {"product": 1, "singular": 1, "offer_net_plus_vat": 1}, 1, {"t2x_show_prices": True}),
    ("offer-all-inclusive-pdp", "woocommerce/single-product.php", {"product": 1, "singular": 1, "offer_all_inclusive": 1}, 1, {"t2x_show_prices": True}),
    ("no-presentation-priced-pdp", "woocommerce/single-product.php", {"product": 1, "singular": 1}, 1, {"t2x_show_prices": True}),
    ("search-with-space", "search.php", {"search": 1, "q": "Acme Office"}, 2, {}),
]


def run_dmcc_tests(php: str) -> dict:
    runner = BUILD / "dmcc_runner.php"
    write(runner, DMCC_RUNNER.replace("__T2X_STUBS__", repr(str(STUBS).replace("\\", "/"))))
    r = subprocess.run([php, "-d", "display_errors=1", "-d", "error_reporting=32767", str(runner), str(THEME).replace("\\", "/")],
                       capture_output=True, text=True, encoding="utf-8")
    try:
        res = json.loads(r.stdout)
    except ValueError:
        res = {"passed": 0, "total": 0, "failures": [{"error": (r.stdout + r.stderr)[:600]}]}
    res["rc"] = r.returncode
    return res


def run_probes(php: str) -> dict:
    runner = BUILD / "runner.php"
    out = {}
    for label, tpl, ctx, loop, mods in PROBES:
        fixture_mods = {"t2x_terms_approved": True}
        if not ctx.get("no_email"):
            fixture_mods["t2x_enquiry_email"] = "trade@example.test"
        fixture_mods.update(mods)
        r = subprocess.run([php, "-d", "display_errors=1", "-d", "error_reporting=32767", str(runner), str(THEME).replace("\\", "/"),
                            tpl, json.dumps(ctx), str(loop), json.dumps(fixture_mods)], capture_output=True, text=True, encoding="utf-8")
        (BUILD / f"probe-{label}.html").write_text(r.stdout, encoding="utf-8")
        problems = re.findall(r"(?:PHP )?(?:Fatal error|Parse error|Warning|Notice|Deprecated)[^\n]*", r.stdout + r.stderr)
        out[label] = {"html": r.stdout, "rc": r.returncode, "problems": problems[:3]}
    return out


def probe_checks(pr: dict) -> list[tuple[str, bool, str]]:
    """What each probe must show (runtime evidence for the SITE-G-R1 fixes)."""
    def ok(label: str) -> bool:
        return pr[label]["rc"] == 0 and not pr[label]["problems"] and len(pr[label]["html"]) > 2000

    def vis(label: str) -> str:
        body = pr[label]["html"].split("<body", 1)[-1]
        return re.sub(r"<script\b.*?</script>|<style\b.*?</style>|<template\b.*?</template>", " ", body, flags=re.S)
    C = []
    unapproved = pr["unapproved-terms-home"]["html"]
    C.append(("probe_unapproved_trade_terms_hidden", ok("unapproved-terms-home")
              and 'class="ft__term"' not in unapproved and 'class="as__term"' not in unapproved
              and "Request a return within 14 days" not in unapproved,
              "unapproved legacy trade clauses absent from the homepage and helper"))
    C.append(("probe_unapproved_footer_has_buying_routes", ok("unapproved-terms-home")
              and 'class="ft__stock-list"' in unapproved
              and 'class="ft__route-grid"' in unapproved
              and 'id="ft-terms-h"' in unapproved,
              "the footer keeps a buying guide beside stocked departments without unapproved clauses"))
    C.append(("probe_custom_logo_uses_site_asset", ok("custom-logo-home")
              and 'class="t2x-custom-logo"' in pr["custom-logo-home"]["html"]
              and 'alt="Example Trade"' in pr["custom-logo-home"]["html"],
              "a configured custom logo renders inside the existing header/footer links"))
    C.append(("probe_blog_comments_render", ok("blog-comments")
              and '<section id="comments" class="comments-area">' in pr["blog-comments"]["html"]
              and 'class="comment-form"' in pr["blog-comments"]["html"],
              "ordinary WordPress posts render a comment list and form"))
    for lb in ("no-recipient-pdp", "no-recipient-category", "no-recipient-home", "no-recipient-cart"):
        h = pr[lb]["html"]
        C.append((f"probe_{lb}_no_enquiry_link", ok(lb) and "mailto:" not in h and '"email":""' in h and "fairfields" not in h,
                  "no valid recipient: no mailto link anywhere, empty script email"))
        C.append((f"probe_{lb}_no_helper_no_person_claim", ok(lb) and 'id="as-launch"' not in h and 'id="as-mail"' not in h
                  and 'id="assistant-slot"' not in h and not re.search(r"person replies|a person can", h, re.I),
                  "no human route: no helper, no launcher, no #as-mail, no 'a person replies' claim"))
    h = pr["no-recipient-pdp"]["html"]
    C.append(("probe_no_route_pdp_no_qa_widget_no_promise", ok("no-recipient-pdp") and 'id="qa-q"' not in h and 'id="qa-send"' not in h
              and not re.search(r"send us the question|send it to us|we will answer|automated helper", h, re.I),
              "no human route: no product Q&A widget and no 'send us the question' promise (page + script strings)"))
    h = pr["contact-route-pdp"]["html"]
    C.append(("probe_contact_route_pdp_qa_labelled_and_routed", ok("contact-route-pdp") and 'id="qa-q"' in h and '<p class="qa__disc">This is an automated helper' in h
              and 'id="qa-send" href="https://example.test/product/stub-42/"' in h and "mailto:" not in h,
              "contact page only: Q&A labelled automated, question routed to the contact page"))
    C.append(("probe_contact_route_pdp_exact_copy", 'Ask a person on our contact page - quote the product reference <code id="qa-ref" class="qa__ref">0196337379985</code> in your message.' in h
              and '<button type="button" class="btn btn--secondary qa__copy" data-copy="qa-ref" hidden>Copy reference</button>' in h
              and "attached" not in h.split('id="faq"', 1)[-1].split("</section>", 1)[0],
              "contact page: exact copy, copyable reference, no 'attached' claim"))
    h = pr["email-route-pdp"]["html"]
    C.append(("probe_email_route_pdp_exact_copy", ok("email-route-pdp")
              and '<p id="qa-ask-note">Not answered here? Send us the question with the product reference attached and we will answer it with your quotation.</p>' in h
              and 'id="qa-send" href="mailto:trade@example.test?subject=Question%3A%20Stub%20Printer%204220e%20%280196337379985%29">Email this question</a>' in h
              and "contact page - quote" not in h and 'data-copy="qa-ref"' not in h,
              "email: the reference really is attached (in the subject), so the copy may say so"))
    got = pr.get("_js", {}).get("copy-contact-route-pdp", "not run")
    C.append(("probe_contact_route_pdp_copy_button_js", got.startswith("clicked|Reference ") and got.endswith("|ok"), f"headless Chrome: {got}"))
    v = vis("tax-disabled-priced")
    C.append(("probe_tax_disabled_refuses_prices", ok("tax-disabled-priced") and "£79.00" not in v and "(inc. VAT)" not in v and "Price on enquiry" in v,
              "taxes off + both displays incl: priced mode stays off"))
    h = pr["contact-route-home"]["html"]
    C.append(("probe_contact_page_is_the_human_route", ok("contact-route-home") and 'id="as-mail" href="https://example.test/product/stub-42/"' in h
              and "mailto:" not in h and '"contact":"https:' in h.replace("\\/", "/"), "no email + contact page: helper links the contact page"))
    C.append(("probe_contact_page_keeps_quote_route", ok("contact-route-home") and 'id="qp-send" href="https://example.test/product/stub-42/"' in h
              and 'data-quote-open' in h, "no email + contact page: quote list and footer keep a human route"))
    for lb, want in (("no-recipient-home", "no-form ok"), ("contact-route-home", "submitted ok"), ("email-route-home", "submitted ok")):
        got = pr.get("_js", {}).get(lb, "not run")
        C.append((f"probe_{lb}_helper_submit_js", got == want, f"headless Chrome: {got} (want {want})"))
    h = pr["title-fails-category"]["html"]
    C.append(("probe_title_fails_hidden_from_listing", ok("title-fails-category") and '<article class="row"' not in h
              and "Limited stock" not in h and '"@type":"Product"' not in h.replace(" ", ""), "failing title: no row, no ItemList product"))
    h, v = pr["title-fails-pdp"]["html"], vis("title-fails-pdp")
    C.append(("probe_title_fails_pdp_shows_sku", ok("title-fails-pdp") and '<h1 class="ttl">588K4B#629</h1>' in h and "Limited stock" not in h
              and "t2x-admin-note" not in h, "failing title: SKU heading, no admin note for shoppers"))
    h = pr["title-fails-pdp-admin"]["html"]
    C.append(("probe_title_fails_admin_note", ok("title-fails-pdp-admin") and "t2x-admin-note" in h and "Limited stock" not in h,
              "admin (edit_products) sees why"))
    h = pr["external-document"]["html"]
    C.append(("probe_external_document_link_only", ok("external-document") and "<iframe" not in h and "manufacturer.example" in h
              and 'rel="noopener noreferrer nofollow"' in h and "opens the manufacturer" in h
              and not re.search(r'<link[^>]+manufacturer\.example|prefetch|preload[^>]+manufacturer', h), "manufacturer host: plain link on demand, no iframe, no prefetch"))
    v = vis("tax-exclusive-priced")
    C.append(("probe_tax_exclusive_refuses_prices", ok("tax-exclusive-priced") and "£79.00" not in v and "Price on enquiry" in v
              and '"offers"' not in pr["tax-exclusive-priced"]["html"], "tax display excl: priced mode stays off"))
    # NL-LOC-FIX-M2A-20260925 (NLQ2-003): the region-aware priced happy path - an offer actually
    # renders a price (not just the enquiry fallback every probe above exercises).
    h = pr["offer-net-plus-vat-pdp"]["html"]
    C.append(("probe_offer_net_plus_vat_renders_price", ok("offer-net-plus-vat-pdp")
              and 'class="t2x-price t2x-price--net_plus_vat"' in h and "12.50" in h and "excl. VAT" in h
              and 't2x-price__line--vat' in h and 't2x-price__line--gross' in h and "Price on enquiry" not in h,
              "net_plus_vat offer: excl.-VAT headline plus separate VAT/gross lines, no enquiry fallback"))
    h = pr["offer-all-inclusive-pdp"]["html"]
    C.append(("probe_offer_all_inclusive_renders_one_price", ok("offer-all-inclusive-pdp")
              and 'class="t2x-price t2x-price--all_inclusive"' in h and "27.91" in h and "total price" in h
              and 't2x-price__line--vat' not in h and 't2x-price__line--gross' not in h and "Price on enquiry" not in h,
              "all_inclusive offer: one total-price line, no separate VAT/gross breakout"))
    h = pr["no-presentation-priced-pdp"]["html"]
    C.append(("probe_no_presentation_falls_to_enquiry", ok("no-presentation-priced-pdp")
              and "Price on enquiry" in h and 'class="t2x-price' not in h,
              "prices on, no offer bridge and no region layer: no presentation -> price on enquiry, not a guess"))
    ld = "".join(re.findall(r'<script type="application/ld\+json">(.*?)</script>', pr["search-with-space"]["html"], re.S))
    C.append(("probe_search_url_encoded_once", ok("search-with-space") and "s=Acme%20Office" in ld and "%2520" not in ld,
              "JSON-LD page URL: Acme Office -> s=Acme%20Office, never %2520"))
    return C


WALKER_RUNNER = r"""<?php
// Category walker test: a rejected parent with an allowed child, beside an allowed branch.
require __T2X_STUBS__;
require $argv[1] . '/inc/dmcc-gate.php';
require $argv[1] . '/inc/dmcc.php';
require $argv[1] . '/inc/catalogue-data.php';
require $argv[1] . '/inc/template-tags.php';
$terms = array( new WP_Term( 50, 'Daily Deals', 9, 0 ), new WP_Term( 51, 'Printers', 5, 50 ), new WP_Term( 55, 'Laser printers', 2, 51 ),
	new WP_Term( 52, 'Scanners', 7, 0 ), new WP_Term( 53, 'Flatbed scanners', 4, 52 ), new WP_Term( 54, 'Clearance', 3, 52 ) );
$w = new Theme2exsel_Cat_Walker();
echo $w->walk( $terms, 0, array( 'current_category' => 0 ) );
"""


def walker_check(php: str) -> tuple[bool, str]:
    runner = BUILD / "walker_runner.php"
    write(runner, WALKER_RUNNER.replace("__T2X_STUBS__", repr(str(STUBS).replace("\\", "/"))))
    r = subprocess.run([php, "-d", "display_errors=1", str(runner), str(THEME).replace("\\", "/")], capture_output=True, text=True, encoding="utf-8")
    out = r.stdout
    stack, ok = [], r.returncode == 0 and "Warning" not in out and "Fatal" not in out
    for m in re.finditer(r"<(/?)(ul|li)\b[^>]*>", out):
        if not m.group(1):
            if m.group(2) == "ul" and (not stack or stack[-1] != "li"):
                ok = False                                  # a <ul> must sit inside an <li>
            stack.append(m.group(2))
        elif not stack or stack.pop() != m.group(2):
            ok = False
    ok = ok and not stack and all(x not in out for x in ("Daily Deals", "Printers<", "Laser printers", "Clearance")) \
        and "Scanners" in out and "Flatbed scanners" in out
    return ok, re.sub(r"\s+", " ", re.sub(r'href="[^"]*"', "", out))[:300]


def add_query_arg_preencoded() -> list[str]:
    """add_query_arg() calls whose arguments rawurlencode()/urlencode() a value (T2X-007)."""
    bad = []
    for f in theme_files():
        if f.suffix != ".php":
            continue
        src = read(f)
        for m in re.finditer(r"\badd_query_arg\s*\(", src):
            i, depth = m.end(), 1
            while i < len(src) and depth:
                depth += {"(": 1, ")": -1}.get(src[i], 0)
                i += 1
            if re.search(r"\b(?:raw)?urlencode\s*\(", src[m.end():i]):
                bad.append(f"{rel(f)}:{src.count(chr(10), 0, m.start()) + 1}")
    return bad


def php_scan(php: str, files: list[pathlib.Path]) -> dict:
    BUILD.mkdir(parents=True, exist_ok=True)
    scan = BUILD / "scan.php"
    write(scan, PHP_SCAN)
    r = subprocess.run([php, str(scan)] + [str(f) for f in files], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"package_theme: token scan failed: {r.stderr[:400]}")
    return json.loads(r.stdout)


def php_lint(php: str, files: list[pathlib.Path]) -> list[str]:
    bad = []
    for f in files:
        r = subprocess.run([php, "-l", str(f)], capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0 or "No syntax errors" not in r.stdout:
            bad.append(f"{rel(f)}: {(r.stdout + r.stderr).strip()[:200]}")
    return bad


def smoke(php: str) -> tuple[list[dict], dict]:
    runner = BUILD / "runner.php"
    write(runner, SMOKE_RUNNER.replace("__T2X_STUBS__", repr(str(STUBS).replace("\\", "/"))))
    results, extras = [], {}
    runs = SMOKE + [("extras", "index.php", {"search": 1, "run": "extras"}, 1, {})]
    for label, tpl, ctx, loop, mods in runs:
        fixture_mods = {"t2x_terms_approved": True, "t2x_enquiry_email": "trade@example.test"}
        fixture_mods.update(mods)
        r = subprocess.run([php, "-d", "display_errors=1", "-d", "error_reporting=32767", str(runner), str(THEME).replace("\\", "/"),
                            tpl, json.dumps(ctx), str(loop), json.dumps(fixture_mods)], capture_output=True, text=True, encoding="utf-8")
        out = r.stdout
        (BUILD / f"smoke-{label}.html").write_text(out, encoding="utf-8")
        problems = re.findall(r"(?:PHP )?(?:Fatal error|Parse error|Warning|Notice|Deprecated)[^\n]*", out + r.stderr)
        results.append({"label": label, "template": tpl, "rc": r.returncode, "bytes": len(out), "problems": problems[:3], "html": out})
        if label == "extras":
            m = re.search(r"<!--T2X-EXTRAS (.*?) -->", out, re.S)
            extras = json.loads(m.group(1)) if m else {}
    return results, extras


def smoke_page_checks(res: dict) -> list[tuple[str, bool, str]]:
    """What a rendered page must be, per smoke run."""
    h, lb = res["html"], res["label"]
    body = h.split("<body", 1)[-1]
    lds = re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
    data = re.findall(r'<script type="application/json" id="t2x-data">(.*?)</script>', h, re.S)
    ld_ok, types = False, set()
    if len(lds) == 1:
        try:
            g = json.loads(lds[0])["@graph"]
            types = {x.get("@type") for x in g}
            ld_ok = {"Organization", "WebSite"} <= types and not re.search(r'"(?:aggregateRating|review|reviews)"', lds[0])
        except (ValueError, KeyError):
            ld_ok = False
    data_ok = False
    if len(data) == 1:
        try:
            dd = json.loads(data[0])
            data_ok = bool(dd.get("email")) and len(dd.get("intents", [])) == 7
        except ValueError:
            data_ok = False
    visible = re.sub(r"<script\b.*?</script>|<style\b.*?</style>|<template\b.*?</template>", " ", body, flags=re.S)
    checks = [
        (f"smoke_{lb}_renders_clean", res["rc"] == 0 and not res["problems"] and res["bytes"] > 2000, "; ".join(res["problems"]) or f"rc={res['rc']} bytes={res['bytes']}"),
        (f"smoke_{lb}_shell", re.match(r'[^>]*>\s*<a class="skip" href="#main">', body) is not None and h.count('<header class="hd"') == 1
         and len(re.findall(r'<footer class="ft[" ]', h)) == 1 and h.count('id="main"') == 1
         and h.find("</main>") < (re.search(r'<footer class="ft[" ]', h) or re.search(r"$", h)).start(), "skip link first, one header, one main, one footer after it"),
        (f"smoke_{lb}_jsonld_and_data", (ld_ok or (lb == "404" and not lds)) and data_ok, f"types={sorted(t for t in types if t)}"),
        (f"smoke_{lb}_dmcc", "<del" not in visible and "star-rating" not in visible and not re.search(r"Save (?:up to )?\d|only \d+ left|£99|Rated \d", visible),
         "no <del>, no stars, flagged store text dropped"),
    ]
    # NL-LOC-THEME-G3: this isolated PHP harness (theme_stubs.php) never defines the region
    # layer's ff_region_price_presentation() (roadmap/phase2/amazon_own/ff-amz-region.php,
    # loaded only by a real WordPress install), so theme2exsel_region_available() and every
    # destination presentation stay unresolved here regardless of t2x_show_prices or the
    # WooCommerce tax settings a context toggles (see inc/price-presentation.php
    # theme2exsel_store_view() / theme2exsel_fallback_presentation()). That is the fail-closed
    # path working as designed (NL-LOC-THEME-G1): every priced context and every basket,
    # checkout and account context renders "Price on enquiry" / the locked commerce shell in
    # this harness. The live-price / open-shortcode happy paths need a region-layer-aware
    # fixture (out of this card's boundary) to exercise for real.
    commerce_shell = lb in ("cart", "checkout", "account") or "-tax-" in lb
    if lb.startswith(("category", "shop", "search", "product", "home")) and lb != "search-zero":
        checks.append((f"smoke_{lb}_price_policy", "Price on enquiry" in visible,
                       "price on enquiry: no region layer in this isolated harness, so no destination presentation resolves"))
    if lb.startswith(("category", "shop")):
        checks.append((f"smoke_{lb}_listing", 'id="rows"' in h and h.count('<article class="row"') == 2 and 'id="pager"' in h and 'id="scroll"' in h
                       and ("CollectionPage" in types) and '"position":' + ("49" if "page-2" in lb else "1") in lds[0].replace(" ", ""), "rows, pager, scroller, CollectionPage with page-continued positions"))
    if lb == "search":
        checks.append(("smoke_search_layout", "SearchResultsPage" in types and 'id="not-found"' in h and 'id="refine-q"' in h, "SearchResultsPage + Didn't find it band"))
    if lb == "search-zero":
        checks.append(("smoke_search_zero_state", 'id="no-results"' in h and 'id="again-q"' in h, "zero-results band"))
    if lb.startswith("product"):
        checks.append((f"smoke_{lb}_anatomy", all(f'id="{i}"' in h for i in ("gallery", "at-a-glance", "about", "buybox", "specs", "docs", "box", "faq", "freshness", "lbx", "jump"))
                       and "Product" in types and "offers" not in lds[0] and 'data-ean="0196337379985"' in h, "PDP sections, Product LD, no offers while on enquiry"))
        # 2026-10-10: product questions, videos and similar products, each gate shown to fire
        checks.append((f"smoke_{lb}_product_faq", "How big is it?" in h and "It measures 30 cm by 20 cm." in h
                       and "Is it a bargain?" not in h and "save 20%" not in h, "ff_faq renders; a row with a price claim is dropped whole"))
        checks.append((f"smoke_{lb}_videos", 'id="videos"' in h and h.count("<video ") == 1 and "manufacturer.example/overview.mp4" in h
                       and 'preload="none"' in h and "insecure.mp4" not in h and "presentation-fr.mp4" not in h
                       and h.index('id="videos"') < h.index('id="specs"'),
                       "one https EN video above the specs; the http and the French video are refused on an en_GB page"))
        checks.append((f"smoke_{lb}_similar", 'id="similar"' in h and h.count('class="rel__card"') == 1 and "/product/stub-2/" in h,
                       "ff_similar resolves only the EAN that has a published product"))
    if commerce_shell:
        checks.append((f"smoke_{lb}_fails_closed", 'id="cx-locked"' in h and "Basket unavailable until pricing is configured" in visible
                       and "£" not in visible and "[woocommerce_" not in h and "woocommerce-Price-amount" not in h, "notice, no shortcode, no price"))
    if lb == "home":
        checks.append(("smoke_home_anatomy", all(x in h for x in ('id="featured"', 'id="quote-card"', 'class="ab"', 'id="new"', 'class="si"', 'id="assistant-slot"')), "hero, quote card, answer card, rail, sign-in, helper"))
    return checks


# --------------------------------------------------------------------- static PHP lexer --
def php_code_only(src: str) -> tuple[str, list[str]]:
    """PHP code with strings, comments and inline HTML removed (for the balance check), plus
    problems found (unterminated string/comment, heredoc use)."""
    out, probs, i, n, php = [], [], 0, len(src), False
    while i < n:
        if not php:
            j = src.find("<?php", i)
            k = src.find("<?=", i)
            cand = [x for x in (j, k) if x >= 0]
            if not cand:
                break
            i = min(cand) + (5 if min(cand) == j else 3)
            php = True
            continue
        c = src[i]
        if src.startswith("?>", i):
            php = False
            i += 2
            out.append(";")
            continue
        if src.startswith("<<<", i):
            # NL-LOC-THEME-G4: heredoc/nowdoc support. inc/locale-registry.php's canonical JSON
            # block (G2) is a nowdoc - the whole body is opaque data, same treatment as a quoted
            # string (excluded from brace counting), not code the balance check should see.
            m = re.match(r"<<<[ \t]*(['\"]?)([A-Za-z_]\w*)\1[ \t]*\r?\n", src[i:])
            if m:
                ident = m.group(2)
                body_start = i + m.end()
                close = re.compile(rf"(?m)^[ \t]*{re.escape(ident)}\b").search(src, body_start)
                if close:
                    out.append("''")
                    i = close.end()
                    continue
                probs.append(f"unterminated heredoc/nowdoc {ident}")
                break
            probs.append("heredoc/nowdoc used")
            i += 3
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            if j < 0:
                probs.append("unterminated comment")
                break
            i = j + 2
            continue
        if src.startswith("//", i) or c == "#":
            j = i
            while j < n and src[j] != "\n" and not src.startswith("?>", j):
                j += 1
            i = j
            continue
        if c in "'\"":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            if j >= n:
                probs.append(f"unterminated string at {i}")
                break
            out.append("''")
            i = j + 1
            continue
        out.append(c)
        i += 1
    return "".join(out), probs


def balanced(code: str) -> str:
    pairs, stack = {")": "(", "]": "[", "}": "{"}, []
    for ch in code:
        if ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            if not stack or stack[-1] != pairs[ch]:
                return f"unexpected {ch}"
            stack.pop()
    return "" if not stack else f"unclosed {''.join(stack)}"


# -------------------------------------------------------------------------------- POT --
def pot_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")


def write_pot(scan: dict, version: str) -> int:
    entries: dict[tuple, dict] = {}
    for file, data in scan.items():
        if file.startswith("__"):
            continue
        rf = rel(pathlib.Path(file))
        tcomments = dict((ln, txt) for ln, txt in data["translators"])
        for g in data["gettext"]:
            a = g["args"]
            if not a or a[0] is None:
                continue
            ctx = a[1] if g["fn"] in ("_x", "_ex", "esc_html_x", "esc_attr_x") else None
            plural = a[1] if g["fn"] == "_n" else (a[2] if g["fn"] == "_nx" else None)
            if g["fn"] == "_nx":
                ctx = a[3]
            key = (ctx, a[0], plural)
            e = entries.setdefault(key, {"refs": [], "tc": None})
            e["refs"].append(f"{rf}:{g['line']}")
            for ln in (g["line"] - 1, g["line"] - 2, g["line"] - 3, g["line"]):
                if ln in tcomments and not e["tc"]:
                    e["tc"] = tcomments[ln]
    style = read(THEME / "style.css")
    # Publisher identity is a proper name, not a translated storefront string.
    for field in ("Theme Name", "Description"):
        m = re.search(rf"^{field}:\s*(.+)$", style, re.M)
        if m:
            entries.setdefault((None, m.group(1).strip(), None), {"refs": ["style.css"], "tc": f"{field} of the theme"})
    # Reproducible builds: the .pot creation stamp is the day of the release, not the minute of
    # the build, so two packager runs of the same source produce a byte-identical zip and the QA
    # receipt's container hash stays valid (Codex R4 flagged the drift).
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d 00:00+0000")
    lines = ["# Copyright (C) 2026 Exsel AI Inc.", "# This file is distributed under the GPL-2.0-or-later.",
             'msgid ""', 'msgstr ""', f'"Project-Id-Version: theme2exsel {version}\\n"',
             '"Report-Msgid-Bugs-To: admin@shop.exsel.ai\\n"', f'"POT-Creation-Date: {now}\\n"',
             '"MIME-Version: 1.0\\n"', '"Content-Type: text/plain; charset=UTF-8\\n"', '"Content-Transfer-Encoding: 8bit\\n"',
             '"PO-Revision-Date: YEAR-MO-DA HO:MI+ZONE\\n"', '"Last-Translator: FULL NAME <EMAIL@ADDRESS>\\n"',
             '"Language-Team: LANGUAGE <LL@li.org>\\n"', '"X-Generator: package_theme.py\\n"', '"X-Domain: theme2exsel\\n"', ""]
    for (ctx, msgid, plural), e in sorted(entries.items(), key=lambda kv: kv[1]["refs"][0]):
        if e["tc"]:
            lines.append("#. " + e["tc"].replace("\n", " "))
        lines.append("#: " + " ".join(e["refs"][:6]))
        if re.search(r"%(\d\$)?[sd]", msgid):
            lines.append("#, php-format")
        if ctx:
            lines.append(f'msgctxt "{pot_escape(ctx)}"')
        lines.append(f'msgid "{pot_escape(msgid)}"')
        if plural:
            lines += [f'msgid_plural "{pot_escape(plural)}"', 'msgstr[0] ""', 'msgstr[1] ""']
        else:
            lines.append('msgstr ""')
        lines.append("")
    write(THEME / "languages" / "theme2exsel.pot", "\n".join(lines))
    return len(entries)


# ----------------------------------------------------------------------- STORE_TERMS --
def store_terms_from_source() -> list[dict]:
    """The certified STORE_TERMS read from build_pdp_v2.py without importing it (ast).

    Only the top-level STORE_TERMS assignment is parsed (from its line to the first column-0
    "]"), so the packager runs on any supported Python: the rest of build_pdp_v2.py uses
    Python 3.12 f-string syntax that 3.11 (the RunPod image) cannot parse.
    """
    src = read(PDP_PY)
    m = re.search(r"^STORE_TERMS\s*=\s*\[.*?^\]", src, re.S | re.M)
    if not m:
        return []
    tree = ast.parse(m.group(0))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "STORE_TERMS" for t in node.targets):
            out = []
            for d in node.value.elts:
                row = {}
                for k, v in zip(d.keys, d.values):
                    key = k.value
                    if isinstance(v, ast.Constant):
                        row[key] = v.value
                    elif isinstance(v, ast.BinOp) and isinstance(v.right, ast.Constant):
                        row[key] = v.right.value           # SITE + "/path/" -> the path
                out.append(row)
            return out
    return []


def php_default_terms() -> list[dict]:
    src = read(THEME / "inc" / "customizer.php")
    block = src[src.index("function theme2exsel_default_terms"):src.index("function theme2exsel_hero_palette")]
    rows = []
    for m in re.finditer(r"'label' => __\( '((?:[^'\\]|\\.)*)'.*?'text'\s+=> __\( '((?:[^'\\]|\\.)*)'.*?'cite'\s+=> __\( '((?:[^'\\]|\\.)*)'.*?'url'\s+=> '([^']*)'", block, re.S):
        rows.append({k: v.replace("\\'", "'") for k, v in zip(("label", "text", "cite", "href"), m.groups())})
    return rows


# ------------------------------------------------------------------------- self-test --
def self_test(rec: dict, scan: dict, lint_bad: list[str], smoke_res: list[dict], extras: dict) -> list[tuple[str, bool, str]]:
    C: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        C.append((name, bool(ok), detail))

    files = theme_files()
    names = {rel(p) for p in files}
    for r in REQUIRED:
        add(f"file:{r}", r in names)
    style = read(THEME / "style.css")
    hdr = style[:style.find("*/")]
    for k, v in STYLE_HEADER.items():
        m = re.search(rf"^\s*{re.escape(k)}:\s*(.+?)\s*$", hdr, re.M)
        add(f"style_header:{k}", bool(m) and m.group(1) == v, m.group(1) if m else "missing")
    add("style_header:Description", re.search(r"^\s*Description:\s*\S.{40,}$", hdr, re.M) is not None)

    php_files = [p for p in files if p.suffix == ".php"]
    for t in TOP_TEMPLATES:
        src = read(THEME / t)
        add(f"template_header_footer:{t}", re.search(r"\bget_header\s*\(", src) and re.search(r"\bget_footer\s*\(", src))
    partials = [p for p in php_files if rel(p) not in TOP_TEMPLATES]
    add("partials_never_get_header_footer", not [rel(p) for p in partials if re.search(r"\bget_(header|footer)\s*\(", php_code_only(read(p))[0])],
        "header/footer are loaded by top-level templates only")
    bad_open = [rel(p) for p in php_files if not read(p).startswith("<?php")]
    add("php_starts_with_open_tag", not bad_open, ", ".join(bad_open))
    bal = []
    for p in php_files:
        code, probs = php_code_only(read(p))
        b = balanced(code)
        if b or probs:
            bal.append(f"{rel(p)}: {b or ''} {' '.join(probs)}")
    add("php_balanced_outside_strings_comments", not bal, "; ".join(bal))
    add("php_lint_every_file", not lint_bad, "; ".join(lint_bad) or f"{len(php_files)} files, php {scan['__version']}")
    # NL-LOC-THEME-G4: languages/*.l10n.php (compile_po.py output, out of boundary) is a pure
    # `return array(...)` data file - no echo, no side effect, nothing to leak if ever requested
    # directly (a top-level `return` just ends the script). Same category as the languages/
    # exception already carved for no_hardcoded_enquiry_address below: translation-catalog data,
    # not a theme code path. Excluded here instead of hand-patching a generated file, which would
    # only fight the pipeline's own (idempotent, timestamp-only) regeneration on every re-run.
    # NL-LOC-FIX-M2A-20260925 (NLQ2-003): narrowed from "any file under languages/" to "a file
    # under languages/ that actually IS that generated shape" - a stray non-l10n .php file
    # dropped in languages/ no longer inherits the exemption for free.
    # NL-LOC-FIX-M2D-20260925 (NLQ2-003 residual): _is_generated_l10n_php now also checks the
    # filename itself, so the directory-prefix check below is redundant but kept for clarity.
    guard = [rel(p) for p in php_files
             if not re.search(r"defined\( 'ABSPATH' \) \|\| exit;", read(p))
             and not (rel(p).startswith("languages/") and _is_generated_l10n_php(rel(p), read(p)))]
    add("php_abspath_guard_everywhere", not guard, ", ".join(guard))

    internal = {f.lower() for f in scan["__internal"]}
    stub_src = read(STUBS)
    stub_fns = set(re.findall(r"function\s+([A-Za-z_]\w*)\s*\(", stub_src))
    defined = set()
    for f, d in scan.items():
        if not f.startswith("__"):
            defined |= set(d["defs"])
    unknown = sorted({c for f, d in scan.items() if not f.startswith("__") for c, _ in d["calls"]
                      if c not in defined and c.lower() not in internal and c not in stub_fns and c != "mb_substr"
                      and c not in KNOWN_OPTIONAL_API and c not in KNOWN_HARNESS_STUB_GAPS})
    add("php_every_call_resolves", not unknown, ", ".join(unknown) or "theme, PHP core or the WordPress/WooCommerce API list")
    rec["external_api_calls"] = sorted({c for f, d in scan.items() if not f.startswith("__") for c, _ in d["calls"] if c in stub_fns})

    gt = [(rel(pathlib.Path(f)), g) for f, d in scan.items() if not f.startswith("__") for g in d["gettext"]]
    dom_bad = [f"{f}:{g['line']} {g['fn']}" for f, g in gt if not g["args"] or g["args"][-1] != TEXT_DOMAIN]
    add("i18n_text_domain_on_every_call", not dom_bad and len(gt) > 100, "; ".join(dom_bad[:5]) or f"{len(gt)} calls")
    lit_bad = [f"{f}:{g['line']}" for f, g in gt if g["args"][0] is None]
    add("i18n_msgids_are_literals", not lit_bad, "; ".join(lit_bad[:5]))
    add("i18n_pot_written", rec.get("pot_entries", 0) > 150 and "Project-Id-Version: theme2exsel" in read(THEME / "languages/theme2exsel.pot"), str(rec.get("pot_entries")))
    promo = [g["args"][0] for f, g in gt if g["args"][0] and re.search(r"\b(best ?sell\w*|deals?|bargains?|clearance|hurry|limited time|% off|top rated)\b", g["args"][0], re.I)]
    add("copy_no_promo_or_urgency", not promo, "; ".join(promo[:3]))

    echo_bad = []
    for f, d in scan.items():
        if f.startswith("__"):
            continue
        for line, buf, tail in d["echoes"]:
            ok = (re.search(r"\b(esc_html|esc_attr|esc_url|esc_html__|esc_attr__|wp_kses_post|absint|number_format_i18n|wp_json_encode)\s*\(", buf)
                  or "phpcs:ignore WordPress.Security.EscapeOutput" in tail or re.fullmatch(r"\s*(?:'[^']*'|\"[^\"]*\"|\s|\.)*\s*", buf))
            if not ok:
                echo_bad.append(f"{rel(pathlib.Path(f))}:{line}")
    add("php_every_echo_escaped_or_annotated", not echo_bad, "; ".join(echo_bad[:8]))
    raw_input = [f"{rel(p)}:{i}" for p in php_files for i, l in enumerate(read(p).splitlines(), 1)
                 if re.search(r"\$_(GET|POST|REQUEST|COOKIE|SERVER)\b", l) and not re.search(r"sanitize_\w+\(|array_keys\(|isset\(", l)]
    add("php_superglobals_sanitised", not raw_input, "; ".join(raw_input))

    all_text = {rel(p): read(p) for p in files if p.suffix in TEXT_EXT and p.name != "manifest.json"}
    add("no_electro_anywhere", not [f for f, s in all_text.items() if re.search(r"electro", s, re.I)])
    enq = re.findall(r"wp_(?:enqueue|register)_(?:script|style)\(\s*'[^']+',\s*([^,]+),", read(THEME / "inc/enqueue.php"))
    add("enqueue_sources_are_theme_files", bool(enq) and all("THEME2EXSEL_URI" in s and "http" not in s and "//" not in s for s in enq), " | ".join(enq))
    asset_urls = [f for f in ("assets/css/theme.css", "assets/css/critical.min.css", "assets/js/theme.js")
                  if re.search(r"https?://|url\(\s*['\"]?//", read(THEME / f))]
    add("no_external_url_in_css_js", not asset_urls, ", ".join(asset_urls))
    urls = sorted({(f, u) for f, s in all_text.items() if f.endswith((".php", ".css", ".js")) for u in re.findall(r"https?://([A-Za-z0-9.-]+)", s)})
    bad_urls = [f"{f}: {u}" for f, u in urls if not any(u == h or u.endswith("." + h) for h in URL_ALLOW)]
    add("urls_only_store_schema_licence", not bad_urls, "; ".join(bad_urls[:5]))
    add("no_tag_to_remote_script_or_style", not [f for f, s in all_text.items() if f.endswith(".php") and re.search(r"<(script|link)[^>]+(src|href)=\"https?://", s)])

    dels = [f"{f}:{i}" for f, s in all_text.items() if f.endswith((".php", ".js")) for i, l in enumerate(s.splitlines(), 1)
            if "<del" in l and "preg_replace" not in l and "#<del" not in l and not re.match(r"\s*(\*|//|/\*)", l)]
    add("dmcc_no_del_output_path", not dels, "; ".join(dels))
    flash = [f"{f}:{i}" for f, s in all_text.items() if f.endswith(".php") for i, l in enumerate(s.splitlines(), 1)
             if re.search(r"woocommerce_show_product(_loop)?_sale_flash|woocommerce_template_(loop|single)_rating", l) and "remove_action" not in l]
    add("dmcc_sale_flash_and_ratings_only_unhooked", not flash, "; ".join(flash))
    add("dmcc_no_rating_or_review_calls", not [f for f, s in all_text.items() if f.endswith(".php")
                                                 and re.search(r"wc_get_rating_html|get_average_rating|get_review_count|get_rating_count|aggregateRating", s)])
    add("dmcc_no_onsale_or_badge_markup", not [f for f, s in all_text.items() if f.endswith((".php", ".js")) and re.search(r"class=\"[^\"]*\b(onsale|badge|best-?seller|deal)\b", s)])
    dm = read(THEME / "inc/dmcc.php")
    add("dmcc_filters_registered", all(x in dm for x in ("woocommerce_format_sale_price", "woocommerce_sale_flash", "woocommerce_product_is_on_sale",
                                                          "comments_open", "woocommerce_catalog_orderby", "woocommerce_get_price_suffix",
                                                          "woocommerce_structured_data_product", "pre_option_woocommerce_enable_reviews")))
    add("dmcc_css_backstop_kept", "del,.star-rating" in read(THEME / "assets/css/theme.min.css"))

    output_map_path = THEME / "docs/content-output-map.json"
    try:
        output_map = json.loads(read(output_map_path))
        output_sites = output_map.get("sites", [])
    except (OSError, ValueError):
        output_sites = []
    ungated_sites = [s for s in output_sites if not s.get("gated_after")]
    malformed_sites = [s for s in output_sites if not all(k in s for k in ("path", "function", "gated_before", "gated_after"))]
    add("customer_visible_output_map_all_gated", bool(output_sites) and not ungated_sites and not malformed_sites,
        f"{len(output_sites)} sites; ungated={len(ungated_sites)} malformed={len(malformed_sites)}")

    seo = read(THEME / "inc/seo.php")
    add("seo_ai_crawlers_in_robots", all(b in seo for b in ("Googlebot", "Bingbot", "OAI-SearchBot", "PerplexityBot", "ClaudeBot"))
        and all(b in extras.get("robots_txt", "") for b in ("OAI-SearchBot", "ClaudeBot")), "filter + rendered robots.txt")
    add("seo_graph_types", all(x in seo for x in ("'Organization'", "'WebSite'", "'SearchAction'", "'BreadcrumbList'", "'CollectionPage'",
                                                  "'SearchResultsPage'", "'ItemList'", "'Product'")))
    # NL-LOC-FIX-M2A-20260925 (NLQ2-003): a control-flow check, not string order - a case like
    # `if ( false && theme2exsel_show_prices() ) { ... } $item['offers'] = ...;` would still
    # satisfy "the guard string appears before the assignment" but never actually gate it. This
    # walks matching braces to require the offers assignment be lexically INSIDE both the
    # theme2exsel_show_prices() if-block and the nested $price if-block, so the gate must
    # actually wrap the write, not merely precede it in the source text.
    # NL-LOC-FIX-M2D-20260925 (NLQ2-003 residual 1): the brace-matching alone still false-greened
    # on a negated call (`if ( ! theme2exsel_show_prices() )`) or an inverted comparator
    # (`if ( $price <= 0 )`) because it only checked the guard substring was PRESENT inside a
    # wrapping if, never that the condition was POSITIVE. _seo_offers_properly_gated /
    # _seo_offers_gated_by / _condition_is_positive (module level) now check polarity too, and
    # three in-memory mutants below prove the check actually catches a regression here.
    add("seo_offers_only_when_prices_shown", _seo_offers_properly_gated(seo))

    fn_body = _seo_ld_product_fn_body(seo)
    _seo_mutants = {
        "seo_offers_gate_catches_negated_show_prices_mutant": (
            "if ( theme2exsel_show_prices() ) {", "if ( ! theme2exsel_show_prices() ) {"),
        "seo_offers_gate_catches_inverted_price_comparator_mutant": (
            "if ( $price > 0 ) {", "if ( $price <= 0 ) {"),
        "seo_offers_gate_catches_removed_price_condition_mutant": (
            "if ( $price > 0 ) {", "if ( true ) {"),
    }
    for test_name, (needle, mutated) in _seo_mutants.items():
        mutant_fn_body = fn_body.replace(needle, mutated, 1) if needle in fn_body else ""
        # A mutant is only a valid negative self-test if the replace actually fired (the real
        # source still contains the exact needle) and the mutated text differs from the real
        # one - otherwise the test would trivially pass for the wrong reason.
        add(test_name,
            bool(mutant_fn_body) and mutant_fn_body != fn_body and not (
                bool(mutant_fn_body) and _seo_offers_gated_by(mutant_fn_body, "theme2exsel_show_prices()")
                and _seo_offers_gated_by(mutant_fn_body, "$price")),
            "gate correctly reports false-gated on the mutant" if mutant_fn_body else f"needle not found: {needle!r}")
    add("seo_noindex_commerce_search_sort", all(x in seo for x in ("is_cart()", "is_checkout()", "is_account_page()", "'orderby'", "noindex")))
    add("seo_prev_next_and_self_canonical", 'rel="prev"' in seo and 'rel="next"' in seo and "get_pagenum_link( $paged, false )" in seo)

    setup = read(THEME / "inc/setup.php")
    add("supports_declared", all(f"'{s}'" in setup for s in ("title-tag", "post-thumbnails", "html5", "woocommerce", "automatic-feed-links", "responsive-embeds"))
        and set(extras.get("supports", [])) >= {"title-tag", "woocommerce", "html5"})
    add("wc_gallery_features_off", all(f"remove_theme_support( 'wc-product-gallery-{x}' )" in setup for x in ("zoom", "lightbox", "slider"))
        and not {"wc-product-gallery-zoom", "wc-product-gallery-lightbox", "wc-product-gallery-slider"} & set(extras.get("supports", [])))
    add("menus_registered", set(extras.get("menus", [])) == {"primary", "footer-1", "footer-2", "footer-3", "footer-4"})
    enq_src = read(THEME / "inc/enqueue.php")
    add("script_deferred_and_versioned", "'strategy'  => 'defer'" in enq_src and "THEME2EXSEL_VERSION" in enq_src
        and f"define( 'THEME2EXSEL_VERSION', '{rec['version']}' )" in read(THEME / "functions.php"))
    add("enqueued_at_runtime", len(extras.get("enqueued", [])) == 2 and all("/wp-content/themes/theme2exsel/assets/" in u for u in extras.get("enqueued", [])),
        " | ".join(extras.get("enqueued", [])))
    add("customizer_registers", extras.get("customizer_calls", 0) > 60, str(extras.get("customizer_calls")))

    cz = read(THEME / "inc/customizer.php")
    add("default_price_on_enquiry", re.search(r"'t2x_show_prices'\s+=> false,", cz) is not None)
    add("enquiry_email_requires_explicit_public_address", re.search(r"'t2x_enquiry_email'\s+=> '',", cz) is not None
        and "get_option( 'admin_email', '' )" not in cz and "is_email( $email )" in cz,
        "empty default -> no public email; no administrator-email fallback")
    # NL-LOC-THEME-G4: languages/*.l10n.php (compile_po.py output, out of boundary) mirrors the
    # gettext "Report-Msgid-Bugs-To" header into a PHP array - the same address write_pot()
    # itself puts in languages/theme2exsel.pot's header on every build (that file only escapes
    # this scan because .pot isn't .php/.js). It is translation-catalog metadata, never a
    # runtime enquiry-recipient code path (that is inc/quote.php / theme2exsel_enquiry_email(),
    # checked separately below and by enquiry_email_requires_explicit_public_address).
    # NL-LOC-FIX-M2A-20260925 (NLQ2-003): same narrowing as php_abspath_guard_everywhere above -
    # only the generated l10n.php shape is exempt, not every file under languages/.
    # NL-LOC-FIX-M2D-20260925 (NLQ2-003 residual): _is_generated_l10n_php now also requires the
    # exact `languages/<locale>.l10n.php` filename, not just directory + content shape.
    add("no_hardcoded_enquiry_address", not [f for f, s_ in all_text.items()
                                              if f.endswith((".php", ".js"))
                                              and not (f.startswith("languages/") and _is_generated_l10n_php(f, s_))
                                              and "admin@fairfields.shop" in s_],
        "the Fairfields mailbox appears in no code path (languages/ translation-catalog metadata excepted)")
    # NL-LOC-FIX-M2D-20260925 (NLQ2-003 residual 2) negative self-tests: the generated-array
    # SHAPE alone used to be enough to exempt any file under languages/. These in-memory checks
    # (nothing is written to the theme tree) prove the filename is now load-bearing too.
    _real_l10n_src = read(THEME / "languages/nl_NL.l10n.php") if (THEME / "languages/nl_NL.l10n.php").exists() else ""
    add("l10n_exemption_requires_exact_filename_not_just_shape",
        bool(_real_l10n_src)
        and _is_generated_l10n_php("languages/nl_NL.l10n.php", _real_l10n_src)  # real name + real shape: exempt
        and not _is_generated_l10n_php("languages/config.php", _real_l10n_src)  # same shape, wrong name: NOT exempt
        and not _is_generated_l10n_php("languages/subdir/nl_NL.l10n.php", _real_l10n_src),  # wrong depth: NOT exempt
        "same generated array content under a non-*.l10n.php filename no longer inherits the exemption")
    add("l10n_exemption_rejects_email_smuggled_under_generated_shape",
        not _is_generated_l10n_php("languages/config.php", "<?php return array( 'x' => 'admin@fairfields.shop' );"),
        "an array literal containing the live mailbox, dropped under a non-l10n filename, is not exempt")
    add("mailto_only_with_valid_recipient", "if ( '' === $email ) {" in read(THEME / "inc/quote.php")
        and not re.search(r"'mailto:'\s*\.\s*theme2exsel_enquiry_email\(", "".join(s_ for f, s_ in all_text.items() if f.endswith(".php"))),
        "theme2exsel_mailto() returns '' without a recipient")
    dm2 = read(THEME / "inc/dmcc.php")
    pp = read(THEME / "inc/price-presentation.php")
    # NL-LOC-THEME-G3: the former VAT-inclusive-only lock (wc_get_price_including_tax +
    # "(inc. VAT)") was replaced (NL-LOC-THEME-G1) by the per-destination price-presentation
    # component (inc/price-presentation.php, founder ruling D3). The new invariant asserts the
    # three properties that survive: the component is present and is what renders every price;
    # no shipped text hardcodes a single "includes VAT" claim (each presentation carries its own
    # wording); and the fail-closed path (no resolvable destination presentation -> "Price on
    # enquiry") is still wired, with the admin-facing refusal machinery intact.
    # Scoped to the theme's own gettext msgids, not the whole shipped tree: CHANGELOG.md/README.md
    # and the languages/* build outputs legitimately narrate the OLD wording as history/translation
    # source text, which is not a live UI claim.
    vat_claim_gt = [f"{f}:{g['line']}" for f, g in gt if g["args"] and g["args"][0]
                    and re.search(r"[Pp]rices?(?:\s+\w+){0,4}\s+includes?\s+VAT|VAT-inclusive display", g["args"][0])]
    no_vat_inclusive_claim = not vat_claim_gt
    add("prices_per_destination_presentation",
        "function theme2exsel_render_price(" in pp and "function theme2exsel_price_view_html(" in pp
        and "function theme2exsel_price_basis_sentence(" in pp and "theme2exsel_price_view( $product, 'listing' )" in dm2
        and "return theme2exsel_price_enquiry_view( 'no_presentation' );" in pp
        and "esc_html__( 'Price on enquiry', 'theme2exsel' )" in pp
        and "'sanitize_callback' => 'theme2exsel_sanitize_show_prices'" in cz
        and "'validate_callback' => 'theme2exsel_validate_show_prices'" in cz
        and "add_action( 'admin_notices', 'theme2exsel_prices_admin_notice' )" in cz
        and no_vat_inclusive_claim,
        "price component present (theme2exsel_render_price/theme2exsel_price_view_html, inc/price-presentation.php); "
        "no hardcoded VAT-inclusive claim shipped; fails closed to 'Price on enquiry' (theme2exsel_price_enquiry_view('no_presentation')) "
        "when no destination presentation resolves" + ("; VIOLATIONS: " + "; ".join(vat_claim_gt) if vat_claim_gt else ""))
    dtr = rec.get("dmcc_tests", {})
    suite = read(THEME / "inc/dmcc-tests.php")
    must = ["Available for GBP 89.", "Was GBP 120.", "Only three left.", "Rated five stars.", "\\u{00A3}  89", "Print speed up to 8.5 ppm",
            "480 Mbit/s", "4 Port USB C Hub 10Gbps", "Reduces energy consumption by up to 20%", "2-Sided Printing", "1 x Black",
            "Ends tomorrow.", "Offer expires tomorrow.", "Customers love this printer.", "Trusted by professional buyers.",
            "No star ratings or customer reviews are displayed.", "No limited-time offers are made.",
            "It costs ten per item.", "Available until Friday.", "Praised by network administrators.", "Widely acclaimed by IT teams.",
            "No one-star ratings are displayed.", "We do not publish customer feedback.",
            "<div>Customers <strong>love</strong> this printer.<p>Specifications follow.</p></div>"]
    corpus_path = THEME / "docs/dmcc-corpus.json"
    corpus = json.loads(read(corpus_path)).get("cases", []) if corpus_path.exists() else []
    phrases = {c.get("phrase") for c in corpus}
    must += ["The annual fee is twenty per user.", "A 12-seat licence supports 50 users.", "Not a single review is displayed here.",
             "Engineers score it ten-out-of-ten.", "Not a single bad review."]
    srcs = [c.get("source") for c in corpus]
    # NL-LOC-THEME-G4: G2's nl_NL corpus rows carry an additional 'locale' key that
    # inc/dmcc-tests.php::theme2exsel_dmcc_run_tests() reads on purpose (a case with no 'locale'
    # key runs the pre-existing en-GB path unchanged; a tagged case runs the per-locale gate) -
    # the approved per-locale-gate architecture, not schema drift. Required keys unchanged;
    # 'locale' is now also allowed, nothing else.
    CORPUS_REQUIRED_KEYS = {"phrase", "expected", "source", "class"}
    CORPUS_ALLOWED_KEYS = CORPUS_REQUIRED_KEYS | {"locale"}
    must_ok = (all(m in suite or m in phrases for m in must) and "function theme2exsel_dmcc_corpus()" in suite
               and all(srcs.count(x) == 20 for x in ("Codex R1 matrix", "coder adversarial R2", "Codex R2 matrix", "coder adversarial R3", "Codex R3 matrix"))
               and all(CORPUS_REQUIRED_KEYS <= set(c) <= CORPUS_ALLOWED_KEYS and c["expected"] in ("KEEP", "DROP") for c in corpus))
    add("dmcc_corpus_frozen_and_run", len(corpus) >= 100 and dtr.get("corpus") == len(corpus) and must_ok,
        f"docs/dmcc-corpus.json: {len(corpus)} phrases, all run by inc/dmcc-tests.php ({dtr.get('corpus')})")
    doc = read(THEME / "docs/DMCC-compliance.md")
    doc_rows = {m.group(1): m.group(2) for m in re.finditer(r"^\| \d+ \| (.+?) \| [\w-]+ \| [^|]+ \| (KEEP|DROP) \|", doc, re.M)}
    # DMCC-compliance.md freezes the original numbered baseline table. Locale expansions are
    # appended to the machine-run corpus and deliberately remain outside that historical table.
    documented_corpus = corpus[:len(doc_rows)]
    appended_corpus = corpus[len(doc_rows):]
    add("dmcc_doc_matches_corpus", bool(doc_rows) and all(doc_rows.get(c["phrase"]) == c["expected"] for c in documented_corpus)
        and all("locale" in c for c in appended_corpus) and "## Scope of the gate" in doc,
        f"{len(doc_rows)} documented baseline rows; {len(appended_corpus)} appended locale-tagged cases audited in docs/dmcc-corpus.json")
    add("dmcc_gate_suite_passes", dtr.get("total", 0) >= 60 and dtr.get("passed") == dtr.get("total") and must_ok,
        f"{dtr.get('passed')}/{dtr.get('total')} cases; failures: {json.dumps(dtr.get('failures', [])[:3], ensure_ascii=False)[:300]}")
    add("dmcc_clean_is_the_gate_port", "return theme2exsel_gate_production_scrub(" in dm2
        and "function theme2exsel_gate_production_scrub" in read(THEME / "inc/dmcc-gate.php")
        and "theme2exsel_locale_current()" in dm2,
        "theme2exsel_dmcc_clean() = URL-locale-aware production scrub port")
    tt, cs = read(THEME / "inc/template-tags.php"), read(THEME / "woocommerce/content-single-product.php")
    add("identity_gate_titles_departments_brands", "! theme2exsel_product_title_ok( $product )" in tt and "'woocommerce_product_is_visible'" in dm2
        and "theme2exsel_identity_ok( $item->title )" in tt and "current_user_can( 'edit_products' )" in cs
        and "theme2exsel_identity_ok( $name, array( $name ) )" in read(THEME / "inc/catalogue-data.php"), "titles, menus, departments, brands gated")
    add("documents_embed_same_origin_only_no_allowlist", "if ( $theme2exsel_doc['embed'] ) {" in cs and 'rel="noopener noreferrer nofollow"' in cs
        and "t2x_document_hosts" not in "".join(all_text.values()) and "return $origin( $doc ) === $origin( $home );" in cz,
        "iframe only for the site's own origin; manufacturer documents are plain links on demand")
    js_src_all = read(THEME / "assets/js/theme.js") + read(THEME / "assets/js/theme.min.js")
    wk_ok, wk_detail = walker_check(rec["_php"])
    add("walker_rejected_branch_skipped_valid_nesting", wk_ok, wk_detail)
    add("prices_configured_requires_tax_enabled", "return theme2exsel_tax_enabled();" in cz
        and "return theme2exsel_prices_configured() && '' !== theme2exsel_current_presentation();" in cz,
        "theme2exsel_prices_configured() = wc_tax_enabled(); theme2exsel_cart_prices_ready() additionally requires a resolved destination presentation")
    add("commerce_fail_closed_unless_cart_ready", "if ( ! theme2exsel_cart_prices_ready() ) {" in tt
        and "return theme2exsel_cart_prices_ready();" in cz  # theme2exsel_cart_prices_inclusive() deprecated alias
        and "theme2exsel_cart_prices_inclusive()" in read(THEME / "inc/setup.php"),
        "no WooCommerce shortcode (no price) while the basket/checkout/account gate is not ready (tax not enabled, or no destination presentation)")
    add("html_gate_mixed_containers_one_passage_per_run", "function theme2exsel_dmcc_gate_run(" in dm2 and "theme2exsel_dmcc_gate_run( $run );" in dm2,
        "contiguous text + inline siblings between block children are gated as one passage")
    add("html_gate_traverses_every_text_node", "theme2exsel_dmcc_gate_node( $root, true );" in dm2 and dm2.find("$html = wp_kses_post( (string) $html );") < dm2.find("new DOMDocument()"),
        "wp_kses_post first, then DOMDocument over every text node")
    add("js_helper_mail_guarded", "if (mail) {" in js_src_all and "mail.href = personHref" not in js_src_all, "no unguarded #as-mail dereference (theme.js + theme.min.js)")
    add("screenshot_from_compliant_home_render", rec.get("screenshot", {}).get("strip") and not [n for n in rec["screenshot"]["strip"] if PROMO_NAME.search(n)]
        and png_size(THEME / "screenshot.png") == (1200, 900), f"strip: {rec.get('screenshot', {}).get('strip')}")
    js_src = read(THEME / "assets/js/theme.js")
    add("js_recycled_rows_never_hidden", "contentVisibility = 'auto'" in js_src and "contentVisibility = 'hidden'" not in js_src
        and "containIntrinsicSize = 'auto" in js_src, "content-visibility:auto, restorable, still in the a11y tree")
    pre = add_query_arg_preencoded()
    add("add_query_arg_values_not_preencoded", not pre, "; ".join(pre) or "no rawurlencode()/urlencode() inside add_query_arg()")
    css_full = read(THEME / "assets/css/theme.css")
    tap_i = css_full.find(".hd__nav-inner a,.subnav a,.tree a,.tree span,.facet label,.strip__sort select,")
    add("css_controls_meet_44px", tap_i > css_full.find(".hd__nav-inner a{") > 0 and "{min-height:var(--tap);min-width:var(--tap)}" in css_full[tap_i:tap_i + 400],
        "non-inline controls >= var(--tap), declared after the 36px rules")
    for name, okk, detail in probe_checks(rec["_probes"]):
        add(name, okk, detail)
    # theme2exsel 2.0.0 (sellable theme): the nine rows ship as neutral starting wording with no clause citations
    # and stay hidden until the owner switches them on (t2x_terms_approved); one store's verbatim terms no longer ship.
    cz = read(THEME / "inc" / "customizer.php")
    terms_block = cz[cz.index("function theme2exsel_default_terms"):cz.index("function theme2exsel_hero_palette")]
    neutral_rows = re.findall(r"array\( __\( '[^']+', 'theme2exsel' \), __\( '[^']+', 'theme2exsel' \), '/[a-z0-9/-]*' \)", terms_block)
    add("trade_terms_neutral_and_gated", len(neutral_rows) == 9 and "Terms " not in terms_block
        and "get_theme_mod( 't2x_terms_approved', false )" in cz and "'t2x_terms_approved'" in cz.split("function theme2exsel_customize_register", 1)[-1],
        f"{len(neutral_rows)} neutral rows; hidden until the Customizer switch is on")

    css = read(THEME / "assets/css/theme.css")
    add("css_one_root_block", len(re.findall(r"(?m)^:root\{", css)) == 1 and ':root[data-theme="dark"]' in css)
    add("css_tokens_and_hero_accents", all(t in css for t in ("--ink:#0F172A", "--link:#087A78", "--cta:#F4B942", "--belt:#0F172A", "--hero-orange:#FF6A13", "--hero-lime:#C9E265")))
    add("css_font_faces_local_swap", css.count("@font-face") == 2 and css.count("font-display:swap") == 2 and "url('../fonts/mulish-400.woff2')" in css)
    add("css_pdp_rules_scoped", ":where(.single-product) .pdp{" in css.replace(" .pdp {", " .pdp{") or ":where(.single-product) .pdp" in css)
    tops = []
    # .sticky is the certified phone quote bar; WordPress's own "sticky" post class is renamed
    # by the post_class filter in inc/setup.php, so the collision is closed at the source.
    sticky_ok = "theme2exsel_post_class" in setup and "'is-sticky'" in setup

    def grab(p: str) -> str:
        m = re.match(r"^\.([a-z0-9_-]+)(?=[\s.:#\[>{+~,]|$)", p)
        if m and m.group(1) in WP_BODY_CLASSES and not (m.group(1) == "sticky" and sticky_ok):
            tops.append(p)
        return p
    css_walk(css, grab)
    add("css_no_collision_with_wordpress_body_or_post_classes", not tops, "; ".join(tops[:5]))
    add("css_commerce_rules_kept_to_commerce_pages", ":where(main.cx) p a" in css and not re.search(r"(?m)^main p a", css))
    add("css_hidden_attribute_wins", ".pager[hidden]" in css and ".scroll__more[hidden]" in css)
    add("css_min_and_critical", (THEME / "assets/css/theme.min.css").stat().st_size < len(css.encode()) and
        all(x in read(THEME / "assets/css/critical.min.css") for x in (":root{", ".hd{", "__T2X_FONTS__")))

    js = read(THEME / "assets/js/theme.js")
    body = js[js.index("*/") + 2:].strip()
    add("js_single_iife_strict", body.startswith("(function () {") and body.endswith("})();") and "'use strict'" in js)
    add("js_quote_contract", "var KEY = 'ff_quote_list'" in js and r"/^\d{8,14}$/" in js and "x.qty <= 999" in js and "Math.min(999" in js)
    add("js_no_eval_write_or_remote", not re.search(r"\beval\(|new Function|document\.write|https?://|localStorage\.clear", js))
    add("js_same_origin_guards", js.count("location.origin") >= 3)
    node = shutil.which("node")
    if node:
        r = subprocess.run([node, "--check", str(THEME / "assets/js/theme.js")], capture_output=True, text=True)
        r2 = subprocess.run([node, "--check", str(THEME / "assets/js/theme.min.js")], capture_output=True, text=True)
        add("js_syntax_node_check", r.returncode == 0 and r2.returncode == 0, (r.stderr + r2.stderr)[:200] or "theme.js + theme.min.js")
    a11y = read(THEME / "header.php") + read(THEME / "inc/template-tags.php")
    add("a11y_skip_live_dialog", 'class="skip" href="#main"' in a11y and 'aria-live="polite"' in a11y and 'role="dialog" aria-modal="true"' in a11y)

    add("screenshot_1200x900", png_size(THEME / "screenshot.png") == (1200, 900), str(png_size(THEME / "screenshot.png")))
    ctrl = [f for f, s in all_text.items() if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", s)]
    add("no_control_characters", not ctrl, ", ".join(ctrl))
    dbg = [f for f, s in all_text.items() if f.endswith((".php", ".js")) and re.search(r"\bvar_dump\(|\bprint_r\(|\berror_log\(|console\.log\(", s)]
    add("no_debug_output", not dbg, ", ".join(dbg))
    add("page_templates_named", all(re.search(r"^ \* Template Name: theme2exsel", read(THEME / t), re.M) for t in ("page-cart.php", "page-checkout.php", "page-account.php")))
    add("wc_overrides_versioned", all(re.search(r"@version \d", read(THEME / t)) for t in ("woocommerce/single-product.php", "woocommerce/content-single-product.php", "woocommerce/content-product.php")))
    add("licence_gpl", "GNU GENERAL PUBLIC LICENSE" in read(THEME / "LICENSE") and "GPL-2.0-or-later" in read(THEME / "LICENSE"))
    readme = read(THEME / "README.md")
    add("readme_covers_setup", all(x in readme for x in ("php -l", "pa_brand", "_global_unique_id", "Customizer", "robots", "OAI-SearchBot", "third-party")))

    for res in smoke_res:
        for name, ok, detail in smoke_page_checks(res):
            add(name, ok, detail)
    add("smoke_template_include_routes_search", extras.get("template_include") == "search.php", str(extras.get("template_include")))
    return C


# ------------------------------------------------------------------------ manifest, zip --
def locale_pack_report() -> tuple[list[dict], list[str], int]:
    """Validate every registry-backed gettext pack before it can enter the manifest."""
    registry = json.loads(read(THEME / "docs/locale-registry.json"))
    expected = [
        locale for locale, row in registry.items()
        if locale not in ("en_GB", "en_US") and row.get("launch_state") != "planned"
    ]
    language_dir = THEME / "languages"
    actual = {path.stem for path in language_dir.glob("*.po")}
    problems: list[str] = []
    extras = sorted(actual - set(expected))
    if extras:
        problems.append("unregistered PO packs: " + ",".join(extras))
    for suffix in ("mo", "l10n.php"):
        suffix_text = "." + suffix
        present = {
            path.name[:-len(suffix_text)]
            for path in language_dir.glob("*." + suffix)
        }
        orphaned = sorted(present - actual)
        missing_for_po = sorted(actual - present)
        if orphaned:
            problems.append(f"orphaned {suffix}: " + ",".join(orphaned))
        if missing_for_po:
            problems.append(f"PO packs missing {suffix}: " + ",".join(missing_for_po))
    packs: list[dict] = []
    for locale in expected:
        paths = {suffix: language_dir / f"{locale}.{suffix}" for suffix in ("po", "mo", "l10n.php")}
        missing = [suffix for suffix, path in paths.items() if not path.is_file()]
        if missing:
            problems.append(f"{locale}: missing {','.join(missing)}")
            continue
        try:
            po = polib.pofile(str(paths["po"]))
            mo = polib.mofile(str(paths["mo"]))
        except Exception as exc:
            problems.append(f"{locale}: parse failed: {type(exc).__name__}: {exc}")
            continue
        state = po.metadata.get("X-Review-State", "").strip()
        if not state:
            problems.append(f"{locale}: missing X-Review-State")
        if state == "reviewed_native" and locale != "en_GB":
            problems.append(f"{locale}: reviewed_native is forbidden without native sign-off")
        if locale == "nl_NL" and not state.startswith("in_review"):
            problems.append(f"nl_NL: review state must be in_review, got {state or '(empty)'}")
        if locale != "nl_NL" and not state.startswith("machine_draft"):
            problems.append(f"{locale}: expected machine_draft state, got {state or '(empty)'}")
        po_values = {
            (entry.msgctxt or "", entry.msgid): (
                tuple(entry.msgstr_plural.get(i, "") for i in sorted(entry.msgstr_plural))
                if entry.msgid_plural else (entry.msgstr,)
            )
            for entry in po
            if (entry.msgstr or any(entry.msgstr_plural.values()))
        }
        mo_values = {
            (entry.msgctxt or "", entry.msgid): (
                tuple(entry.msgstr_plural.get(i, "") for i in sorted(entry.msgstr_plural))
                if entry.msgid_plural else (entry.msgstr,)
            )
            for entry in mo
            if (entry.msgstr or any(entry.msgstr_plural.values()))
        }
        if po_values != mo_values:
            problems.append(f"{locale}: MO does not round-trip translated PO entries")
        if po.metadata.get("Language", "").strip() != locale:
            problems.append(f"{locale}: Language header mismatch")
        if po.metadata.get("Plural-Forms", "").strip() != registry[locale]["plural_forms"]:
            problems.append(f"{locale}: Plural-Forms header mismatch")
        translated_count = sum(entry.translated() for entry in po)
        if translated_count != len(po.translated_entries()):
            problems.append(f"{locale}: untranslated entry counted as translated")
        equal_sources: list[tuple[str, str]] = []
        for entry in po:
            sources = [entry.msgid] if not entry.msgid_plural else [
                entry.msgid if index == 0 else entry.msgid_plural
                for index in range(registry[locale]["nplurals"])
            ]
            targets = [entry.msgstr] if not entry.msgid_plural else [
                entry.msgstr_plural.get(index, "")
                for index in range(registry[locale]["nplurals"])
            ]
            for source, target in zip(sources, targets):
                nontrivial = len("".join(char for char in source if char.isalnum())) > 3
                if nontrivial and target.strip() and source.strip().casefold() == target.strip().casefold():
                    equal_sources.append((entry.msgctxt or "", entry.msgid))
        source_variant_ok = locale == "en_IE" and po.metadata.get("X-Source-Variant") == "en_GB"
        if equal_sources and not source_variant_ok:
            approval = po.metadata.get("X-Owner-Approval", "").strip()
            review_path = ROOT / "research" / "localisation" / "theme-strings" / f"{locale}.review.csv"
            if not approval or not review_path.is_file():
                problems.append(f"{locale}: {len(equal_sources)} non-trivial msgstr values equal msgid without owner approval and review evidence")
            else:
                with review_path.open(encoding="utf-8-sig", newline="") as handle:
                    approved_identical = {
                        (row["msgctxt"], row["msgid"])
                        for row in csv.DictReader(handle) if "english_leftover" in row["gate_failures"]
                    }
                unexpected = set(equal_sources) - approved_identical
                if unexpected:
                    problems.append(f"{locale}: {len(unexpected)} unchanged strings lack english_leftover review findings")
        if "return array(" not in read(paths["l10n.php"]):
            problems.append(f"{locale}: invalid l10n.php")
        packs.append({
            "locale": locale,
            "launch_state": registry[locale]["launch_state"],
            "review_state": state,
            "owner_approved_machine": bool(po.metadata.get("X-Owner-Approval")),
            "entries": len(po),
            "translated": len(po.translated_entries()),
            "blank": len(po.untranslated_entries()),
            "po_sha256": sha256(paths["po"].read_bytes()),
            "mo_sha256": sha256(paths["mo"].read_bytes()),
            "l10n_sha256": sha256(paths["l10n.php"].read_bytes()),
        })
    return packs, problems, len(expected)


def shipped_bytes(p: pathlib.Path) -> bytes:
    """The bytes a file ships with (text files LF-normalised) - what the zip stores and the manifest hashes."""
    data = p.read_bytes()
    if p.suffix in TEXT_EXT and p.suffix not in ("",):
        data = data.replace(b"\r\n", b"\n")
    return data


def write_manifest(rec: dict) -> dict:
    files = [p for p in theme_files() if rel(p) != "manifest.json"]
    n_php, n_ok = rec["lint_files"], rec["lint_files"] - len(rec["lint_bad"])
    # the SHIPPED manifest carries the release day, not the build minute: two builds of the same
    # source are byte-identical, so a QA receipt's container hash stays valid (Codex R4)
    man = {"theme": "theme2exsel", "version": rec["version"], "built_utc": rec["built_utc"][:10] + "T00:00:00+00:00", "php_version": rec["php_version"],
           "php_lint": f"{n_ok}/{n_php} .php files passed php -l (PHP {rec['php_version']})" if not rec["lint_bad"] else "FAILED",
           "php_lint_passed": n_ok, "php_lint_files": n_php,
           "dmcc_tests": f"{rec['dmcc_tests'].get('passed')}/{rec['dmcc_tests'].get('total')}",
           "language_packs": rec["language_packs"],
           "files": [{"path": rel(p), "bytes": len(shipped_bytes(p)), "sha256": sha256(shipped_bytes(p))} for p in files]}
    man["file_count"] = len(man["files"])
    man["total_bytes"] = sum(f["bytes"] for f in man["files"])
    write(THEME / "manifest.json", json.dumps(man, indent=1) + "\n")
    return man


def make_zip(version: str) -> pathlib.Path:
    DIST.mkdir(parents=True, exist_ok=True)
    out = DIST / f"theme2exsel-{version}.zip"
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in theme_files():
            info = zipfile.ZipInfo(f"theme2exsel/{rel(p)}", date_time=(2026, 9, 24, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, shipped_bytes(p))
    return out


def zip_manifest_problems(zpath: pathlib.Path, man: dict) -> list[str]:
    """Every member re-hashed against the manifest embedded in the zip: no duplicate, extra or
    missing name, every byte length and SHA-256 equal, and the embedded manifest equal to the
    one just written."""
    probs: list[str] = []
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        dups = sorted({n for n in names if names.count(n) > 1})
        if dups:
            probs.append(f"duplicate members: {dups[:5]}")
        if "theme2exsel/manifest.json" not in names:
            return probs + ["no embedded manifest.json"]
        emb = json.loads(z.read("theme2exsel/manifest.json").decode("utf-8"))
        if emb.get("files") != man.get("files"):
            probs.append("embedded manifest differs from the manifest written by this build")
        want = {"theme2exsel/" + f["path"]: f for f in emb.get("files", [])}
        if len(want) != len(emb.get("files", [])):
            probs.append("manifest lists a path twice")
        have = set(names) - {"theme2exsel/manifest.json"}
        extra, missing = sorted(have - set(want)), sorted(set(want) - have)
        if extra:
            probs.append(f"members not in the manifest: {extra[:5]}")
        if missing:
            probs.append(f"manifest paths missing from the zip: {missing[:5]}")
        for n in sorted(have & set(want)):
            data = z.read(n)
            if len(data) != want[n]["bytes"] or sha256(data) != want[n]["sha256"]:
                probs.append(f"{n}: {len(data)} B {sha256(data)[:12]} != manifest {want[n]['bytes']} B {want[n]['sha256'][:12]}")
    return probs


def zip_checks(zpath: pathlib.Path, man: dict) -> list[tuple[str, bool, str]]:
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        bad = z.testzip()
    probs = zip_manifest_problems(zpath, man)
    return [("zip_integrity", bad is None, str(bad)),
            ("zip_envato_layout", "theme2exsel/style.css" in names and all(n.startswith("theme2exsel/") for n in names), f"{len(names)} entries"),
            ("zip_matches_manifest", not probs and len(names) == man["file_count"] + 1,
             "; ".join(probs[:4]) or f"{man['file_count']} members re-hashed (size + SHA-256) against the embedded manifest; no duplicate, extra or missing name"),
            ("zip_no_dev_files", not [n for n in names if re.search(r"(__pycache__|\.git/|\.py$|stubs)", n)], "no build or test files"),
            ("zip_size_under_5mb", zpath.stat().st_size < ZIP_LIMIT, f"{zpath.stat().st_size:,} bytes")]


# ------------------------------------------------------------------------------ main --
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-zip", action="store_true")
    a = ap.parse_args()
    version = re.search(r"^\s*Version:\s*(\S+)", read(THEME / "style.css"), re.M).group(1)
    php = find_php()
    php_version = subprocess.run([php, "-r", "echo PHP_VERSION;"], capture_output=True, text=True).stdout.strip()
    rec: dict = {"version": version, "built_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "php_version": php_version}

    copy_fonts()
    compile_css(rec)
    minify_js()
    rec["_php"] = php
    php_files = [p for p in theme_files() if p.suffix == ".php"]
    rec["lint_bad"] = php_lint(php, php_files)
    rec["lint_files"] = len(php_files)
    BUILD.mkdir(parents=True, exist_ok=True)
    rec["dmcc_tests"] = run_dmcc_tests(php)
    scan = php_scan(php, php_files)
    rec["pot_entries"] = write_pot(scan, version)
    smoke_res, extras = smoke(php)
    rec["smoke"] = [{k: v for k, v in r.items() if k != "html"} for r in smoke_res]
    rec["_probes"] = run_probes(php)
    site = LocalSite(BUILD / "site")
    try:
        rec["screenshot"] = make_screenshot(next(r["html"] for r in smoke_res if r["label"] == "home"), site)
        rec["_probes"]["_js"] = {lb: helper_submit(site, f"js-{lb}.html", rec["_probes"][lb]["html"])
                                 for lb in ("no-recipient-home", "contact-route-home", "email-route-home")}
        rec["_probes"]["_js"]["copy-contact-route-pdp"] = copy_click(site, "js-copy.html", rec["_probes"]["contact-route-pdp"]["html"])
    finally:
        site.close()
    rec["language_packs"], pack_problems, expected_packs = locale_pack_report()
    man = write_manifest(rec)
    checks = self_test(rec, scan, rec["lint_bad"], smoke_res, extras)
    checks.append((
        "locale_packs_complete_and_round_trip",
        not pack_problems and len(rec["language_packs"]) == expected_packs,
        "; ".join(pack_problems[:8]) or f"{len(rec['language_packs'])}/{expected_packs} packs with PO/MO/l10n.php and review state",
    ))
    pr_all = rec.pop("_probes")
    rec["probe_js"] = pr_all.pop("_js", {})
    rec["probes"] = {k: {"rc": v["rc"], "bytes": len(v["html"]), "problems": v["problems"]} for k, v in pr_all.items()}
    rec.pop("_php", None)
    dtr = rec["dmcc_tests"]
    if dtr.get("passed") != dtr.get("total") or not dtr.get("total"):
        for f in dtr.get("failures", [])[:20]:
            print(f"DMCC CASE FAILED: {json.dumps(f, ensure_ascii=False)[:300]}", file=sys.stderr)
        a.no_zip = True                       # a gate regression fails the build: no package is made
    pre_failed = [c for c in checks if not c[1]]
    if rec["lint_bad"] or pre_failed:
        a.no_zip = True                       # T2X-014: any lint failure or failed pre-package check - no package
    if a.no_zip and (rec["lint_bad"] or pre_failed or dtr.get("passed") != dtr.get("total")):
        stale = DIST / f"theme2exsel-{version}.zip"
        if stale.exists():
            try:
                stale.unlink()                # never leave a distributable from a failing build
            except PermissionError:
                checks.append(("stale_archive_locked", False, f"Cannot remove failing build archive: {stale}"))
    zpath = None
    if not a.no_zip:
        zpath = make_zip(version)
        checks += zip_checks(zpath, man)
    failed = [c for c in checks if not c[1]]
    rec["checks"] = [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks]
    rec["passed"] = len(checks) - len(failed)
    rec["total"] = len(checks)
    rec["zip"] = str(zpath) if zpath else ""
    rec["zip_bytes"] = zpath.stat().st_size if zpath else 0
    rec["zip_sha256"] = sha256(zpath.read_bytes()) if zpath else ""
    rec["file_count"] = man["file_count"]
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / f"theme2exsel-{version}.receipt.json").write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8", newline="\n")
    for n, ok, d in failed:
        print(f"FAIL {n}: {d}", file=sys.stderr)
    print(f"THEME2EXSEL {version} | self-test {rec['passed']}/{rec['total']} | php {php_version} lint {len(php_files) - len(rec['lint_bad'])}/{len(php_files)} | "
          f"dmcc tests {dtr.get('passed')}/{dtr.get('total')} | "
          f"smoke {sum(1 for r in smoke_res if not r['problems'] and r['rc'] == 0)}/{len(smoke_res)} | "
          f"packs {len(rec['language_packs'])}/{expected_packs} | {man['file_count']} files | "
          f"zip {rec['zip_bytes']:,} B -> {rec['zip'] or '(skipped)'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
