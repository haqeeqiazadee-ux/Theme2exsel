"""Static regression gates for the region/language/currency bootstrap (S0R-b).

These are the STATIC half of the gate. The executable half lives in
tests/test_region_bootstrap_behavior.py, which runs a real PHP interpreter over
this module. The two are not redundant: a ban ("no REMOTE_ADDR", "no payment
symbol", "no conversion arithmetic") is provable by reading and is NOT provable
by executing a handful of cases. These gates are about DIRECTION OF FAILURE:
every check corresponds to a way ff-amz-region.php could keep rendering and
still be wrong — leaking a network address, letting a location guess outrank a
confirmed choice, inventing a converted price, exploding the public cache, or
quietly acquiring an opinion about payment.

Rows that are only observable at runtime (R-09/R-10 session semantics, the
cache-poison matrix, every currency-render assertion) are proved in the
behaviour file; here they appear only as structural preconditions.
"""

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
THEME = REPO / "roadmap" / "phase2" / "amazon_own"
REGION = THEME / "ff-amz-region.php"
SRC = REGION.read_text(encoding="utf-8")
FUNCTIONS = (THEME / "functions.php").read_text(encoding="utf-8")

CONTRACT = json.loads(
    (REPO / "config" / "exsel_region_contract.json").read_text(encoding="utf-8")
)


def _block(name: str) -> str:
    """Body of a named PHP function, up to the next top-level function guard."""
    start = SRC.index(f"function {name}(")
    nxt = SRC.find("\nif ( ! function_exists(", start)
    return SRC[start:nxt if nxt != -1 else len(SRC)]


def _code_only(text: str) -> str:
    """Source with comments stripped, for checks that are about CALLS."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"^\s*//.*$", "", text, flags=re.M)


# ---------------------------------------------------------------------------
# Precedence: the whole feature is an ordering claim.
# ---------------------------------------------------------------------------

def test_resolver_encodes_all_five_contract_ranks_in_contract_order():
    """Rank order is the contract. If a reader has to guess which signal wins,
    the file has already failed."""
    body = _block("ff_region_resolve")
    expected = [entry["source"] for entry in sorted(CONTRACT["precedence"], key=lambda e: e["rank"])]
    assert expected == [
        "signed_in_account_preference",
        "explicit_current_session_choice",
        "confirmed_guest_preference",
        "edge_ip_hint_plus_accept_language",
        "neutral_fallback",
    ]
    # Ranks 1-4 are decided in the resolver; rank 5 is the terminal branch of
    # the hint evaluator the resolver tail-calls, so it is checked there.
    positions = [body.index(f"Rank {i} - {src}") for i, src in enumerate(expected[:4], start=1)]
    assert positions == sorted(positions), "rank comments are out of contract order"
    assert "Rank 5 - neutral_fallback" in _block("ff_region_hint_bundle")


def test_account_outranks_session_outranks_guest_outranks_hint():
    """Checked on the CALLS, not the comments: the reader functions must be
    consulted in precedence order and each must return before the next. Rank
    4 is a suggestion (schema 1.2), so the resolver must not call the hint
    evaluator at all - the terminal branch is the neutral bundle."""
    body = _code_only(_block("ff_region_resolve"))
    order = [
        body.index("ff_region_account_preference()"),
        body.index("ff_region_session_override()"),
        body.index("ff_region_guest_cookie()"),
        body.index("return ff_region_bundle( '', 'neutral_fallback', 'no_hint' );"),
    ]
    assert order == sorted(order)
    assert "ff_region_hint_bundle()" not in body, "the edge hint must never reach the rendered bundle"
    # Each higher rank exits before the next is read.
    for marker in ("$account", "$session", "$guest"):
        seg = body[body.index(f"if ( {marker} ) {{"):]
        assert "return ff_region_bundle(" in seg.split("}", 1)[0] or "return ff_region_bundle(" in seg[:400]

def test_r08_travel_case_guest_cookie_branch_precedes_edge_hint_branch():
    """R-08: confirmed cookie + different network location => cookie wins. In
    schema 1.2 the hint cannot win at all: it is not read by the resolver."""
    body = _code_only(_block("ff_region_resolve"))
    assert "ff_region_guest_cookie()" in body
    assert "ff_region_hint_bundle()" not in body
    assert "ff_region_edge_hint_country(" not in body

def test_r05_conflict_reason_code_exists_and_leans_neutral():
    """R-05: VPN exit country disagreeing with the browser locale must produce
    the conflict code at low confidence, not a confident wrong market."""
    body = _block("ff_region_hint_bundle")
    assert "edge_hint_language_conflict" in body
    assert re.search(
        r"if \( 'edge_hint_language_conflict' === \$reason \) \{\s*return ff_region_bundle\( ''",
        body,
    ), "a conflicting hint must resolve to an honest unknown, not pick a side"
    assert CONTRACT["confidence_rules"]["edge_hint_language_conflict"] == "low"
    conf = _block("ff_region_confidence_for_reason")
    assert "'edge_hint_language_conflict' => 'low'" in conf


def test_r06_missing_country_header_yields_neutral_and_invents_nothing():
    """R-06: privacy relay / carrier NAT means no header at all. Neutral
    fallback plus a visible selector; no invented location."""
    body = _block("ff_region_hint_bundle")
    assert "Rank 5 - neutral_fallback" in body
    # S0RB-R2: the neutral bundle carries country '', never a defaulted 'GB'.
    assert "return ff_region_bundle( '', 'neutral_fallback', 'no_hint' );" in body
    assert "ff_region_bundle( 'GB'" not in SRC, "no branch may default a visitor to GB"


def test_r09_r10_session_override_never_writes_the_account_record():
    """R-09/R-10 structural precondition: the session branch of the handler
    touches only session storage. Actual persistence across a revisit is
    runtime-verified-later (needs a live WP session)."""
    body = _code_only(_block("ff_region_handle_set"))
    session_branch = body[body.index("if ( 'session' === $mode ) {"):]
    assert "update_user_meta" not in session_branch
    assert "update_user_meta" not in body, "no write path may mutate the stored account preference"
    assert "WC()->session->set( 'exsel_region_session', $blob );" in session_branch
    assert "ff_region_set_cookie( 'exsel_region_session', $blob, 0 );" in session_branch


def test_every_emitted_reason_code_is_contract_vocabulary():
    declared = set(re.findall(r"'([a-z_]+)',", _block("ff_region_reason_codes")))
    assert declared == set(CONTRACT["reason_codes"])
    # The bundle builder refuses anything outside the list rather than passing
    # a novel code through to analytics or a template.
    assert "if ( ! in_array( $reason, ff_region_reason_codes(), true ) ) { $reason = 'no_hint'; }" in _block(
        "ff_region_bundle"
    )


def test_confidence_mapping_matches_the_contract_exactly():
    body = _block("ff_region_confidence_for_reason")
    for reason, level in CONTRACT["confidence_rules"].items():
        assert re.search(rf"'{reason}'\s*=>\s*'{level}'", body), f"{reason} must map to {level}"
    assert set(CONTRACT["confidence_levels"]) >= set(CONTRACT["confidence_rules"].values())


# ---------------------------------------------------------------------------
# Privacy: the constraints that make an IP hint acceptable at all.
# ---------------------------------------------------------------------------

def test_raw_network_address_is_never_read_anywhere_in_the_file():
    """Whole-file scan, comments included. The docblock deliberately describes
    the ban in prose so that the literal tokens can be banned outright — a
    comment mentioning the symbol is how the ban gets re-introduced later."""
    for banned in ("REMOTE_ADDR", "X-Forwarded-For", "HTTP_X_FORWARDED_FOR", "HTTP_CLIENT_IP"):
        assert banned not in SRC, f"{banned} must not appear in the region module"


def test_no_network_call_can_happen_during_resolution():
    """R-07 by construction: with no lookup there is no lookup timeout. The
    render-budget observation itself is runtime-verified-later."""
    for banned in ("wp_remote_get", "wp_remote_post", "wp_remote_request", "curl_init", "file_get_contents("):
        assert banned not in SRC, f"{banned} would reintroduce a lookup latency path"


def test_only_the_three_contract_approved_edge_sources_are_read():
    body = _block("ff_region_edge_hint_country")
    read = set(re.findall(r"'(HTTP_[A-Z_]+|GEOIP_[A-Z_]+)'", body))
    assert read == {"HTTP_CF_IPCOUNTRY", "GEOIP_COUNTRY_CODE", "HTTP_X_GEO_COUNTRY"}
    # Cross-check the contract's own allow list is what we transcribed.
    assert CONTRACT["edge_hint"]["allowed_server_sources"] == ["CF-IPCountry", "GEOIP_COUNTRY_CODE", "X-Geo-Country"]
    server_reads = set(re.findall(r"\$_SERVER\[\s*'([A-Z_]+)'", SRC)) | set(
        re.findall(r"\$_SERVER\[\s*\$key\s*\]", SRC) and []
    )
    # REQUEST_URI is read for the URL locale only (never a location input).
    assert server_reads <= {
        "HTTP_CF_IPCOUNTRY", "GEOIP_COUNTRY_CODE", "HTTP_X_GEO_COUNTRY", "HTTP_ACCEPT_LANGUAGE", "REQUEST_URI",
    }
    uri_readers = [
        name for name in re.findall(r"\n\tfunction (ff_region_\w+)\(", SRC)
        if "'REQUEST_URI'" in _block(name)
    ]
    assert uri_readers == ["ff_region_locale_from_request"]


def test_stored_blob_carries_only_the_contract_fields_and_no_language():
    body = _block("ff_region_cookie_payload")
    written = re.findall(r"'([a-z_]+)'\s*=>", body)
    assert written == CONTRACT["guest_cookie"]["fields"]
    assert "language" not in CONTRACT["guest_cookie"]["fields"]
    assert CONTRACT["guest_cookie"]["legacy_ignored_fields"] == ["language"]
    reader = _code_only(_block("ff_region_read_preference_blob"))
    assert "'language'" not in reader, "a legacy language field must not even be read"


def test_forbidden_cookie_fields_appear_nowhere_in_the_module():
    """ip / remote_addr / user_id / email / session_id must not be writable
    into the preference record, and the surest gate is that the quoted keys do
    not exist in the file at all."""
    for field in CONTRACT["guest_cookie"]["forbidden_fields"]:
        assert f"'{field}'" not in SRC, f"forbidden preference field {field} present"


def test_guest_cookie_name_and_attributes_match_the_contract():
    assert CONTRACT["guest_cookie"]["name"] == "exsel_region_v1"
    assert "ff_region_set_cookie( 'exsel_region_v1', $blob, 180 );" in SRC
    setter = _block("ff_region_set_cookie")
    assert "'samesite' => 'Lax'" in setter
    assert "'path'     => '/'" in setter
    assert "'httponly' => true" in setter
    assert "$days * DAY_IN_SECONDS" in setter


def test_the_confirmed_cookie_is_only_written_by_the_nonce_checked_handler():
    """Contract: set ONLY after explicit confirmation. Any other writer would
    make the banner a tracker."""
    writers = [m.start() for m in re.finditer(r"ff_region_set_cookie\( 'exsel_region_v1'", SRC)]
    assert len(writers) == 1
    handler = _block("ff_region_handle_set")
    assert SRC.index("function ff_region_handle_set(") < writers[0] < SRC.index("function ff_region_handle_set(") + len(handler)


def test_r14_suggestion_works_without_any_storage():
    """R-14: consent denied. Resolution must be readable-only — the resolver
    itself never sets a cookie or writes user meta."""
    body = _code_only(_block("ff_region_resolve"))
    for writer in ("ff_region_set_cookie", "setcookie", "update_user_meta", "update_option"):
        assert writer not in body


# ---------------------------------------------------------------------------
# Payment isolation: region display is not allowed an opinion.
# ---------------------------------------------------------------------------

def test_region_module_has_no_contact_with_the_payment_layer():
    for banned in (
        "woocommerce_available_payment_gateways",
        "ff_pod_",
        "ff_prepaid_",
        "ff_country_policy_",
        "payment_gateways",
    ):
        assert banned not in SRC, f"{banned} must not appear in a display-only module"
    assert CONTRACT["currency_policy"]["display_never_gates_payment"].startswith(
        "A display currency or region choice never adds"
    )


def test_region_include_is_wired_after_the_country_policy_include():
    """Load order encodes the dependency direction: money-critical geography is
    settled before anything cosmetic reasons about a region."""
    assert "/ff-amz-region.php" in FUNCTIONS
    assert "! function_exists('ff_region_resolve')" in FUNCTIONS
    assert "file_exists( get_stylesheet_directory() . '/ff-amz-region.php' )" in FUNCTIONS
    assert FUNCTIONS.index("/ff-amz-country-policy.php") < FUNCTIONS.index("/ff-amz-region.php")


# ---------------------------------------------------------------------------
# Currency: configured display support and fail-closed unknown codes.
# ---------------------------------------------------------------------------

def test_huf_uses_whole_forints_in_the_region_contract():
    assert CONTRACT["currencies"]["HUF"]["display_supported"] is True
    assert CONTRACT["currencies"]["HUF"]["exponent"] == 0
    assert re.search(r"'HUF'\s*=>\s*array\([^)]*'exponent'\s*=>\s*0[^)]*'display_supported'\s*=>\s*true", _block("ff_region_currencies"))
    assert "'HU' => 'HUF'" in _block("ff_region_local_currency_map")
    gate = _block("ff_region_currency_display_supported")
    assert "if ( ! isset( $table[ $code ] ) ) { return false; }" in gate
    assert "if ( empty( $table[ $code ]['display_supported'] ) ) { return false; }" in gate
    assert "return is_int( $table[ $code ]['exponent'] );" in gate
    display = _block("ff_region_display_currency")
    assert "if ( ! ff_region_conversion_enabled() ) { return FF_REGION_BASELINE_CURRENCY; }" in display
    assert (
        "return ff_region_currency_display_supported( $preferred ) ? $preferred : FF_REGION_BASELINE_CURRENCY;"
        in display
    )


def test_currency_table_matches_the_contract_set_and_support_flags():
    body = _block("ff_region_currencies")
    declared = set(re.findall(r"'([A-Z]{3})'\s*=>\s*array\(", body))
    assert declared == set(CONTRACT["currencies"].keys())
    for code, meta in CONTRACT["currencies"].items():
        supported = bool(meta.get("display_supported"))
        assert re.search(
            rf"'{code}'\s*=>\s*array\([^)]*'display_supported'\s*=>\s*{'true' if supported else 'false'}",
            body,
        ), f"{code} support flag drifted from the contract"


def test_every_configured_locale_currency_has_a_display_exponent():
    registry = json.loads((THEME / "theme2exsel" / "docs" / "locale-registry.json").read_text(encoding="utf-8"))
    required = {row["currency"] for row in registry.values()}
    supported = {
        code for code, meta in CONTRACT["currencies"].items()
        if meta.get("display_supported") and isinstance(meta.get("exponent"), int)
    }
    assert len(registry) == 31
    assert required <= supported


def test_conversion_flag_is_one_truth_across_json_php_and_functions():
    """NLQ-002: the JSON said true, the PHP default said false and its comments
    described the JSON as false. Truth is TRUE (founder 2026-08-21, ff-amz-fx.php
    live since 711b6faf); every mirror must say so."""
    conversion = CONTRACT["currency_policy"]["conversion"]
    assert conversion["enabled"] is True
    assert "define( 'FF_REGION_CONVERSION_ENABLED', true )" in SRC
    assert "define( 'FF_REGION_CONVERSION_ENABLED', false )" not in SRC
    assert "if ( ! defined( 'FF_REGION_CONVERSION_ENABLED' ) ) { define( 'FF_REGION_CONVERSION_ENABLED', true ); }" in FUNCTIONS
    assert "ff-amz-fx.php" in conversion["implementation"]
    # No comment may keep describing conversion as off by contract.
    for stale in ("False by contract", "While the contract keeps price transformation switched off",
                  "conversion.enabled is false"):
        assert stale not in SRC, stale
    key = conversion["display_fallback_copy_key"]
    assert key == "region.unknown_fallback"
    assert f"'{key}'" in SRC
    # The region module still performs no amount arithmetic: conversion lives
    # in ff-amz-fx.php only.
    for banned in ("get_woocommerce_currency", "wc_price", "convert", "exchange_rate"):
        assert banned not in _code_only(SRC), f"{banned} belongs in ff-amz-fx.php, not the region module"

def test_only_display_supported_currencies_are_offered_in_the_selector():
    body = _block("ff_region_render_selector")
    assert "if ( ! ff_region_currency_display_supported( $code ) ) { continue; }" in body


# ---------------------------------------------------------------------------
# Cache isolation (R-13).
# ---------------------------------------------------------------------------

def test_r13_cache_key_vocabulary_is_exactly_the_five_contract_values():
    allowed = CONTRACT["cache"]["allowed_public_cache_keys"]
    assert allowed == ["GB", "US", "EU", "EUROPE-OTHER", "NEUTRAL"]
    vocab = _block("ff_region_cache_key_vocabulary")
    assert re.findall(r"'([A-Z\-]+)'", vocab) == allowed
    body = _block("ff_region_cache_key_for_country")
    # Every market's declared cache_key must also live inside that vocabulary.
    market_keys = re.findall(r"'cache_key'\s*=>\s*'([A-Z\-]+)'", _block("ff_region_markets"))
    assert set(market_keys) <= set(allowed)
    assert sorted(market_keys) == sorted(allowed)
    assert "in_array( $key, $allowed, true ) ? $key : 'NEUTRAL'" in body


def test_r13_public_cache_varies_on_the_bounded_key_and_nothing_else():
    vary = _block("ff_region_litespeed_vary_cookies")
    names = set(re.findall(r"'(exsel_region_[a-z_]+)'", vary))
    assert names == {"exsel_region_key"}
    for forbidden in ("exsel_region_v1", "exsel_region_session"):
        assert forbidden not in vary, "the full preference cookie must never be a cache key"


def test_cache_vary_registration_is_guarded_so_a_non_litespeed_host_is_a_no_op():
    body = _block("ff_region_register_cache_vary")
    assert "defined( 'LSCWP_V' )" in body
    assert "class_exists( 'LiteSpeed\\Core' )" in body
    assert "function_exists( 'has_action' ) && has_action( 'litespeed_init' )" in body
    assert "if ( ! $has_litespeed ) { return false; }" in body


def test_the_key_cookie_carries_only_the_bounded_value():
    assert (
        "ff_region_set_cookie( 'exsel_region_key', ff_region_cache_key_for_country( $bundle['country'] ), 180 );"
        in SRC
    )


# ---------------------------------------------------------------------------
# Markets (R-01..R-04): membership, and the labelling the contract insists on.
# ---------------------------------------------------------------------------

def test_market_membership_matches_the_contract_exactly():
    body = _block("ff_region_markets")
    for key in ("EURO_AREA", "EUROPE_OTHER"):
        seg = body[body.index(f"'{key}' => array("):]
        members = re.findall(r"'([A-Z]{2})'", seg[seg.index("'members'"):seg.index("),\n\t\t\t),")])
        assert set(members) == set(CONTRACT["markets"][key]["members"]), key


def test_r01_r02_r03_r04_suggested_currencies_follow_the_contract():
    body = _block("ff_region_markets")
    assert re.search(r"'GB' => array\(.*?'currency'\s*=>\s*'GBP'", body, re.S)          # R-01
    assert re.search(r"'US' => array\(.*?'currency'\s*=>\s*'USD'", body, re.S)          # R-02
    assert re.search(r"'EURO_AREA' => array\(.*?'currency'\s*=>\s*'EUR'", body, re.S)   # R-03
    assert re.search(                                                                   # R-04
        r"'EUROPE_OTHER' => array\(.*?'currency'\s*=>\s*'local_or_supported_checkout'", body, re.S
    )
    assert "'RO' => 'RON'" in _block("ff_region_local_currency_map")


def test_r03_the_url_locale_is_the_sole_language_authority():
    """NLQ-003 / strategy v2 §3.1: no bundle, cookie, selector or market field
    carries a language decision; ff_region_locale_from_request() reads the URL
    prefix (plus a validated router filter) and nothing else."""
    assert set(CONTRACT["launch_locales"].keys()) == {"en", "note"}
    assert "language" not in CONTRACT["preference_bundle_fields"]
    assert "language" not in CONTRACT["signup"]["required_confirm_fields"]
    for key, market in CONTRACT["markets"].items():
        assert "language" not in market, key
        assert market["suggested_locale"] == "en", key
    code = _code_only(SRC)
    assert "'language'" not in code
    assert "ff_region_language" not in code
    assert "$language" not in code
    loc = _code_only(_block("ff_region_locale_from_request"))
    for banned in ("$_COOKIE", "HTTP_ACCEPT_LANGUAGE", "HTTP_CF_IPCOUNTRY", "ff_region_current", "get_user_meta"):
        assert banned not in loc, banned
    assert "apply_filters( 'ff_region_request_locale', $locale, $request_uri )" in loc
    assert "if ( isset( $locales[ $filtered ] ) ) { $locale = $filtered; }" in loc
    assert "add_filter( 'ff_region_request_locale', 'ff_region_polylang_locale' );" in SRC
    assert CONTRACT["presentation_policy"]["locale_filter_hook"] == "ff_region_request_locale"
    assert CONTRACT["presentation_policy"]["locale_authority"] == "url_prefix_only"
    assert "function ff_region_bundle( $country, $source, $reason, $requested_currency" in SRC


def test_presentation_policy_is_transcribed_byte_for_byte_from_the_contract():
    """Founder ruling D3: GB and NL net + VAT, US its own tax breakdown, every
    other destination one all-inclusive price. Display fallback only."""
    policy = CONTRACT["presentation_policy"]
    assert policy["price_presentation"] == {
        "GB": "net_plus_vat", "NL": "net_plus_vat", "US": "us_tax_breakdown", "*": "all_inclusive",
    }
    assert policy["effective_date"] == "2026-09-25"
    assert "DISPLAY FALLBACK ONLY" in policy["authority"] and "amazon-b2b" in policy["authority"]
    body = _block("ff_region_presentation_policy")
    table = body[body.index("'price_presentation'"):body.index("'locale_default_destination'")]
    assert dict(re.findall(r"'([A-Z*]{1,2})'\s*=>\s*'([a-z_]+)'", table)) == policy["price_presentation"]
    locales = body[body.index("'locale_default_destination'"):]
    assert dict(re.findall(r"'([a-z]{2})'\s*=>\s*'([A-Z]{2})'", locales)) == policy["locale_default_destination"]
    assert f"'rule_id'                    => '{policy['rule_id']}'" in body
    assert f"'effective_date'             => '{policy['effective_date']}'" in body
    assert f"define( 'FF_REGION_DEFAULT_LOCALE', '{policy['default_locale']}' )" in SRC
    reader = _block("ff_region_price_presentation")
    assert "ff_region_presentation_policy()" in reader
    # Exactly one reader of the table.
    assert len(re.findall(r"\$policy\['price_presentation'\]", SRC)) == 1


def test_destination_never_reads_the_edge_hint():
    body = _code_only(_block("ff_region_destination"))
    for banned in ("ff_region_hint_bundle", "ff_region_edge_hint_country", "HTTP_", "$_COOKIE"):
        assert banned not in body, banned
    assert "ff_region_locale_default_destination( $locale )" in body

def test_unknown_country_resolves_to_neutral_on_both_read_and_write():
    body = _block("ff_region_market_for_country")
    assert "return 'NEUTRAL';" in body
    handler = _block("ff_region_handle_set")
    assert "if ( 'NEUTRAL' === ff_region_market_for_country( $country ) ) { $country = ''; }" in handler


def test_malformed_country_codes_are_dropped_not_repaired():
    body = _block("ff_region_sanitize_country")
    assert "preg_match( '/^[A-Z]{2}$/', $code )" in body


def test_edge_sentinels_are_not_treated_as_markets():
    """Cloudflare's XX (unknown) and T1 (Tor) are explicit non-answers."""
    body = _block("ff_region_edge_hint_country")
    assert "'XX' !== $code" in body and "'T1' !== $code" in body


# ---------------------------------------------------------------------------
# Copy: the approved strings, verbatim.
# ---------------------------------------------------------------------------

APPROVED = {
    "region.banner": "Shopping in {Country} · {Language} · {Currency} ({symbol})",
    "region.banner_change": "Change",
    "region.banner_confirm": "Confirm",
    "region.explainer": (
        "We suggest a region from your browser settings and approximate network "
        "location. We do not store your network address."
    ),
    "region.privacy_note": (
        "Region suggestions use your browser settings and approximate network "
        "location. We do not store your network address or sell personal data."
    ),
    "region.selector_title": "Choose your region",
    "region.field_country": "Country/region",
    "region.field_language": "Language",
    "region.field_currency": "Currency",
    "region.field_timezone": "Timezone",
    "region.unknown_fallback": "Prices are shown in GBP until you choose a region.",
    "region.conflict": (
        "Your account is set to {A}. You appear to be in {B}. Switch for this "
        "session, or keep your account setting."
    ),
    "region.conflict_switch": "Switch for this session",
    "region.conflict_keep": "Keep {A}",
    "region.control_label": (
        "Change region, language, and currency. Current: {Country}, {Language}, {Currency}"
    ),
}


def test_every_client_facing_string_is_the_approved_string_verbatim():
    """Placeholder templates are stored unrendered on purpose so this diff is
    possible at all: reconstructing sprintf output would make drift invisible."""
    body = _block("ff_region_copy")
    for key, text in APPROVED.items():
        assert f"'{key}'" in body, f"missing copy key {key}"
        assert text in body, f"copy for {key} is not the approved string"


def test_placeholder_substitution_cannot_invent_a_new_string():
    body = _block("ff_region_copy_fill")
    assert "return strtr( $text, $pairs );" in body
    assert "$pairs[ '{' . $token . '}' ]" in body


# ---------------------------------------------------------------------------
# Security + house rules.
# ---------------------------------------------------------------------------

def test_the_mutation_handler_verifies_a_nonce_before_anything_else():
    body = _block("ff_region_handle_set")
    first = [ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith(("*", "/*", "//", "function"))][0]
    assert first == "check_admin_referer( 'ff_region_set' );"
    assert "wp_nonce_field( 'ff_region_set', '_wpnonce', true, false )" in _block("ff_region_form_open")


def test_every_form_posts_to_admin_post_and_declares_the_single_action():
    body = _block("ff_region_form_open")
    assert "admin_url( 'admin-post.php' )" in body
    assert 'name="action" value="ff_region_set"' in body
    actions = set(re.findall(r"add_action\( 'admin_post(?:_nopriv)?_([a-z_]+)'", SRC))
    assert actions == {"ff_region_set"}


def test_post_input_is_unslashed_and_sanitised_not_used_raw():
    body = _block("ff_region_handle_set")
    for m in re.finditer(r"\$_POST\[\s*'[a-z_]+'\s*\]", body):
        # The guarded-read idiom puts the isset() read BEFORE the sanitiser, so
        # the window has to span the whole expression in both directions.
        window = body[max(0, m.start() - 160):m.end() + 160]
        assert "wp_unslash" in window, m.group(0)
        assert any(
            fn in window
            for fn in ("sanitize_key", "sanitize_text_field", "ff_region_sanitize_country", "ff_region_sanitize_timezone")
        ), m.group(0)


def test_redirects_are_validated_against_the_site():
    body = _block("ff_region_redirect_back")
    assert "wp_safe_redirect(" in body
    assert "wp_redirect(" not in body.replace("wp_safe_redirect(", "")


def test_every_printed_dynamic_value_is_escaped():
    """Dynamic values reach HTML through esc_html/esc_attr/esc_url only. The
    three raw echoes are pre-assembled markup, and each is annotated."""
    render = (
        _block("ff_region_render_banner")
        + _block("ff_region_render_selector")
        + _block("ff_region_render_conflict_prompt")
    )
    allowed_echoes = (
        "esc_html(", "esc_attr(", "esc_url(",
        "ff_region_form_open(", "ff_region_render_selector(",
        "ff_region_render_conflict_prompt(", "ff_region_render_fallback_line(",
    )
    for m in re.finditer(r"echo ([a-z_]+\()", render):
        assert m.group(1) in allowed_echoes, m.group(1)
    raw = [
        ln
        for ln in render.splitlines()
        if re.search(
            r"echo ff_region_(form_open|render_selector|render_conflict_prompt|render_fallback_line)\(",
            ln,
        )
    ]
    assert raw, "expected the pre-assembled markup echoes"
    for line in raw:
        assert "phpcs:ignore" in line, "an unannotated raw echo is how an XSS lands"
    assert '<input type="hidden" name="ff_region_country" value="\' . esc_attr(' in render


def test_banner_is_accessible_and_non_blocking():
    body = _block("ff_region_render_banner")
    assert 'role="region"' in body
    assert 'aria-label="\' . esc_attr(' in body
    # Footer, not an overlay: no dialog role, no focus trap, no inert body.
    for banned in ('role="dialog"', "aria-modal", "inert"):
        assert banned not in body
    assert "add_action( 'wp_footer', 'ff_region_render_banner', 20 );" in SRC
    # The selector is a native disclosure, so it is keyboard reachable with
    # zero JavaScript.
    assert "<details" in _block("ff_region_render_selector")
    assert "<summary" in _block("ff_region_render_selector")


def test_banner_never_reappears_once_a_preference_of_any_rank_exists():
    body = _block("ff_region_suggestion_pending")
    assert "return ! $settled && ! isset( $_COOKIE['exsel_region_notice'] );" in body
    assert "array( 'account_preference', 'session_override', 'guest_confirmed' )" in body

def test_render_is_public_front_end_only():
    body = _block("ff_region_should_render")
    for guard in ("is_admin()", "wp_doing_ajax()", "wp_doing_cron()", "REST_REQUEST", "is_feed()"):
        assert guard in body


def test_file_follows_the_house_rules():
    assert SRC.startswith("<?php")
    assert "if ( ! defined( 'ABSPATH' ) ) { exit; }" in SRC
    code = _code_only(SRC)
    for banned in ("get_header(", "get_footer(", "get_sidebar("):
        assert banned not in code
    for fn in re.findall(r"\n\tfunction (ff_region_\w+)\(", SRC):
        assert f"function_exists( '{fn}' )" in SRC, f"{fn} is not guarded"


def test_nothing_registers_when_the_master_switch_is_off():
    """Deploying dark must register nothing."""
    tail = SRC[SRC.index("if ( ff_region_enabled() ) {"):]
    for line in SRC.splitlines():
        stripped = line.strip()
        if stripped.startswith(("add_action(", "add_filter(")):
            assert stripped in tail or "litespeed_vary_cookies" in stripped, line


def test_contract_version_is_pinned_and_stamped_into_every_bundle():
    assert CONTRACT["schema_version"] == "1.2"
    assert CONTRACT["schema_migration"]["from"] == "1.1"
    assert "define( 'FF_REGION_CONTRACT_VERSION', '1.2' )" in SRC
    assert re.search(r"'contract_version'\s+=> FF_REGION_CONTRACT_VERSION,", _block("ff_region_bundle"))
    assert set(CONTRACT["preference_bundle_fields"]) <= set(
        re.findall(r"'([a-z_]+)'\s*=>", _block("ff_region_bundle"))
    )


# ---------------------------------------------------------------------------
# Codex QA rulings S0RB-R1..R4, as static invariants. The behaviour file proves
# these run; these gates prove no future edit can quietly reintroduce the shape
# the rulings rejected.
# ---------------------------------------------------------------------------


def test_r1_preferred_and_display_currency_are_separate_bundle_fields():
    """The revision-1 defect was ONE currency field doing two jobs."""
    fields = CONTRACT["preference_bundle_fields"]
    assert "preferred_currency" in fields and "display_currency" in fields
    semantics = CONTRACT["currency_field_semantics"]
    assert "pins it to GBP" in semantics["display_currency"]
    assert "MUST render" in semantics["display_currency"]
    body = _block("ff_region_bundle")
    assert "'preferred_currency' => $preferred," in body
    assert "'display_currency'   => $display," in body
    assert "'fallback_required'  => $preferred !== $display," in body


def test_r1_display_currency_follows_the_flag_and_fails_closed():
    assert CONTRACT["currency_policy"]["conversion"]["enabled"] is True
    assert "define( 'FF_REGION_BASELINE_CURRENCY', 'GBP' )" in SRC
    # Exactly one function may decide what a price is rendered in.
    assert len(re.findall(r"function ff_region_display_currency\(", SRC)) == 1
    display = _block("ff_region_display_currency")
    assert "if ( ! ff_region_conversion_enabled() ) { return FF_REGION_BASELINE_CURRENCY; }" in display
    assert "ff_region_currency_display_supported( $preferred ) ? $preferred : FF_REGION_BASELINE_CURRENCY" in display

def test_r1_the_banner_headline_names_the_rendered_currency_not_the_preference():
    """The footer banner retired (founder 2026-08-21); the current-state line
    now lives in the belt popover and must name the RENDERED currency."""
    body = _block("ff_region_render_popover")
    start = body.index("$headline = ff_region_copy_fill( 'region.pop_current'")
    headline = body[start:body.index(") );", start) + 4]
    assert "$bundle['display_currency']" in headline
    assert "preferred_currency" not in headline, "a preference must never label a price"

def test_r1_every_surface_that_shows_a_bundle_prints_the_fallback_line():
    for surface in ("ff_region_render_banner", "ff_region_render_conflict_prompt"):
        assert "ff_region_render_fallback_line(" in _block(surface), surface
    gate = _block("ff_region_render_fallback_line")
    assert "if ( empty( $bundle['fallback_required'] ) ) { return ''; }" in gate
    assert "region.unknown_fallback" in gate


def test_r2_the_neutral_market_is_declared_country_null_in_the_contract():
    assert CONTRACT["markets"]["NEUTRAL"]["country"] is None
    assert CONTRACT["markets"]["NEUTRAL"]["suggested_currency"] == "GBP"
    # ... and the module cannot emit a country inside the NEUTRAL market.
    body = _block("ff_region_bundle")
    assert "if ( 'NEUTRAL' === $market ) { $country = ''; }" in body


def test_r2_an_unusable_hint_is_dropped_before_it_can_become_a_market():
    body = _block("ff_region_hint_bundle")
    assert "if ( '' !== $hint && 'NEUTRAL' === ff_region_market_for_country( $hint ) ) { $hint = ''; }" in body
    assert "return ff_region_bundle( '', 'neutral_fallback', 'lookup_unavailable' );" in body


def test_r3_the_contract_declares_the_server_validation_rule_and_the_code_implements_it():
    rule = CONTRACT["cache"]["server_validation_rule"]
    assert "server-validated on every request" in rule
    assert "bypass the public cache entirely" in rule
    body = _block("ff_region_cache_state")
    assert "in_array( $raw_key, ff_region_cache_key_vocabulary(), true )" in _block("ff_region_cache_state")
    assert "$derived !== $raw_key" in body
    assert "'trusted_preference' => $poisoned ? array() : $blob," in body


def test_r3_the_guest_rank_reads_the_validated_pair_and_never_the_raw_cookie():
    body = _code_only(_block("ff_region_guest_cookie"))
    assert "ff_region_cache_state()" in body
    assert "$_COOKIE" not in body, "the confirmed rank must not read an unvalidated cookie"


def test_r15_no_positive_public_cache_admission_path_exists_for_confirmed_bundles():
    """S0RB-R15 still holds for region state: the bypass gate is exactly "does
    the request carry region state", so a validated key+blob pair (and every
    other cookie, session override or signed-in request) bypasses and earns no
    vary. NLQ-004 / strategy v2 §3.3 adds the one cacheable state: no region
    state at all, which is hint-independent because the resolver never reads
    the hint (asserted in test_account_outranks_session_outranks_guest_outranks_hint)."""
    body = _code_only(_block("ff_region_public_cache_bypass_required"))
    assert "pair_confirmed" not in body
    assert "return ff_region_request_carries_region_state();" in body
    state = _code_only(_block("ff_region_request_carries_region_state"))
    assert "is_user_logged_in()" in state
    assert "$cache['key_present']" in state and "$cache['blob_present']" in state
    assert "ff_region_session_override()" in state
    for name in CONTRACT["cache"]["region_cookies"]:
        assert f"'{name}'" in state, name
    assert set(CONTRACT["cache"]["region_cookies"]) >= {"exsel_region_v1", "exsel_region_key", "exsel_region_session"}
    assert "no region cookie" in CONTRACT["cache"]["public_cache_admission_rule"]
    vary = _block("ff_region_register_cache_vary")
    assert "if ( ff_region_public_cache_bypass_required() ) { return false; }" in vary

def test_r15_cache_state_no_longer_exposes_a_pair_confirmed_admission_flag():
    """The pair_confirmed field was the only thing ff_region_public_cache_
    bypass_required() read to grant admission; it has no other consumer, so
    S0RB-R15 removes it from the cache-state shape entirely rather than
    leaving a dead field that could tempt a future admission path back in."""
    body = _block("ff_region_cache_state")
    assert "pair_confirmed" not in body
    for field in ("trusted_preference", "key", "poisoned", "reset_required", "repair_required"):
        assert f"'{field}'" in body, field


def test_r3_a_rejected_cookie_pair_is_expired_rather_than_left_in_place():
    body = _block("ff_region_enforce_cache_cookie_integrity")
    assert "ff_region_expire_cookie( 'exsel_region_key' );" in body
    assert "ff_region_expire_cookie( 'exsel_region_v1' );" in body
    assert "unset( $_COOKIE['exsel_region_key'], $_COOKIE['exsel_region_v1'] );" in body
    assert "add_action( 'init', 'ff_region_enforce_cache_cookie_integrity', 1 );" in SRC


def test_r4_the_contract_effective_semantics_rank_the_account_first():
    chain = CONTRACT["effective_semantics"]["canonical_chain"]
    assert chain == [entry["source"] for entry in sorted(CONTRACT["precedence"], key=lambda e: e["rank"])]
    assert chain[0] == "signed_in_account_preference"
    rule = CONTRACT["effective_semantics"]["session_override_rule"]
    assert "NEVER mutates the account preference" in rule
    assert "approved session-switch action" in rule


def test_r4_the_account_branch_is_read_before_any_other_signal():
    body = _code_only(_block("ff_region_resolve"))
    first = body.index("ff_region_account_preference()")
    for later in ("ff_region_session_override()", "ff_region_guest_cookie()", "'neutral_fallback'"):
        assert first < body.index(later), later


def test_r4_the_session_override_is_reachable_only_from_the_approved_switch():
    writers = [m.start() for m in re.finditer(r"ff_region_set_cookie\( 'exsel_region_session'", SRC)]
    assert len(writers) == 1, "exactly one writer may create a session override"
    handler = _block("ff_region_handle_set")
    branch = handler[handler.index("if ( 'session' === $mode ) {"):]
    assert "ff_region_set_cookie( 'exsel_region_session', $blob, 0 );" in branch
    assert "ff_region_expire_cookie( 'exsel_region_key' );" in branch
    modes = re.search(r"in_array\( \$mode, array\(([^)]*)\), true \)", handler).group(1)
    assert re.findall(r"'([a-z]+)'", modes) == ["confirm", "session", "keep", "dismiss"]


def test_r4_the_conflict_prompt_uses_the_approved_copy_and_two_nonce_checked_actions():
    body = _block("ff_region_render_conflict_prompt")
    for key in ("region.conflict", "region.conflict_switch", "region.conflict_keep"):
        assert key in body, key
    assert "ff_region_form_open( 'session' )" in body
    assert "ff_region_form_open( 'keep' )" in body
    # Never a third, silent path.
    assert "wp_safe_redirect" not in body and "setcookie" not in body
    state = _block("ff_region_conflict_state")
    assert "if ( ! is_user_logged_in() ) { return $out; }" in state
    assert "if ( ff_region_session_override() ) { return $out; }" in state
    assert "$hint['country'] === $account['country']" in state


def test_r4_the_keep_action_records_an_acknowledgement_and_nothing_about_a_country():
    handler = _block("ff_region_handle_set")
    branch = handler[handler.index("if ( 'keep' === $mode ) {"):handler.index("$country  = ff_region_sanitize_country(")]
    assert "ff_region_set_cookie( 'exsel_region_conflict_ack', '1', 0 );" in branch
    assert "ff_region_country" not in branch
    assert CONTRACT["effective_semantics"]["conflict_ui_rule"].endswith("Never switch silently.")
