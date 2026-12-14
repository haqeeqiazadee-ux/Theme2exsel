<?php
/**
 * Product search engine (2026-11-10). Replaces WordPress's LIKE search for product searches with a
 * ranked search over a prebuilt index of the published catalogue:
 *
 *  - identifiers first: an exact part number (SKU / MPN), EAN or a code inside the title wins outright;
 *  - every query word must match (title, brand, part number, department), with units joined
 *    ("2 tb" = "2tb", "8 port" = "8port"), trade synonyms ("headphones" finds "headset", "ram" finds
 *    "memory"), prefixes ("ubiq") and typo tolerance ("ubiqiti", "seagte");
 *  - a number must match exactly, so "8tb" never returns an 18TB drive;
 *  - brand and part-number hits outrank description words; in-stock and priced products edge ahead.
 *
 * The header search box gets instant suggestions in the browser from the same index (MiniSearch, MIT,
 * assets/vendor/minisearch.min.js) and the same normalisation and synonyms (sent with the index).
 * The index holds no prices. It is rebuilt daily (WP-Cron) and by `wp eval 'theme2exsel_search_build_index();'`.
 * Without an index the theme falls back to WordPress search.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/** Where the index lives (uploads, so a theme deploy never deletes it). */
function theme2exsel_search_dir() {
	$up = wp_upload_dir( null, false );
	return trailingslashit( $up['basedir'] ) . 't2x-search/';
}

/**
 * Public URL of the browser index.
 *
 * @return string
 */
function theme2exsel_search_index_url() {
	$file = theme2exsel_search_dir() . 'index.json';
	if ( ! is_readable( $file ) ) {
		return '';
	}
	$up = wp_upload_dir( null, false );
	return trailingslashit( $up['baseurl'] ) . 't2x-search/index.json?v=' . filemtime( $file );
}

/**
 * Trade synonyms: each group's words find each other. Lower case, already normalised.
 *
 * @return string[][]
 */
function theme2exsel_search_synonyms() {
	return array(
		array( 'headphones', 'headphone', 'headset', 'headsets', 'earphones', 'earbuds', 'earbud' ),
		array( 'ram', 'memory', 'dimm', 'sodimm' ),
		array( 'ssd', 'solidstate' ),
		array( 'hdd', 'harddrive', 'harddisk', 'disk' ),
		array( 'cpu', 'processor', 'processors' ),
		array( 'gpu', 'graphics', 'graphicscard', 'videocard' ),
		array( 'wifi', 'wireless', 'wlan' ),
		array( 'ap', 'accesspoint' ),
		array( 'nas', 'networkstorage' ),
		array( 'psu', 'powersupply' ),
		array( 'monitor', 'monitors', 'display', 'displays', 'screen' ),
		array( 'laptop', 'laptops', 'notebook', 'notebooks' ),
		array( 'pc', 'desktop', 'computer' ),
		array( 'toner', 'toners', 'cartridge', 'cartridges' ),
		array( 'ink', 'inks', 'inkjet' ),
		array( 'mouse', 'mice' ),
		array( 'keyboard', 'keyboards' ),
		array( 'switch', 'switches' ),
		array( 'router', 'routers' ),
		array( 'cable', 'cables', 'lead', 'leads' ),
		array( 'adapter', 'adapters', 'adaptor', 'adaptors' ),
		array( 'sfp', 'transceiver', 'transceivers' ),
		array( 'ups', 'uninterruptible' ),
		array( 'webcam', 'webcams', 'camera' ),
		array( 'speaker', 'speakers' ),
		array( 'printer', 'printers' ),
		array( 'hp', 'hewlettpackard' ),
		array( 'wd', 'westerndigital' ),
		array( 'amd', 'advancedmicrodevices' ),
	);
}

/**
 * Multi-word phrases joined into one token before splitting (so synonyms can name them).
 *
 * @return array phrase => token
 */
function theme2exsel_search_phrases() {
	return array(
		'solid state'     => 'solidstate',
		'hard drive'      => 'harddrive',
		'hard disk'       => 'harddisk',
		'graphics card'   => 'graphicscard',
		'video card'      => 'videocard',
		'access point'    => 'accesspoint',
		'power supply'    => 'powersupply',
		'western digital' => 'westerndigital',
		'hewlett packard' => 'hewlettpackard',
		'wi fi'           => 'wifi',
		'network storage' => 'networkstorage',
	);
}

/**
 * Normalise text into search tokens: lower case, accents removed, symbols to spaces, units joined
 * to their number, known phrases joined.
 *
 * @param string $s Text.
 * @return string[]
 */
function theme2exsel_search_tokens( $s ) {
	$s = function_exists( 'mb_strtolower' ) ? mb_strtolower( (string) $s ) : strtolower( (string) $s );
	$s = remove_accents( html_entity_decode( $s, ENT_QUOTES, 'UTF-8' ) );
	$s = str_replace( array( '&', '+' ), array( ' and ', 'plus ' ), $s );
	$s = preg_replace( '/(\d)[.,](\d)/', '$1d$2', $s );                 // 3.5 -> 3d5, kept as one token
	$s = preg_replace( '/[^a-z0-9]+/', ' ', $s );
	$s = preg_replace( '/\b(\d+)\s+(tb|gb|mb|kb|w|kw|v|mah|mm|cm|m|hz|khz|mhz|ghz|port|ports|p|k|in|inch|x)\b/', '$1$2', $s );
	$s = preg_replace( '/\bports\b/', 'port', $s );
	$s = preg_replace( '/(\d)ports\b/', '$1port', $s );
	$s = ' ' . trim( preg_replace( '/\s+/', ' ', $s ) ) . ' ';
	foreach ( theme2exsel_search_phrases() as $phrase => $joined ) {
		$s = str_replace( ' ' . $phrase . ' ', ' ' . $joined . ' ', $s );
	}
	$out = array();
	foreach ( explode( ' ', trim( $s ) ) as $t ) {
		if ( '' !== $t && ! in_array( $t, array( 'and', 'the', 'for', 'with', 'of', 'a', 'an', 'to', 'in' ), true ) ) {
			$out[] = $t;
		}
	}
	return $out;
}

/**
 * Identifier form: lower-case letters and digits only ("WD80EFPX", "wd-80efpx" -> "wd80efpx").
 *
 * @param string $s Text.
 * @return string
 */
function theme2exsel_search_code( $s ) {
	return preg_replace( '/[^a-z0-9]/', '', strtolower( remove_accents( (string) $s ) ) );
}

/** Field bits in the postings. */
const THEME2EXSEL_SF_TITLE = 1;
const THEME2EXSEL_SF_BRAND = 2;
const THEME2EXSEL_SF_CODE  = 4;
const THEME2EXSEL_SF_CAT   = 8;

/**
 * Build the index (server PHP array + browser JSON) from every published, visible product.
 *
 * @return array receipt
 */
function theme2exsel_search_build_index() {
	if ( ! theme2exsel_wc_active() ) {
		return array( 'built' => false, 'reason' => 'woocommerce inactive' );
	}
	// One builder at a time (cron and a manual run can overlap); a stale lock expires after 15 minutes.
	$lock = 't2x_search_build_lock';
	if ( ! add_option( $lock, (string) time(), '', false ) ) {
		if ( time() - (int) get_option( $lock ) < 900 ) {
			return array( 'built' => false, 'reason' => 'another build is running' );
		}
		update_option( $lock, (string) time(), false );
	}
	try {
		return theme2exsel_search_build_index_locked();
	} finally {
		delete_option( $lock );
	}
}

/**
 * The build itself (call theme2exsel_search_build_index(), which holds the lock).
 *
 * @return array receipt
 */
function theme2exsel_search_build_index_locked() {
	$ids  = get_posts(
		array(
			'post_type'      => 'product',
			'post_status'    => 'publish',
			'posts_per_page' => -1,
			'fields'         => 'ids',
			'no_found_rows'  => true,
			'tax_query'      => array( array( 'taxonomy' => 'product_visibility', 'field' => 'name', 'terms' => array( 'exclude-from-search' ), 'operator' => 'NOT IN' ) ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
		)
	);
	$docs = array();
	$post = array();
	$web  = array();
	$cats = array();
	foreach ( $ids as $id ) {
		$p = wc_get_product( $id );
		if ( ! $p || ! theme2exsel_product_listable( $p ) ) {
			continue;
		}
		$title = theme2exsel_product_title( $p );
		$brand = theme2exsel_product_brand( $p );
		$sku   = (string) $p->get_sku();
		$ean   = (string) theme2exsel_product_gtin( $p );
		$mpn   = (string) $p->get_meta( 'ff_mpn', true );
		$tids  = wc_get_product_term_ids( $id, 'product_cat' );
		$all   = array();
		$names = array();
		foreach ( $tids as $tid ) {
			foreach ( array_merge( array( $tid ), get_ancestors( $tid, 'product_cat', 'taxonomy' ) ) as $c ) {
				$all[ (int) $c ] = true;
				if ( ! isset( $cats[ $c ] ) ) {
					$t          = get_term( $c, 'product_cat' );
					$cats[ $c ] = ( $t && ! is_wp_error( $t ) ) ? theme2exsel_term_label( $t ) : '';
				}
				if ( '' !== $cats[ $c ] ) {
					$names[ $cats[ $c ] ] = true;
				}
			}
		}
		$n      = count( $docs );
		$docs[] = array(
			'id'    => (int) $id,
			'title' => $title,
			'codes' => array_values( array_unique( array_filter( array( theme2exsel_search_code( $sku ), theme2exsel_search_code( $ean ), theme2exsel_search_code( $mpn ) ), function ( $c ) { return strlen( $c ) >= 3; } ) ) ),
			'tcode' => theme2exsel_search_code( $title ),
			'cats'  => array_keys( $all ),
			'stock' => $p->is_in_stock() ? 1 : 0,
			'price' => '' !== (string) $p->get_price() ? 1 : 0,
			'len'   => strlen( $title ),
		);
		$fields = array(
			THEME2EXSEL_SF_TITLE => theme2exsel_search_tokens( $title ),
			THEME2EXSEL_SF_BRAND => theme2exsel_search_tokens( $brand ),
			THEME2EXSEL_SF_CODE  => array_merge( theme2exsel_search_tokens( $sku . ' ' . $mpn ), $ean ? array( theme2exsel_search_code( $ean ) ) : array() ),
			THEME2EXSEL_SF_CAT   => theme2exsel_search_tokens( implode( ' ', array_keys( $names ) ) ),
		);
		$mask = array();
		foreach ( $fields as $bit => $toks ) {
			foreach ( $toks as $tok ) {
				$mask[ $tok ] = ( isset( $mask[ $tok ] ) ? $mask[ $tok ] : 0 ) | $bit;
			}
		}
		foreach ( $mask as $tok => $bits ) {
			$post[ $tok ][] = $n * 16 + $bits;
		}
		$img   = $p->get_image_id() ? wp_get_attachment_image_url( $p->get_image_id(), 'thumbnail' ) : '';
		$leaf  = $tids ? ( isset( $cats[ $tids[0] ] ) ? $cats[ $tids[0] ] : '' ) : '';
		$web[] = array(
			'id' => (int) $id,
			't'  => $title,
			'b'  => $brand,
			's'  => trim( $sku . ' ' . $mpn . ' ' . $ean ),
			'c'  => $leaf,
			'u'  => wp_make_link_relative( get_permalink( $id ) ),
			'm'  => $img ? wp_make_link_relative( $img ) : '',
			'k'  => $p->is_in_stock() ? 1 : 0,
			'g'  => array_keys( $all ),
		);
	}
	$vocab = array_keys( $post );
	sort( $vocab, SORT_STRING );
	$dir = theme2exsel_search_dir();
	wp_mkdir_p( $dir );
	$depts = array();
	foreach ( theme2exsel_top_departments( 13 ) as $d ) {
		$depts[ $d['slug'] ] = (int) $d['id'];
	}
	$php  = '<?php return ' . var_export( array( 'docs' => $docs, 'post' => $post, 'vocab' => $vocab, 'built' => gmdate( 'c' ) ), true ) . ';'; // phpcs:ignore WordPress.PHP.DevelopmentFunctions.error_log_var_export -- data file.
	$json = wp_json_encode( array( 'built' => gmdate( 'c' ), 'syn' => theme2exsel_search_synonyms(), 'phr' => theme2exsel_search_phrases(), 'dept' => $depts, 'docs' => $web ) );
	if ( false === $json ) {
		return array( 'built' => false, 'reason' => 'json encoding failed', 'products' => count( $docs ) );
	}
	$pub = theme2exsel_search_publish( $dir, $php, $json );
	if ( true !== $pub ) {
		return array( 'built' => false, 'reason' => $pub, 'products' => count( $docs ) );
	}
	return array( 'built' => true, 'products' => count( $docs ), 'tokens' => count( $vocab ), 'json_bytes' => strlen( $json ) );
}

/**
 * Put a built index (server php file + browser json file) in place as ONE generation.
 *
 * Both files are written in full to unique temporary names and checked, then moved over index.php and index.json. If the second
 * move fails after the first succeeded, the first is moved back, so server and browser never stay on different generations
 * (Codex backlog PR 222 P2); on any failure the previous index stays.
 *
 * @param string $dir  Index directory (with trailing slash).
 * @param string $php  Server index file body.
 * @param string $json Browser index file body.
 * @param string $tag  Temporary-name tag (tests only; default a fresh uuid).
 * @return true|string True when published, else a short reason ('short write', 'backup failed', 'publish failed').
 */
function theme2exsel_search_publish( $dir, $php, $json, $tag = '' ) {
	$tag  = '' !== $tag ? $tag : ( function_exists( 'wp_generate_uuid4' ) ? wp_generate_uuid4() : uniqid( '', true ) );
	$new  = array( 'php' => $dir . 'index.' . $tag . '.php', 'json' => $dir . 'index.' . $tag . '.json' );
	$prev = array( 'php' => $dir . 'index.' . $tag . '.prev.php', 'json' => $dir . 'index.' . $tag . '.prev.json' );
	$body = array( 'php' => $php, 'json' => $json );
	$tidy = static function ( $keep = '' ) use ( $new, $prev ) {
		foreach ( array_merge( array_values( $new ), array_values( $prev ) ) as $f ) {
			if ( $f !== $keep && is_file( $f ) ) {
				@unlink( $f ); // phpcs:ignore WordPress.PHP.NoSilencedErrors, WordPress.WP.AlternativeFunctions
			}
		}
	};
	foreach ( $new as $ext => $file ) {
		$n = file_put_contents( $file, $body[ $ext ] ); // phpcs:ignore WordPress.WP.AlternativeFunctions
		if ( strlen( $body[ $ext ] ) !== $n ) {
			$tidy();
			return 'short write';
		}
	}
	// Keep the current generation so a half-finished publish can be undone.
	$had_php   = is_file( $dir . 'index.php' );
	$have_prev = $had_php && copy( $dir . 'index.php', $prev['php'] ); // phpcs:ignore WordPress.WP.AlternativeFunctions
	if ( $had_php && ! $have_prev ) {
		$tidy();
		return 'backup failed';   // never replace a generation that cannot be put back.
	}
	$ok1       = rename( $new['php'], $dir . 'index.php' ); // phpcs:ignore WordPress.WP.AlternativeFunctions
	$ok2       = $ok1 && rename( $new['json'], $dir . 'index.json' ); // phpcs:ignore WordPress.WP.AlternativeFunctions
	$restored = true;
	if ( $ok1 && ! $ok2 ) {
		// Back to the generation the json still belongs to: the previous php, or no php at all if there was none.
		$restored = $have_prev ? rename( $prev['php'], $dir . 'index.php' ) : unlink( $dir . 'index.php' ); // phpcs:ignore WordPress.WP.AlternativeFunctions
	}
	if ( function_exists( 'opcache_invalidate' ) ) {
		opcache_invalidate( $dir . 'index.php', true );
	}
	if ( ! $restored ) {
		$tidy( $prev['php'] );   // keep the backup: it is the only copy of the previous generation.
		return 'publish failed, rollback failed';
	}
	$tidy();
	return $ok1 && $ok2 ? true : 'publish failed';
}

/**
 * The server index (loaded once per request).
 *
 * @return array|null
 */
function theme2exsel_search_index() {
	static $ix = false;
	if ( false === $ix ) {
		$file = theme2exsel_search_dir() . 'index.php';
		$ix   = is_readable( $file ) ? include $file : null; // phpcs:ignore WPThemeReview.CoreFunctionality.FileInclude.FileIncludeFound -- generated data file.
		$ix   = is_array( $ix ) && isset( $ix['docs'], $ix['post'], $ix['vocab'] ) ? $ix : null;
	}
	return $ix;
}

/**
 * Index tokens that answer one query token: itself, its synonyms, prefixes (3+ letters) and close
 * spellings. Numbers (tokens holding a digit) only match exactly or by prefix of the same number.
 *
 * @param string $q  Query token.
 * @param array  $ix Index.
 * @return array token => quality (1 exact, .85 synonym, .7 prefix, .6 typo)
 */
function theme2exsel_search_expand( $q, $ix ) {
	$out = array();
	if ( isset( $ix['post'][ $q ] ) ) {
		$out[ $q ] = 1.0;
	}
	foreach ( theme2exsel_search_synonyms() as $group ) {
		$prefix_of = false;
		if ( strlen( $q ) >= 4 ) {
			foreach ( $group as $w ) {
				$prefix_of = $prefix_of || ( 0 === strpos( $w, $q ) && $w !== $q );
			}
		}
		if ( in_array( $q, $group, true ) || $prefix_of ) {
			foreach ( $group as $syn ) {
				if ( $syn !== $q && isset( $ix['post'][ $syn ] ) ) {
					$out[ $syn ] = max( isset( $out[ $syn ] ) ? $out[ $syn ] : 0, 0.85 );
				}
			}
		}
	}
	$has_digit = (bool) preg_match( '/\d/', $q );
	$len       = strlen( $q );
	if ( $len >= 3 ) {
		// Prefix: binary search the sorted vocabulary, then walk forward.
		$v  = $ix['vocab'];
		$lo = 0;
		$hi = count( $v );
		while ( $lo < $hi ) {
			$mid = ( $lo + $hi ) >> 1;
			if ( strcmp( $v[ $mid ], $q ) < 0 ) {
				$lo = $mid + 1;
			} else {
				$hi = $mid;
			}
		}
		for ( $i = $lo, $n = 0; $i < count( $v ) && 0 === strncmp( $v[ $i ], $q, $len ) && $n < 60; $i++, $n++ ) {
			if ( $v[ $i ] === $q ) {
				continue;
			}
			// "8tb" must not become "8tbx"? allowed; but a number prefix may not extend the number itself ("8" -> "80").
			if ( $has_digit && ctype_digit( substr( $v[ $i ], $len, 1 ) ) ) {
				continue;
			}
			$out[ $v[ $i ] ] = max( isset( $out[ $v[ $i ] ] ) ? $out[ $v[ $i ] ] : 0, 0.7 );
		}
	}
	if ( ! $out && ! $has_digit && $len >= 4 ) {
		$max = $len >= 8 ? 2 : 1;
		foreach ( $ix['vocab'] as $tok ) {
			$tl = strlen( $tok );
			if ( $tl < $len - $max || $tl > $len + $max || preg_match( '/\d/', $tok ) || $tok[0] !== $q[0] ) {
				continue;
			}
			if ( levenshtein( $q, $tok ) <= $max ) {
				$out[ $tok ] = 0.6;
			}
		}
	}
	return $out;
}

/**
 * Ranked product ids for a query.
 *
 * @param string $query   Raw query.
 * @param int    $cat     Department term id to stay inside (0 = all).
 * @param int    $limit   Max results.
 * @return array ids, corrected (bool), terms (what was searched)
 */
function theme2exsel_search_run( $query, $cat = 0, $limit = 1000 ) {
	$ix = theme2exsel_search_index();
	if ( ! $ix ) {
		return null;
	}
	$query = trim( (string) $query );
	$code  = theme2exsel_search_code( $query );
	$toks  = array_values( array_unique( theme2exsel_search_tokens( $query ) ) );
	$score = array();
	// 1. Identifiers: exact code, then a code inside a part number or title.
	$single = 1 === count( $toks ) || ( strlen( $code ) >= 5 && ! preg_match( '/\s/', $query ) );
	if ( strlen( $code ) >= 4 ) {
		foreach ( $ix['docs'] as $n => $d ) {
			if ( in_array( $code, $d['codes'], true ) ) {
				$score[ $n ] = 1000;
				continue;
			}
			if ( ! $single || strlen( $code ) < 5 ) {
				continue;
			}
			foreach ( $d['codes'] as $c ) {
				// A typed beginning of a part number ("cf226" -> "cf226a"); a number may not run on into more digits.
				if ( 0 === strpos( $c, $code ) && ! ( ctype_digit( substr( $code, -1 ) ) && ctype_digit( substr( $c, strlen( $code ), 1 ) ) && strlen( $code ) < 8 ) ) {
					$score[ $n ] = 300;
					break;
				}
			}
		}
	}
	// 2. Words: every token must be answered.
	$corrected = false;
	$groups    = array();
	foreach ( $toks as $t ) {
		$exp = theme2exsel_search_expand( $t, $ix );
		if ( $exp && ! isset( $exp[ $t ] ) && min( $exp ) <= 0.6 ) {
			$corrected = true;
		}
		$groups[] = $exp;
	}
	$weights = array( THEME2EXSEL_SF_CODE => 14, THEME2EXSEL_SF_BRAND => 12, THEME2EXSEL_SF_TITLE => 10, THEME2EXSEL_SF_CAT => 6 );
	$word    = null;
	if ( $groups ) {
		$hits = array();
		foreach ( $groups as $g => $exp ) {
			$best = array();
			foreach ( $exp as $tok => $quality ) {
				foreach ( $ix['post'][ $tok ] as $packed ) {
					$n    = $packed >> 4;
					$bits = $packed & 15;
					$w    = 0;
					foreach ( $weights as $bit => $fw ) {
						if ( $bits & $bit ) {
							$w = max( $w, $fw );
						}
					}
					$v = $w * $quality;
					if ( ! isset( $best[ $n ] ) || $v > $best[ $n ] ) {
						$best[ $n ] = $v;
					}
				}
			}
			$hits[ $g ] = $best;
		}
		// Documents answering every group (AND).
		$word = null;
		foreach ( $hits as $best ) {
			$word = null === $word ? $best : array_intersect_key( $word, $best );
		}
		foreach ( (array) $word as $n => $unused ) {
			$s = 0;
			foreach ( $hits as $best ) {
				$s += $best[ $n ];
			}
			$score[ $n ] = ( isset( $score[ $n ] ) ? $score[ $n ] : 0 ) + $s + 20;
		}
		// Every word in the title, in order, is the strongest word match.
		$phrase = implode( '', $toks );
		if ( strlen( $phrase ) >= 4 ) {
			foreach ( array_keys( (array) $word ) as $n ) {
				if ( false !== strpos( $ix['docs'][ $n ]['tcode'], $phrase ) ) {
					$score[ $n ] += 25;
				}
			}
		}
	}
	if ( $cat ) {
		foreach ( array_keys( $score ) as $n ) {
			if ( ! in_array( (int) $cat, $ix['docs'][ $n ]['cats'], true ) ) {
				unset( $score[ $n ] );
			}
		}
	}
	foreach ( $score as $n => $s ) {
		$d            = $ix['docs'][ $n ];
		$score[ $n ] = $s + 2 * $d['price'] + 1 * $d['stock'] - min( 3, $d['len'] / 60 );
	}
	arsort( $score );
	$ids = array();
	foreach ( array_slice( array_keys( $score ), 0, $limit ) as $n ) {
		$ids[] = $ix['docs'][ $n ]['id'];
	}
	return array( 'ids' => $ids, 'corrected' => $corrected, 'terms' => $toks );
}

/**
 * Product searches use the engine: the main query is pinned to the ranked ids, in rank order,
 * and WordPress's own LIKE clause is dropped.
 *
 * @param WP_Query $q Query.
 */
function theme2exsel_search_pre_get_posts( $q ) {
	if ( is_admin() || ! $q->is_main_query() || ! $q->is_search() ) {
		return;
	}
	$pt = $q->get( 'post_type' );
	if ( 'product' !== $pt && array( 'product' ) !== $pt ) {
		return;
	}
	$cat = 0;
	$slug = (string) $q->get( 'product_cat' );
	if ( '' !== $slug ) {
		$t   = get_term_by( 'slug', $slug, 'product_cat' );
		$cat = $t ? (int) $t->term_id : 0;
	}
	$r = theme2exsel_search_run( (string) $q->get( 's' ), $cat );
	if ( null === $r ) {
		return;                                       // no index yet: WordPress search
	}
	$GLOBALS['theme2exsel_search_meta'] = $r;
	$q->set( 'post__in', $r['ids'] ? $r['ids'] : array( 0 ) );
	$q->set( 'orderby', 'post__in' );
	$q->set( 'order', 'ASC' );
	if ( $cat ) {
		$q->set( 'product_cat', '' );                  // the engine already applied the department
	}
	add_filter( 'posts_search', 'theme2exsel_search_drop_like', 10, 2 );
	add_filter( 'posts_search_orderby', 'theme2exsel_search_drop_relevance', 10, 2 );
}
add_action( 'pre_get_posts', 'theme2exsel_search_pre_get_posts', 30 );

/**
 * Drop WordPress's LIKE clause for the engine's query.
 *
 * @param string   $sql SQL.
 * @param WP_Query $q   Query.
 * @return string
 */
function theme2exsel_search_drop_like( $sql, $q ) {
	return ( $q->is_main_query() && $q->get( 'post__in' ) && 'post__in' === $q->get( 'orderby' ) ) ? '' : $sql;
}

/**
 * Keep the engine's order (post__in) instead of WordPress relevance.
 *
 * @param string   $sql SQL.
 * @param WP_Query $q   Query.
 * @return string
 */
function theme2exsel_search_drop_relevance( $sql, $q ) {
	return ( $q->is_main_query() && 'post__in' === $q->get( 'orderby' ) ) ? '' : $sql;
}

/**
 * The search box script (instant suggestions) and its styles, on every page with the header.
 */
function theme2exsel_search_enqueue() {
	$url = theme2exsel_search_index_url();
	if ( '' === $url ) {
		return;
	}
	$v = THEME2EXSEL_DIR . '/assets/vendor/minisearch.min.js';
	$j = THEME2EXSEL_DIR . '/assets/js/search-ai.js';
	$c = THEME2EXSEL_DIR . '/assets/css/search-ai.css';
	wp_enqueue_style( 'theme2exsel-search', THEME2EXSEL_URI . '/assets/css/search-ai.css', array( 'theme2exsel' ), (string) filemtime( $c ) );
	wp_enqueue_script( 'theme2exsel-minisearch', THEME2EXSEL_URI . '/assets/vendor/minisearch.min.js', array(), '7.2.0', array( 'in_footer' => true, 'strategy' => 'defer' ) );
	wp_enqueue_script( 'theme2exsel-search', THEME2EXSEL_URI . '/assets/js/search-ai.js', array( 'theme2exsel-minisearch' ), (string) filemtime( $j ), array( 'in_footer' => true, 'strategy' => 'defer' ) );
	wp_localize_script(
		'theme2exsel-search',
		'T2X_SEARCH',
		array(
			'index'  => $url,
			'search' => home_url( '/' ),
			'l10n'   => array(
				'products' => __( 'Products', 'theme2exsel' ),
				'all'      => __( 'See all results for', 'theme2exsel' ),
				'none'     => __( 'No match yet. Press Enter to search every product.', 'theme2exsel' ),
				'instock'  => __( 'In stock', 'theme2exsel' ),
			),
		)
	);
	unset( $v );
}
add_action( 'wp_enqueue_scripts', 'theme2exsel_search_enqueue', 25 );

/** Daily rebuild. */
function theme2exsel_search_schedule() {
	if ( ! wp_next_scheduled( 'theme2exsel_search_reindex' ) ) {
		wp_schedule_event( time() + HOUR_IN_SECONDS, 'daily', 'theme2exsel_search_reindex' );
	}
}
add_action( 'init', 'theme2exsel_search_schedule' );
add_action( 'theme2exsel_search_reindex', 'theme2exsel_search_build_index' );
