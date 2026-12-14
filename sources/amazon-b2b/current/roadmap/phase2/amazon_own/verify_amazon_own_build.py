#!/usr/bin/env python3
"""verify_amazon_own_build.py -- structural self-check for the shop.exsel.ai
OWN self-contained Amazon-anatomy templates (task card amz-own-001).

No PHP runtime on this box, so this Lane-0 script statically checks what
`php -l` + a code review would: PHP structure (ABSPATH guard, brace/paren
balance), the required shell ingredients (wp_head/wp_body_open/wp_footer),
the DRY wrapper pattern (taxonomy-product_cat.php / archive-product.php both
require the one shared shell, never duplicate it), and -- the hard guardrail
carried over unchanged from every prior build on this project (see
reports/incidents/2026-07-13-electro-archive-500.md) -- that NONE of the
banned recursion-prone calls (get_header(/get_footer(/get_sidebar() or
locate_template('header'.../'footer'.../'sidebar'...)) appear anywhere.
Also checks the DMCC compliance backstops (no rating/sale-flash emitters, CSS
hides star-rating/.onsale/del) are present. Prints ONE receipt line.
"""
from __future__ import annotations

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))

PHP_FILES = [
    "single-product.php",
    "ff-amz-own-shop-shell.php",
    "taxonomy-product_cat.php",
    "archive-product.php",
    # v7 reconciliation (2026-07-25): the deploy manifest (deploy_amazon_own.py
    # FILES) ships these five as well -- the verifier now covers every shipped
    # file, closing the check-vs-deploy gap flagged in the WP-C engagement.
    "search.php",
    "ff-amz-woo-page-shell.php",
    "page-cart.php",
    "page-checkout.php",
    "page-my-account.php",
    # WP-N (2026-07-27): closes the governance gap where the child theme's
    # functions.php shipped only as live server state, plus the new single
    # :root token source it wires. Keeps this verifier in step with
    # deploy_amazon_own.py FILES -- the check-vs-deploy parity the v7
    # reconciliation established.
    "functions.php",
    "ff-amz-tokens.php",
    # pod-001 / Codex QA C1: shipped by deploy_amazon_own.py alongside
    # functions.php (which requires it, file_exists-guarded). Verifier parity
    # rule: every file the deployer ships from THIS directory is checked here.
    "ff-amz-pod.php",
    "ff-amz-prepaid.php",
    "ff-amz-checkout-policy.php",
    "ff-amz-verify.php",
    "ff-amz-country-policy.php",
    "ff-amz-payment-presentation.php",
    "ff-amz-region.php",
    "emails/admin-cancelled-order.php",
    "emails/admin-failed-order.php",
    "emails/admin-new-order.php",
    "emails/base-email-layout.php",
    "emails/customer-completed-order.php",
    "emails/customer-invoice.php",
    "emails/customer-new-account.php",
    "emails/customer-note.php",
    "emails/customer-on-hold-order.php",
    "emails/customer-processing-order.php",
    "emails/customer-refunded-order.php",
    "emails/customer-reset-password.php",
    "emails/email-tokens.php",
    "emails/ff-amz-emails.php",
    "emails/plain/admin-cancelled-order.php",
    "emails/plain/admin-failed-order.php",
    "emails/plain/admin-new-order.php",
    "emails/plain/customer-completed-order.php",
    "emails/plain/customer-invoice.php",
    "emails/plain/customer-new-account.php",
    "emails/plain/customer-note.php",
    "emails/plain/customer-on-hold-order.php",
    "emails/plain/customer-processing-order.php",
    "emails/plain/customer-refunded-order.php",
    "emails/plain/customer-reset-password.php",
    # WP-N Wave 5: per-template render-blocking asset dequeue.
    "ff-amz-assets.php",
    # Exact SKU/EAN/GTIN results-page bridge.
    "ff-amz-search.php",
    # Default-deny consent boundary.
    "ff-amz-privacy.php",
    # Exsel deterministic decision-assistance layer.
    "ff-exsel-assist.php",
    # fx-002 / I007: display-only ECB conversion. deploy_amazon_own.py ships it
    # and functions.php requires it; its content checks live in main().
    "ff-amz-fx.php",
]
SHELL_FILES = ["single-product.php", "ff-amz-own-shop-shell.php"]
WRAPPER_FILES = ["taxonomy-product_cat.php", "archive-product.php", "search.php"]
WOO_WRAPPER_FILES = ["page-cart.php", "page-checkout.php", "page-my-account.php"]
REQUIRED_FILES = PHP_FILES + ["DEPLOY.md"]

# Verbatim Amazon brand values. Presence in RENDERED css is the defect; a
# mention inside a /* */ comment documenting the removal is not, so comments
# are stripped before the source scan.
#
# WP-R Finding C: module scope, not function-local, because deploy_amazon_own.py's
# post-deploy probe() imports this exact tuple. Before WP-R that release gate
# hardcoded the OPPOSITE assertion (`"#131921" in home` -- it REQUIRED Amazon's
# brand hex on the homepage) and would have false-failed every deploy after the
# N-08 rebrand. One list, one source of truth, asserted in both directions.
AMAZON_HEX = ("#131921", "#232F3E", "#131A22", "#FEBD69", "#F3A847", "#FFD814",
              "#F7CA00", "#007185", "#C7511F", "#B12704", "#CC0C39", "#007600",
              "#E3E6E6", "#EAEDED", "#D5D9D9", "#E7E7E7", "#37475A", "#485769")

# The Fairfields chrome values that REPLACED them (ff-amz-tokens.php --hdr/--sub).
# A deploy that ships the rebrand must render these.
FAIRFIELDS_CHROME_HEX = ("#102A36", "#173F4D")

BANNED_CALL_PATTERNS = (
    (r"\bget_header\s*\(", "get_header("),
    (r"\bget_footer\s*\(", "get_footer("),
    (r"\bget_sidebar\s*\(", "get_sidebar("),
    (r"\blocate_template\s*\(\s*['\"](header|footer|sidebar)", "locate_template('header|footer|sidebar...')"),
)

BANNED_RATING_PATTERNS = (
    r"woocommerce_template_single_rating",
    r"woocommerce_template_loop_rating",
    r"\bwc_get_rating_html\s*\(",
    r"woocommerce_show_product_rating",
)


def read(name: str) -> str:
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return fh.read()


def php_segments(src: str) -> str:
    """Concatenate only the <?php ... ?> regions (excludes inline CSS/HTML/JS)."""
    out = []
    i = 0
    while True:
        a = src.find("<?php", i)
        if a == -1:
            break
        b = src.find("?>", a)
        if b == -1:
            out.append(src[a:])
            break
        out.append(src[a:b])
        i = b + 2
    return "\n".join(out)


def strip_php_literals(php: str) -> str:
    """Remove comments and quoted strings so brace/paren counting isn't fooled
    by braces/parens that appear inside strings (e.g. inline CSS/JS echoed as
    PHP string literals in this build)."""
    # A tiny lexer is safer than chained regexes here. URLs put ``//`` inside
    # strings, while comments contain apostrophes (for example ``esc_html()'d``);
    # either ordering of independent regex replacements corrupts one of those
    # cases and creates fabricated balance failures.
    out: list[str] = []
    state = "code"
    i = 0
    while i < len(php):
        ch = php[i]
        nxt = php[i + 1] if i + 1 < len(php) else ""
        if state == "code":
            if ch == "'":
                state = "single"
                out.append(" ")
            elif ch == '"':
                state = "double"
                out.append(" ")
            elif ch == "/" and nxt == "/":
                state = "line"
                out.extend((" ", " "))
                i += 1
            elif ch == "/" and nxt == "*":
                state = "block"
                out.extend((" ", " "))
                i += 1
            elif ch == "#":
                state = "line"
                out.append(" ")
            else:
                out.append(ch)
        elif state in {"single", "double"}:
            quote = "'" if state == "single" else '"'
            if ch == "\\" and nxt:
                out.extend((" ", " "))
                i += 1
            elif ch == quote:
                state = "code"
                out.append(" ")
            else:
                out.append("\n" if ch == "\n" else " ")
        elif state == "line":
            if ch == "\n":
                state = "code"
                out.append("\n")
            else:
                out.append(" ")
        else:  # block comment
            if ch == "*" and nxt == "/":
                state = "code"
                out.extend((" ", " "))
                i += 1
            else:
                out.append("\n" if ch == "\n" else " ")
        i += 1
    return "".join(out)


def check_balance(name: str, php: str, errors: list) -> None:
    clean = strip_php_literals(php)
    for op, cl, label in (("{", "}", "brace"), ("(", ")", "paren")):
        if clean.count(op) != clean.count(cl):
            errors.append(f"{name}: unbalanced {label} ({clean.count(op)} {op} / {clean.count(cl)} {cl})")


def check_banned_calls(name: str, src: str, errors: list) -> None:
    clean = strip_php_literals(php_segments(src))
    for pat, label in BANNED_CALL_PATTERNS:
        if re.search(pat, clean):
            errors.append(f"{name}: BANNED PATTERN found: {label}")


def php_code_offsets(php: str, clean: str, pattern: str) -> list[int]:
    """Offsets in `php` where `pattern` matches starting in executable PHP.

    strip_php_literals() blanks comments and string literals one character for
    one character, so an offset into `php` addresses the same character in
    `clean`. A match that starts on a blanked character began inside a comment
    or string, so a function or hook named only in prose certifies nothing.
    """
    return [m.start() for m in re.finditer(pattern, php) if not clean[m.start()].isspace()]


def php_block_bounds(clean: str, start: int) -> tuple[int, int] | None:
    """(open, close) offsets of the first '{' at or after `start` in `clean`
    and its matching '}'.

    `clean` is strip_php_literals() output, so braces inside strings and
    comments are already blanked and cannot shift the match. Returns None when
    there is no opening brace or it never closes, so callers fail closed.
    """
    open_at = clean.find("{", start)
    if open_at == -1:
        return None
    depth = 0
    for i in range(open_at, len(clean)):
        if clean[i] == "{":
            depth += 1
        elif clean[i] == "}":
            depth -= 1
            if depth == 0:
                return open_at, i
    return None


def main() -> int:
    errors: list[str] = []
    for f in REQUIRED_FILES:
        if not os.path.exists(os.path.join(HERE, f)):
            errors.append(f"MISSING FILE: {f}")
    if errors:
        print("amazon_own build OK=False | " + " ; ".join(errors))
        return 1

    srcs = {}
    for f in PHP_FILES:
        src = read(f)
        srcs[f] = src
        if not src.lstrip().startswith("<?php"):
            errors.append(f"{f}: does not open with <?php")
        if "ABSPATH" not in src:
            errors.append(f"{f}: no ABSPATH guard")
        check_balance(f, php_segments(src), errors)
        check_banned_calls(f, src, errors)

    # ---- shell files: full self-contained document (the safe pattern proven
    #      live at roadmap/phase2/homepage_build/amazon-home.php).
    need_shell = {
        "doctype": "<!doctype html>",
        "language_attributes call": "language_attributes()",
        "wp_head call": "wp_head()",
        "wp_body_open call (fires the site-wide chrome header)": "wp_body_open()",
        "wp_footer call (fires the site-wide chrome footer)": "wp_footer()",
        "closing html tag": "</html>",
        "no star-rating anywhere (CSS backstop)": ".star-rating{display:none",
        "no onsale badge anywhere (CSS backstop)": ".onsale{display:none",
        "no was-price anywhere (CSS backstop)": "del{display:none",
    }
    for f in SHELL_FILES:
        for label, needle in need_shell.items():
            if needle not in srcs[f]:
                errors.append(f"{f} missing: {label}")
        for pat in BANNED_RATING_PATTERNS:
            if re.search(pat, srcs[f]):
                errors.append(f"{f}: BANNED rating emitter found: {pat}")

    # Owned surfaces share one keyboard destination for the chrome skip link.
    # The homepage lives outside this directory but is deployed by the same
    # storefront manifest, so verify it explicitly as part of this contract.
    for f in ("single-product.php", "ff-amz-own-shop-shell.php", "ff-amz-woo-page-shell.php"):
        if srcs[f].count('id="main-content"') != 1 or 'tabindex="-1"' not in srcs[f]:
            errors.append(f"{f}: missing keyboard skip-link destination")
    home_path = os.path.join(HERE, "../homepage_build/amazon-home.php")
    with open(home_path, encoding="utf-8") as fh:
        home_src = fh.read()
    if home_src.count('id="main-content"') != 1 or 'tabindex="-1"' not in home_src:
        errors.append("amazon-home.php: missing keyboard skip-link destination")
    legacy_active = (
        r'(?:href|action)=["\']https://(?:www\.)?fairfields\.shop',
        r'>\s*fairfields\.shop\s*<',
        r'(?:Search|Shop) fairfields\.shop',
    )
    for pattern in legacy_active:
        if re.search(pattern, home_src, flags=re.I):
            errors.append(f"amazon-home.php: active legacy storefront reference: {pattern}")
    homepage_responsive = {
        "mobile wrapping header": ".hdr__row{width:100%;min-width:0;flex-wrap:wrap",
        "mobile full-width search": ".search{order:5;flex:1 1 100%;min-width:0",
        "bounded mobile subnav": ".subnav__row{width:100%;min-width:0;overflow:hidden}",
    }
    for label, needle in homepage_responsive.items():
        if needle not in home_src:
            errors.append(f"amazon-home.php missing: {label}")
    preview_path = os.path.join(HERE, "../homepage_build/homepage.html")
    with open(preview_path, encoding="utf-8") as fh:
        preview_src = fh.read()
    for label, needle in {
        "mobile account hook": 'class="hbox hdr__account"',
        "mobile orders hook": 'class="hbox hdr__orders"',
    }.items():
        if needle not in preview_src:
            errors.append(f"homepage.html missing: {label}")

    # ---- wrapper files: thin, DRY -- require the shared shell, never
    #      duplicate its doctype/head/body markup.
    for f in WRAPPER_FILES:
        if "ff-amz-own-shop-shell.php" not in srcs[f]:
            errors.append(f"{f}: does not require the shared ff-amz-own-shop-shell.php (DRY violation)")
        if "<!doctype html>" in srcs[f]:
            errors.append(f"{f}: duplicates the shell's doctype instead of requiring the shared shell (DRY violation)")
        # Measure executable PHP only: long rationale comments are harmless,
        # while duplicated wrapper logic still trips the semantic-byte ceiling.
        semantic_size = len(re.sub(r"\s+", "", strip_php_literals(php_segments(srcs[f]))))
        if semantic_size > 800:
            errors.append(f"{f}: unexpectedly large for a thin wrapper ({semantic_size} semantic bytes) -- check for duplicated shell logic")

    # ---- wpn-004: single :root token source ------------------------------
    # Previously only 5 token values were asserted, scattered across 3 consumer
    # files. Consolidation moves the definitions here, so this block asserts the
    # WHOLE token set in one place -- a stronger gate than the one it replaces,
    # not a relaxed one. If a token is dropped or renamed, every surface that
    # references it breaks silently; this catches that at build time.
    tokens = srcs["ff-amz-tokens.php"]
    need_tokens = {
        # ffo-* namespace (Woo surfaces)
        "--ffo-ink": "--ffo-ink:#0F172A", "--ffo-link": "--ffo-link:#087A78",
        "--ffo-linkH": "--ffo-linkH:#075E5D", "--ffo-line": "--ffo-line:#D7E0E4",
        "--ffo-div": "--ffo-div:#E8EEF1", "--ffo-cta": "--ffo-cta:#F4B942",
        "--ffo-ctaB": "--ffo-ctaB:#D99A20", "--ffo-green": "--ffo-green:#087947",
        "--ffo-red": "--ffo-red:#A3230B", "--ffo-muted": "--ffo-muted:#53616A",
        "--ffo-bg": "--ffo-bg:#ffffff", "--ffo-ground": "--ffo-ground:#F3F6F7",
        "--ffo-font": "--ffo-font:", "--ffo-font-display": "--ffo-font-display:",
        # bare namespace (homepage + chrome)
        "--ink": "--ink:#0F172A", "--link": "--link:#087A78",
        "--linkH": "--linkH:#075E5D", "--bg": "--bg:#ffffff",
        "--ground": "--ground:#F3F6F7", "--hdr": "--hdr:#102A36",
        "--sub": "--sub:#173F4D", "--foot2": "--foot2:#0B2029",
        "--amber": "--amber:#F4B942", "--amberD": "--amberD:#D99A20",
        "--line": "--line:#D7E0E4", "--muted": "--muted:#53616A",
        "--price": "--price:#0F1111", "--red": "--red:#A3230B",
        "--dealred": "--dealred:#B80B33", "--green": "--green:#087947",
        "--card": "--card:#FFFFFF", "--font": "--font:", "--font-display": "--font-display:",
        # wiring
        "--ff-c-home": "--ff-c-home:1568px", "--ff-c-shop": "--ff-c-shop:1500px",
        "--ff-c-pdp": "--ff-c-pdp:1496px", "--ff-c-foot": "--ff-c-foot:1000px",
        "--ff-chrome-pad": "--ff-chrome-pad:24px",
        "--ff-focus-in": "--ff-focus-in:#102A36", "--ff-focus-out": "--ff-focus-out:#F4B942",
        "focus-visible rule": ":focus-visible{",
        "focus css registered late": "add_action( 'wp_head', 'ff_amz_focus_css', 99999 )",
        "single :root block": ":root{",
        "idempotence guard": "static $done",
        "wp_head registration at 9994": "add_action( 'wp_head', 'ff_amz_tokens_css', 9994 )",
    }
    for label, needle in need_tokens.items():
        if needle not in tokens:
            errors.append(f"ff-amz-tokens.php missing token/wiring: {label}")

    # The token source is worthless if nothing loads it.
    fns = srcs["functions.php"]
    if "ff-amz-tokens.php" not in fns:
        errors.append("functions.php missing: require of ff-amz-tokens.php")
    if "ff_amz_tokens_css" not in fns:
        errors.append("functions.php missing: ff_amz_tokens_css function_exists guard")

    # ---- wpn-006: wired includes live OUTSIDE this directory --------------
    # functions.php requires seven files that sit in five other roadmap dirs.
    # PHP_FILES above is directory-local by construction (read() joins HERE), so
    # they are checked here by explicit relative path instead of being bolted
    # into that list. Every one of them must (a) exist, (b) be named by
    # functions.php, and (c) carry no verbatim Amazon brand colour -- the N-08
    # rule that ff-chrome-functions.php silently violated until it was measured.
    wired = {
        "ff-chrome-functions.php": "../chrome_build/ff-chrome-functions.php",
        "ff-ui-functions.php": "../ui_fix/ff-ui-functions.php",
        "ff-pdp-functions.php": "../pdp_build/ff-pdp-functions.php",
        "ff-amazon-pdp-functions.php": "../amazon_pdp/ff-amazon-pdp-functions.php",
        "ff-amz-pdp-exact.php": "../amazon_exact/ff-amz-pdp-exact.php",
        "ff-amz-category.php": "../amazon_exact/ff-amz-category.php",
        "ff-amz-chrome.php": "../amazon_exact/ff-amz-chrome.php",
    }

    chrome_path = os.path.join(HERE, wired["ff-amz-chrome.php"])
    with open(chrome_path, encoding="utf-8") as fh:
        chrome_src = fh.read()
    chrome_requirements = {
        "skip link": 'class="ff-amz-skip" href="#main-content"',
        "visible skip focus": ".ff-amz-skip:focus{transform:translateY(0)",
        "search group focus": ".ff-amz-search:focus-within{",
    }
    for label, needle in chrome_requirements.items():
        if needle not in chrome_src:
            errors.append(f"ff-amz-chrome.php missing: {label}")
    # I007 (G07b-iii): the wordmark and search label follow the SERVING host.
    # ff_amz_render_header() derives $host from home_url() and escapes it at
    # each use, so this oracle checks that mechanism; it neither hard-codes nor
    # certifies a live domain. Matches must start in executable PHP and lie
    # strictly inside the header function's matched body braces, so neither
    # the footer's similar esc_html( $host ) nor an echo placed just after the
    # header body can stand in for the header wordmark.
    chrome_php = php_segments(chrome_src)
    chrome_clean = strip_php_literals(chrome_php)
    chrome_defs = [(m.start(), m.group(1))
                   for m in re.finditer(r"\bfunction\s+(\w+)\s*\(", chrome_clean)]
    header_defs = [p for p, fn in chrome_defs if fn == "ff_amz_render_header"]
    header_body = (php_block_bounds(chrome_clean, header_defs[0])
                   if len(header_defs) == 1 else None)
    if header_body is None:
        errors.append("ff-amz-chrome.php missing: ff_amz_render_header() body (one definition, matched braces)")
    else:
        lo, hi = header_body

        def in_header(pattern: str) -> list[int]:
            return [p for p in php_code_offsets(chrome_php, chrome_clean, pattern) if lo < p < hi]

        host_at = in_header(r"\$host\s*=\s*\(string\)\s*wp_parse_url\(\s*home_url\(\s*'/'\s*\)"
                            r"\s*,\s*PHP_URL_HOST\s*\)\s*;")
        if not host_at:
            errors.append("ff-amz-chrome.php missing: header serving-host derivation ($host from home_url host)")
        header_host_uses = {
            "header escaped serving-host wordmark":
                """echo '<a class="ff-amz-belt__logo" href="' . $home . '" aria-label="' . esc_attr( $host . ' home' ) . '">' . esc_html( $host ) . '</a>';""",
            "header escaped serving-host search label":
                """. '" aria-label="' . esc_attr( 'Search ' . $host ) . '">'""",
        }
        for label, needle in header_host_uses.items():
            at = in_header(re.escape(needle))
            if not at or (host_at and max(at) < host_at[0]):
                errors.append(f"ff-amz-chrome.php missing: {label}")
    # The four enqueued stylesheets. Not "wired" by functions.php (they are
    # wp_enqueue_style'd), but they are shipped by the same manifest and they
    # were where the N-08 rebrand leaked: a THIRD token namespace (--ff-*) plus
    # verbatim Amazon hex, invisible to any PHP-only scan.
    enqueued_css = {
        "ff-chrome.css": "../chrome_build/ff-chrome.css",
        "ff-ui.css": "../ui_fix/ff-ui.css",
        "ff-category.css": "../pdp_build/ff-category.css",
        "ff-amazon-pdp.css": "../amazon_pdp/ff-amazon-pdp.css",
    }
    def strip_comments(s: str) -> str:
        s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S)
        return re.sub(r"(?m)//[^\n]*", " ", s)

    scan_targets = dict(wired)
    scan_targets.update(enqueued_css)
    scan_targets.update({f: f for f in ("ff-amz-tokens.php", "single-product.php",
                                        "ff-amz-own-shop-shell.php", "ff-amz-woo-page-shell.php")})
    for name, rel in scan_targets.items():
        path = os.path.join(HERE, rel)
        if not os.path.exists(path):
            errors.append(f"wired include MISSING: {name} ({rel})")
            continue
        if name in wired and name not in fns:
            errors.append(f"functions.php does not wire {name}")
        with open(path, encoding="utf-8") as fh:
            body = strip_comments(fh.read())
        found = sorted({h for h in AMAZON_HEX if h.lower() in body.lower()})
        if found:
            errors.append(f"{name}: verbatim Amazon brand colour(s) {','.join(found)} "
                          f"-- charter section 4 forbids copying Amazon values verbatim (N-08)")

    # Consumers must NOT re-declare :root -- that would resurrect the very
    # duplication this consolidation removed.
    for f in ("single-product.php", "ff-amz-own-shop-shell.php", "ff-amz-woo-page-shell.php"):
        if ":root{" in srcs[f]:
            errors.append(f"{f}: re-declares :root -- tokens must come only from ff-amz-tokens.php")

    # ---- single-product.php: PDP-specific ingredients.
    pdp = srcs["single-product.php"]
    need_pdp = {
        # wpn-008 (N-03): the hardcoded 1485px container was replaced by a
        # measured, tokenised width (PDP target 1496 CSS px = 1330 image px x the
        # 1.125 per-capture scale). Assert the TOKEN REFERENCE here and the token
        # VALUE in the need_tokens block -- the container is still gated, just
        # gated in the place that now owns it.
        "container references pdp token": "var(--ff-c-pdp",
        "grid columns 652 / minmax(0,1fr) / 244": "652px minmax(0,1fr) 244px",
        "gap 42px": "gap:42px",
        "buybox border #D3D8D8 radius 8": "border:1px solid var(--ffo-line);border-radius:8px",
        "buybox sticky top 76": "position:sticky;top:76px",
        # wpn-004: these were token DEFINITIONS and now live in the single
        # source (ff-amz-tokens.php); they are asserted there, plus the
        # REFERENCE checks below prove this file still consumes them.
        "ATC pill references token": "var(--ffo-cta)",
        "ATC border references token": "var(--ffo-ctaB)",
        "in-stock green references token": "var(--ffo-green)",
        "title 24/32/400": "24px/32px",
        "bullets reused (ff_pdp_bullets)": "ff_pdp_bullets()",
        "full spec table reused (ff_pdp_specs)": "ff_pdp_specs()",
        "MOQ/trade line reused (ff_pdp_moq_buybox)": "ff_pdp_moq_buybox()",
        "related rail (ffo_related_rail)": "ffo_related_rail(",
        "notices at top (woocommerce_output_all_notices)": "woocommerce_output_all_notices()",
        "breadcrumb (woocommerce_breadcrumb)": "woocommerce_breadcrumb(",
        "native gallery (woocommerce_show_product_images)": "woocommerce_show_product_images()",
        "remote gallery fallback (ff_gallery_urls)": "ff_gallery_urls(",
        "native add-to-cart (woocommerce_template_single_add_to_cart)": "woocommerce_template_single_add_to_cart()",
        "native price html (get_price_html)": "get_price_html()",
        "40x40 thumb strip": "width:40px!important;height:40px!important",
        "40x40 remote thumb strip": "width:40px;height:40px",
        "first-party review aggregate minimum": "ffo_review_aggregate_minimum",
        "review aggregate threshold enforced": "$count >= $aggregate_min",
    }
    for label, needle in need_pdp.items():
        if needle not in pdp:
            errors.append(f"single-product.php missing: {label}")

    # ---- exact identifier search: bounded main-query bridge only.
    search_bridge = srcs["ff-amz-search.php"]
    need_search_bridge = {
        "main query guard": "is_main_query()",
        "product search guard": "'product' !== $post_type",
        "narrow ASIN shape": "/^B[A-Z0-9]{9}$/i",
        "narrow GTIN shape": "/^[0-9]{8,14}$/",
        "indexed Woo SKU lookup": "wc_get_product_id_by_sku",
        "indexed Woo global identifier lookup": "wc_get_product_id_by_global_unique_id",
        "indexed AWS lookup": "WHERE term = %s",
        "bounded indexed lookup": "LIMIT 1",
        "variation normalized to parent": "wp_get_post_parent_id",
        "published query remains authoritative": "$query->set( 'post__in', $ids )",
        "native recovery preserved": "Preserve native/AWS zero-result recovery",
    }
    for label, needle in need_search_bridge.items():
        if needle not in search_bridge:
            errors.append(f"ff-amz-search.php missing: {label}")
    if "new WP_Query(" in search_bridge or "get_posts(" in search_bridge:
        errors.append("ff-amz-search.php: recursive secondary product query is forbidden")
    if "$wpdb->postmeta" in search_bridge:
        errors.append("ff-amz-search.php: public identifier search must not scan wp_postmeta")

    # ---- deployment authority: founder-authorized live mutation is enabled,
    # while explicit target, guarded primitives, backups, and probes remain.
    deploy_path = os.path.join(HERE, "deploy_amazon_own.py")
    deploy_src = open(deploy_path, encoding="utf-8").read()
    need_deploy_safety = {
        "explicit target required": 'add_argument("--target", required=True',
        "staging cannot alias live": "this legacy transport has no staging-scoped remote root/probe",
        "live mutation enabled": "STATUS: LIVE MUTATION ENABLED",
        "founder-authorized gate": "Founder-authorized live mutation gate",
        "mutation dependencies lazy-loaded": "def load_transport()",
        "direct-call mutation guard exists": "def require_live_mutation_authority()",
        "remote command primitive guarded": "def sh(cmd: str, timeout: int = 120) -> str:\n    \"\"\"Run one command on a fresh connection, retrying on dropped channels.\"\"\"\n    require_live_mutation_authority()",
        "upload primitive guarded": "def upload_files() -> None:\n    require_live_mutation_authority()",
        "deploy primitive guarded": "def deploy() -> str:\n    require_live_mutation_authority()",
    }
    for label, needle in need_deploy_safety.items():
        if needle not in deploy_src:
            errors.append(f"deploy_amazon_own.py missing: {label}")

    # ---- privacy: fail closed while preserving essential commerce.
    #
    # WP-R Finding F. This block used to assert the ingredients of
    # ff_amz_has_consent(), a fail-closed cookie parser with ZERO callers. A
    # verifier that certifies unreachable code certifies nothing, so the
    # assertions now describe the guarantee that actually ships: BOTH legacy
    # emitters are removed on EVERY request, with no server-side consent branch
    # (which would make a shared-cache document vary on a value outside the
    # cache key).
    privacy = srcs["ff-amz-privacy.php"]
    need_privacy = {
        "marketing callback removed": "remove_action( 'wp_head', 'fca_pc_maybe_add_pixel', 1 )",
        "recent-viewed callback removed": "remove_action( 'template_redirect', 'electro_wc_track_product_view', 10 )",
        "late enforcement hook": "add_action( 'wp_loaded', 'ff_amz_enforce_default_deny_consent', 999 )",
    }
    for label, needle in need_privacy.items():
        if needle not in privacy:
            errors.append(f"ff-amz-privacy.php missing: {label}")
    # No server-side consent branch may return: enforcement must be unconditional.
    # Scanned with comments STRIPPED, on the same rule the Amazon-hex scan uses:
    # a comment documenting why the parser was removed is not a reintroduction of
    # the parser. Only executable code counts.
    privacy_code = strip_comments(privacy)
    for banned, why in (
        ("ff_amz_has_consent", "dead consent parser reintroduced (WP-R Finding F): "
                               "no correct server-side caller exists behind a shared page cache"),
        ("$_COOKIE['ffo_consent']", "server-side read of the consent cookie makes cached "
                                    "HTML vary on a value absent from the cache key"),
    ):
        if banned in privacy_code:
            errors.append(f"ff-amz-privacy.php: BANNED {banned} -- {why}")

    # ---- Exsel decision assistance: the initial release is deliberately
    # deterministic and catalogue-only. These checks prevent a later edit from
    # quietly turning the theme layer into a network AI client or tracker.
    assist = srcs["ff-exsel-assist.php"]
    need_assist = {
        "authoritative product object gate": "is_a( $product, 'WC_Product' )",
        "reason-code filter seam": "ff_exsel_product_reason_codes",
        "escaped reason code": "esc_attr( $code )",
        "escaped reason label": "esc_html( $label )",
        "accessible labelled section": "aria-labelledby=\"ff-exsel-reasons-title\"",
        "purchasability and stock gate": "$product->is_in_stock() && $product->is_purchasable()",
        "neutral provenance label": "Based on available catalogue fields",
        "PDP hook": "add_action( 'woocommerce_single_product_summary', 'ff_exsel_render_product_reasons', 11 )",
        "browse route gate": "ff_exsel_is_browse_route",
        "sanitized orderby": "sanitize_key( wp_unslash( $_GET['orderby'] ) )",
        "escaped intent URL": "esc_url( $url )",
        "escaped intent label": "esc_html( $label )",
        "browse intent hook": "add_action( 'woocommerce_before_shop_loop', 'ff_exsel_render_browse_intents', 7 )",
        "intent active state": "aria-current=\"page\"",
    }
    for label, needle in need_assist.items():
        if needle not in assist:
            errors.append(f"ff-exsel-assist.php missing: {label}")
    for banned in ("wp_remote_", "$_COOKIE", "setcookie(", "localStorage", "sessionStorage"):
        if banned in assist:
            errors.append(f"ff-exsel-assist.php: BANNED privacy/network primitive found: {banned}")

    # ---- fx-002 / I007 (G07a): ff-amz-fx.php, the display-only ECB conversion
    # layer. The deployer ships it and functions.php requires it, so the parity
    # rule puts it in PHP_FILES -- but the structural checks there would pass a
    # balanced ABSPATH-only placeholder. These checks prove the shipped file
    # still DEFINES the converter and carries its catalog-only / fail-closed
    # gates, and that every executable hook registration lies inside the
    # matched braces of the single region + conversion gate. They assert source
    # ingredients only; they do not execute PHP or prove runtime behaviour.
    # Every match must start in executable PHP, so names mentioned only in
    # comments certify nothing.
    fx_php = php_segments(srcs["ff-amz-fx.php"])
    fx_clean = strip_php_literals(fx_php)
    for fn in ("ff_fx_refresh", "ff_fx_rates", "ff_fx_rate", "ff_fx_display_state",
               "ff_fx_catalog_context", "ff_fx_format", "ff_fx_filter_wc_price",
               "ff_fx_charge_note", "ff_fx_homepage_js", "ff_fx_cron_schedule"):
        if not re.search(r"\bfunction\s+" + fn + r"\s*\(", fx_clean):
            errors.append(f"ff-amz-fx.php missing: function definition {fn}()")
    need_fx = {
        "fail-closed 72h staleness window": "define( 'FF_FX_STALE_HOURS', 72 )",
        "stale rate fails closed": "if ( ( time() - (int) $opt['fetched_at'] ) > FF_FX_STALE_HOURS * 3600 ) { return null; }",
        "rate sanity gate": "if ( $rates['EUR'] < 0.8 || $rates['EUR'] > 1.8 ) { return false; }",
        "conversion flag gate": "if ( ! function_exists( 'ff_region_current' ) || ! ff_region_conversion_enabled() ) { return $state; }",
        "GBP baseline and unsupported currency not converted": "if ( 'GBP' === $cur || ! ff_region_currency_display_supported( $cur ) ) { return $state; }",
        "missing rate fails closed": "if ( null === $rate ) { return $state; }",
        "admin/ajax/cron excluded": "if ( is_admin() || wp_doing_ajax() || wp_doing_cron() ) { return false; }",
        "REST excluded": "if ( defined( 'REST_REQUEST' ) && REST_REQUEST ) { return false; }",
        "email surfaces excluded": "if ( did_action( 'woocommerce_email_header' ) ) { return false; }",
        "unknown context fails closed": "if ( ! function_exists( 'is_cart' ) ) { return false; }",
        "cart/checkout/account never converted": "if ( is_cart() || is_checkout() || is_account_page() ) { return false; }",
        "catalog-only context allowlist": "return is_front_page() || is_shop() || is_product_taxonomy() || is_product() || is_search();",
        "price filter gated on catalog context": "if ( null === $state || ! ff_fx_catalog_context() ) { return $return; }",
        "non-numeric amount passes through": "if ( ! is_numeric( $unformatted ) ) { return $return; }",
        "approximation marker": "return '&asymp;&nbsp;' . $state['symbol']",
        "homepage observer front-page only": "if ( null === $state || ! is_front_page() ) { return; }",
    }
    for label, needle in need_fx.items():
        if not php_code_offsets(fx_php, fx_clean, re.escape(needle)):
            errors.append(f"ff-amz-fx.php missing: {label}")
    fx_gate = php_code_offsets(fx_php, fx_clean, re.escape(
        "if ( function_exists( 'ff_region_enabled' ) && ff_region_enabled()"
        " && ff_region_conversion_enabled() ) {"))
    fx_gate_body = php_block_bounds(fx_clean, fx_gate[0]) if len(fx_gate) == 1 else None
    if fx_gate_body is None:
        errors.append("ff-amz-fx.php missing: region + conversion wiring gate")
    need_fx_hooks = {
        "wc_price conversion filter": "add_filter( 'wc_price', 'ff_fx_filter_wc_price', 50, 4 )",
        "charge note in footer": "add_action( 'wp_footer', 'ff_fx_charge_note', 19 )",
        "homepage observer in footer": "add_action( 'wp_footer', 'ff_fx_homepage_js', 21 )",
        "cron schedule on init": "add_action( 'init', 'ff_fx_cron_schedule', 30 )",
        "daily refresh event": "add_action( 'ff_fx_refresh_daily', 'ff_fx_refresh' )",
    }
    for label, needle in need_fx_hooks.items():
        at = php_code_offsets(fx_php, fx_clean, re.escape(needle))
        if (fx_gate_body is None or not at
                or not all(fx_gate_body[0] < p < fx_gate_body[1] for p in at)):
            errors.append(f"ff-amz-fx.php missing: wired hook {label}")
    fns_php = php_segments(fns)
    if not php_code_offsets(fns_php, strip_php_literals(fns_php),
                            re.escape("require get_stylesheet_directory() . '/ff-amz-fx.php'")):
        errors.append("functions.php missing: require of ff-amz-fx.php")

    # ---- privacy: the enqueued-handle half of the same boundary (WP-R Finding A).
    # remove_action() cannot reach a script handle. ff-amz-assets.php must
    # deregister the pixel bundles, and must do so on all three windows: the
    # normal enqueue path, immediately after the plugin's wp_head@1 callback,
    # and as a footer backstop after handles have reached the print queue.
    assets = srcs["ff-amz-assets.php"]
    need_marketing_dequeue = {
        "pixel client handle listed": "'fca_pc_client_js'",
        "pixel video handle listed": "'fca_pc_video_js'",
        "handles deregistered (drops localized fcaPcOptions payload)":
            "wp_deregister_script( $handle )",
        "hook: normal enqueue path":
            "add_action( 'wp_enqueue_scripts', 'ff_amz_dequeue_marketing_assets', 9999 )",
        "hook: after fca_pc_maybe_add_pixel (wp_head@1)":
            "add_action( 'wp_head', 'ff_amz_dequeue_marketing_assets', 2 )",
        "hook: footer print backstop":
            "add_action( 'wp_print_footer_scripts', 'ff_amz_dequeue_marketing_assets', 1 )",
    }
    for label, needle in need_marketing_dequeue.items():
        if needle not in assets:
            errors.append(f"ff-amz-assets.php missing: {label}")

    # ---- shared shop shell: category-specific ingredients.
    cat = srcs["ff-amz-own-shop-shell.php"]
    need_cat = {
        "sidebar 286px": "286px",
        # wpn-008 (N-03): shop container is now the measured 1500 CSS px
        # (reference edges 312..1811 at a 1912 viewport), carried by a token.
        "container references shop token": "var(--ff-c-shop",
        "results CARD GRID (amazon.com model, auto-fill)": "repeat(auto-fill,minmax(240px,1fr))",
        "grid card unit (ffo_result_card)": "function ffo_result_card(",
        "card full-width add-to-cart pinned bottom": ".ffo-card__cta",
        "card hairline border #E5E8E8": "var(--ffo-div)",
        "info strip 42px": "height:42px",
        "own department tree (no widgets)": "function ffo_department_tree(",
        "contextual department drill trail": "ffo-deptree--drill",
        "promo collections excluded (ff_is_collection meta)": "ff_is_collection",
        "sidebar orchestrator (ffo_sidebar)": "function ffo_sidebar(",
        "brands scoped to current view (ffo_brands_in_scope)": "function ffo_brands_in_scope(",
        "brand checkbox facet toggles": "ffo-check",
        "brand filter GET param (filter_brand)": "filter_brand",
        "native price filter form (min_price)": "name=\"min_price\"",
        "native price filter form (max_price)": "name=\"max_price\"",
        "clear-filters reset (ffo_clear_filters)": "function ffo_clear_filters(",
        "brand facets gated on taxonomy_exists": "taxonomy_exists( $tax )",
        "result count reused (woocommerce_result_count)": "woocommerce_result_count()",
        "sort dropdown reused (woocommerce_catalog_ordering)": "woocommerce_catalog_ordering()",
        "pagination reused (woocommerce_pagination)": "woocommerce_pagination()",
        "Exsel browse intents rendered in custom shell": "ff_exsel_render_browse_intents()",
        "wc_setup_loop for loop props": "wc_setup_loop()",
        "thumbnail via woocommerce_get_product_thumbnail": "woocommerce_get_product_thumbnail(",
        "native AJAX add-to-cart (woocommerce_template_loop_add_to_cart)": "woocommerce_template_loop_add_to_cart()",
        "MOQ unit line reused (ff_loop_unit_line)": "ff_loop_unit_line()",
        "main query only (have_posts/the_post, no new WP_Query)": "have_posts()",
        "search breadcrumb matches structured data wording": "You searched for %s",
        "no secondary WP_Query": True,  # checked specially below
    }
    if "new WP_Query(" in cat:
        errors.append("ff-amz-own-shop-shell.php: uses a secondary WP_Query -- must run on the untouched main query only")
    for label, needle in need_cat.items():
        if needle is True:
            continue
        if needle not in cat:
            errors.append(f"ff-amz-own-shop-shell.php missing: {label}")

    # ---- ff-amz-woo-page-shell.php: the shared cart/checkout/account shell.
    #      Same self-contained document contract as the shop shell; its DMCC
    #      backstop is one combined selector, so it gets tailored needles.
    woo = srcs["ff-amz-woo-page-shell.php"]
    need_woo = {
        "doctype": "<!doctype html>",
        "language_attributes call": "language_attributes()",
        "wp_head call": "wp_head()",
        "wp_body_open call (fires the site-wide chrome header)": "wp_body_open()",
        "wp_footer call (fires the site-wide chrome footer)": "wp_footer()",
        "closing html tag": "</html>",
        "DMCC backstop (del/.onsale/.star-rating hidden, combined selector)":
            ".ffo-woo del,.ffo-woo .onsale,.ffo-woo .star-rating,.ffo-woo .woocommerce-product-rating{display:none!important}",
        "Woo mechanics via the_content() (shortcodes untouched)": "the_content()",
        "breadcrumb (woocommerce_breadcrumb)": "woocommerce_breadcrumb(",
        "cart two-column grid modifier": ".ffo-woo--cart",
        "checkout two-column grid modifier": ".ffo-woo--checkout",
        "account two-column grid modifier": ".ffo-woo--account",
        "yellow CTA references token": "var(--ffo-cta)",
        "body-mod hook for wrappers ($ffw_body_mod)": "$ffw_body_mod",
        "phone breakpoint (<=600px)": "@media(max-width:600px)",
    }
    for label, needle in need_woo.items():
        if needle not in woo:
            errors.append(f"ff-amz-woo-page-shell.php missing: {label}")
    for pat in BANNED_RATING_PATTERNS:
        if re.search(pat, woo):
            errors.append(f"ff-amz-woo-page-shell.php: BANNED rating emitter found: {pat}")

    # ---- page-{cart,checkout,my-account}.php: thin DRY wrappers of the woo
    #      page shell, each setting its own $ffw_body_mod before the require.
    for f in WOO_WRAPPER_FILES:
        if "ff-amz-woo-page-shell.php" not in srcs[f]:
            errors.append(f"{f}: does not require the shared ff-amz-woo-page-shell.php (DRY violation)")
        if "<!doctype html>" in srcs[f]:
            errors.append(f"{f}: duplicates the shell's doctype instead of requiring the shared shell (DRY violation)")
        if "$ffw_body_mod" not in srcs[f]:
            errors.append(f"{f}: does not set $ffw_body_mod (page-specific layout modifier)")
        semantic_size = len(re.sub(r"\s+", "", strip_php_literals(php_segments(srcs[f]))))
        if semantic_size > 800:
            errors.append(f"{f}: unexpectedly large for a thin wrapper ({semantic_size} semantic bytes) -- check for duplicated shell logic")

    # ---- search.php-specific: the shop shell must actually branch for search
    #      (loop props from the main $wp_query -- WC_Query sets none on is_search()).
    if "is_search()" not in cat:
        errors.append("ff-amz-own-shop-shell.php missing: is_search() loop-props branch (search.php would show 0 results)")

    # ---- pod-001 / Codex QA C1 + R2-5: DEPLOY <-> VERIFY PARITY -------------
    # The C1 defect (functions.php required a file the deployer never shipped,
    # and this verifier reported success anyway) was a CLASS of defect, not a
    # one-off: nothing structurally tied the deployer's manifest to this
    # verifier's coverage. This check ties them. Every artifact
    # deploy_amazon_own.py ships must be covered by exactly one of:
    #   PHP_FILES (this directory) | wired/enqueued_css (cross-directory) |
    #   DEPLOYED_EXTERNAL (shipped from another roadmap dir, not wired by
    #   functions.php -- currently only amazon-home.php, the front-page
    #   template, which R2-5 found deployed-but-unverified).
    DEPLOYED_EXTERNAL = {
        "amazon-home.php": "../homepage_build/amazon-home.php",
    }
    deployer = os.path.join(HERE, "deploy_amazon_own.py")
    if not os.path.exists(deployer):
        errors.append("deploy_amazon_own.py missing -- cannot verify deploy/verify parity")
    else:
        with open(deployer, encoding="utf-8") as fh:
            manifest = set(re.findall(r'^\s*\(\s*"[^"]+",\s*"([^"]+)"\s*\)', fh.read(), re.M))
        covered = set(PHP_FILES) | set(wired) | set(enqueued_css) | set(DEPLOYED_EXTERNAL)
        uncovered = sorted(manifest - covered)
        if uncovered:
            errors.append(
                "deploy/verify parity: deployed but NOT verified -> " + ", ".join(uncovered)
            )
        # ...and the reverse. QA R3-4: computed from the COMPLETE covered set,
        # not just PHP_FILES. The earlier version only caught the local-PHP
        # class, so dropping ff-chrome.css / ff-chrome-functions.php /
        # amazon-home.php from the manifest passed silently -- and the negative
        # test only exercised the class that happened to work.
        undeployed = sorted(covered - manifest)
        if undeployed:
            errors.append(
                "deploy/verify parity: verified but NOT deployed -> " + ", ".join(undeployed)
            )

    # Structural check of the externally-deployed templates the parity rule
    # just admitted (house rules apply to every shipped PHP file).
    for name, rel in DEPLOYED_EXTERNAL.items():
        p = os.path.normpath(os.path.join(HERE, rel))
        if not os.path.exists(p):
            errors.append(f"{name}: deployed by manifest but missing at {rel}")
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            src = fh.read()
        if "ABSPATH" not in src:
            errors.append(f"{name}: missing ABSPATH direct-access guard")
        check_banned_calls(name, src, errors)
        check_balance(name, php_segments(src), errors)

    ok = not errors
    print(
        f"amazon_own build OK={ok} | files={len(REQUIRED_FILES)} php={len(PHP_FILES)}"
        + (" | " + " ; ".join(errors) if errors else " | all structural + no-recursion + DRY + compliance checks passed")
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
