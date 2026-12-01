<?php
/**
 * Checkout: safeguards (`checkout_guards`) and the buying model (`pricing`).
 *
 * checkout_guards: basket-session merge, unpriced-item guard, express-pay guard and minimum-order enforcement.
 * pricing: who sees prices (price on enquiry / prices after sign-in / prices for everyone), who may buy, the
 * destination and price-presentation contract the theme reads, and the checkout VAT-number field.
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

/* ================================================================================================
 * Shared helpers
 * ============================================================================================= */

if ( ! function_exists( 'theme2exsel_core_storefront_request' ) ) {
	/**
	 * True on a shopper-facing request. WP-CLI, cron and admin screens (but not AJAX) keep WooCommerce's own answers,
	 * so imports, scheduled tasks and staff order editing never meet the storefront rules. The order-pay page is
	 * excluded too: a customer paying an order staff created from a quote must not be blocked.
	 *
	 * @return bool
	 */
	function theme2exsel_core_storefront_request() {
		if ( ( defined( 'WP_CLI' ) && WP_CLI ) || wp_doing_cron() || ( is_admin() && ! wp_doing_ajax() ) ) {
			return false;
		}
		if ( theme2exsel_core_paying_real_order() ) {
			return false;
		}
		return true;
	}
}

if ( ! function_exists( 'theme2exsel_core_paying_real_order' ) ) {
	/**
	 * True only on WooCommerce's order-pay page for an existing order whose key matches and that still needs paying.
	 * A bare ?pay_for_order=1 on any other URL is not enough.
	 *
	 * @return bool
	 */
	function theme2exsel_core_paying_real_order() {
		// phpcs:disable WordPress.Security.NonceVerification.Recommended -- read-only check against the order key.
		if ( ! isset( $_GET['pay_for_order'], $_GET['key'] ) || ! function_exists( 'wc_get_order_id_by_order_key' ) ) {
			return false;
		}
		$key = sanitize_text_field( wp_unslash( $_GET['key'] ) );
		// phpcs:enable
		$order_id = (int) wc_get_order_id_by_order_key( $key );
		$order    = $order_id ? wc_get_order( $order_id ) : false;
		if ( ! $order || ! hash_equals( (string) $order->get_order_key(), $key ) || ! $order->needs_payment() ) {
			return false;
		}
		// The request itself must be the order-pay route for this very order, judged from the URL so it holds
		// before the 'wp' action too (classic add-to-cart and checkout run on wp_loaded). Basket and checkout
		// actions never ride along.
		// No AJAX (admin-ajax or wc-ajax), REST, admin or cron request is ever the order-pay page, and no basket,
		// checkout or other action may ride along.
		// phpcs:disable WordPress.Security.NonceVerification -- read-only routing check.
		if ( wp_doing_ajax() || is_admin() || wp_doing_cron() || ( defined( 'REST_REQUEST' ) && REST_REQUEST )
			|| isset( $_GET['wc-ajax'] ) || isset( $_GET['rest_route'] ) || isset( $_REQUEST['action'] )
			|| isset( $_REQUEST['add-to-cart'] ) || isset( $_POST['woocommerce-process-checkout-nonce'] ) ) {
			return false;
		}
		// A POST is only ever the order-pay form itself (woocommerce_pay + its own nonce). Any classic basket or
		// checkout trigger, or the _wpnonce checkout fallback, means another action is riding along (Codex r12 Z1).
		if ( isset( $_SERVER['REQUEST_METHOD'] ) && 'POST' === strtoupper( sanitize_key( wp_unslash( $_SERVER['REQUEST_METHOD'] ) ) ) ) {
			if ( ! isset( $_POST['woocommerce_pay'], $_POST['woocommerce-pay-nonce'] ) ) {
				return false;
			}
			foreach ( array( 'woocommerce_checkout_place_order', '_wpnonce', 'woocommerce-cart-nonce', 'update_cart', 'apply_coupon',
				'remove_coupon', 'proceed', 'woocommerce_checkout_update_totals', 'cart', 'quantity', 'product_id', 'variation_id' ) as $theme2exsel_core_field ) {
				if ( isset( $_POST[ $theme2exsel_core_field ] ) ) {
					return false;
				}
			}
		}
		$path = (string) wp_parse_url( isset( $_SERVER['REQUEST_URI'] ) ? esc_url_raw( wp_unslash( $_SERVER['REQUEST_URI'] ) ) : '', PHP_URL_PATH );
		if ( function_exists( 'rest_get_url_prefix' ) && false !== strpos( $path, '/' . rest_get_url_prefix() . '/' ) ) {
			return false;
		}
		$endpoint    = (string) get_option( 'woocommerce_checkout_order_pay_endpoint', 'order-pay' );
		$checkout_id = function_exists( 'wc_get_page_id' ) ? (int) wc_get_page_id( 'checkout' ) : 0;
		if ( '' === $endpoint || $checkout_id <= 0 ) {
			return false;
		}
		// Pretty permalinks: exactly <checkout page path>/<endpoint>/<order id>/.
		$checkout_path = (string) wp_parse_url( (string) get_permalink( $checkout_id ), PHP_URL_PATH );
		$on_route      = '' !== $checkout_path && (bool) preg_match(
			'#^' . preg_quote( untrailingslashit( $checkout_path ), '#' ) . '/' . preg_quote( $endpoint, '#' ) . '/' . $order_id . '/?$#',
			$path
		);
		// Plain permalinks: the checkout page by id with the endpoint query variable naming this order, on the
		// install's own front controller (the site may live in a subdirectory: /shop/ or /shop/index.php).
		if ( ! $on_route && isset( $_GET['page_id'], $_GET[ $endpoint ] ) ) {
			$home_path = trailingslashit( (string) wp_parse_url( home_url( '/' ), PHP_URL_PATH ) );
			$on_route  = (int) $_GET['page_id'] === $checkout_id && (int) $_GET[ $endpoint ] === $order_id
				&& ( $path === $home_path || $path === $home_path . 'index.php' );
		}
		// phpcs:enable
		if ( ! $on_route ) {
			return false;
		}
		return ! did_action( 'wp' ) || ! function_exists( 'is_wc_endpoint_url' ) || is_wc_endpoint_url( 'order-pay' );
	}
}

if ( ! function_exists( 'theme2exsel_core_min_order' ) ) {
	/**
	 * A product's minimum order: the theme's MOQ field (ff_moq) or the Min/Max Quantities rule, whichever is larger.
	 *
	 * @param int|WC_Product $product Product or id.
	 * @return int 0 when there is none.
	 */
	function theme2exsel_core_min_order( $product ) {
		if ( ! $product instanceof WC_Product ) {
			$product = function_exists( 'wc_get_product' ) ? wc_get_product( absint( $product ) ) : null;
		}
		if ( ! $product instanceof WC_Product ) {
			return 0;
		}
		$moq = absint( $product->get_meta( 'ff_moq', true ) );
		$mmq = 'yes' === (string) $product->get_meta( 'min_max_rules', true ) ? absint( $product->get_meta( 'minimum_allowed_quantity', true ) ) : 0;
		if ( function_exists( 'wcmmq_get_product_limits' ) && ! ( function_exists( 'wcmmq_is_product_excluded' ) && wcmmq_is_product_excluded( $product->get_id() ) ) ) {
			$limits = wcmmq_get_product_limits( $product->get_id() );
			$mmq    = max( $mmq, absint( is_array( $limits ) ? ( $limits['min_qty'] ?? 0 ) : 0 ) );
		}
		$min = max( $moq, $mmq );
		return $min > 1 ? $min : 0;
	}
}

if ( ! function_exists( 'theme2exsel_core_has_sellable_price' ) ) {
	/**
	 * A product is sellable only when WooCommerce holds a real, positive numeric price. Variable and grouped parents
	 * carry no price of their own: their children are judged one by one.
	 *
	 * @param WC_Product|null $product Product.
	 * @return bool
	 */
	function theme2exsel_core_has_sellable_price( $product ) {
		if ( ! $product instanceof WC_Product ) {
			return false;
		}
		if ( $product->is_type( array( 'variable', 'grouped' ) ) ) {
			return true;
		}
		$price = $product->get_price( 'edit' );
		return is_numeric( $price ) && (float) $price > 0;
	}
}

/* ================================================================================================
 * Checkout safeguards
 * ============================================================================================= */

if ( theme2exsel_core_enabled( 'checkout_guards' ) && ! function_exists( 'theme2exsel_core_cart_session_merge' ) ) {

	/* ---------------------------------------------------------------- basket-session merge --- */

	/*
	 * WooCommerce reads the basket when a request starts and writes the whole session back when it ends, so a slow
	 * page that started before an add-to-basket and finished after it wiped the added item. The merging handler
	 * re-reads the stored basket just before writing and merges item changes three ways.
	 */

	/**
	 * A basket as item key => "product|variation|quantity", for comparing baskets.
	 *
	 * @param array $cart Cart contents.
	 * @return array
	 */
	function theme2exsel_core_cart_session_signature( $cart ) {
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
	 * Three-way merge. Start from the stored basket ($theirs) and re-apply only what this request changed compared
	 * with the basket it loaded ($base): items it removed, and quantity changes.
	 *
	 * An add-to-basket request ($adds true), and any line this request created, applies its change as a delta, so two
	 * requests that each add one of the same item end with both (stored 2 + this request's +1 = 3, not 2).
	 *
	 * Any other request sets a line's quantity: a basket update, or the Store API, which raises a line below its
	 * minimum order on every read. Adding those as deltas counted one correction once per overlapping read (three
	 * reads that each raised a line from 16 to its minimum of 17 stored 19), so a set is applied as a value instead.
	 * If another request changed the same line since this one loaded it, the larger quantity is kept, so a concurrent
	 * add is never undone; if another request removed the line, the removal stands.
	 *
	 * @param array $base   Basket this request loaded.
	 * @param array $mine   Basket this request wants to write.
	 * @param array $theirs Basket stored now.
	 * @param bool  $adds   Whether this request added to the basket.
	 * @return array
	 */
	function theme2exsel_core_cart_session_merge( array $base, array $mine, array $theirs, $adds = true ) {
		$base_sig = theme2exsel_core_cart_session_signature( $base );
		$mine_sig = theme2exsel_core_cart_session_signature( $mine );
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
				$qty        = (float) ( $base[ $key ]['quantity'] ?? 0 ) === $theirs_qty ? $mine_qty : max( $theirs_qty, $mine_qty );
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

	/**
	 * Swap in the merging handler only where WooCommerce would use its own default handler. Priority 30: after the
	 * Store API (0) and WooPay (20) handlers, which are left untouched.
	 *
	 * @param string $class Handler class.
	 * @return string
	 */
	function theme2exsel_core_cart_session_handler_class( $class ) {
		if ( ! theme2exsel_core_get( 'checkout_guards', 'basket_merge', true ) || 'WC_Session_Handler' !== $class || ! class_exists( 'WC_Session_Handler' ) ) {
			return $class;
		}
		theme2exsel_core_cart_session_declare();
		return 'Theme2exsel_Core_Cart_Session_Handler';
	}
	add_filter( 'woocommerce_session_handler', 'theme2exsel_core_cart_session_handler_class', 30 );

	/** Declared lazily: WooCommerce's session class may not be loaded when this file runs. */
	function theme2exsel_core_cart_session_declare() {
		if ( class_exists( 'Theme2exsel_Core_Cart_Session_Handler', false ) ) {
			return;
		}

		/**
		 * WooCommerce session handler that merges concurrent basket writes instead of overwriting them.
		 */
		class Theme2exsel_Core_Cart_Session_Handler extends WC_Session_Handler { // phpcs:ignore Generic.Files.OneObjectStructurePerFile.MultipleFound,Generic.Classes.OpeningBraceSameLine.ContentAfterBrace

			/** Session keys that belong to the basket and move together. */
			const CART_KEYS = array( 'cart', 'cart_totals', 'applied_coupons', 'coupon_discount_totals', 'coupon_discount_tax_totals', 'removed_cart_contents' );

			/** Coupon keys: they live beside the cart items, so they are merged on their own. */
			const COUPON_KEYS = array( 'applied_coupons', 'coupon_discount_totals', 'coupon_discount_tax_totals' );

			/**
			 * Basket as this request loaded it (or last wrote it).
			 *
			 * @var array
			 */
			private $t2xc_base = array();

			/**
			 * Coupons as this request loaded them (raw stored values).
			 *
			 * @var array
			 */
			private $t2xc_base_coupons = array();

			/**
			 * True once this request has added to the basket; its quantity changes then merge as deltas.
			 *
			 * @var bool
			 */
			private $t2xc_adds = false;

			/** Start the session and remember the basket as loaded. */
			public function init() {
				parent::init();
				$this->remember_base();
				// Classic add-to-basket (new and existing lines) and the Store API's add-item route.
				add_action( 'woocommerce_add_to_cart', array( $this, 'note_basket_add' ), 10, 0 );
				add_action( 'woocommerce_store_api_validate_add_to_cart', array( $this, 'note_basket_add' ), 10, 0 );
			}

			/** Marks this request as an add-to-basket request. */
			public function note_basket_add() {
				$this->t2xc_adds = true;
			}

			/** Snapshot the basket and coupons. */
			private function remember_base() {
				$this->t2xc_base         = self::cart_of( $this->_data );
				$this->t2xc_base_coupons = self::coupons_of( $this->_data );
			}

			/**
			 * Coupon values of a session.
			 *
			 * @param mixed $data Session data.
			 * @return array
			 */
			private static function coupons_of( $data ) {
				$out = array();
				foreach ( self::COUPON_KEYS as $key ) {
					$out[ $key ] = is_array( $data ) && array_key_exists( $key, $data ) ? $data[ $key ] : null;
				}
				return $out;
			}

			/**
			 * Save with a lock where the database offers one, else with compare-and-swap.
			 *
			 * @param string $old_session_key Previous key (guest-to-customer migration).
			 */
			public function save_data( $old_session_key = '' ) {
				// Guest-to-customer migration passes the old key; WooCommerce's own merge handles that path.
				if ( '' !== (string) $old_session_key || ! $this->_dirty || ! $this->has_session() ) {
					parent::save_data( $old_session_key );
					$this->remember_base();
					return;
				}
				$lock = 't2xc_wcs_' . md5( (string) $this->get_customer_id() );
				// A real named lock only (MySQL/MariaDB answering exactly 1). SQLite's emulation answers a dummy
				// value that must never count as held (Codex r12 Z8): compare-and-swap instead.
				$locked = theme2exsel_core_db_lock( $lock, 5 ) || theme2exsel_core_db_lock( $lock, 5 );
				if ( ! $locked ) {
					// No lock: never write blind. Compare-and-swap instead, so a newer stored session is never overwritten.
					$this->save_data_compare_and_swap();
					$this->remember_base();
					return;
				}
				try {
					$this->merge_stored_cart( $this->read_stored_raw() );
					parent::save_data();
				} finally {
					theme2exsel_core_db_unlock( $lock );
				}
				$this->remember_base();
			}

			/**
			 * The stored session row as written, bypassing the object cache; null when there is none.
			 *
			 * @return string|null
			 */
			private function read_stored_raw() {
				global $wpdb;
				return $wpdb->get_var( $wpdb->prepare( 'SELECT session_value FROM %i WHERE session_key = %s', $this->_table, (string) $this->get_customer_id() ) );
			}

			/**
			 * Lock-free save: merge against the row as read, then update only if the row is still exactly that value.
			 * If another request wrote in between, re-read and merge again. After five lost races this request's
			 * change is dropped and logged rather than written over a newer basket.
			 */
			private function save_data_compare_and_swap() {
				global $wpdb;
				$mine = $this->_data;
				for ( $try = 0; $try < 5; $try++ ) {
					$this->_data = $mine;
					$raw         = $this->read_stored_raw();
					if ( null === $raw ) {
						// No row yet: an atomic INSERT on the unique session key. If another request inserted
						// first, the insert fails and the loop merges against that row instead (Codex r12 Z8).
						$suppress = $wpdb->suppress_errors( true );
						$inserted = $wpdb->query(
							$wpdb->prepare(
								'INSERT INTO %i (session_key, session_value, session_expiry) VALUES (%s, %s, %d)',
								$this->_table,
								(string) $this->get_customer_id(),
								maybe_serialize( $this->_data ),
								$this->_session_expiration
							)
						);
						$wpdb->suppress_errors( $suppress );
						if ( false !== $inserted && $inserted > 0 ) {
							wp_cache_delete( WC_Cache_Helper::get_cache_prefix( WC_SESSION_CACHE_GROUP ) . $this->get_customer_id(), WC_SESSION_CACHE_GROUP );
							$this->_dirty = false;
							return;
						}
						continue;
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
					wc_get_logger()->error( 'Basket session not saved: lock unavailable and five compare-and-swap attempts lost.', array( 'source' => 'theme2exsel-core' ) );
				}
			}

			/**
			 * Fold into this request's data any basket or coupon change another request stored since this one loaded.
			 *
			 * @param string|null $raw Stored session value.
			 */
			private function merge_stored_cart( $raw ) {
				if ( null === $raw ) {
					return; // Nothing stored: write exactly as WooCommerce would.
				}
				$stored     = maybe_unserialize( $raw );
				$stored     = is_array( $stored ) ? $stored : array();
				$theirs     = self::cart_of( $stored );
				$theirs_sig = theme2exsel_core_cart_session_signature( $theirs );
				if ( theme2exsel_core_cart_session_signature( $this->t2xc_base ) === $theirs_sig && self::coupons_of( $stored ) === $this->t2xc_base_coupons ) {
					return; // No other request changed the basket or its coupons since this one loaded it.
				}
				$merged          = theme2exsel_core_cart_session_merge( $this->t2xc_base, self::cart_of( $this->_data ), $theirs, $this->t2xc_adds );
				$coupons_changed = self::coupons_of( $this->_data ) !== $this->t2xc_base_coupons;
				if ( $coupons_changed ) {
					// This request applied or removed a coupon: keep its coupons, take the merged items, recalculate totals.
					$this->_data['cart']        = empty( $merged ) ? null : maybe_serialize( $merged );
					$this->_data['cart_totals'] = null;
				} elseif ( theme2exsel_core_cart_session_signature( $merged ) === $theirs_sig ) {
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

			/**
			 * Keep a signed-in customer's saved (persistent) basket equal to the merged session basket.
			 *
			 * @param array $merged Merged basket.
			 */
			private function sync_saved_cart( array $merged ) {
				$user_id = get_current_user_id();
				if ( ! $user_id || (string) $user_id !== (string) $this->get_customer_id() || ! apply_filters( 'woocommerce_persistent_cart_enabled', true ) ) { // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- WooCommerce's own filter.
					return;
				}
				$meta_key = '_woocommerce_persistent_cart_' . get_current_blog_id();
				if ( empty( $merged ) ) {
					delete_user_meta( $user_id, $meta_key );
				} else {
					update_user_meta( $user_id, $meta_key, array( 'cart' => $merged ) );
				}
			}

			/**
			 * The cart array of a session.
			 *
			 * @param mixed $data Session data.
			 * @return array
			 */
			private static function cart_of( $data ) {
				$cart = is_array( $data ) ? maybe_unserialize( $data['cart'] ?? null ) : null;
				return is_array( $cart ) ? $cart : array();
			}
		}
	}

	/* ---------------------------------------------------------------- unpriced-item guard --- */

	if ( theme2exsel_core_get( 'checkout_guards', 'unpriced_guard', true ) ) {
		/**
		 * Products without a positive price cannot be bought (a quote stays available on all of them).
		 *
		 * @param bool       $purchasable Purchasable.
		 * @param WC_Product $product     Product.
		 * @return bool
		 */
		function theme2exsel_core_require_price( $purchasable, $product ) {
			if ( ! theme2exsel_core_storefront_request() ) {
				return $purchasable;
			}
			return (bool) $purchasable && theme2exsel_core_has_sellable_price( $product );
		}
		add_filter( 'woocommerce_is_purchasable', 'theme2exsel_core_require_price', 30, 2 );
		add_filter( 'woocommerce_variation_is_purchasable', 'theme2exsel_core_require_price', 30, 2 );

		/**
		 * Repair baskets saved before a price was removed, so totals and quantity plugins never see bad prices.
		 *
		 * @param WC_Cart|null $cart Cart.
		 */
		function theme2exsel_core_remove_unpriced( $cart = null ) {
			if ( ! $cart instanceof WC_Cart && function_exists( 'WC' ) && WC() ) {
				$cart = WC()->cart;
			}
			if ( ! $cart instanceof WC_Cart ) {
				return;
			}
			foreach ( $cart->get_cart() as $key => $item ) {
				if ( ! theme2exsel_core_has_sellable_price( $item['data'] ?? null ) ) {
					$cart->remove_cart_item( $key );
				}
			}
		}
		add_action( 'woocommerce_cart_loaded_from_session', 'theme2exsel_core_remove_unpriced', 20 );
		add_action( 'woocommerce_check_cart_items', 'theme2exsel_core_remove_unpriced', 0 );
	}

	/* ---------------------------------------------------------------- express-pay guard --- */

	if ( theme2exsel_core_get( 'checkout_guards', 'express_guard', true ) ) {
		/**
		 * The product shown on the current single-product page, or null on any other page.
		 *
		 * @param WP_Post|null $post Post.
		 * @return WC_Product|null
		 */
		function theme2exsel_core_guard_page_product( $post = null ) {
			if ( ! function_exists( 'is_product' ) || ! is_product() ) {
				return null;
			}
			$product = wc_get_product( $post instanceof WP_Post ? $post->ID : get_queried_object_id() );
			return $product instanceof WC_Product ? $product : null;
		}

		/**
		 * Stripe's switch for express checkout (Apple Pay, Google Pay, Link) on product pages. With no price it
		 * started at an amount of 0, which Stripe rejects with a script error; with a minimum order or a quote it
		 * would skip those rules. When this returns true Stripe neither prints the button nor loads its script.
		 *
		 * @param bool         $hide Hide.
		 * @param WP_Post|null $post Post.
		 * @return bool
		 */
		function theme2exsel_core_hide_express_checkout( $hide, $post = null ) {
			if ( $hide ) {
				return $hide;
			}
			$product = theme2exsel_core_guard_page_product( $post );
			if ( ! $product ) {
				return $hide;
			}
			$price = $product->get_price();
			return ! $product->is_purchasable() || ! is_numeric( $price ) || (float) $price <= 0 || theme2exsel_core_min_order( $product ) > 1;
		}
		add_filter( 'wc_stripe_hide_payment_request_on_product_page', 'theme2exsel_core_hide_express_checkout', 20, 2 );
	}

	/* ---------------------------------------------------------------- minimum order --- */

	/**
	 * The quantity box starts at the product's minimum order, so a buyer sees it before adding to the basket.
	 * Last priority: quantity plugins and other late filters reset the box to 1.
	 *
	 * @param array      $args    Input args.
	 * @param WC_Product $product Product.
	 * @return array
	 */
	function theme2exsel_core_min_order_input( $args, $product ) {
		$min = theme2exsel_core_min_order( $product );
		if ( $min > 1 && is_array( $args ) ) {
			$args['min_value'] = max( $min, (int) ( $args['min_value'] ?? 0 ) );
			if ( (int) ( $args['input_value'] ?? 0 ) < $min ) {
				$args['input_value'] = $min;
			}
		}
		return $args;
	}
	add_filter( 'woocommerce_quantity_input_args', 'theme2exsel_core_min_order_input', PHP_INT_MAX, 2 );

	/** The minimum order above the add-to-basket quantity. */
	function theme2exsel_core_min_order_note() {
		global $product;
		$min = theme2exsel_core_min_order( $product instanceof WC_Product ? $product : null );
		if ( $min > 1 ) {
			/* translators: %s: minimum order quantity */
			echo '<p class="bb__note t2xc-moq-note">' . esc_html( sprintf( __( 'Minimum order: %s', 'theme2exsel-core' ), number_format_i18n( $min ) ) ) . '</p>';
		}
	}
	add_action( 'woocommerce_before_add_to_cart_quantity', 'theme2exsel_core_min_order_note' );

	/**
	 * The minimum counts every line of the product, as the Min/Max plugins' basket checks do.
	 *
	 * @param int    $product_id Product id.
	 * @param float  $quantity   Quantity of the line being changed or added.
	 * @param string $skip_key   Cart key not to count (the line being updated).
	 * @return float
	 */
	function theme2exsel_core_min_order_total( $product_id, $quantity, $skip_key = '' ) {
		$total = (float) $quantity;
		if ( function_exists( 'WC' ) && WC() && WC()->cart ) {
			foreach ( WC()->cart->get_cart() as $key => $item ) {
				if ( $key !== $skip_key && (int) ( $item['product_id'] ?? 0 ) === (int) $product_id ) {
					$total += (float) $item['quantity'];
				}
			}
		}
		return $total;
	}

	/**
	 * The minimum-order error, once.
	 *
	 * @param int $product_id Product id.
	 * @param int $minimum    Minimum.
	 */
	function theme2exsel_core_min_order_notice( $product_id, $minimum ) {
		$product = wc_get_product( $product_id );
		$name    = $product ? $product->get_name() : get_the_title( $product_id );
		/* translators: 1: product name, 2: minimum order quantity */
		$message = sprintf( __( 'The minimum order for %1$s is %2$s.', 'theme2exsel-core' ), esc_html( wp_strip_all_tags( $name ) ), number_format_i18n( $minimum ) );
		if ( ! wc_has_notice( $message, 'error' ) ) {
			wc_add_notice( $message, 'error' );
		}
	}

	/**
	 * A basket update below the minimum is refused with the minimum-order message, instead of being saved below
	 * the minimum and raised again by the next basket read. 0 still removes the line.
	 *
	 * @param bool   $passed        Passed.
	 * @param string $cart_item_key Cart key.
	 * @param array  $values        Cart item.
	 * @param float  $quantity      New quantity.
	 * @return bool
	 */
	function theme2exsel_core_update_below_min( $passed, $cart_item_key, $values, $quantity ) {
		if ( ! $passed || (float) $quantity <= 0 || ! is_array( $values ) ) {
			return $passed;
		}
		$product_id = (int) ( $values['product_id'] ?? 0 );
		$minimum    = $product_id ? theme2exsel_core_min_order( $product_id ) : 0;
		if ( $minimum < 2 || theme2exsel_core_min_order_total( $product_id, $quantity, $cart_item_key ) >= $minimum ) {
			return $passed;
		}
		theme2exsel_core_min_order_notice( $product_id, $minimum );
		return false;
	}
	add_filter( 'woocommerce_update_cart_validation', 'theme2exsel_core_update_below_min', 20, 4 );

	/**
	 * An add below the minimum (counting what is already in the basket) is refused.
	 *
	 * @param bool  $passed     Passed.
	 * @param int   $product_id Product id.
	 * @param float $quantity   Quantity.
	 * @return bool
	 */
	function theme2exsel_core_add_below_min( $passed, $product_id, $quantity ) {
		if ( ! $passed ) {
			return $passed;
		}
		$minimum = theme2exsel_core_min_order( (int) $product_id );
		if ( $minimum < 2 || theme2exsel_core_min_order_total( (int) $product_id, $quantity ) >= $minimum ) {
			return $passed;
		}
		theme2exsel_core_min_order_notice( (int) $product_id, $minimum );
		return false;
	}
	add_filter( 'woocommerce_add_to_cart_validation', 'theme2exsel_core_add_below_min', 20, 3 );

	/**
	 * Final check of the whole basket (Codex r12 Z7): every product's lines together (a variable product's
	 * variations count towards the parent's minimum) must meet its minimum, whatever happened before - a line
	 * removed, a quantity set to 0, a Store API update. Returns [ product_id => [ total, minimum ] ] below minimum.
	 *
	 * @return array
	 */
	function theme2exsel_core_min_order_shortfalls() {
		$totals = array();
		if ( function_exists( 'WC' ) && WC() && WC()->cart ) {
			foreach ( WC()->cart->get_cart() as $item ) {
				$pid = (int) ( $item['product_id'] ?? 0 );
				if ( $pid ) {
					$totals[ $pid ] = ( $totals[ $pid ] ?? 0 ) + (float) ( $item['quantity'] ?? 0 );
				}
			}
		}
		$short = array();
		foreach ( $totals as $pid => $qty ) {
			$minimum = theme2exsel_core_min_order( $pid );
			if ( $minimum > 1 && $qty > 0 && $qty < $minimum ) {
				$short[ $pid ] = array( $qty, $minimum );
			}
		}
		return $short;
	}

	/** Classic basket and checkout: a shortfall is an error, which blocks checkout. */
	function theme2exsel_core_min_order_check_cart() {
		foreach ( theme2exsel_core_min_order_shortfalls() as $pid => $row ) {
			theme2exsel_core_min_order_notice( $pid, (int) $row[1] );
		}
	}
	add_action( 'woocommerce_check_cart_items', 'theme2exsel_core_min_order_check_cart', 20 );
	add_action( 'woocommerce_after_checkout_validation', 'theme2exsel_core_min_order_check_cart', 20 );

	/**
	 * Store API basket and checkout: the same shortfall is a cart error.
	 *
	 * @param WP_Error $errors Errors.
	 */
	function theme2exsel_core_min_order_store_api( $errors ) {
		if ( ! $errors instanceof WP_Error ) {
			return;
		}
		foreach ( theme2exsel_core_min_order_shortfalls() as $pid => $row ) {
			$product = wc_get_product( $pid );
			$errors->add(
				't2xc_below_minimum_order',
				/* translators: 1: product name, 2: minimum order quantity */
				sprintf( __( 'The minimum order for %1$s is %2$s.', 'theme2exsel-core' ), $product ? wp_strip_all_tags( $product->get_name() ) : '#' . $pid, number_format_i18n( (int) $row[1] ) )
			);
		}
	}
	add_action( 'woocommerce_store_api_cart_errors', 'theme2exsel_core_min_order_store_api', 20 );
}

/* ================================================================================================
 * Buying model
 * ============================================================================================= */

if ( theme2exsel_core_enabled( 'pricing' ) && ! function_exists( 'theme2exsel_core_pricing_model' ) ) {

	/**
	 * The buying model: enquiry | login | public.
	 *
	 * @return string
	 */
	function theme2exsel_core_pricing_model() {
		$model = (string) theme2exsel_core_get( 'pricing', 'model', 'enquiry' );
		return in_array( $model, array( 'enquiry', 'login', 'public' ), true ) ? $model : 'enquiry';
	}

	/**
	 * Whether the current visitor sees prices under the buying model.
	 *
	 * @return bool
	 */
	function theme2exsel_core_pricing_visible() {
		$model = theme2exsel_core_pricing_model();
		return 'public' === $model || ( 'login' === $model && is_user_logged_in() );
	}

	/*
	 * FAIL-CLOSED DATA LAYER (design change after Codex round 6). Rather than chasing every place WooCommerce or
	 * a block, widget, feed, pixel or API prints a price, the price itself is withheld at the source: while the
	 * buying model hides prices from this viewer, WooCommerce's product and variation price getters return no
	 * price and nothing is "on sale". Every consumer that reads prices through WooCommerce inherits "no price".
	 * Only an explicit allowlist sees real prices: admin screens, staff (edit_products / manage_woocommerce, which
	 * also covers their admin-ajax and authenticated REST calls), cron and WP-CLI, and the verified order-pay
	 * request for an authorised order. Data stores read in 'edit' context, which these filters never touch, so
	 * saving and syncing products is unaffected. The output-level guards below stay as defence in depth.
	 */

	/**
	 * Whether this request may read real prices even though the buying model hides them from shoppers.
	 *
	 * @return bool
	 */
	function theme2exsel_core_pricing_allowlisted() {
		// Not memoised: the current user can change within a request (sign-in), and every test here is cheap
		// (the order-pay check only queries when pay_for_order and key are both present).
		$ok = ( is_admin() && ! wp_doing_ajax() )
			|| wp_doing_cron()
			|| ( defined( 'WP_CLI' ) && WP_CLI )
			|| ( did_action( 'set_current_user' ) && ( current_user_can( 'edit_products' ) || current_user_can( 'manage_woocommerce' ) ) )
			|| theme2exsel_core_paying_real_order();
		return (bool) apply_filters( 'theme2exsel_core_pricing_allowlisted', $ok );
	}

	/**
	 * True when prices must be withheld from this request at the data layer.
	 *
	 * @return bool
	 */
	function theme2exsel_core_pricing_withheld() {
		return ! theme2exsel_core_pricing_visible() && ! theme2exsel_core_pricing_allowlisted();
	}

	/**
	 * Price getters: no price while withheld.
	 *
	 * @param mixed $value Price.
	 * @return mixed
	 */
	function theme2exsel_core_pricing_withhold_value( $value ) {
		return theme2exsel_core_pricing_withheld() ? '' : $value;
	}
	foreach ( array(
		'woocommerce_product_get_price',
		'woocommerce_product_get_regular_price',
		'woocommerce_product_get_sale_price',
		'woocommerce_product_variation_get_price',
		'woocommerce_product_variation_get_regular_price',
		'woocommerce_product_variation_get_sale_price',
		'woocommerce_variation_prices_price',
		'woocommerce_variation_prices_regular_price',
		'woocommerce_variation_prices_sale_price',
	) as $theme2exsel_core_hook ) {
		add_filter( $theme2exsel_core_hook, 'theme2exsel_core_pricing_withhold_value', PHP_INT_MAX );
	}
	unset( $theme2exsel_core_hook );

	/**
	 * Variable products' cached price ranges: empty while withheld.
	 *
	 * @param array $prices Prices array (price, regular_price, sale_price => variation id => price).
	 * @return array
	 */
	function theme2exsel_core_pricing_withhold_variation_prices( $prices ) {
		if ( ! theme2exsel_core_pricing_withheld() || ! is_array( $prices ) ) {
			return $prices;
		}
		foreach ( array( 'price', 'regular_price', 'sale_price' ) as $key ) {
			if ( isset( $prices[ $key ] ) && is_array( $prices[ $key ] ) ) {
				$prices[ $key ] = array_fill_keys( array_keys( $prices[ $key ] ), '' );
			}
		}
		return $prices;
	}
	add_filter( 'woocommerce_variation_prices', 'theme2exsel_core_pricing_withhold_variation_prices', PHP_INT_MAX );

	/**
	 * The variation price cache is keyed by the withheld state, so a withheld request never writes an empty range
	 * that a priced request then reads (or the other way round).
	 *
	 * @param array $hash Hash parts.
	 * @return array
	 */
	function theme2exsel_core_pricing_variation_hash( $hash ) {
		$hash   = (array) $hash;
		$hash[] = theme2exsel_core_pricing_withheld() ? 't2xc-withheld' : 't2xc-priced';
		return $hash;
	}
	add_filter( 'woocommerce_get_variation_prices_hash', 'theme2exsel_core_pricing_variation_hash', PHP_INT_MAX );

	/**
	 * Nothing is on sale while prices are withheld (sale flashes and badges cannot imply a discount).
	 *
	 * @param bool $on_sale On sale.
	 * @return bool
	 */
	function theme2exsel_core_pricing_withhold_sale( $on_sale ) {
		return theme2exsel_core_pricing_withheld() ? false : $on_sale;
	}
	add_filter( 'woocommerce_product_is_on_sale', 'theme2exsel_core_pricing_withhold_sale', PHP_INT_MAX );

	/**
	 * Whether guests may buy priced items (prices for everyone + the guest checkout switch).
	 *
	 * @return bool
	 */
	function theme2exsel_core_pricing_guests_buy() {
		return 'public' === theme2exsel_core_pricing_model() && (bool) theme2exsel_core_get( 'pricing', 'guest_checkout', false );
	}

	/**
	 * Whether the current visitor may buy at all.
	 *
	 * @return bool
	 */
	function theme2exsel_core_pricing_can_buy() {
		if ( ! theme2exsel_core_pricing_visible() ) {
			return false;
		}
		return is_user_logged_in() || theme2exsel_core_pricing_guests_buy();
	}

	/*
	 * The theme's master switch ("Show prices"). With this module on, the buying model decides; the theme still
	 * shows prices only while WooCommerce calculates tax and a destination presentation exists.
	 */
	add_filter(
		'theme2exsel_show_prices',
		static function () {
			return theme2exsel_core_pricing_visible();
		},
		10,
		1
	);

	/**
	 * Products are purchasable only for visitors the buying model lets buy.
	 *
	 * @param bool       $purchasable Purchasable.
	 * @param WC_Product $product     Product.
	 * @return bool
	 */
	function theme2exsel_core_pricing_purchasable( $purchasable, $product = null ) {
		if ( ! theme2exsel_core_storefront_request() ) {
			return $purchasable;
		}
		return (bool) $purchasable && theme2exsel_core_pricing_can_buy();
	}
	add_filter( 'woocommerce_is_purchasable', 'theme2exsel_core_pricing_purchasable', 20, 2 );
	add_filter( 'woocommerce_variation_is_purchasable', 'theme2exsel_core_pricing_purchasable', 20, 2 );

	/**
	 * Guests the model does not let buy cannot change a basket or check out through the Store API either.
	 * Reading (an empty basket for the mini-cart) stays open.
	 *
	 * @param mixed           $result  Result.
	 * @param WP_REST_Server  $server  Server.
	 * @param WP_REST_Request $request Request.
	 * @return mixed
	 */
	function theme2exsel_core_pricing_store_api( $result, $server, $request ) {
		if ( ! $request instanceof WP_REST_Request || in_array( $request->get_method(), array( 'GET', 'HEAD', 'OPTIONS' ), true )
			|| ! preg_match( '#^/wc/store/(?:(?:v[0-9]+|__experimental)/)?(?:cart|checkout|batch)(?:/|$)#i', $request->get_route() ) ) {
			return $result;
		}
		if ( theme2exsel_core_pricing_can_buy() || is_wp_error( $result ) ) {
			return $result;
		}
		nocache_headers();
		return new WP_Error(
			't2xc_buying_not_allowed',
			( is_user_logged_in() || 'enquiry' === theme2exsel_core_pricing_model() )
				? __( 'Online buying is not available. Ask for a quote instead.', 'theme2exsel-core' )
				: __( 'Sign in to your account to buy.', 'theme2exsel-core' ),
			array( 'status' => is_user_logged_in() ? 403 : 401 )
		);
	}
	add_filter( 'rest_pre_dispatch', 'theme2exsel_core_pricing_store_api', 99, 3 );

	/**
	 * When the buying model hides prices from this visitor, the public Store API product endpoints must not
	 * publish them either: price fields are removed from every product (and variation) in the response.
	 *
	 * @param WP_HTTP_Response|WP_Error $response Response.
	 * @param array                     $handler  Handler.
	 * @param WP_REST_Request           $request  Request.
	 * @return mixed
	 */
	function theme2exsel_core_pricing_store_api_prices( $response, $handler, $request ) {
		if ( ! $response instanceof WP_REST_Response || ! $request instanceof WP_REST_Request
			|| ! preg_match( '#^/wc/store/(?:(?:v[0-9]+|__experimental)/)?products(?:/|$)#i', $request->get_route() )
			|| theme2exsel_core_pricing_visible() ) {
			return $response;
		}
		$fields = array( 'prices', 'price_html', 'on_sale', 'price_range' );
		$strip  = static function ( $item ) use ( $fields ) {
			if ( is_object( $item ) ) {
				$item = json_decode( (string) wp_json_encode( $item ), true );
			}
			if ( is_array( $item ) ) {
				foreach ( $fields as $field ) {
					unset( $item[ $field ] );
				}
			}
			return $item;
		};
		$data = $response->get_data();
		if ( is_object( $data ) ) {
			$data = json_decode( (string) wp_json_encode( $data ), true );
		}
		if ( is_array( $data ) && ( array_key_exists( 'id', $data ) || array_key_exists( 'price_range', $data ) || array_key_exists( 'attribute_counts', $data ) ) ) {
			$data = $strip( $data ); // One product, or collection-data (price_range).
		} elseif ( is_array( $data ) ) {
			$data = array_map( $strip, $data );
		}
		$response->set_data( $data );
		$response->header( 'Cache-Control', 'private, no-store' );
		return $response;
	}
	add_filter( 'rest_request_after_callbacks', 'theme2exsel_core_pricing_store_api_prices', 99, 3 );

	/**
	 * While prices are hidden, price-based filtering and sorting on the Store API product endpoints is switched
	 * off too, so prices cannot be inferred by bisecting min_price / max_price or ordering by price.
	 *
	 * @param mixed           $response Response so far.
	 * @param array           $handler  Handler.
	 * @param WP_REST_Request $request  Request.
	 * @return mixed
	 */
	function theme2exsel_core_pricing_store_api_filters( $response, $handler, $request ) {
		if ( ! $request instanceof WP_REST_Request || theme2exsel_core_pricing_visible()
			|| ! preg_match( '#^/wc/store/(?:(?:v[0-9]+|__experimental)/)?products(?:/|$)#i', $request->get_route() ) ) {
			return $response;
		}
		foreach ( array( 'min_price', 'max_price', 'calculate_price_range' ) as $param ) {
			if ( null !== $request->get_param( $param ) ) {
				$request->set_param( $param, null );
			}
		}
		if ( in_array( strtolower( (string) $request->get_param( 'orderby' ) ), array( 'price', 'price-desc' ), true ) ) {
			$request->set_param( 'orderby', 'date' );
		}
		return $response;
	}
	add_filter( 'rest_request_before_callbacks', 'theme2exsel_core_pricing_store_api_filters', 1, 3 );

	/**
	 * Variation data (the variation form, and the wc-ajax / admin-ajax get_variation lookups) carries its own
	 * numeric prices and price HTML: removed whenever the buying model hides prices from this visitor.
	 *
	 * @param array $data Variation data.
	 * @return array
	 */
	function theme2exsel_core_pricing_variation_data( $data ) {
		if ( ! is_array( $data ) || theme2exsel_core_pricing_visible() ) {
			return $data;
		}
		foreach ( array( 'display_price', 'display_regular_price', 'price_html' ) as $field ) {
			unset( $data[ $field ] );
		}
		return $data;
	}
	add_filter( 'woocommerce_available_variation', 'theme2exsel_core_pricing_variation_data', 99 );

	/*
	 * Theme-independent hiding (Codex T1). Whatever theme is active, WooCommerce's own price HTML (product pages,
	 * archives, widgets, blocks that use it) and the Product structured-data offers carry no price while the
	 * buying model hides prices. theme2exsel renders its own price component, so these filters never change it.
	 */

	/**
	 * The text shown where WooCommerce would print a hidden price.
	 *
	 * @return string HTML.
	 */
	function theme2exsel_core_pricing_hidden_label() {
		$text = ( 'login' === theme2exsel_core_pricing_model() && ! is_user_logged_in() )
			? __( 'Sign in to see prices', 'theme2exsel-core' )
			: __( 'Price on enquiry', 'theme2exsel-core' );
		return '<span class="t2xc-price-hidden">' . esc_html( (string) apply_filters( 'theme2exsel_core_hidden_price_text', $text ) ) . '</span>';
	}

	/**
	 * WooCommerce price HTML while prices are hidden.
	 *
	 * @param string $html Price HTML.
	 * @return string
	 */
	function theme2exsel_core_pricing_price_html( $html ) {
		if ( theme2exsel_core_pricing_visible() || ( is_admin() && ! wp_doing_ajax() ) ) {
			return $html;
		}
		return theme2exsel_core_pricing_hidden_label();
	}
	add_filter( 'woocommerce_get_price_html', 'theme2exsel_core_pricing_price_html', 999 );
	add_filter( 'woocommerce_get_variation_price_html', 'theme2exsel_core_pricing_price_html', 999 );

	/**
	 * Product structured data while prices are hidden: no offers (and so no price, priceSpecification or
	 * aggregate offer range) reach the page.
	 *
	 * @param array $markup Product markup.
	 * @return array
	 */
	function theme2exsel_core_pricing_structured_data( $markup ) {
		if ( ! is_array( $markup ) || theme2exsel_core_pricing_visible() ) {
			return $markup;
		}
		unset( $markup['offers'] );
		return $markup;
	}
	add_filter( 'woocommerce_structured_data_product', 'theme2exsel_core_pricing_structured_data', 999 );

	/**
	 * Same for the single-offer hook, in case another plugin assembles offers on its own.
	 *
	 * @param array $offer Offer markup.
	 * @return array
	 */
	function theme2exsel_core_pricing_structured_offer( $offer ) {
		return theme2exsel_core_pricing_visible() ? $offer : array();
	}
	add_filter( 'woocommerce_structured_data_product_offer', 'theme2exsel_core_pricing_structured_offer', 999 );

	/*
	 * Classic catalogue (Codex round 5): while prices are hidden, price filtering (?min_price / ?max_price),
	 * price ordering and the price-filter widget / blocks are off, so a hidden price cannot be inferred by
	 * filtering or sorting, nor read off the slider's numeric range.
	 */

	/**
	 * Drop price filter and price-order arguments from a front-end request before WooCommerce reads them.
	 */
	function theme2exsel_core_pricing_strip_price_args( $wp = null ) {
		if ( ( is_admin() && ! wp_doing_ajax() ) || theme2exsel_core_pricing_visible() ) {
			return;
		}
		// phpcs:disable WordPress.Security.NonceVerification.Recommended -- removing query arguments only.
		foreach ( array( 'min_price', 'max_price' ) as $arg ) {
			unset( $_GET[ $arg ], $_REQUEST[ $arg ] );
		}
		// Any price sort: price, price-asc, price-desc, or an array form.
		$is_price = static function ( $value ) {
			$value = is_array( $value ) ? implode( ' ', array_merge( array_keys( $value ), array_map( 'strval', $value ) ) ) : (string) $value;
			return 0 === strpos( strtolower( trim( $value ) ), 'price' );
		};
		if ( isset( $_GET['orderby'] ) && $is_price( wp_unslash( $_GET['orderby'] ) ) ) { // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- compared, then removed.
			unset( $_GET['orderby'], $_REQUEST['orderby'] );
		}
		// phpcs:enable
		// orderby, min_price and max_price are public query vars: WordPress has already copied them into the
		// request's query vars, where Product Collection reads them (Codex r12 Z2).
		if ( $wp instanceof WP ) {
			unset( $wp->query_vars['min_price'], $wp->query_vars['max_price'] );
			if ( isset( $wp->query_vars['orderby'] ) && $is_price( $wp->query_vars['orderby'] ) ) {
				unset( $wp->query_vars['orderby'] );
			}
		}
	}
	add_action( 'parse_request', 'theme2exsel_core_pricing_strip_price_args', 0 );

	/**
	 * Every product query, whatever built it (classic catalogue, Product Collection block, Store API, the WordPress
	 * wp/v2/product REST route, shortcodes): no price range, no min/max price and no price ordering while prices
	 * are withheld (Codex r12 Z2, Z3).
	 *
	 * @param array $vars Query vars or REST/block query args.
	 * @return array
	 */
	function theme2exsel_core_pricing_strip_query_vars( $vars ) {
		if ( ! is_array( $vars ) || ! theme2exsel_core_pricing_withheld() ) {
			return $vars;
		}
		unset( $vars['priceRange'], $vars['price_range'], $vars['min_price'], $vars['max_price'] );
		$orderby = isset( $vars['orderby'] ) ? $vars['orderby'] : '';
		$orderby = is_array( $orderby ) ? implode( ' ', array_keys( $orderby ) ) : (string) $orderby;
		if ( false !== stripos( $orderby, 'price' ) ) {
			$vars['orderby'] = 'date';
			$vars['order']   = 'DESC';
		}
		return $vars;
	}
	add_filter( 'query_loop_block_query_vars', 'theme2exsel_core_pricing_strip_query_vars', PHP_INT_MAX );
	add_filter( 'rest_product_query', 'theme2exsel_core_pricing_strip_query_vars', PHP_INT_MAX );
	add_filter( 'woocommerce_shortcode_products_query', 'theme2exsel_core_pricing_strip_query_vars', PHP_INT_MAX );

	/**
	 * The same for every WP_Query right before it builds SQL (blocks and REST set their vars before this runs).
	 *
	 * @param WP_Query $query Query.
	 */
	function theme2exsel_core_pricing_strip_wp_query( $query ) {
		if ( $query instanceof WP_Query && theme2exsel_core_pricing_withheld() ) {
			$query->query_vars = theme2exsel_core_pricing_strip_query_vars( $query->query_vars );
		}
	}
	add_action( 'pre_get_posts', 'theme2exsel_core_pricing_strip_wp_query', PHP_INT_MAX );

	/**
	 * Fail-closed safety net: any product SQL that still filters or orders on WooCommerce's price lookup columns
	 * while prices are withheld (a builder this plugin does not know) returns nothing and is ordered by date, so it
	 * can never act as a price oracle.
	 *
	 * @param array    $clauses Clauses.
	 * @param WP_Query $query   Query.
	 * @return array
	 */
	function theme2exsel_core_pricing_price_sql_guard( $clauses, $query ) {
		if ( ! is_array( $clauses ) || ! theme2exsel_core_pricing_withheld() ) {
			return $clauses;
		}
		global $wpdb;
		$price_col = '/wc_product_meta_lookup\.(?:min_price|max_price)/i';
		if ( isset( $clauses['orderby'] ) && preg_match( $price_col, (string) $clauses['orderby'] ) ) {
			$clauses['orderby'] = "{$wpdb->posts}.post_date DESC, {$wpdb->posts}.ID DESC";
		}
		if ( isset( $clauses['where'] ) && preg_match( $price_col, (string) $clauses['where'] ) ) {
			$clauses['where'] .= ' AND 1=0 ';
		}
		return $clauses;
	}
	add_filter( 'posts_clauses', 'theme2exsel_core_pricing_price_sql_guard', PHP_INT_MAX, 2 );

	/**
	 * Sale status cannot be observed through selection either (on-sale Store API filter, on-sale shortcode,
	 * Product Collection "on sale"): WooCommerce's on-sale id list is empty while prices are withheld. The real
	 * list is never overwritten; the cached transient is simply not read for this request (Codex r12 Z5).
	 *
	 * @param mixed $pre Short-circuit value.
	 * @return mixed
	 */
	function theme2exsel_core_pricing_on_sale_ids( $pre ) {
		return theme2exsel_core_pricing_withheld() ? array() : $pre;
	}
	add_filter( 'pre_transient_wc_products_onsale', 'theme2exsel_core_pricing_on_sale_ids', PHP_INT_MAX );

	/**
	 * WooCommerce's guest checkout follows the buying model (Codex r12 Z6): guests may check out only when prices
	 * are public and the "Guests may buy priced items" switch is on.
	 *
	 * @param mixed $pre Short-circuit value.
	 * @return string
	 */
	function theme2exsel_core_pricing_guest_checkout_option( $pre ) {
		return ( 'public' === theme2exsel_core_pricing_model() && theme2exsel_core_pricing_guests_buy() ) ? 'yes' : 'no';
	}
	add_filter( 'pre_option_woocommerce_enable_guest_checkout', 'theme2exsel_core_pricing_guest_checkout_option', PHP_INT_MAX );

	/**
	 * Classic checkout enforces the buying model on its own, independent of the order-pay exception (Codex r12 Z1):
	 * placing a new order needs a viewer who may buy.
	 */
	function theme2exsel_core_pricing_checkout_guard() {
		if ( ! theme2exsel_core_pricing_can_buy() ) {
			wc_add_notice(
				( is_user_logged_in() || 'enquiry' === theme2exsel_core_pricing_model() )
					? __( 'Online buying is not available. Ask for a quote instead.', 'theme2exsel-core' )
					: __( 'Sign in to your account to buy.', 'theme2exsel-core' ),
				'error'
			);
		}
	}
	add_action( 'woocommerce_checkout_process', 'theme2exsel_core_pricing_checkout_guard', 0 );

	/**
	 * Price ordering options leave the catalogue sort menu, and a price order falls back to the default.
	 *
	 * @param array $options Sort options.
	 * @return array
	 */
	function theme2exsel_core_pricing_sort_options( $options ) {
		if ( theme2exsel_core_pricing_visible() ) {
			return $options;
		}
		unset( $options['price'], $options['price-desc'] );
		return $options;
	}
	add_filter( 'woocommerce_catalog_orderby', 'theme2exsel_core_pricing_sort_options', 999 );
	add_filter( 'woocommerce_default_catalog_orderby_options', 'theme2exsel_core_pricing_sort_options', 999 );

	/**
	 * Price ordering arguments while hidden: fall back to the newest first.
	 *
	 * @param array $args Ordering args.
	 * @return array
	 */
	function theme2exsel_core_pricing_ordering_args( $args, $orderby = '' ) {
		if ( theme2exsel_core_pricing_visible() || ! is_array( $args ) ) {
			return $args;
		}
		$args_orderby = isset( $args['orderby'] ) ? (string) ( is_array( $args['orderby'] ) ? implode( ' ', array_keys( $args['orderby'] ) ) : $args['orderby'] ) : '';
		if ( 'price' === strtolower( (string) $orderby ) || false !== strpos( $args_orderby, 'price' ) ) {
			// WooCommerce registered its price-sorting SQL callback before this filter ran (any price-* value, a
			// shortcode/block orderby, or a store whose default sort is by price): take both callbacks off again.
			if ( function_exists( 'WC' ) && WC()->query ) {
				remove_filter( 'posts_clauses', array( WC()->query, 'order_by_price_asc_post_clauses' ) );
				remove_filter( 'posts_clauses', array( WC()->query, 'order_by_price_desc_post_clauses' ) );
			}
			$args['orderby']  = 'date ID';
			$args['order']    = 'DESC';
			$args['meta_key'] = ''; // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_key -- clearing a key, not querying.
		}
		return $args;
	}
	add_filter( 'woocommerce_get_catalog_ordering_args', 'theme2exsel_core_pricing_ordering_args', 999, 2 );

	/**
	 * A store whose default catalogue sort is by price falls back to the default order while prices are hidden.
	 *
	 * @param string $orderby Default orderby.
	 * @return string
	 */
	function theme2exsel_core_pricing_default_orderby( $orderby ) {
		if ( ! theme2exsel_core_pricing_visible() && 0 === strpos( strtolower( (string) $orderby ), 'price' ) ) {
			return 'menu_order';
		}
		return $orderby;
	}
	add_filter( 'woocommerce_default_catalog_orderby', 'theme2exsel_core_pricing_default_orderby', 999 );

	/**
	 * The classic price-filter widget prints nothing while prices are hidden.
	 *
	 * @param array|false $instance Widget settings.
	 * @param WP_Widget   $widget   Widget.
	 * @return array|false
	 */
	function theme2exsel_core_pricing_hide_price_widget( $instance, $widget ) {
		if ( $widget instanceof WC_Widget_Price_Filter && ! theme2exsel_core_pricing_visible() ) {
			return false;
		}
		return $instance;
	}
	add_filter( 'widget_display_callback', 'theme2exsel_core_pricing_hide_price_widget', 999, 2 );

	/**
	 * Price-filter blocks render nothing while prices are hidden.
	 *
	 * @param string $html  Block HTML.
	 * @param array  $block Block.
	 * @return string
	 */
	function theme2exsel_core_pricing_hide_price_blocks( $html, $block ) {
		$name = isset( $block['blockName'] ) ? (string) $block['blockName'] : '';
		if ( in_array( $name, array( 'woocommerce/price-filter', 'woocommerce/product-filter-price', 'woocommerce/product-filter-price-slider' ), true )
			&& ! theme2exsel_core_pricing_visible() ) {
			return '';
		}
		return $html;
	}
	add_filter( 'render_block', 'theme2exsel_core_pricing_hide_price_blocks', 999, 2 );

	/**
	 * Blocks that read raw prices themselves (not through get_price_html) are not rendered at all while prices
	 * are hidden: their render callback never runs, so nothing reaches the page HTML or the interactivity state
	 * (the price-filter blocks register minPrice/maxPrice there before returning markup). Codex round 6.
	 *
	 * @param string|null $pre   Short-circuit output.
	 * @param array       $block Parsed block.
	 * @return string|null
	 */
	function theme2exsel_core_pricing_skip_price_blocks( $pre, $block ) {
		$name = isset( $block['blockName'] ) ? (string) $block['blockName'] : '';
		$skip = array(
			'woocommerce/price-filter',
			'woocommerce/product-filter-price',
			'woocommerce/product-filter-price-slider',
			'woocommerce/product-sale-badge',
		);
		if ( null === $pre && in_array( $name, $skip, true ) && ! theme2exsel_core_pricing_visible() ) {
			return '';
		}
		return $pre;
	}
	add_filter( 'pre_render_block', 'theme2exsel_core_pricing_skip_price_blocks', 999, 2 );

	/**
	 * Product-grid blocks print a tracking payload (Store API product objects, prices included) as an inline
	 * script on wp-hooks for the experimental__woocommerce_blocks-product-list-render event. While prices are
	 * hidden that payload is removed before the scripts print; the grid's own markup uses get_price_html,
	 * which is already filtered.
	 */
	function theme2exsel_core_pricing_strip_grid_payload() {
		if ( theme2exsel_core_pricing_visible() || ! function_exists( 'wp_scripts' ) ) {
			return;
		}
		$scripts = wp_scripts();
		if ( ! isset( $scripts->registered['wp-hooks'] ) ) {
			return;
		}
		$extra = $scripts->registered['wp-hooks']->extra;
		foreach ( array( 'after', 'before' ) as $position ) {
			if ( empty( $extra[ $position ] ) || ! is_array( $extra[ $position ] ) ) {
				continue;
			}
			$extra[ $position ] = array_values(
				array_filter(
					$extra[ $position ],
					static function ( $code ) {
						return false === strpos( (string) $code, 'woocommerce_blocks-product-list-render' );
					}
				)
			);
		}
		$scripts->registered['wp-hooks']->extra = $extra;
	}
	add_action( 'wp_print_scripts', 'theme2exsel_core_pricing_strip_grid_payload', 0 );
	add_action( 'wp_print_footer_scripts', 'theme2exsel_core_pricing_strip_grid_payload', 0 );

	/*
	 * Guest buying for priced items. The theme asks through its theme2exsel_guest_can_buy filter; its function is
	 * provided here only when the active theme does not define it (checked after the theme has loaded).
	 */
	add_filter(
		'theme2exsel_guest_can_buy',
		static function ( $can, $product = null ) {
			if ( ! theme2exsel_core_pricing_guests_buy() ) {
				return (bool) $can;
			}
			return $product instanceof WC_Product && $product->is_purchasable() && theme2exsel_core_has_sellable_price( $product );
		},
		10,
		2
	);
	add_action(
		'after_setup_theme',
		static function () {
			if ( function_exists( 'theme2exsel_guest_can_buy' ) ) {
				return;
			}
			/**
			 * Whether a signed-out visitor may buy this product (fallback when the theme does not define it).
			 *
			 * @param WC_Product $product Product.
			 * @return bool
			 */
			function theme2exsel_guest_can_buy( $product ) { // phpcs:ignore Squiz.PHP.InnerFunctions.NotAllowed,WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedFunctionFound -- the theme's own contract name, defined only when the theme lacks it.
				if ( is_user_logged_in() || ! $product || ! $product->is_purchasable() ) {
					return false;
				}
				return (bool) apply_filters( 'theme2exsel_guest_can_buy', false, $product ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- the theme's hook.
			}
		},
		100
	);

	/*
	 * The region contract the theme reads to show prices: the destination of the request and the price presentation
	 * for that destination. The presentation comes from the theme's own rule table, so the theme's cross-check of
	 * rule id and presentation always passes. Defined only when no region layer is installed.
	 */

	/**
	 * The current destination: the customer's delivery country, else billing country, else the shop base country.
	 *
	 * @return string Two-letter code ('' when unknown).
	 */
	function theme2exsel_core_pricing_destination() {
		$dest = '';
		if ( function_exists( 'WC' ) && WC() && isset( WC()->customer ) && WC()->customer ) {
			$dest = (string) WC()->customer->get_shipping_country();
			$dest = '' !== $dest ? $dest : (string) WC()->customer->get_billing_country();
		}
		if ( ! preg_match( '/^[A-Z]{2}$/', $dest ) && function_exists( 'wc_get_base_location' ) ) {
			$base = wc_get_base_location();
			$dest = isset( $base['country'] ) ? (string) $base['country'] : '';
		}
		return preg_match( '/^[A-Z]{2}$/', $dest ) ? $dest : '';
	}

	if ( ! function_exists( 'ff_region_price_presentation' ) ) {
		/**
		 * Price presentation for a destination, from the theme's rule table ('*' for every other destination).
		 *
		 * @param string $destination Two-letter country code.
		 * @return array{price_presentation:string,presentation_rule_id:string}
		 */
		function ff_region_price_presentation( $destination ) { // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedFunctionFound -- the theme's region contract name.
			$rule  = function_exists( 'theme2exsel_presentation_rule' ) ? theme2exsel_presentation_rule() : array();
			$table = is_array( $rule['table'] ?? null ) ? $rule['table'] : array( '*' => 'all_inclusive' );
			$code  = strtoupper( (string) $destination );
			return array(
				'price_presentation'   => (string) ( $table[ $code ] ?? ( $table['*'] ?? 'all_inclusive' ) ),
				'presentation_rule_id' => (string) ( $rule['rule_id'] ?? '' ),
			);
		}
	}

	if ( ! function_exists( 'ff_region_destination' ) ) {
		/**
		 * The current request's destination.
		 *
		 * @return array{destination:string}
		 */
		function ff_region_destination() { // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedFunctionFound -- the theme's region contract name.
			return array( 'destination' => theme2exsel_core_pricing_destination() );
		}
	}

	if ( ! function_exists( 'ff_region_locale_default_destination' ) ) {
		/**
		 * Default destination for crawlers and visitors without a session: the shop base.
		 *
		 * @param string $slug Locale slug (unused: one destination per store).
		 * @return string
		 */
		function ff_region_locale_default_destination( $slug = '' ) { // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedFunctionFound,Generic.CodeAnalysis.UnusedFunctionParameter.Found -- the theme's region contract.
			return theme2exsel_core_pricing_destination();
		}
	}

	if ( ! function_exists( 'ff_region_locale_from_request' ) ) {
		/**
		 * No language routing here; the theme falls back to its default locale.
		 *
		 * @return string
		 */
		function ff_region_locale_from_request() { // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedFunctionFound -- the theme's region contract name.
			return '';
		}
	}

	/**
	 * The checkout VAT-number field stays only while "Ask business buyers for a VAT number" is on.
	 *
	 * @param array $fields Checkout fields.
	 * @return array
	 */
	function theme2exsel_core_pricing_vat_field( $fields ) {
		if ( ! theme2exsel_core_get( 'pricing', 'vat_field', true ) && isset( $fields['billing']['billing_vat_number'] ) ) {
			unset( $fields['billing']['billing_vat_number'] );
		}
		return $fields;
	}
	add_filter( 'woocommerce_checkout_fields', 'theme2exsel_core_pricing_vat_field', 20 );
}
