<?php
/**
 * WordPress wiring: site selection, gates, view filter, REST intake and downloads, private
 * request records, admin status page and WP-CLI page installer.
 *
 * @package theme2exsel-platform-bridge
 */

defined( 'ABSPATH' ) || exit;

/**
 * The configured site id: server configuration only (constant, then option). Never a request
 * parameter, so a browser cannot select another business's data.
 *
 * @return string
 */
function t2xb_site_id() {
	if ( defined( 'T2XB_SITE_ID' ) ) {
		return (string) T2XB_SITE_ID;
	}
	return (string) get_option( 't2xb_site_id', '' );
}

/** The bridge profile for the configured site. */
function t2xb_profile() {
	static $p = null;
	if ( null === $p ) {
		$p = T2XB_Config::load( t2xb_site_id(), T2XB_DIR . '/config/sites' );
	}
	return $p;
}

/**
 * Does the configured site match the active child theme's profile? Every module, form and
 * download fails closed on a mismatch (wrong plugin config on a site, or a swapped theme).
 */
function t2xb_site_ok() {
	$p = t2xb_profile();
	if ( ! $p ) {
		return false;
	}
	if ( 'parent_direct' === ( $p['home']['template'] ?? '' ) ) {
		// P1 runs the parent itself; the family layer stays inactive there.
		return 'theme2exsel' === get_stylesheet();
	}
	if ( ! function_exists( 'theme2exsel_family_profile' ) ) {
		return false;
	}
	$theme = theme2exsel_family_profile();
	return isset( $theme['id'] ) && $theme['id'] === $p['id'] && get_stylesheet() === $p['slug'];
}

/** preview only with an explicit constant on a non-production environment. */
function t2xb_mode() {
	$want = defined( 'T2XB_MODE' ) ? (string) T2XB_MODE : 'production';
	return ( 'preview' === $want && 'production' !== wp_get_environment_type() ) ? 'preview' : 'production';
}

/** Per-site secret for tokens and signatures (constant, else derived from the site's salts). */
function t2xb_secret() {
	$c = 'T2XB_SECRET_' . strtoupper( t2xb_site_id() );
	return defined( $c ) ? (string) constant( $c ) : hash_hmac( 'sha256', 't2xb|' . t2xb_site_id(), wp_salt( 'auth' ) );
}

/** The environment the views and adapters read. */
function t2xb_env() {
	$p        = t2xb_profile();
	$fixtures = array();
	if ( 'preview' === t2xb_mode() ) {
		$f        = T2XB_DIR . '/fixtures/' . $p['id'] . '.json';
		$fixtures = is_readable( $f ) ? (array) json_decode( (string) file_get_contents( $f ), true ) : array(); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents
		$fixtures = (array) ( $fixtures['contracts'] ?? array() );
	}
	$endpoints = array();
	foreach ( array( 'identity_resolve', 'catalogue_offers', 'trend_scores', 'forecasts', 'prescriptive_plans', 'job_receipts', 'output_packages', 'match_offers', 'report_delivery', 'crm_intake' ) as $c ) {
		$const = 'T2XB_ENDPOINT_' . strtoupper( $c );
		if ( defined( $const ) ) {
			$endpoints[ $c ] = (string) constant( $const );
		}
	}
	$uid = get_current_user_id();
	return array(
		'site'       => $p['id'],
		'profile'    => $p,
		'mode'       => t2xb_mode(),
		'fixtures'   => $fixtures,
		'endpoints'  => $endpoints,
		'secret'     => t2xb_secret(),
		'http'       => 't2xb_http',
		'now'        => time(),
		'user'       => array( 'id' => $uid, 'can_preview' => current_user_can( 'edit_pages' ) ),
		'grants'     => $uid ? (array) get_user_meta( $uid, 't2xb_entitlements', true ) : array(),
		'products'   => 't2xb_products',
		'requests'   => 't2xb_user_requests',
		'orders'     => 't2xb_user_orders',
		'reports'    => 't2xb_user_reports',
		'results'    => 't2xb_user_results',
		'export_url' => 't2xb_export_url',
		'wc_product' => 't2xb_wc_product',
	);
}

/** Bounded server-to-server POST (used only when an endpoint is configured). */
function t2xb_http( $url, $headers, $body, $timeout ) {
	$r = wp_remote_post( $url, array( 'headers' => $headers, 'body' => $body, 'timeout' => min( 5, (int) $timeout ), 'redirection' => 0, 'reject_unsafe_urls' => true ) );
	if ( is_wp_error( $r ) ) {
		return null;
	}
	return array( (int) wp_remote_retrieve_response_code( $r ), (string) wp_remote_retrieve_body( $r ) );
}

/** Published products as view rows (identity status from backend-written meta; never guessed). */
function t2xb_products( $filter ) {
	if ( ! function_exists( 'wc_get_products' ) ) {
		return array();
	}
	$args = array( 'status' => 'publish', 'limit' => min( 48, (int) ( $filter['limit'] ?? 24 ) ), 'orderby' => 'date', 'order' => 'DESC' );
	$rows = array();
	foreach ( wc_get_products( $args ) as $product ) {
		$id     = $product->get_id();
		$status = (string) get_post_meta( $id, '_t2xb_identity_status', true );
		$rows[] = array(
			'ref'                => 'p' . $id,
			'title'              => $product->get_name(),
			'url'                => get_permalink( $id ),
			'identity_status'    => $status,
			'has_identity'       => 'RESOLVED' === $status && '' !== (string) get_post_meta( $id, '_t2xb_identity_ref', true ),
			'gtin'               => (string) $product->get_meta( '_global_unique_id' ),
			'brand'              => (string) $product->get_meta( '_t2xb_brand' ),
			'moq'                => (int) get_post_meta( $id, '_t2xb_moq', true ),
			'demand_band'        => (string) get_post_meta( $id, '_t2xb_demand_band', true ),
			'lead_time_days'     => (int) get_post_meta( $id, '_t2xb_lead_time_days', true ),
			'offer'              => (array) get_post_meta( $id, '_t2xb_offer', true ),
		);
	}
	return $rows;
}

/** Requests the user sent on this site. */
function t2xb_user_requests( $uid ) {
	$out = array();
	foreach ( get_posts( array( 'post_type' => 't2xb_request', 'post_status' => 'private', 'author' => (int) $uid, 'numberposts' => 20, 'meta_key' => '_t2xb_site', 'meta_value' => t2xb_site_id() ) ) as $p ) { // phpcs:ignore WordPress.DB.SlowDBQuery
		$out[] = array( 'reference' => (string) get_post_meta( $p->ID, '_t2xb_reference', true ), 'date' => get_the_date( 'Y-m-d', $p ) );
	}
	return $out;
}

/** The user's report orders (P4 packages only). */
function t2xb_user_orders( $uid ) {
	if ( ! function_exists( 'wc_get_orders' ) ) {
		return array();
	}
	$out = array();
	foreach ( wc_get_orders( array( 'customer_id' => (int) $uid, 'limit' => 20 ) ) as $order ) {
		$ids = array();
		foreach ( $order->get_items() as $item ) {
			$ids[] = (int) $item->get_product_id();
		}
		$is_package = false;
		foreach ( $ids as $pid ) {
			$is_package = $is_package || in_array( $pid, array( 4352, 4353 ), true ) || '' !== (string) get_post_meta( $pid, '_ys_key', true );
		}
		if ( $is_package ) {
			$out[] = array( 'number' => $order->get_id(), 'date' => $order->get_date_created() ? $order->get_date_created()->date( 'Y-m-d' ) : '', 'state_label' => wc_get_order_status_name( $order->get_status() ) );
		}
	}
	return $out;
}

/**
 * Reports for the user: first the existing YouSell order reports (_ys_reports on the order,
 * authorised by the live mu-plugin's ys_report_allowed() and downloaded through its own
 * nonce-protected admin-post route, unchanged), then files registered for this bridge.
 */
function t2xb_user_reports( $uid ) {
	$out = array();
	if ( function_exists( 'wc_get_orders' ) && function_exists( 'ys_report_allowed' ) && function_exists( 'ys_order_reports' ) ) {
		foreach ( wc_get_orders( array( 'customer_id' => (int) $uid, 'limit' => 50 ) ) as $order ) {
			if ( ! ys_report_allowed( $order, (int) $uid ) ) {
				continue;
			}
			foreach ( ys_order_reports( $order ) as $key => $report ) {
				$out[] = array(
					'id'    => (int) $order->get_id() * 1000 + count( $out ),
					'title' => (string) $report['title'],
					'date'  => $order->get_date_paid() ? $order->get_date_paid()->date( 'Y-m-d' ) : '',
					'url'   => wp_nonce_url( admin_url( 'admin-post.php?action=ys_report_download&order=' . $order->get_id() . '&report=' . rawurlencode( (string) $key ) ), 'ys_report_' . $order->get_id() . '_' . $key ),
				);
			}
		}
	}
	foreach ( get_posts( array( 'post_type' => 't2xb_file', 'post_status' => 'private', 'author' => (int) $uid, 'numberposts' => 20, 'meta_key' => '_t2xb_site', 'meta_value' => t2xb_site_id() ) ) as $p ) { // phpcs:ignore WordPress.DB.SlowDBQuery
		$out[] = array( 'id' => $p->ID, 'title' => get_the_title( $p ), 'date' => get_the_date( 'Y-m-d', $p ), 'url' => t2xb_download_url( $p->ID ) );
	}
	return $out;
}

/** The user's latest parsed price list (P8). */
function t2xb_user_results( $uid ) {
	$r = get_user_meta( (int) $uid, 't2xb_results_' . t2xb_site_id(), true );
	return is_array( $r ) ? $r : null;
}

/** Signed export link for the latest results. */
function t2xb_export_url( $uid ) {
	return t2xb_user_results( $uid ) ? add_query_arg( 't2xb_download', T2XB_Tokens::sign( array( 'site' => t2xb_site_id(), 'user' => (int) $uid, 'obj' => 'export' ), t2xb_secret(), 900, time() ), home_url( '/' ) ) : '';
}

/** Signed, user-bound, 15-minute download link. */
function t2xb_download_url( $file_id ) {
	return add_query_arg( 't2xb_download', T2XB_Tokens::sign( array( 'site' => t2xb_site_id(), 'user' => get_current_user_id(), 'obj' => (int) $file_id ), t2xb_secret(), 900, time() ), home_url( '/' ) );
}

/** A WooCommerce product's URL and purchasability. */
function t2xb_wc_product( $id ) {
	if ( ! function_exists( 'wc_get_product' ) ) {
		return array();
	}
	$p = wc_get_product( (int) $id );
	return $p ? array( 'url' => get_permalink( $p->get_id() ), 'purchasable' => $p->is_purchasable() && 'publish' === $p->get_status() ) : array();
}

/* ---- theme filters ------------------------------------------------------------------- */

add_filter(
	'theme2exsel_family_module_view',
	static function ( $view, $module ) {
		if ( ! t2xb_site_ok() ) {
			return array( 'state' => 'disabled', 'message' => __( 'This site is not configured yet.', 'theme2exsel-platform-bridge' ) );
		}
		return T2XB_Views::get( (string) $module, t2xb_env() );
	},
	10,
	2
);

add_filter(
	'theme2exsel_family_gate',
	static function ( $open, $key ) {
		return $open && t2xb_site_ok() && T2XB_Config::gate_open( t2xb_profile(), (string) $key );
	},
	10,
	2
);

add_filter( 'theme2exsel_family_rest_available', 't2xb_site_ok' );

/* ---- private records ----------------------------------------------------------------- */

add_action(
	'init',
	static function () {
		foreach ( array( 't2xb_request' => __( 'Site requests', 'theme2exsel-platform-bridge' ), 't2xb_file' => __( 'Customer files', 'theme2exsel-platform-bridge' ) ) as $type => $label ) {
			register_post_type( $type, array( 'label' => $label, 'public' => false, 'show_ui' => true, 'show_in_menu' => 'tools.php', 'capability_type' => 'post', 'capabilities' => array( 'create_posts' => 'do_not_allow' ), 'map_meta_cap' => true, 'supports' => array( 'title', 'author' ), 'show_in_rest' => false ) );
		}
	}
);

/** Private upload directory for this site (outside public listing, deny rules written). */
function t2xb_private_dir() {
	$up  = wp_upload_dir();
	$dir = trailingslashit( $up['basedir'] ) . 't2xb-private/' . t2xb_site_id();
	if ( ! is_dir( $dir ) ) {
		wp_mkdir_p( $dir );
		file_put_contents( dirname( $dir ) . '/.htaccess', "Require all denied\nDeny from all\n" ); // phpcs:ignore WordPress.WP.AlternativeFunctions
		file_put_contents( dirname( $dir ) . '/index.php', "<?php\n" ); // phpcs:ignore WordPress.WP.AlternativeFunctions
	}
	return $dir;
}

/* ---- REST ------------------------------------------------------------------------------ */

add_action(
	'rest_api_init',
	static function () {
		register_rest_route( 't2xb/v1', '/submit/(?P<form>[a-z_]{3,20})', array( 'methods' => 'POST', 'callback' => 't2xb_rest_submit', 'permission_callback' => '__return_true' ) );
	}
);

/*
 * Downloads are plain front-end links (?t2xb_download=<token>), authenticated by the normal
 * WordPress login cookie. A REST route cannot serve them: without an X-WP-Nonce header the REST
 * API treats a cookie as logged out, which is the HTTP 401 Codex QA found on c14fc14.
 */
add_action(
	'template_redirect',
	static function () {
		if ( ! isset( $_GET['t2xb_download'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- the signed token is the authorisation.
			return;
		}
		$res = t2xb_download_serve( sanitize_text_field( wp_unslash( $_GET['t2xb_download'] ) ), get_current_user_id() ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		status_header( $res['status'] );
		nocache_headers();
		if ( 200 !== $res['status'] ) {
			wp_die( esc_html( $res['message'] ), '', array( 'response' => (int) $res['status'] ) );
		}
		header( 'Content-Type: ' . $res['type'] );
		header( 'X-Content-Type-Options: nosniff' );
		header( 'Content-Disposition: attachment; filename="' . $res['filename'] . '"' );
		echo $res['body']; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- file download.
		exit;
	},
	1
);

/** A generic public error (details stay in the server log). */
function t2xb_error( $code, $status, $message = '' ) {
	return new WP_REST_Response( array( 'code' => $code, 'message' => $message ? $message : __( 'Could not send. Nothing was saved. Please try again later.', 'theme2exsel-platform-bridge' ) ), $status );
}

/**
 * Form intake. Checks, in order: site/theme match, form defined and its gates open, nonce,
 * idempotency key (replay returns the first reference), rate limit, field validation, upload
 * validation. Stores a private record on this site only; nothing is sent elsewhere.
 */
function t2xb_rest_submit( WP_REST_Request $req ) {
	if ( ! t2xb_site_ok() ) {
		return t2xb_error( 'site', 403 );
	}
	$profile = t2xb_profile();
	$form    = (string) $req['form'];
	$def     = $profile['forms'][ $form ] ?? null;
	if ( ! is_array( $def ) ) {
		return t2xb_error( 'form', 404 );
	}
	foreach ( array_merge( array( (string) $def['gate'] ), (array) ( $def['requires'] ?? array() ) ) as $g ) {
		if ( ! T2XB_Config::gate_open( $profile, $g ) ) {
			return t2xb_error( 'closed', 403, __( 'Online sending is not available yet.', 'theme2exsel-platform-bridge' ) );
		}
	}
	if ( ! wp_verify_nonce( (string) $req->get_header( 'x_wp_nonce' ), 'wp_rest' ) ) {
		return t2xb_error( 'nonce', 403 );
	}
	$uid  = get_current_user_id();
	$idem = T2XB_Idempotency::check( 't2xb_slot_value', t2xb_site_id() . '|' . $form . '|' . $uid, strtolower( (string) $req->get_header( 'idempotency_key' ) ) );
	if ( ! $idem['valid'] ) {
		return t2xb_error( 'idempotency', 400 );
	}
	if ( null !== $idem['replay'] ) {
		return t2xb_replay( $idem['replay'] );
	}
	$ip = isset( $_SERVER['REMOTE_ADDR'] ) ? sanitize_text_field( wp_unslash( $_SERVER['REMOTE_ADDR'] ) ) : '';
	if ( ! T2XB_RateLimit::hit( 'get_transient', 'set_transient', t2xb_site_id() . '|' . hash( 'sha256', $ip . wp_salt() ), 5, 600, time() ) ) {
		return t2xb_error( 'rate', 429, __( 'Too many requests. Please wait a few minutes.', 'theme2exsel-platform-bridge' ) );
	}
	$fields = array();
	$errors = array();
	foreach ( (array) $def['fields'] as $f ) {
		if ( 'file' === $f ) {
			continue;
		}
		$raw = (string) $req->get_param( $f );
		$val = in_array( $f, array( 'message', 'notes', 'links' ), true ) ? sanitize_textarea_field( $raw ) : sanitize_text_field( $raw );
		if ( 'email' === $f && '' !== $val && ! is_email( $val ) ) {
			$errors[] = $f;
		}
		$fields[ $f ] = mb_substr( $val, 0, 'message' === $f ? 4000 : 200 );
	}
	foreach ( array( 'name', 'email', 'order_number' ) as $required ) {
		if ( in_array( $required, (array) $def['fields'], true ) && '' === $fields[ $required ] ) {
			$errors[] = $required;
		}
	}
	if ( in_array( $form, array( 'quote', 'enquiry', 'feed_enquiry' ), true ) && '1' !== (string) $req->get_param( 'consent' ) ) {
		$errors[] = 'consent';
	}
	if ( 'quote' === $form ) {
		$items = json_decode( (string) $req->get_param( 'items' ), true );
		$clean = array();
		foreach ( is_array( $items ) ? array_slice( $items, 0, 200 ) : array() as $it ) {
			$ean = T2XB_Upload::gtin( (string) ( $it['ean'] ?? '' ) );
			$qty = (int) ( $it['qty'] ?? 0 );
			if ( $ean && $qty >= 1 && $qty <= 999 ) {
				$clean[] = array( 'ean' => $ean, 'qty' => $qty, 'title' => mb_substr( sanitize_text_field( (string) ( $it['title'] ?? '' ) ), 0, 200 ) );
			}
		}
		if ( ! $clean ) {
			$errors[] = 'items';
		}
		$fields['items'] = $clean;
	}
	if ( $errors ) {
		return new WP_REST_Response( array( 'code' => 'invalid', 'fields' => array_values( array_unique( $errors ) ), 'message' => __( 'Please check the highlighted fields.', 'theme2exsel-platform-bridge' ) ), 422 );
	}
	// Upload: validate and parse before anything is stored or claimed.
	$file = null;
	$parsed = null;
	if ( in_array( 'file', (array) $def['fields'], true ) ) {
		if ( ! $uid ) {
			return t2xb_error( 'auth', 401, __( 'Sign in to upload a file.', 'theme2exsel-platform-bridge' ) );
		}
		$files = $req->get_file_params();
		$f     = $files['file'] ?? null;
		if ( ! is_array( $f ) || UPLOAD_ERR_OK !== (int) ( $f['error'] ?? 1 ) || ! t2xb_is_upload( (string) $f['tmp_name'] ) ) {
			return t2xb_error( 'upload', 422, __( 'Choose a CSV or XLSX file up to 5 MB.', 'theme2exsel-platform-bridge' ) );
		}
		$check = T2XB_Upload::validate( (string) $f['name'], (int) $f['size'], (string) $f['tmp_name'] );
		if ( ! $check['ok'] ) {
			return t2xb_error( 'upload', 422, __( 'Choose a CSV or XLSX file up to 5 MB.', 'theme2exsel-platform-bridge' ) );
		}
		if ( 'profit_sheet' === $form ) {
			$parsed = 'xlsx' === $check['type'] ? T2XB_Upload::parse_xlsx( (string) $f['tmp_name'] ) : T2XB_Upload::parse_csv( (string) $f['tmp_name'] );
			if ( '' !== $parsed['error'] || ! $parsed['lines'] ) {
				$why = 'no_identifier_column' === $parsed['error'] ? __( 'No GTIN/EAN/UPC, ASIN or MPN column was found in the first row.', 'theme2exsel-platform-bridge' ) : __( 'No rows could be read from this file.', 'theme2exsel-platform-bridge' );
				return new WP_REST_Response( array( 'code' => 'unreadable', 'message' => $why ), 422 );
			}
		}
		$file = array( 'tmp' => (string) $f['tmp_name'], 'type' => $check['type'], 'name' => sanitize_file_name( (string) $f['name'] ) );
	}
	// Exactly one concurrent request with this key gets past this line.
	if ( ! T2XB_Idempotency::claim( 't2xb_claim_slot', $idem['slot'] ) ) {
		$now = t2xb_slot_value( $idem['slot'] );
		return t2xb_replay( false === $now ? 'pending' : $now );
	}
	$file_meta = null;
	if ( $file ) {
		$dest = t2xb_private_dir() . '/' . bin2hex( random_bytes( 16 ) ) . '.' . $file['type'];
		if ( ! t2xb_accept_upload( $file['tmp'], $dest ) ) {
			t2xb_slot_release( $idem['slot'] );
			return t2xb_error( 'upload', 500 );
		}
		$file_meta = array( 'path' => basename( $dest ), 'type' => $file['type'], 'name' => $file['name'] );
	}
	if ( $parsed ) {
		$valid = array_values( array_filter( $parsed['lines'], static function ( $l ) {
			return 'INVALID' !== ( $l['status'] ?? '' );
		} ) );
		$res     = T2XB_Adapters::call( 'match_offers', array( 'lines' => $valid ), t2xb_env() );
		$by_line = array();
		foreach ( 'ok' === $res['status'] ? (array) ( $res['data']['lines'] ?? array() ) : array() as $m ) {
			$by_line[ (int) ( $m['line'] ?? 0 ) ] = $m;
		}
		foreach ( $parsed['lines'] as &$line ) {
			if ( 'INVALID' === ( $line['status'] ?? '' ) ) {
				$line['offers'] = array();
				continue;
			}
			$m              = $by_line[ $line['line'] ] ?? null;
			$id             = $m ? T2XB_Identity::classify( $m, (array) $profile['privacy']['public_identifier_fields'] ) : null;
			$line['status'] = $id ? $id['status'] : 'NOT_CHECKED';
			$line['offers'] = $m && $id['publishable'] ? array_map( static function ( $o ) {
				return T2XB_Fields::allow( $o, array( 'marketplace', 'price', 'currency', 'stock', 'seller_count', 'fetched_at', 'margin' ) );
			}, (array) ( $m['offers'] ?? array() ) ) : array();
		}
		unset( $line );
		$parsed['preview'] = ! empty( $res['preview'] );
		update_user_meta( $uid, 't2xb_results_' . t2xb_site_id(), $parsed );
	}
	$reference = strtoupper( t2xb_site_id() . '-' . substr( bin2hex( random_bytes( 6 ) ), 0, 10 ) );
	$post_id   = wp_insert_post( array( 'post_type' => 't2xb_request', 'post_status' => 'private', 'post_title' => $form . ' ' . $reference, 'post_author' => $uid ), true );
	if ( is_wp_error( $post_id ) ) {
		t2xb_slot_release( $idem['slot'] );
		return t2xb_error( 'store', 500 );
	}
	update_post_meta( $post_id, '_t2xb_site', t2xb_site_id() );
	update_post_meta( $post_id, '_t2xb_form', $form );
	update_post_meta( $post_id, '_t2xb_reference', $reference );
	update_post_meta( $post_id, '_t2xb_fields', $fields );
	update_post_meta( $post_id, '_t2xb_consent_at', gmdate( 'c' ) );
	if ( $file_meta ) {
		update_post_meta( $post_id, '_t2xb_file', $file_meta );
	}
	t2xb_slot_set( $idem['slot'], $reference );
	$body = array( 'reference' => $reference );
	if ( $parsed ) {
		$body['lines']   = count( $parsed['lines'] );
		$body['invalid'] = (int) $parsed['invalid'];
	}
	return new WP_REST_Response( $body, 201 );
}

/** Answer a repeated key: the first reference, or 409 while the first request is still running. */
function t2xb_replay( $value ) {
	if ( 'pending' === $value ) {
		return new WP_REST_Response( array( 'code' => 'in_progress', 'message' => __( 'This request is already being processed.', 'theme2exsel-platform-bridge' ) ), 409 );
	}
	return new WP_REST_Response( array( 'reference' => $value, 'replayed' => true ), 200 );
}

/**
 * Is this a genuine HTTP upload? The CLI test harness (constant T2XB_TEST_HARNESS, never on a
 * production environment) may substitute a fixture path.
 */
function t2xb_is_upload( $tmp ) {
	if ( defined( 'T2XB_TEST_HARNESS' ) && 'production' !== wp_get_environment_type() ) {
		return is_file( $tmp ) && 0 === strpos( realpath( $tmp ), realpath( sys_get_temp_dir() ) );
	}
	return is_uploaded_file( $tmp );
}

/** Move the upload into the private directory. */
function t2xb_accept_upload( $tmp, $dest ) {
	if ( defined( 'T2XB_TEST_HARNESS' ) && 'production' !== wp_get_environment_type() ) {
		return copy( $tmp, $dest );
	}
	return move_uploaded_file( $tmp, $dest );
}

/**
 * Protected download: signed, unexpired, this site, this user (must be signed in), and the
 * file registered to them. Returns status, message, and for 200 the body and headers.
 */
function t2xb_download_serve( $token, $uid ) {
	$deny = static function ( $status, $message ) {
		return array( 'status' => $status, 'message' => $message );
	};
	if ( ! t2xb_site_ok() ) {
		return $deny( 403, __( 'This site is not configured yet.', 'theme2exsel-platform-bridge' ) );
	}
	if ( $uid <= 0 ) {
		return $deny( 403, __( 'Sign in to download this file.', 'theme2exsel-platform-bridge' ) );
	}
	$tok = T2XB_Tokens::verify( (string) $token, t2xb_secret(), time(), array( 'site' => t2xb_site_id(), 'user' => (int) $uid ) );
	if ( isset( $tok['error'] ) ) {
		return $deny( 403, __( 'This link has expired or is not yours. Reload the page for a new one.', 'theme2exsel-platform-bridge' ) );
	}
	if ( 'export' === $tok['obj'] ) {
		$res = t2xb_user_results( $uid );
		if ( ! $res ) {
			return $deny( 404, __( 'Nothing to export.', 'theme2exsel-platform-bridge' ) );
		}
		$fh = fopen( 'php://temp', 'w+' );
		fputcsv( $fh, array( 'line', 'status', 'reason', 'gtin', 'asin', 'mpn', 'brand', 'title' ), ',', '"', '' );
		foreach ( (array) $res['lines'] as $l ) {
			fputcsv( $fh, array_map( array( 'T2XB_Upload', 'safe_cell' ), array( $l['line'], $l['status'] ?? '', $l['reason'] ?? '', $l['gtin'] ?? '', $l['asin'] ?? '', $l['mpn'] ?? '', $l['brand'] ?? '', $l['title'] ?? '' ) ), ',', '"', '' );
		}
		rewind( $fh );
		return array( 'status' => 200, 'message' => '', 'type' => 'text/csv; charset=utf-8', 'filename' => 'results.csv', 'body' => (string) stream_get_contents( $fh ) );
	}
	$post = get_post( (int) $tok['obj'] );
	if ( ! $post || 't2xb_file' !== $post->post_type || (int) $post->post_author !== (int) $uid || get_post_meta( $post->ID, '_t2xb_site', true ) !== t2xb_site_id() ) {
		return $deny( 404, __( 'File not found.', 'theme2exsel-platform-bridge' ) );
	}
	$name = basename( (string) get_post_meta( $post->ID, '_t2xb_path', true ) );
	$path = t2xb_private_dir() . '/' . $name;
	if ( '' === $name || ! is_readable( $path ) ) {
		return $deny( 404, __( 'File not found.', 'theme2exsel-platform-bridge' ) );
	}
	return array( 'status' => 200, 'message' => '', 'type' => 'application/octet-stream', 'filename' => sanitize_file_name( get_the_title( $post ) ) . '.' . pathinfo( $name, PATHINFO_EXTENSION ), 'body' => (string) file_get_contents( $path ) ); // phpcs:ignore WordPress.WP.AlternativeFunctions
}

/**
 * Atomic insert-if-absent for idempotency slots: INSERT IGNORE on the options table's unique
 * option_name. add_option() is not used because it can upsert under a race.
 */
function t2xb_claim_slot( $slot, $value ) {
	global $wpdb;
	$n = $wpdb->query( $wpdb->prepare( "INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'no')", $slot, $value . '|' . time() ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery
	return 1 === (int) $n;
}

/** Read a claimed slot (bypassing the options cache, which another request may not share). */
function t2xb_slot_value( $slot ) {
	global $wpdb;
	$v = $wpdb->get_var( $wpdb->prepare( "SELECT option_value FROM {$wpdb->options} WHERE option_name = %s", $slot ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery
	return null === $v ? false : explode( '|', (string) $v )[0];
}

/** Set a claimed slot's final value. */
function t2xb_slot_set( $slot, $value ) {
	global $wpdb;
	$wpdb->update( $wpdb->options, array( 'option_value' => $value . '|' . time() ), array( 'option_name' => $slot ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery
}

/** Release a claim after a failure so the client can retry with the same key. */
function t2xb_slot_release( $slot ) {
	global $wpdb;
	$wpdb->delete( $wpdb->options, array( 'option_name' => $slot ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery
}

/* ---- server-side purchase guard ---------------------------------------------------------- */

/** May this product be bought here? Fails closed when the site/theme do not match. */
function t2xb_purchase_allowed( $product_id ) {
	$p = t2xb_profile();
	if ( ! $p ) {
		return true; // plugin installed but not configured: it does not touch commerce.
	}
	if ( 'unchanged' === ( $p['commerce']['mode'] ?? '' ) ) {
		return true;
	}
	return t2xb_site_ok() && T2XB_Commerce::allowed( $p, (int) $product_id );
}

/** Product ids in a cart or order that may not be bought. */
function t2xb_blocked_ids( $ids ) {
	return array_values( array_filter( array_map( 'intval', (array) $ids ), static function ( $id ) {
		return ! t2xb_purchase_allowed( $id );
	} ) );
}

function t2xb_cart_product_ids() {
	$ids = array();
	if ( function_exists( 'WC' ) && WC()->cart ) {
		foreach ( WC()->cart->get_cart() as $item ) {
			$ids[] = (int) ( $item['product_id'] ?? 0 );
		}
	}
	return $ids;
}

function t2xb_order_product_ids( $order ) {
	$ids = array();
	foreach ( $order ? $order->get_items() : array() as $item ) {
		$ids[] = (int) $item->get_product_id();
	}
	return $ids;
}

function t2xb_closed_message() {
	return __( 'Purchasing is not open for this item on this site yet. Nothing was charged.', 'theme2exsel-platform-bridge' );
}

add_filter(
	'woocommerce_is_purchasable',
	static function ( $ok, $product ) {
		return $ok && t2xb_purchase_allowed( $product->get_parent_id() ? $product->get_parent_id() : $product->get_id() );
	},
	99,
	2
);
add_filter(
	'woocommerce_variation_is_purchasable',
	static function ( $ok, $product ) {
		return $ok && t2xb_purchase_allowed( $product->get_parent_id() );
	},
	99,
	2
);
add_filter(
	'woocommerce_add_to_cart_validation',
	static function ( $ok, $product_id ) {
		if ( $ok && ! t2xb_purchase_allowed( $product_id ) ) {
			wc_add_notice( t2xb_closed_message(), 'error' );
			return false;
		}
		return $ok;
	},
	99,
	2
);
// Classic checkout.
add_action(
	'woocommerce_after_checkout_validation',
	static function ( $data, $errors ) {
		if ( t2xb_blocked_ids( t2xb_cart_product_ids() ) ) {
			$errors->add( 't2xb_closed', t2xb_closed_message() );
		}
	},
	99,
	2
);
// Every order creation path (classic, Store API/blocks): the last line before an order exists.
add_action(
	'woocommerce_checkout_create_order',
	static function ( $order ) {
		if ( t2xb_blocked_ids( t2xb_order_product_ids( $order ) ) ) {
			throw new Exception( t2xb_closed_message() );
		}
	},
	1
);
add_action(
	'woocommerce_store_api_checkout_update_order_from_request',
	static function ( $order ) {
		if ( t2xb_blocked_ids( t2xb_order_product_ids( $order ) ) ) {
			if ( class_exists( '\Automattic\WooCommerce\StoreApi\Exceptions\RouteException' ) ) {
				throw new \Automattic\WooCommerce\StoreApi\Exceptions\RouteException( 't2xb_closed', t2xb_closed_message(), 403 );
			}
			throw new Exception( t2xb_closed_message() );
		}
	},
	1
);
// Pay-for-order links on existing orders that contain closed items.
add_filter(
	'woocommerce_order_needs_payment',
	static function ( $needs, $order ) {
		return $needs && ! t2xb_blocked_ids( t2xb_order_product_ids( $order ) );
	},
	99,
	2
);
add_filter(
	'woocommerce_valid_order_statuses_for_payment',
	static function ( $statuses, $order ) {
		return $order && t2xb_blocked_ids( t2xb_order_product_ids( $order ) ) ? array() : $statuses;
	},
	99,
	2
);

/* ---- admin and CLI ------------------------------------------------------------------- */

add_action(
	'admin_menu',
	static function () {
		add_management_page( 'theme2exsel Bridge', 'theme2exsel Bridge', 'manage_options', 't2xb', 't2xb_admin_page' );
	}
);

/** Read-only status page: site, mode, match, gates and module states. */
function t2xb_admin_page() {
	if ( ! current_user_can( 'manage_options' ) ) {
		return;
	}
	$p = t2xb_profile();
	echo '<div class="wrap"><h1>theme2exsel Platform Bridge</h1>';
	echo '<p>' . esc_html( sprintf( 'Site: %s. Mode: %s. Theme match: %s.', t2xb_site_id() ? t2xb_site_id() : '(not set)', t2xb_mode(), t2xb_site_ok() ? 'yes' : 'NO (all modules disabled)' ) ) . '</p>';
	if ( $p ) {
		echo '<h2>Gates</h2><table class="widefat"><thead><tr><th>Gate</th><th>Open</th><th>Requires</th></tr></thead><tbody>';
		foreach ( (array) $p['gates'] as $k => $g ) {
			echo '<tr><td>' . esc_html( $k ) . '</td><td>' . ( T2XB_Config::gate_open( $p, $k ) ? 'open' : 'closed' ) . '</td><td>' . esc_html( (string) $g['requires'] ) . '</td></tr>';
		}
		echo '</tbody></table>';
	}
	echo '</div>';
}

if ( defined( 'WP_CLI' ) && WP_CLI ) {
	/**
	 * wp t2xb install-pages: create (or keep) the profile's pages as drafts for review.
	 */
	WP_CLI::add_command(
		't2xb install-pages',
		static function () {
			$p = t2xb_profile();
			if ( ! $p ) {
				WP_CLI::error( 'Set T2XB_SITE_ID (wp-config.php) or the t2xb_site_id option first.' );
			}
			foreach ( (array) $p['pages'] as $page ) {
				if ( get_page_by_path( $page['slug'] ) ) {
					WP_CLI::log( 'exists: ' . $page['slug'] );
					continue;
				}
				$id = wp_insert_post( array( 'post_type' => 'page', 'post_status' => 'draft', 'post_name' => $page['slug'], 'post_title' => $page['title'] ) );
				WP_CLI::log( 'created draft ' . $id . ': ' . $page['slug'] );
			}
			WP_CLI::success( 'Review the drafts, then publish them.' );
		}
	);
}
