<?php
/**
 * ff-amz-region.php — guest-facing destination / currency display bootstrap.
 *
 * Slice S0R-b, Lane A, revision 2 (Codex QA rulings S0RB-R1..R4 applied),
 * amended by card NL-LOC-REGION-DRIFT-20260925 (Codex NLQ-002/003/004). This
 * file is the WordPress-side implementation of the generated contract at
 * config/exsel_region_contract.json (schema 1.2). The contract is the source of
 * truth; every table below is a transcription of it, and
 * scripts/oneshot/check_region_contract_drift.py plus
 * tests/test_region_bootstrap_contract.py (source gates) and
 * tests/test_region_bootstrap_behavior.py (executable PHP harness) exist to make
 * a silent divergence fail loudly instead of shipping.
 *
 * WHAT THIS FILE IS ALLOWED TO DECIDE
 * -----------------------------------
 * Display only: which destination country label, which currency the
 * storefront SAYS it is showing, which timezone, and which price-presentation
 * MODE a surface should use when no authoritative offer supplies one, plus a
 * suggestion surface, a conflict prompt and a selector. That is the entire
 * authority. It is NOT language authority, NOT tax authority (it never
 * computes VAT; amazon-b2b does, per config/exsel_destination_commerce_
 * contract.json), NOT shipping authority, NOT identity authority, and above
 * all NOT payment authority.
 *
 * LANGUAGE: THE URL LOCALE IS THE SOLE AUTHORITY (strategy v2 §3.1, NLQ-003)
 * -------------------------------------------------------------------------
 * The rendered language comes from the URL prefix (/nl/, /de/ ...; no prefix
 * = en) via ff_region_locale_from_request(), filterable through
 * `ff_region_request_locale` so Polylang's pll_current_language() can supply
 * it. Nothing in this file lets a cookie, an account, an edge hint or a
 * destination change the language: the bundle, the stored preference and the
 * selector carry no language field. /nl/ with destination DE is Dutch with the
 * DE presentation mode. markets[].suggested_locale is a banner suggestion only.
 *
 * DESTINATION AND PRICE PRESENTATION (founder ruling D3, 2026-09-25)
 * -----------------------------------------------------------------
 * Destination = the confirmed country (rank 1-3) when one exists, else the URL
 * locale's default destination (contract presentation_policy). The edge hint
 * never sets it. ff_region_price_presentation() maps a destination to
 * net_plus_vat (GB, NL), us_tax_breakdown (US) or all_inclusive (everything
 * else) as a DISPLAY FALLBACK; an authoritative amazon-b2b offer's own
 * price_presentation always wins over this table.
 *
 * WHAT IT IS FORBIDDEN TO DO (direction-of-failure notes)
 * -------------------------------------------------------
 * 1. It never reads the raw client network address from any server variable,
 *    and never reads a forwarded-client-address chain. The ONLY location input
 *    is a pre-resolved two-letter country code that an edge/CDN layer has
 *    already computed and attached as a header. A raw address is never read,
 *    never stored, never logged, never emitted to page HTML or to JavaScript.
 * 2. It performs no network call of any kind. There is no geo lookup, no
 *    HTTP client call, no paid location service. Because there is no lookup,
 *    there is no lookup latency to blow (matrix row R-07 holds by construction,
 *    not by tuning).
 * 3. It never touches the checkout payment availability layer. Region display
 *    never adds, removes, reorders or implies a payment rail; the conditional
 *    rails stay owned by the country-policy module plus the engine double gate.
 *    There is deliberately not a single payment hook, filter name, or gateway
 *    symbol in this file, so a future edit cannot "just add one".
 *
 * TWO CURRENCY FIELDS, AND WHY (Codex QA ruling S0RB-R1)
 * ------------------------------------------------------
 * `preferred_currency` is what the customer chose or what their market
 * suggests. `display_currency` is what the prices are rendered in.
 * The contract's currency_policy.conversion.enabled is TRUE (founder directive
 * 2026-08-21; the amount conversion itself lives in ff-amz-fx.php: ECB
 * reference rates, 72 h fail-closed, catalogue surfaces only, GBP charge). It
 * is mirrored here as FF_REGION_CONVERSION_ENABLED and in functions.php
 * (fx-001), and scripts/oneshot/check_region_contract_drift.py fails if the
 * three disagree. With conversion on, display_currency is the preference when
 * the currency table marks it display-supported, else the GBP baseline. With
 * the kill switch (the constant defined false before this file loads)
 * display_currency is ALWAYS GBP. Either way, any bundle whose preference
 * differs from what is displayed carries fallback_required, and every render
 * path for such a bundle prints the approved fallback line. The earlier
 * revision advertised USD/EUR/RON/PLN/CZK next to unchanged GBP amounts; that
 * is a pricing lie, and the split above is what makes it unrepresentable.
 *
 * HONEST NEUTRAL (Codex QA ruling S0RB-R2)
 * ----------------------------------------
 * No hint, an unusable hint (XX / T1 / junk), a hint that disagrees with the
 * browser locale, and a browser locale with no hint all resolve to country ''
 * — market NEUTRAL, cache key NEUTRAL. GB means evidence of GB, never "unknown,
 * defaulted". GBP survives in the neutral state only as the store price
 * baseline, which is a fact about the shop, not a claim about the visitor.
 *
 * PRECEDENCE (contract ranks 1..5) AND THE SESSION EXCEPTION (S0RB-R4)
 * --------------------------------------------------------------------
 *   1 signed_in_account_preference    server-stored, audited, authoritative
 *   2 explicit_current_session_choice ONLY via the approved switch action
 *   3 confirmed_guest_preference      first-party cookie, set only on confirm
 *   4 edge_ip_hint_plus_accept_language  suggestion ONLY (never rendered)
 *   5 neutral_fallback                baseline + locale default destination
 * The account preference is read FIRST and is authoritative by default. Rank 2
 * is nested inside the rank 1 branch on purpose: a session override exists only
 * if the customer pressed "Switch for this session" in the conflict prompt (the
 * single nonce-checked writer of exsel_region_session), so its presence IS the
 * explicit action the contract requires, and it is discarded with the browser
 * session without ever touching the stored account record (matrix R-09/R-10).
 * The travel case (R-08) is why rank 3 is physically written above rank 4: a
 * confirmed cookie must beat a location hint, so a customer who confirmed GB is
 * not flipped to FR by an airport network.
 *
 * CACHE ISOLATION AND POISON DEFENCE (Codex QA rulings S0RB-R3, S0RB-R9, S0RB-R15)
 * ------------------------------------------------------------
 * Public responses may vary on ONE bounded key from a five-value vocabulary
 * (GB, US, EU, EUROPE-OTHER, NEUTRAL) carried in the tiny `exsel_region_key`
 * cookie. Both cookies are client-controlled, so the key is re-derived on the
 * server every request: it is honoured only when it is one of the five values
 * AND equals the key derived from a fully validated exsel_region_v1 preference.
 * Anything else — an invented key, a 200-character key, a key with no
 * preference behind it, a key that disagrees with the preference, or a junk
 * preference blob — is treated as absent: both cookies are ignored, resolution
 * falls back down the chain, the response is NEUTRAL, and the bad cookies are
 * expired.
 *
 * NO POSITIVE PUBLIC-CACHE ADMISSION PATH EXISTS FOR REGION STATE (Codex QA
 * ruling S0RB-R15 stands for every confirmed bundle): a validated, matching
 * exsel_region_key + exsel_region_v1 pair is NOT sufficient for safe public
 * caching, because distinct valid bundles collapse onto the same bounded key
 * while rendering different output — DE+EUR and DE+GBP both derive key EU;
 * DE and FR also share key EU while carrying different country/timezone.
 * So every request that CARRIES region state (any exsel_region_* cookie, a
 * session override, a signed-in account) bypasses the public cache.
 *
 * THE ONE CACHEABLE STATE (strategy v2 §3.3, Codex NLQ-004): a request with
 * no region state at all. It is safe to share because its output no longer
 * depends on anything but the URL: rank 4 (edge hint + Accept-Language) is a
 * suggestion that never reaches the rendered bundle, so it renders the NEUTRAL
 * bundle and the URL locale's default destination for every visitor of that
 * URL. Before this amendment the hint drove the rendered bundle, which is why
 * S0RB-R15 had to bypass everything. PHP runs after the cache lookup, so the
 * edge must also refuse to serve that entry to a request carrying region
 * cookies (contract cache.edge_requirement); the bounded-key vary registered
 * on cacheable responses is defence in depth. When in doubt, bypass.
 *
 * KILL SWITCH: define( 'FF_REGION_DISABLED', true ) in wp-config.php registers
 * nothing customer-visible. Removing the require in functions.php has the same
 * effect. Either way the storefront degrades to the plain GBP baseline, which
 * is the honest neutral state, not a broken one.
 *
 * @package electro-child
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! defined( 'FF_REGION_CONTRACT_VERSION' ) ) { define( 'FF_REGION_CONTRACT_VERSION', '1.2' ); }

/**
 * Store price baseline and charge currency. WooCommerce stores and charges in
 * this; ff-amz-fx.php may only re-DISPLAY catalogue amounts.
 */
if ( ! defined( 'FF_REGION_BASELINE_CURRENCY' ) ) { define( 'FF_REGION_BASELINE_CURRENCY', 'GBP' ); }

/**
 * Transcription of contract currency_policy.conversion.enabled, which is TRUE
 * (founder directive 2026-08-21; ECB reference-rate display conversion in
 * ff-amz-fx.php). functions.php (fx-001) defines the same value before this
 * file loads; this default is what a standalone load (the test harness) sees.
 * All three must agree — check_region_contract_drift.py asserts it. Kill
 * switch: define it false in wp-config.php, which pins display to GBP with the
 * approved fallback line and keeps ff-amz-fx.php's hooks unregistered.
 */
if ( ! defined( 'FF_REGION_CONVERSION_ENABLED' ) ) { define( 'FF_REGION_CONVERSION_ENABLED', true ); }

/** Locale served at an unprefixed URL (contract presentation_policy.default_locale). */
if ( ! defined( 'FF_REGION_DEFAULT_LOCALE' ) ) { define( 'FF_REGION_DEFAULT_LOCALE', 'en' ); }

if ( ! function_exists( 'ff_region_enabled' ) ) {
	/**
	 * Master switch. Disabled => no hooks, no banner, no cookies.
	 */
	function ff_region_enabled() {
		return ! ( defined( 'FF_REGION_DISABLED' ) && FF_REGION_DISABLED );
	}
}

if ( ! function_exists( 'ff_region_conversion_enabled' ) ) {
	/**
	 * Is price display in a non-baseline currency permitted at all?
	 *
	 * True by contract (see the constant above). Everything downstream reads
	 * this rather than assuming, so the kill switch is one define.
	 */
	function ff_region_conversion_enabled() {
		return (bool) FF_REGION_CONVERSION_ENABLED;
	}
}

/* ---------------------------------------------------------------------------
 * Contract transcription. Keep byte-faithful to exsel_region_contract.json.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_markets' ) ) {
	/**
	 * Market key => label, SUGGESTED locale, SUGGESTED currency, members.
	 *
	 * 'suggested_locale' is a banner suggestion only — the URL locale is the
	 * sole language authority. 'currency' here is the suggestion, never the
	 * rendered currency. GB, US and
	 * NEUTRAL are singletons; the two European buckets are explicit member lists
	 * because "all of Europe" is not "the EU" and labelling it so is a factual
	 * error the contract calls out by name.
	 */
	function ff_region_markets() {
		return array(
			'GB' => array(
				'label'     => 'United Kingdom',
				'suggested_locale' => 'en',
				'currency'  => 'GBP',
				'timezone'  => 'Europe/London',
				'cache_key' => 'GB',
				'members'   => array( 'GB' ),
			),
			'US' => array(
				'label'     => 'United States',
				'suggested_locale' => 'en',
				'currency'  => 'USD',
				'timezone'  => 'America/New_York',
				'cache_key' => 'US',
				'members'   => array( 'US' ),
			),
			'EURO_AREA' => array(
				'label'     => 'Euro-area country',
				'suggested_locale' => 'en',
				'currency'  => 'EUR',
				'timezone'  => 'Europe/Brussels',
				'cache_key' => 'EU',
				'members'   => array(
					'AT', 'BE', 'CY', 'DE', 'EE', 'ES', 'FI', 'FR', 'GR', 'HR',
					'IE', 'IT', 'LT', 'LU', 'LV', 'MT', 'NL', 'PT', 'SI', 'SK',
				),
			),
			'EUROPE_OTHER' => array(
				'label'     => 'Other supported European country',
				'suggested_locale' => 'en',
				'currency'  => 'local_or_supported_checkout',
				'timezone'  => 'Europe/Bucharest',
				'cache_key' => 'EUROPE-OTHER',
				'members'   => array( 'RO', 'BG', 'PL', 'HU', 'CZ', 'SE', 'DK', 'NO', 'CH' ),
			),
			'NEUTRAL' => array(
				'label'     => 'Unknown or unconfirmed',
				'suggested_locale' => 'en',
				'currency'  => 'GBP',
				'timezone'  => 'Europe/London',
				'cache_key' => 'NEUTRAL',
				'members'   => array(),
			),
		);
	}
}

if ( ! function_exists( 'ff_region_currencies' ) ) {
	/**
	 * Contract currency table. `display_supported` false means REFUSE. HUF
	 * uses whole forints here and crosses Stripe's charge boundary separately.
	 */
	function ff_region_currencies() {
		return array(
			'GBP' => array( 'symbol' => '£',  'exponent' => 2, 'display_supported' => true ),
			'USD' => array( 'symbol' => '$',  'exponent' => 2, 'display_supported' => true ),
			'EUR' => array( 'symbol' => '€',  'exponent' => 2, 'display_supported' => true ),
			'PLN' => array( 'symbol' => 'zł', 'exponent' => 2, 'display_supported' => true ),
			'RON' => array( 'symbol' => 'lei', 'exponent' => 2, 'display_supported' => true ),
			'CZK' => array( 'symbol' => 'Kč', 'exponent' => 2, 'display_supported' => true ),
			'SEK' => array( 'symbol' => 'kr', 'exponent' => 2, 'display_supported' => true ),
			'DKK' => array( 'symbol' => 'kr.', 'exponent' => 2, 'display_supported' => true ),
			'CHF' => array( 'symbol' => 'CHF', 'exponent' => 2, 'display_supported' => true ),
			'NOK' => array( 'symbol' => 'kr', 'exponent' => 2, 'display_supported' => true ),
			'HUF' => array( 'symbol' => 'Ft', 'exponent' => 0, 'display_supported' => true ),
		);
	}
}

if ( ! function_exists( 'ff_region_local_currency_map' ) ) {
	/**
	 * Country => the currency that country actually uses.
	 *
	 * Deliberately WIDER than the supported table above. Listing HU=>HUF and
	 * SE=>SEK here and then having them refused by the display gate is the
	 * point: the refusal is an exercised code path, not an accident of an
	 * incomplete list. Everything unsupported lands on the GBP baseline with
	 * the approved fallback line.
	 */
	function ff_region_local_currency_map() {
		return array(
			'RO' => 'RON', 'PL' => 'PLN', 'CZ' => 'CZK',
			'HU' => 'HUF', 'BG' => 'BGN', 'SE' => 'SEK',
			'DK' => 'DKK', 'NO' => 'NOK', 'CH' => 'CHF',
		);
	}
}

if ( ! function_exists( 'ff_region_presentation_policy' ) ) {
	/**
	 * Transcription of contract presentation_policy (founder ruling D3,
	 * 2026-09-25). Display fallback ONLY: amazon-b2b is the authority and its
	 * per-offer price_presentation always wins. '*' is every destination not
	 * listed. locale_default_destination is the offer destination a request
	 * with no confirmed country renders (strategy v2 §3.3; '/' => NL).
	 */
	function ff_region_presentation_policy() {
		return array(
			'rule_id'                    => 'FOUNDER-D3-PRICE-PRESENTATION-20260925',
			'effective_date'             => '2026-09-25',
			'price_presentation'         => array(
				'GB' => 'net_plus_vat',
				'NL' => 'net_plus_vat',
				'US' => 'us_tax_breakdown',
				'*'  => 'all_inclusive',
			),
			'locale_default_destination' => array(
				'en' => 'NL',
				'nl' => 'NL',
				'de' => 'DE',
				'fr' => 'FR',
				'es' => 'ES',
				'it' => 'IT',
			),
		);
	}
}

if ( ! function_exists( 'ff_region_locale_from_request' ) ) {
	/**
	 * The rendered language, read from the URL locale prefix and NOTHING else.
	 *
	 * Pure with respect to its argument: '/nl/shop/' => 'nl', '/de' => 'de',
	 * '/' or an unknown prefix ('/xx/', '/shop/') => the default locale. When
	 * $request_uri is null the current request path is used. The
	 * `ff_region_request_locale` filter lets a multilingual router supply the
	 * value instead (Polylang: see ff_region_polylang_locale()); whatever a
	 * filter returns is re-validated against the locale list, so a filter
	 * cannot invent a locale. No cookie, account, edge hint, Accept-Language
	 * header or destination is consulted, so country state can never change
	 * the language of a page.
	 *
	 * @param string|null $request_uri Request URI (path + optional query).
	 * @return string Two-letter locale code.
	 */
	function ff_region_locale_from_request( $request_uri = null ) {
		if ( null === $request_uri ) {
			$request_uri = isset( $_SERVER['REQUEST_URI'] ) ? (string) wp_unslash( $_SERVER['REQUEST_URI'] ) : '/';
		}
		$policy  = ff_region_presentation_policy();
		$locales = $policy['locale_default_destination'];
		$path    = (string) parse_url( (string) $request_uri, PHP_URL_PATH );
		$locale  = FF_REGION_DEFAULT_LOCALE;
		if ( preg_match( '#^/([a-z]{2})(?:/|$)#', $path, $m ) && isset( $locales[ $m[1] ] ) ) {
			$locale = $m[1];
		}
		if ( function_exists( 'apply_filters' ) ) {
			$filtered = strtolower( (string) apply_filters( 'ff_region_request_locale', $locale, $request_uri ) );
			if ( isset( $locales[ $filtered ] ) ) { $locale = $filtered; }
		}
		return $locale;
	}
}

if ( ! function_exists( 'ff_region_polylang_locale' ) ) {
	/**
	 * `ff_region_request_locale` filter: when Polylang is active its current
	 * language (itself routed from the URL in subfolder mode) is the answer.
	 * A no-op on any install without Polylang.
	 */
	function ff_region_polylang_locale( $locale ) {
		if ( ! function_exists( 'pll_current_language' ) ) { return $locale; }
		$pll = pll_current_language( 'slug' );
		return ( is_string( $pll ) && '' !== $pll ) ? $pll : $locale;
	}
}

if ( ! function_exists( 'ff_region_locale_default_destination' ) ) {
	/** URL locale => default destination country. Unknown locale => the default locale's. */
	function ff_region_locale_default_destination( $locale ) {
		$policy = ff_region_presentation_policy();
		$map    = $policy['locale_default_destination'];
		$locale = strtolower( (string) $locale );
		return isset( $map[ $locale ] ) ? $map[ $locale ] : $map[ FF_REGION_DEFAULT_LOCALE ];
	}
}

if ( ! function_exists( 'ff_region_price_presentation' ) ) {
	/**
	 * Destination country => display-fallback price presentation.
	 *
	 * The ONE reader of the presentation table. Returns the mode plus the rule
	 * id and effective date so a surface can state which rule it rendered by,
	 * mirroring the destination commerce contract's per-offer fields. It
	 * chooses a LAYOUT (net + VAT separately / one inclusive figure / US tax
	 * lines); it never computes a VAT amount.
	 *
	 * @param string $country Two-letter destination code.
	 * @return array{price_presentation:string,presentation_rule_id:string,effective_date:string,authority:string}
	 */
	function ff_region_price_presentation( $country ) {
		$policy  = ff_region_presentation_policy();
		$table   = $policy['price_presentation'];
		$country = ff_region_sanitize_country( $country );
		$mode    = ( '' !== $country && isset( $table[ $country ] ) ) ? $table[ $country ] : $table['*'];
		return array(
			'price_presentation'   => $mode,
			'presentation_rule_id' => $policy['rule_id'],
			'effective_date'       => $policy['effective_date'],
			'authority'            => 'display_fallback',
		);
	}
}

if ( ! function_exists( 'ff_region_reason_codes' ) ) {
	/** The nine contract reason codes. Nothing outside this list may be emitted. */
	function ff_region_reason_codes() {
		return array(
			'account_preference',
			'session_override',
			'guest_confirmed',
			'edge_hint_language_agree',
			'edge_hint_language_conflict',
			'language_only',
			'edge_hint_only',
			'no_hint',
			'lookup_unavailable',
		);
	}
}

if ( ! function_exists( 'ff_region_confidence_for_reason' ) ) {
	/** Contract confidence_rules: reason code => confidence level. */
	function ff_region_confidence_for_reason( $reason ) {
		$map = array(
			'account_preference'          => 'high',
			'session_override'            => 'high',
			'guest_confirmed'             => 'high',
			'edge_hint_language_agree'    => 'medium',
			'edge_hint_language_conflict' => 'low',
			'edge_hint_only'              => 'low',
			'language_only'               => 'low',
			'no_hint'                     => 'none',
			'lookup_unavailable'          => 'none',
		);
		return isset( $map[ $reason ] ) ? $map[ $reason ] : 'none';
	}
}

/* ---------------------------------------------------------------------------
 * Approved copy. Strings are stored with {Placeholder} tokens exactly as
 * approved in the C0 microcopy sheet so that an audit can diff source against
 * the sheet without reconstructing sprintf output. Substitution happens in
 * ff_region_copy_fill(); escaping happens at every echo site.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_copy' ) ) {
	function ff_region_copy( $key ) {
		$copy = array(
			'region.banner'           => 'Shopping in {Country} · {Language} · {Currency} ({symbol})',
			'region.banner_change'    => 'Change',
			'region.banner_confirm'   => 'Confirm',
			'region.explainer'        => 'We suggest a region from your browser settings and approximate network location. We do not store your network address.',
			'region.privacy_note'     => 'Region suggestions use your browser settings and approximate network location. We do not store your network address or sell personal data.',
			'region.selector_title'   => 'Choose your region',
			'region.field_country'    => 'Country/region',
			'region.field_language'   => 'Language',
			'region.field_currency'   => 'Currency',
			'region.field_timezone'   => 'Timezone',
			'region.unknown_fallback' => 'Prices are shown in GBP until you choose a region.',
			'region.conflict'         => 'Your account is set to {A}. You appear to be in {B}. Switch for this session, or keep your account setting.',
			'region.conflict_switch'  => 'Switch for this session',
			'region.conflict_keep'    => 'Keep {A}',
			'region.control_label'    => 'Change region, language, and currency. Current: {Country}, {Language}, {Currency}',
			'region.dismiss'          => 'Dismiss region suggestion',
			// Belt popover (founder 2026-08-21: region control moves to the top
			// belt in compact form; the footer band retires).
			'region.pop_current'      => 'Shopping in {Country} · {Currency} ({symbol})',
			'region.pop_suggest'      => 'Looks right? Confirm to keep it, or change it below.',
			'region.pop_apply'        => 'Apply',
			'region.deliver_default'  => 'United Kingdom',
		);
		return isset( $copy[ $key ] ) ? $copy[ $key ] : '';
	}
}

if ( ! function_exists( 'ff_region_copy_fill' ) ) {
	/**
	 * Fill an approved template. Returns RAW text; callers escape at echo.
	 */
	function ff_region_copy_fill( $key, $vars = array() ) {
		$text = ff_region_copy( $key );
		if ( '' === $text || ! is_array( $vars ) ) { return $text; }
		$pairs = array();
		foreach ( $vars as $token => $value ) {
			$pairs[ '{' . $token . '}' ] = (string) $value;
		}
		return strtr( $text, $pairs );
	}
}

/* ---------------------------------------------------------------------------
 * Normalisation helpers.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_sanitize_country' ) ) {
	/**
	 * Two uppercase letters or nothing. A malformed code is DROPPED, never
	 * repaired: a repaired typo is how a wrong market silently goes live.
	 */
	function ff_region_sanitize_country( $raw ) {
		$code = strtoupper( preg_replace( '/[^A-Za-z]/', '', (string) $raw ) );
		return preg_match( '/^[A-Z]{2}$/', $code ) ? $code : '';
	}
}

if ( ! function_exists( 'ff_region_sanitize_currency' ) ) {
	/**
	 * Three uppercase letters or nothing. Shape only — whether the code may be
	 * RENDERED is a separate, stricter question answered by the display gate.
	 */
	function ff_region_sanitize_currency( $raw ) {
		$code = strtoupper( preg_replace( '/[^A-Za-z]/', '', (string) $raw ) );
		return preg_match( '/^[A-Z]{3}$/', $code ) ? $code : '';
	}
}

if ( ! function_exists( 'ff_region_market_for_country' ) ) {
	/** Country => market key. Unknown or empty country => NEUTRAL. */
	function ff_region_market_for_country( $country ) {
		$country = ff_region_sanitize_country( $country );
		if ( '' === $country ) { return 'NEUTRAL'; }
		foreach ( ff_region_markets() as $key => $market ) {
			if ( in_array( $country, $market['members'], true ) ) { return $key; }
		}
		return 'NEUTRAL';
	}
}

if ( ! function_exists( 'ff_region_currency_display_supported' ) ) {
	/**
	 * Fail-closed currency gate. Anything absent from the contract table, or
	 * present with display_supported false, or carrying an unusable exponent,
	 * is refused.
	 */
	function ff_region_currency_display_supported( $code ) {
		$table = ff_region_currencies();
		$code  = strtoupper( (string) $code );
		if ( ! isset( $table[ $code ] ) ) { return false; }
		if ( empty( $table[ $code ]['display_supported'] ) ) { return false; }
		return is_int( $table[ $code ]['exponent'] );
	}
}

if ( ! function_exists( 'ff_region_suggested_currency' ) ) {
	/**
	 * Country => the currency that country would honestly prefer.
	 *
	 * May legitimately return a code this shop cannot render (for example BGN).
	 * That is the input to the fallback decision, not a rendering instruction.
	 */
	function ff_region_suggested_currency( $country ) {
		$market  = ff_region_market_for_country( $country );
		$markets = ff_region_markets();
		$wanted  = $markets[ $market ]['currency'];
		if ( 'local_or_supported_checkout' === $wanted ) {
			$local  = ff_region_local_currency_map();
			$code   = ff_region_sanitize_country( $country );
			$wanted = isset( $local[ $code ] ) ? $local[ $code ] : FF_REGION_BASELINE_CURRENCY;
		}
		$wanted = ff_region_sanitize_currency( $wanted );
		return '' !== $wanted ? $wanted : FF_REGION_BASELINE_CURRENCY;
	}
}

if ( ! function_exists( 'ff_region_display_currency' ) ) {
	/**
	 * The currency prices are ACTUALLY rendered in.
	 *
	 * Conversion is on by contract, so a preference is displayed when it clears
	 * the configured currency gate. HUF uses zero decimals and SEK/NOK/DKK/CHF
	 * use two; BGN remains outside the table. Under the kill
	 * switch this is the store baseline for every market, preference and
	 * account on the site. Amount conversion is ff-amz-fx.php's job alone and
	 * falls back to GBP (with its own note) when rates are stale.
	 */
	function ff_region_display_currency( $preferred ) {
		if ( ! ff_region_conversion_enabled() ) { return FF_REGION_BASELINE_CURRENCY; }
		$preferred = ff_region_sanitize_currency( $preferred );
		return ff_region_currency_display_supported( $preferred ) ? $preferred : FF_REGION_BASELINE_CURRENCY;
	}
}

if ( ! function_exists( 'ff_region_currency_symbol' ) ) {
	/** Symbol for a RENDERED currency. Anything unrenderable shows the baseline. */
	function ff_region_currency_symbol( $code ) {
		$table = ff_region_currencies();
		$code  = strtoupper( (string) $code );
		return ff_region_currency_display_supported( $code ) ? $table[ $code ]['symbol'] : '£';
	}
}

if ( ! function_exists( 'ff_region_sanitize_timezone' ) ) {
	/** Only a real IANA identifier survives; anything else becomes ''. */
	function ff_region_sanitize_timezone( $raw ) {
		$tz = trim( (string) $raw );
		if ( '' === $tz ) { return ''; }
		return in_array( $tz, timezone_identifiers_list(), true ) ? $tz : '';
	}
}

if ( ! function_exists( 'ff_region_country_label' ) ) {
	/**
	 * Human label for the banner. WooCommerce owns the country name table when
	 * it is loaded; without it we show the code rather than invent a name.
	 */
	function ff_region_country_label( $country ) {
		$country = ff_region_sanitize_country( $country );
		if ( '' === $country ) { return ff_region_markets()['NEUTRAL']['label']; }
		if ( function_exists( 'WC' ) && WC() && isset( WC()->countries ) ) {
			$names = WC()->countries->get_countries();
			if ( isset( $names[ $country ] ) ) { return $names[ $country ]; }
		}
		return $country;
	}
}

if ( ! function_exists( 'ff_region_bundle' ) ) {
	/**
	 * Build the preference bundle in the contract's field order. It takes and
	 * emits NO language decision (see ff_region_locale_from_request()).
	 *
	 * `country` is '' when the visitor's country is genuinely unknown. It is
	 * NOT back-filled with GB: an unknown visitor rendered as a British one is
	 * the defect S0RB-R2 was raised for. Source, confidence and reason are
	 * always contract vocabulary; an unrecognised reason degrades to no_hint
	 * rather than leaking a new code.
	 *
	 * @param string $country            Two-letter code, or '' for honest unknown.
	 * @param string $source             Contract precedence source.
	 * @param string $reason             Contract reason code.
	 * @param string $requested_currency What the customer asked for, if anything.
	 * @param string $timezone           Requested IANA timezone, if any.
	 * @param string $confirmed_at       UTC stamp of an explicit confirmation.
	 */
	function ff_region_bundle( $country, $source, $reason, $requested_currency = '', $timezone = '', $confirmed_at = '' ) {
		if ( ! in_array( $reason, ff_region_reason_codes(), true ) ) { $reason = 'no_hint'; }
		$country   = ff_region_sanitize_country( $country );
		$market    = ff_region_market_for_country( $country );
		// Contract markets.NEUTRAL.country is null. A well-formed code that
		// belongs to no declared market (ZZ, JP, AU) is therefore reported as
		// unknown rather than as a country sitting inside the NEUTRAL variant:
		// otherwise the honest-unknown state would carry a country label after
		// all, which is the shape S0RB-R2 rejected in the other direction.
		if ( 'NEUTRAL' === $market ) { $country = ''; }
		$markets   = ff_region_markets();
		$requested = ff_region_sanitize_currency( $requested_currency );
		$preferred = '' !== $requested ? $requested : ff_region_suggested_currency( $country );
		$display   = ff_region_display_currency( $preferred );
		$timezone  = ff_region_sanitize_timezone( $timezone );
		if ( '' === $timezone ) { $timezone = $markets[ $market ]['timezone']; }

		return array(
			'country'            => $country,
			// No language field, by design (schema 1.2): the rendered language
			// is ff_region_locale_from_request()'s answer alone, so no stored
			// preference or destination can carry language authority.
			'preferred_currency' => $preferred,
			'display_currency'   => $display,
			'timezone'           => $timezone,
			'source'             => $source,
			'confidence'         => ff_region_confidence_for_reason( $reason ),
			'reason'             => $reason,
			'confirmed_at_utc'   => (string) $confirmed_at,
			'contract_version'   => FF_REGION_CONTRACT_VERSION,
			'market'             => $market,
			'cache_key'          => $markets[ $market ]['cache_key'],
			'currency_symbol'    => ff_region_currency_symbol( $display ),
			// The one flag every render path consults before printing a price
			// line: a preference we are not honouring must say so out loud.
			'fallback_required'  => $preferred !== $display,
		);
	}
}

/* ---------------------------------------------------------------------------
 * Signal readers, one per precedence rank.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_read_preference_blob' ) ) {
	/**
	 * Decode a stored preference blob, keep only contract fields, and validate
	 * every one of them against the contract vocabulary.
	 *
	 * Returning array() means "this record is not usable", and that is the
	 * ONLY signal callers get: there is no partial trust. A record survives
	 * only when its version is the one we write, its country maps to a real
	 * declared market, and any currency it carries is a code the contract
	 * knows. Anything else — a hand-edited cookie, a stale format, a probing
	 * payload — is discarded whole, which is what makes the cache-key check
	 * downstream meaningful.
	 */
	function ff_region_read_preference_blob( $raw ) {
		if ( ! is_string( $raw ) || '' === $raw ) { return array(); }
		$data = json_decode( $raw, true );
		if ( ! is_array( $data ) ) { return array(); }
		$out = array();
		// Contract guest_cookie.fields. A legacy schema-1.1 'language' field is
		// simply not read (legacy_ignored_fields): it can never be honoured.
		foreach ( array( 'v', 'country', 'currency', 'timezone', 'confirmed_at_utc' ) as $field ) {
			$out[ $field ] = isset( $data[ $field ] ) && is_scalar( $data[ $field ] ) ? (string) $data[ $field ] : '';
		}
		if ( '1' !== $out['v'] ) { return array(); }
		$out['country'] = ff_region_sanitize_country( $out['country'] );
		if ( '' === $out['country'] ) { return array(); }
		// A country outside every declared market cannot back a cache key, so
		// it cannot back a stored preference either.
		if ( 'NEUTRAL' === ff_region_market_for_country( $out['country'] ) ) { return array(); }
		if ( '' !== $out['currency'] ) {
			$currency = ff_region_sanitize_currency( $out['currency'] );
			$table    = ff_region_currencies();
			if ( '' === $currency || ! isset( $table[ $currency ] ) ) { return array(); }
			$out['currency'] = $currency;
		}
		// Cosmetic fields are normalised rather than fatal: a timezone the host
		// no longer ships should not log a customer out of their own choice.
		$out['timezone'] = ff_region_sanitize_timezone( $out['timezone'] );
		return $out;
	}
}

if ( ! function_exists( 'ff_region_account_preference' ) ) {
	/** Rank 1. Server-stored, audited, versioned JSON on the WP user record. */
	function ff_region_account_preference() {
		if ( ! is_user_logged_in() ) { return array(); }
		$uid = get_current_user_id();
		if ( ! $uid ) { return array(); }
		return ff_region_read_preference_blob( get_user_meta( $uid, 'exsel_region_pref_v1', true ) );
	}
}

if ( ! function_exists( 'ff_region_session_override' ) ) {
	/**
	 * Rank 2. WooCommerce session first, then a browser-session cookie for
	 * requests where the Woo session is not booted.
	 *
	 * This store is written by exactly one code path — the nonce-checked
	 * 'session' mode of the handler, reachable only from the approved
	 * "Switch for this session" control — so its presence is the contract's
	 * "explicit current session choice" and nothing else. Session scope is the
	 * whole guarantee: a traveller switching for one visit must never mutate
	 * the stored account preference (matrix R-09 / R-10).
	 */
	function ff_region_session_override() {
		if ( function_exists( 'WC' ) && WC() && isset( WC()->session ) && is_object( WC()->session ) ) {
			$blob = WC()->session->get( 'exsel_region_session' );
			$found = ff_region_read_preference_blob( is_string( $blob ) ? $blob : '' );
			if ( $found ) { return $found; }
		}
		if ( isset( $_COOKIE['exsel_region_session'] ) ) {
			return ff_region_read_preference_blob( wp_unslash( $_COOKIE['exsel_region_session'] ) );
		}
		return array();
	}
}

if ( ! function_exists( 'ff_region_guest_cookie' ) ) {
	/**
	 * Rank 3. First-party confirmed preference, and ONLY when the request's
	 * cache-key cookie corroborates it (see ff_region_cache_state()). An
	 * unaccompanied or contradicted preference is not a preference.
	 */
	function ff_region_guest_cookie() {
		$state = ff_region_cache_state();
		return $state['trusted_preference'];
	}
}

if ( ! function_exists( 'ff_region_edge_hint_country' ) ) {
	/**
	 * Rank 4, half one. Reads ONLY the three contract-approved server keys,
	 * each of which must already contain a resolved two-letter code placed
	 * there by the edge. No address parsing happens anywhere in this function
	 * because no address is ever read.
	 *
	 * Returns '' when absent, and the sentinel 'XX' shape is impossible because
	 * anything that is not a real-looking code is dropped by the sanitiser; the
	 * caller distinguishes "no header at all" from "header present but junk".
	 */
	function ff_region_edge_hint_country( &$header_present = null ) {
		$header_present = false;
		foreach ( array( 'HTTP_CF_IPCOUNTRY', 'GEOIP_COUNTRY_CODE', 'HTTP_X_GEO_COUNTRY' ) as $key ) {
			if ( ! isset( $_SERVER[ $key ] ) ) { continue; }
			$value = trim( (string) wp_unslash( $_SERVER[ $key ] ) );
			if ( '' === $value ) { continue; }
			$header_present = true;
			$code = ff_region_sanitize_country( $value );
			// Cloudflare sends XX for "unknown" and T1 for Tor. Both are
			// explicit non-answers and must not become a market.
			if ( '' !== $code && 'XX' !== $code && 'T1' !== $code ) { return $code; }
		}
		return '';
	}
}

if ( ! function_exists( 'ff_region_accept_language_region' ) ) {
	/**
	 * Rank 4, half two. Region subtag of the highest-weighted Accept-Language
	 * entry, e.g. en-GB => GB. Language itself is always English at launch (no
	 * reviewed native catalogue exists and machine translation is forbidden),
	 * so this value is used ONLY to agree or disagree with the edge hint.
	 */
	function ff_region_accept_language_region( &$has_language = null ) {
		$has_language = false;
		if ( empty( $_SERVER['HTTP_ACCEPT_LANGUAGE'] ) ) { return ''; }
		$raw = (string) wp_unslash( $_SERVER['HTTP_ACCEPT_LANGUAGE'] );
		if ( '' === trim( $raw ) ) { return ''; }
		$has_language = true;
		$best   = '';
		$best_q = -1.0;
		foreach ( explode( ',', $raw ) as $part ) {
			$bits = explode( ';', $part );
			$tag  = trim( $bits[0] );
			$q    = 1.0;
			if ( isset( $bits[1] ) && false !== stripos( $bits[1], 'q=' ) ) {
				$q = (float) substr( trim( $bits[1] ), 2 );
			}
			if ( '' !== $tag && $q > $best_q ) { $best = $tag; $best_q = $q; }
		}
		$seg = explode( '-', $best );
		return isset( $seg[1] ) ? ff_region_sanitize_country( $seg[1] ) : '';
	}
}

if ( ! function_exists( 'ff_region_hint_bundle' ) ) {
	/**
	 * Rank 4 evaluated on its own, with no account, session or cookie input:
	 * the SUGGESTION, never the rendered bundle (schema 1.2).
	 *
	 * Callers: the signed-in conflict prompt, which has to compare "where the
	 * account says you are" against "where this request looks like it came
	 * from" WITHOUT either answer contaminating the other (S0RB-R4), and any
	 * suggestion surface. Because an uncookied response is publicly cacheable,
	 * a suggestion must reach the page through an uncached channel (edge
	 * fragment or client call) — never by being baked into cacheable HTML.
	 */
	function ff_region_hint_bundle() {
		$header_present = false;
		$has_language   = false;
		$hint           = ff_region_edge_hint_country( $header_present );
		$lang_region    = ff_region_accept_language_region( $has_language );

		// A syntactically valid code for a country we do not serve as a market
		// (ZZ, JP, AU) is not a usable hint. Keeping it would put a country name
		// on the NEUTRAL variant; dropping it here makes the header behave like
		// the XX / T1 non-answers it functionally is.
		if ( '' !== $hint && 'NEUTRAL' === ff_region_market_for_country( $hint ) ) { $hint = ''; }

		if ( '' !== $hint ) {
			if ( '' !== $lang_region ) {
				$reason = ( $lang_region === $hint ) ? 'edge_hint_language_agree' : 'edge_hint_language_conflict';
			} else {
				$reason = 'edge_hint_only';
			}
			// A conflicting pair (VPN exit vs browser locale) stays a low
			// confidence suggestion and leans NEUTRAL: we show the baseline and
			// let the customer choose rather than picking a side. Country is
			// left empty because we genuinely do not know.
			if ( 'edge_hint_language_conflict' === $reason ) {
				return ff_region_bundle( '', 'edge_ip_hint_plus_accept_language', $reason );
			}
			return ff_region_bundle( $hint, 'edge_ip_hint_plus_accept_language', $reason );
		}

		if ( $header_present ) {
			// A header arrived but carried nothing usable (XX / T1 / junk).
			// Saying so honestly beats inventing a location.
			return ff_region_bundle( '', 'neutral_fallback', 'lookup_unavailable' );
		}

		if ( '' !== $lang_region || $has_language ) {
			// A browser locale is a language signal, not a location. It never
			// promotes an unknown visitor into a market.
			return ff_region_bundle( '', 'edge_ip_hint_plus_accept_language', 'language_only' );
		}

		// Rank 5 - neutral_fallback.
		return ff_region_bundle( '', 'neutral_fallback', 'no_hint' );
	}
}

/* ---------------------------------------------------------------------------
 * The resolver. Ranks appear in contract order and MUST stay in that order.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_resolve' ) ) {
	/**
	 * Resolve the display region.
	 *
	 * @return array Preference bundle (see ff_region_bundle()).
	 */
	function ff_region_resolve() {
		// Rank 1 - signed_in_account_preference. Authoritative BY DEFAULT for
		// the whole session; it is read before anything else so that no hint,
		// cookie or header can quietly outrank a setting the customer saved.
		$account = ff_region_account_preference();
		if ( $account ) {
			// Rank 2 - explicit_current_session_choice, nested here because the
			// contract's session_override_rule allows exactly one way past an
			// account preference: the customer pressing the approved switch in
			// the conflict prompt during THIS session. The account record is
			// never written by that path.
			$session = ff_region_session_override();
			if ( $session ) {
				return ff_region_bundle(
					$session['country'], 'explicit_current_session_choice', 'session_override',
					$session['currency'], $session['timezone'], $session['confirmed_at_utc']
				);
			}
			return ff_region_bundle(
				$account['country'], 'signed_in_account_preference', 'account_preference',
				$account['currency'], $account['timezone'], $account['confirmed_at_utc']
			);
		}

		// Rank 2 for signed-out visitors, who can also switch explicitly.
		$session = ff_region_session_override();
		if ( $session ) {
			return ff_region_bundle(
				$session['country'], 'explicit_current_session_choice', 'session_override',
				$session['currency'], $session['timezone'], $session['confirmed_at_utc']
			);
		}

		// Rank 3 - confirmed_guest_preference. Deliberately ABOVE the hint: a
		// confirmed choice outranks a network guess, which is the travel case.
		// Server-corroborated against the cache key before it is trusted.
		$guest = ff_region_guest_cookie();
		if ( $guest ) {
			return ff_region_bundle(
				$guest['country'], 'confirmed_guest_preference', 'guest_confirmed',
				$guest['currency'], $guest['timezone'], $guest['confirmed_at_utc']
			);
		}

		// Rank 4 - edge_ip_hint_plus_accept_language. Suggestion ONLY
		// (strategy v2 §3.1/§3.3, Codex NLQ-004): the hint is evaluated by
		// ff_region_hint_bundle() for the suggestion surface and the signed-in
		// conflict prompt, and deliberately NOT here. A rendered bundle that
		// followed the hint would make an uncookied, publicly cacheable page
		// carry one visitor's network location (and, with conversion on, one
		// visitor's currency) to every other visitor of that URL.
		// Rank 5 - neutral_fallback: honest unknown country, GBP baseline; the
		// offer destination is the URL locale's default (ff_region_destination()).
		return ff_region_bundle( '', 'neutral_fallback', 'no_hint' );
	}
}

if ( ! function_exists( 'ff_region_destination' ) ) {
	/**
	 * The destination whose offer a catalogue surface shows, and how to lay
	 * its price out. Confirmed country (rank 1-3) when there is one, else the
	 * URL locale's default destination. Never the edge hint; never a language.
	 *
	 * @param array|null  $bundle Resolved bundle (defaults to this request's).
	 * @param string|null $locale URL locale (defaults to this request's).
	 * @return array
	 */
	function ff_region_destination( $bundle = null, $locale = null ) {
		if ( null === $bundle ) { $bundle = ff_region_current(); }
		if ( null === $locale ) { $locale = ff_region_locale_from_request(); }
		$settled = in_array( $bundle['reason'], array( 'account_preference', 'session_override', 'guest_confirmed' ), true );
		if ( $settled && '' !== $bundle['country'] ) {
			$country = $bundle['country'];
			$source  = 'confirmed_preference';
		} else {
			$country = ff_region_locale_default_destination( $locale );
			$source  = 'locale_default';
		}
		return array_merge(
			array(
				'locale'             => $locale,
				'destination'        => $country,
				'destination_source' => $source,
			),
			ff_region_price_presentation( $country )
		);
	}
}

if ( ! function_exists( 'ff_region_current' ) ) {
	/**
	 * Per-request memoised bundle for templates.
	 */
	function ff_region_current() {
		static $bundle = null;
		if ( null === $bundle ) { $bundle = ff_region_resolve(); }
		return $bundle;
	}
}

/* ---------------------------------------------------------------------------
 * Cache key: bounded vocabulary, server-derived, and defended.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_cache_key_vocabulary' ) ) {
	/**
	 * The ONLY five values a public cache may vary on, chosen so that the
	 * cardinality of the public cache cannot grow with traffic.
	 */
	function ff_region_cache_key_vocabulary() {
		return array( 'GB', 'US', 'EU', 'EUROPE-OTHER', 'NEUTRAL' );
	}
}

if ( ! function_exists( 'ff_region_cache_key_for_country' ) ) {
	/** Country => bounded key. Anything unrecognised collapses to NEUTRAL. */
	function ff_region_cache_key_for_country( $country ) {
		$markets = ff_region_markets();
		$market  = ff_region_market_for_country( $country );
		$key     = $markets[ $market ]['cache_key'];
		$allowed = ff_region_cache_key_vocabulary();
		return in_array( $key, $allowed, true ) ? $key : 'NEUTRAL';
	}
}

if ( ! function_exists( 'ff_region_cache_state' ) ) {
	/**
	 * Server-side validation of the pair of client-controlled cookies, per the
	 * contract's cache.server_validation_rule.
	 *
	 * The threat is simple and was real in revision 1: `exsel_region_key` is a
	 * cache vary input that the client can set to anything, and the preference
	 * blob it is supposed to describe is a separate cookie the client also
	 * controls. Either an unbounded key (variant explosion) or a key that
	 * disagrees with the preference (a visitor filing GB content under the US
	 * variant) is a poisoning primitive. So the key is never believed: it is
	 * re-derived here from the validated preference and compared.
	 *
	 * Outcome fields:
	 *   trusted_preference  the blob, or array() when anything failed
	 *   key                 the value a vary may use, '' when none may
	 *   poisoned            ignore both cookies, resolve down the chain
	 *   reset_required      expire the offending cookies on this response
	 *   repair_required     valid preference, missing key: reissue it
	 *
	 * There is no `pair_confirmed`-style admission flag here (Codex QA ruling
	 * S0RB-R15 removed the only cache-admission consumer of that concept): a
	 * matching, server-validated key+blob pair is corroborating evidence for
	 * the guest-preference rank (see ff_region_guest_cookie()) and for cookie
	 * repair, never a signal that a response is safe to share publicly.
	 *
	 * @return array
	 */
	function ff_region_cache_state() {
		static $state = null;
		if ( null !== $state ) { return $state; }

		$raw_key     = isset( $_COOKIE['exsel_region_key'] ) ? trim( (string) wp_unslash( $_COOKIE['exsel_region_key'] ) ) : '';
		$key_present = '' !== $raw_key;
		$key_allowed = in_array( $raw_key, ff_region_cache_key_vocabulary(), true );

		$raw_blob     = isset( $_COOKIE['exsel_region_v1'] ) ? (string) wp_unslash( $_COOKIE['exsel_region_v1'] ) : '';
		$blob_present = '' !== trim( $raw_blob );
		$blob         = $blob_present ? ff_region_read_preference_blob( $raw_blob ) : array();
		$derived      = $blob ? ff_region_cache_key_for_country( $blob['country'] ) : '';

		$poisoned = false;
		// An unknown key value is the variant-explosion case.
		if ( $key_present && ! $key_allowed ) { $poisoned = true; }
		// A key with nothing behind it, or one that contradicts what is behind
		// it, is the cross-variant case.
		if ( $key_present && $key_allowed && $derived !== $raw_key ) { $poisoned = true; }
		// A preference blob that fails contract validation taints the pair.
		if ( $blob_present && ! $blob ) { $poisoned = true; }

		$state = array(
			'trusted_preference' => $poisoned ? array() : $blob,
			'key'                => $poisoned ? '' : $derived,
			'poisoned'           => $poisoned,
			// Presence as RECEIVED, kept for the cache-admission decision after
			// the integrity pass has unset a rejected pair.
			'key_present'        => $key_present,
			'blob_present'       => $blob_present,
			'reset_required'     => $poisoned && ( $key_present || $blob_present ),
			'repair_required'    => ! $poisoned && ! empty( $blob ) && ! $key_present,
		);
		return $state;
	}
}

if ( ! function_exists( 'ff_region_cache_key' ) ) {
	/**
	 * The bounded key for this response. Derived from the resolved bundle, so a
	 * poisoned or absent preference yields NEUTRAL rather than a client value.
	 */
	function ff_region_cache_key( $country = null ) {
		if ( null === $country ) {
			$bundle = ff_region_current();
			return ff_region_cache_key_for_country( $bundle['country'] );
		}
		return ff_region_cache_key_for_country( $country );
	}
}

/* ---------------------------------------------------------------------------
 * Account / location conflict (contract effective_semantics.conflict_ui_rule).
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_conflict_state' ) ) {
	/**
	 * Does this signed-in request need the approved conflict prompt?
	 *
	 * Requires an account preference AND an independently computed usable hint
	 * that disagrees with it. Suppressed once the customer has switched (a
	 * session override exists) or has said "keep" (a session-scoped
	 * acknowledgement that stores no country). Never switches anything by
	 * itself: this function only reports.
	 */
	function ff_region_conflict_state() {
		$out = array( 'active' => false, 'account_country' => '', 'hint_country' => '' );
		if ( ! is_user_logged_in() ) { return $out; }
		$account = ff_region_account_preference();
		if ( ! $account ) { return $out; }
		if ( ff_region_session_override() ) { return $out; }
		if ( isset( $_COOKIE['exsel_region_conflict_ack'] ) ) { return $out; }

		$hint = ff_region_hint_bundle();
		if ( '' === $hint['country'] || $hint['country'] === $account['country'] ) { return $out; }

		return array(
			'active'          => true,
			'account_country' => $account['country'],
			'hint_country'    => $hint['country'],
		);
	}
}

/* ---------------------------------------------------------------------------
 * Cookie writes. Only ever from the nonce-checked handler below.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_cookie_payload' ) ) {
	/**
	 * Build the stored blob. The field list is closed and matches the contract
	 * exactly; there is no branch that can add a network address, an account
	 * identifier, a mail address or a session identifier to it — nor a
	 * language (schema 1.2: the URL locale is the sole language authority).
	 *
	 * `currency` stores the PREFERENCE. It is not a rendering instruction — the
	 * display currency is recomputed from the live conversion policy on every
	 * request, so a preference stored today cannot start rendering itself if
	 * the policy changes tomorrow.
	 */
	function ff_region_cookie_payload( $bundle ) {
		return wp_json_encode( array(
			'v'                => 1,
			'country'          => $bundle['country'],
			'currency'         => $bundle['preferred_currency'],
			'timezone'         => $bundle['timezone'],
			'confirmed_at_utc' => gmdate( 'c' ),
		) );
	}
}

if ( ! function_exists( 'ff_region_set_cookie' ) ) {
	/**
	 * First-party, Lax, path-wide. $days === 0 means browser-session scope.
	 */
	function ff_region_set_cookie( $name, $value, $days ) {
		if ( headers_sent() ) { return false; }
		$expires = $days > 0 ? time() + ( $days * DAY_IN_SECONDS ) : 0;
		return setcookie( $name, $value, array(
			'expires'  => $expires,
			'path'     => '/',
			'domain'   => '',
			'secure'   => is_ssl(),
			'httponly' => true,
			'samesite' => 'Lax',
		) );
	}
}

if ( ! function_exists( 'ff_region_expire_cookie' ) ) {
	/**
	 * Delete a cookie by expiring it in the past. Deliberately a separate
	 * function from the writer above so that "who can create a preference" and
	 * "who can destroy one" stay independently auditable.
	 */
	function ff_region_expire_cookie( $name ) {
		if ( headers_sent() ) { return false; }
		return setcookie( $name, '', array(
			'expires'  => time() - DAY_IN_SECONDS,
			'path'     => '/',
			'domain'   => '',
			'secure'   => is_ssl(),
			'httponly' => true,
			'samesite' => 'Lax',
		) );
	}
}

/* ---------------------------------------------------------------------------
 * Mutation handler. admin-post.php, nonce-verified, whitelist-validated.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_handle_set' ) ) {
	/**
	 * Handle Confirm / Switch-for-this-session / Keep-account / Dismiss.
	 *
	 * Every write path passes through here and every path through here starts
	 * with a nonce check, so a cross-site form cannot pin a visitor to a market.
	 */
	function ff_region_handle_set() {
		check_admin_referer( 'ff_region_set' );

		$mode = isset( $_POST['ff_region_mode'] ) ? sanitize_key( wp_unslash( $_POST['ff_region_mode'] ) ) : '';
		if ( ! in_array( $mode, array( 'confirm', 'session', 'keep', 'dismiss' ), true ) ) { $mode = 'dismiss'; }

		if ( 'dismiss' === $mode ) {
			ff_region_set_cookie( 'exsel_region_notice', '1', 0 );
			ff_region_redirect_back();
			return;
		}

		if ( 'keep' === $mode ) {
			// "Keep my account setting": records only that the prompt was
			// answered, for this browser session, with no country in it. The
			// account record is not touched, because nothing changed.
			ff_region_set_cookie( 'exsel_region_conflict_ack', '1', 0 );
			ff_region_redirect_back();
			return;
		}

		$country  = ff_region_sanitize_country( isset( $_POST['ff_region_country'] ) ? wp_unslash( $_POST['ff_region_country'] ) : '' );
		$currency = isset( $_POST['ff_region_currency'] ) ? strtoupper( sanitize_text_field( wp_unslash( $_POST['ff_region_currency'] ) ) ) : '';
		$timezone = ff_region_sanitize_timezone( isset( $_POST['ff_region_timezone'] ) ? wp_unslash( $_POST['ff_region_timezone'] ) : '' );

		// A country outside every declared market is not an error to repair --
		// it resolves to NEUTRAL and the baseline, with the selector still on
		// screen. Unknown country => NEUTRAL, per contract.
		if ( 'NEUTRAL' === ff_region_market_for_country( $country ) ) { $country = ''; }
		if ( ! ff_region_currency_display_supported( $currency ) ) { $currency = ''; }

		$source = ( 'session' === $mode ) ? 'explicit_current_session_choice' : 'confirmed_guest_preference';
		$reason = ( 'session' === $mode ) ? 'session_override' : 'guest_confirmed';
		$bundle = ff_region_bundle( $country, $source, $reason, $currency, $timezone, gmdate( 'c' ) );
		$blob   = ff_region_cookie_payload( $bundle );

		if ( 'session' === $mode ) {
			// Session scope only. The stored account preference is untouched by
			// design: a temporary switch is not a settings change.
			if ( function_exists( 'WC' ) && WC() && isset( WC()->session ) && is_object( WC()->session ) ) {
				WC()->session->set( 'exsel_region_session', $blob );
			}
			ff_region_set_cookie( 'exsel_region_session', $blob, 0 );
			// A session-scoped answer is not public-cacheable, so it must not
			// leave a public vary key behind either.
			ff_region_expire_cookie( 'exsel_region_key' );
			ff_region_set_cookie( 'exsel_region_notice', '1', 0 );
			ff_region_redirect_back();
			return;
		}

		if ( '' === $country ) {
			// Confirming "I don't want to say" is a real answer: store nothing,
			// clear anything stale, and stay in the honest neutral state.
			ff_region_expire_cookie( 'exsel_region_v1' );
			ff_region_expire_cookie( 'exsel_region_key' );
			ff_region_set_cookie( 'exsel_region_notice', '1', 0 );
			ff_region_redirect_back();
			return;
		}

		ff_region_set_cookie( 'exsel_region_v1', $blob, 180 );
		// The bounded cache key travels separately so the public cache never
		// has to read, parse or vary on the preference blob itself. It is
		// always derived here, never accepted from the request.
		ff_region_set_cookie( 'exsel_region_key', ff_region_cache_key_for_country( $bundle['country'] ), 180 );
		ff_region_set_cookie( 'exsel_region_notice', '1', 0 );
		ff_region_redirect_back();
	}
}

if ( ! function_exists( 'ff_region_redirect_back' ) ) {
	function ff_region_redirect_back() {
		$back = wp_get_referer();
		wp_safe_redirect( $back ? $back : home_url( '/' ) );
		exit;
	}
}

/* ---------------------------------------------------------------------------
 * Rendering. wp_footer, public requests only, escaped at every echo.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_should_render' ) ) {
	/**
	 * Public front-end GET responses only. Admin, AJAX, REST, cron, feeds and
	 * the customiser preview are all excluded so the banner cannot land inside
	 * a machine-read document.
	 */
	function ff_region_should_render() {
		if ( ! ff_region_enabled() ) { return false; }
		if ( is_admin() ) { return false; }
		if ( function_exists( 'wp_doing_ajax' ) && wp_doing_ajax() ) { return false; }
		if ( function_exists( 'wp_doing_cron' ) && wp_doing_cron() ) { return false; }
		if ( defined( 'REST_REQUEST' ) && REST_REQUEST ) { return false; }
		if ( function_exists( 'is_feed' ) && is_feed() ) { return false; }
		return true;
	}
}

if ( ! function_exists( 'ff_region_form_open' ) ) {
	function ff_region_form_open( $mode ) {
		$out  = '<form class="ff-region__form" method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '">';
		$out .= '<input type="hidden" name="action" value="ff_region_set" />';
		$out .= '<input type="hidden" name="ff_region_mode" value="' . esc_attr( $mode ) . '" />';
		$out .= wp_nonce_field( 'ff_region_set', '_wpnonce', true, false );
		return $out;
	}
}

if ( ! function_exists( 'ff_region_render_fallback_line' ) ) {
	/**
	 * The approved unconverted-price line.
	 *
	 * Rendered for EVERY bundle whose preference is not the baseline, including
	 * settled ones — a confirmed German customer keeps seeing why the prices
	 * say GBP, long after the suggestion banner has gone. Returns '' when the
	 * preference and the rendered currency agree, so it never nags a UK
	 * customer about a currency they are already being charged in.
	 */
	function ff_region_render_fallback_line( $bundle ) {
		if ( empty( $bundle['fallback_required'] ) ) { return ''; }
		return '<p class="ff-region__fallback">' . esc_html( ff_region_copy( 'region.unknown_fallback' ) ) . '</p>';
	}
}

if ( ! function_exists( 'ff_region_render_selector' ) ) {
	/**
	 * Region selector, rendered as a native disclosure so it is keyboard
	 * reachable and screen-reader announced with zero JavaScript. A control
	 * that only works with a hydrated bundle is a control that does not work.
	 *
	 * Currency choice is intentionally limited to the display-supported set:
	 * offering a currency we cannot honestly display would be a promise the
	 * price layer cannot keep. The CURRENT value shown to the customer is the
	 * rendered currency, never a preference we are not honouring.
	 */
	function ff_region_render_selector( $bundle ) {
		$label = ff_region_copy_fill( 'region.control_label', array(
			'Country'  => ff_region_country_label( $bundle['country'] ),
			// Informational only: the page's language is the URL locale, and
			// this selector cannot change it (locale links do).
			'Language' => ff_region_locale_from_request(),
			'Currency' => $bundle['display_currency'],
		) );

		$out  = '<details class="ff-region__selector">';
		$out .= '<summary aria-label="' . esc_attr( $label ) . '">' . esc_html( ff_region_copy( 'region.selector_title' ) ) . '</summary>';
		$out .= ff_region_form_open( 'confirm' );

		$out .= '<label for="ff-region-country">' . esc_html( ff_region_copy( 'region.field_country' ) ) . '</label>';
		$out .= '<select id="ff-region-country" name="ff_region_country">';
		foreach ( ff_region_markets() as $market ) {
			foreach ( $market['members'] as $code ) {
				$out .= '<option value="' . esc_attr( $code ) . '"' . selected( $bundle['country'], $code, false ) . '>'
					. esc_html( ff_region_country_label( $code ) ) . '</option>';
			}
		}
		$out .= '</select>';

		// No language field (schema 1.2): the URL locale is the sole language
		// authority, so a destination form must not look like it could set one.

		$out .= '<label for="ff-region-currency">' . esc_html( ff_region_copy( 'region.field_currency' ) ) . '</label>';
		$out .= '<select id="ff-region-currency" name="ff_region_currency">';
		foreach ( ff_region_currencies() as $code => $meta ) {
			if ( ! ff_region_currency_display_supported( $code ) ) { continue; }
			$out .= '<option value="' . esc_attr( $code ) . '"' . selected( $bundle['preferred_currency'], $code, false ) . '>'
				. esc_html( $code . ' (' . $meta['symbol'] . ')' ) . '</option>';
		}
		$out .= '</select>';

		$out .= '<label for="ff-region-timezone">' . esc_html( ff_region_copy( 'region.field_timezone' ) ) . '</label>';
		$out .= '<input type="text" id="ff-region-timezone" name="ff_region_timezone" value="' . esc_attr( $bundle['timezone'] ) . '" />';

		$out .= '<button type="submit" class="ff-region__confirm">' . esc_html( ff_region_copy( 'region.banner_confirm' ) ) . '</button>';
		$out .= '</form>';
		$out .= '<p class="ff-region__privacy">' . esc_html( ff_region_copy( 'region.privacy_note' ) ) . '</p>';
		$out .= '</details>';
		return $out;
	}
}

if ( ! function_exists( 'ff_region_suggestion_pending' ) ) {
	/**
	 * Is the region question still open for this visitor? Mirrors the retired
	 * footer banner's state 3 exactly: no settled preference, not dismissed,
	 * no active conflict. The belt shows a dot while this is true.
	 */
	function ff_region_suggestion_pending() {
		if ( ! ff_region_should_render() ) { return false; }
		$conflict = ff_region_conflict_state();
		if ( ! empty( $conflict['active'] ) ) { return false; }
		$bundle  = ff_region_current();
		$settled = in_array( $bundle['reason'], array( 'account_preference', 'session_override', 'guest_confirmed' ), true );
		return ! $settled && ! isset( $_COOKIE['exsel_region_notice'] );
	}
}

if ( ! function_exists( 'ff_region_belt_label' ) ) {
	/**
	 * The belt's "Deliver to" second line. NEUTRAL keeps the store default
	 * label rather than announcing "Unknown or unconfirmed" in the header.
	 */
	function ff_region_belt_label() {
		$bundle = ff_region_current();
		if ( empty( $bundle['country'] ) || 'NEUTRAL' === ff_region_market_for_country( $bundle['country'] ) ) {
			return ff_region_copy( 'region.deliver_default' );
		}
		return ff_region_country_label( $bundle['country'] );
	}
}

if ( ! function_exists( 'ff_region_render_selector_compact' ) ) {
	/**
	 * The popover form: country + currency + Apply. Timezone still POSTs as a
	 * hidden field carrying the bundle's current value, so ff_region_handle_set
	 * sees the same contract payload the full selector sends. There is no
	 * language field: language is the URL locale's alone.
	 */
	function ff_region_render_selector_compact( $bundle ) {
		$out  = ff_region_form_open( 'confirm' );
		$out .= '<label class="ff-region-pop__lab" for="ff-region-country">' . esc_html( ff_region_copy( 'region.field_country' ) ) . '</label>';
		$out .= '<select id="ff-region-country" name="ff_region_country">';
		foreach ( ff_region_markets() as $market ) {
			foreach ( $market['members'] as $code ) {
				$out .= '<option value="' . esc_attr( $code ) . '"' . selected( $bundle['country'], $code, false ) . '>'
					. esc_html( ff_region_country_label( $code ) ) . '</option>';
			}
		}
		$out .= '</select>';
		$out .= '<label class="ff-region-pop__lab" for="ff-region-currency">' . esc_html( ff_region_copy( 'region.field_currency' ) ) . '</label>';
		$out .= '<select id="ff-region-currency" name="ff_region_currency">';
		foreach ( ff_region_currencies() as $code => $meta ) {
			if ( ! ff_region_currency_display_supported( $code ) ) { continue; }
			$out .= '<option value="' . esc_attr( $code ) . '"' . selected( $bundle['preferred_currency'], $code, false ) . '>'
				. esc_html( $code . ' (' . $meta['symbol'] . ')' ) . '</option>';
		}
		$out .= '</select>';
		$out .= '<input type="hidden" name="ff_region_timezone" value="' . esc_attr( $bundle['timezone'] ) . '" />';
		$out .= '<button type="submit" class="ff-region__confirm">' . esc_html( ff_region_copy( 'region.pop_apply' ) ) . '</button>';
		$out .= '</form>';
		return $out;
	}
}

if ( ! function_exists( 'ff_region_render_popover' ) ) {
	/**
	 * Belt popover body, rendered into the chrome's deliver-to disclosure via
	 * the ff_amz_deliver_popover action. Compact by founder directive: current
	 * state, the open-question prompt (Confirm / Dismiss) while unsettled, the
	 * two-field selector, one privacy line. The conflict prompt keeps its own
	 * slim footer surface — a signed-in mismatch must not hide in a closed
	 * popover.
	 */
	function ff_region_render_popover() {
		if ( ! ff_region_should_render() ) { return; }
		$bundle   = ff_region_current();
		$headline = ff_region_copy_fill( 'region.pop_current', array(
			'Country'  => ff_region_country_label( $bundle['country'] ),
			'Currency' => $bundle['display_currency'],
			'symbol'   => $bundle['currency_symbol'],
		) );
		echo '<p class="ff-region-pop__cur">' . esc_html( $headline ) . '</p>';

		if ( ff_region_suggestion_pending() ) {
			echo '<p class="ff-region-pop__hint">' . esc_html( ff_region_copy( 'region.pop_suggest' ) ) . '</p>';
			echo ff_region_form_open( 'confirm' ); // phpcs:ignore WordPress.Security.EscapeOutput -- assembled from escaped parts.
			echo '<input type="hidden" name="ff_region_country" value="' . esc_attr( $bundle['country'] ) . '" />';
			echo '<input type="hidden" name="ff_region_currency" value="' . esc_attr( $bundle['preferred_currency'] ) . '" />';
			echo '<input type="hidden" name="ff_region_timezone" value="' . esc_attr( $bundle['timezone'] ) . '" />';
			echo '<button type="submit" class="ff-region__confirm">' . esc_html( ff_region_copy( 'region.banner_confirm' ) ) . '</button>';
			echo '</form>';
			echo ff_region_form_open( 'dismiss' ); // phpcs:ignore WordPress.Security.EscapeOutput -- assembled from escaped parts.
			echo '<button type="submit" class="ff-region__dismiss">' . esc_html( ff_region_copy( 'region.dismiss' ) ) . '</button>';
			echo '</form>';
		}

		echo ff_region_render_selector_compact( $bundle ); // phpcs:ignore WordPress.Security.EscapeOutput -- assembled from escaped parts.
		echo ff_region_render_fallback_line( $bundle ); // phpcs:ignore WordPress.Security.EscapeOutput -- assembled from escaped parts.
		echo '<p class="ff-region__privacy">' . esc_html( ff_region_copy( 'region.privacy_note' ) ) . '</p>';
	}
}

if ( ! function_exists( 'ff_region_render_conflict_prompt' ) ) {
	/**
	 * Approved account/location conflict prompt.
	 *
	 * Two explicit, nonce-protected answers and no third path: switch for this
	 * session (writes the session override, never the account) or keep the
	 * account setting (writes only a session acknowledgement). The contract
	 * forbids resolving this silently in either direction, which is why there
	 * is no auto-switch branch anywhere in this file.
	 */
	function ff_region_render_conflict_prompt( $conflict ) {
		$account_label = ff_region_country_label( $conflict['account_country'] );
		$hint_label    = ff_region_country_label( $conflict['hint_country'] );

		$message = ff_region_copy_fill( 'region.conflict', array(
			'A' => $account_label,
			'B' => $hint_label,
		) );
		$keep = ff_region_copy_fill( 'region.conflict_keep', array( 'A' => $account_label ) );

		$out  = '<aside class="ff-region ff-region--conflict" role="region" aria-label="' . esc_attr( ff_region_copy( 'region.selector_title' ) ) . '">';
		$out .= '<p class="ff-region__headline">' . esc_html( $message ) . '</p>';

		$out .= ff_region_form_open( 'session' );
		$out .= '<input type="hidden" name="ff_region_country" value="' . esc_attr( $conflict['hint_country'] ) . '" />';
		$out .= '<button type="submit" class="ff-region__switch">' . esc_html( ff_region_copy( 'region.conflict_switch' ) ) . '</button>';
		$out .= '</form>';

		$out .= ff_region_form_open( 'keep' );
		$out .= '<button type="submit" class="ff-region__keep">' . esc_html( $keep ) . '</button>';
		$out .= '</form>';

		// The unconverted-price line belongs on EVERY surface that shows a
		// bundle, including this one. Without it a signed-in euro-area customer
		// answering a conflict prompt would be the one page state where the
		// GBP explanation silently disappears (S0RB-R1).
		$out .= ff_region_render_fallback_line( ff_region_current() );

		$out .= '</aside>';
		return $out;
	}
}

if ( ! function_exists( 'ff_region_render_banner' ) ) {
	/**
	 * Footer region surface. Three mutually exclusive states:
	 *
	 *   1. A signed-in account disagrees with the current location => the
	 *      approved conflict prompt, and nothing else.
	 *   2. The region question is already settled (any rank 1-3 preference, or
	 *      a dismissed suggestion) => nothing, EXCEPT the unconverted-price
	 *      line when the customer's preference is not what we render. That
	 *      exception is the S0RB-R1 fix: the honesty line must outlive the
	 *      banner, because the mismatch does.
	 *   3. Otherwise the suggestion banner, non-blocking and dismissible.
	 */
	function ff_region_render_banner() {
		if ( ! ff_region_should_render() ) { return; }

		$conflict = ff_region_conflict_state();
		if ( ! empty( $conflict['active'] ) ) {
			echo ff_region_render_conflict_prompt( $conflict ); // phpcs:ignore WordPress.Security.EscapeOutput -- assembled from escaped parts above.
			return;
		}

		// Founder 2026-08-21: the footer suggestion band is RETIRED -- the
		// suggestion, selector and confirm/dismiss controls live in the belt
		// popover (ff_region_render_popover), announced by the belt dot while
		// ff_region_suggestion_pending(). What remains here is the honesty
		// line: the approved fallback aside whenever a non-baseline preference
		// renders GBP. When the FX layer is actively converting it renders its
		// own, more specific charge note instead (wp_footer prio 19), so this
		// one stands down to avoid a double line.
		if ( function_exists( 'ff_fx_display_state' ) && null !== ff_fx_display_state() ) { return; }

		$line = ff_region_render_fallback_line( ff_region_current() );
		if ( '' !== $line ) {
			echo '<aside class="ff-region ff-region--fallback" role="region" aria-label="' . esc_attr( ff_region_copy( 'region.selector_title' ) ) . '">';
			echo $line; // phpcs:ignore WordPress.Security.EscapeOutput -- assembled from escaped parts above.
			echo '</aside>';
		}
	}
}

/* ---------------------------------------------------------------------------
 * Cache integration.
 * ------------------------------------------------------------------------ */

if ( ! function_exists( 'ff_region_litespeed_vary_cookies' ) ) {
	/**
	 * Register the bounded key cookie as a page-cache vary.
	 *
	 * The preference blob, the session override and the account are NOT listed
	 * and must never be: varying on them would multiply the public cache by the
	 * number of visitors, which is the failure mode this whole design exists to
	 * avoid.
	 */
	function ff_region_litespeed_vary_cookies( $cookies ) {
		if ( ! is_array( $cookies ) ) { $cookies = array(); }
		if ( ! in_array( 'exsel_region_key', $cookies, true ) ) { $cookies[] = 'exsel_region_key'; }
		return $cookies;
	}
}

if ( ! function_exists( 'ff_region_request_carries_region_state' ) ) {
	/**
	 * Did THIS request arrive with anything that can personalise the region
	 * render? Any exsel_region_* cookie (contract cache.region_cookies, judged
	 * on the request AS RECEIVED: ff_region_cache_state() is memoised before
	 * the integrity pass unsets a rejected pair, so a poisoned request still
	 * counts), a WooCommerce session override, or a signed-in visitor.
	 */
	function ff_region_request_carries_region_state() {
		if ( function_exists( 'is_user_logged_in' ) && is_user_logged_in() ) { return true; }
		$cache = ff_region_cache_state();
		if ( ! empty( $cache['key_present'] ) || ! empty( $cache['blob_present'] ) ) { return true; }
		foreach ( array( 'exsel_region_v1', 'exsel_region_key', 'exsel_region_session', 'exsel_region_notice', 'exsel_region_conflict_ack' ) as $name ) {
			if ( isset( $_COOKIE[ $name ] ) ) { return true; }
		}
		return (bool) ff_region_session_override();
	}
}

if ( ! function_exists( 'ff_region_public_cache_bypass_required' ) ) {
	/**
	 * Requests that must never be served from, or stored in, a public cache.
	 *
	 * TRUE whenever the request carries region state (see
	 * ff_region_request_carries_region_state()). Codex QA ruling S0RB-R15
	 * therefore still holds for every confirmed bundle: a validated, matching
	 * exsel_region_key + exsel_region_v1 pair gets no positive admission path,
	 * because distinct valid bundles collapse onto one bounded key (DE+EUR vs
	 * DE+GBP vs FR all derive EU) while rendering different output.
	 *
	 * FALSE only for a request with no region cookie, no session override and
	 * no signed-in account (strategy v2 §3.3, Codex NLQ-004). That response is
	 * safe to share because, since schema 1.2, its output depends on the URL
	 * alone: the edge hint and Accept-Language never reach the rendered bundle
	 * (ff_region_resolve() rank 4 is suggestion-only), so every visitor of the
	 * URL gets the same NEUTRAL bundle and the same locale default destination
	 * and presentation mode. Crawlers and first-time visitors see the stable,
	 * crawlable default offer. PHP runs AFTER the cache lookup, so this can
	 * only decide whether THIS response may become (or be read from) a shared
	 * entry; keeping cookie holders off the shared entry is the edge's job
	 * (contract cache.edge_requirement).
	 */
	function ff_region_public_cache_bypass_required() {
		return ff_region_request_carries_region_state();
	}
}

if ( ! function_exists( 'ff_region_apply_cache_bypass' ) ) {
	/**
	 * Send the no-cache signals for such a request. Stack-agnostic headers
	 * first, then the LiteSpeed control action, guarded exactly like the vary
	 * registration so a non-LiteSpeed host stays a silent no-op.
	 */
	function ff_region_apply_cache_bypass() {
		if ( ! ff_region_public_cache_bypass_required() ) { return false; }
		if ( function_exists( 'nocache_headers' ) && ! headers_sent() ) { nocache_headers(); }
		$has_litespeed = defined( 'LSCWP_V' )
			|| class_exists( 'LiteSpeed\Core' )
			|| ( function_exists( 'has_action' ) && has_action( 'litespeed_init' ) );
		if ( $has_litespeed && function_exists( 'do_action' ) ) {
			do_action( 'litespeed_control_set_nocache', 'exsel region: request carries region state' );
		}
		return true;
	}
}

if ( ! function_exists( 'ff_region_enforce_cache_cookie_integrity' ) ) {
	/**
	 * Expire a rejected cookie pair, and reissue a missing key for a valid
	 * preference.
	 *
	 * Kept out of the resolver on purpose: resolution must stay a pure read so
	 * that a page render can never become a write (matrix R-14, consent
	 * denied). This runs once on init instead.
	 */
	function ff_region_enforce_cache_cookie_integrity() {
		$state = ff_region_cache_state();

		if ( ! empty( $state['reset_required'] ) ) {
			ff_region_expire_cookie( 'exsel_region_key' );
			ff_region_expire_cookie( 'exsel_region_v1' );
			unset( $_COOKIE['exsel_region_key'], $_COOKIE['exsel_region_v1'] );
			return true;
		}

		if ( ! empty( $state['repair_required'] ) ) {
			ff_region_set_cookie( 'exsel_region_key', $state['key'], 180 );
			return true;
		}

		return false;
	}
}

if ( ! function_exists( 'ff_region_register_cache_vary' ) ) {
	/**
	 * Only wires up when a LiteSpeed cache plugin is actually present; on any
	 * other stack this is a silent no-op rather than a fatal.
	 *
	 * A vary is registered ONLY for a response that is publicly cacheable,
	 * i.e. one whose request carried no region state (schema 1.2). Declaring
	 * that the entry varies on the bounded exsel_region_key means a later
	 * request that does carry a key maps to a different slot, which is never
	 * stored because such requests always bypass: defence in depth behind the
	 * edge rule. Every request that carries region state returns early here,
	 * so no confirmed bundle ever gains a variant (S0RB-R15).
	 */
	function ff_region_register_cache_vary() {
		$has_litespeed = defined( 'LSCWP_V' )
			|| class_exists( 'LiteSpeed\Core' )
			|| ( function_exists( 'has_action' ) && has_action( 'litespeed_init' ) );
		if ( ! $has_litespeed ) { return false; }
		if ( ff_region_public_cache_bypass_required() ) { return false; }
		add_filter( 'litespeed_vary_cookies', 'ff_region_litespeed_vary_cookies' );
		return true;
	}
}

/* ---------------------------------------------------------------------------
 * Hook registration. Nothing registers when the master switch is off.
 * ------------------------------------------------------------------------ */

if ( ff_region_enabled() ) {
	add_action( 'wp_footer', 'ff_region_render_banner', 20 );
	// Belt popover body (founder 2026-08-21): the chrome's deliver-to
	// disclosure fires this action inside its panel.
	add_action( 'ff_amz_deliver_popover', 'ff_region_render_popover' );
	add_action( 'admin_post_ff_region_set', 'ff_region_handle_set' );
	add_action( 'admin_post_nopriv_ff_region_set', 'ff_region_handle_set' );
	add_action( 'init', 'ff_region_enforce_cache_cookie_integrity', 1 );
	add_action( 'init', 'ff_region_apply_cache_bypass', 2 );
	add_action( 'init', 'ff_region_register_cache_vary', 20 );
	// URL locale stays the language authority; Polylang may only supply it.
	add_filter( 'ff_region_request_locale', 'ff_region_polylang_locale' );
}
