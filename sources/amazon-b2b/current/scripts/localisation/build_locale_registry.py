"""Build the theme locale registry from policy data plus Babel/CLDR.

The only hand-maintained rows live in ``locale_registry_source.py``. This builder derives
number, currency, date and time formats from Babel, enriches rows with read-only translation
coverage from translate.wordpress.org, and atomically writes runtime PHP plus the JSON mirror.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

try:
    from babel import Locale
    from babel.dates import get_date_format, get_time_format
    from babel.numbers import (
        get_currency_precision,
        get_currency_symbol,
        get_decimal_symbol,
        get_group_symbol,
    )
except ImportError as exc:
    raise SystemExit("Babel is required: C:/Python314/python.exe -m pip install babel") from exc

from locale_registry_source import LOCALE_SPECS, legal_page_placeholders, legal_review_page_paths, price_presentation

ROOT = Path(__file__).resolve().parents[2]
THEME = ROOT / "roadmap" / "phase2" / "amazon_own" / "theme2exsel"
PHP_DEST = THEME / "inc" / "locale-registry.php"
JSON_DEST = THEME / "docs" / "locale-registry.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128 Safari/537.36 theme2exsel-build/1.2"
CHECKED_ON = "2026-09-25"


def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(path)


def fetch_project_stats(project: str) -> dict[str, dict]:
    url = f"https://translate.wordpress.org/api/projects/{project.strip('/')}"
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=45) as response:  # noqa: S310 - fixed trusted host
        payload = json.load(response)
    return {
        str(row.get("wp_locale")): {
            "percent_translated": int(row.get("percent_translated") or 0),
            "translated": int(row.get("current_count") or 0),
            "total": int(row.get("all_count") or 0),
        }
        for row in payload.get("translation_sets", [])
        if row.get("wp_locale")
    }


def translation_coverage(offline: bool) -> tuple[dict[str, dict], dict[str, dict], str]:
    if offline:
        return {}, {}, "unverified_offline"
    try:
        return fetch_project_stats("wp/dev/"), fetch_project_stats("wp-plugins/woocommerce/stable/"), "verified"
    except Exception as exc:  # noqa: BLE001 - an offline check is explicitly represented
        print(f"availability warning: {type(exc).__name__}: {exc}", file=sys.stderr)
        return {}, {}, "unverified"


def currency_position(pattern: str) -> str:
    positive = pattern.split(";", 1)[0]
    currency_i = positive.find("¤")
    number_positions = [i for i, char in enumerate(positive) if char in "#0@"]
    if currency_i < 0 or not number_positions:
        return "before"
    if currency_i < min(number_positions):
        gap = positive[currency_i + 1 : min(number_positions)]
        return "before_space" if any(char.isspace() for char in gap) else "before"
    gap = positive[max(number_positions) + 1 : currency_i]
    return "after_space" if any(char.isspace() for char in gap) else "after"


def cldr_to_wp(pattern: str, *, time: bool = False) -> str:
    """Translate the CLDR medium/short pattern subset into WordPress/PHP tokens."""
    token_map = {
        "y": "Y", "yy": "Y", "yyy": "Y", "yyyy": "Y",
        "M": "n", "MM": "m", "MMM": "M", "MMMM": "F", "MMMMM": "M",
        "d": "j", "dd": "d", "E": "D", "EE": "D", "EEE": "D", "EEEE": "l",
        "H": "G", "HH": "H", "h": "g", "hh": "h", "m": "i", "mm": "i",
        "s": "s", "ss": "s", "a": "A",
    }
    out: list[str] = []
    i = 0
    quoted = False
    while i < len(pattern):
        char = pattern[i]
        if char == "'":
            if i + 1 < len(pattern) and pattern[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            quoted = not quoted
            i += 1
            continue
        if not quoted and char.isalpha():
            j = i + 1
            while j < len(pattern) and pattern[j] == char:
                j += 1
            out.append(token_map.get(pattern[i:j], ""))
            i = j
            continue
        out.append("\\" + char if char.isalpha() else char)
        i += 1
    value = "".join(out).strip()
    return value or ("H:i" if time else "Y-m-d")


def row_for(spec, core: dict[str, dict], woo: dict[str, dict], state: str) -> dict:
    locale = Locale.parse(spec.cldr_locale)
    pattern = str(locale.currency_formats["standard"].pattern)
    decimals = spec.currency_decimals if spec.currency_decimals is not None else int(get_currency_precision(spec.currency))
    core_row = core.get(spec.wp_locale)
    woo_row = woo.get(spec.wp_locale)
    availability_state = state if core_row or woo_row else ("unverified" if state == "verified" else state)
    return {
        "hreflang": spec.hreflang,
        "slug": spec.slug,
        "wp_locale": spec.wp_locale,
        "cldr_locale": spec.cldr_locale,
        "default_destination": spec.destination,
        "currency": spec.currency,
        "currency_symbol": get_currency_symbol(spec.currency, locale=locale),
        "currency_pattern": pattern,
        "currency_decimals": decimals,
        "number_format": {
            "thousand": get_group_symbol(locale=locale),
            "decimal": get_decimal_symbol(locale=locale),
            "currency_position": currency_position(pattern),
            "decimals": decimals,
        },
        "date_format": cldr_to_wp(str(get_date_format("medium", locale=locale))),
        "time_format": cldr_to_wp(str(get_time_format("short", locale=locale)), time=True),
        "plural_forms": spec.plural_forms,
        "nplurals": spec.nplurals,
        "register": {"tone": spec.register_tone, "pronoun": spec.pronoun},
        "price_presentation": price_presentation(spec.destination),
        "legal_pages": legal_page_placeholders(spec),
        "legal_review_pages": legal_review_page_paths(spec),
        "legal_schedule_approval": "no_approval_evidenced",
        "gate_lexicon_key": spec.wp_locale,
        "assistant_keyword_key": spec.wp_locale,
        "language_packs": {
            "status": availability_state,
            "checked_on": CHECKED_ON,
            "wordpress_core": core_row,
            "woocommerce": woo_row,
        },
        "launch_state": spec.launch_state,
        "note": spec.note,
    }


PHP_TEMPLATE = r'''<?php
/**
 * Generated locale registry. Source: scripts/localisation/locale_registry_source.py.
 * Rebuild: C:/Python314/python.exe scripts/localisation/build_locale_registry.py
 * Do not hand-edit this file.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

function theme2exsel_locale_registry_json() {
	return <<<'LOCALE_REGISTRY_JSON'
__JSON__
LOCALE_REGISTRY_JSON;
}

function theme2exsel_locale_default_key() {
	return 'en_GB';
}

function theme2exsel_locale_registry() {
	static $rows = null;
	if ( null === $rows ) {
		$decoded = json_decode( theme2exsel_locale_registry_json(), true );
		$rows = is_array( $decoded ) && JSON_ERROR_NONE === json_last_error() ? $decoded : array();
	}
	return $rows;
}

function theme2exsel_locale_key_from_code( $code ) {
	$norm = strtolower( str_replace( '-', '_', (string) $code ) );
	foreach ( theme2exsel_locale_registry() as $key => $row ) {
		foreach ( array( $key, $row['slug'], $row['hreflang'], $row['wp_locale'] ) as $alias ) {
			if ( strtolower( str_replace( '-', '_', (string) $alias ) ) === $norm ) {
				return $key;
			}
		}
	}
	return '';
}

function theme2exsel_locale_current() {
	$code = '';
	// The URL is the sole language authority. Resolve every registry slug here before
	// consulting the older region layer, whose locale table intentionally covers only the
	// original storefront languages and would otherwise collapse /pl/ or /en-ie/ to default.
	$path  = theme2exsel_locale_current_path();
	$slugs = array();
	foreach ( theme2exsel_locale_registry() as $row ) {
		$slugs[] = (string) $row['slug'];
	}
	usort( $slugs, function ( $a, $b ) { return strlen( $b ) - strlen( $a ); } );
	foreach ( $slugs as $slug ) {
		if ( preg_match( '#^/' . preg_quote( $slug, '#' ) . '(?:/|$)#', $path ) ) {
			$code = $slug;
			break;
		}
	}
	if ( '' === $code && function_exists( 'pll_current_language' ) ) {
		$pll = pll_current_language( 'slug' );
		$code = is_string( $pll ) ? $pll : '';
	}
	if ( '' === $code && function_exists( 'ff_region_locale_from_request' ) ) {
		$code = (string) ff_region_locale_from_request();
	}
	$key = '' !== $code ? theme2exsel_locale_key_from_code( $code ) : '';
	return '' !== $key ? $key : theme2exsel_locale_default_key();
}

function theme2exsel_locale_row( $locale = null ) {
	$registry = theme2exsel_locale_registry();
	$key = null === $locale ? theme2exsel_locale_current() : ( isset( $registry[ $locale ] ) ? $locale : theme2exsel_locale_key_from_code( (string) $locale ) );
	$row = isset( $registry[ $key ] ) ? $registry[ $key ] : $registry[ theme2exsel_locale_default_key() ];
	return (array) apply_filters( 'theme2exsel_locale_row', $row, $key, $locale );
}

function theme2exsel_default_destination( $locale = null ) {
	$row = theme2exsel_locale_row( $locale );
	return (string) apply_filters( 'theme2exsel_default_destination', $row['default_destination'], $row, $locale );
}

function theme2exsel_price_format_args( $locale = null ) {
	$row = theme2exsel_locale_row( $locale );
	return (array) apply_filters( 'theme2exsel_price_format_args', $row['number_format'], $row, $locale );
}

function theme2exsel_locale_date_format( $locale = null ) {
	$row = theme2exsel_locale_row( $locale );
	return (string) $row['date_format'];
}
function theme2exsel_locale_time_format( $locale = null ) {
	$row = theme2exsel_locale_row( $locale );
	return (string) $row['time_format'];
}
function theme2exsel_locale_option_date_format( $format ) {
	return function_exists( 'is_admin' ) && is_admin() ? $format : theme2exsel_locale_date_format();
}
function theme2exsel_locale_option_time_format( $format ) {
	return function_exists( 'is_admin' ) && is_admin() ? $format : theme2exsel_locale_time_format();
}
add_filter( 'option_date_format', 'theme2exsel_locale_option_date_format', 20 );
add_filter( 'option_time_format', 'theme2exsel_locale_option_time_format', 20 );

function theme2exsel_locale_current_path() {
	// filter_input reads the HTTP request at the PHP boundary. The path is only
	// compared with fixed locale slugs and is escaped before any URL is printed.
	$uri = filter_input( INPUT_SERVER, 'REQUEST_URI', FILTER_UNSAFE_RAW );
	if ( is_string( $uri ) && '' !== $uri ) {
		$path = parse_url( wp_unslash( $uri ), PHP_URL_PATH );
		if ( is_string( $path ) && '' !== $path ) {
			return $path;
		}
	}
	// WP-CLI, cron and test harnesses have no HTTP input. WordPress's parsed
	// request preserves the locale prefix and has no query string.
	global $wp;
	$request = $wp && isset( $wp->request ) ? (string) $wp->request : '';
	return '/' . ltrim( $request, '/' );
}

function theme2exsel_locale_path_without_prefix() {
	$path = theme2exsel_locale_current_path();
	$slugs = array();
	foreach ( theme2exsel_locale_registry() as $row ) {
		$slugs[] = (string) $row['slug'];
	}
	usort( $slugs, function ( $a, $b ) { return strlen( $b ) - strlen( $a ); } );
	foreach ( $slugs as $slug ) {
		if ( preg_match( '#^/' . preg_quote( $slug, '#' ) . '(/.*|)$#', $path, $match ) ) {
			return '' !== $match[1] ? $match[1] : '/';
		}
	}
	return $path;
}

function theme2exsel_locale_hreflang_urls() {
	// /uk/ is a dedicated country landing page. It shares the home translation set,
	// rather than having matching /nl/uk/ and /de/uk/ pages.
	$is_uk_home = '/uk' === untrailingslashit( theme2exsel_locale_current_path() );
	$bare = $is_uk_home ? '/' : theme2exsel_locale_path_without_prefix();
	$default = theme2exsel_locale_default_key();
	$urls = array();
	foreach ( theme2exsel_locale_registry() as $key => $row ) {
		$urls[ (string) $row['hreflang'] ] = $key === $default ? home_url( $is_uk_home ? '/uk/' : $bare ) : home_url( '/' . $row['slug'] . $bare );
	}
	return array( 'x-default' => home_url( $bare ) ) + $urls;
}

function theme2exsel_locale_hreflang_tags() {
	// Polylang emits the normal translation set. Its /uk/ country landing page is
	// outside that set, so supply that page's home alternates here.
	if ( function_exists( 'pll_languages_list' ) && '/uk' !== untrailingslashit( theme2exsel_locale_current_path() ) ) {
		return;
	}
	foreach ( theme2exsel_locale_hreflang_urls() as $hreflang => $url ) {
		echo '<link rel="alternate" hreflang="' . esc_attr( $hreflang ) . '" href="' . esc_url( $url ) . '">' . "\n";
	}
}
add_action( 'wp_head', 'theme2exsel_locale_hreflang_tags', 6 );
'''


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="do not query translate.wordpress.org")
    args = parser.parse_args(argv)
    core, woo, state = translation_coverage(args.offline)
    previous = json.loads(JSON_DEST.read_text(encoding="utf-8")) if args.offline and JSON_DEST.exists() else {}
    registry = {spec.wp_locale: row_for(spec, core, woo, state) for spec in LOCALE_SPECS}
    if args.offline:
        for key, row in registry.items():
            if key in previous and "language_packs" in previous[key]:
                row["language_packs"] = previous[key]["language_packs"]
    json_text = json.dumps(registry, ensure_ascii=False, indent=2) + "\n"
    php_text = PHP_TEMPLATE.replace("__JSON__", json.dumps(registry, ensure_ascii=False, indent="\t"))
    atomic_text(JSON_DEST, json_text)
    atomic_text(PHP_DEST, php_text)
    print(
        f"[registry] rows={len(registry)} availability={state} "
        f"json={JSON_DEST.relative_to(ROOT).as_posix()} php={PHP_DEST.relative_to(ROOT).as_posix()}"
    )
    print("[registry-locales] " + ",".join(registry))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
