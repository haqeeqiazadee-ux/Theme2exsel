<?php
/**
 * Plugin Name: Envision Connect — basket session merge
 * Description: Stops one request's out-of-date basket from overwriting a newer one. WooCommerce reads the basket when a
 * request starts and writes the whole session back when it ends, so a slow page that started before an add-to-basket
 * and finished after it wiped the added item from the basket, while the saved (persistent) basket still had it. This
 * handler re-reads the stored basket just before writing and merges item changes three ways.
 */

defined( 'ABSPATH' ) || exit;

// Priority 30: after the Store API (0) and WooPay (20) handlers, which are left untouched.
add_filter( 'woocommerce_session_handler', 'envision_cart_session_handler_class', 30 );

/** Swap in the merging handler only where WooCommerce would use its own default handler. */
function envision_cart_session_handler_class( $class ) {
	if ( 'WC_Session_Handler' !== $class || ! class_exists( 'WC_Session_Handler' ) ) {
		return $class;
	}
	envision_cart_session_declare();
	return 'Envision_Cart_Session_Handler';
}

/** A basket as item key => "product|variation|quantity", for comparing baskets. */
function envision_cart_session_signature( $cart ) {
	$sig = array();
	foreach ( (array) $cart as $key => $item ) {
		if ( is_array( $item ) && isset( $item['product_id'] ) ) {
			$sig[ (string) $key ] = (int) $item['product_id'] . '|' . (int) ( $item['variation_id'] ?? 0 ) . '|' . (float) ( $item['quantity'] ?? 0 );
		}
	}
	ksort( $sig );
	return $sig;
}

/**
 * Three-way merge. Start from the stored basket ($theirs) and re-apply only what this request changed compared with
 * the basket it loaded ($base): items it removed, and quantity changes.
 *
 * An add-to-basket request ($adds true), and any line this request created, applies its change as a delta, so two
 * requests that each add one of the same item end with both (stored 2 + this request's +1 = 3, not 2).
 *
 * Any other request sets a line's quantity: a basket update, or the Store API, which raises a line below its minimum
 * order on every read. Adding those as deltas counted one correction once per overlapping read: three reads that
 * each raised a line from 16 to its minimum of 17 stored 19. A set is applied as a value instead. If another request
 * changed the same line since this one loaded it, the larger quantity is kept, so a concurrent add is never undone (when both
 * requests lowered it, the lower of the two stands);
 * if another request removed the line, the removal stands.
 */
function envision_cart_session_merge( array $base, array $mine, array $theirs, $adds = true ) {
	$base_sig = envision_cart_session_signature( $base );
	$mine_sig = envision_cart_session_signature( $mine );
	$merged   = $theirs;
	foreach ( $mine_sig as $key => $sig ) {
		if ( isset( $base_sig[ $key ] ) && $base_sig[ $key ] === $sig ) {
			continue;
		}
		if ( ! $adds && isset( $base_sig[ $key ] ) ) {
			if ( ! isset( $theirs[ $key ]['quantity'] ) ) {
				continue;
			}
			$theirs_qty = (float) $theirs[ $key ]['quantity'];
			$mine_qty   = (float) ( $mine[ $key ]['quantity'] ?? 0 );
			$base_qty   = (float) ( $base[ $key ]['quantity'] ?? 0 );
			if ( $base_qty === $theirs_qty ) {
				$qty = $mine_qty;                       // nobody else touched the line: this request's value.
			} elseif ( $mine_qty < $base_qty && $theirs_qty < $base_qty ) {
				$qty = min( $theirs_qty, $mine_qty );   // two requests both LOWERED it (20 -> 19 and 20 -> 17): both asked for at most their value, so the lower stands.
			} else {
				$qty = max( $theirs_qty, $mine_qty );   // a concurrent add is never undone.
			}
			if ( $qty <= 0 ) {
				unset( $merged[ $key ] );
			} elseif ( $qty !== $theirs_qty ) {
				$merged[ $key ]             = $mine[ $key ];
				$merged[ $key ]['quantity'] = $qty;
			}
			continue;
		}
		$delta = (float) ( $mine[ $key ]['quantity'] ?? 0 ) - (float) ( $base[ $key ]['quantity'] ?? 0 );
		if ( isset( $theirs[ $key ]['quantity'] ) ) {
			$qty = (float) $theirs[ $key ]['quantity'] + $delta;
			if ( $qty > 0 ) {
				$merged[ $key ]             = $mine[ $key ];
				$merged[ $key ]['quantity'] = $qty;
			} else {
				unset( $merged[ $key ] );
			}
		} else {
			$merged[ $key ] = $mine[ $key ];
		}
	}
	foreach ( $base_sig as $key => $unused ) {
		if ( ! isset( $mine_sig[ $key ] ) ) {
			unset( $merged[ $key ] );
		}
	}
	return $merged;
}

/** Declared lazily: WooCommerce's classes are not loaded yet when must-use plugins run. */
function envision_cart_session_declare() {
	if ( class_exists( 'Envision_Cart_Session_Handler', false ) ) {
		return;
	}

	class Envision_Cart_Session_Handler extends WC_Session_Handler {
		/** Session keys that belong to the basket and move together. */
		const CART_KEYS = array( 'cart', 'cart_totals', 'applied_coupons', 'coupon_discount_totals', 'coupon_discount_tax_totals', 'removed_cart_contents' );

		/** Coupon keys: they live beside the cart items, so they are merged on their own. */
		const COUPON_KEYS = array( 'applied_coupons', 'coupon_discount_totals', 'coupon_discount_tax_totals' );

		/** Basket as this request loaded it (or last wrote it). */
		private $envision_base = array();

		/** Coupons as this request loaded them (raw stored values). */
		private $envision_base_coupons = array();

		/** True once this request has added to the basket; its quantity changes then merge as deltas. */
		private $envision_adds = false;

		public function init() {
			parent::init();
			$this->remember_base();
			// Classic add-to-basket (new and existing lines) and the Store API's add-item route.
			add_action( 'woocommerce_add_to_cart', array( $this, 'note_basket_add' ), 10, 0 );
			add_action( 'woocommerce_store_api_validate_add_to_cart', array( $this, 'note_basket_add' ), 10, 0 );
		}

		/** Marks this request as an add-to-basket request. */
		public function note_basket_add() {
			$this->envision_adds = true;
		}

		private function remember_base() {
			$this->envision_base         = self::cart_of( $this->_data );
			$this->envision_base_coupons = self::coupons_of( $this->_data );
		}

		private static function coupons_of( $data ) {
			$out = array();
			foreach ( self::COUPON_KEYS as $key ) {
				$out[ $key ] = is_array( $data ) && array_key_exists( $key, $data ) ? $data[ $key ] : null;
			}
			return $out;
		}

		public function save_data( $old_session_key = '' ) {
			// Guest-to-customer migration passes the old key; WooCommerce's own merge handles that path.
			if ( '' !== (string) $old_session_key || ! $this->_dirty || ! $this->has_session() ) {
				parent::save_data( $old_session_key );
				$this->remember_base();
				return;
			}
			global $wpdb;
			$lock   = 'envision_wcs_' . md5( (string) $this->get_customer_id() );
			$locked = 0;
			// Wait up to 2 x 5 s for the other writer. A held lock means a save is in progress, which takes milliseconds.
			for ( $try = 0; $try < 2 && 1 !== $locked; $try++ ) {
				$locked = (int) $wpdb->get_var( $wpdb->prepare( 'SELECT GET_LOCK(%s, 5)', $lock ) );
			}
			if ( 1 !== $locked ) {
				// No lock: never write blind. Compare-and-swap instead, so a newer stored session is never overwritten.
				$this->save_data_compare_and_swap();
				$this->remember_base();
				return;
			}
			try {
				$this->merge_stored_cart( $this->read_stored_raw() );
				parent::save_data();
			} finally {
				$wpdb->query( $wpdb->prepare( 'SELECT RELEASE_LOCK(%s)', $lock ) );
			}
			$this->remember_base();
		}

		/** The stored session row as written, bypassing the object cache; null when there is none. */
		private function read_stored_raw() {
			global $wpdb;
			return $wpdb->get_var( $wpdb->prepare( 'SELECT session_value FROM %i WHERE session_key = %s', $this->_table, (string) $this->get_customer_id() ) );
		}

		/**
		 * Lock-free save: merge against the row as read, then update only if the row is still exactly that value.
		 * If another request wrote in between, re-read and merge again. After five lost races this request's change
		 * is dropped and logged rather than written over a newer basket.
		 */
		private function save_data_compare_and_swap() {
			global $wpdb;
			$mine = $this->_data;
			for ( $try = 0; $try < 5; $try++ ) {
				$this->_data = $mine;
				$raw         = $this->read_stored_raw();
				if ( null === $raw ) {
					parent::save_data(); // No row to race against: WooCommerce's own insert.
					return;
				}
				$this->merge_stored_cart( $raw );
				$done = $wpdb->query(
					$wpdb->prepare(
						'UPDATE %i SET session_value = %s, session_expiry = %d WHERE session_key = %s AND session_value = %s',
						$this->_table,
						maybe_serialize( $this->_data ),
						$this->_session_expiration,
						(string) $this->get_customer_id(),
						$raw
					)
				);
				if ( false !== $done && ( $done > 0 || maybe_serialize( $this->_data ) === $raw ) ) {
					wp_cache_delete( WC_Cache_Helper::get_cache_prefix( WC_SESSION_CACHE_GROUP ) . $this->get_customer_id(), WC_SESSION_CACHE_GROUP );
					$this->_dirty = false;
					return;
				}
				usleep( 100000 );
			}
			$this->_data = $mine;
			if ( function_exists( 'wc_get_logger' ) ) {
				wc_get_logger()->error( 'Basket session not saved: lock unavailable and five compare-and-swap attempts lost.', array( 'source' => 'envision-cart-session' ) );
			}
		}

		/** Fold into this request's data any basket or coupon change another request stored since this one loaded. */
		private function merge_stored_cart( $raw ) {
			if ( null === $raw ) {
				return; // Nothing stored: write exactly as WooCommerce would.
			}
			$stored     = maybe_unserialize( $raw );
			$stored     = is_array( $stored ) ? $stored : array();
			$theirs     = self::cart_of( $stored );
			$theirs_sig = envision_cart_session_signature( $theirs );
			if ( envision_cart_session_signature( $this->envision_base ) === $theirs_sig && self::coupons_of( $stored ) === $this->envision_base_coupons ) {
				return; // No other request changed the basket or its coupons since this one loaded it.
			}
			$merged          = envision_cart_session_merge( $this->envision_base, self::cart_of( $this->_data ), $theirs, $this->envision_adds );
			$mine_coupons    = self::coupons_of( $this->_data );
			$coupons_changed = $mine_coupons !== $this->envision_base_coupons;
			if ( $coupons_changed ) {
				// This request applied or removed a coupon: keep its coupons, take the stored items, recalculate totals.
				$this->_data['cart']        = empty( $merged ) ? null : maybe_serialize( $merged );
				$this->_data['cart_totals'] = null;
			} elseif ( envision_cart_session_signature( $merged ) === $theirs_sig ) {
				// This request changed nothing in the basket: keep the newer stored basket and its totals as they are.
				foreach ( self::CART_KEYS as $key ) {
					if ( array_key_exists( $key, $stored ) ) {
						$this->_data[ $key ] = $stored[ $key ];
					} else {
						unset( $this->_data[ $key ] );
					}
				}
			} else {
				$this->_data['cart']        = empty( $merged ) ? null : maybe_serialize( $merged );
				$this->_data['cart_totals'] = null; // Forces WooCommerce to recalculate totals on the next load.
				// This request left coupons alone: keep whatever the newer stored session holds.
				foreach ( self::COUPON_KEYS as $key ) {
					if ( array_key_exists( $key, $stored ) ) {
						$this->_data[ $key ] = $stored[ $key ];
					} else {
						unset( $this->_data[ $key ] );
					}
				}
			}
			$this->sync_saved_cart( $merged );
		}

		/** Keep a signed-in customer's saved basket equal to the merged session basket. */
		private function sync_saved_cart( array $merged ) {
			$user_id = get_current_user_id();
			if ( ! $user_id || (string) $user_id !== (string) $this->get_customer_id() || ! apply_filters( 'woocommerce_persistent_cart_enabled', true ) ) {
				return;
			}
			$meta_key = '_woocommerce_persistent_cart_' . get_current_blog_id();
			if ( empty( $merged ) ) {
				delete_user_meta( $user_id, $meta_key );
			} else {
				update_user_meta( $user_id, $meta_key, array( 'cart' => $merged ) );
			}
		}

		private static function cart_of( $data ) {
			$cart = is_array( $data ) ? maybe_unserialize( $data['cart'] ?? null ) : null;
			return is_array( $cart ) ? $cart : array();
		}
	}
}
