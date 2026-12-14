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
	 * @return array lines[{line, gtin, asin, mpn, brand, title, qty}], skipped, truncated
	 */
	public static function parse_csv( $path ) {
		$fh = fopen( $path, 'r' );
		$out = array( 'lines' => array(), 'skipped' => 0, 'truncated' => false );
		if ( ! $fh ) {
			return $out;
		}
		$header = fgetcsv( $fh, 0, ',', '"', '' );
		$map = array();
		$alias = array( 'gtin' => array( 'gtin', 'ean', 'upc', 'barcode', 'gtin14' ), 'asin' => array( 'asin' ), 'mpn' => array( 'mpn', 'part number', 'manufacturer part number' ), 'brand' => array( 'brand', 'manufacturer' ), 'title' => array( 'title', 'name', 'description', 'product' ), 'qty' => array( 'qty', 'quantity' ) );
		foreach ( (array) $header as $i => $h ) {
			$h = strtolower( trim( (string) preg_replace( '/^\xEF\xBB\xBF/', '', (string) $h ) ) );
			foreach ( $alias as $field => $names ) {
				if ( in_array( $h, $names, true ) && ! isset( $map[ $field ] ) ) {
					$map[ $field ] = $i;
				}
			}
		}
		$n = 1;
		while ( ( $row = fgetcsv( $fh, 0, ',', '"', '' ) ) !== false ) {
			++$n;
			if ( count( $out['lines'] ) >= self::MAX_LINES ) {
				$out['truncated'] = true;
				break;
			}
			$line = array( 'line' => $n );
			foreach ( $map as $field => $i ) {
				$line[ $field ] = isset( $row[ $i ] ) ? trim( (string) $row[ $i ] ) : '';
			}
			$line['gtin'] = isset( $line['gtin'] ) ? self::gtin( $line['gtin'] ) : '';
			if ( isset( $line['asin'] ) && 1 !== preg_match( '/^[A-Z0-9]{10}$/', strtoupper( $line['asin'] ) ) ) {
				$line['asin'] = '';
			}
			if ( '' === $line['gtin'] && empty( $line['asin'] ) && empty( $line['mpn'] ) ) {
				++$out['skipped'];
				continue;
			}
			$out['lines'][] = $line;
		}
		fclose( $fh );
		return $out;
	}

	/** Normalise a GTIN-8/12/13/14 with a valid check digit, else ''. */
	public static function gtin( $raw ) {
		$d = preg_replace( '/\D/', '', (string) $raw );
		if ( ! in_array( strlen( $d ), array( 8, 12, 13, 14 ), true ) ) {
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
