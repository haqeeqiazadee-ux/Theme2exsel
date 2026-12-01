<?php
/**
 * Security module (`shield`): bot and spam firewall plus safe WordPress hardening.
 *
 * Layers, in request order:
 *  1. As soon as the module loads (plugins_loaded): scanner user agents, IP bans, a per-IP request flood limit, author
 *     sitemaps and a conservative exploit-string filter (7G-style). XML-RPC is off unless Jetpack is active.
 *  2. Guest form endpoints (comments, wp-login, registration, lost password, admin-post forms, Contact Form 7, WPForms,
 *     Elementor, MetForm, Mailchimp for WP, WooCommerce account forms, REST form routes) need a signed, time-stamped token
 *     that only the page script fetches after a real interaction (cannot be scraped from cached HTML, doubles as a
 *     minimum fill-time trap), then content scoring and per-client rates. With Cloudflare Turnstile keys set, contact
 *     forms also need a Turnstile pass, verified server-side.
 *  3. Login: generic errors, a lock after N failed sign-ins for 15 minutes (application passwords share it).
 *  4. User enumeration (?author=N, author archives, users REST route, user sitemaps, oEmbed author) is closed to guests.
 *  5. Checkout: per-IP attempt limit (card testing), WooCommerce Store API rate limiter on, and maintenance holds for
 *     checkout and sign-up (wp theme2exsel-shield hold).
 *
 * Open-source lineage (GPL-2.0-or-later, adapted): WP Armour honeypot (JavaScript-only field), Antispam Bee (multi-field
 * patterns), Limit Login Attempts Reloaded (lockout model), 7G Firewall (request filter idea).
 *
 * Kill switch for a locked-out administrator: define( 'THEME2EXSEL_CORE_SHIELD_OFF', true ) in wp-config.php.
 *
 * Other modules: use do_action( 't2xc_shield_check_form', $post ) inside a public form handler (a no-op when this module
 * is off), or call theme2exsel_core_shield_form_fields() / theme2exsel_core_shield_form_ok() behind function_exists().
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

const THEME2EXSEL_CORE_SHIELD_FIELD          = 't2xc_hv';
const THEME2EXSEL_CORE_SHIELD_MIN_AGE        = 2;            // Seconds between token issue and a protected submit.
const THEME2EXSEL_CORE_SHIELD_MAX_AGE        = 7200;         // Token lifetime (the page script refreshes a token older than 20 minutes).
const THEME2EXSEL_CORE_SHIELD_MAX_USES       = 3;            // One token may carry a form plus two re-sends after a validation error.
const THEME2EXSEL_CORE_SHIELD_MAX_FIELD      = 65536;        // Bytes; a public form field larger than this is refused, never half-inspected.
const THEME2EXSEL_CORE_SHIELD_BLOCK_AT       = 60;           // Content score that blocks a submission.
const THEME2EXSEL_CORE_SHIELD_RQ_PER_MIN     = 240;          // PHP requests a minute from one guest IP before a ban (static files never count).
const THEME2EXSEL_CORE_SHIELD_SEARCH_PER_MIN = 20;           // Site searches a minute from one guest IP.
const THEME2EXSEL_CORE_SHIELD_CO_PER_10M     = 10;           // Checkout attempts per 10 minutes from one guest IP (card testing).
const THEME2EXSEL_CORE_SHIELD_404_PER_5M     = 40;           // Not-found pages per 5 minutes from one guest IP (path scanning).
const THEME2EXSEL_CORE_SHIELD_WAF_PER_10M    = 3;            // Exploit-pattern requests per 10 minutes before a ban.
const THEME2EXSEL_CORE_SHIELD_BAN_SECS       = 600;          // Ban length for floods; scanners get longer (see callers).
const THEME2EXSEL_CORE_SHIELD_LOCK_SECS      = 900;          // Failed-login lock: 15 minutes.
const THEME2EXSEL_CORE_SHIELD_FORM_MAX_AGE   = 604800;       // Honeypot timestamp: 7 days, so a cached form page stays usable.

/* ------------------------------------------------------------------------------------------------------------------
 * Pure functions (no WordPress state)
 * ---------------------------------------------------------------------------------------------------------------- */

/**
 * Short hash of a user agent.
 *
 * @param string $ua User agent.
 * @return string
 */
function theme2exsel_core_shield_ua_hash( string $ua ): string {
	return substr( hash( 'sha256', $ua ), 0, 12 );
}

/**
 * The token is bound to issue time, browser and client network key, so it cannot be fetched by one machine and spent by
 * another. It is a timing and JavaScript signal, not proof of a human: content scoring, per-client rate limits and a
 * per-token use cap stand behind it.
 *
 * @param string $secret Signing secret.
 * @param int    $ts     Issue time.
 * @param string $ua     User agent.
 * @param string $client Client key.
 * @return string
 */
function theme2exsel_core_shield_token_make( string $secret, int $ts, string $ua, string $client = '' ): string {
	return 'v1.' . $ts . '.' . substr( hash_hmac( 'sha256', 'v1|' . $ts . '|' . theme2exsel_core_shield_ua_hash( $ua ) . '|' . $client, $secret ), 0, 32 );
}

/**
 * '' when the token is good, otherwise the reason it is not.
 *
 * @param string $token  Token.
 * @param string $secret Signing secret.
 * @param int    $now    Current time.
 * @param string $ua     User agent.
 * @param string $client Client key.
 * @return string
 */
function theme2exsel_core_shield_token_problem( string $token, string $secret, int $now, string $ua, string $client = '' ): string {
	if ( '' === $token ) {
		return 'token_missing';
	}
	if ( ! preg_match( '/^v1\.(\d{10})\.([a-f0-9]{32})$/', $token, $m ) ) {
		return 'token_malformed';
	}
	$ts = (int) $m[1];
	if ( ! hash_equals( theme2exsel_core_shield_token_make( $secret, $ts, $ua, $client ), $token ) ) {
		return 'token_forged';
	}
	$age = $now - $ts;
	if ( $age < THEME2EXSEL_CORE_SHIELD_MIN_AGE ) {
		return 'token_too_fast';
	}
	if ( $age > THEME2EXSEL_CORE_SHIELD_MAX_AGE ) {
		return 'token_expired';
	}
	return '';
}

/**
 * Admin-post / admin-ajax actions that are machine loopbacks or switches, not messages.
 *
 * @param string $action Action name.
 * @return bool
 */
function theme2exsel_core_shield_skip_action( string $action ): bool {
	if ( 0 === strpos( $action, 'wp_async_' ) ) {
		return true;   // background-processing loopbacks
	}
	return in_array( $action, (array) apply_filters( 'theme2exsel_core_shield_skip_actions', array() ), true );
}

/**
 * Which protected form endpoint a non-REST request is, or '' for anything else.
 *
 * @param array $server $_SERVER.
 * @param array $post   $_POST.
 * @param array $get    $_GET.
 * @return string
 */
function theme2exsel_core_shield_protected_kind( array $server, array $post, array $get ): string {
	if ( 'POST' !== strtoupper( (string) ( $server['REQUEST_METHOD'] ?? '' ) ) ) {
		return '';
	}
	$script = basename( (string) wp_parse_url( (string) ( $server['SCRIPT_NAME'] ?? '' ), PHP_URL_PATH ) );
	$action = (string) ( is_scalar( $post['action'] ?? null ) ? $post['action'] : ( is_scalar( $get['action'] ?? null ) ? $get['action'] : '' ) );
	if ( 'wp-comments-post.php' === $script ) {
		return 'comment';
	}
	if ( 'wp-login.php' === $script ) {
		// WordPress dispatches on $_REQUEST['action'], where a POST value wins over the query string.
		$a = '' !== $action ? $action : 'login';
		if ( in_array( $a, array( 'register', 'lostpassword', 'retrievepassword' ), true ) ) {
			return 'wp-' . $a;
		}
		// A sign-in attempt. WordPress treats any unknown action as 'login', so only the handlers that never check a
		// password are left out. The authenticate backstop catches anything else.
		return isset( $post['log'] ) && ! in_array( $a, array( 'postpass', 'resetpass', 'rp', 'logout', 'confirmaction' ), true ) ? 'wp-login' : '';
	}
	if ( 'admin-post.php' === $script ) {
		if ( theme2exsel_core_shield_skip_action( $action ) ) {
			return '';
		}
		return 'admin-post:' . substr( (string) preg_replace( '/[^a-z0-9_-]/i', '', $action ), 0, 60 );
	}
	if ( 'admin-ajax.php' === $script ) {
		$known = array( 'elementor_pro_forms_send_form', 'wpforms_submit', 'cr_new_qna', 'ivole_submit_review' );
		if ( ! theme2exsel_core_shield_skip_action( $action ) && ( in_array( $action, $known, true )
			|| preg_match( '/(submit|send_?(mail|form|message|quote)|contact|enquir|inquir|quote_?request|request_?quote|subscribe|newsletter|register|signup|sign_up)/i', $action ) ) ) {
			return 'ajax:' . substr( (string) preg_replace( '/[^a-z0-9_-]/i', '', $action ), 0, 60 );
		}
		return '';
	}
	// A WPForms submission is recognised before any account or newsletter field, so adding one of those fields cannot
	// turn a contact form into a kind without the Turnstile check.
	if ( isset( $post['wpforms'] ) && is_array( $post['wpforms'] ) ) {
		return 'wpforms';
	}
	// Contact Form 7 also accepts a plain POST to any front-end URL (its no-JavaScript fallback); bots use that path when
	// only the REST route is gated. Judged later, see theme2exsel_core_shield_judge_on_parse().
	if ( isset( $post['_wpcf7'] ) ) {
		return 'cf7';
	}
	if ( isset( $post['woocommerce-register-nonce'] ) ) {
		return 'wc-register';
	}
	if ( isset( $post['woocommerce-lost-password-nonce'] ) ) {
		return 'wc-lostpassword';
	}
	// WooCommerce signs in whenever login, username and password are posted; its nonce may come from GET or _wpnonce.
	if ( isset( $post['woocommerce-login-nonce'] ) || isset( $post['login'], $post['username'], $post['password'] ) ) {
		return 'wc-login';
	}
	if ( isset( $post['_mc4wp_form_id'] ) ) {
		return 'mc4wp';
	}
	if ( isset( $post['comment_post_ID'] ) ) {
		return 'comment';
	}
	return '';
}

/**
 * Sign-in kinds: token only, no content scoring, no form rate (the failed-login lock covers them), no grace.
 *
 * @param string $kind Kind.
 * @return bool
 */
function theme2exsel_core_shield_is_login_kind( string $kind ): bool {
	return in_array( $kind, array( 'wp-login', 'wc-login' ), true );
}

/**
 * Account sign-up kinds (held by the sign-up hold).
 *
 * @param string $kind Kind.
 * @return bool
 */
function theme2exsel_core_shield_is_signup_kind( string $kind ): bool {
	return in_array( $kind, array( 'wp-register', 'wc-register' ), true );
}

/**
 * Set once the sign-in gate has judged this request, so the authenticate backstop does not spend the token twice.
 *
 * @param bool|null $set New value.
 * @return bool
 */
function theme2exsel_core_shield_login_judged( ?bool $set = null ): bool {
	static $done = false;
	if ( null !== $set ) {
		$done = $set;
	}
	return $done;
}

/**
 * Paths that list user names: author sitemaps (Yoast, Rank Math, core).
 *
 * @param string $uri Request URI.
 * @return bool
 */
function theme2exsel_core_shield_user_list_path( string $uri ): bool {
	$path = strtolower( (string) wp_parse_url( rawurldecode( $uri ), PHP_URL_PATH ) );
	return (bool) preg_match( '#/(author-sitemap[0-9]*\.xml|wp-sitemap-users-[0-9]+\.xml|sitemap-authors?\.xml)$#', $path );
}

/**
 * Contact forms that get the Turnstile check. Account, comment and newsletter forms keep the token-only gate.
 *
 * @param string $kind Kind.
 * @return bool
 */
function theme2exsel_core_shield_turnstile_kind( string $kind ): bool {
	if ( 0 === strpos( $kind, 'admin-post:' ) ) {
		return true;
	}
	if ( in_array( $kind, array( 'ajax:elementor_pro_forms_send_form', 'ajax:wpforms_submit', 'wpforms', 'cf7' ), true ) ) {
		return true;
	}
	// WordPress matches REST routes case-insensitively, so this does too.
	return (bool) preg_match( '#^rest:/+(contact-form-7/v1/contact-forms/\d+/feedback|metform/v1/entries/insert)#i', $kind );
}

/**
 * '' when a Cloudflare siteverify answer is a pass for one of this site's hosts, otherwise the reason. The widget's own
 * domain list already limits where it can be solved; the hostname check backs that up.
 *
 * @param array $answer Decoded siteverify response.
 * @param array $hosts  This site's hosts.
 * @return string
 */
function theme2exsel_core_shield_turnstile_verdict( array $answer, array $hosts ): string {
	if ( true !== ( $answer['success'] ?? null ) ) {
		return 'turnstile_failed';
	}
	$bare = static function ( string $h ): string {
		return (string) preg_replace( '/^www\./', '', strtolower( trim( $h ) ) );
	};
	$got  = $bare( (string) ( $answer['hostname'] ?? '' ) );
	foreach ( $hosts as $h ) {
		if ( '' !== $got && $got === $bare( (string) $h ) ) {
			return '';
		}
	}
	return 'turnstile_hostname';
}

/**
 * Kinds judged on parse_request (priority 15) instead of init. A CF7 REST submit also carries _wpcf7, and judging it at
 * init too would spend its single-use Turnstile answer before rest_pre_dispatch checks it. WordPress serves and exits a
 * REST request on parse_request priority 10; CF7 runs its page-post handler at priority 20. So whatever reaches 15 is not REST.
 *
 * @param string $kind Kind.
 * @return bool
 */
function theme2exsel_core_shield_judge_on_parse( string $kind ): bool {
	return 'cf7' === $kind;
}

/**
 * A REST write that is a public form (contact, quote, review, signup...), by route.
 *
 * @param string $route  Route.
 * @param string $method HTTP method.
 * @return bool
 */
function theme2exsel_core_shield_rest_form_route( string $route, string $method ): bool {
	if ( in_array( strtoupper( $method ), array( 'GET', 'HEAD', 'OPTIONS' ), true ) ) {
		return false;
	}
	$r = strtolower( $route );
	if ( 0 === strpos( $r, '/wc/store' ) ) {
		return false;   // Cart and checkout: WooCommerce's own Store API rate limiter handles these (enabled below).
	}
	return (bool) preg_match( '#^/contact-form-7/v1/contact-forms/\d+/feedback#', $r )
		|| (bool) preg_match( '#^/metform/v1/entries/insert#', $r )
		|| (bool) preg_match( '#^/dokan/v\d/stores/\d+/contact#', $r )
		|| (bool) preg_match( '#(submit|contact|enquir|inquir|quote|subscribe|newsletter|signup|register)#', $r );
}

/**
 * AI-agent, MCP, abilities, backup and AI-content routes: never open to anonymous callers.
 *
 * @param string $route Route.
 * @return bool
 */
function theme2exsel_core_shield_agent_route( string $route ): bool {
	$r = strtolower( $route );
	if ( preg_match( '#oauth|/\.well-known/#', $r ) ) {
		return false;   // OAuth handshakes must stay reachable.
	}
	$hit = (bool) preg_match(
		'#^/(mcp(/|$)|wp-abilities/|ai/v1|elementor-mcp-composer/|elementskit/mcp|elementskit/v1/mcp|elementor/v1/mcp|elementor/v1/angie|elementor/v1/agents-ready|elementor-ai/|getgenie/|ai1wm/|templately/v1/ai-content|dokan/v1/ai/|woocommerce/mcp|yoast/v1/ai)#',
		$r
	);
	return (bool) apply_filters( 'theme2exsel_core_shield_agent_route', $hit, $route );
}

/**
 * The form a submission targets, taken only from the field the handling plugin itself reads, so an extra field cannot
 * split one form's repetition counter. REST routes already carry the form id in the kind.
 *
 * @param string $kind Kind.
 * @param array  $post Posted fields.
 * @return string
 */
function theme2exsel_core_shield_form_identity( string $kind, array $post ): string {
	$field = '';
	if ( 'ajax:elementor_pro_forms_send_form' === $kind ) {
		$field = 'form_id';
	} elseif ( 'mc4wp' === $kind ) {
		$field = '_mc4wp_form_id';
	} elseif ( 'cf7' === $kind ) {
		$field = '_wpcf7';
	}
	if ( 'wpforms' === $kind || 'ajax:wpforms_submit' === $kind ) {
		$id = $post['wpforms']['id'] ?? '';
		return is_scalar( $id ) ? substr( (string) $id, 0, 40 ) : '';
	}
	if ( '' === $field || ! isset( $post[ $field ] ) || ! is_scalar( $post[ $field ] ) ) {
		return '';
	}
	return substr( (string) $post[ $field ], 0, 40 );
}

/**
 * True only when the PHP file being executed is a wp-admin screen of this install (not admin-ajax.php or admin-post.php,
 * which run for guests). Decided from the resolved script file, so no URL shape can fake it.
 *
 * @param string $script_filename SCRIPT_FILENAME.
 * @param string $abspath         ABSPATH.
 * @return bool
 */
function theme2exsel_core_shield_is_admin_screen( string $script_filename, string $abspath ): bool {
	if ( '' === $script_filename || '' === $abspath ) {
		return false;
	}
	$file  = realpath( $script_filename );
	$admin = realpath( rtrim( $abspath, '/\\' ) . '/wp-admin' );
	if ( false === $file || false === $admin ) {
		return false;
	}
	$file  = str_replace( '\\', '/', $file );
	$admin = rtrim( str_replace( '\\', '/', $admin ), '/' ) . '/';
	if ( 0 !== strpos( $file, $admin ) || '.php' !== substr( $file, -4 ) ) {
		return false;
	}
	return ! in_array( substr( $file, strlen( $admin ) ), array( 'admin-ajax.php', 'admin-post.php' ), true );
}

/**
 * Signed machine callbacks (payment webhooks, Meta, page-cache services, WooCommerce.com, Jetpack). Matched on the route's
 * namespace only, so a slug or id inside some other plugin's route can never claim the exemption.
 *
 * @param string $route Route.
 * @return bool
 */
function theme2exsel_core_shield_machine_route( string $route ): bool {
	$r = strtolower( $route );
	if ( preg_match( '#^/(wc/v\d+/(paypal-webhooks|webhooks|wc_paypal)|payments/woopay)(/|$)#', $r ) ) {
		return true;
	}
	if ( ! preg_match( '#^/([^/]+)#', $r, $m ) ) {
		return false;
	}
	return (bool) preg_match( '#^(wc-?paypal|paypal|ppcp|wc-ppcp|wc-stripe|stripe|wcpay|woopay|wc-klarna|klarna|kco|mollie|amazon-?pay|wc-facebook|facebook-for-woocommerce|fbe|litespeed|jetpack|wccom-site|wc-telemetry|wc-analytics|fb_api)$#', $m[1] );
}

/**
 * Obvious exploit strings in the path or query of a request (7G-style, conservative). '' or the rule name.
 *
 * @param string $uri Request URI.
 * @return string
 */
function theme2exsel_core_shield_waf_hit( string $uri ): string {
	$u     = strtolower( rawurldecode( rawurldecode( $uri ) ) );
	$rules = array(
		'sqli_union'   => '/union(\s|\+|\/\*.*?\*\/)+(all(\s|\+)+)?select/',
		'sqli_sleep'   => '/\b(sleep|benchmark|pg_sleep)\s*\(\s*\d|waitfor\s+delay\s+\'/',
		'traversal'    => '#(\.\./|\.\.\\\\){2,}|/etc/passwd|proc/self/environ|win\.ini#',
		'wrapper'      => '#(php|expect|phar|glob)://|data://text#',
		'xss'          => '/<\s*script\b|javascript\s*:|\bon(error|load)\s*=/',
		'php_exec'     => '/\b(base64_decode|shell_exec|passthru|proc_open)\s*\(|\beval\s*\(\s*(\$|base64|gzinflate|str_rot13)/',
		'jndi'         => '/\$\{jndi:/',
		'config_probe' => '/wp-config\.php|\.env(\b|$)|\/\.git\//',
		'globals'      => '/(^|[?&])(globals|_request|_server|_env)(=|\[)/',
	);
	foreach ( $rules as $name => $re ) {
		if ( preg_match( $re, $u ) ) {
			return $name;
		}
	}
	return '';
}

/**
 * Known attack-tool user agents. '' or the tool name.
 *
 * @param string $ua User agent.
 * @return string
 */
function theme2exsel_core_shield_bad_agent( string $ua ): string {
	if ( preg_match( '/(sqlmap|nikto|wpscan|nuclei|acunetix|nessus|openvas|zgrab|masscan|dirbuster|gobuster|feroxbuster|xrumer|hrumer|xevil|zennoposter|jorgee|w3af|havij|commix|fuzz faster|netsparker|appscan|hydra)/i', $ua, $m ) ) {
		return strtolower( $m[1] );
	}
	return '';
}

/**
 * Flatten posted fields into [name => string] (scalars only, secrets and tokens skipped, values kept whole).
 *
 * @param array  $post   Posted fields.
 * @param string $prefix Name prefix.
 * @return array
 */
function theme2exsel_core_shield_text_fields( array $post, string $prefix = '' ): array {
	$out = array();
	foreach ( $post as $k => $v ) {
		$name = $prefix . (string) $k;
		if ( is_array( $v ) ) {
			$out += theme2exsel_core_shield_text_fields( $v, $name . '.' );
			continue;
		}
		if ( ! is_scalar( $v ) || preg_match( '/(pass|pwd|nonce|token|_wp|t2xc_hv|t2xc_ts|g-recaptcha|cf-turnstile|captcha|card|cvc|iban)/i', $name ) ) {
			continue;
		}
		$out[ $name ] = (string) $v;   // Never truncated: inspection must see what the handler receives.
	}
	return $out;
}

/**
 * Writing systems that count as "foreign" in a message. The site's own language script is always allowed, so a store
 * selling in Greek or Russian is never penalised for its customers' language.
 *
 * @return string[] Allowed Unicode script names.
 */
function theme2exsel_core_shield_allowed_scripts(): array {
	$map     = array(
		'ru' => array( 'Cyrillic' ),
		'uk' => array( 'Cyrillic' ),
		'bg' => array( 'Cyrillic' ),
		'sr' => array( 'Cyrillic' ),
		'mk' => array( 'Cyrillic' ),
		'be' => array( 'Cyrillic' ),
		'kk' => array( 'Cyrillic' ),
		'el' => array( 'Greek' ),
		'ar' => array( 'Arabic' ),
		'fa' => array( 'Arabic' ),
		'ur' => array( 'Arabic' ),
		'he' => array( 'Hebrew' ),
		'zh' => array( 'Han' ),
		'ja' => array( 'Han', 'Hiragana', 'Katakana' ),
		'ko' => array( 'Hangul', 'Han' ),
		'th' => array( 'Thai' ),
		'hi' => array( 'Devanagari' ),
		'mr' => array( 'Devanagari' ),
		'ne' => array( 'Devanagari' ),
		'bn' => array( 'Bengali' ),
		'hy' => array( 'Armenian' ),
		'ka' => array( 'Georgian' ),
	);
	$lang    = strtolower( substr( (string) get_locale(), 0, 2 ) );
	$allowed = $map[ $lang ] ?? array();
	return array_values( array_unique( array_map( 'strval', (array) apply_filters( 'theme2exsel_core_shield_allowed_scripts', $allowed ) ) ) );
}

/**
 * Score a submission's content. Rules follow Antispam Bee's shape: a rule is a set of field regexes that must ALL match.
 *
 * @param array $fields Flattened text fields.
 * @param array $cfg    allowed_scripts => string[].
 * @return array { score: int, hits: string[] }
 */
function theme2exsel_core_shield_content_score( array $fields, array $cfg = array() ): array {
	$score  = 0;
	$hits   = array();
	$emails = array();
	$names  = array();
	$texts  = array();
	foreach ( $fields as $k => $v ) {
		if ( strlen( (string) $v ) > THEME2EXSEL_CORE_SHIELD_MAX_FIELD ) {
			return array(
				'score' => 100,
				'hits'  => array( 'oversize_field' ),
			);
		}
		$v = trim( (string) $v );
		if ( '' === $v ) {
			continue;
		}
		if ( filter_var( $v, FILTER_VALIDATE_EMAIL ) ) {
			$emails[] = strtolower( $v );
		} elseif ( preg_match( '/(^|[._-])(name|author|first|last|company)/i', (string) $k ) ) {
			$names[] = $v;
		} else {
			$texts[] = $v;
		}
	}
	$body  = implode( "\n", $texts );
	$all   = implode( "\n", array_merge( $texts, $names, $emails ) );
	$email = implode( ' ', $emails );
	$name  = implode( ' ', $names );

	$add = static function ( int $points, string $why ) use ( &$score, &$hits ) {
		$score += $points;
		$hits[] = $why;
	};

	// 1. Spam-tool fingerprints anywhere.
	if ( preg_match( '/(xrumer|hrumer|xevil|zennoposter|gsa[-_ ]?ser|senuke|scrapebox)/i', $all ) ) {
		$add( 100, 'spam_tool_marker' );
	}

	// 2. Writing system: mostly-other-script text is a classic bot-wave signature. Script alone never blocks a real
	// enquiry: it needs a second signal (a short message with no figures or contact details).
	$letters = preg_match_all( '/\p{L}/u', $body );
	if ( $letters >= 6 ) {
		$foreign = 0;
		$allowed = $cfg['allowed_scripts'] ?? array();
		foreach ( array( 'Cyrillic', 'Han', 'Hangul', 'Hiragana', 'Katakana', 'Arabic', 'Hebrew', 'Thai', 'Devanagari', 'Bengali', 'Greek', 'Armenian', 'Georgian' ) as $script ) {
			if ( ! in_array( $script, $allowed, true ) ) {
				$foreign += (int) preg_match_all( '/\p{' . $script . '}/u', $body );
			}
		}
		if ( $foreign / max( 1, $letters ) >= 0.3 ) {
			$add( 45, 'foreign_script' );
			if ( preg_match_all( '/./su', $body ) < 80 && ! preg_match( '/\d|@|https?:/', $body ) ) {
				$add( 20, 'short_foreign_no_detail' );
			}
		}
	}

	// 3. Links: one is normal for a business, three or more or any markup link is not.
	$links = preg_match_all( '#(https?://|www\.)\S+#i', $body );
	if ( preg_match( '#\[url[=\]]|<a\s+href|\[link=#i', $body ) ) {
		$add( 70, 'markup_link' );
	} elseif ( $links >= 3 ) {
		$add( 60, 'many_links' );
	} elseif ( $links >= 1 ) {
		$add( 10, 'link' );
	}
	if ( preg_match( '#https?://(bit\.ly|goo\.gl|tinyurl\.com|t\.co|cutt\.ly|shorturl\.\w+|is\.gd|rb\.gy|t\.me)/#i', $body ) ) {
		$add( 40, 'short_link' );
	}

	// 4. Antispam Bee-style multi-field patterns plus common B2B form-spam vocabulary.
	$patterns = array(
		array( 'body' => '/\b(viagra|cialis|casino|porn|xxx|escort|sex\s?dating|onlyfans|lottery|lotto|pharmacy)\b/i', 'w' => 60, 'why' => 'adult_pharma_gambling' ),
		array( 'body' => '/\b(crypto|bitcoin|btc|usdt|forex|binary option|airdrop)\b.*\b(invest|profit|earn|wallet|trade)\b/is', 'w' => 50, 'why' => 'crypto_pitch' ),
		array( 'body' => '/\b(seo (services|agency|expert)|backlinks?|guest post|rank(ing)? (your|on) (website|google)|page one of google|web ?traffic|targeted (visitors|traffic)|domain authority|link building)\b/i', 'w' => 50, 'why' => 'seo_pitch' ),
		array( 'body' => '/\b(web (design|development) services|app development company|virtual assistant services|lead generation services|outsourc\w+ (to|services))\b/i', 'w' => 30, 'why' => 'service_pitch' ),
		array( 'body' => '/\b(moncler|vuitton|burberry|prada|ray ban|oakley|replica|handbags? outlet)\b/i', 'w' => 50, 'why' => 'counterfeit' ),
		array( 'body' => '/\b[a-z]{30,}\b/i', 'w' => 40, 'why' => 'gibberish_token' ),
		array( 'email' => '/@(mail\.ru|yandex\.|rambler\.ru|bk\.ru|list\.ru|inbox\.ru)/i', 'body' => '/\b(dating|sex|lotto|pharmacy|casino|crypto|seo)\b/i', 'w' => 60, 'why' => 'ru_mail_spam_words' ),
		array( 'email' => '/@(mailinator|guerrillamail|sharklasers|10minutemail|yopmail|temp-?mail|trashmail|dispostable|getnada|maildrop|throwawaymail|fakeinbox|mohmal|emailondeck)\./i', 'w' => 40, 'why' => 'disposable_email' ),
		array( 'name' => '/^[A-Z][a-z]+\d{3,4}$/', 'email' => '/@(g)mail\.com$/i', 'w' => 30, 'why' => 'bot_name_shape' ),
		array( 'name' => '/(https?:|www\.|\.com\b|\.ru\b)/i', 'w' => 70, 'why' => 'link_in_name' ),
	);
	$fieldmap = array(
		'body'  => $body,
		'email' => $email,
		'name'  => $name,
	);
	foreach ( $patterns as $p ) {
		$match = true;
		foreach ( array( 'body', 'email', 'name' ) as $f ) {
			if ( isset( $p[ $f ] ) && ( '' === $fieldmap[ $f ] || ! preg_match( $p[ $f ], $fieldmap[ $f ] ) ) ) {
				$match = false;
				break;
			}
		}
		if ( $match ) {
			$add( (int) $p['w'], (string) $p['why'] );
		}
	}

	// 5. Header injection attempts in any single-line field.
	if ( preg_match( '/(\r|\n)\s*(bcc|cc|to|content-type)\s*:/i', $email . "\n" . $name ) ) {
		$add( 100, 'header_injection' );
	}
	return array(
		'score' => $score,
		'hits'  => $hits,
	);
}

/**
 * Sliding-window estimate: this window's count plus the previous window's, weighted by how much of it still overlaps.
 *
 * @param int $current  This window's count.
 * @param int $previous The previous window's count.
 * @param int $now      Current time.
 * @param int $window   Window length.
 * @return int
 */
function theme2exsel_core_shield_sliding_total( int $current, int $previous, int $now, int $window ): int {
	$window  = max( 1, $window );
	$elapsed = ( $now % $window ) / $window;
	return (int) floor( $current + $previous * ( 1 - $elapsed ) );
}

/**
 * Whether an IP is in a list of IPs and CIDR ranges (IPv4 or IPv6).
 *
 * @param string   $ip   Client IP.
 * @param string[] $list Entries such as 203.0.113.7 or 198.51.100.0/24.
 * @return bool
 */
function theme2exsel_core_shield_ip_listed( string $ip, array $list ): bool {
	$bin = @inet_pton( $ip ); // phpcs:ignore WordPress.PHP.NoSilencedErrors.Discouraged -- malformed input is expected; false is handled.
	if ( false === $bin ) {
		return false;
	}
	foreach ( $list as $entry ) {
		$entry = trim( (string) $entry );
		if ( '' === $entry ) {
			continue;
		}
		$parts = explode( '/', $entry, 2 );
		$net   = @inet_pton( $parts[0] ); // phpcs:ignore WordPress.PHP.NoSilencedErrors.Discouraged
		if ( false === $net || strlen( $net ) !== strlen( $bin ) ) {
			continue;
		}
		$bits = isset( $parts[1] ) && ctype_digit( $parts[1] ) ? (int) $parts[1] : strlen( $bin ) * 8;
		$bits = min( $bits, strlen( $bin ) * 8 );
		$full = intdiv( $bits, 8 );
		if ( substr( $bin, 0, $full ) !== substr( $net, 0, $full ) ) {
			continue;
		}
		$rest = $bits % 8;
		if ( 0 === $rest || ( ( ord( $bin[ $full ] ) ^ ord( $net[ $full ] ) ) & ( 0xFF << ( 8 - $rest ) ) & 0xFF ) === 0 ) {
			return true;
		}
	}
	return false;
}

/* ------------------------------------------------------------------------------------------------------------------
 * Runtime
 * ---------------------------------------------------------------------------------------------------------------- */

if ( theme2exsel_core_enabled( 'shield' ) && ! ( defined( 'THEME2EXSEL_CORE_SHIELD_OFF' ) && THEME2EXSEL_CORE_SHIELD_OFF ) ) {

	/**
	 * Signing secret, derived from wp-config's keys.
	 *
	 * @return string
	 */
	function theme2exsel_core_shield_secret(): string {
		static $secret = '';
		if ( '' === $secret ) {
			$base = ( defined( 'SECURE_AUTH_KEY' ) ? SECURE_AUTH_KEY : '' ) . ( defined( 'SECURE_AUTH_SALT' ) ? SECURE_AUTH_SALT : '' );
			if ( strlen( $base ) < 32 && function_exists( 'wp_salt' ) ) {
				$base = wp_salt( 'secure_auth' );
			}
			$secret = hash_hmac( 'sha256', 't2xc-shield-v1', $base . ABSPATH );
		}
		return $secret;
	}

	/**
	 * The client IP. Behind a proxy or CDN, name the header that carries the visitor's IP with the constant
	 * THEME2EXSEL_CORE_SHIELD_PROXY_HEADER (for example 'HTTP_CF_CONNECTING_IP') or the filter of the same purpose.
	 *
	 * @return string
	 */
	function theme2exsel_core_shield_client_ip(): string {
		static $ip = null;
		if ( null !== $ip ) {
			return $ip;
		}
		$ip     = isset( $_SERVER['REMOTE_ADDR'] ) ? sanitize_text_field( wp_unslash( $_SERVER['REMOTE_ADDR'] ) ) : '';
		$header = defined( 'THEME2EXSEL_CORE_SHIELD_PROXY_HEADER' ) ? (string) THEME2EXSEL_CORE_SHIELD_PROXY_HEADER : '';
		$header = (string) apply_filters( 'theme2exsel_core_shield_proxy_header', $header );
		if ( '' !== $header && ! empty( $_SERVER[ $header ] ) ) {
			$first = trim( explode( ',', sanitize_text_field( wp_unslash( $_SERVER[ $header ] ) ) )[0] );
			if ( filter_var( $first, FILTER_VALIDATE_IP ) ) {
				$ip = $first;
			}
		}
		return $ip;
	}

	/**
	 * A keyed hash of the client IP (no raw IP in any stored key).
	 *
	 * @return string
	 */
	function theme2exsel_core_shield_client_key(): string {
		return substr( hash_hmac( 'sha256', theme2exsel_core_shield_client_ip(), theme2exsel_core_shield_secret() ), 0, 20 );
	}

	/**
	 * The site calling itself, or an IP on the always-allowed list.
	 *
	 * @return bool
	 */
	function theme2exsel_core_shield_trusted(): bool {
		$ip = theme2exsel_core_shield_client_ip();
		if ( '' === $ip ) {
			return false;
		}
		$server = isset( $_SERVER['SERVER_ADDR'] ) ? sanitize_text_field( wp_unslash( $_SERVER['SERVER_ADDR'] ) ) : '';
		if ( $ip === $server || '127.0.0.1' === $ip || '::1' === $ip ) {
			return true;   // The site calling itself (cron, background loopbacks).
		}
		return theme2exsel_core_shield_ip_listed( $ip, theme2exsel_core_lines( 'shield', 'allow_ips' ) );
	}

	/**
	 * The user agent (truncated).
	 *
	 * @return string
	 */
	function theme2exsel_core_shield_ua(): string {
		return substr( isset( $_SERVER['HTTP_USER_AGENT'] ) ? sanitize_text_field( wp_unslash( $_SERVER['HTTP_USER_AGENT'] ) ) : '', 0, 512 );
	}

	/**
	 * Record a decision. Fires theme2exsel_core_shield_event for logging plugins; blocks also go to a small ring buffer
	 * (last 100, option t2xc_shield_log, not autoloaded) read by `wp theme2exsel-shield log`. Never the submitted text,
	 * never the full IP.
	 *
	 * @param string $event allow | block | grace | warn | login_failed.
	 * @param array  $data  Details.
	 */
	function theme2exsel_core_shield_log( string $event, array $data = array() ) {
		$ip    = theme2exsel_core_shield_client_ip();
		$mask  = filter_var( $ip, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4 ) ? preg_replace( '/\.\d+$/', '.0', $ip ) : substr( $ip, 0, 19 ) . '::';
		$uri   = isset( $_SERVER['REQUEST_URI'] ) ? sanitize_text_field( wp_unslash( $_SERVER['REQUEST_URI'] ) ) : '';
		$entry = array_merge(
			array(
				'ts'    => gmdate( 'c' ),
				'event' => $event,
				'net'   => $mask,
				'uri'   => substr( (string) strtok( $uri, '?' ), 0, 160 ),
			),
			$data
		);
		do_action( 'theme2exsel_core_shield_event', $event, $entry );
		if ( 'block' !== $event ) {
			return;
		}
		$log   = get_option( 't2xc_shield_log', array() );
		$log   = is_array( $log ) ? array_slice( $log, -99 ) : array();
		$log[] = $entry;
		update_option( 't2xc_shield_log', $log, false );
	}

	/**
	 * Fixed-window counter key: the window number is part of the key, so a window ends on time however often it is bumped.
	 *
	 * @param string $bucket  Counter name.
	 * @param int    $window  Window length in seconds.
	 * @param string $subject Subject (defaults to the client key).
	 * @return string
	 */
	function theme2exsel_core_shield_window_key( string $bucket, int $window, string $subject = '' ): string {
		return 't2xc_s_' . $bucket . '_' . intdiv( time(), max( 1, $window ) ) . '_' . ( '' !== $subject ? $subject : theme2exsel_core_shield_client_key() );
	}

	/**
	 * Count one event in a fixed window and return the count. Transients are not atomic: under a burst a count can come
	 * out a little low, which only loosens a limit slightly and never blocks a real user wrongly.
	 *
	 * @param string $bucket  Counter name.
	 * @param int    $window  Window length.
	 * @param string $subject Subject.
	 * @return int
	 */
	function theme2exsel_core_shield_bump( string $bucket, int $window, string $subject = '' ): int {
		$key   = theme2exsel_core_shield_window_key( $bucket, $window, $subject );
		$count = (int) get_transient( $key ) + 1;
		set_transient( $key, $count, $window );
		return $count;
	}

	/**
	 * Count this request and return the requests seen in the last $window seconds (sliding window). Fixed windows alone
	 * let a burst split across a boundary reach almost twice a limit.
	 *
	 * @param string $bucket Counter name.
	 * @param int    $window Window length.
	 * @return int
	 */
	function theme2exsel_core_shield_recent( string $bucket, int $window ): int {
		$window = max( 1, $window );
		$now    = time();
		$slot   = intdiv( $now, $window );
		$who    = theme2exsel_core_shield_client_key();
		$key    = 't2xc_s_' . $bucket . '_' . $slot . '_' . $who;
		$count  = (int) get_transient( $key ) + 1;
		set_transient( $key, $count, 2 * $window );   // Kept through the next window, where it is the previous count.
		return theme2exsel_core_shield_sliding_total( $count, (int) get_transient( 't2xc_s_' . $bucket . '_' . ( $slot - 1 ) . '_' . $who ), $now, $window );
	}

	/**
	 * Refuse a submission: a WP_Error for REST, JSON for AJAX, otherwise a plain error page.
	 *
	 * @param string $reason Reason code.
	 * @param int    $status HTTP status.
	 * @param bool   $rest   Return a WP_Error instead of exiting.
	 * @return WP_Error|void
	 */
	function theme2exsel_core_shield_refuse( string $reason, int $status = 403, bool $rest = false ) {
		$contact = (string) theme2exsel_core_identity( 'email' );
		if ( 429 === $status ) {
			$text = __( 'Too many attempts from your connection. Please wait a few minutes and try again.', 'theme2exsel-core' );
		} elseif ( 'signup_held' === $reason ) {
			$text = __( 'New accounts cannot be opened for a few minutes. Please try again shortly.', 'theme2exsel-core' );
		} elseif ( '' !== $contact ) {
			/* translators: %s: store email address */
			$text = sprintf( __( 'Sorry, we could not accept this submission. Please make sure JavaScript is enabled, wait a moment and try again, or email us at %s.', 'theme2exsel-core' ), $contact );
		} else {
			$text = __( 'Sorry, we could not accept this submission. Please make sure JavaScript is enabled, wait a moment and try again.', 'theme2exsel-core' );
		}
		if ( $rest ) {
			return new WP_Error( 't2xc_shield_' . $reason, $text, array( 'status' => $status ) );
		}
		$accept = isset( $_SERVER['HTTP_ACCEPT'] ) ? sanitize_text_field( wp_unslash( $_SERVER['HTTP_ACCEPT'] ) ) : '';
		if ( wp_doing_ajax() || false !== stripos( $accept, 'application/json' ) ) {
			wp_send_json(
				array(
					'success' => false,
					'data'    => array( 'message' => $text ),
					'message' => $text,
				),
				$status
			);
		}
		nocache_headers();
		wp_die( esc_html( $text ), esc_html__( 'Submission not accepted', 'theme2exsel-core' ), array( 'response' => (int) $status, 'back_link' => true ) );
	}

	/**
	 * Turnstile keys from the module settings. Empty array when Turnstile is not configured (both keys are needed).
	 *
	 * @return array
	 */
	function theme2exsel_core_shield_turnstile_keys(): array {
		$site   = trim( (string) theme2exsel_core_get( 'shield', 'turnstile_site', '' ) );
		$secret = trim( (string) theme2exsel_core_get( 'shield', 'turnstile_secret', '' ) );
		return ( '' !== $site && '' !== $secret ) ? array( 'site' => $site, 'secret' => $secret ) : array();
	}

	/**
	 * '' to allow, or the refusal reason. Runs only for contact-form kinds and only when keys are set.
	 *
	 * @param string $kind Kind.
	 * @param array  $post Posted fields.
	 * @return string
	 */
	function theme2exsel_core_shield_turnstile_check( string $kind, array $post ): string {
		$keys = theme2exsel_core_shield_turnstile_keys();
		if ( ! $keys || ! (bool) apply_filters( 'theme2exsel_core_shield_turnstile_kind', theme2exsel_core_shield_turnstile_kind( $kind ), $kind ) ) {
			return '';
		}
		$resp = $post['cf-turnstile-response'] ?? '';
		$resp = is_scalar( $resp ) ? trim( (string) $resp ) : '';
		if ( '' === $resp ) {
			// Pages cached before Turnstile was switched on carry no widget; for two hours a missing answer falls through
			// to the token, content and rate layers, like the token grace on first install.
			$since = (int) get_option( 't2xc_shield_ts_since', 0 );
			if ( ! $since ) {
				$since = time();
				update_option( 't2xc_shield_ts_since', $since, false );
			}
			if ( time() - $since < 2 * HOUR_IN_SECONDS ) {
				theme2exsel_core_shield_log( 'grace', array( 'kind' => $kind, 'why' => 'turnstile_missing' ) );
				return '';
			}
			return 'turnstile_missing';
		}
		if ( strlen( $resp ) > 2048 ) {
			return 'turnstile_failed';
		}
		$r = wp_remote_post(
			'https://challenges.cloudflare.com/turnstile/v0/siteverify',
			array(
				'timeout' => 8,
				'body'    => array(
					'secret'   => $keys['secret'],
					'response' => $resp,
					'remoteip' => theme2exsel_core_shield_client_ip(),
				),
			)
		);
		if ( is_wp_error( $r ) || 200 !== (int) wp_remote_retrieve_response_code( $r ) ) {
			// Cloudflare unreachable from this server (not something a visitor can cause): the token, content and rate
			// layers still decide, and the miss is logged.
			theme2exsel_core_shield_log( 'warn', array( 'kind' => $kind, 'why' => 'turnstile_unreachable' ) );
			return '';
		}
		$answer = json_decode( (string) wp_remote_retrieve_body( $r ), true );
		$answer = is_array( $answer ) ? $answer : array();
		$hosts  = array( (string) wp_parse_url( home_url(), PHP_URL_HOST ), (string) wp_parse_url( site_url(), PHP_URL_HOST ) );
		$why    = theme2exsel_core_shield_turnstile_verdict( $answer, $hosts );
		if ( '' !== $why ) {
			$codes = array_filter( (array) ( $answer['error-codes'] ?? array() ), 'is_string' );
			theme2exsel_core_shield_log( 'block', array( 'kind' => $kind, 'why' => $why, 'codes' => array_slice( $codes, 0, 4 ) ) );
		}
		return $why;
	}

	/**
	 * Whether a maintenance hold is on ('checkout' or 'signup'): option t2xc_shield_hold_<what> holds a unix end time.
	 *
	 * @param string $what checkout | signup.
	 * @return bool
	 */
	function theme2exsel_core_shield_held( string $what ): bool {
		return (int) get_option( 't2xc_shield_hold_' . $what, 0 ) > time();
	}

	/**
	 * The full gate for one guest form submission. '' to allow, or the refusal reason.
	 *
	 * @param string $kind Kind.
	 * @param array  $post Posted fields (unslashed).
	 * @return string
	 */
	function theme2exsel_core_shield_judge_submission( string $kind, array $post ): string {
		$login = theme2exsel_core_shield_is_login_kind( $kind );
		if ( theme2exsel_core_shield_is_signup_kind( $kind ) && theme2exsel_core_shield_held( 'signup' ) ) {
			theme2exsel_core_shield_log( 'block', array( 'kind' => $kind, 'why' => 'signup_held' ) );
			return 'signup_held';
		}
		if ( ! $login && ( theme2exsel_core_shield_bump( 'sub10m', 10 * MINUTE_IN_SECONDS ) > 6 || theme2exsel_core_shield_bump( 'sub1d', DAY_IN_SECONDS ) > 30 ) ) {
			theme2exsel_core_shield_log( 'block', array( 'kind' => $kind, 'why' => 'rate' ) );
			return 'rate';
		}
		$raw     = $post[ THEME2EXSEL_CORE_SHIELD_FIELD ] ?? ( isset( $_COOKIE[ THEME2EXSEL_CORE_SHIELD_FIELD ] ) ? sanitize_text_field( wp_unslash( $_COOKIE[ THEME2EXSEL_CORE_SHIELD_FIELD ] ) ) : '' );
		$token   = is_scalar( $raw ) ? (string) $raw : '';
		$problem = theme2exsel_core_shield_token_problem( $token, theme2exsel_core_shield_secret(), time(), theme2exsel_core_shield_ua(), theme2exsel_core_shield_client_key() );
		if ( '' === $problem ) {
			// One counter per token for its whole life, not per time window, so the cap cannot reset part way through a
			// token's validity. It outlives the token by a minute, so a late replay is still counted.
			$use_key = 't2xc_s_tok_' . substr( hash( 'sha256', $token ), 0, 32 );
			$uses    = (int) get_transient( $use_key ) + 1;
			set_transient( $use_key, $uses, THEME2EXSEL_CORE_SHIELD_MAX_AGE + MINUTE_IN_SECONDS );
			if ( $uses > THEME2EXSEL_CORE_SHIELD_MAX_USES ) {
				$problem = 'token_replayed';
			}
		}
		// Pages cached before the module was switched on carry no shield script; for two hours a missing token falls
		// through to content scoring.
		$installed = (int) get_option( 't2xc_shield_installed', 0 );
		if ( ! $installed ) {
			$installed = time();
			update_option( 't2xc_shield_installed', $installed, false );
		}
		if ( 'token_missing' === $problem && ! $login && time() - $installed < 2 * HOUR_IN_SECONDS ) {
			theme2exsel_core_shield_log( 'grace', array( 'kind' => $kind ) );
			$problem = '';
		}
		if ( '' !== $problem ) {
			theme2exsel_core_shield_log( 'block', array( 'kind' => $kind, 'why' => $problem ) );
			return $problem;
		}
		if ( $login ) {
			return '';   // The password check and the failed-login lock take it from here.
		}
		$ts_why = theme2exsel_core_shield_turnstile_check( $kind, $post );
		if ( '' !== $ts_why ) {
			return $ts_why;
		}
		$fields = theme2exsel_core_shield_text_fields( $post );
		$result = theme2exsel_core_shield_content_score( $fields, array( 'allowed_scripts' => theme2exsel_core_shield_allowed_scripts() ) );
		// Repetition: the same body from the same client three times an hour blocks; the same body from many clients on
		// the same form is only supporting evidence, so short common phrases cannot block strangers.
		$body = '';
		foreach ( $fields as $k => $v ) {
			if ( preg_match( '/(message|comment|body|content|question|enquiry|textarea)/i', (string) $k ) ) {
				$body .= $v;
			}
		}
		if ( strlen( trim( $body ) ) >= 40 ) {
			$form_id = theme2exsel_core_shield_form_identity( $kind, $post );
			$digest  = substr( hash( 'sha256', $kind . '|' . $form_id . '|' . strtolower( (string) preg_replace( '/\s+/', ' ', trim( $body ) ) ) ), 0, 20 );
			if ( theme2exsel_core_shield_bump( 'msgme', HOUR_IN_SECONDS, $digest . theme2exsel_core_shield_client_key() ) >= 3 ) {
				$result['score'] += 60;
				$result['hits'][] = 'repeated_by_sender';
			}
			if ( theme2exsel_core_shield_bump( 'msgall', HOUR_IN_SECONDS, $digest ) >= 5 ) {
				$result['score'] += 25;
				$result['hits'][] = 'repeated_campaign';
			}
		}
		$result = (array) apply_filters( 'theme2exsel_core_shield_content_result', $result, $kind, $fields );
		if ( (int) ( $result['score'] ?? 0 ) >= THEME2EXSEL_CORE_SHIELD_BLOCK_AT ) {
			theme2exsel_core_shield_log( 'block', array( 'kind' => $kind, 'why' => 'content', 'score' => (int) $result['score'], 'hits' => (array) ( $result['hits'] ?? array() ) ) );
			return 'content';
		}
		theme2exsel_core_shield_log( 'allow', array( 'kind' => $kind, 'score' => (int) ( $result['score'] ?? 0 ) ) );
		return '';
	}

	/* ---- Helpers for other modules' own forms ---- */

	/**
	 * Honeypot and timestamp fields for a public form. Cache-safe: the timestamp is signed but bound to nothing per
	 * visitor, so a cached page keeps working; it is a minimum fill-time trap, and the JavaScript token, content scoring
	 * and rates stand behind it. Callers: function_exists( 'theme2exsel_core_shield_form_fields' ) first.
	 *
	 * @return string HTML.
	 */
	function theme2exsel_core_shield_form_fields(): string {
		$ts  = time();
		$sig = substr( hash_hmac( 'sha256', 'form|' . $ts, theme2exsel_core_shield_secret() ), 0, 24 );
		return '<span class="t2xc-hp" aria-hidden="true" style="position:absolute!important;left:-9999px!important;top:auto!important;width:1px!important;height:1px!important;overflow:hidden!important">'
			. '<label>' . esc_html__( 'Leave this field empty', 'theme2exsel-core' )
			. ' <input type="text" name="t2xc_website" value="" tabindex="-1" autocomplete="off"></label></span>'
			. '<input type="hidden" name="t2xc_ts" value="' . esc_attr( $ts . '.' . $sig ) . '">';
	}

	/**
	 * Whether a public form submission passes the honeypot, the timing trap and (for guests) content scoring.
	 * Callers: function_exists( 'theme2exsel_core_shield_form_ok' ) first, or use do_action( 't2xc_shield_check_form', $post ).
	 *
	 * @param array $post Posted fields (unslashed).
	 * @return bool
	 */
	function theme2exsel_core_shield_form_ok( array $post ): bool {
		$why = '';
		$hp  = $post['t2xc_website'] ?? '';
		$ts  = $post['t2xc_ts'] ?? '';
		if ( ! is_scalar( $hp ) || '' !== trim( (string) $hp ) ) {
			$why = 'honeypot';
		} elseif ( ! is_scalar( $ts ) || ! preg_match( '/^(\d{9,11})\.([a-f0-9]{24})$/', (string) $ts, $m )
			|| ! hash_equals( substr( hash_hmac( 'sha256', 'form|' . $m[1], theme2exsel_core_shield_secret() ), 0, 24 ), $m[2] ) ) {
			$why = 'form_stamp';
		} else {
			$age = time() - (int) $m[1];
			if ( $age < THEME2EXSEL_CORE_SHIELD_MIN_AGE ) {
				$why = 'form_too_fast';
			} elseif ( $age > THEME2EXSEL_CORE_SHIELD_FORM_MAX_AGE ) {
				$why = 'form_expired';
			}
		}
		if ( '' === $why && ! is_user_logged_in() && ! theme2exsel_core_shield_trusted() ) {
			$result = theme2exsel_core_shield_content_score( theme2exsel_core_shield_text_fields( $post ), array( 'allowed_scripts' => theme2exsel_core_shield_allowed_scripts() ) );
			if ( $result['score'] >= THEME2EXSEL_CORE_SHIELD_BLOCK_AT ) {
				$why = 'content';
			}
		}
		if ( '' !== $why ) {
			theme2exsel_core_shield_log( 'block', array( 'kind' => 'form_check', 'why' => $why ) );
			return false;
		}
		return true;
	}

	/* do_action( 't2xc_shield_check_form', $post ): refuses the request when the form check fails. */
	add_action(
		't2xc_shield_check_form',
		static function ( $post = null ) {
			$post = is_array( $post ) ? $post : wp_unslash( $_POST ); // phpcs:ignore WordPress.Security.NonceVerification.Missing -- the calling handler verifies its own nonce.
			if ( ! theme2exsel_core_shield_form_ok( (array) $post ) ) {
				theme2exsel_core_shield_refuse( 'form_check' );
			}
		}
	);

	/* ---- 0. Bans and rate limits ---- */

	/**
	 * Whether the request carries a WordPress sign-in cookie (not yet proven).
	 *
	 * @return bool
	 */
	function theme2exsel_core_shield_has_login_cookie(): bool {
		foreach ( array_keys( $_COOKIE ) as $c ) {
			if ( 0 === strpos( (string) $c, 'wordpress_logged_in_' ) ) {
				return true;
			}
		}
		return false;
	}

	/**
	 * Ban the client for a while.
	 *
	 * @param string $why  Reason.
	 * @param int    $secs Seconds.
	 */
	function theme2exsel_core_shield_ban( string $why, int $secs ) {
		set_transient( 't2xc_s_ban_' . theme2exsel_core_shield_client_key(), $why, $secs );
		theme2exsel_core_shield_log( 'block', array( 'why' => 'ban:' . $why, 'secs' => $secs ) );
	}

	/**
	 * The current ban reason, or ''.
	 *
	 * @return string
	 */
	function theme2exsel_core_shield_banned(): string {
		return (string) get_transient( 't2xc_s_ban_' . theme2exsel_core_shield_client_key() );
	}

	/** 429 with Retry-After; a plain body so a flood never renders a theme. */
	function theme2exsel_core_shield_too_many() {
		status_header( 429 );
		header( 'Retry-After: ' . THEME2EXSEL_CORE_SHIELD_BAN_SECS );
		header( 'Cache-Control: no-store' );
		header( 'Content-Type: text/plain; charset=utf-8' );
		exit( esc_html__( 'Too many requests from your connection. Please wait a few minutes and try again.', 'theme2exsel-core' ) );
	}

	/** Count this request against the per-IP flood limit. */
	function theme2exsel_core_shield_flood_gate() {
		if ( theme2exsel_core_shield_recent( 'rq1m', MINUTE_IN_SECONDS ) > THEME2EXSEL_CORE_SHIELD_RQ_PER_MIN ) {
			theme2exsel_core_shield_ban( 'flood', THEME2EXSEL_CORE_SHIELD_BAN_SECS );
			theme2exsel_core_shield_too_many();
		}
	}

	/**
	 * Signed-in users and the site itself are never limited.
	 *
	 * @return bool
	 */
	function theme2exsel_core_shield_limits_apply(): bool {
		return ! ( ( defined( 'WP_CLI' ) && WP_CLI ) || wp_doing_cron() || is_user_logged_in() || theme2exsel_core_shield_trusted() );
	}

	add_action(
		'init',
		static function () {
			if ( ! theme2exsel_core_shield_limits_apply() ) {
				return;
			}
			if ( theme2exsel_core_shield_has_login_cookie() ) {   // A sign-in cookie that is not a signed-in user is banned and counted after all.
				if ( '' !== theme2exsel_core_shield_banned() ) {
					theme2exsel_core_shield_too_many();
				}
				theme2exsel_core_shield_flood_gate();
			}
			if ( isset( $_GET['s'] ) && theme2exsel_core_shield_recent( 'srch1m', MINUTE_IN_SECONDS ) > THEME2EXSEL_CORE_SHIELD_SEARCH_PER_MIN ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- counting only.
				theme2exsel_core_shield_log( 'block', array( 'why' => 'search_rate' ) );
				theme2exsel_core_shield_too_many();
			}
		},
		-2000
	);

	/*
	 * Checkout hold and per-IP checkout limit run inside WooCommerce's own order processing, so they hold whatever field or
	 * route the request used. WooCommerce turns the exception into a checkout error notice.
	 */
	$theme2exsel_core_shield_checkout_gate = static function () {
		if ( theme2exsel_core_shield_held( 'checkout' ) ) {
			theme2exsel_core_shield_log( 'block', array( 'why' => 'checkout_held' ) );
			throw new Exception( esc_html__( 'Checkout is paused for a few minutes for maintenance. Your basket is saved; please try again shortly.', 'theme2exsel-core' ) );
		}
	};
	add_action(
		'woocommerce_checkout_process',
		static function () use ( $theme2exsel_core_shield_checkout_gate ) {
			$theme2exsel_core_shield_checkout_gate();
			if ( theme2exsel_core_shield_limits_apply() && theme2exsel_core_shield_recent( 'co10m', 10 * MINUTE_IN_SECONDS ) > THEME2EXSEL_CORE_SHIELD_CO_PER_10M ) {
				theme2exsel_core_shield_log( 'block', array( 'why' => 'checkout_rate' ) );
				throw new Exception( esc_html__( 'Too many checkout attempts from your connection. Please wait a few minutes and try again.', 'theme2exsel-core' ) );
			}
		},
		-1000
	);
	add_action( 'woocommerce_checkout_create_order', $theme2exsel_core_shield_checkout_gate, -1000 );   // Gateways that create orders outside the checkout form.
	add_action( 'woocommerce_store_api_checkout_update_order_from_request', $theme2exsel_core_shield_checkout_gate, -1000 );
	unset( $theme2exsel_core_shield_checkout_gate );

	/* Sign-up hold, whatever form or route registers the account. */
	$theme2exsel_core_shield_signup_gate = static function ( $errors ) {
		if ( theme2exsel_core_shield_held( 'signup' ) && $errors instanceof WP_Error ) {
			$errors->add( 't2xc_shield_signup_held', esc_html__( 'New accounts cannot be opened for a few minutes. Please try again shortly.', 'theme2exsel-core' ) );
		}
		return $errors;
	};
	add_filter( 'registration_errors', $theme2exsel_core_shield_signup_gate, 99 );
	add_filter( 'woocommerce_registration_errors', $theme2exsel_core_shield_signup_gate, 99 );
	unset( $theme2exsel_core_shield_signup_gate );

	/**
	 * Whether a REST request is the Store API checkout.
	 *
	 * @param string $route  Route.
	 * @param string $method Method.
	 * @return bool
	 */
	function theme2exsel_core_shield_is_checkout_route( string $route, string $method ): bool {
		return 'POST' === strtoupper( $method ) && (bool) preg_match( '#^/wc/store(/v\d+)?/checkout#i', $route );
	}

	/* The database-upgrade screen is for administrators only. */
	add_action(
		'init',
		static function () {
			$script = isset( $_SERVER['SCRIPT_FILENAME'] ) ? (string) wp_unslash( $_SERVER['SCRIPT_FILENAME'] ) : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- compared as a resolved path only.
			if ( '' !== $script && realpath( $script ) === realpath( ABSPATH . 'wp-admin/upgrade.php' ) && ! current_user_can( 'manage_options' ) && ! ( defined( 'WP_CLI' ) && WP_CLI ) ) {
				status_header( 403 );
				header( 'Content-Type: text/plain; charset=utf-8' );
				exit( esc_html__( 'Sign in as an administrator first.', 'theme2exsel-core' ) );
			}
		},
		-1500
	);

	/* Path scanners: a burst of not-found pages bans the IP for 30 minutes. */
	add_action(
		'template_redirect',
		static function () {
			if ( is_404() && theme2exsel_core_shield_limits_apply() && theme2exsel_core_shield_recent( '404x5m', 5 * MINUTE_IN_SECONDS ) > THEME2EXSEL_CORE_SHIELD_404_PER_5M ) {
				theme2exsel_core_shield_ban( 'scan404', 30 * MINUTE_IN_SECONDS );
			}
		},
		99
	);

	/* ---- 1. Request filter, scanners and XML-RPC: as early as this module loads ---- */

	( static function () {
		$script = basename( (string) wp_parse_url( isset( $_SERVER['SCRIPT_NAME'] ) ? sanitize_text_field( wp_unslash( $_SERVER['SCRIPT_NAME'] ) ) : '', PHP_URL_PATH ) );
		// Jetpack talks to its servers over XML-RPC, so it stays open when Jetpack is active.
		$allow_xmlrpc = (bool) apply_filters( 'theme2exsel_core_shield_allow_xmlrpc', class_exists( 'Jetpack' ) );
		if ( 'xmlrpc.php' === $script && ! $allow_xmlrpc ) {
			status_header( 403 );
			header( 'Content-Type: text/plain; charset=utf-8' );
			exit( esc_html__( 'XML-RPC is disabled on this site.', 'theme2exsel-core' ) );
		}
		if ( ( defined( 'WP_CLI' ) && WP_CLI ) || ( defined( 'DOING_CRON' ) && DOING_CRON ) ) {
			return;
		}
		$scanner = theme2exsel_core_shield_bad_agent( theme2exsel_core_shield_ua() );
		if ( '' !== $scanner ) {
			theme2exsel_core_shield_log( 'block', array( 'why' => 'scanner:' . $scanner ) );
			status_header( 403 );
			exit;
		}
		// Bans and the flood counter run here, before init, so a flood costs as little as possible. The site's own
		// loopbacks and allowed IPs are never counted. A request with a sign-in cookie is checked at init instead, once the
		// cookie is proven to belong to a signed-in user.
		if ( ! theme2exsel_core_shield_trusted() && ! theme2exsel_core_shield_has_login_cookie() ) {
			if ( '' !== theme2exsel_core_shield_banned() ) {
				theme2exsel_core_shield_too_many();
			}
			theme2exsel_core_shield_flood_gate();
		}
		$uri = isset( $_SERVER['REQUEST_URI'] ) ? (string) wp_unslash( $_SERVER['REQUEST_URI'] ) : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- inspected for attack strings only, never output.
		if ( theme2exsel_core_shield_user_list_path( $uri ) ) {
			if ( ! theme2exsel_core_shield_has_login_cookie() ) {
				status_header( 404 );
				header( 'Content-Type: text/plain; charset=utf-8' );
				exit( esc_html__( 'Not found.', 'theme2exsel-core' ) );
			}
			// A login cookie is only a claim here (anyone can send a cookie named wordpress_logged_in_x): once WordPress
			// has authenticated the request, the user list is served only to a real user who may list users (Codex r12 Z19).
			add_action(
				'init',
				static function () {
					if ( ! is_user_logged_in() || ! current_user_can( 'list_users' ) ) {
						status_header( 404 );
						header( 'Content-Type: text/plain; charset=utf-8' );
						exit( esc_html__( 'Not found.', 'theme2exsel-core' ) );
					}
				},
				0
			);
		}
		// Exploit strings in path or query, for every request. The one exception is a real wp-admin screen with a login
		// cookie: the file PHP is actually executing must sit in this install's wp-admin folder (script identity, not a
		// path pattern), and a forged cookie there only reaches the sign-in redirect. admin-ajax.php and admin-post.php,
		// which do run for guests, are always checked.
		$script_file = isset( $_SERVER['SCRIPT_FILENAME'] ) ? (string) wp_unslash( $_SERVER['SCRIPT_FILENAME'] ) : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- resolved with realpath only.
		if ( theme2exsel_core_shield_is_admin_screen( $script_file, ABSPATH ) && theme2exsel_core_shield_has_login_cookie() ) {
			return;
		}
		$hit = theme2exsel_core_shield_waf_hit( $uri );
		if ( '' !== $hit ) {
			theme2exsel_core_shield_log( 'block', array( 'why' => 'waf:' . $hit ) );
			if ( ! theme2exsel_core_shield_trusted() && theme2exsel_core_shield_recent( 'waf10m', 10 * MINUTE_IN_SECONDS ) >= THEME2EXSEL_CORE_SHIELD_WAF_PER_10M ) {
				theme2exsel_core_shield_ban( 'waf', HOUR_IN_SECONDS );
			}
			status_header( 403 );
			header( 'Content-Type: text/plain; charset=utf-8' );
			exit( esc_html__( 'Request blocked.', 'theme2exsel-core' ) );
		}
	} )();

	add_filter(
		'xmlrpc_enabled',
		static function ( $on ) {
			return (bool) apply_filters( 'theme2exsel_core_shield_allow_xmlrpc', class_exists( 'Jetpack' ) ) ? $on : false;
		}
	);
	add_filter( 'pings_open', '__return_false', 99 );
	add_filter(
		'wp_headers',
		static function ( $h ) {
			unset( $h['X-Pingback'] );
			return $h;
		}
	);

	/* ---- 2. Hardening ---- */

	/* No theme/plugin code editor in wp-admin, so a stolen admin session cannot write PHP (same effect as DISALLOW_FILE_EDIT). */
	add_filter(
		'map_meta_cap',
		static function ( $caps, $cap ) {
			if ( in_array( $cap, array( 'edit_themes', 'edit_plugins', 'edit_files' ), true ) && (bool) apply_filters( 'theme2exsel_core_shield_disable_file_edit', true ) ) {
				return array( 'do_not_allow' );
			}
			return $caps;
		},
		10,
		2
	);
	remove_action( 'wp_head', 'wp_generator' );
	add_filter( 'the_generator', '__return_empty_string' );
	add_filter(
		'wp_sitemaps_add_provider',
		static function ( $provider, $name ) {
			return 'users' === $name ? false : $provider;
		},
		10,
		2
	);
	add_filter(
		'oembed_response_data',
		static function ( $data ) {
			unset( $data['author_name'], $data['author_url'] );
			return $data;
		}
	);

	/**
	 * The Permissions-Policy: camera, geolocation, USB and interest-cohort off; the microphone allowed to the site's own
	 * pages only when the assistant module offers voice input, never to an embedded third party.
	 *
	 * @return string
	 */
	function theme2exsel_core_shield_permissions_policy(): string {
		$voice = theme2exsel_core_enabled( 'assistant' ) && (bool) theme2exsel_core_get( 'assistant', 'voice', false );
		$value = 'camera=(), ' . ( $voice ? 'microphone=(self)' : 'microphone=()' ) . ', geolocation=(), usb=(), interest-cohort=()';
		return (string) apply_filters( 'theme2exsel_core_shield_permissions_policy', $value );
	}

	/** Safe security headers. HSTS only when a site opts in (filter theme2exsel_core_shield_hsts): it cannot be undone quickly. */
	function theme2exsel_core_shield_security_headers() {
		if ( headers_sent() ) {
			return;
		}
		header_remove( 'X-Powered-By' );
		header( 'X-Content-Type-Options: nosniff' );
		header( 'X-Frame-Options: SAMEORIGIN' );
		header( 'Referrer-Policy: strict-origin-when-cross-origin' );
		header( 'Permissions-Policy: ' . theme2exsel_core_shield_permissions_policy() );
		if ( is_ssl() && (bool) apply_filters( 'theme2exsel_core_shield_hsts', false ) ) {
			header( 'Strict-Transport-Security: max-age=31536000' );
		}
	}
	add_action( 'send_headers', 'theme2exsel_core_shield_security_headers' );
	add_action( 'login_init', 'theme2exsel_core_shield_security_headers' );
	add_action( 'admin_init', 'theme2exsel_core_shield_security_headers' );

	/* User enumeration: ?author=N and author archives, for anyone below editor level. */
	add_action(
		'init',
		static function () {
			if ( is_admin() || is_user_logged_in() ) {
				return;
			}
			if ( isset( $_GET['author'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- blocking only.
				theme2exsel_core_shield_log( 'block', array( 'why' => 'author_enum' ) );
				wp_safe_redirect( home_url( '/' ), 301 );
				exit;
			}
		},
		1
	);
	add_action(
		'template_redirect',
		static function () {
			if ( is_author() && ! current_user_can( 'edit_posts' ) ) {
				global $wp_query;
				$wp_query->set_404();
				status_header( 404 );
			}
		},
		1
	);

	/* ---- 3. Login: generic errors and a failed-attempt lock ---- */

	/**
	 * Failed sign-ins before the 15-minute lock (setting shield.login_limit, default 5).
	 *
	 * @return int
	 */
	function theme2exsel_core_shield_login_limit(): int {
		return max( 1, absint( theme2exsel_core_get( 'shield', 'login_limit', 5 ) ) );
	}

	/**
	 * Whether this client is locked out of signing in.
	 *
	 * @return bool
	 */
	function theme2exsel_core_shield_login_locked(): bool {
		if ( theme2exsel_core_shield_trusted() ) {
			return false;
		}
		$key = theme2exsel_core_shield_client_key();
		return (bool) get_transient( 't2xc_s_lock_' . $key )
			|| (int) get_transient( theme2exsel_core_shield_window_key( 'lf1d', DAY_IN_SECONDS ) ) >= max( 20, 4 * theme2exsel_core_shield_login_limit() );
	}

	/** Count a failed sign-in; the limit within 15 minutes starts a full 15-minute lock. */
	function theme2exsel_core_shield_login_failed( string $via = '' ) {
		$n = theme2exsel_core_shield_bump( 'lf15m', 15 * MINUTE_IN_SECONDS );
		theme2exsel_core_shield_bump( 'lf1d', DAY_IN_SECONDS );
		if ( $n >= theme2exsel_core_shield_login_limit() ) {
			set_transient( 't2xc_s_lock_' . theme2exsel_core_shield_client_key(), 1, THEME2EXSEL_CORE_SHIELD_LOCK_SECS );
		}
		theme2exsel_core_shield_log( 'login_failed', array( 'n15m' => $n, 'via' => $via ) );
	}

	add_filter(
		'authenticate',
		static function ( $user, $username = '', $password = '' ) {
			if ( theme2exsel_core_shield_trusted() || ( defined( 'WP_CLI' ) && WP_CLI ) ) {
				return $user;
			}
			// Backstop: any password sign-in the request gate did not recognise still needs the page token. Runs last, so
			// a correct password from a bot without the token is refused as well.
			if ( '' !== (string) $username && '' !== (string) $password && ! theme2exsel_core_shield_login_judged() ) {
				theme2exsel_core_shield_login_judged( true );
				$why = theme2exsel_core_shield_judge_submission( 'wp-login', wp_unslash( $_POST ) ); // phpcs:ignore WordPress.Security.NonceVerification.Missing -- sign-in form; WordPress has no nonce here.
				if ( '' !== $why ) {
					return new WP_Error( 't2xc_shield_' . $why, '<strong>' . esc_html__( 'Error:', 'theme2exsel-core' ) . '</strong> ' . esc_html__( 'We could not check this sign-in. Please reload the page and try again.', 'theme2exsel-core' ) );
				}
			}
			if ( theme2exsel_core_shield_login_locked() ) {
				theme2exsel_core_shield_log( 'block', array( 'why' => 'login_locked' ) );
				return new WP_Error( 't2xc_shield_locked', '<strong>' . esc_html__( 'Error:', 'theme2exsel-core' ) . '</strong> ' . esc_html__( 'Too many failed sign-in attempts. Please try again in 15 minutes.', 'theme2exsel-core' ) );
			}
			if ( is_wp_error( $user ) && array_intersect( $user->get_error_codes(), array( 'invalid_username', 'invalid_email', 'incorrect_password' ) ) ) {
				return new WP_Error( 'authentication_failed', '<strong>' . esc_html__( 'Error:', 'theme2exsel-core' ) . '</strong> ' . esc_html__( 'The sign-in details are not correct.', 'theme2exsel-core' ) );
			}
			return $user;
		},
		999,
		3
	);
	add_action(
		'wp_login_failed',
		static function () {
			theme2exsel_core_shield_login_failed();
		}
	);

	/* Application passwords (REST/basic auth) never pass through 'authenticate', so they share the lock here. */
	add_action(
		'wp_authenticate_application_password_errors',
		static function ( $error ) {
			if ( $error instanceof WP_Error && theme2exsel_core_shield_login_locked() ) {
				$error->add( 't2xc_shield_locked', __( 'Too many failed sign-in attempts. Please try again in 15 minutes.', 'theme2exsel-core' ) );
			}
		}
	);
	add_action(
		'application_password_failed_authentication',
		static function () {
			theme2exsel_core_shield_login_failed( 'app_password' );
		}
	);

	/* ---- 4. Human token: issued after a trusted interaction, carried as cookie + hidden field ---- */

	$theme2exsel_core_shield_token = static function () {
		nocache_headers();
		if ( theme2exsel_core_shield_bump( 'tok1h', HOUR_IN_SECONDS ) > 120 ) {
			wp_send_json( array( 'ok' => false ), 429 );
		}
		wp_send_json( array( 't' => theme2exsel_core_shield_token_make( theme2exsel_core_shield_secret(), time(), theme2exsel_core_shield_ua(), theme2exsel_core_shield_client_key() ) ) );
	};
	add_action( 'wp_ajax_t2xc_shield_token', $theme2exsel_core_shield_token );
	add_action( 'wp_ajax_nopriv_t2xc_shield_token', $theme2exsel_core_shield_token );
	unset( $theme2exsel_core_shield_token );

	/** The page script: fetches the token after the first real interaction, stamps POST forms, mounts Turnstile on contact forms. */
	function theme2exsel_core_shield_print_js() {
		if ( is_user_logged_in() ) {
			return;
		}
		$keys = theme2exsel_core_shield_turnstile_keys();
		$cfg  = array(
			'ajax' => admin_url( 'admin-ajax.php' ),
			'min'  => THEME2EXSEL_CORE_SHIELD_MIN_AGE,
			'ttl'  => THEME2EXSEL_CORE_SHIELD_MAX_AGE - 300,
			'f'    => THEME2EXSEL_CORE_SHIELD_FIELD,
			'ts'   => $keys ? $keys['site'] : '',   // The site key only; the secret never leaves the server.
			'skip' => array_values( array_map( 'strval', (array) apply_filters( 'theme2exsel_core_shield_skip_actions', array() ) ) ),
			'msg'  => __( 'We could not check this form just now. Please wait a moment and send it again.', 'theme2exsel-core' ),
		);
		$js   = "(function(C){'use strict';var tok='',ts=0,used=0,pending=null,started=false,REFRESH=1200,USES=2;"
			. 'function age(){return Date.now()/1000-ts;}'
			. 'function fresh(){return !!tok&&age()<REFRESH&&used<USES;}'
			. "function stamp(){if(!tok)return;var fs=document.querySelectorAll('form');for(var i=0;i<fs.length;i++){var f=fs[i];if((f.getAttribute('method')||'get').toLowerCase()!=='post')continue;var el=f.querySelector('input[name=\"'+C.f+'\"]');if(!el){el=document.createElement('input');el.type='hidden';el.name=C.f;f.appendChild(el);}el.value=tok;}}"
			. "function get(){if(fresh())return Promise.resolve(true);if(pending)return pending;pending=fetch(C.ajax,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'action=t2xc_shield_token'}).then(function(r){return r.ok?r.json():null;}).then(function(j){if(j&&j.t){tok=j.t;used=0;ts=parseInt(j.t.split('.')[1],10)||0;document.cookie=C.f+'='+tok+';path=/;max-age='+C.ttl+';SameSite=Lax'+(location.protocol==='https:'?';Secure':'');stamp();return true;}return false;}).catch(function(){return false;}).then(function(ok){pending=null;return ok;});return pending;}"
			. "window.addEventListener('pageshow',function(e){if(e.persisted){tok='';used=0;}});"
			. 'function start(e){if(started||(e&&e.isTrusted===false))return;started=true;get();tsMount();}'
			. "['pointerdown','keydown','touchstart','focusin','scroll','mousemove'].forEach(function(n){window.addEventListener(n,start,{passive:true,capture:true});});"
			. "document.addEventListener('focusin',function(e){var f=e.target&&e.target.form;if(e.isTrusted&&f&&guarded(f)&&!fresh())get();},true);"
			. "function note(f){if(f.querySelector('.t2xc-shield-msg'))return;var p=document.createElement('p');p.className='t2xc-shield-msg';p.setAttribute('role','alert');p.textContent=C.msg;f.appendChild(p);}"
			. "function skip(av){return av.indexOf('wp_async_')===0||(C.skip||[]).indexOf(av)>-1;}"
			. "function guarded(f){var a=(f.getAttribute('action')||'');return /wp-comments-post|admin-post\\.php|wp-login\\.php(\\?|#|$)/.test(a)||/(^|\\s)(wpcf7-form|metform-form-content|elementor-form|wpforms-form|mc4wp-form|comment-form|woocommerce-form-register|woocommerce-form-login|woocommerce-ResetPassword|lost_reset_password)(\\s|$)/.test(f.className||'')||!!f.querySelector('input[name=\"woocommerce-register-nonce\"],input[name=\"woocommerce-lost-password-nonce\"],input[name=\"woocommerce-login-nonce\"],input[name=\"_mc4wp_form_id\"],input[name=\"comment_post_ID\"],input[name=\"_wpcf7\"]')||contact(f);}"
			. "function contact(f){if(!C.ts)return false;var act=f.querySelector('input[name=\"action\"]'),av=act?(act.value||''):'';if(skip(av))return false;return /admin-post\\.php/.test(f.getAttribute('action')||'')||/^(elementor_pro_forms_send_form|wpforms_submit)$/.test(av)||/(^|\\s)(wpcf7-form|metform-form-content|metform-form|elementor-form|wpforms-form)(\\s|$)/.test(f.className||'')||!!f.querySelector('input[name=\"_wpcf7\"],input[name^=\"wpforms[\"]');}"
			. "var tsLoad=null;function tsApi(){if(window.turnstile)return Promise.resolve(window.turnstile);if(tsLoad)return tsLoad;tsLoad=new Promise(function(res){var s=document.createElement('script');s.src='https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';s.async=true;s.onload=function(){res(window.turnstile||null);};s.onerror=function(){tsLoad=null;res(null);};document.head.appendChild(s);});return tsLoad;}"
			. "function tsOne(t,f){var d=document.createElement('div');d.className='t2xc-turnstile';var b=f.querySelector('[type=\"submit\"]');if(b&&b.parentNode&&f.contains(b.parentNode)){b.parentNode.insertBefore(d,b);}else{f.appendChild(d);}f.dataset.t2xcTs='pending';try{f.dataset.t2xcTs=String(t.render(d,{sitekey:C.ts,appearance:'interaction-only','refresh-expired':'auto','response-field-name':'cf-turnstile-response',callback:function(){f.dataset.t2xcTsOk='1';},'expired-callback':function(){f.dataset.t2xcTsOk='';},'error-callback':function(){f.dataset.t2xcTsOk='';}}));}catch(x){}}"
			. 'function tsMount(){if(!C.ts)return Promise.resolve(null);return tsApi().then(function(t){if(!t)return null;var fs=document.querySelectorAll(\'form\');for(var i=0;i<fs.length;i++){if(!fs[i].dataset.t2xcTs&&contact(fs[i]))tsOne(t,fs[i]);}return t;});}'
			. "function tsResp(f){var el=f.querySelector('input[name=\"cf-turnstile-response\"]');return el&&el.value&&f.dataset.t2xcTsOk==='1'?el.value:'';}"
			. 'function tsWait(f){return tsMount().then(function(t){if(!t)return false;return new Promise(function(res){var n=0;(function poll(){if(tsResp(f))return res(true);if(++n>180)return res(false);setTimeout(poll,250);})();});});}'
			. "function tsAfter(f){f.dataset.t2xcTsOk='';if(!f.dataset.t2xcTs||f.dataset.t2xcTs==='pending')return;setTimeout(function(){if(window.turnstile){try{window.turnstile.reset(f.dataset.t2xcTs);}catch(x){}}},50);}"
			. "document.addEventListener('submit',function(e){var f=e.target;if(!f||(f.getAttribute('method')||'get').toLowerCase()!=='post')return;if(!guarded(f)){stamp();return;}var needTs=contact(f)&&!tsResp(f);if(!needTs&&fresh()&&age()>=C.min){used++;stamp();if(contact(f))tsAfter(f);return;}var fails=+(f.dataset.t2xcFail||0);if(fails>=2)return;e.preventDefault();e.stopImmediatePropagation();if(f.dataset.t2xcWait)return;f.dataset.t2xcWait='1';var sub=e.submitter;Promise.all([get(),needTs?tsWait(f):true]).then(function(r){var ok=r[0]&&r[1];if(!ok){delete f.dataset.t2xcWait;f.dataset.t2xcFail=String(fails+1);note(f);return;}var w=Math.max(0,(C.min-age())*1000+300);setTimeout(function(){delete f.dataset.t2xcWait;stamp();if(f.requestSubmit){try{f.requestSubmit(sub||undefined);return;}catch(x){}}f.submit();},w);});},true);"
			. 'if(window.MutationObserver){var q=0;new MutationObserver(function(){if((tok||tsLoad)&&!q){q=setTimeout(function(){q=0;stamp();if(tsLoad)tsMount();},200);}}).observe(document.documentElement,{childList:true,subtree:true});}'
			. '})(' . wp_json_encode( $cfg, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT ) . ');';
		wp_print_inline_script_tag( $js, array( 'id' => 't2xc-shield' ) );
	}
	add_action( 'wp_footer', 'theme2exsel_core_shield_print_js', 1 );
	add_action( 'login_footer', 'theme2exsel_core_shield_print_js', 1 );

	/* ---- 5. Gate every guest form endpoint (non-REST) before its plugin handles it ---- */

	add_action(
		'init',
		static function () {
			if ( is_user_logged_in() || theme2exsel_core_shield_trusted() || ( defined( 'WP_CLI' ) && WP_CLI ) ) {
				return;
			}
			// phpcs:disable WordPress.Security.NonceVerification -- this gate runs before the form's own handler verifies its nonce.
			$kind = theme2exsel_core_shield_protected_kind( $_SERVER, $_POST, $_GET );
			if ( '' === $kind || in_array( $kind, (array) apply_filters( 'theme2exsel_core_shield_unprotected_kinds', array() ), true ) ) {
				return;
			}
			if ( theme2exsel_core_shield_judge_on_parse( $kind ) ) {
				add_action(
					'parse_request',
					static function () use ( $kind ) {
						if ( function_exists( 'wp_is_serving_rest_request' ) && wp_is_serving_rest_request() ) {
							return;   // REST is judged by rest_pre_dispatch.
						}
						$why = theme2exsel_core_shield_judge_submission( $kind, wp_unslash( $_POST ) ); // phpcs:ignore WordPress.Security.NonceVerification.Missing
						if ( '' !== $why ) {
							theme2exsel_core_shield_refuse( $why, 'rate' === $why ? 429 : 403 );
						}
					},
					15,
					0
				);
				return;
			}
			if ( theme2exsel_core_shield_is_login_kind( $kind ) ) {
				theme2exsel_core_shield_login_judged( true );
			}
			$why = theme2exsel_core_shield_judge_submission( $kind, wp_unslash( $_POST ) );
			// phpcs:enable
			if ( '' !== $why ) {
				theme2exsel_core_shield_refuse( $why, 'rate' === $why ? 429 : 403 );
			}
		},
		-1000
	);

	/* ---- 6. REST: forms, agent/MCP routes, user listing, anonymous write rate ---- */

	add_filter(
		'rest_pre_dispatch',
		static function ( $result, $server, $request ) {
			if ( null !== $result || ! $request instanceof WP_REST_Request ) {
				return $result;
			}
			$route  = (string) $request->get_route();
			$method = (string) $request->get_method();
			if ( preg_match( '#^/wp/v2/users#i', $route ) && ! current_user_can( 'edit_posts' ) ) {
				theme2exsel_core_shield_log( 'block', array( 'why' => 'users_route' ) );
				return new WP_Error( 'rest_forbidden', __( 'Sorry, you are not allowed to do that.', 'theme2exsel-core' ), array( 'status' => 401 ) );
			}
			if ( theme2exsel_core_shield_is_checkout_route( $route, $method ) ) {
				if ( theme2exsel_core_shield_held( 'checkout' ) ) {   // Signed-in buyers too.
					return new WP_Error( 't2xc_shield_checkout_held', __( 'Checkout is paused for a few minutes for maintenance. Please try again shortly.', 'theme2exsel-core' ), array( 'status' => 503 ) );
				}
				if ( theme2exsel_core_shield_limits_apply() && theme2exsel_core_shield_recent( 'co10m', 10 * MINUTE_IN_SECONDS ) > THEME2EXSEL_CORE_SHIELD_CO_PER_10M ) {
					theme2exsel_core_shield_log( 'block', array( 'why' => 'checkout_rate' ) );
					return theme2exsel_core_shield_refuse( 'rate', 429, true );
				}
			}
			if ( is_user_logged_in() || theme2exsel_core_shield_trusted() ) {
				return $result;
			}
			if ( theme2exsel_core_shield_agent_route( $route ) ) {
				theme2exsel_core_shield_log( 'block', array( 'why' => 'agent_route', 'route' => substr( $route, 0, 80 ) ) );
				return new WP_Error( 'rest_forbidden', __( 'Sign in required.', 'theme2exsel-core' ), array( 'status' => 401 ) );
			}
			// Signed machine callbacks keep their own signature checks and are never counted as browser writes or forms.
			// Checked before form routes so a callback can never be judged as a guest form.
			if ( (bool) apply_filters( 'theme2exsel_core_shield_machine_route', theme2exsel_core_shield_machine_route( $route ), $route ) ) {
				return $result;
			}
			if ( theme2exsel_core_shield_rest_form_route( $route, $method ) ) {
				$why = theme2exsel_core_shield_judge_submission( 'rest:' . substr( $route, 0, 60 ), (array) $request->get_params() );
				return '' === $why ? $result : theme2exsel_core_shield_refuse( $why, 'rate' === $why ? 429 : 403, true );
			}
			if ( ! in_array( strtoupper( $method ), array( 'GET', 'HEAD', 'OPTIONS' ), true ) && 0 !== strpos( $route, '/wc/store' )
				&& theme2exsel_core_shield_bump( 'restw10m', 10 * MINUTE_IN_SECONDS ) > 60 ) {
				theme2exsel_core_shield_log( 'block', array( 'why' => 'rest_write_rate', 'route' => substr( $route, 0, 80 ) ) );
				return theme2exsel_core_shield_refuse( 'rate', 429, true );
			}
			return $result;
		},
		5,
		3
	);

	/*
	 * Belt and braces: a later rest_pre_dispatch filter in another plugin can replace the refusal above, so for anyone below
	 * editor level the user-listing routes and anonymous agent routes are removed from the route table.
	 */
	add_filter(
		'rest_endpoints',
		static function ( $endpoints ) {
			if ( ! is_array( $endpoints ) || current_user_can( 'edit_posts' ) ) {
				return $endpoints;
			}
			$guest = ! is_user_logged_in() && ! theme2exsel_core_shield_trusted();
			foreach ( array_keys( $endpoints ) as $route ) {
				if ( preg_match( '#^/wp/v2/users#i', (string) $route ) || ( $guest && theme2exsel_core_shield_agent_route( (string) $route ) ) ) {
					unset( $endpoints[ $route ] );
				}
			}
			return $endpoints;
		},
		999
	);

	/* WooCommerce Store API (cart, checkout): turn on WooCommerce's own built-in rate limiter (card-testing defence). */
	add_filter(
		'woocommerce_store_api_rate_limit_options',
		static function ( $o ) {
			return array_merge(
				(array) $o,
				array(
					'enabled' => true,
					'limit'   => 25,
					'seconds' => 10,
				)
			);
		}
	);

	/* ---- 7. WP-CLI: wp theme2exsel-shield log | hold <checkout|signup> <minutes> | release <checkout|signup> ---- */

	if ( defined( 'WP_CLI' ) && WP_CLI && class_exists( 'WP_CLI' ) ) {
		WP_CLI::add_command(
			'theme2exsel-shield log',
			static function () {
				$tally = array();
				foreach ( (array) get_option( 't2xc_shield_log', array() ) as $j ) {
					if ( is_array( $j ) ) {
						$k           = (string) ( $j['why'] ?? ( $j['kind'] ?? '?' ) );
						$tally[ $k ] = ( $tally[ $k ] ?? 0 ) + 1;
					}
				}
				ksort( $tally );
				WP_CLI::line( (string) wp_json_encode( array( 'last_blocks' => $tally ) ) );
			}
		);
		WP_CLI::add_command(
			'theme2exsel-shield hold',
			static function ( $args ) {
				$what = (string) ( $args[0] ?? '' );
				$mins = absint( $args[1] ?? 10 );
				if ( ! in_array( $what, array( 'checkout', 'signup' ), true ) || $mins < 1 || $mins > 240 ) {
					WP_CLI::error( 'Usage: wp theme2exsel-shield hold <checkout|signup> <minutes 1-240>' );
				}
				update_option( 't2xc_shield_hold_' . $what, time() + 60 * $mins, false );
				WP_CLI::success( $what . ' held for ' . $mins . ' minutes.' );
			}
		);
		WP_CLI::add_command(
			'theme2exsel-shield release',
			static function ( $args ) {
				$what = (string) ( $args[0] ?? '' );
				if ( ! in_array( $what, array( 'checkout', 'signup' ), true ) ) {
					WP_CLI::error( 'Usage: wp theme2exsel-shield release <checkout|signup>' );
				}
				delete_option( 't2xc_shield_hold_' . $what );
				WP_CLI::success( $what . ' released.' );
			}
		);
	}
}
