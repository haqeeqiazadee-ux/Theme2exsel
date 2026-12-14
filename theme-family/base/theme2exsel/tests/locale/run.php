<?php
/**
 * NL-LOC-THEME-G2-20260925 locale suite: registry lookups, assistant keyword matching (5
 * Dutch queries), the nl_NL gate (10 refusals + 10 passes) and hreflang output. Standalone -
 * run with `php tests/locale/run.php` from the theme root, or from anywhere with that path.
 * The frozen 60+-case corpus itself lives in docs/dmcc-corpus.json and is run by
 * inc/dmcc-tests.php (theme2exsel_dmcc_run_tests()); this suite is the smaller, fast, CI-
 * shaped check the card asks for, not a second copy of the corpus.
 *
 * Exit code 0 on green, 1 on any failure. One receipt line, then failures (if any).
 *
 * @package theme2exsel
 */

require __DIR__ . '/stubs.php';

$theme = dirname( __DIR__, 2 ); // .../theme2exsel
require $theme . '/inc/locale-registry.php';
require $theme . '/inc/locale-content.php';
require $theme . '/inc/dmcc-gate.php';
require $theme . '/inc/assistant.php';

$fail  = array();
$total = 0;

/**
 * Record one assertion.
 *
 * @param string $label   Case label.
 * @param mixed  $got     Actual value.
 * @param mixed  $want    Expected value.
 */
function t2x_locale_assert( $label, $got, $want ) {
	global $fail, $total;
	++$total;
	if ( $got !== $want ) {
		$fail[] = sprintf( '%s: want=%s got=%s', $label, var_export( $want, true ), var_export( $got, true ) );
	}
}

/* ---- 1. Registry lookups -------------------------------------------------------------- */

$_SERVER['REQUEST_URI'] = '/nl/shop/printers/';
$GLOBALS['wp'] = (object) array( 'request' => 'nl/shop/printers/' );
t2x_locale_assert( 'registry: current locale from /nl/', theme2exsel_locale_current(), 'nl_NL' );
t2x_locale_assert( 'registry: nl_NL hreflang', theme2exsel_locale_row( 'nl_NL' )['hreflang'], 'nl-NL' );
t2x_locale_assert( 'registry: nl_NL default_destination', theme2exsel_default_destination( 'nl_NL' ), 'NL' );
t2x_locale_assert( 'registry: nl_NL number format', theme2exsel_price_format_args( 'nl_NL' ), array(
	'thousand'          => '.',
	'decimal'           => ',',
	'currency_position' => 'before_space',
	'decimals'          => 2,
) );
t2x_locale_assert( 'registry: de_DE default_destination', theme2exsel_default_destination( 'de_DE' ), 'DE' );
t2x_locale_assert( 'registry: code alias nl-NL == nl_NL row', theme2exsel_locale_row( 'nl-NL' )['hreflang'], theme2exsel_locale_row( 'nl_NL' )['hreflang'] );
t2x_locale_assert( 'registry: short code nl resolves', theme2exsel_locale_key_from_code( 'nl' ), 'nl_NL' );
t2x_locale_assert( 'registry: unknown code falls back to en_GB row', theme2exsel_locale_row( 'xx_XX' )['hreflang'], 'en-GB' );
t2x_locale_assert( 'registry: en_GB default_destination is GB (content default, not the region layer)', theme2exsel_default_destination( 'en_GB' ), 'GB' );
$registry = theme2exsel_locale_registry();
t2x_locale_assert( 'registry: all 31 rows present', count( $registry ), 31 );
t2x_locale_assert( 'registry: Maltese and Irish theme drafts need review', array( $registry['mt_MT']['launch_state'], $registry['ga']['launch_state'] ), array( 'machine_draft', 'machine_draft' ) );

/* ---- 2. Assistant keyword matching, 5 Dutch queries ------------------------------------ */

/**
 * Best-score exact-token intent match - a port of assets/js/theme.js's own scoring (the
 * `INT.forEach` block, ~line 556): ties favour the earlier-listed intent ('find' is index 0),
 * exactly as the shipped client does.
 *
 * @param string $q       Query text.
 * @param array  $intents theme2exsel_assist_intents_public() output.
 * @return string|null Intent id, or null.
 */
function t2x_best_intent( $q, $intents ) {
	$tk   = preg_split( '/[^\p{L}\p{N}]+/u', strtolower( $q ), -1, PREG_SPLIT_NO_EMPTY );
	$best = null;
	$bs   = 0;
	foreach ( $intents as $it ) {
		$s = 0;
		foreach ( $tk as $w ) {
			if ( in_array( $w, $it['kw'], true ) ) {
				++$s;
			}
		}
		if ( $s > $bs ) {
			$bs   = $s;
			$best = $it['id'];
		}
	}
	return $best;
}

$_SERVER['REQUEST_URI'] = '/nl/shop/';
$GLOBALS['wp']->request = 'nl/shop/';
$intents_nl              = theme2exsel_assist_intents_public();
$nl_queries               = array(
	'Wat is de levertijd?'                       => 'delivery',
	'Hoe kan ik dit retourneren?'                => 'returns',
	'Geldt er garantie hierop?'                  => 'warranty',
	'Kan ik een offerte aanvragen met korting?'  => 'price',
	'Hoe registreer ik een zakelijk account?'    => 'business',
);
foreach ( $nl_queries as $q => $want ) {
	t2x_locale_assert( 'assistant nl: "' . $q . '"', t2x_best_intent( $q, $intents_nl ), $want );
}

$_SERVER['REQUEST_URI'] = '/';
$GLOBALS['wp']->request = '';
$intents_en              = theme2exsel_assist_intents_public();
t2x_locale_assert( 'assistant en: unchanged default keywords', $intents_en[0]['kw'], array( 'find', 'looking', 'search', 'sell', 'stock', 'stocked', 'product', 'products', 'item', 'items', 'buy' ) );
t2x_locale_assert( 'assistant: every generated pack locale has keywords', count( theme2exsel_generated_assistant_keyword_sets() ), 28 );
t2x_locale_assert( 'dmcc: every generated pack locale has a lexicon', count( theme2exsel_generated_locale_lexicons() ), 28 );

/* ---- 3. The nl_NL gate: 10 refusals + 10 passes ---------------------------------------- */

$nl_drop = array(
	'Van €49,99 voor €39,99.',
	'Adviesprijs €129,00.',
	'Doorgestreepte prijs op de kaart.',
	'Klantbeoordelingen: uitstekend.',
	'Bekijk alle reviews van dit product.',
	'Op=op, dus bestel snel.',
	'Nog maar 2 op voorraad.',
	'Bestseller deze maand.',
	'10% korting op alle printers.',
	'Beste keuze voor kantoren.',
);
foreach ( $nl_drop as $phrase ) {
	t2x_locale_assert( 'nl gate DROP: ' . $phrase, theme2exsel_gate_is_clean_locale( $phrase, 'nl_NL' ), false );
}

$nl_keep = array(
	'Prijzen excl. btw.',
	'Levertijd 2-3 werkdagen.',
	'Vraag een offerte aan.',
	'Wij leveren rechtstreeks aan uw klant.',
	'Geen klantbeoordelingen zichtbaar op deze pagina.',
	'Facturen worden per e-mail verzonden.',
	'Registreer een zakelijk account om te bestellen.',
	'Retourneer binnen 14 dagen na levering.',
	'Garantie via de fabrikant van toepassing.',
	'Dit artikel is momenteel niet op voorraad.',
);
foreach ( $nl_keep as $phrase ) {
	t2x_locale_assert( 'nl gate KEEP: ' . $phrase, theme2exsel_gate_is_clean_locale( $phrase, 'nl_NL' ), true );
}

t2x_locale_assert( 'unknown locale fails closed to en-GB (never fails open)', theme2exsel_gate_locale_key( 'xx_XX' ), 'en_GB' );

/* ---- 4. hreflang output ----------------------------------------------------------------- */

$_SERVER['REQUEST_URI'] = '/nl/shop/printers/';
$GLOBALS['wp']->request = 'nl/shop/printers/';
$urls                    = theme2exsel_locale_hreflang_urls();
t2x_locale_assert( 'hreflang: x-default is unprefixed', $urls['x-default'], 'https://example.test/shop/printers/' );
t2x_locale_assert( 'hreflang: en-GB alternate is unprefixed', $urls['en-GB'], 'https://example.test/shop/printers/' );
t2x_locale_assert( 'hreflang: nl-NL alternate carries the request path', $urls['nl-NL'], 'https://example.test/nl/shop/printers/' );
t2x_locale_assert( 'hreflang: de-DE alternate carries its own slug', $urls['de-DE'], 'https://example.test/de/shop/printers/' );
t2x_locale_assert( 'hreflang: 32 entries (x-default + 31 registry rows)', count( $urls ), 32 );

ob_start();
theme2exsel_locale_hreflang_tags();
$tags = ob_get_clean();
t2x_locale_assert( 'hreflang: tags print when Polylang is absent', false !== strpos( $tags, 'hreflang="nl-NL"' ), true );

if ( ! function_exists( 'pll_languages_list' ) ) {
	function pll_languages_list() { // phpcs:ignore
		return array( 'en', 'nl' );
	}
}
ob_start();
theme2exsel_locale_hreflang_tags();
$tags_pll = ob_get_clean();
t2x_locale_assert( 'hreflang: suppressed when Polylang is active', '', $tags_pll );

$_SERVER['REQUEST_URI'] = '/uk/';
$GLOBALS['wp']->request = 'uk/';
$uk_urls = theme2exsel_locale_hreflang_urls();
t2x_locale_assert( 'hreflang: UK country page is its own English alternate', $uk_urls['en-GB'], 'https://example.test/uk/' );
t2x_locale_assert( 'hreflang: UK country page links to Dutch home', $uk_urls['nl-NL'], 'https://example.test/nl/' );
t2x_locale_assert( 'hreflang: UK country page x-default is root', $uk_urls['x-default'], 'https://example.test/' );
ob_start();
theme2exsel_locale_hreflang_tags();
$uk_tags = ob_get_clean();
t2x_locale_assert( 'hreflang: UK country page prints all alternates with Polylang', substr_count( $uk_tags, 'hreflang=' ), 32 );

/* ---- receipt ----------------------------------------------------------------------------- */

$passed = $total - count( $fail );
echo "tests/locale/run.php: {$passed}/{$total} passed\n";
foreach ( $fail as $f ) {
	echo '  FAIL ' . $f . "\n";
}
exit( $fail ? 1 : 0 );
