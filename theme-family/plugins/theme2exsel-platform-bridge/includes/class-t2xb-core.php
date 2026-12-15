<?php
/**
 * Pure logic of the platform bridge: profile gates, public field allowlists, price/stock
 * presentation, identity classification, signed tokens, uploads, idempotency, entitlements.
 * No WordPress calls in this file, so the same code runs under the CLI test harness.
 *
 * @package theme2exsel-platform-bridge
 */

defined( 'ABSPATH' ) || exit;

/** Profile loading and gate decisions. */
final class T2XB_Config {
	/** Gates that no configuration can open (brief doctrine / founder rulings). */
	const HARD_CLOSED = array( 'merchant_mutation', 'oauth_attach', 'own_store_writes', 'class_c', 'prime_links', 'naming_other_businesses' );

	/**
	 * Load a site profile from a directory of <ID>.json files.
	 *
	 * @param string $site_id Site id (P1, P10, ...), from server configuration only.
	 * @param string $dir     Directory.
	 * @return array Profile, or array() when missing/invalid.
	 */
	public static function load( $site_id, $dir ) {
		if ( ! is_string( $site_id ) || 1 !== preg_match( '/^P\d{1,2}$/', $site_id ) ) {
			return array();
		}
		$file = rtrim( $dir, '/' ) . '/' . $site_id . '.json';
		if ( ! is_readable( $file ) ) {
			return array();
		}
		$data = json_decode( (string) file_get_contents( $file ), true );
		if ( ! is_array( $data ) || ( $data['id'] ?? '' ) !== $site_id || '1.0' !== ( $data['schema_version'] ?? '' ) ) {
			return array();
		}
		return $data;
	}

	/**
	 * Is a gate open? Needs open=true, a complete approval record, not permanent, not hard-closed.
	 *
	 * @param array  $profile Profile.
	 * @param string $key     Gate key.
	 * @return bool
	 */
	public static function gate_open( $profile, $key ) {
		if ( in_array( $key, self::HARD_CLOSED, true ) ) {
			return false;
		}
		$gate = $profile['gates'][ $key ] ?? null;
		if ( ! is_array( $gate ) || true !== ( $gate['open'] ?? false ) || ! empty( $gate['permanent'] ) ) {
			return false;
		}
		$approval = is_array( $gate['approval'] ?? null ) ? $gate['approval'] : array();
		foreach ( array( 'ref', 'approved_by', 'date' ) as $field ) {
			if ( empty( $approval[ $field ] ) || ! is_string( $approval[ $field ] ) ) {
				return false;
			}
		}
		return true;
	}
}

/** Public field allowlist: private keys never leave the server. */
final class T2XB_Fields {
	const FORBIDDEN = array( 'upi', 'product_key', 'universal_id', 'supplier', 'supplier_id', 'supplier_name', 'supplier_sku', 'cost', 'unit_cost', 'supplier_cost', 'landed_cost', 'cost_price', 'internal_margin', 'margin_internal', 'score_weights', 'weights', 'formula', 'signing_secret', 'secret', 'api_key', 'token', 'password', 'tenant_id', 'store_id', 'provider', 'provider_name', 'source_provider' );

	/** Is a key private (exact or as a prefix/suffix part, e.g. "supplier_cost_gbp", "x_upi")? */
	public static function is_private_key( $key ) {
		$k = strtolower( (string) $key );
		if ( in_array( $k, self::FORBIDDEN, true ) ) {
			return true;
		}
		foreach ( preg_split( '/[^a-z0-9]+/', $k ) as $part ) {
			if ( in_array( $part, array( 'upi', 'supplier', 'secret', 'weights', 'cost' ), true ) ) {
				return true;
			}
		}
		return false !== strpos( $k, 'product_key' );
	}

	/**
	 * Keep only allowlisted keys, recursively; private keys are dropped even when allowlisted.
	 *
	 * @param array    $data  Data.
	 * @param string[] $allow Allowed keys (applies at every depth).
	 * @return array
	 */
	public static function allow( $data, $allow ) {
		$out = array();
		foreach ( (array) $data as $k => $v ) {
			if ( is_int( $k ) ) {
				if ( is_array( $v ) ) {
					$out[] = self::allow( $v, $allow );
				}
				continue;
			}
			if ( self::is_private_key( $k ) || ! in_array( $k, $allow, true ) ) {
				continue;
			}
			$out[ $k ] = is_array( $v ) ? self::allow( $v, $allow ) : ( is_scalar( $v ) || null === $v ? $v : null );
		}
		return $out;
	}

	/** Find private keys anywhere in a structure (for leak tests and outbound guards). */
	public static function leaks( $data, $path = '' ) {
		$found = array();
		foreach ( (array) $data as $k => $v ) {
			$p = '' === $path ? (string) $k : $path . '.' . $k;
			if ( ! is_int( $k ) && self::is_private_key( $k ) ) {
				$found[] = $p;
			}
			if ( is_array( $v ) ) {
				$found = array_merge( $found, self::leaks( $v, $p ) );
			}
		}
		return $found;
	}
}

/** Price and stock presentation: unknown, zero or stale never become a price or "in stock". */
final class T2XB_Price {
	/**
	 * Decide what an offer may show.
	 *
	 * @param array $offer   currency, tiers[{min_qty, unit_price}], fetched_at (unix), stock{state, fetched_at}.
	 * @param array $ctx     currency (site), prices_open (bool), max_age (seconds), now (unix).
	 * @return array state priced|quote|unavailable, reason, tiers, stock
	 */
	public static function present( $offer, $ctx ) {
		$now     = (int) ( $ctx['now'] ?? time() );
		$max_age = (int) ( $ctx['max_age'] ?? 93600 );
		$stock   = self::stock( $offer['stock'] ?? null, $now, $max_age );
		$result  = array( 'state' => 'quote', 'reason' => '', 'tiers' => array(), 'stock' => $stock );
		if ( empty( $ctx['prices_open'] ) ) {
			$result['reason'] = 'prices_gated';
			return $result;
		}
		if ( empty( $offer['currency'] ) || empty( $ctx['currency'] ) || strtoupper( (string) $offer['currency'] ) !== strtoupper( (string) $ctx['currency'] ) ) {
			$result['state']  = 'unavailable';
			$result['reason'] = 'currency_mismatch';
			return $result;
		}
		$fetched = isset( $offer['fetched_at'] ) && is_numeric( $offer['fetched_at'] ) ? (int) $offer['fetched_at'] : 0;
		if ( $fetched <= 0 || $now - $fetched > $max_age || $fetched > $now + 300 ) {
			$result['reason'] = 'stale_price';
			return $result;
		}
		$tiers = array();
		foreach ( is_array( $offer['tiers'] ?? null ) ? $offer['tiers'] : array() as $t ) {
			$qty   = $t['min_qty'] ?? null;
			$price = $t['unit_price'] ?? null;
			if ( ! is_numeric( $qty ) || (int) $qty < 1 || (float) $qty !== (float) (int) $qty || ! is_numeric( $price ) || ! is_finite( (float) $price ) || (float) $price <= 0 ) {
				$result['reason'] = 'invalid_tier';
				return $result;
			}
			$tiers[ (int) $qty ] = round( (float) $price, 2 );
		}
		if ( ! $tiers ) {
			$result['reason'] = 'no_tiers';
			return $result;
		}
		ksort( $tiers );
		$result['state'] = 'priced';
		foreach ( $tiers as $q => $p ) {
			$result['tiers'][] = array( 'min_qty' => $q, 'unit_price' => $p );
		}
		return $result;
	}

	/** Stock: in_stock only when fresh and explicit; everything else is "check". */
	public static function stock( $stock, $now, $max_age ) {
		if ( ! is_array( $stock ) || ! isset( $stock['state'], $stock['fetched_at'] ) || ! is_numeric( $stock['fetched_at'] ) ) {
			return 'unknown';
		}
		if ( $now - (int) $stock['fetched_at'] > $max_age ) {
			return 'unknown';
		}
		return in_array( $stock['state'], array( 'in_stock', 'out_of_stock' ), true ) ? $stock['state'] : 'unknown';
	}
}

/** Identity results from the resolver adapter. The theme never mints or guesses an identity. */
final class T2XB_Identity {
	/**
	 * Classify a resolver result.
	 *
	 * @param mixed    $result Adapter result: status, attributes{gtin, asin, mpn, brand}, upi (server-only).
	 * @param string[] $public Public identifier attributes for this site.
	 * @return array status RESOLVED|UNRESOLVED|AMBIGUOUS|ERROR, publishable, attributes
	 */
	public static function classify( $result, $public ) {
		if ( ! is_array( $result ) || ! isset( $result['status'] ) ) {
			return array( 'status' => 'ERROR', 'publishable' => false, 'attributes' => array() );
		}
		$status = strtoupper( (string) $result['status'] );
		if ( ! in_array( $status, array( 'RESOLVED', 'UNRESOLVED', 'AMBIGUOUS' ), true ) ) {
			$status = 'ERROR';
		}
		if ( 'RESOLVED' === $status && empty( $result['upi'] ) ) {
			$status = 'UNRESOLVED'; // a "resolved" answer without a registry key is not a resolution.
		}
		$attrs = T2XB_Fields::allow( is_array( $result['attributes'] ?? null ) ? $result['attributes'] : array(), $public );
		return array( 'status' => $status, 'publishable' => 'RESOLVED' === $status, 'attributes' => $attrs );
	}
}

/** Signed, expiring, subject-bound tokens (downloads, receipts). */
final class T2XB_Tokens {
	public static function sign( $payload, $secret, $ttl, $now ) {
		$payload['exp'] = (int) $now + (int) $ttl;
		$body = rtrim( strtr( base64_encode( (string) json_encode( $payload ) ), '+/', '-_' ), '=' );
		return $body . '.' . hash_hmac( 'sha256', $body, (string) $secret );
	}

	/**
	 * Verify a token and its binding.
	 *
	 * @return array payload, or array( 'error' => code )
	 */
	public static function verify( $token, $secret, $now, $expect ) {
		if ( ! is_string( $token ) || 1 !== substr_count( $token, '.' ) || '' === (string) $secret ) {
			return array( 'error' => 'malformed' );
		}
		list( $body, $mac ) = explode( '.', $token );
		if ( ! hash_equals( hash_hmac( 'sha256', $body, (string) $secret ), $mac ) ) {
			return array( 'error' => 'bad_signature' );
		}
		$payload = json_decode( (string) base64_decode( strtr( $body, '-_', '+/' ) ), true );
		if ( ! is_array( $payload ) || ! isset( $payload['exp'] ) ) {
			return array( 'error' => 'malformed' );
		}
		if ( (int) $payload['exp'] < (int) $now ) {
			return array( 'error' => 'expired' );
		}
		foreach ( $expect as $k => $v ) {
			if ( ! array_key_exists( $k, $payload ) || (string) $payload[ $k ] !== (string) $v ) {
				return array( 'error' => 'wrong_subject' );
			}
		}
		return $payload;
	}
}

/** Upload validation and price-list parsing. */
final class T2XB_Upload {
	const MAX_BYTES = 5242880;
	const MAX_LINES = 5000;

	/**
	 * Validate an uploaded file by name, size and content (not the browser's MIME claim).
	 *
	 * @return array ok(bool), type csv|xlsx, error
	 */
	public static function validate( $name, $size, $path ) {
		$ext = strtolower( (string) pathinfo( (string) $name, PATHINFO_EXTENSION ) );
		if ( ! in_array( $ext, array( 'csv', 'xlsx' ), true ) || preg_match( '/\.(php\d?|phtml|phar|js|html?|svg|exe|sh)(\.|$)/i', (string) $name ) ) {
			return array( 'ok' => false, 'error' => 'type' );
		}
		if ( (int) $size <= 0 || (int) $size > self::MAX_BYTES || ! is_readable( $path ) || filesize( $path ) !== (int) $size ) {
			return array( 'ok' => false, 'error' => 'size' );
		}
		$head = (string) file_get_contents( $path, false, null, 0, 4096 );
		if ( 'xlsx' === $ext ) {
			if ( 0 !== strpos( $head, "PK\x03\x04" ) || ! class_exists( 'ZipArchive' ) ) {
				return array( 'ok' => false, 'error' => 'content' );
			}
			$zip = new ZipArchive();
			if ( true !== $zip->open( $path ) || false === $zip->locateName( '[Content_Types].xml' ) || false === $zip->locateName( 'xl/workbook.xml' ) ) {
				return array( 'ok' => false, 'error' => 'content' );
			}
			$zip->close();
			return array( 'ok' => true, 'type' => 'xlsx' );
		}
		$utf8 = mb_check_encoding( $head, 'UTF-8' ) || mb_check_encoding( substr( $head, 0, -1 ), 'UTF-8' ) || mb_check_encoding( substr( $head, 0, -2 ), 'UTF-8' ) || mb_check_encoding( substr( $head, 0, -3 ), 'UTF-8' );
		if ( false !== strpos( $head, "\0" ) || preg_match( '/<\?php|<script/i', $head ) || ! $utf8 ) {
			return array( 'ok' => false, 'error' => 'content' );
		}
		return array( 'ok' => true, 'type' => 'csv' );
	}

	/**
	 * Parse a CSV price list into identifier lines (bounded).
	 *
	 * @return array lines[{line, status?, reason?, gtin, asin, mpn, brand, title, qty}], skipped, invalid, truncated, error
	 */
	public static function parse_csv( $path ) {
		$fh = fopen( $path, 'r' );
		if ( ! $fh ) {
			return self::map_rows( array(), 'unreadable' );
		}
		$rows = array();
		while ( ( $row = fgetcsv( $fh, 0, ',', '"', '' ) ) !== false ) {
			$rows[] = $row;
			if ( count( $rows ) > self::MAX_LINES + 1 ) {
				break;
			}
		}
		fclose( $fh );
		return self::map_rows( $rows );
	}

	/**
	 * Parse the first worksheet of an XLSX workbook (shared strings, inline strings and numbers).
	 * Entity loading stays off (PHP 8 default); the worksheet's uncompressed size is bounded.
	 */
	public static function parse_xlsx( $path ) {
		if ( ! class_exists( 'ZipArchive' ) ) {
			return self::map_rows( array(), 'unreadable' );
		}
		$zip = new ZipArchive();
		if ( true !== $zip->open( $path ) ) {
			return self::map_rows( array(), 'unreadable' );
		}
		$sheet = 'xl/worksheets/sheet1.xml';
		$wb    = $zip->getFromName( 'xl/workbook.xml' );
		$rels  = $zip->getFromName( 'xl/_rels/workbook.xml.rels' );
		if ( $wb && $rels && preg_match( '/<(?:\w+:)?sheet\b[^>]*\br:id="([^"]+)"/', $wb, $m ) && preg_match( '/<Relationship\b[^>]*Id="' . preg_quote( $m[1], '/' ) . '"[^>]*Target="([^"]+)"/', $rels, $t ) ) {
			$target = ltrim( $t[1], '/' );
			$sheet  = 0 === strpos( $target, 'xl/' ) ? $target : 'xl/' . $target;
		}
		$stat = $zip->statName( $sheet );
		if ( ! $stat || $stat['size'] > 50 * 1048576 ) {
			$zip->close();
			return self::map_rows( array(), 'no_sheet' );
		}
		$shared = array();
		$ss     = $zip->getFromName( 'xl/sharedStrings.xml' );
		if ( $ss ) {
			$x = simplexml_load_string( $ss, 'SimpleXMLElement', LIBXML_NONET );
			if ( $x ) {
				foreach ( $x->si as $si ) {
					$text = '';
					foreach ( $si->xpath( './/*[local-name()="t"]' ) as $tt ) {
						$text .= (string) $tt;
					}
					$shared[] = $text;
				}
			}
		}
		$xml = $zip->getFromName( $sheet );
		$zip->close();
		$doc = $xml ? simplexml_load_string( $xml, 'SimpleXMLElement', LIBXML_NONET ) : false;
		if ( ! $doc ) {
			return self::map_rows( array(), 'no_sheet' );
		}
		$rows = array();
		foreach ( $doc->sheetData->row as $r ) {
			$row = array();
			foreach ( $r->c as $c ) {
				$ref = (string) $c['r'];
				$col = 0;
				foreach ( str_split( preg_replace( '/\d/', '', $ref ) ) as $ch ) {
					$col = $col * 26 + ( ord( $ch ) - 64 );
				}
				$type = (string) $c['t'];
				if ( 's' === $type ) {
					$val = $shared[ (int) $c->v ] ?? '';
				} elseif ( 'inlineStr' === $type ) {
					$val = (string) $c->is->t;
				} else {
					$val = (string) $c->v;
				}
				$row[ max( 0, $col - 1 ) ] = $val;
			}
			if ( $row ) {
				$max   = max( array_keys( $row ) );
				$dense = array();
				for ( $i = 0; $i <= $max; $i++ ) {
					$dense[] = $row[ $i ] ?? '';
				}
				$rows[] = $dense;
			}
			if ( count( $rows ) > self::MAX_LINES + 1 ) {
				break;
			}
		}
		return self::map_rows( $rows );
	}

	/**
	 * Header row -> identifier lines. A row without a valid identifier is kept as an INVALID line
	 * with its reason (never silently dropped); blank rows are counted as skipped.
	 */
	public static function map_rows( $rows, $error = '' ) {
		$out = array( 'lines' => array(), 'skipped' => 0, 'invalid' => 0, 'truncated' => false, 'error' => $error );
		if ( ! $rows ) {
			if ( '' === $error ) {
				$out['error'] = 'empty';
			}
			return $out;
		}
		$header = array_shift( $rows );
		$map    = array();
		$alias  = array( 'gtin' => array( 'gtin', 'ean', 'upc', 'barcode', 'gtin14' ), 'asin' => array( 'asin' ), 'mpn' => array( 'mpn', 'part number', 'manufacturer part number' ), 'brand' => array( 'brand', 'manufacturer' ), 'title' => array( 'title', 'name', 'description', 'product' ), 'qty' => array( 'qty', 'quantity' ) );
		foreach ( (array) $header as $i => $h ) {
			$h = strtolower( trim( (string) preg_replace( '/^\xEF\xBB\xBF/', '', (string) $h ) ) );
			foreach ( $alias as $field => $names ) {
				if ( in_array( $h, $names, true ) && ! isset( $map[ $field ] ) ) {
					$map[ $field ] = $i;
				}
			}
		}
		if ( ! isset( $map['gtin'] ) && ! isset( $map['asin'] ) && ! isset( $map['mpn'] ) ) {
			$out['error'] = 'no_identifier_column';
			return $out;
		}
		$n = 1;
		foreach ( $rows as $row ) {
			++$n;
			if ( count( $out['lines'] ) >= self::MAX_LINES ) {
				$out['truncated'] = true;
				break;
			}
			if ( '' === trim( implode( '', array_map( 'strval', (array) $row ) ) ) ) {
				++$out['skipped'];
				continue;
			}
			$line = array( 'line' => $n );
			foreach ( $map as $field => $i ) {
				$line[ $field ] = isset( $row[ $i ] ) ? mb_substr( trim( (string) $row[ $i ] ), 0, 200 ) : '';
			}
			$raw_gtin = $line['gtin'] ?? '';
			$raw_asin = strtoupper( $line['asin'] ?? '' );
			$line['gtin'] = '' !== $raw_gtin ? self::gtin( $raw_gtin ) : '';
			$line['asin'] = 1 === preg_match( '/^[A-Z0-9]{10}$/', $raw_asin ) ? $raw_asin : '';
			if ( '' === $line['gtin'] && '' === $line['asin'] && empty( $line['mpn'] ) ) {
				$line['status'] = 'INVALID';
				$line['reason'] = '' !== $raw_gtin ? 'invalid_gtin' : ( '' !== $raw_asin ? 'invalid_asin' : 'no_identifier' );
				$line['raw']    = mb_substr( '' !== $raw_gtin ? $raw_gtin : $raw_asin, 0, 40 );
				++$out['invalid'];
			}
			$out['lines'][] = $line;
		}
		return $out;
	}

	/**
	 * Normalise a GTIN-8/12/13/14 with a valid check digit, else ''. 9-11 digits are accepted
	 * only as a GTIN whose leading zeros a spreadsheet dropped (numeric cell), and only when the
	 * check digit still validates after zero-padding.
	 */
	public static function gtin( $raw ) {
		$d = preg_replace( '/\D/', '', (string) $raw );
		if ( strlen( $d ) < 8 || strlen( $d ) > 14 ) {
			return '';
		}
		$d   = str_pad( $d, 14, '0', STR_PAD_LEFT );
		$sum = 0;
		for ( $i = 0; $i < 13; $i++ ) {
			$sum += (int) $d[ $i ] * ( 0 === $i % 2 ? 3 : 1 );
		}
		return ( ( 10 - $sum % 10 ) % 10 ) === (int) $d[13] ? $d : '';
	}

	/** A CSV cell safe to open in a spreadsheet (no formula injection). */
	public static function safe_cell( $value ) {
		$v = (string) $value;
		return preg_match( '/^[=+\-@\t\r]/', $v ) ? "'" . $v : $v;
	}
}

/** Replay guard over a key-value store (WordPress transients in production, an array in tests). */
final class T2XB_Idempotency {
	/**
	 * @param callable $get  fn(string $k): mixed|false
	 * @param callable $set  fn(string $k, mixed $v, int $ttl): void
	 * @param string   $scope site|user|form
	 * @param string   $key   client Idempotency-Key (32 hex)
	 * @return array valid(bool), replay(mixed|null), slot(string)
	 */
	public static function check( $get, $scope, $key ) {
		if ( ! is_string( $key ) || 1 !== preg_match( '/^[a-f0-9]{32}$/', $key ) ) {
			return array( 'valid' => false, 'replay' => null, 'slot' => '' );
		}
		$slot = 't2xb_idem_' . hash( 'sha256', $scope . '|' . $key );
		$prev = call_user_func( $get, $slot );
		return array( 'valid' => true, 'replay' => false === $prev ? null : $prev, 'slot' => $slot );
	}

	/**
	 * Atomically claim a slot (an insert that fails if the slot exists). Exactly one of N
	 * concurrent requests with the same key wins; the others replay or get "in progress".
	 *
	 * @param callable $insert fn(string $slot, string $value): bool, atomic insert-if-absent.
	 * @return bool
	 */
	public static function claim( $insert, $slot ) {
		return true === (bool) call_user_func( $insert, $slot, 'pending' );
	}
}

/**
 * Read-time adapter over the catalogue metadata the existing stores already hold, so the family
 * views work on today's products without a backfill or any write:
 *
 * - Identity: '_exsel_upi' (written by the UPI migration; GTIN-<14> | ASIN-<CC>-<10> | MPN-<XX>-<part>,
 *   the same format check as envision-assistant-bridge.php t2x_bridge_upi()) or the M14 store-link
 *   read 'exsel_upi_gtin_state' = 'gtin' with a 14-digit 'exsel_upi_gtin14'. The identity stamp
 *   ('envision_gtin14', 'envision_asin') is evidence, not a registry resolution: on its own it
 *   leaves a product UNRESOLVED. The UPI value itself never leaves this function.
 * - Offer: WooCommerce regular price (set_prices.py shelf price) plus the Tiered Pricing rules
 *   '_tiered_price_rules_type' = 'percentage' / '_percentage_price_rules' {min_qty: percent},
 *   freshness from the product's modified time, currency from the store.
 * - MOQ: '_wcmmq_min_qty' (the min/max quantity plugin set_prices.py writes).
 * Bridge-native '_t2xb_*' meta, when present, takes precedence.
 */
final class T2XB_Legacy {
	const UPI_FORMAT = '/^(GTIN-\d{14}|ASIN-[A-Z]{2}-[A-Z0-9]{10}|MPN-[A-Z0-9]{2}-.+)$/D';

	/**
	 * @param array $m Post meta (key => single value).
	 * @param array $f Product fields: global_unique_id.
	 * @return array status RESOLVED|UNRESOLVED, has_identity (bool), source, attributes{gtin, asin}
	 */
	public static function identity( $m, $f ) {
		$attrs = array();
		$gtin  = '';
		if ( 'gtin' === (string) ( $m['exsel_upi_gtin_state'] ?? '' ) && preg_match( '/^\d{14}$/', (string) ( $m['exsel_upi_gtin14'] ?? '' ) ) ) {
			$gtin = (string) $m['exsel_upi_gtin14'];
		}
		if ( '' === $gtin ) {
			$gtin = T2XB_Upload::gtin( (string) ( $f['global_unique_id'] ?? '' ) );
		}
		if ( '' === $gtin ) {
			$gtin = T2XB_Upload::gtin( (string) ( $m['envision_gtin14'] ?? '' ) );
		}
		if ( '' !== $gtin ) {
			$attrs['gtin'] = $gtin;
		}
		if ( preg_match( '/^[A-Z0-9]{10}$/', strtoupper( (string) ( $m['envision_asin'] ?? '' ) ) ) ) {
			$attrs['asin'] = strtoupper( (string) $m['envision_asin'] );
		}
		$native = strtoupper( (string) ( $m['_t2xb_identity_status'] ?? '' ) );
		if ( '' !== $native ) {
			return array( 'status' => $native, 'has_identity' => 'RESOLVED' === $native && '' !== (string) ( $m['_t2xb_identity_ref'] ?? '' ), 'source' => 'bridge', 'attributes' => $attrs );
		}
		if ( preg_match( self::UPI_FORMAT, (string) ( $m['_exsel_upi'] ?? '' ) ) ) {
			return array( 'status' => 'RESOLVED', 'has_identity' => true, 'source' => 'exsel_upi', 'attributes' => $attrs );
		}
		if ( 'gtin' === (string) ( $m['exsel_upi_gtin_state'] ?? '' ) && isset( $attrs['gtin'] ) && $attrs['gtin'] === (string) $m['exsel_upi_gtin14'] ) {
			return array( 'status' => 'RESOLVED', 'has_identity' => true, 'source' => 'upi_gtin', 'attributes' => $attrs );
		}
		return array( 'status' => 'UNRESOLVED', 'has_identity' => false, 'source' => '' !== (string) ( $m['_exsel_upi'] ?? '' ) ? 'malformed_upi' : 'not_resolved', 'attributes' => $attrs );
	}

	/**
	 * Minimum order quantity (0 = none): the bridge value when set, else the largest of the
	 * parent theme's own sources (ff_moq, the Min/Max Quantities rule when enabled) and the
	 * set_prices.py '_wcmmq_min_qty'. Same rule as theme2exsel_catv2_min_order() plus _wcmmq.
	 */
	public static function moq( $m ) {
		if ( isset( $m['_t2xb_moq'] ) && is_numeric( $m['_t2xb_moq'] ) && (int) $m['_t2xb_moq'] > 0 ) {
			return (int) $m['_t2xb_moq'];
		}
		$c = array( 0 );
		foreach ( array( 'ff_moq', '_wcmmq_min_qty' ) as $k ) {
			if ( isset( $m[ $k ] ) && is_numeric( $m[ $k ] ) ) {
				$c[] = (int) $m[ $k ];
			}
		}
		if ( 'yes' === (string) ( $m['min_max_rules'] ?? '' ) && is_numeric( $m['minimum_allowed_quantity'] ?? null ) ) {
			$c[] = (int) $m['minimum_allowed_quantity'];
		}
		$min = max( $c );
		return $min > 1 ? $min : 0;
	}

	/**
	 * Offer for T2XB_Price::present(). Values are passed through, not repaired: an empty or zero
	 * regular price, a percent of 100 or more, or a non-numeric rule produce a tier that
	 * T2XB_Price rejects (quote state), never a free or invented price.
	 *
	 * @param array $f regular_price, currency, modified (unix), manage_stock, stock_quantity, stock_status.
	 */
	public static function offer( $m, $f ) {
		if ( isset( $m['_t2xb_offer'] ) && is_array( $m['_t2xb_offer'] ) && $m['_t2xb_offer'] ) {
			return $m['_t2xb_offer'];
		}
		$regular = $f['regular_price'] ?? '';
		$base    = is_numeric( $regular ) ? (float) $regular : null;
		$moq     = self::moq( $m );
		$tiers   = array( array( 'min_qty' => max( 1, $moq ), 'unit_price' => $base ) );
		if ( 'percentage' === (string) ( $m['_tiered_price_rules_type'] ?? '' ) && is_array( $m['_percentage_price_rules'] ?? null ) ) {
			foreach ( $m['_percentage_price_rules'] as $qty => $pct ) {
				$ok_pct  = is_numeric( $pct ) && (float) $pct >= 0 && (float) $pct < 100;
				$tiers[] = array( 'min_qty' => $qty, 'unit_price' => ( null !== $base && $ok_pct ) ? round( $base * ( 1 - (float) $pct / 100 ), 2 ) : 0 );
			}
		}
		$modified = (int) ( $f['modified'] ?? 0 );
		$stock    = null;
		if ( $modified > 0 ) {
			if ( ! empty( $f['manage_stock'] ) && is_numeric( $f['stock_quantity'] ?? null ) ) {
				$stock = array( 'state' => (int) $f['stock_quantity'] > 0 ? 'in_stock' : 'out_of_stock', 'fetched_at' => $modified );
			} elseif ( in_array( $f['stock_status'] ?? '', array( 'instock', 'outofstock' ), true ) ) {
				$stock = array( 'state' => 'instock' === $f['stock_status'] ? 'in_stock' : 'out_of_stock', 'fetched_at' => $modified );
			}
		}
		return array( 'currency' => (string) ( $f['currency'] ?? '' ), 'fetched_at' => $modified, 'tiers' => $tiers, 'stock' => $stock );
	}
}

/** Server-side purchase guard: closed gates make products unpurchasable, whatever the UI shows. */
final class T2XB_Commerce {
	/**
	 * May this product be bought on this site?
	 *
	 * Modes (profile commerce.mode): unchanged (the site's existing checkout rules apply, P1),
	 * closed (nothing is purchasable), gated (purchasable only while every listed gate is open),
	 * allowlist (only the listed product ids, while every listed gate is open).
	 */
	public static function allowed( $profile, $product_id, $meta = array() ) {
		$c    = is_array( $profile['commerce'] ?? null ) ? $profile['commerce'] : array( 'mode' => 'closed' );
		$mode = (string) ( $c['mode'] ?? 'closed' );
		if ( 'unchanged' === $mode ) {
			return true;
		}
		if ( 'closed' === $mode ) {
			return false;
		}
		foreach ( (array) ( $c['gates'] ?? array() ) as $g ) {
			if ( ! T2XB_Config::gate_open( $profile, (string) $g ) ) {
				return false;
			}
		}
		if ( 'allowlist' === $mode ) {
			if ( 'C' === (string) ( $meta['_ys_class'] ?? '' ) ) {
				return false; // done-for-you services stay closed (P4 founder ruling), whatever else says.
			}
			if ( in_array( (int) $product_id, array_map( 'intval', (array) ( $c['product_ids'] ?? array() ) ), true ) ) {
				return true;
			}
			// The live YouSell release mechanism: a package opens when its _ys_on_sale meta is 'yes'
			// (yousell-e5.php ys_e5_gated()), so a founder-approved opening keeps working.
			return 'yousell_on_sale' === ( $c['live_gate'] ?? '' ) && '' !== (string) ( $meta['_ys_key'] ?? '' ) && 'yes' === (string) ( $meta['_ys_on_sale'] ?? '' );
		}
		return 'gated' === $mode && ! empty( $c['gates'] );
	}
}

/** Entitlements: feature grants with expiry, per site. */
final class T2XB_Entitlements {
	/**
	 * @param array  $grants site => feature => expiry (unix, 0 = none)
	 * @return string active|missing|expired
	 */
	public static function state( $grants, $site, $feature, $now ) {
		if ( ! isset( $grants[ $site ][ $feature ] ) || ! is_numeric( $grants[ $site ][ $feature ] ) ) {
			return 'missing';
		}
		$exp = (int) $grants[ $site ][ $feature ];
		return ( 0 === $exp || $exp > $now ) ? 'active' : 'expired';
	}
}

/** Fixed-window rate limit over the same store interface. */
final class T2XB_RateLimit {
	public static function hit( $get, $set, $bucket, $limit, $window, $now ) {
		$slot = 't2xb_rl_' . hash( 'sha256', $bucket . '|' . (int) floor( $now / $window ) );
		$n    = (int) call_user_func( $get, $slot );
		if ( $n >= $limit ) {
			return false;
		}
		call_user_func( $set, $slot, $n + 1, $window );
		return true;
	}
}
