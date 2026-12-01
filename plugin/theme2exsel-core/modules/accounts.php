<?php
/**
 * Accounts module (`social_login`): sign in with Google, Facebook or Amazon on the WooCommerce account page.
 *
 * OAuth 2.0 authorization-code flow. A provider's button appears only once its client id AND secret are set. Every
 * start carries a one-time state bound to an HttpOnly cookie in this browser; Google and Amazon use PKCE (S256) and
 * Google's ID token is checked for audience, issuer, expiry and nonce. New customers get a normal WooCommerce customer
 * account, created only from a provider-verified e-mail address. An existing account is never matched by e-mail address:
 * the customer signs in with the password once and connects the provider from the account page (an account someone else
 * registered under the same address would otherwise keep that person's access). A password reset or change removes every
 * link. Staff accounts (anyone who can edit posts or manage the shop) can never sign in or connect this way. Provider
 * tokens are used once to read the profile and never stored; only the provider's account id is kept (user meta).
 *
 * Redirect URIs to register with each provider are shown on the module's settings tab.
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

if ( theme2exsel_core_enabled( 'social_login' ) && ! class_exists( 'Theme2exsel_Core_Social_Login' ) ) {

	/**
	 * Social sign-in.
	 */
	final class Theme2exsel_Core_Social_Login {

		const PATH     = '/social-login/';
		const QUERY    = 't2xc_sl';
		const COOKIE   = 't2xc_sl';
		const TTL      = 600;
		const META_SUB = '_t2xc_sl_sub_';
		const FB_GRAPH = 'https://graph.facebook.com/v22.0';

		/**
		 * Provider definitions: endpoints and scopes (filter theme2exsel_core_social_login_providers to change endpoints).
		 *
		 * @return array
		 */
		private static function providers() {
			// Login with Amazon issues tokens per region: Europe at api.amazon.co.uk, elsewhere at api.amazon.com.
			$base   = function_exists( 'WC' ) && WC()->countries ? (string) WC()->countries->get_base_country() : '';
			$europe = in_array( $base, array( 'GB', 'IE', 'DE', 'FR', 'ES', 'IT', 'NL', 'BE', 'LU', 'AT', 'PL', 'SE', 'DK', 'FI', 'PT', 'CZ', 'SK', 'HU', 'RO', 'BG', 'GR', 'HR', 'SI', 'EE', 'LV', 'LT', 'CY', 'MT', 'NO', 'CH' ), true );
			$list   = array(
				'google'   => array(
					'label'     => 'Google',
					'authorize' => 'https://accounts.google.com/o/oauth2/v2/auth',
					'token'     => 'https://oauth2.googleapis.com/token',
					'scope'     => 'openid email profile',
					'pkce'      => true,
				),
				'facebook' => array(
					'label'     => 'Facebook',
					'authorize' => 'https://www.facebook.com/v22.0/dialog/oauth',
					'token'     => self::FB_GRAPH . '/oauth/access_token',
					'scope'     => 'email,public_profile',
					'pkce'      => false,
				),
				'amazon'   => array(
					'label'     => 'Amazon',
					'authorize' => 'https://www.amazon.com/ap/oa',
					'token'     => $europe ? 'https://api.amazon.co.uk/auth/o2/token' : 'https://api.amazon.com/auth/o2/token',
					'profile'   => 'https://api.amazon.com/user/profile',
					'scope'     => 'profile',
					'pkce'      => true,
				),
			);
			$list   = (array) apply_filters( 'theme2exsel_core_social_login_providers', $list );
			return array_intersect_key( $list, array_flip( array( 'google', 'facebook', 'amazon' ) ) );
		}

		/** Hooks. */
		public static function boot() {
			add_action( 'init', array( __CLASS__, 'route' ), 1 );
			add_action( 'woocommerce_login_form_end', array( __CLASS__, 'buttons_login' ) );
			add_action( 'woocommerce_register_form_end', array( __CLASS__, 'buttons_register' ) );
			add_action( 'woocommerce_before_customer_login_form', array( __CLASS__, 'error_notice' ), 5 );
			add_action( 'woocommerce_account_content', array( __CLASS__, 'error_notice' ), 1 );
			add_action( 'woocommerce_account_dashboard', array( __CLASS__, 'account_panel' ) );
			add_action( 'wp_enqueue_scripts', array( __CLASS__, 'assets' ) );
			add_action( 'admin_notices', array( __CLASS__, 'settings_help' ) );
			// A reset or changed password ends every social link, so a link made before the owner took control of the
			// account (for example by someone who registered the address first) does not survive the owner's reset.
			add_action( 'password_reset', array( __CLASS__, 'drop_links' ) );
			add_action( 'wp_set_password', array( __CLASS__, 'drop_links_by_id' ), 10, 2 );
			add_action( 'profile_update', array( __CLASS__, 'on_profile_update' ), 10, 2 );
		}

		/**
		 * Client id and secret for a provider, or null when it is not configured.
		 *
		 * @param string $provider Provider key.
		 * @return array|null
		 */
		private static function creds( $provider ) {
			$id  = trim( (string) theme2exsel_core_get( 'social_login', $provider . '_id', '' ) );
			$sec = trim( (string) theme2exsel_core_get( 'social_login', $provider . '_secret', '' ) );
			return ( '' !== $id && '' !== $sec ) ? array( $id, $sec ) : null;
		}

		/**
		 * Providers that are configured, in display order.
		 *
		 * @return array
		 */
		private static function enabled() {
			$out = array();
			foreach ( self::providers() as $key => $p ) {
				if ( self::creds( $key ) ) {
					$out[ $key ] = $p;
				}
			}
			return $out;
		}

		/**
		 * A social-login URL: /social-login/<provider>/<action> with pretty permalinks, else a query argument.
		 *
		 * @param string $provider Provider key.
		 * @param string $action   start | callback | unlink.
		 * @return string
		 */
		private static function url( $provider, $action ) {
			if ( '' !== (string) get_option( 'permalink_structure' ) ) {
				return home_url( self::PATH . $provider . '/' . $action );
			}
			return add_query_arg( self::QUERY, $provider . '/' . $action, home_url( '/' ) );
		}

		/**
		 * The redirect URI registered with the provider.
		 *
		 * @param string $provider Provider key.
		 * @return string
		 */
		private static function redirect_uri( $provider ) {
			return self::url( $provider, 'callback' );
		}

		/**
		 * The account page.
		 *
		 * @return string
		 */
		private static function account_url() {
			return function_exists( 'wc_get_page_permalink' ) ? wc_get_page_permalink( 'myaccount' ) : home_url( '/' );
		}

		/** Handle /social-login/<provider>/(start|callback|unlink) before WordPress builds a query. */
		public static function route() {
			// phpcs:disable WordPress.Security.NonceVerification.Recommended -- routing only; each action checks its own nonce or OAuth state.
			$hit = '';
			if ( isset( $_GET[ self::QUERY ] ) ) {
				$hit = sanitize_text_field( wp_unslash( $_GET[ self::QUERY ] ) );
			} else {
				$path = (string) wp_parse_url( isset( $_SERVER['REQUEST_URI'] ) ? sanitize_text_field( wp_unslash( $_SERVER['REQUEST_URI'] ) ) : '', PHP_URL_PATH );
				$base = (string) wp_parse_url( home_url( self::PATH ), PHP_URL_PATH );
				if ( '' !== $base && 0 === strpos( $path, $base ) ) {
					$hit = substr( $path, strlen( $base ) );
				}
			}
			// phpcs:enable
			if ( '' === $hit || ! preg_match( '#^(google|facebook|amazon)/(start|callback|unlink)/?$#', $hit, $m ) ) {
				return;
			}
			nocache_headers();
			do_action( 'litespeed_control_set_nocache', 'theme2exsel social login' );
			if ( ! function_exists( 'WC' ) || ! self::creds( $m[1] ) || ! isset( self::providers()[ $m[1] ] ) ) {
				self::fail( 'unavailable' );
			}
			if ( 'start' === $m[2] ) {
				self::start( $m[1] );
			}
			if ( 'unlink' === $m[2] ) {
				self::unlink( $m[1] );
			}
			self::callback( $m[1] );
		}

		/**
		 * Base64url without padding.
		 *
		 * @param string $bin Bytes.
		 * @return string
		 */
		private static function b64url( $bin ) {
			return theme2exsel_core_b64url_encode( $bin );
		}

		/**
		 * Set or clear the state-binding cookie.
		 *
		 * @param string $value   Value.
		 * @param int    $expires Expiry time.
		 */
		private static function set_cookie( $value, $expires ) {
			setcookie(
				self::COOKIE,
				$value,
				array(
					'expires'  => $expires,
					'path'     => '/',
					'secure'   => is_ssl(),
					'httponly' => true,
					'samesite' => 'Lax',
				)
			);
		}

		/**
		 * Send the browser to the provider with a one-time state bound to a cookie in this browser.
		 *
		 * @param string $provider Provider key.
		 */
		private static function start( $provider ) {
			// Signed in: this connects the provider to the current account, and needs the nonce from the account page.
			$link_user = 0;
			if ( is_user_logged_in() ) {
				if ( ! isset( $_GET['_wpnonce'] ) || ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_GET['_wpnonce'] ) ), 't2xc_sl_link_' . $provider ) ) {
					self::fail( 'expired' );
				}
				if ( self::is_staff( wp_get_current_user() ) ) {
					self::fail( 'staff' );
				}
				$link_user = get_current_user_id();
			}
			$p        = self::providers()[ $provider ];
			$creds    = self::creds( $provider );
			$state    = self::b64url( random_bytes( 32 ) );
			$binding  = self::b64url( random_bytes( 32 ) );
			$verifier = self::b64url( random_bytes( 48 ) );
			$nonce    = self::b64url( random_bytes( 16 ) );
			$back     = isset( $_GET['redirect_to'] ) ? wp_validate_redirect( esc_url_raw( wp_unslash( $_GET['redirect_to'] ) ), '' ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- a same-site redirect target, validated.
			set_transient(
				't2xc_sl_' . hash( 'sha256', $state ),
				array(
					'provider' => $provider,
					'binding'  => hash( 'sha256', $binding ),
					'verifier' => $verifier,
					'nonce'    => $nonce,
					'back'     => $back,
					'link'     => $link_user,
				),
				self::TTL
			);
			self::set_cookie( $binding, time() + self::TTL );
			$args = array(
				'client_id'     => $creds[0],
				'redirect_uri'  => self::redirect_uri( $provider ),
				'response_type' => 'code',
				'scope'         => $p['scope'],
				'state'         => $state,
			);
			if ( ! empty( $p['pkce'] ) ) {
				$args['code_challenge']        = self::b64url( hash( 'sha256', $verifier, true ) );
				$args['code_challenge_method'] = 'S256';
			}
			if ( 'google' === $provider ) {
				$args['nonce']  = $nonce;
				$args['prompt'] = 'select_account';
			}
			wp_redirect( $p['authorize'] . '?' . http_build_query( $args, '', '&', PHP_QUERY_RFC3986 ) ); // phpcs:ignore WordPress.Security.SafeRedirect.wp_redirect_wp_redirect -- fixed provider endpoint.
			exit;
		}

		/**
		 * Back from the provider: check state and cookie, exchange the code, find or create the customer, sign in.
		 *
		 * @param string $provider Provider key.
		 */
		private static function callback( $provider ) {
			// phpcs:disable WordPress.Security.NonceVerification.Recommended -- the OAuth state bound to a browser cookie is the CSRF check here.
			$state = isset( $_GET['state'] ) ? sanitize_text_field( wp_unslash( $_GET['state'] ) ) : '';
			$code  = isset( $_GET['code'] ) ? sanitize_text_field( wp_unslash( $_GET['code'] ) ) : '';
			$error = isset( $_GET['error'] ) ? sanitize_key( wp_unslash( $_GET['error'] ) ) : '';
			// phpcs:enable
			$key   = 't2xc_sl_' . hash( 'sha256', $state );
			$saved = '' !== $state ? get_transient( $key ) : false;
			if ( '' !== $state ) {
				delete_transient( $key );   // One use only, whatever happens next.
			}
			$cookie = isset( $_COOKIE[ self::COOKIE ] ) ? sanitize_text_field( wp_unslash( $_COOKIE[ self::COOKIE ] ) ) : '';
			self::set_cookie( '', time() - 3600 );
			if ( ! is_array( $saved ) || $saved['provider'] !== $provider || '' === $cookie || ! hash_equals( (string) $saved['binding'], hash( 'sha256', $cookie ) ) ) {
				self::fail( 'expired' );
			}
			if ( '' !== $error || '' === $code ) {
				self::fail( 'cancelled' );
			}
			$identity = self::identity( $provider, $code, $saved );
			if ( ! is_array( $identity ) ) {
				self::fail( is_string( $identity ) ? $identity : 'provider' );
			}
			if ( ! empty( $saved['link'] ) ) {
				self::link_current( $provider, $identity, (int) $saved['link'] );
			}
			$user_id = self::user_for( $provider, $identity );
			if ( ! is_int( $user_id ) ) {
				self::fail( $user_id );
			}
			$user = get_userdata( $user_id );
			wc_set_customer_auth_cookie( $user_id );
			update_user_meta( $user_id, '_t2xc_sl_last', $provider . ' ' . gmdate( 'c' ) );
			do_action( 'wp_login', $user->user_login, $user ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- core hook, so other plugins see the sign-in.
			wp_safe_redirect( '' !== $saved['back'] ? $saved['back'] : self::account_url() );
			exit;
		}

		/**
		 * POST and decode JSON, or null.
		 *
		 * @param string $url  URL.
		 * @param array  $body Form body.
		 * @return array|null
		 */
		private static function post( $url, $body ) {
			$r = wp_remote_post(
				$url,
				array(
					'timeout' => 15,
					'body'    => $body,
				)
			);
			$j = is_wp_error( $r ) ? null : json_decode( (string) wp_remote_retrieve_body( $r ), true );
			return is_array( $j ) ? $j : null;
		}

		/**
		 * GET and decode JSON (200 only), or null.
		 *
		 * @param string $url     URL.
		 * @param array  $headers Headers.
		 * @return array|null
		 */
		private static function get( $url, $headers = array() ) {
			$r = wp_remote_get(
				$url,
				array(
					'timeout' => 15,
					'headers' => $headers,
				)
			);
			if ( is_wp_error( $r ) || 200 !== (int) wp_remote_retrieve_response_code( $r ) ) {
				return null;
			}
			$j = json_decode( (string) wp_remote_retrieve_body( $r ), true );
			return is_array( $j ) ? $j : null;
		}

		/**
		 * The signed-in person at the provider: sub, email (verified only), first and last name. A string is an error code.
		 *
		 * @param string $provider Provider key.
		 * @param string $code     Authorization code.
		 * @param array  $saved    Saved state.
		 * @return array|string
		 */
		private static function identity( $provider, $code, $saved ) {
			list( $id, $secret ) = self::creds( $provider );
			$p    = self::providers()[ $provider ];
			$body = array(
				'grant_type'    => 'authorization_code',
				'code'          => $code,
				'redirect_uri'  => self::redirect_uri( $provider ),
				'client_id'     => $id,
				'client_secret' => $secret,
			);
			if ( ! empty( $p['pkce'] ) ) {
				$body['code_verifier'] = $saved['verifier'];
			}
			$tok = self::post( $p['token'], $body );
			if ( ! is_array( $tok ) || empty( $tok['access_token'] ) || ! is_string( $tok['access_token'] ) ) {
				return 'provider';
			}
			if ( 'google' === $provider ) {
				// The ID token came straight from Google's token endpoint over TLS, so its claims are checked, not its
				// signature (OpenID Connect Core 3.1.3.7).
				$parts  = explode( '.', (string) ( $tok['id_token'] ?? '' ) );
				$claims = 3 === count( $parts ) ? json_decode( theme2exsel_core_b64url_decode( $parts[1] ), true ) : null; // JWT payload.
				if ( ! is_array( $claims ) || ( $claims['aud'] ?? '' ) !== $id || ! in_array( $claims['iss'] ?? '', array( 'https://accounts.google.com', 'accounts.google.com' ), true )
					|| (int) ( $claims['exp'] ?? 0 ) < time() || ! hash_equals( (string) $saved['nonce'], (string) ( $claims['nonce'] ?? '' ) ) || empty( $claims['sub'] ) ) {
					return 'provider';
				}
				if ( empty( $claims['email'] ) || true !== ( $claims['email_verified'] ?? false ) ) {
					return 'no_email';
				}
				return array(
					'sub'   => (string) $claims['sub'],
					'email' => (string) $claims['email'],
					'first' => (string) ( $claims['given_name'] ?? '' ),
					'last'  => (string) ( $claims['family_name'] ?? '' ),
				);
			}
			if ( 'facebook' === $provider ) {
				// Facebook returns an e-mail address only when the person has confirmed it.
				$proof = hash_hmac( 'sha256', $tok['access_token'], $secret );
				$me    = self::get(
					self::FB_GRAPH . '/me?' . http_build_query(
						array(
							'fields'          => 'id,email,first_name,last_name',
							'access_token'    => $tok['access_token'],
							'appsecret_proof' => $proof,
						)
					)
				);
				if ( ! is_array( $me ) || empty( $me['id'] ) ) {
					return 'provider';
				}
				if ( empty( $me['email'] ) ) {
					return 'no_email';
				}
				return array(
					'sub'   => (string) $me['id'],
					'email' => (string) $me['email'],
					'first' => (string) ( $me['first_name'] ?? '' ),
					'last'  => (string) ( $me['last_name'] ?? '' ),
				);
			}
			// Login with Amazon returns the account's verified e-mail address.
			$me = self::get( (string) ( $p['profile'] ?? 'https://api.amazon.com/user/profile' ), array( 'Authorization' => 'Bearer ' . $tok['access_token'] ) );
			if ( ! is_array( $me ) || empty( $me['user_id'] ) ) {
				return 'provider';
			}
			if ( empty( $me['email'] ) ) {
				return 'no_email';
			}
			$name = preg_split( '/\s+/', trim( (string) ( $me['name'] ?? '' ) ), 2 );
			return array(
				'sub'   => (string) $me['user_id'],
				'email' => (string) $me['email'],
				'first' => (string) ( $name[0] ?? '' ),
				'last'  => (string) ( $name[1] ?? '' ),
			);
		}

		/**
		 * Staff accounts never use social sign-in.
		 *
		 * @param WP_User|false|null $user User.
		 * @return bool
		 */
		private static function is_staff( $user ) {
			return $user && ( user_can( $user, 'edit_posts' ) || user_can( $user, 'manage_woocommerce' ) || user_can( $user, 'manage_options' ) );
		}

		/**
		 * The customer for this identity: linked before, else created. An existing account with the same e-mail is never
		 * linked here: the customer connects it from the account page while signed in.
		 *
		 * @param string $provider Provider key.
		 * @param array  $identity Identity.
		 * @return int|string User id, or an error code.
		 */
		private static function user_for( $provider, $identity ) {
			$email = sanitize_email( $identity['email'] );
			if ( ! is_email( $email ) ) {
				return 'no_email';
			}
			$linked = self::linked_user( $provider, $identity['sub'] );
			if ( $linked ) {
				return self::is_staff( $linked ) ? 'staff' : (int) $linked->ID;
			}
			$user = get_user_by( 'email', $email );
			if ( $user ) {
				return self::is_staff( $user ) ? 'staff' : 'exists';
			}
			if ( 'yes' !== get_option( 'woocommerce_enable_myaccount_registration' )
				|| ( function_exists( 'theme2exsel_core_shield_held' ) && theme2exsel_core_shield_held( 'signup' ) ) ) {
				return 'no_signup';
			}
			$id = wc_create_new_customer(
				$email,
				'',
				wp_generate_password( 32, true, true ),
				array(
					'first_name' => sanitize_text_field( $identity['first'] ),
					'last_name'  => sanitize_text_field( $identity['last'] ),
				)
			);
			if ( is_wp_error( $id ) ) {
				return 'signup_failed';
			}
			update_user_meta( $id, self::META_SUB . $provider, $identity['sub'] );
			update_user_meta( $id, '_t2xc_sl_signup', $provider );
			return (int) $id;
		}

		/**
		 * The user already linked to this provider subject, if any.
		 *
		 * @param string $provider Provider key.
		 * @param string $sub      Provider account id.
		 * @return WP_User|null
		 */
		private static function linked_user( $provider, $sub ) {
			$ids = get_users(
				array(
					'meta_key'   => self::META_SUB . $provider, // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_key -- one lookup per sign-in.
					'meta_value' => (string) $sub, // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_value
					'number'     => 1,
					'fields'     => 'ID',
				)
			);
			$user = $ids ? get_userdata( (int) $ids[0] ) : false;
			return $user ? $user : null;
		}

		/**
		 * Connect mode: the provider account is linked to the customer who started it while signed in.
		 *
		 * @param string $provider Provider key.
		 * @param array  $identity Identity.
		 * @param int    $user_id  User id.
		 */
		private static function link_current( $provider, $identity, $user_id ) {
			if ( get_current_user_id() !== $user_id || self::is_staff( get_userdata( $user_id ) ) ) {
				self::fail( 'expired' );
			}
			$other = self::linked_user( $provider, $identity['sub'] );
			if ( $other && (int) $other->ID !== $user_id ) {
				self::fail( 'linked_elsewhere' );
			}
			update_user_meta( $user_id, self::META_SUB . $provider, $identity['sub'] );
			wp_safe_redirect( add_query_arg( 't2xc_sl_ok', 'linked', self::account_url() ) );
			exit;
		}

		/**
		 * Disconnect a provider from the signed-in account (nonce from the account page).
		 *
		 * @param string $provider Provider key.
		 */
		private static function unlink( $provider ) {
			if ( ! is_user_logged_in() || ! isset( $_GET['_wpnonce'] ) || ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_GET['_wpnonce'] ) ), 't2xc_sl_unlink_' . $provider ) ) {
				self::fail( 'expired' );
			}
			delete_user_meta( get_current_user_id(), self::META_SUB . $provider );
			wp_safe_redirect( add_query_arg( 't2xc_sl_ok', 'unlinked', self::account_url() ) );
			exit;
		}

		/**
		 * Remove every social link from a user.
		 *
		 * @param WP_User|int $user User or id.
		 */
		public static function drop_links( $user ) {
			$id = is_object( $user ) ? (int) $user->ID : (int) $user;
			foreach ( array( 'google', 'facebook', 'amazon' ) as $p ) {
				delete_user_meta( $id, self::META_SUB . $p );
			}
		}

		/**
		 * wp_set_password callback.
		 *
		 * @param string $password Password (unused).
		 * @param int    $user_id  User id.
		 */
		public static function drop_links_by_id( $password, $user_id ) {
			self::drop_links( (int) $user_id );
		}

		/**
		 * profile_update callback: a changed password drops the links.
		 *
		 * @param int     $user_id User id.
		 * @param WP_User $old     User before the update.
		 */
		public static function on_profile_update( $user_id, $old ) {
			$now = get_userdata( $user_id );
			if ( $now && is_object( $old ) && isset( $old->user_pass ) && $old->user_pass !== $now->user_pass ) {
				self::drop_links( (int) $user_id );
			}
		}

		/** Account dashboard: connect or disconnect each configured provider. */
		public static function account_panel() {
			$enabled = self::enabled();
			$user    = wp_get_current_user();
			if ( ! $enabled || ! $user->ID || self::is_staff( $user ) ) {
				return;
			}
			echo '<section class="t2xc-sl-panel" aria-labelledby="t2xc-sl-panel-title"><h2 id="t2xc-sl-panel-title">' . esc_html__( 'Sign-in options', 'theme2exsel-core' ) . '</h2><p>'
				. esc_html__( 'Connect an account to sign in here without your password. Changing or resetting your password disconnects them.', 'theme2exsel-core' ) . '</p><ul>';
			foreach ( $enabled as $key => $p ) {
				$on = '' !== (string) get_user_meta( $user->ID, self::META_SUB . $key, true );
				echo '<li class="t2xc-sl-panel__' . esc_attr( $key ) . '">' . wp_kses( self::icon( $key ), self::svg_tags() ) . '<span>' . esc_html( $p['label'] ) . '</span>';
				if ( $on ) {
					echo '<b>' . esc_html__( 'Connected', 'theme2exsel-core' ) . '</b><a href="' . esc_url( wp_nonce_url( self::url( $key, 'unlink' ), 't2xc_sl_unlink_' . $key ) ) . '">'
						/* translators: %s: provider name such as Google */
						. esc_html( sprintf( __( 'Disconnect %s', 'theme2exsel-core' ), $p['label'] ) ) . '</a>';
				} else {
					echo '<a class="button" href="' . esc_url( wp_nonce_url( self::url( $key, 'start' ), 't2xc_sl_link_' . $key ) ) . '" rel="nofollow">'
						/* translators: %s: provider name such as Google */
						. esc_html( sprintf( __( 'Connect %s', 'theme2exsel-core' ), $p['label'] ) ) . '</a>';
				}
				echo '</li>';
			}
			echo '</ul></section>';
		}

		/**
		 * Back to the account page with a fixed error code (never provider text).
		 *
		 * @param string $code Error code.
		 */
		private static function fail( $code ) {
			wp_safe_redirect( add_query_arg( 't2xc_sl_error', rawurlencode( (string) $code ), self::account_url() ) );
			exit;
		}

		/** Success and error notices on the account page. */
		public static function error_notice() {
			// phpcs:disable WordPress.Security.NonceVerification.Recommended -- display only, fixed messages.
			$ok   = isset( $_GET['t2xc_sl_ok'] ) ? sanitize_key( wp_unslash( $_GET['t2xc_sl_ok'] ) ) : '';
			$code = isset( $_GET['t2xc_sl_error'] ) ? sanitize_key( wp_unslash( $_GET['t2xc_sl_error'] ) ) : '';
			// phpcs:enable
			if ( 'linked' === $ok || 'unlinked' === $ok ) {
				echo '<div class="woocommerce-message" role="status">' . esc_html( 'linked' === $ok ? __( 'Connected. You can now sign in with it.', 'theme2exsel-core' ) : __( 'Disconnected.', 'theme2exsel-core' ) ) . '</div>';
			}
			$map = array(
				'cancelled'        => __( 'Sign-in was cancelled. You can try again or use your e-mail and password.', 'theme2exsel-core' ),
				'expired'          => __( 'That sign-in link has expired. Please try again.', 'theme2exsel-core' ),
				'no_email'         => __( 'We need a verified e-mail address from your account to sign you in. Please use another option or your e-mail and password.', 'theme2exsel-core' ),
				'staff'            => __( 'Staff accounts sign in with their e-mail and password.', 'theme2exsel-core' ),
				'exists'           => __( 'An account already uses this e-mail address. Sign in with your e-mail and password, then connect this sign-in option from your account page.', 'theme2exsel-core' ),
				'linked_elsewhere' => __( 'That account is already connected to another customer account.', 'theme2exsel-core' ),
				'no_signup'        => __( 'New accounts cannot be opened right now. Please contact us.', 'theme2exsel-core' ),
				'signup_failed'    => __( 'We could not open your account. Please try again or register with your e-mail.', 'theme2exsel-core' ),
				'unavailable'      => __( 'That sign-in option is not available.', 'theme2exsel-core' ),
				'provider'         => __( 'We could not complete the sign-in. Please try again.', 'theme2exsel-core' ),
			);
			if ( isset( $map[ $code ] ) ) {
				echo '<div class="woocommerce-error t2xc-sl-error" role="alert">' . esc_html( $map[ $code ] ) . '</div>';
			}
		}

		/**
		 * Allowed SVG markup for wp_kses.
		 *
		 * @return array
		 */
		private static function svg_tags() {
			return array(
				'svg'  => array(
					'viewbox'     => true,
					'aria-hidden' => true,
					'focusable'   => true,
				),
				'path' => array(
					'fill' => true,
					'd'    => true,
				),
			);
		}

		/**
		 * Provider mark (fixed inline SVG).
		 *
		 * @param string $provider Provider key.
		 * @return string
		 */
		private static function icon( $provider ) {
			$icons = array(
				'google'   => '<svg viewBox="0 0 48 48" aria-hidden="true" focusable="false"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>',
				'facebook' => '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="currentColor" d="M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z"/></svg>',
				'amazon'   => '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="currentColor" d="M.045 18.02c.072-.116.187-.124.348-.022 3.636 2.11 7.594 3.166 11.87 3.166 2.852 0 5.668-.533 8.447-1.595l.315-.14c.138-.06.234-.1.293-.13.226-.088.39-.046.525.13.12.174.09.336-.12.48-.256.19-.6.41-1.006.654-1.244.743-2.64 1.316-4.185 1.726a17.617 17.617 0 01-10.951-.577 17.88 17.88 0 01-5.43-3.35c-.1-.074-.151-.15-.151-.22 0-.047.021-.09.051-.13zm6.565-6.218c0-1.005.247-1.863.743-2.577.495-.71 1.17-1.25 2.04-1.615.796-.335 1.756-.575 2.912-.72.39-.046 1.033-.103 1.92-.174v-.37c0-.93-.105-1.558-.3-1.875-.302-.43-.78-.65-1.44-.65h-.182c-.48.046-.896.196-1.246.46-.35.27-.575.63-.675 1.096-.06.3-.206.465-.435.51l-2.52-.315c-.248-.06-.372-.18-.372-.39 0-.046.007-.09.022-.15.247-1.29.855-2.25 1.82-2.88.976-.616 2.1-.975 3.39-1.05h.54c1.65 0 2.957.434 3.888 1.29.135.15.27.3.405.48.12.165.224.314.283.45.075.134.15.33.195.57.06.254.105.42.135.51.03.104.062.3.076.615.01.313.02.493.02.553v5.28c0 .376.06.72.165 1.036.105.313.21.54.315.674l.51.674c.09.136.136.256.136.36 0 .12-.06.226-.18.314-1.2 1.05-1.86 1.62-1.963 1.71-.165.135-.375.15-.63.045a6.062 6.062 0 01-.526-.496l-.31-.347a9.391 9.391 0 01-.317-.42l-.3-.435c-.81.886-1.603 1.44-2.4 1.665-.494.15-1.093.227-1.83.227-1.11 0-2.04-.343-2.76-1.034-.72-.69-1.08-1.665-1.08-2.94l-.05-.076zm3.753-.438c0 .566.14 1.02.425 1.364.285.34.675.512 1.155.512.045 0 .106-.007.195-.02.09-.016.134-.023.166-.023.614-.16 1.08-.553 1.424-1.178.165-.28.285-.58.36-.91.09-.32.12-.59.135-.8.015-.195.015-.54.015-1.005v-.54c-.84 0-1.484.06-1.92.18-1.275.36-1.92 1.17-1.92 2.43l-.035-.02zm9.162 7.027c.03-.06.075-.11.132-.17.362-.243.714-.41 1.05-.5a8.094 8.094 0 011.612-.24c.14-.012.28 0 .41.03.65.06 1.05.168 1.172.33.063.09.099.228.099.39v.15c0 .51-.149 1.11-.424 1.8-.278.69-.664 1.248-1.156 1.68-.073.06-.14.09-.197.09-.03 0-.06 0-.09-.012-.09-.044-.107-.12-.064-.24.54-1.26.806-2.143.806-2.64 0-.15-.03-.27-.087-.344-.145-.166-.55-.257-1.224-.257-.243 0-.533.016-.87.046-.363.045-.7.09-1 .135-.09 0-.148-.014-.18-.044-.03-.03-.036-.047-.02-.077 0-.017.006-.03.02-.063v-.06z"/></svg>',
			);
			return $icons[ $provider ] ?? '';
		}

		/**
		 * The provider buttons on the sign-in or sign-up form.
		 *
		 * @param string $mode signin | signup.
		 */
		private static function buttons( $mode ) {
			$enabled = self::enabled();
			if ( ! $enabled || is_user_logged_in() ) {
				return;
			}
			$back  = isset( $_GET['return'] ) ? wp_validate_redirect( esc_url_raw( wp_unslash( $_GET['return'] ) ), '' ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- same-site return target, validated.
			$group = 'signup' === $mode ? __( 'Sign up with another account', 'theme2exsel-core' ) : __( 'Sign in with another account', 'theme2exsel-core' );
			echo '<div class="t2xc-sl" role="group" aria-label="' . esc_attr( $group ) . '"><p class="t2xc-sl__or"><span>' . esc_html__( 'or', 'theme2exsel-core' ) . '</span></p>';
			foreach ( $enabled as $key => $p ) {
				$url = self::url( $key, 'start' );
				if ( '' !== $back ) {
					$url = add_query_arg( 'redirect_to', rawurlencode( $back ), $url );
				}
				/* translators: %s: provider name such as Google */
				$label = 'signup' === $mode ? sprintf( __( 'Sign up with %s', 'theme2exsel-core' ), $p['label'] ) : sprintf( __( 'Sign in with %s', 'theme2exsel-core' ), $p['label'] );
				echo '<a class="t2xc-sl__btn t2xc-sl__btn--' . esc_attr( $key ) . '" href="' . esc_url( $url ) . '" rel="nofollow">'
					. wp_kses( self::icon( $key ), self::svg_tags() )
					. '<span>' . esc_html( $label ) . '</span></a>';
			}
			echo '</div>';
		}

		/** Buttons under the sign-in form. */
		public static function buttons_login() {
			self::buttons( 'signin' );
		}

		/** Buttons under the sign-up form. */
		public static function buttons_register() {
			self::buttons( 'signup' );
		}

		/** Styles on the account page, only when a provider is configured. */
		public static function assets() {
			if ( ! function_exists( 'is_account_page' ) || ! is_account_page() || ! self::enabled() ) {
				return;
			}
			wp_enqueue_style( 't2xc-accounts', THEME2EXSEL_CORE_URL . 'assets/accounts.css', array(), THEME2EXSEL_CORE_VERSION );
		}

		/** On this module's settings tab: the redirect URIs to register with each provider. */
		public static function settings_help() {
			// phpcs:disable WordPress.Security.NonceVerification.Recommended -- read-only screen detection.
			$page = isset( $_GET['page'] ) ? sanitize_key( wp_unslash( $_GET['page'] ) ) : '';
			$tab  = isset( $_GET['tab'] ) ? sanitize_key( wp_unslash( $_GET['tab'] ) ) : '';
			// phpcs:enable
			if ( 'theme2exsel-core' !== $page || 'social_login' !== $tab || ! current_user_can( theme2exsel_core_cap() ) ) {
				return;
			}
			echo '<div class="notice notice-info"><p>' . esc_html__( 'Register these redirect URIs with each provider:', 'theme2exsel-core' ) . '</p><ul>';
			foreach ( self::providers() as $key => $p ) {
				echo '<li><strong>' . esc_html( $p['label'] ) . ':</strong> <code>' . esc_html( self::redirect_uri( $key ) ) . '</code></li>';
			}
			echo '</ul><p>' . esc_html__( 'A button appears on the account page only when both its client ID and secret are filled in. New accounts need "Allow customers to create an account on the My account page" in WooCommerce settings.', 'theme2exsel-core' ) . '</p></div>';
		}
	}

	Theme2exsel_Core_Social_Login::boot();
}
