"""Package the theme2exsel suite for sale (ThemeForest) and for install on any WordPress site.

Inputs
  --theme   canonical theme folder (default: the amazon-dropship-scoring worktree copy)
  plugin/theme2exsel-core, child/theme2exsel-child, docs/documentation, licensing/ in this repo
Outputs (dist/, git-ignored)
  theme2exsel.zip, theme2exsel-child.zip, theme2exsel-core.zip   installable zips
  theme2exsel-envato-<version>.zip                                   the ThemeForest main file
  package_report.json                                                static checks + file lists

Packaging rules
  * Theme: drops tests/, docs/, build leftovers, *.bak*, and the files that only serve the founder's own
    stores (EXCLUDE_FROM_THEME). Relocates inc/seo.php and inc/checkout-fields.php into the plugin
    (includes/theme-seo.php, includes/theme-checkout-fields.php) when the theme loads them conditionally,
    which keeps search/structured data and VAT-number capture in plugin territory as Envato requires.
  * The plugin zip is bundled inside the theme at plugins/theme2exsel-core.zip for one-click install.
  * Static checks fail the build (exit 1) on: php -l errors, brand strings outside comments, wrong
    text domain, forbidden functions, missing licence headers. Warnings are listed, not fatal.

Prints one receipt line.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The theme's canonical source is roadmap/phase2/amazon_own/theme2exsel in the Amazon-B2B repository. Export it with
# git archive (never from a working tree) and pass --theme, or set T2X_THEME_SRC.
DEFAULT_THEME = Path(os.environ.get("T2X_THEME_SRC", "S:/q/t2x-theme-src/roadmap/phase2/amazon_own/theme2exsel"))
PHP = Path("C:/Users/PC/AppData/Local/Microsoft/WinGet/Packages/PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe/php.exe")

EXCLUDE_DIRS = {"tests", "docs", "node_modules", ".git", "__pycache__", ".github"}
EXCLUDE_FROM_THEME = {
    "inc/legal-review-notices.php",   # founder-store legal notices (named company); not loaded by the theme
    "inc/locale-registry.php",        # founder-store locale registry (loaded only if present)
    "inc/dmcc-tests.php",             # self-tests
    "page-uk.php",                    # founder-store locale landing page
    "manifest.json",                  # internal build manifest (hashes go stale after packaging)
    "assets/img/exsel-site-icon.png",  # founder-store icon, unused by the theme
}
RELOCATE = {
    "inc/seo.php": "includes/theme-seo.php",
    "inc/checkout-fields.php": "includes/theme-checkout-fields.php",
}
BRAND = re.compile(r"(?<![0-9a-z_])(?:exsel(?!\.ai/)|envision|fairfields?)(?![0-9a-z_])", re.I)
BRAND_ALLOWED_FILES = {"style.css", "readme.txt", "theme2exsel-core.php", "LICENSE", "CHANGELOG.md"}
FORBIDDEN = re.compile(r"\b(eval|base64_decode|create_function|assert)\s*\(|\bextract\s*\(\s*\$_")
TEXTDOMAIN_CALL = re.compile(r"\b(?:__|_e|esc_html__|esc_html_e|esc_attr__|esc_attr_e|_x|_ex|_n|_nx|esc_html_x|esc_attr_x)\s*\((.*?)\)\s*[;,).]", re.S)


def strip_comments(src: str, kind: str) -> str:
    """Remove comments so brand checks look at code and strings only."""
    if kind in {"css", "js", "php"}:
        src = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), src, flags=re.S)
    if kind in {"js", "php"}:
        src = re.sub(r"(?m)(?<![:\"'])//[^\n]*", " ", src)
    if kind == "php":
        src = re.sub(r"(?m)^\s*#[^\n]*", " ", src)
    return src


def copy_tree(src: Path, dst: Path, exclude_rel: set[str] | None = None) -> list[str]:
    files = []
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src).as_posix()
        parts = set(rel.split("/"))
        if parts & EXCLUDE_DIRS or ".bak" in p.name or p.name.endswith((".disabled", ".orig", ".log")):
            continue
        if exclude_rel and rel in exclude_rel:
            continue
        if p.is_dir():
            continue
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)
        files.append(rel)
    return files


def zip_dir(folder: Path, zpath: Path, top: str) -> str:
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                z.write(p, f"{top}/{p.relative_to(folder).as_posix()}")
    return hashlib.sha256(zpath.read_bytes()).hexdigest()


def theme_version(style: Path) -> str:
    m = re.search(r"(?m)^\s*Version:\s*(\S+)", style.read_text(encoding="utf-8", errors="replace"))
    return m.group(1) if m else "0.0.0"


# Echo statements are found by PHP's own tokenizer (build/php_echo_statements.php), never by pattern: keyword case,
# strings, comments, inline HTML and multi-line statements are read exactly as PHP reads them.
ECHO_HELPER = Path(__file__).resolve().parent / "php_echo_statements.php"
# Calls whose output is escaped (or is markup WordPress builds safely); a part of an echo that starts with one is safe.
# Only functions whose return value is safe to print where it is printed. esc_sql(), esc_like() and esc_url_raw() are
# NOT output escapers (they protect SQL or a stored URL, and leave HTML intact); wp_json_encode() and do_shortcode()
# are not either. Anything not listed here is judged unescaped and needs an escaper or a justified phpcs:ignore.
SAFE_CALL = re.compile(r"^\\?(?:esc_html|esc_attr|esc_url|esc_js|esc_textarea|esc_xml|esc_html__|esc_attr__|esc_html_x"
                       r"|esc_attr_x|wp_kses|wp_kses_post|wp_kses_data|absint|intval|floatval|number_format_i18n"
                       r"|wc_price|theme2exsel_core_render_field|get_submit_button|submit_button|wp_nonce_field"
                       r"|settings_fields|checked|selected|disabled|htmlspecialchars|htmlentities"
                       # calls that return a number or boolean, never markup
                       r"|count|sizeof|strlen|mb_strlen|round|ceil|floor|abs|empty|isset|get_the_id"
                       r"|get_current_user_id|get_current_blog_id|time|boolval|intdiv|array_sum|array_product|str_word_count"
                       r"|current_user_can|has_action|has_filter|get_queried_object_id|get_num_queries|rand|mt_rand|wp_rand"
                       r"|get_comments_number|dechex|decoct|decbin|strspn|strcspn|mb_strpos|is_file|is_dir|file_exists"
                       r"|wp_verify_nonce|get_user_count|get_blog_count"
                       # sanitizers whose output alphabet cannot carry markup (letters, digits, - _ or a hex colour)
                       r"|sanitize_key|sanitize_html_class|sanitize_hex_color|sanitize_hex_color_no_hash"
                       r"|is_object|is_scalar|is_callable|is_iterable|is_countable|is_resource"
                       # encoders whose output is only hex, base64 or percent-encoded characters
                       r"|bin2hex|urlencode|rawurlencode|base64_encode"
                       # string and array predicates that return an integer or a boolean
                       r"|in_array|array_key_exists|str_contains|str_starts_with|str_ends_with|strpos|stripos|strcmp"
                       r"|strcasecmp|version_compare|preg_match|crc32|ord|hexdec|wp_next_scheduled|get_post_thumbnail_id"
                       # core boolean checks, listed one by one: a wildcard would accept a plugin's own is_x() that
                       # returns markup
                       r"|is_numeric|is_array|is_string|is_null|is_int|is_bool|is_float|is_user_logged_in|is_admin"
                       r"|is_rtl|is_ssl|is_multisite|is_singular|is_front_page|is_home|is_page|is_single|is_archive"
                       r"|is_search|is_404|is_shop|is_product|is_cart|is_checkout|is_account_page|is_wp_error)"
                       r"\s*(?=\()", re.I)  # PHP function names are case-insensitive
# Calls that only reshape their FIRST argument (trim, case, <br>): safe when that argument is safe.
WRAPPER_CALL = re.compile(r"^\\?(?:nl2br|trim|ltrim|rtrim|strtoupper|strtolower|ucfirst|ucwords|mb_strtoupper"
                          r"|mb_strtolower)\s*(?=\()", re.I)
# Calls that print every argument they are given: safe only when every argument is safe.
ALL_ARGS_CALL = re.compile(r"^\\?(?:max|min)\s*(?=\()", re.I)
# number_format( $number, $decimals, $decimal_separator, $thousands_separator ): the separators are printed, so only
# the number itself may be a variable.
NUMBER_FORMAT = re.compile(r"^\\?number_format\s*(?=\()", re.I)
# sprintf / printf-style: a literal format and safe arguments; implode / join: a literal glue and an array_map of a
# real output escaper.
FORMAT_CALL = re.compile(r"^\\?sprintf\s*(?=\()", re.I)
HASH_CALL = re.compile(r"^\\?(?:md5|sha1|hash)\s*(?=\()", re.I)
JOIN_CALL = re.compile(r"^\\?(?:implode|join)\s*(?=\()", re.I)
ESCAPER_NAME = re.compile(r"""^(?:'|")\\{0,2}(?:esc_html|esc_attr|esc_url|esc_js|esc_textarea|absint|intval)(?:'|")$""", re.I)
# date( 'Y-m-d' ): digits and localised month/day names from a literal format; only the format must be literal.
DATE_CALL = re.compile(r"^\\?(?:date|gmdate|wp_date|date_i18n)\s*(?=\()", re.I)
NAMED_ARG = re.compile(r"^[A-Za-z_]\w*\s*:(?!:)\s*")
CAST_NUM = re.compile(r"^\(\s*(?:int|integer|float|double|bool|boolean)\s*\)\s*", re.I)
CAST_STR = re.compile(r"^\(\s*string\s*\)\s*", re.I)
NUMBER = re.compile(r"[+-]?(?:(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?|0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+)")
CONSTANT = re.compile(r"\\?(?:(?:true|false|null)|PHP_EOL|PHP_INT_MAX|PHP_INT_MIN|PHP_VERSION_ID|PHP_VERSION|PHP_INT_SIZE|DIRECTORY_SEPARATOR|PHP_OS|PHP_OS_FAMILY|PHP_SAPI)", re.I)
# Operators whose result is a boolean or an integer, whatever the operands: comparison, logical and shift.


def masked(part: str) -> str:
    """The part with everything inside quotes and brackets replaced by '_', so operators can be looked for at the top
    level only."""
    out, quote, depth, i = [], "", 0, 0
    while i < len(part):
        c = part[i]
        if quote:
            out.append("_")
            if c == "\\":
                out.append("_")
                i += 1
            elif c == quote:
                quote = ""
        elif c in "'\"":
            quote = c
            out.append("_")
        elif c in "([{":
            depth += 1
            out.append(c if depth == 1 else "_")
        elif c in ")]}":
            out.append(c if depth == 1 else "_")
            depth -= 1
        else:
            out.append(c if depth == 0 else "_")
        i += 1
    return "".join(out)


def call_args(part: str, m) -> list:
    """The top-level arguments of the call matched by m, or None when the argument list does not run to the end or
    uses a PHP 8 named argument or a spread (...): what such an argument does depends on its name, so the call is
    never judged safe."""
    args = part[m.end():]
    if not wrapped(args):
        return None
    out = [a for _, a in split_top(args[1:-1], ",")]
    if any(NAMED_ARG.match(a) or a.startswith("...") for a in out):
        return None
    return out


SAFE_PROTOCOLS = {"http", "https", "mailto", "tel", "sms", "ftp", "ftps", "news", "irc", "ircs", "gopher", "nntp",
                  "feed", "telnet", "webcal", "xmpp", "sftp", "skype", "viber", "whatsapp", "geo"}


def ent_flags_ok(arg: str) -> bool:
    """ENT_ constants joined only by |, including ENT_QUOTES (ENT_QUOTES & 0 would switch quote escaping off)."""
    arg = arg.strip()
    if not re.fullmatch(r"\\?ENT_[A-Z0-9_]+(?:\s*\|\s*\\?ENT_[A-Z0-9_]+)*", arg):
        return False
    names = [x.lstrip("\\") for x in re.split(r"\s*\|\s*", arg)]
    return "ENT_QUOTES" in names and "ENT_NOQUOTES" not in names


def protocols_ok(arg: str) -> bool:
    """null, or a literal array of harmless URL schemes (never javascript:, data:, vbscript:)."""
    arg = arg.strip()
    if arg.lower() == "null":
        return True
    if not literal_array(arg):
        return False
    return all(v.lower() in SAFE_PROTOCOLS for v in re.findall(r"""['"]([^'"]*)['"]""", arg))


def allowed_html_ok(arg: str) -> bool:
    """A static allowed-HTML policy (written out as array( ... ) or [ ... ]) must be plain literals only, with no
    concatenation, escape sequence or computed key (so no 'on' . 'click'), and must not allow an on* event-handler
    attribute or a javascript: scheme. A policy that is not written out (self::svg_tags(), a variable) is the
    developer's own and is not analysed."""
    arg = arg.strip()
    if not re.search(r"\\?array\s*\(|\[", arg, re.I):
        return True  # a call or a variable: the developer's own policy, not analysed
    if re.search(r"""['"]on[a-z]+['"]|javascript:""", arg, re.I) or "\\" in arg:
        return False
    skeleton = re.sub(r"'[^']*'|\"[^\"$]*\"", "S", arg)
    return bool(re.fullmatch(r"(?:\s|,|=>|\(|\)|\[|\]|\\?array|true|false|null|\d+|S)*", skeleton, re.I))


def literal_array(part: str) -> bool:
    """array( 'k' => 'v', ... ) or [ 'k' => 'v', ... ] whose keys and values are all literals."""
    part = part.strip()
    m = re.match(r"^(?:\\?array\s*)?([(\[])", part, re.I)
    if not m:
        return False
    if m.group(1) == "(":
        if not wrapped(part[m.end() - 1:]):
            return False
    elif not part.endswith("]"):
        return False
    inner = part[m.end():-1]
    items = [i for _, i in split_top(inner, ",")]
    for item in items:
        pair = item.split("=>")
        if len(pair) > 2 or not all(literal(piece.strip()) for piece in pair):
            return False
    return True


def literal(part: str) -> bool:
    """A quoted string with nothing interpolated, or a number or constant."""
    return (literal_string(part, "'") or (literal_string(part, '"') and not interpolates(part[1:-1]))
            or bool(NUMBER.fullmatch(part)) or bool(CONSTANT.fullmatch(part)))


# Top-level operators, from the loosest binding down (PHP 8): ?: ?? ; || && and or xor and the comparisons (a boolean
# whatever the operands, but only the comparisons, not bitwise | & ^ which can yield strings); . ; + - * / % ** << >> (a
# number). Looked for with quotes and brackets masked out.
#
# The keyword operators (and, or, xor, instanceof) are deliberately NOT counted: print binds tighter than and/or/xor, so
# "print $x and true" prints $x, and a variable, property or constant can be spelled like a keyword ($or, ->  or).
LOGICAL_OPERATOR = re.compile(r"===|!==|==|!=|<>|<=>|<=|>=|&&|\|\||(?<![-=<])<(?![<=])|(?<![-=>])>(?![>=])")
KEYWORD_OPERATOR = re.compile(r"(?<![\w$])(?:and|or|xor|instanceof)(?![\w(])", re.I)
BITWISE_OPERATOR = re.compile(r"(?<![&|])[&|^](?![&|])")
# Assignments, found on the masked part: .= ??= &= |= ^= keep or build strings; += -= *= /= %= **= <<= >>= give numbers;
# a plain = (not == === != <= >= <=> =>) gives its right-hand side.
UNSAFE_COMPOUND_ASSIGN = re.compile(r"\?\?=|(?<![.])\.=|(?<![&])&=|(?<![|])\|=|\^=")
NUMERIC_COMPOUND_ASSIGN = re.compile(r"\*\*=|<<=|>>=|(?<![-+*/%.&|^<>?!=])[-+*/%]=")
PLAIN_ASSIGN = re.compile(r"(?<![=!<>.&|^?*/%+\-])=(?![=>])")
NUMERIC_OPERATOR = re.compile(r"\*\*|<<|>>|[*/%]|(?<!\+)\+(?![+=])|(?<!-)-(?![->=-])")


def sprintf_safe(args: list) -> bool:
    """sprintf( format, ... ) is safe when the format is a plain single-quoted literal (no escapes, no * width) and
    every argument that feeds a non-numeric conversion is safe. Specifiers are mapped to arguments the way PHP maps
    them, positional ones (%2$s) included."""
    fmt0 = args[0].strip() if args else ""
    plain = literal_string(fmt0, "'") or (literal_string(fmt0, '"') and not interpolates(fmt0[1:-1]))
    # An escaped quote (\" or \') cannot create a conversion; any other escape could (\x25, \045, \u{25} are "%").
    if args is None or not args or not plain or "\\" in re.sub(r"\\[\"']", "", args[0]):
        return False
    # Decode the allowed escapes first, as PHP does: %\'-10s is "%'-10s" (custom padding, width, conversion s).
    fmt = re.sub(r"\\([\"'])", r"\1", args[0].strip()[1:-1]).replace("%%", "")
    if re.search(r"%[^a-zA-Z%]*\*", fmt):
        return False
    specs = re.findall(r"%(?:(\d+)\$)?(?:[-+ 0]|'.)*\d*(?:\.\d+)?([a-zA-Z])", fmt)
    if fmt.count("%") != len(specs):
        return False  # a % that does not parse as a conversion: not understood, so not safe
    nxt = 1
    for pos, conv in specs:
        idx = int(pos) if pos else nxt
        if not pos:
            nxt += 1
        if conv in "dufFeEgGhHboxX":
            continue
        if conv == "c":
            # %c turns a number into a character (60 -> "<"): only a literal argument is safe
            if idx < 1 or idx >= len(args) or not literal(args[idx]):
                return False
            continue
        if idx < 1 or idx >= len(args) or not safe_part(args[idx]):
            return False
    return True


def safe_part(part: str) -> bool:
    """True when the WHOLE part can be printed without escaping: a literal, a safe call (its argument list runs to the
    end of the part), a wrapper of safe output, a numeric cast, arithmetic or a comparison. Operators are taken
    loosest first, as PHP binds them, so 'a . $x << 1' is read as 'a' . ($x << 1). Anything not understood is NOT safe."""
    part = part.strip()
    if literal(part):
        return True
    if wrapped(part):
        return safe_part(part[1:-1])
    # A bare and / or / xor / instanceof anywhere at the top level is not understood (print binds tighter than they
    # do, so "print $x and $n += 1" prints $x): not safe, before anything else is read.
    if KEYWORD_OPERATOR.search(masked(part)):
        return False
    # Assignment binds looser than everything below it. "$a = expr" prints expr; an arithmetic compound assignment
    # (+= -= *= /= %= **= <<= >>=) prints a number; .= ??= &= |= ^= can print a string held in the variable: not safe.
    # An assignment target is the nearest variable, so the assignment is read first only when its operator comes
    # BEFORE the first ? ("$s .= $c ? 'a' : 'b'" assigns the ternary); a ? that comes first makes the assignment
    # part of a branch ("$c ? $raw : $n += 1" is "$c ? $raw : ($n += 1)"), so the ternary is read first.
    flat0 = masked(part)
    unsafe_assign = UNSAFE_COMPOUND_ASSIGN.search(flat0)
    numeric_assign = NUMERIC_COMPOUND_ASSIGN.search(flat0)
    plain = PLAIN_ASSIGN.search(flat0)
    found = [m.start() for m in (unsafe_assign, numeric_assign, plain) if m]
    question = flat0.find("?")
    if found and (question < 0 or min(found) < question):
        if unsafe_assign and unsafe_assign.start() == min(found):
            return False
        if numeric_assign and numeric_assign.start() == min(found):
            return True
        return safe_part(part[plain.end():])
    # A ternary, ?: or ??: a plain "c ? a : b" prints a or b only; every other form can print any piece.
    pieces = split_top(part, "?:")
    if len(pieces) > 1:
        plain = len(pieces) == 3 and pieces[0][0] == "?" and pieces[1][0] == ":"
        return all(safe_part(piece) for _, piece in (pieces[1:] if plain else pieces))
    flat = masked(part)
    # Bitwise | & ^ can return strings: not understood, so not safe.
    if BITWISE_OPERATOR.search(flat):
        return False
    # A bare and / or / xor / instanceof is not understood (print binds tighter than they do, so
    # "print $x and 1 + 1" prints $x): not safe.
    if KEYWORD_OPERATOR.search(flat):
        return False
    # Comparison and logical operators yield a boolean whatever their operands.
    if LOGICAL_OPERATOR.search(flat):
        return True
    # Concatenation binds tighter than comparison but looser than arithmetic and shifts.
    parts = split_concat(part)
    if len(parts) > 1:
        return all(safe_part(piece) for piece in parts)
    # Arithmetic and shifts give numbers (or the word "Array" for array union), never markup.
    if NUMERIC_OPERATOR.search(flat):
        return True
    if part[:1] in "!-+" and len(part) > 1 and part[:2] not in ("--", "++"):
        return True  # unary ! gives a boolean and unary - / + a number, whatever the operand
    if CAST_NUM.match(part):
        return True  # (int) / (float) / (bool) of anything is a number or a boolean
    m = CAST_STR.match(part)
    if m:
        return safe_part(part[m.end():].strip())
    m = SAFE_CALL.match(part)
    if m:
        if not wrapped(part[m.end():]):
            return False
        name = m.group(0).strip().lstrip("\\").lower()
        if name in ("htmlspecialchars", "htmlentities"):
            # Quotes are escaped only with ENT_QUOTES (the default is ENT_COMPAT before PHP 8.1, which leaves ' alone,
            # and WordPress still runs on older PHP): require it explicitly.
            args = call_args(part, m)
            if args is None or len(args) < 2 or not ent_flags_ok(args[1]):
                return False
        if name == "wc_price":
            # wc_price( $price, $args ): the options array (price_format, separators, currency) is printed unescaped
            args = call_args(part, m)
            if args is None or (len(args) >= 2 and not literal_array(args[1])):
                return False
        if name == "wp_kses":
            # wp_kses( $html, $allowed_html, $protocols ): a static policy that allows an on* event-handler attribute, or
            # a protocol list that is not a literal list of harmless schemes, defeats it. A policy built elsewhere
            # (self::svg_tags(), a variable) is the developer's own and is not analysed.
            args = call_args(part, m)
            if args is None or (len(args) >= 2 and not allowed_html_ok(args[1])) or (len(args) >= 3 and not protocols_ok(args[2])):
                return False
        if name in ("esc_url", "get_submit_button", "submit_button"):
            args = call_args(part, m)
            if args is None:
                return False  # named arguments or a spread: what is printed depends on position
            # esc_url( $url, $protocols, 'db' ) keeps apostrophes (it is for storage, not HTML); only 'display' is safe.
            # WordPress compares the context exactly, so 'DISPLAY' is not 'display'.
            if name == "esc_url" and len(args) >= 3 and args[2].strip() not in ("'display'", '"display"'):
                return False
            # The protocols list must be null or a literal list of harmless schemes (array( 'javascript' ) is not).
            if name == "esc_url" and len(args) >= 2 and not protocols_ok(args[1]):
                return False
            # get_submit_button / submit_button print their fifth argument (other attributes) verbatim: only a literal
            # or an array of literals is safe.
            if name != "esc_url" and len(args) >= 5 and not (literal(args[4]) or literal_array(args[4])):
                return False
        return True
    m = NUMBER_FORMAT.match(part)
    if m:
        args = call_args(part, m)
        return args is not None and len(args) >= 1 and all(safe_part(a) for a in args[1:])
    m = DATE_CALL.match(part)
    if m:
        args = call_args(part, m)
        return args is not None and len(args) >= 1 and literal(args[0])
    m = WRAPPER_CALL.match(part)
    if m:
        args = call_args(part, m)
        return args is not None and len(args) >= 1 and safe_part(args[0])
    m = ALL_ARGS_CALL.match(part)
    if m:
        args = call_args(part, m)
        return args is not None and len(args) >= 1 and all(safe_part(a) or literal_array(a) for a in args)
    m = FORMAT_CALL.match(part)
    if m:
        return sprintf_safe(call_args(part, m))
    m = HASH_CALL.match(part)
    if m:
        args = call_args(part, m)
        # md5( $s ), sha1( $s ) and hash( $algo, $s ) print hex; an extra argument is the binary-output flag
        if args is None:
            return False
        need = 2 if m.group(0).strip().lstrip("\\").lower().startswith("hash") else 1
        # one extra argument is allowed only as an explicit binary = false
        return len(args) == need or (len(args) == need + 1 and args[need].strip().lower() == "false")
    m = JOIN_CALL.match(part)
    if m:
        args = call_args(part, m)
        if args is None or len(args) != 2 or not literal(args[0]):
            return False
        if literal_array(args[1]):
            return True  # static text: implode( ', ', array( 'a', 'b' ) )
        inner = re.match(r"^\\?array_map\s*(?=\()", args[1], re.I)
        mapped = call_args(args[1], inner) if inner else None
        return bool(mapped) and len(mapped) == 2 and bool(ESCAPER_NAME.fullmatch(mapped[0]))
    return False


def split_top(expr: str, seps: str) -> list:
    """Split a PHP expression on the separator characters in `seps` found outside quotes and brackets; each item is
    (separator that ended it, text). '.' between two digits is a decimal point, not concatenation."""
    parts, cur, quote, depth, i = [], "", "", 0, 0
    while i < len(expr):
        c = expr[i]
        if quote:
            cur += c
            if c == "\\" and i + 1 < len(expr):
                cur += expr[i + 1]
                i += 1
            elif c == quote:
                quote = ""
        elif c in "'\"":
            quote, cur = c, cur + c
        elif c in "([{":
            depth, cur = depth + 1, cur + c
        elif c in ")]}":
            depth, cur = depth - 1, cur + c
        elif c in seps and depth == 0 and not (c == "." and cur[-1:].isdigit() and expr[i + 1:i + 2].isdigit()):
            parts.append((c, cur.strip()))
            cur = ""
        else:
            cur += c
        i += 1
    parts.append(("", cur.strip()))
    return [(s, p) for s, p in parts if p]


def echo_statements(source: str) -> list:
    """(line, expression) of every echo / print / <?= statement in PHP source, from PHP's own tokenizer. A source
    without an opening tag is read as PHP code. Raises when the tokenizer cannot run, so the gate never silently
    passes everything."""
    if "<?" not in source:
        source = "<?php " + source
    r = subprocess.run([str(PHP), str(ECHO_HELPER)], input=source.encode("utf-8"), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"echo tokenizer failed: {r.stderr.decode('utf-8', 'replace')[:200]}")
    return [(int(row["line"]), row["expr"]) for row in json.loads(r.stdout.decode("utf-8"))]


def wrapped(part: str) -> bool:
    """True when the whole part is one parenthesised group: the '(' at the start closes at the very end."""
    if not (part.startswith("(") and part.endswith(")")):
        return False
    quote, depth, i = "", 0, 0
    while i < len(part):
        c = part[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "'\"":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0 and i != len(part) - 1:
                return False
        i += 1
    return depth == 0


def split_concat(expr: str) -> list:
    """Split a PHP expression on top-level '.' (outside quotes and brackets)."""
    return [p for _, p in split_top(expr, ".")]


def literal_string(part: str, quote: str) -> bool:
    """True when the whole part is exactly ONE quoted string literal: the opening quote closes at the very end, so
    "'a' ? $x : 'b'" (which starts and ends with a quote but is not one literal) does not count."""
    if len(part) < 2 or part[0] != quote:
        return False
    i = 1
    while i < len(part):
        if part[i] == "\\":
            i += 2
            continue
        if part[i] == quote:
            return i == len(part) - 1
        i += 1
    return False


def is_name_start(c: str) -> bool:
    """PHP identifiers start with a letter, an underscore or any byte from 0x7f up, so "$" + a non-ASCII character
    is a variable."""
    return c == "_" or ("a" <= c <= "z") or ("A" <= c <= "Z") or ord(c) >= 0x7F


def interpolates(body: str) -> bool:
    """True when the body of a PHP double-quoted string interpolates a variable. Escapes are read left to right, so
    "\\$x" is a literal dollar but "\\\\$x" is an escaped backslash followed by $x, which interpolates."""
    i = 0
    while i < len(body):
        c = body[i]
        if c == "\\":
            i += 2
            continue
        if c == "$" and i + 1 < len(body) and (is_name_start(body[i + 1]) or body[i + 1] == "{"):
            return True
        if c == "{" and body[i + 1:i + 2] == "$":
            return True
        i += 1
    return False


def unescaped_echo(expr: str) -> bool:
    """True when an echo/print statement can print unescaped data (Codex r12 Z37 closure). echo takes several
    comma-separated arguments: every one must be safe. Each argument is judged by safe_part(), which reads operators
    the way PHP binds them and treats anything it does not understand as unsafe."""
    return any(not safe_part(a) for _, a in split_top(expr.strip(), ",")) or not expr.strip()


ECHO_FIXTURES = {
    'echo "$x";': True, 'echo "a" . $x;': True, 'echo "a {$x[1]}";': True, 'echo $x;': True,
    "echo 'a' . get_the_title();": True, "echo 'literal';": False, "echo esc_html($x);": False,
    'echo "plain text";': False, "echo esc_attr( $a ) . '\"' . esc_url( $b );": False, 'echo "cost \\$5";': False,
    "echo (int) $n . ' items';": False, "echo 1.5;": False,
    # a ';' inside a string does not end the statement; the variable after it is still judged
    "echo '<a onclick=\"x();\">' . $label;": True, "echo '<a onclick=\"x();\">' . esc_html( $label );": False,
    # in a parenthesised ternary only the branches are output
    "echo '<a class=\"t' . ( $a === $b ? ' on' : '' ) . '\">';": False, "echo ( $a ? $raw : '' );": True,
    "echo '<option' . selected( $v, $k, false ) . '>';": False,
    # escapes read left to right: an escaped backslash before $x still interpolates (Codex closure check)
    'echo "\\\\$x";': True, 'echo "a\\\\\\$x";': False, 'echo "\\\\\\\\$x";': True,
    # every comma-separated echo argument is judged; a safe call must be the whole part (Codex closure pass 2)
    'echo esc_html($safe), "$x";': True, "echo esc_html( $a ), ' ', esc_attr( $b );": False,
    "echo esc_html( $a ) + $b;": False, "echo esc_html( $a ) ?? $b;": True, "echo nl2br( esc_html( $t ) );": False,
    "echo nl2br( $t );": True, "echo (int) $n;": False, "echo (int) $n ?? $raw;": True,
    # a part that starts and ends with a quote is not necessarily one literal; top-level ternary pieces are judged
    "echo 'a' ? $x : 'b';": True, "echo 'a' ?: $x;": True, "echo 'a' ?? $x;": True, "echo $ok ? 'yes' : 'no';": False, "echo $ok ? $raw : 'no';": True,
    "echo '' !== $e ? '<a href=\"' . esc_url( $e ) . '\">' : '';": False, "echo $a ? 'x' : ( $b ? $raw : '' );": True,
    'echo("a" . $x);': True, "echo( esc_html( $x ) );": False, "print(\"$x\");": True, "print_r( $x );": True,
    "$this->echo( $x );": False, '<button onclick="window.print()">': False, "<?= $x ?>": True, "<?= esc_html( $x ) ?>": False, "echo $x ?>": True,
    # the tokenizer reads PHP as PHP does: keyword case, multi-line statements, comments, inline HTML (Codex pass 5)
    'ECHO "$x";': True, 'Echo("a" . $x);': True, 'PRINT $x;': True, "echo 'a' .\n    $x;": True,
    "echo 'a' . /* note: $x */ esc_html( $y );": False, "echo esc_html(\n    $x\n);": False,
    "<?php esc_html_e( 'Print / save' ); ?> Print $x; echo: $y <?php": False,
    # only real output escapers are safe: esc_sql / esc_like / esc_url_raw leave HTML intact (Codex pass 6)
    "echo esc_sql( $x );": True, "echo esc_like( $x );": True, "echo esc_url_raw( $x );": True,
    "echo wp_json_encode( $x );": True, "echo do_shortcode( $x );": True, "echo esc_html__( 'a', 'b' );": False,
    # PHP's tokenizer decides what a string interpolates: heredocs, ${x}, backticks (Codex pass 7)
    "echo <<<EOT\nHello $name\nEOT;": True, "echo <<<EOT\nplain text\nEOT;": False, 'echo "a ${x} b";': True,
    "echo `ls $d`;": True, "echo <<<'EOT'\nHello $name\nEOT;": False,
    # ordinary safe forms the gate must accept (Codex pass 10): numbers, booleans, numeric-returning calls, native
    # escapers, wrappers of safe output, string casts, arithmetic on safe operands, nl2br's optional argument
    "echo -1;": False, "echo 1e3;": False, "echo 0xFF;": False, "echo 1_000;": False, "echo true;": False,
    "echo PHP_INT_MAX;": False, "echo count( $items );": False, "echo strlen( $x );": False, "echo round( $n );": False,
    "echo number_format( $n );": False, "echo (int) $n + 1;": False, "echo 1 + 2;": False,
    "echo (string) esc_html( $x );": False, "echo (string) 123;": False, "echo nl2br( esc_html( $x ), false );": False,
    "echo trim( esc_html( $x ) );": False, "echo strtoupper( esc_html( $x ) );": False,
    "echo htmlspecialchars( $x, ENT_QUOTES, 'UTF-8' );": False, "echo (string) $x;": True, "echo trim( $x );": True,
    "echo strtoupper( $x );": True, "echo $a + 1;": False, "echo strlen( $x ) . $y;": True, "echo sprintf( '%s', $x );": True,
    # Codex pass 11: number_format prints its separator arguments (a real bypass); the rest are ordinary safe code
    "echo number_format( 1234, 0, '.', $x );": True, "echo number_format( 1.5, 1, $x, '' );": True,
    "echo number_format( $n, 2, '.', ',' );": False, "echo number_format( $n );": False,
    "echo count( $items ) + 1;": False, "echo strlen( $x ) * 2;": False, "echo number_format_i18n( $n ) + 1;": False,
    "echo trim( ' literal ' );": False, "echo nl2br( 'literal' );": False, "echo trim( ( esc_html( $x ) ) );": False,
    "echo ( 1 + 2 ) * 3;": False, "echo ( ( int ) $x ) + 1;": False, "echo (int) get_option( 'posts_per_page' );": False,
    "echo (int) $obj->$key;": False, "echo (int) $a[ $i[0] ];": False, "echo (string) 'literal';": False,
    "echo -count( $items );": False, "echo !$x;": False, "echo $a === $b;": False, "echo (int) $x > 0;": False,
    "echo (int) $a << 1;": False, "echo 0o755;": False, "echo PHP_VERSION;": False, "echo max( 1, 2 );": False,
    "echo get_the_ID();": False, "echo get_current_user_id();": False, "echo max( $a, 2 );": True,
    "echo sprintf( '%s', esc_html( $x ) );": False, "echo sprintf( '%s', $x );": True, "echo sprintf( $f, 1 );": True,
    "echo implode( ', ', array_map( 'esc_html', $items ) );": False, "echo implode( ', ', $items );": True,
    "echo implode( $glue, array_map( 'esc_html', $items ) );": True, "echo implode( ', ', array_map( 'trim', $items ) );": True,
    "echo $a === $b ? $raw : 'x';": True, "echo $a . ( $b < $c );": True,
    # Codex pass 12: a plugin's own is_x() is not a boolean check (bypass); named arguments, numeric sprintf,
    # escaped number_format separators, date() with a literal format, fully qualified escaper callbacks
    "echo is_custom_label( $x );": True, "echo is_numeric( $x );": False, "echo is_user_logged_in();": False,
    "echo trim( string: esc_html( $x ) );": True, "echo number_format( num: $n, decimals: 2 );": True,
    "echo trim( string: $x );": True, "echo sprintf( '%d', $count );": False, "echo sprintf( '%s %d', esc_html( $a ), $n );": False,
    "echo sprintf( '%d %s', $n, $raw );": True, "echo sprintf( '%s' );": True, "echo sprintf( '%d' );": False,
    "echo implode( ', ', array_map( '\\esc_html', $items ) );": False,
    "echo number_format( $n, 2, esc_html( $d ), esc_html( $t ) );": False, "echo number_format( $n, 2, $d, ',' );": True,
    "echo date( 'Y' );": False, "echo wp_date( 'Y-m-d' );": False, "echo date( $fmt );": True,
    # Codex pass 13. Named arguments and spreads decide by position, so such helper calls are never judged safe;
    # sprintf needs a plain single-quoted format; operators are read loosest first as PHP binds them.
    "echo trim( characters: '', string: $x );": True, "echo number_format( thousands_separator: $x, num: 1234 );": True,
    "echo number_format( ...[ 1234, 0, '.', $x ] );": True, "echo date( timestamp: 0, format: $x );": True,
    "echo wp_date( timestamp: 0, format: $x );": True, "echo date( format: 'Y', timestamp: $t );": True,
    "echo sprintf( \"%d \\x25s\", 1, $x );": True, "echo sprintf( \"%d \\045s\", 1, $x );": True,
    "echo sprintf( '%*d %s', 3, 1, $x );": True, "echo sprintf( '%.*f %s', 2, 1.0, $x );": True,
    "echo sprintf( '%1$d', $count );": False, "echo sprintf( '%2$s %1$d', $count, esc_html( $label ) );": False,
    "echo sprintf( '%2$s %1$d', $count, $label );": True, "echo sprintf( '%s %s', esc_html( $a ) );": True,
    "echo trim( $ok ? esc_html( $a ) : '' );": False, "echo trim( esc_html( $a ) ?? '' );": False,
    "echo (string) ( $ok ? 'yes' : 'no' );": False, "echo trim( $ok ? $raw : '' );": True,
    "echo trim( $a === $b ? $raw : 'x' );": True, "echo trim( $raw . $x << 1 );": True,
    "echo trim( 'a' . $x << 1 );": False, "echo $count + 1;": False, "echo $price * $quantity;": False,
    "echo $flags | 0;": True, "echo $flags & 255;": True, "echo $a ^ $b;": True,
    "echo is_object( $x );": False, "echo boolval( $x );": False, "echo intdiv( $x, 2 );": False,
    "echo array_sum( $items );": False, "echo current_user_can( 'manage_options' );": False, "echo get_num_queries();": False,
    "echo $obj->name;": True, "echo $a['k'];": True, "echo $a->b - 1;": False,
    # Codex pass 14: a variable or property named like an operator keyword is a variable; ++/-- keep strings; a
    # comparison binds looser than '.', so the whole expression is a boolean or an integer
    "echo $or;": True, "echo $and;": True, "echo $xor;": True, "echo $instanceof;": True, "echo $obj->or;": True,
    "echo $a and $b;": True, "echo $a or $b;": True, "echo --$x;": True, "echo ++$x;": True, "echo $x++;": True,
    "echo $x--;": True, "echo -$x;": False,
    "echo $a . $b === 'ab';": False, "echo $a . $b == $c;": False, "echo $a . $b > $c;": False,
    "echo $a . $b <=> $c;": False, "echo $a . $b && $c;": False, "echo ( $a . $b === 'ab' );": False,
    "echo sprintf( '%h', $n );": False, "echo sprintf( '%H', $n );": False,
    "echo in_array( $x, $items, true );": False, "echo array_key_exists( $key, $items );": False,
    "echo str_contains( $x, 'a' );": False, "echo strpos( $x, 'a' );": False, "echo version_compare( $a, $b );": False,
    "echo preg_match( '/a/', $x );": False, "echo crc32( $x );": False, "echo ord( $x );": False,
    "echo wp_next_scheduled( 'hook' );": False, "echo get_post_thumbnail_id( $id );": False,
    # Codex pass 15: keyword operators (print binds tighter than and/or/xor), `-> or` with whitespace, %c, backticks,
    # numeric literal spellings, ordinary encoders
    "print $x and true;": True, "echo $x or false;": True, "echo $x xor false;": True, "echo $obj-> or;": True,
    "echo $obj->\n and;": True, "echo $x instanceof Foo;": True,
    "echo sprintf( '%cimg src=x onerror=alert(1)>', intval( $x ) );": True, "echo sprintf( '%c', 60 );": False,
    "echo sprintf( '%c', $x );": True, "echo `cat /tmp/t2x-label`;": True, "echo `hostname -f`;": True,
    "echo .5;": False, "echo 5.;": False, "echo 1.e3;": False, "echo 0o17;": False,
    "echo md5( $x );": False, "echo sha1( $x );": False, "echo hash( 'sha256', $x );": False,
    "echo bin2hex( $x );": False, "echo urlencode( $x );": False, "echo rawurlencode( $x );": False,
    # Codex pass 16: print binds tighter than and/or/xor, so a later operator never makes its operand safe; the
    # optional binary flag of md5/sha1/hash prints raw bytes; a few more numeric calls
    "print $x and 1 + 1;": True, "print $x or $n > 0;": True, "print strlen( $x ) and true;": True,
    "echo md5( $x, true );": True, "echo sha1( $x, true );": True, "echo hash( 'sha256', $x, true );": True,
    "echo md5( $x );": False, "echo hash( 'sha256', $x );": False, "echo hash( $x );": True, "echo md5( algo: $x );": True,
    "echo $x instanceof WP_Post;": True, "echo PHP_INT_SIZE;": False, "echo wp_rand();": False, "echo mt_rand( 1, 9 );": False,
    "echo get_comments_number();": False,
    # other statements that print: printf is judged as sprintf, exit/die print a string argument, the rest are never safe
    "printf( '%s', $x );": True, "printf( '%s', esc_html( $x ) );": False, "printf( '%d items', $n );": False,
    "PRINTF( '%s', $x );": True, "exit;": False, "exit( 0 );": False, "exit( 'bye' );": False, "exit( $msg );": True,
    "die( '<b>' . $x );": True, "die( esc_html( $x ) );": False, "var_dump( $x );": True, "readfile( $path );": True,
    "vprintf( '%s', array( $x ) );": True, "$this->printf( $x );": False, "Foo::exit( $x );": False,
    "function printf( $x ) {}": False,
    # Codex pass 17: fully qualified names are a different token; print_r / var_export with true only return a string
    "\\printf( '%s', $x );": True, "\\printf( '%s', esc_html( $x ) );": False, "\\print_r( $x );": True,
    "\\var_dump( $x );": True, "\\readfile( $x );": True, "\\passthru( $x );": True, "\\vprintf( '%s', array( $x ) );": True,
    "$debug = print_r( $x, true );": False, "$debug = var_export( $x, true );": False,
    "echo esc_html( print_r( $x, true ) );": False, "$d = print_r( $x, $return );": True, "$d = print_r( $x, false );": True,
    # Codex pass 27: an escaped quote inside a conversion (custom padding) is decoded before the format is read
    "echo sprintf( '%\\'-10s', $raw );": True, "printf( '%\\'-10s', $raw );": True,
    "echo sprintf( '%\\'-10s', esc_html( $raw ) );": False, "echo sprintf( \"%\\\"-10s\", $raw );": True,
    "echo sprintf( '%\\'x10d', $n );": False, "echo sprintf( '%\\'-10s %d', esc_html( $a ), $n );": False,
    # Codex pass 26: an escaped quote in a sprintf format cannot create a conversion; other escapes still can
    "echo sprintf( \"<a href=\\\"%s\\\">link</a>\", esc_url( $url ) );": False,
    "echo sprintf( \"<a href=\\\"%s\\\">link</a>\", $url );": True,
    "echo sprintf( '<a href=\\'%s\\'>link</a>', esc_url( $url ) );": False,
    "echo sprintf( \"<a href=\\\"%d\\\">\\\\x25s</a>\", $n );": True,
    "echo sprintf( <<<'FMT'\nIt's %s\nFMT, esc_html( $x ) );": False, "echo sprintf( <<<'FMT'\nIt's %s\nFMT, $x );": True,
    "echo sprintf( \"%d \\x25s\", 1, $x );": True,
    # Codex pass 25: a parenthesised static policy is still static; a heredoc / nowdoc sprintf format is read
    "echo wp_kses( $x, ( [ 'a' => [ 'onclick' => true ] ] ) );": True, "echo wp_kses( $x, ( [ 'a' => [ 'href' => true ] ] ) );": False,
    "echo wp_kses( $x, $policy['a'] );": True, "echo wp_kses( $x, self::policy() );": False,
    "echo sprintf( <<<'FMT'\n%s\nFMT, $x );": True, "echo sprintf( <<<FMT\n%s\nFMT, $x );": True,
    "echo sprintf( <<<'FMT'\n%d\nFMT, $x );": False, "echo sprintf( <<<'FMT'\n%s\nFMT, esc_html( $x ) );": False,
    "echo sprintf( <<<FMT\n%s $x\nFMT, esc_html( $x ) );": True,
    # Codex pass 24: flags and static policies are read strictly
    "echo htmlspecialchars( $x, ENT_QUOTES & 0 );": True, "echo htmlentities( $x, ENT_QUOTES ^ ENT_QUOTES );": True,
    "echo htmlspecialchars( $x, ENT_QUOTES | ENT_HTML5, 'UTF-8' );": False, "echo htmlspecialchars( $x, \\ENT_QUOTES );": False,
    "echo htmlspecialchars( $x, ENT_QUOTES | ENT_NOQUOTES );": True,
    "echo wp_kses( $x, array( 'a' => array( 'on' . 'click' => true ) ) );": True,
    "echo wp_kses( $x, array( 'a' => array( \"on\\x63lick\" => true ) ) );": True,
    "echo wp_kses( $x, array( 'a' => array( $k => true ) ) );": True,
    "echo wp_kses( $x, array( 'a' => array( 'href' => true, 'title' => true ), 'b' => array() ) );": False,
    "echo wp_kses( $x, [ 'a' => [ 'href' => true ] ] );": False,
    "echo max( array( 1, 2 ) );": False, "echo min( [ 1, 2 ] );": False, "echo max( array( $a, 2 ) );": True,
    "echo implode( ', ', array( 'a', 'b' ) );": False, "echo implode( ', ', array( 'a', $b ) );": True,
    # htmlspecialchars / htmlentities escape quotes only with ENT_QUOTES
    "echo htmlspecialchars( $x );": True, "echo htmlspecialchars( $x, ENT_NOQUOTES );": True,
    "echo htmlspecialchars( $x, ENT_COMPAT );": True, "echo htmlspecialchars( $x, $flags );": True,
    "echo htmlspecialchars( $x, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8' );": False, "echo htmlentities( $x );": True,
    # Codex pass 23: wp_kses and esc_url policy arguments are checked when they are static
    "echo wp_kses( $raw, array( 'img' => array( 'src' => true, 'onerror' => true ) ) );": True,
    "echo wp_kses( $raw, array( 'a' => array( 'href' => true ) ), array( 'javascript' ) );": True,
    "echo wp_kses( $raw, array( 'a' => array( 'href' => true ) ), array( 'https' ) );": False,
    "echo wp_kses( $raw, array( 'a' => array( 'href' => true ) ) );": False, "echo wp_kses( $raw, self::svg_tags() );": False,
    "echo wp_kses( $raw, $allowed );": False, "echo wp_kses( $raw, $allowed, $protocols );": True,
    "echo wp_kses( $raw, array( 'a' => array( 'onclick' => true ) ) );": True,
    "echo '<a href=\"' . esc_url( $raw, array( 'javascript' ) ) . '\">';": True,
    "echo '<a href=\"' . esc_url( $raw, array( 'tel' ) ) . '\">';": False,
    "echo '<a href=\"' . esc_url( $raw, null ) . '\">';": False, "echo esc_url( $raw, $protocols );": True,
    "echo esc_url( $raw, array( 'mailto', 'tel' ) );": False, "echo esc_url( $raw, array( 'data' ) );": True,
    # Codex pass 22: wc_price prints its options array; static double-quoted sprintf format; explicit binary = false
    "echo wc_price( 1, [ 'price_format' => $raw ] );": True, "echo wc_price( 1234.5, [ 'decimal_separator' => $raw ] );": True,
    "echo wc_price( 1234.5, [ 'thousand_separator' => $raw ] );": True, "echo wc_price( $p );": False,
    "echo wc_price( $p, array( 'currency' => 'GBP' ) );": False, "echo wc_price( $p, $args );": True,
    "echo wc_price( $p, array( 'currency' => $c ) );": True, "echo wc_price( price: $p, args: $a );": True,
    "echo sprintf( \"%s\", esc_html( $title ) );": False, "echo sprintf( \"%s $x\", esc_html( $title ) );": True,
    "echo sprintf( \"%s\", $title );": True,
    "echo md5( $x, false );": False, "echo sha1( $x, false );": False, "echo hash( 'sha256', $x, false );": False,
    "echo md5( $x, FALSE );": False, "echo md5( $x, $bin );": True, "echo hash( 'sha256', $x, false, [] );": True,
    # Codex pass 21: the esc_url context is compared exactly; a literal array of attributes is static markup
    "echo esc_url( $url, null, 'DISPLAY' );": True, "echo esc_url( $url, null, $ctx );": True,
    "echo esc_url( $url, null, \"display\" );": False,
    "echo get_submit_button( 'Save', 'primary', 'submit', true, array( 'id' => 'save' ) );": False,
    "echo get_submit_button( 'Save', 'primary', 'submit', true, [ 'id' => 'save', 'class' => 'x' ] );": False,
    "echo get_submit_button( 'Save', 'primary', 'submit', true, array( 'id' => $id ) );": True,
    "echo get_submit_button( 'Save', 'primary', 'submit', true, array( $k => 'x' ) );": True,
    "echo get_submit_button( 'Save', 'primary', 'submit', true, array( 'id' => 'x' ) . $raw );": True,
    # Codex pass 20: keyword operators are rejected before assignment and ternary handling; a comment separates tokens;
    # esc_url's 'db' context and get_submit_button's attributes argument are not safe; sanitizers and counts are
    "print $x and $n += 1;": True, "print $x or $label = 'safe';": True, "print $x xor $n = 1;": True,
    "print $x and $n -= 1;": True, "print $x or $ok ? 'a' : 'b';": True, "print $x and $ok ? 'a' : 'b';": True,
    "print $x/**/or/**/1 + 1;": True, "print $x/**/and/**/1;": True, "print $x/**/xor/**/1 > 0;": True,
    "echo '<a href=\"' . esc_url( $url, null, 'db' ) . '\">';": True, "echo esc_url( $url );": False,
    "echo esc_url( $url, array( 'https' ) );": False, "echo esc_url( $url, null, 'display' );": False,
    "echo esc_url( url: $u, protocols: null, _context: 'db' );": True,
    "echo get_submit_button( 'Save', 'primary', 'submit', true, $raw );": True,
    "echo get_submit_button( 'Save', 'primary', 'submit', true );": False,
    "echo get_submit_button( 'Save', 'primary', 'submit', true, array( 'id' => 'x' ) );": False,
    "echo sanitize_key( $x );": False, "echo sanitize_html_class( $x );": False, "echo sanitize_hex_color( $c );": False,
    "echo sanitize_hex_color_no_hash( $c );": False, "echo get_user_count();": False, "echo get_blog_count();": False,
    "echo PHP_SAPI;": False, "echo \\PHP_INT_MAX;": False,
    # Codex pass 19: an assignment inside a ternary branch is a branch; judged by position of ? and the operator
    "echo $ok ? $raw : $n += 1;": True, "echo $ok ? $n += 1 : $raw;": True, "echo $ok ? $raw : $label = 'safe';": True,
    "echo $ok ? $raw : $label = esc_html( $title );": True, "echo $ok ? 'a' : $n += 1;": False,
    "echo $ok ? $n += 1 : 'b';": False, "echo $s .= $ok ? 'a' : 'b';": True, "echo $s = $ok ? 'a' : 'b';": False,
    "echo $ok ?? $n += 1;": True, "echo $x = $y ?? 'a';": True, "echo $x = $n ?? 1;": True,
    # Codex pass 18: assignment binds loosest; .= ??= &= |= ^= can print a held string
    "echo $x .= $n > 0;": True, "echo $x .= $a && $b;": True, "echo $x .= $ok ? 'yes' : 'no';": True,
    "echo $x ??= 'a';": True, "echo $x |= 1;": True, "echo $x = $raw;": True, "echo $label = esc_html( $title );": False,
    "echo $count = 1;": False, "echo $n += 1;": False, "echo $n -= 1;": False, "echo $n *= $m;": False,
    "echo $s = $ok ? 'a' : 'b';": False, "echo $s = $ok ? $raw : 'b';": True, "echo $a <= $b;": False, "echo $a == $b;": False,
    "echo $ok ? $x = 'a' : 'b';": False, "echo $ok ? $x = $raw : 'b';": True,
    "echo DIRECTORY_SEPARATOR;": False, "echo PHP_OS;": False, "echo dechex( $n );": False, "echo strspn( $x, 'abc' );": False,
    "echo is_file( $path );": False, "echo file_exists( $path );": False, "echo wp_verify_nonce( $n, 'action' );": False,
    # function names are case-insensitive and may be fully qualified (Codex pass 8)
    "echo NL2BR( esc_html( $x ) );": False, "echo \\nl2br( esc_html( $x ) );": False, "echo (INT) $n;": False,
    "echo ESC_HTML( $x );": False, "echo \\esc_html( $x );": False, "echo Esc_Sql( $x );": True,
    # PHP names may start with a byte from 0x7f up (Codex pass 7)
    'echo "$©";': True, 'echo "a {$é}";': True, 'echo "cost $5";': False, "echo (int) $©;": False,
    "echo 'it\\'s' . esc_html( $x );": False, "echo \"a\" ? 'x' : 'y';": False,
}


def echo_self_test() -> list:
    """The escaping gate's fixtures; returns the statements it judges wrongly."""
    wrong = []
    for stmt, flagged in ECHO_FIXTURES.items():
        if any(unescaped_echo(e) for _, e in echo_statements(stmt)) != flagged:
            wrong.append(stmt)
    return wrong
REMOTE_CALL = re.compile(r"\b(?:wp_remote_(?:get|post|request|head)|wp_safe_remote_(?:get|post|request|head)|curl_exec|file_get_contents\(\s*['\"]https?:)")
STATE_HOOK = re.compile(r"add_action\(\s*['\"](admin_post_[a-z0-9_]+|wp_ajax_(nopriv_)?[a-z0-9_]+)['\"]\s*,\s*(?:['\"]([a-z0-9_]+)['\"]|(static\s+)?function)", re.I)


def envato_gates(folder: Path, label: str, fn_prefixes: tuple, class_prefixes: tuple, report: dict, escaping: bool) -> None:
    """Static Envato gates (Codex r12 Z37): prefixes, no remote call at file scope (load), nonce + capability on
    state-changing handlers, and (plugin/child) every echo escaped or annotated."""
    errs = report["errors"]
    for p in sorted(folder.rglob("*.php")):
        rel = f"{label}/{p.relative_to(folder).as_posix()}"
        if "/languages/" in rel:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        for n, line in enumerate(lines, 1):
            m = re.match(r"^function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", line)
            # The theme's relocated files (includes/theme-*.php) keep the theme's own theme2exsel_ API names.
            allowed = fn_prefixes + (("theme2exsel_",) if "/includes/theme-" in rel else ())
            if m and not m.group(1).startswith(allowed):
                errs.append(f"unprefixed function {m.group(1)}: {rel}:{n}")
            m = re.match(r"^(?:final\s+|abstract\s+)?class\s+([A-Za-z_][A-Za-z0-9_]*)", line)
            if m and not m.group(1).startswith(class_prefixes):
                errs.append(f"unprefixed class {m.group(1)}: {rel}:{n}")
            if not line.startswith((" ", "\t")) and REMOTE_CALL.search(line):
                errs.append(f"remote call at file scope (runs on load): {rel}:{n}")
        if escaping:
            for n, expr in echo_statements(text):
                if not unescaped_echo(expr):
                    continue
                if "phpcs:ignore WordPress.Security.EscapeOutput" in lines[n - 1] or (n > 1 and "phpcs:ignore" in lines[n - 2]):
                    continue
                errs.append(f"unescaped echo: {rel}:{n}: echo {expr[:80]}")
        public_actions = set(re.findall(r"['\"](?:admin_post|wp_ajax)_nopriv_([a-z0-9_]+)['\"]", text, re.I))
        for m in STATE_HOOK.finditer(text):
            hook, nopriv, named = m.group(1), m.group(2), m.group(3)
            action = re.sub(r"^(?:admin_post_|wp_ajax_)(?:nopriv_)?", "", hook)
            public = bool(nopriv) or hook.startswith(("admin_post_nopriv_", "wp_ajax_nopriv_")) or action in public_actions
            if named:
                fm = re.search(r"function\s+" + re.escape(named) + r"\s*\([^)]*\)\s*\{(.*?)\n\}", text, re.S)
                body = fm.group(1) if fm else ""
            else:
                body = text[m.end(): m.end() + 4000]
            if not re.search(r"check_admin_referer|wp_verify_nonce|check_ajax_referer", body):
                errs.append(f"state-changing handler without nonce check ({hook}): {rel}")
            # A form open to signed-out visitors (registered for nopriv too) needs a nonce, not a capability.
            if not public and "current_user_can" not in body and "theme2exsel_core_cap" not in body:
                errs.append(f"state-changing handler without capability check ({hook}): {rel}")


def checks(folder: Path, domain: str, label: str, report: dict) -> None:
    errs, warns = report["errors"], report["warnings"]
    for p in sorted(folder.rglob("*")):
        if not p.is_file():
            continue
        rel = f"{label}/{p.relative_to(folder).as_posix()}"
        ext = p.suffix.lower().lstrip(".")
        if ext not in {"php", "css", "js", "txt", "json", "html", "md"}:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if ext == "php":
            r = subprocess.run([str(PHP), "-l", str(p)], capture_output=True)
            if r.returncode != 0:
                errs.append(f"php -l: {rel}: {r.stdout.decode('utf-8', 'replace').strip()[:200]}")
            if not text.lstrip().startswith("<?php"):
                warns.append(f"no opening <?php tag first: {rel}")
            if "defined( 'ABSPATH' )" not in text and "WP_UNINSTALL_PLUGIN" not in text and p.parent.name not in {"woocommerce", "template-parts", "languages"} and p.name not in {"index.php"}:
                if not re.search(r"get_header\(|get_footer\(|get_template_part\(", text):
                    warns.append(f"no ABSPATH guard: {rel}")
            if FORBIDDEN.search(strip_comments(text, "php")):
                errs.append(f"forbidden function: {rel}")
            for m in TEXTDOMAIN_CALL.finditer(text):
                args = m.group(1)
                doms = re.findall(r"['\"]([a-z0-9-]+)['\"]\s*$", args.strip())
                if doms and doms[-1] not in {domain, "woocommerce", "default"}:   # any wrong domain (Codex r12 Z37)
                    errs.append(f"text domain {doms[-1]!r} in {rel}")
        if p.name in BRAND_ALLOWED_FILES or ext in {"md", "txt"} and p.name != "readme.txt":
            continue
        code = strip_comments(text, ext if ext in {"php", "css", "js"} else "none")
        # Legacy CSS class kept styled so content saved by theme 1.x keeps its look (renamed t2x-surface in 2.0).
        code = code.replace("is-style-exsel-surface", "is-style-legacy-surface")
        for m in BRAND.finditer(code):
            line = code[: m.start()].count("\n") + 1
            errs.append(f"brand string {m.group(0)!r}: {rel}:{line}")
            break
        if BRAND.search(text) and not BRAND.search(code):
            warns.append(f"brand word in comments only: {rel}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--theme", type=Path, default=DEFAULT_THEME)
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    ap.add_argument("--self-test", action="store_true", help="run the escaping gate's fixtures only")
    a = ap.parse_args()

    # The escaping gate proves itself on its fixtures on every run; a gate that misjudges one fails the package.
    wrong = echo_self_test()
    if a.self_test:
        print(json.dumps({"echo_fixtures": len(ECHO_FIXTURES), "wrong": wrong}))
        return 1 if wrong else 0

    report: dict = {"errors": [f"escaping gate fixture misjudged: {w}" for w in wrong], "warnings": [], "relocated": [],
                    "excluded": sorted(EXCLUDE_FROM_THEME)}
    out = a.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    work = Path(tempfile.mkdtemp(prefix="t2x-pkg-"))
    try:
        theme_dst = work / "theme2exsel"
        plugin_dst = work / "theme2exsel-core"
        child_dst = work / "theme2exsel-child"
        report["theme_files"] = len(copy_tree(a.theme, theme_dst, EXCLUDE_FROM_THEME))
        report["plugin_files"] = len(copy_tree(ROOT / "plugin" / "theme2exsel-core", plugin_dst))
        report["child_files"] = len(copy_tree(ROOT / "child" / "theme2exsel-child", child_dst))

        # Sale-package overrides (e.g. screenshot.png rendered from the demo store by build/shots.py).
        overrides = ROOT / "theme-overrides"
        if overrides.exists():
            report["overrides"] = copy_tree(overrides, theme_dst)
        functions = (theme_dst / "functions.php").read_text(encoding="utf-8")
        for src_rel, dst_rel in RELOCATE.items():
            src = theme_dst / src_rel
            # The theme must load the file only when present and not already loaded by the plugin: the file is
            # listed in functions.php's sentinel map, which is guarded by function_exists() and file_exists().
            conditional = (f"'{src_rel}'" in functions and "function_exists( $theme2exsel_sentinel )" in functions
                           and "file_exists( THEME2EXSEL_DIR . '/' . $theme2exsel_file )" in functions)
            if src.exists() and conditional:
                (plugin_dst / dst_rel).parent.mkdir(parents=True, exist_ok=True)
                body = src.read_text(encoding="utf-8").replace("'theme2exsel'", "'theme2exsel-core'")
                (plugin_dst / dst_rel).write_text(body, encoding="utf-8", newline="\n")
                src.unlink()
                report["relocated"].append(f"{src_rel} -> plugin/{dst_rel}")
            elif src.exists():
                report["warnings"].append(f"not relocated (theme loads {src_rel} unconditionally): stays in theme")

        version = theme_version(theme_dst / "style.css")
        report["version"] = version
        checks(theme_dst, "theme2exsel", "theme", report)
        checks(plugin_dst, "theme2exsel-core", "plugin", report)
        checks(child_dst, "theme2exsel-child", "child", report)
        envato_gates(plugin_dst, "plugin", ("theme2exsel_core_", "t2xc_"), ("Theme2exsel_Core", "T2xc"), report, escaping=True)
        envato_gates(child_dst, "child", ("theme2exsel_child_",), ("Theme2exsel_Child",), report, escaping=True)
        # The theme's escaping is gated by its own builder (prototype/scripts/package_theme.py); here: the rest.
        envato_gates(theme_dst, "theme", ("theme2exsel_",), ("Theme2exsel",), report, escaping=False)
        for rel, label in (("theme2exsel-core.php", "plugin"), ("readme.txt", "plugin")):
            if not re.search(r"(?im)^\s*\*?\s*License:\s*(?:GPL|GNU General Public License)", (plugin_dst / rel).read_text(encoding="utf-8", errors="replace")):
                report["errors"].append(f"licence header missing: {label}/{rel}")
        for folder, label in ((theme_dst, "theme"), (child_dst, "child")):
            if not re.search(r"(?im)^\s*License:\s*(?:GPL|GNU General Public License)", (folder / "style.css").read_text(encoding="utf-8", errors="replace")):
                report["errors"].append(f"licence header missing: {label}/style.css")

        hashes = {}
        hashes["theme2exsel-core.zip"] = zip_dir(plugin_dst, out / "theme2exsel-core.zip", "theme2exsel-core")
        (theme_dst / "plugins").mkdir(exist_ok=True)
        shutil.copy2(out / "theme2exsel-core.zip", theme_dst / "plugins" / "theme2exsel-core.zip")
        hashes["theme2exsel.zip"] = zip_dir(theme_dst, out / "theme2exsel.zip", "theme2exsel")
        hashes["theme2exsel-child.zip"] = zip_dir(child_dst, out / "theme2exsel-child.zip", "theme2exsel-child")

        bundle = out / f"theme2exsel-envato-{version}.zip"
        with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.write(out / "theme2exsel.zip", "theme2exsel/Theme/theme2exsel.zip")
            z.write(out / "theme2exsel-child.zip", "theme2exsel/Theme/theme2exsel-child.zip")
            z.write(out / "theme2exsel-core.zip", "theme2exsel/Plugins/theme2exsel-core.zip")
            for sub, arc in (("docs/documentation", "Documentation"), ("licensing", "Licensing"), ("demo", "Demo")):
                base = ROOT / sub
                if base.exists():
                    for p in sorted(base.rglob("*")):
                        if p.is_file():
                            z.write(p, f"theme2exsel/{arc}/{p.relative_to(base).as_posix()}")
                else:
                    report["warnings"].append(f"missing {sub}/ (bundle has no {arc} folder)")
        hashes[bundle.name] = hashlib.sha256(bundle.read_bytes()).hexdigest()
        report["zips"] = {k: {"sha256": v, "bytes": (out / k).stat().st_size} for k, v in hashes.items()}
    finally:
        shutil.rmtree(work, ignore_errors=True)

    (out / "package_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8", newline="\n")
    status = "FAIL" if report["errors"] else "PASS"
    print(json.dumps({"status": status, "version": report.get("version"), "errors": len(report["errors"]), "warnings": len(report["warnings"]), "relocated": len(report["relocated"]), "report": str(out / "package_report.json")}))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
