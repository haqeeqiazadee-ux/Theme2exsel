<?php
/**
 * ff-amz-verify.php -- public "verify this message" lookup
 * Task card: pod-005 (strategy 4 messaging integrity; strategy 16 entry criterion)
 *
 * WHY THIS EXISTS
 *   POD generates exactly the message traffic phishing imitates: day-of-delivery
 *   confirmations, payment links, deposit requests, recovery links. Strategy 4
 *   requires every one of them to live on ONE signed branded domain and to be
 *   checkable through a public lookup mirroring F5's parcel lookup, and
 *   strategy 16 makes that lookup an entry criterion.
 *
 * THE SECURITY MODEL, STATED PLAINLY
 *   This endpoint answers ONE question -- "did we send this?" -- and nothing
 *   else. It takes a message token and returns a boolean plus a coarse
 *   description. It NEVER returns order contents, addresses, amounts, phone
 *   numbers, or anything else about the customer, because a public verifier
 *   that echoes order data is an order-data oracle for anyone holding a
 *   guessed token.
 *
 *   Three hardening rules follow from that:
 *     - CONSTANT-TIME comparison and a UNIFORM response shape: a verifier whose
 *       timing or payload differs between "unknown" and "known" is an oracle
 *       for token existence (F10).
 *     - RATE LIMITED per IP: without it the lookup is a token-enumeration
 *       surface.
 *     - NEGATIVE IS SAFE: any error, misconfiguration or lookup failure answers
 *       "we cannot confirm we sent this" -- the answer that protects the
 *       customer. There is no path where a failure reports a message as
 *       genuine.
 *
 * House rules (verify_amazon_own_build.py): ABSPATH guard, no get_header()/
 * get_footer()/get_sidebar(), every definition guarded, rollback = remove the
 * single require in functions.php.
 *
 * Configuration comes ONLY from wp-config.php constants (F11):
 *   define( 'FF_VERIFY_ENABLED', true );
 *   define( 'FF_VERIFY_HMAC', '<shared-secret>' );  // same secret that MINTS tokens
 *   define( 'FF_VERIFY_DOMAIN', 'pay.exsel.ai' );   // the ONE branded domain
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_verify_configured' ) ) {
	function ff_verify_configured() {
		return defined( 'FF_VERIFY_ENABLED' ) && FF_VERIFY_ENABLED
			&& defined( 'FF_VERIFY_HMAC' ) && FF_VERIFY_HMAC;
	}
}

if ( ! function_exists( 'ff_verify_domain' ) ) {
	function ff_verify_domain() {
		return defined( 'FF_VERIFY_DOMAIN' ) ? (string) FF_VERIFY_DOMAIN : '';
	}
}

/* ------------------------------------------------------------------ *
 *  1. Token minting -- the other half of the contract
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_verify_mint_token' ) ) {
	/**
	 * Mints the token that goes into an outbound message.
	 *
	 * Payload is deliberately minimal: a message KIND and an expiry. It carries
	 * no order id and no customer reference, so a leaked token discloses
	 * nothing -- it only proves the message was minted by us.
	 *
	 * @param string $kind  one of: delivery_confirm, payment_link, deposit_request, recovery_link
	 * @param int    $ttl   seconds until the token stops verifying
	 */
	function ff_verify_mint_token( $kind, $ttl = 172800 ) {
		if ( ! ff_verify_configured() ) { return ''; }
		$kinds = ff_verify_kinds();
		if ( ! isset( $kinds[ $kind ] ) ) { return ''; }
		$exp     = time() + max( 60, (int) $ttl );
		$nonce   = bin2hex( random_bytes( 8 ) );
		$payload = $kind . '.' . $exp . '.' . $nonce;
		$sig     = hash_hmac( 'sha256', $payload, (string) FF_VERIFY_HMAC );
		return $payload . '.' . substr( $sig, 0, 32 );
	}
}

if ( ! function_exists( 'ff_verify_kinds' ) ) {
	/**
	 * Message kinds and the customer-facing sentence each one verifies to.
	 *
	 * Every sentence restates the standing promise that we never ask for card
	 * details by phone (strategy 4). The verifier is the one place a suspicious
	 * customer is guaranteed to look, so it is the right place to repeat it.
	 */
	function ff_verify_kinds() {
		$never = __( 'We never ask for card details, PINs or passwords by phone or message.', 'ff-pod' );
		return array(
			'delivery_confirm' => __( 'A delivery confirmation message.', 'ff-pod' ) . ' ' . $never,
			'payment_link'     => __( 'A payment link for an order you placed.', 'ff-pod' ) . ' ' . $never,
			'deposit_request'  => __( 'A deposit request for an order you placed.', 'ff-pod' ) . ' ' . $never,
			'recovery_link'    => __( 'A link to complete a checkout you started.', 'ff-pod' ) . ' ' . $never,
		);
	}
}

/* ------------------------------------------------------------------ *
 *  2. Verification
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_verify_check_token' ) ) {
	/**
	 * @return array{genuine:bool, reason:string, description:string}
	 *
	 * `reason` is for OUR logs. The public response never distinguishes
	 * malformed from expired from forged -- all three are "we cannot confirm",
	 * because telling an attacker which part of their forgery failed is a
	 * free oracle.
	 */
	function ff_verify_check_token( $token ) {
		$no = array( 'genuine' => false, 'reason' => 'unverified', 'description' => '' );
		if ( ! ff_verify_configured() ) { return $no; }

		$token = (string) $token;
		if ( strlen( $token ) > 256 ) { return $no; }
		$parts = explode( '.', $token );
		if ( 4 !== count( $parts ) ) { return $no; }

		list( $kind, $exp, $nonce, $sig ) = $parts;
		$kinds = ff_verify_kinds();
		if ( ! isset( $kinds[ $kind ] ) ) { return $no; }
		if ( ! ctype_digit( (string) $exp ) ) { return $no; }
		if ( ! ctype_xdigit( (string) $nonce ) || ! ctype_xdigit( (string) $sig ) ) { return $no; }

		$want = substr(
			hash_hmac( 'sha256', $kind . '.' . $exp . '.' . $nonce, (string) FF_VERIFY_HMAC ),
			0, 32 );
		// hash_equals: a non-constant-time compare here leaks the signature
		// one byte at a time under repeated queries.
		if ( ! hash_equals( $want, (string) $sig ) ) {
			return array( 'genuine' => false, 'reason' => 'bad_signature', 'description' => '' );
		}
		if ( (int) $exp < time() ) {
			return array( 'genuine' => false, 'reason' => 'expired', 'description' => '' );
		}
		return array( 'genuine' => true, 'reason' => 'ok', 'description' => $kinds[ $kind ] );
	}
}

/* ------------------------------------------------------------------ *
 *  3. Rate limiting
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_verify_rate_ok' ) ) {
	/**
	 * Per-IP fixed window. Transient-backed, so it degrades to "allow" if the
	 * object cache is unavailable -- a verifier that stops answering during a
	 * cache outage pushes worried customers toward the phishing message, which
	 * is worse than a briefly unthrottled lookup.
	 */
	function ff_verify_rate_ok( $limit = 30, $window = 60 ) {
		$ip = isset( $_SERVER['REMOTE_ADDR'] ) ? (string) $_SERVER['REMOTE_ADDR'] : '';
		if ( '' === $ip ) { return true; }
		$key = 'ff_verify_rl_' . md5( $ip );
		$n   = (int) get_transient( $key );
		if ( $n >= (int) $limit ) { return false; }
		set_transient( $key, $n + 1, (int) $window );
		return true;
	}
}

/* ------------------------------------------------------------------ *
 *  4. Public REST route
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_verify_register_route' ) ) {
	function ff_verify_register_route() {
		register_rest_route( 'exsel/v1', '/verify-message', array(
			'methods'             => 'GET',
			'permission_callback' => '__return_true',   // public by design
			'callback'            => 'ff_verify_rest',
			'args'                => array(
				'token' => array( 'required' => false, 'type' => 'string' ),
			),
		) );
	}
}

if ( ! function_exists( 'ff_verify_rest' ) ) {
	/**
	 * UNIFORM response shape in every branch. Same keys, same order, whether
	 * the token is genuine, forged, expired or absent.
	 */
	function ff_verify_rest( $request ) {
		$body = array(
			'genuine'     => false,
			'domain'      => ff_verify_domain(),
			'description' => '',
			'notice'      => __( 'We never ask for card details, PINs or passwords by phone or message. If a message asks for them, it is not from us.', 'ff-pod' ),
		);
		if ( ! ff_verify_rate_ok() ) {
			return new WP_REST_Response( $body, 429 );
		}
		$token = $request instanceof WP_REST_Request ? (string) $request->get_param( 'token' ) : '';
		$res   = ff_verify_check_token( $token );
		$body['genuine']     = (bool) $res['genuine'];
		$body['description'] = (string) $res['description'];
		return new WP_REST_Response( $body, 200 );
	}
}
if ( ff_verify_configured() ) {
	add_action( 'rest_api_init', 'ff_verify_register_route' );
}

/* ------------------------------------------------------------------ *
 *  5. Shortcode surface
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_verify_shortcode' ) ) {
	/**
	 * [exsel_verify_message] -- the human-facing page the messages link to.
	 * Escapes every echoed value: the token is attacker-controlled input.
	 */
	function ff_verify_shortcode() {
		$token  = isset( $_GET['token'] ) ? sanitize_text_field( wp_unslash( $_GET['token'] ) ) : '';
		$domain = ff_verify_domain();
		$out    = '<div class="ffv-verify">';
		if ( '' !== $token ) {
			$res = ff_verify_rate_ok() ? ff_verify_check_token( $token )
				: array( 'genuine' => false, 'description' => '' );
			if ( ! empty( $res['genuine'] ) ) {
				$out .= '<p class="ffv-verify__ok"><strong>'
					. esc_html__( 'This message was sent by us.', 'ff-pod' ) . '</strong> '
					. esc_html( $res['description'] ) . '</p>';
			} else {
				$out .= '<p class="ffv-verify__no"><strong>'
					. esc_html__( 'We cannot confirm we sent this message.', 'ff-pod' )
					. '</strong> '
					. esc_html__( 'Do not follow its links or share any details. Contact us through the website instead.', 'ff-pod' )
					. '</p>';
			}
		}
		$out .= '<form method="get" class="ffv-verify__form">'
			. '<label for="ffv-token">' . esc_html__( 'Paste the code from the message', 'ff-pod' ) . '</label>'
			. '<input id="ffv-token" type="text" name="token" value="' . esc_attr( $token ) . '" maxlength="256" />'
			. '<button type="submit">' . esc_html__( 'Check this message', 'ff-pod' ) . '</button>'
			. '</form>';
		if ( '' !== $domain ) {
			$out .= '<p class="ffv-verify__domain">'
				. sprintf(
					/* translators: %s: the one branded messaging domain */
					esc_html__( 'Every genuine payment or delivery link from us is on %s. Any other domain is not us.', 'ff-pod' ),
					'<strong>' . esc_html( $domain ) . '</strong>' )
				. '</p>';
		}
		$out .= '<p class="ffv-verify__never">'
			. esc_html__( 'We never ask for card details, PINs or passwords by phone or message.', 'ff-pod' )
			. '</p></div>';
		return $out;
	}
}
if ( ff_verify_configured() ) {
	add_shortcode( 'exsel_verify_message', 'ff_verify_shortcode' );
}
