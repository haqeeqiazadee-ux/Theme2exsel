<?php
/**
 * Orders: invoices (`invoices`), shipment tracking (`tracking`) and order-email notes (`order_notes`).
 *
 * Every part is fatal-free without WooCommerce: Woo calls sit behind function_exists / instanceof checks and the
 * Woo hooks simply never fire. Order data is read and written through the order object only (HPOS-safe).
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

/* ================================================================================================
 * Shared helpers
 * ============================================================================================= */

if ( ! function_exists( 'theme2exsel_core_orders_email_slot' ) ) {
	/**
	 * Print-once bookkeeping for customer emails. Core templates fire both woocommerce_email_after_order_table and
	 * woocommerce_email_customer_details; Email Template Customizer fires only the second. The primary hook prints
	 * and marks; the fallback prints only when the primary did not run for this email and order.
	 *
	 * @param string $tag   Block name.
	 * @param object $email WC_Email.
	 * @param object $order WC_Order.
	 * @param string $phase 'primary' or 'fallback'.
	 * @return bool Whether to print now.
	 */
	function theme2exsel_core_orders_email_slot( $tag, $email, $order, $phase ) {
		static $printed = array();
		if ( ! is_object( $email ) || ! isset( $email->id ) || ! is_object( $order ) || ! method_exists( $order, 'get_id' ) ) {
			return false;
		}
		$key = $tag . ':' . $email->id . ':' . $order->get_id();
		if ( 'primary' === $phase ) {
			$printed[ $key ] = true;
			return true;
		}
		if ( isset( $printed[ $key ] ) ) {
			unset( $printed[ $key ] );
			return false;
		}
		return true;
	}
}

if ( ! function_exists( 'theme2exsel_core_orders_accent' ) ) {
	/**
	 * Accent colour used by the inline email and invoice styles (email clients ignore stylesheets).
	 *
	 * @return string Hex colour.
	 */
	function theme2exsel_core_orders_accent() {
		$accent = (string) apply_filters( 'theme2exsel_core_orders_accent', '#0f766e' );
		return preg_match( '/^#[0-9a-fA-F]{3,8}$/', $accent ) ? $accent : '#0f766e';
	}
}

/* ================================================================================================
 * Invoices
 * ============================================================================================= */

if ( theme2exsel_core_enabled( 'invoices' ) && ! class_exists( 'Theme2exsel_Core_Invoices' ) ) {

	/**
	 * Numbers paid orders and serves a printable HTML invoice (a pro forma while unpaid) at
	 * ?t2xc_invoice=<order id>&key=<order key>. No PDF library: the browser prints the page to PDF.
	 * Seller facts come only from the store identity; empty fields are omitted, never invented.
	 */
	final class Theme2exsel_Core_Invoices {

		const META_NUMBER  = '_t2xc_invoice_number';
		const META_DATE    = '_t2xc_invoice_date';
		const META_COPY    = '_t2xc_invoice_issued_html';
		const COUNTER      = 't2xc_invoice_counter';
		const QUERY_VAR    = 't2xc_invoice';
		const LOCK_SECONDS = 10;

		/** Hook registration. */
		public static function boot() {
			add_action( 'woocommerce_order_status_processing', array( __CLASS__, 'on_paid' ), 5, 2 );
			add_action( 'woocommerce_order_status_completed', array( __CLASS__, 'on_paid' ), 5, 2 );
			add_action( 'template_redirect', array( __CLASS__, 'maybe_render_request' ), 0 );
			add_filter( 'woocommerce_my_account_my_orders_actions', array( __CLASS__, 'my_orders_action' ), 20, 2 );
			add_action( 'woocommerce_order_details_after_order_table', array( __CLASS__, 'order_page_link' ), 20, 1 );
			add_action( 'woocommerce_email_after_order_table', array( __CLASS__, 'email_link' ), 20, 4 );
			// Email Template Customizer skips after_order_table but fires customer_details; core fires both.
			add_action( 'woocommerce_email_customer_details', array( __CLASS__, 'email_link_fallback' ), 30, 4 );
			add_action( 'woocommerce_admin_order_data_after_order_details', array( __CLASS__, 'admin_link' ), 20, 1 );
		}

		/* -------------------------------------------------------------- seller */

		/**
		 * Seller facts from the store identity. Empty strings are left out by the renderer.
		 *
		 * @return array
		 */
		public static function seller() {
			$id      = theme2exsel_core_identity();
			$address = array_values( array_filter( array_map( 'trim', preg_split( '/\r\n|\r|\n/', (string) ( $id['address'] ?? '' ) ) ), 'strlen' ) );
			if ( '' !== ( $id['country'] ?? '' ) && ! in_array( $id['country'], $address, true ) ) {
				$address[] = $id['country'];
			}
			$seller = array(
				'name'       => '' !== ( $id['legal_name'] ?? '' ) ? $id['legal_name'] : (string) ( $id['store_name'] ?? '' ),
				'address'    => $address,
				'company_no' => (string) ( $id['company_no'] ?? '' ),
				'vat_no'     => (string) ( $id['vat_no'] ?? '' ),
				'email'      => (string) ( $id['email'] ?? '' ),
				'phone'      => (string) ( $id['phone'] ?? '' ),
				'web'        => home_url( '/' ),
				'logo'       => '',
			);
			$logo_id = absint( $id['logo_id'] ?? 0 );
			if ( $logo_id ) {
				$src            = wp_get_attachment_image_url( $logo_id, 'medium' );
				$seller['logo'] = $src ? (string) $src : '';
			}
			return apply_filters( 'theme2exsel_core_invoice_seller', $seller );
		}

		/* -------------------------------------------------------------- numbering */

		/**
		 * Status hook: woocommerce_order_status_processing / _completed pass ( $order_id, $order ).
		 *
		 * @param int           $order_id Order id.
		 * @param WC_Order|null $order    Order.
		 */
		public static function on_paid( $order_id, $order = null ) {
			if ( ! $order instanceof WC_Order && function_exists( 'wc_get_order' ) ) {
				$order = wc_get_order( $order_id );
			}
			if ( $order instanceof WC_Order ) {
				self::assign( $order );
			}
		}

		/**
		 * Give an order its invoice number once. Returns the number (existing or new), or '' when none was assigned.
		 *
		 * @param WC_Order $order Order.
		 * @return string
		 */
		public static function assign( $order ) {
			if ( ! $order instanceof WC_Order || 'shop_order' !== $order->get_type() ) {
				return '';
			}
			$existing = (string) $order->get_meta( self::META_NUMBER, true );
			if ( '' !== $existing ) {
				return $existing;
			}
			global $wpdb;
			$lock = substr( 't2xc_inv_' . $wpdb->prefix . DB_NAME, 0, 64 );
			// One request numbers an order: a real named lock where the database has one, and in every case an atomic
			// per-order claim (INSERT on the unique option name), which also covers SQLite (Codex r12 Z8).
			$got = theme2exsel_core_db_has_locks() ? theme2exsel_core_db_lock( $lock, self::LOCK_SECONDS ) : true;
			if ( ! $got ) {
				$order->add_order_note( __( 'Invoice number not assigned: the numbering lock was busy. It is assigned when the invoice is next opened.', 'theme2exsel-core' ) );
				return '';
			}
			$claim = 't2xc_inv_claim_' . $order->get_id();
			if ( ! add_option( $claim, (string) time(), '', false ) ) {
				// Another request is numbering this order right now (or a stale claim from a crash, cleared after 60 s).
				$since = (int) get_option( $claim, 0 );
				if ( $since && time() - $since > 60 ) {
					delete_option( $claim );
				}
				if ( theme2exsel_core_db_has_locks() ) {
					theme2exsel_core_db_unlock( $lock );
				}
				for ( $i = 0; $i < 20; $i++ ) {
					usleep( 100000 );
					$stored = self::stored_number( $order->get_id() );
					if ( '' !== $stored ) {
						return $stored;
					}
				}
				return '';
			}
			try {
				// The in-memory order may be stale if another request numbered it a moment ago: ask the database.
				$stored = self::stored_number( $order->get_id() );
				if ( '' !== $stored ) {
					return $stored;
				}
				$seq = self::next_number();
				if ( $seq < 1 ) {
					$order->add_order_note( __( 'Invoice number not assigned: the invoice counter could not be incremented.', 'theme2exsel-core' ) );
					return '';
				}
				$number = self::format_number( $seq );
				$order->update_meta_data( self::META_NUMBER, $number );
				$order->update_meta_data( self::META_DATE, gmdate( 'Y-m-d\TH:i:s\Z' ) );
				$order->save();
				// The issued document is frozen as issued (Codex r12 Z11): later copies show exactly this, even if the
				// store identity, the order's address or its lines change afterwards. Corrections are a credit note /
				// refund in WooCommerce, never a silent rewrite of an issued invoice.
				$order->update_meta_data( self::META_COPY, self::render( $order, true ) );
				$order->save();
				/* translators: %s: invoice number */
				$order->add_order_note( sprintf( __( 'Invoice %s issued.', 'theme2exsel-core' ), $number ) );
				return $number;
			} finally {
				delete_option( $claim );
				if ( theme2exsel_core_db_has_locks() ) {
					theme2exsel_core_db_unlock( $lock );
				}
			}
		}

		/**
		 * Atomically increments the counter option and returns the new value; 0 on failure.
		 * MySQL: one UPDATE, value read back through LAST_INSERT_ID. Elsewhere: compare-and-swap.
		 *
		 * @return int
		 */
		public static function next_number() {
			global $wpdb;
			if ( false === get_option( self::COUNTER, false ) ) {
				add_option( self::COUNTER, '0', '', false );
			}
			$value   = 0;
			$updated = $wpdb->query(
				$wpdb->prepare(
					"UPDATE {$wpdb->options} SET option_value = LAST_INSERT_ID( CAST( option_value AS UNSIGNED ) + 1 ) WHERE option_name = %s",
					self::COUNTER
				)
			);
			if ( 1 === (int) $updated ) {
				$value = (int) $wpdb->get_var( 'SELECT LAST_INSERT_ID()' );
			}
			if ( $value < 1 ) {
				$value = self::next_number_cas();
			}
			wp_cache_delete( self::COUNTER, 'options' );
			wp_cache_delete( 'alloptions', 'options' );
			return $value;
		}

		/**
		 * Portable increment: read, then update only if the stored value is still the one read. Five tries.
		 *
		 * @return int
		 */
		private static function next_number_cas() {
			global $wpdb;
			for ( $try = 0; $try < 5; $try++ ) {
				$raw = $wpdb->get_var( $wpdb->prepare( "SELECT option_value FROM {$wpdb->options} WHERE option_name = %s", self::COUNTER ) );
				if ( null === $raw ) {
					return 0;
				}
				$next = absint( $raw ) + 1;
				$done = $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->options} SET option_value = %s WHERE option_name = %s AND option_value = %s", (string) $next, self::COUNTER, (string) $raw ) );
				if ( 1 === (int) $done ) {
					return $next;
				}
				usleep( 50000 );
			}
			return 0;
		}

		/**
		 * The number as shown: prefix + zero-padded sequence.
		 *
		 * @param int $seq Sequence.
		 * @return string
		 */
		public static function format_number( $seq ) {
			$prefix = (string) theme2exsel_core_get( 'invoices', 'prefix', 'INV-' );
			$digits = min( 12, max( 1, absint( theme2exsel_core_get( 'invoices', 'digits', 6 ) ) ) );
			return $prefix . str_pad( (string) absint( $seq ), $digits, '0', STR_PAD_LEFT );
		}

		/**
		 * Invoice number straight from the order meta table (HPOS or posts), bypassing object caches.
		 *
		 * @param int $order_id Order id.
		 * @return string
		 */
		public static function stored_number( $order_id ) {
			global $wpdb;
			$hpos = class_exists( 'Automattic\WooCommerce\Utilities\OrderUtil' )
				&& \Automattic\WooCommerce\Utilities\OrderUtil::custom_orders_table_usage_is_enabled();
			if ( $hpos ) {
				$sql = "SELECT meta_value FROM {$wpdb->prefix}wc_orders_meta WHERE order_id = %d AND meta_key = %s ORDER BY id ASC LIMIT 1";
			} else {
				$sql = "SELECT meta_value FROM {$wpdb->postmeta} WHERE post_id = %d AND meta_key = %s ORDER BY meta_id ASC LIMIT 1";
			}
			return (string) $wpdb->get_var( $wpdb->prepare( $sql, absint( $order_id ), self::META_NUMBER ) ); // phpcs:ignore WordPress.DB.PreparedSQL.NotPrepared -- table names only.
		}

		/**
		 * Paid = WooCommerce's paid statuses (processing, completed).
		 *
		 * @param WC_Order $order Order.
		 * @return bool
		 */
		public static function is_paid( $order ) {
			return $order instanceof WC_Order && $order->is_paid();
		}

		/**
		 * An order that holds a number keeps showing its invoice, whatever happens to its status later.
		 *
		 * @param WC_Order $order Order.
		 * @return bool
		 */
		public static function is_numbered( $order ) {
			return $order instanceof WC_Order && '' !== (string) $order->get_meta( self::META_NUMBER, true );
		}

		/* -------------------------------------------------------------- access + URL */

		/**
		 * The invoice URL.
		 *
		 * @param WC_Order $order Order.
		 * @return string
		 */
		public static function url( $order ) {
			if ( ! $order instanceof WC_Order ) {
				return '';
			}
			return add_query_arg(
				array(
					self::QUERY_VAR => $order->get_id(),
					'key'           => $order->get_order_key(),
				),
				home_url( '/' )
			);
		}

		/**
		 * The order key (hash_equals), the signed-in customer who placed the order, or a shop manager.
		 *
		 * @param WC_Order|false $order Order.
		 * @param string         $key   Key from the URL.
		 * @return bool
		 */
		public static function can_view( $order, $key ) {
			if ( ! $order instanceof WC_Order || 'shop_order' !== $order->get_type() ) {
				return false;
			}
			$order_key = (string) $order->get_order_key();
			if ( '' !== $order_key && is_string( $key ) && '' !== $key && hash_equals( $order_key, $key ) ) {
				return true;
			}
			$customer = (int) $order->get_customer_id();
			if ( $customer > 0 && is_user_logged_in() && get_current_user_id() === $customer ) {
				return true;
			}
			return current_user_can( 'manage_woocommerce' );
		}

		/**
		 * Show an invoice link for live orders and for any order that already has an invoice.
		 *
		 * @param WC_Order $order Order.
		 * @return bool
		 */
		public static function linkable( $order ) {
			if ( ! $order instanceof WC_Order || 'shop_order' !== $order->get_type() ) {
				return false;
			}
			return self::is_numbered( $order ) || $order->has_status( array( 'pending', 'on-hold', 'processing', 'completed' ) );
		}

		/**
		 * "VAT invoice" when the seller has a VAT number, else "Invoice".
		 *
		 * @return string
		 */
		public static function final_label() {
			return '' !== theme2exsel_core_identity( 'vat_no' ) ? __( 'VAT invoice', 'theme2exsel-core' ) : __( 'Invoice', 'theme2exsel-core' );
		}

		/**
		 * Document label for an order.
		 *
		 * @param WC_Order $order Order.
		 * @return string
		 */
		public static function label( $order ) {
			return ( self::is_numbered( $order ) || self::is_paid( $order ) ) ? self::final_label() : __( 'Pro forma invoice', 'theme2exsel-core' );
		}

		/**
		 * Whether the label is the final invoice (not the pro forma).
		 *
		 * @param WC_Order $order Order.
		 * @return bool
		 */
		public static function is_final( $order ) {
			return self::is_numbered( $order ) || self::is_paid( $order );
		}

		/* -------------------------------------------------------------- request handler */

		/** Serves the invoice document. Read-only and key-gated, so no nonce. */
		public static function maybe_render_request() {
			if ( ! isset( $_GET[ self::QUERY_VAR ] ) || ! function_exists( 'wc_get_order' ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only, key-gated.
				return;
			}
			$raw   = wp_unslash( $_GET[ self::QUERY_VAR ] ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended,WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- absint below.
			$id    = is_string( $raw ) ? absint( $raw ) : 0;
			$key   = isset( $_GET['key'] ) && is_string( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			$order = $id ? wc_get_order( $id ) : false;

			self::no_cache_headers();
			if ( ! self::can_view( $order, $key ) ) {
				status_header( 404 );
				header( 'Content-Type: text/html; charset=utf-8' );
				echo '<!doctype html><html><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow"><title>' . esc_html__( 'Invoice not found', 'theme2exsel-core' ) . '</title></head><body><p>' . esc_html__( 'Invoice not found.', 'theme2exsel-core' ) . '</p></body></html>';
				exit;
			}
			// A paid order from before this module, or one whose numbering lock was busy, gets its number now.
			if ( self::is_paid( $order ) && ! self::is_numbered( $order ) ) {
				self::assign( $order );
			}
			status_header( 200 );
			header( 'Content-Type: text/html; charset=utf-8' );
			echo self::render( $order ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- render() escapes every value.
			exit;
		}

		/** Invoices carry personal data: never cached, indexed, framed or leaked through the referrer. */
		private static function no_cache_headers() {
			if ( ! defined( 'DONOTCACHEPAGE' ) ) {
				define( 'DONOTCACHEPAGE', true );
			}
			do_action( 'litespeed_control_set_nocache', 'theme2exsel invoice' ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- LiteSpeed Cache's own hook.
			nocache_headers();
			header( 'X-Robots-Tag: noindex, nofollow', true );
			header( 'Referrer-Policy: no-referrer', true );
			header( 'X-Frame-Options: SAMEORIGIN', true );
		}

		/* -------------------------------------------------------------- data */

		/**
		 * Rate id => [percent, label] from the order's own tax lines (rates as charged, not as configured today).
		 *
		 * @param WC_Order $order Order.
		 * @return array
		 */
		private static function rates( $order ) {
			$rates = array();
			foreach ( $order->get_items( 'tax' ) as $tax ) {
				$rates[ (int) $tax->get_rate_id() ] = array(
					'percent' => (float) $tax->get_rate_percent(),
					'label'   => (string) $tax->get_label(),
				);
			}
			return $rates;
		}

		/**
		 * The non-zero tax amounts on one item, by rate id.
		 *
		 * @param WC_Order_Item $item Item.
		 * @return array<int,float>
		 */
		private static function item_rate_amounts( $item ) {
			$out   = array();
			$taxes = method_exists( $item, 'get_taxes' ) ? $item->get_taxes() : array();
			foreach ( (array) ( $taxes['total'] ?? array() ) as $rate_id => $amount ) {
				if ( '' !== $amount && 0.0 !== (float) $amount ) {
					$out[ (int) $rate_id ] = (float) $amount;
				}
			}
			return $out;
		}

		/**
		 * The rate ids charged on an item.
		 *
		 * @param WC_Order_Item $item Item.
		 * @return int[]
		 */
		private static function item_rate_ids( $item ) {
			$ids   = array();
			$taxes = method_exists( $item, 'get_taxes' ) ? $item->get_taxes() : array();
			foreach ( (array) ( $taxes['total'] ?? array() ) as $rate_id => $amount ) {
				if ( '' !== $amount && 0.0 !== (float) $amount ) {
					$ids[] = (int) $rate_id;
				}
			}
			return $ids;
		}

		/**
		 * "20%" or "5% + 2%" for a row.
		 *
		 * @param int[] $ids   Rate ids.
		 * @param array $rates Rates.
		 * @return string
		 */
		private static function rate_text( $ids, $rates ) {
			if ( ! $ids ) {
				return '0%';
			}
			$parts = array();
			foreach ( $ids as $id ) {
				$parts[] = isset( $rates[ $id ] ) ? wc_format_decimal( $rates[ $id ]['percent'], '', true ) . '%' : '?';
			}
			return implode( ' + ', $parts );
		}

		/**
		 * Invoice rows: products, fees and shipping, each with net, tax and the rate(s) charged.
		 *
		 * @param WC_Order $order Order.
		 * @param array    $rates Rates.
		 * @return array[]
		 */
		private static function rows( $order, $rates ) {
			$rows = array();
			foreach ( $order->get_items( array( 'line_item', 'fee', 'shipping' ) ) as $item ) {
				$type = $item->get_type();
				$qty  = 'line_item' === $type ? (float) $item->get_quantity() : 1.0;
				$net  = (float) $item->get_total();
				$ids  = self::item_rate_ids( $item );
				$sku  = '';
				$name = (string) $item->get_name();
				if ( 'line_item' === $type ) {
					$product = $item->get_product();
					$sku     = $product ? (string) $product->get_sku() : '';
				} elseif ( 'shipping' === $type ) {
					/* translators: %s: shipping method name */
					$name = sprintf( __( 'Delivery: %s', 'theme2exsel-core' ), $name );
				}
				$rows[] = array(
					'name' => $name,
					'sku'  => $sku,
					'qty'  => $qty,
					'unit' => $qty > 0 ? $net / $qty : $net,
					'rate' => self::rate_text( $ids, $rates ),
					'ids'  => $ids,
					'net'   => $net,
					'vat'   => (float) $item->get_total_tax(),
					'taxes' => self::item_rate_amounts( $item ),
				);
			}
			return $rows;
		}

		/**
		 * Tax analysis per rate: net taxed at that rate and the tax charged (from the order's tax lines).
		 *
		 * @param WC_Order $order Order.
		 * @param array    $rows  Rows.
		 * @param array    $rates Rates.
		 * @return array
		 */
		private static function rate_summary( $order, $rows, $rates ) {
			$summary = array();
			foreach ( $rates as $id => $rate ) {
				$summary[ $id ] = array( 'label' => $rate['label'], 'percent' => $rate['percent'], 'net' => 0.0, 'vat' => 0.0 );
			}
			$zero = array( 'label' => __( 'Zero-rated / no VAT', 'theme2exsel-core' ), 'percent' => 0.0, 'net' => 0.0, 'vat' => 0.0 );
			// Which rates are compound (charged on net + the line's other taxes), from the order's own tax lines.
			$compound = array();
			foreach ( $order->get_items( 'tax' ) as $tax ) {
				$compound[ (int) $tax->get_rate_id() ] = (bool) $tax->is_compound();
			}
			foreach ( $rows as $row ) {
				if ( ! $row['ids'] ) {
					$zero['net'] += $row['net'];
					continue;
				}
				// Each rate's real taxable base (Codex r12 Z12): the line net for an ordinary rate; the net plus the
				// line's ordinary taxes for a compound rate.
				$ordinary = 0.0;
				foreach ( (array) ( $row['taxes'] ?? array() ) as $rid => $amount ) {
					if ( empty( $compound[ $rid ] ) ) {
						$ordinary += (float) $amount;
					}
				}
				foreach ( $row['ids'] as $id ) {
					if ( isset( $summary[ $id ] ) ) {
						$summary[ $id ]['net'] += $row['net'] + ( empty( $compound[ $id ] ) ? 0.0 : $ordinary );
					}
				}
			}
			foreach ( $order->get_items( 'tax' ) as $tax ) {
				$id = (int) $tax->get_rate_id();
				if ( isset( $summary[ $id ] ) ) {
					$summary[ $id ]['vat'] += (float) $tax->get_tax_total() + (float) $tax->get_shipping_tax_total();
				}
			}
			if ( 0.0 !== $zero['net'] ) {
				$summary['zero'] = $zero;
			}
			return $summary;
		}

		/**
		 * Address lines (empty parts dropped, country code shown as its name).
		 *
		 * @param WC_Order $order Order.
		 * @param string   $type  billing|shipping.
		 * @return string[]
		 */
		private static function address_lines( $order, $type ) {
			$a = $order->get_address( 'shipping' === $type ? 'shipping' : 'billing' );
			if ( ! is_array( $a ) ) {
				return array();
			}
			$country = (string) ( $a['country'] ?? '' );
			$names   = ( function_exists( 'WC' ) && WC() && WC()->countries ) ? WC()->countries->get_countries() : array();
			$lines   = array(
				trim( ( $a['first_name'] ?? '' ) . ' ' . ( $a['last_name'] ?? '' ) ),
				$a['company'] ?? '',
				$a['address_1'] ?? '',
				$a['address_2'] ?? '',
				trim( ( $a['city'] ?? '' ) . ' ' . ( $a['state'] ?? '' ) ),
				$a['postcode'] ?? '',
				'' !== $country ? ( $names[ $country ] ?? $country ) : '',
			);
			return array_values( array_filter( array_map( 'trim', array_map( 'strval', $lines ) ), 'strlen' ) );
		}

		/**
		 * Formatted date in the site's timezone.
		 *
		 * @param WC_DateTime|string|null $value Date.
		 * @return string
		 */
		private static function date_text( $value ) {
			$format = (string) get_option( 'date_format', 'j F Y' );
			if ( $value instanceof WC_DateTime ) {
				return wp_date( $format, $value->getTimestamp() );
			}
			$ts = is_string( $value ) && '' !== $value ? strtotime( $value ) : false;
			return $ts ? wp_date( $format, $ts ) : '';
		}

		/**
		 * Money as HTML.
		 *
		 * @param float  $amount   Amount.
		 * @param string $currency Currency.
		 * @return string
		 */
		private static function money( $amount, $currency ) {
			return wp_kses_post( wc_price( $amount, array( 'currency' => $currency ) ) );
		}

		/**
		 * Money as plain text.
		 *
		 * @param float  $amount   Amount.
		 * @param string $currency Currency.
		 * @return string
		 */
		private static function money_text( $amount, $currency ) {
			return html_entity_decode( wp_strip_all_tags( wc_price( $amount, array( 'currency' => $currency ) ) ), ENT_QUOTES, 'UTF-8' );
		}

		/**
		 * Bank transfer details for an unpaid bank-transfer (bacs) order, from WooCommerce's own settings.
		 *
		 * @param WC_Order $order Order.
		 * @return array[] label, value
		 */
		public static function bank_rows( $order ) {
			if ( 'bacs' !== $order->get_payment_method() || ! $order->has_status( array( 'pending', 'on-hold' ) ) ) {
				return array();
			}
			$rows = array();
			foreach ( (array) get_option( 'woocommerce_bacs_accounts', array() ) as $account ) {
				foreach ( self::bank_fields() as $key => $label ) {
					if ( is_array( $account ) && ! empty( $account[ $key ] ) ) {
						$rows[] = array( $label, (string) $account[ $key ] );
					}
				}
			}
			return $rows;
		}

		/**
		 * Bank account field keys (WooCommerce bacs settings) => labels.
		 *
		 * @return array
		 */
		public static function bank_fields() {
			return array(
				'account_name'   => __( 'Account name', 'theme2exsel-core' ),
				'bank_name'      => __( 'Bank', 'theme2exsel-core' ),
				'account_number' => __( 'Account number', 'theme2exsel-core' ),
				'sort_code'      => __( 'Sort code', 'theme2exsel-core' ),
				'iban'           => __( 'IBAN', 'theme2exsel-core' ),
				'bic'            => __( 'BIC', 'theme2exsel-core' ),
			);
		}

		/* -------------------------------------------------------------- page */

		/**
		 * The full HTML document. Every dynamic value is escaped here.
		 *
		 * @param WC_Order $order Order.
		 * @return string
		 */
		public static function render( $order, $fresh = false ) {
			if ( ! $order instanceof WC_Order ) {
				return '';
			}
			if ( ! $fresh && self::is_numbered( $order ) ) {
				$issued = (string) $order->get_meta( self::META_COPY, true );
				if ( '' !== $issued ) {
					return $issued;
				}
			}
			$d = self::document_data( $order );
			ob_start();
			self::render_head( $d );
			self::render_header( $order, $d );
			self::render_parties( $order, $d );
			self::render_lines( $order, $d );
			self::render_payment( $order, $d );
			self::render_footer( $d );
			return (string) ob_get_clean();
		}

		/**
		 * Everything the document shows, computed once.
		 *
		 * @param WC_Order $order Order.
		 * @return array
		 */
		private static function document_data( $order ) {
			$rates    = self::rates( $order );
			$rows     = self::rows( $order, $rates );
			$net      = 0.0;
			foreach ( $rows as $row ) {
				$net += $row['net'];
			}
			$numbered = self::is_numbered( $order );
			$number   = (string) $order->get_meta( self::META_NUMBER, true );
			$inv_date = self::date_text( (string) $order->get_meta( self::META_DATE, true ) );
			$paid     = $order->get_date_paid();
			$cust_vat = trim( (string) $order->get_meta( '_billing_vat_number', true ) );
			return array(
				'seller'      => self::seller(),
				'currency'    => (string) $order->get_currency(),
				'numbered'    => $numbered,
				'number'      => $number,
				/* translators: %s: invoice label such as "VAT invoice" */
				'title'       => $numbered ? self::final_label() : sprintf( __( 'Pro forma invoice – not a %s', 'theme2exsel-core' ), strtolower( self::final_label() ) ),
				'rows'        => $rows,
				'summary'     => self::rate_summary( $order, $rows, $rates ),
				'net'         => $net,
				'paid'        => $paid,
				'created'     => self::date_text( $order->get_date_created() ),
				'inv_date'    => $inv_date,
				'supply_date' => $paid ? self::date_text( $paid ) : $inv_date,
				'po'          => trim( (string) $order->get_meta( '_billing_po_number', true ) ),
				'cust_vat'    => $cust_vat,
				'exempt'      => 'yes' === (string) $order->get_meta( 'is_vat_exempt', true ),
				'bank'        => $numbered ? array() : self::bank_rows( $order ),
				'status_name' => function_exists( 'wc_get_order_status_name' ) ? wc_get_order_status_name( $order->get_status() ) : $order->get_status(),
				/* translators: %s: order number */
				'doc_name'    => $numbered ? $number : sprintf( __( 'Pro forma %s', 'theme2exsel-core' ), $order->get_order_number() ),
				'refunded'    => (float) $order->get_total_refunded(),
				'deliver_to'  => $order->has_shipping_address() ? self::address_lines( $order, 'shipping' ) : self::address_lines( $order, 'billing' ),
			);
		}

		/**
		 * Document head, inline print styles (the page is standalone, so it prints the same everywhere) and toolbar.
		 *
		 * @param array $d Data.
		 */
		private static function render_head( $d ) {
			$accent = theme2exsel_core_orders_accent();
			$title  = $d['doc_name'] . ( '' !== $d['seller']['name'] ? ' – ' . $d['seller']['name'] : '' );
			?>
<!doctype html>
<html lang="<?php echo esc_attr( get_bloginfo( 'language' ) ); ?>">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title><?php echo esc_html( $title ); ?></title>
<style>
:root{--ink:#0f172a;--muted:#475569;--line:#cbd5e1;--soft:#f1f5f9;--brand:<?php echo esc_html( $accent ); ?>}
*{box-sizing:border-box}
body{margin:0;background:#e2e8f0;color:var(--ink);font:14px/1.45 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.sheet{max-width:210mm;margin:24px auto;background:#fff;padding:18mm 16mm;box-shadow:0 2px 12px rgba(15,23,42,.12)}
.bar{max-width:210mm;margin:16px auto 0;display:flex;gap:8px;justify-content:flex-end;padding:0 4px}
.bar button,.bar a{font:inherit;padding:8px 16px;border:1px solid var(--brand);background:var(--brand);color:#fff;border-radius:4px;cursor:pointer;text-decoration:none}
.bar a{background:#fff;color:var(--brand)}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:24px;border-bottom:2px solid var(--brand);padding-bottom:14px}
header img{width:220px;max-width:100%;height:auto}
h1{font-size:22px;margin:0 0 6px;color:var(--brand)}
.notice{margin:14px 0;padding:10px 12px;border:1px solid #f59e0b;background:#fffbeb;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:16px 0}
.grid h2{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:0 0 4px}
.grid p{margin:0 0 4px}
dl.meta{display:grid;grid-template-columns:auto 1fr;gap:2px 12px;margin:0}
dl.meta dt{color:var(--muted)}dl.meta dd{margin:0;font-weight:600}
table{width:100%;border-collapse:collapse;margin:12px 0}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:var(--soft);font-size:12px}
td.n,th.n{text-align:right;white-space:nowrap}
.totals{width:auto;margin-left:auto;min-width:300px}
.totals th{background:none;font-size:14px}
.totals tr.grand th,.totals tr.grand td{font-size:16px;border-top:2px solid var(--ink)}
.small{font-size:12px;color:var(--muted)}
h2.pay{font-size:15px;margin:16px 0 6px}
footer{margin-top:24px;padding-top:10px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);text-align:center}
@media (max-width:700px){.sheet{padding:16px;margin:8px}.grid{grid-template-columns:1fr}header{flex-direction:column}table{font-size:12px}}
@media print{@page{size:A4;margin:12mm}body{background:#fff}.bar{display:none}.sheet{margin:0;padding:0;box-shadow:none;max-width:none}tr{page-break-inside:avoid}}
</style>
</head>
<body>
<div class="bar"><a href="<?php echo esc_url( home_url( '/' ) ); ?>"><?php esc_html_e( 'Back to shop', 'theme2exsel-core' ); ?></a><button type="button" onclick="window.print()"><?php esc_html_e( 'Print / save as PDF', 'theme2exsel-core' ); ?></button></div>
<main class="sheet">
			<?php
		}

		/**
		 * Seller block and document facts.
		 *
		 * @param WC_Order $order Order.
		 * @param array    $d     Data.
		 */
		private static function render_header( $order, $d ) {
			$s = $d['seller'];
			?>
<header>
	<div>
		<?php if ( '' !== $s['logo'] ) : ?>
		<img src="<?php echo esc_url( $s['logo'] ); ?>" alt="<?php echo esc_attr( $s['name'] ); ?>">
		<?php endif; ?>
		<p><?php if ( '' !== $s['name'] ) : ?><strong><?php echo esc_html( $s['name'] ); ?></strong><?php endif; ?>
		<?php foreach ( $s['address'] as $line ) : ?><br><?php echo esc_html( $line ); ?><?php endforeach; ?></p>
		<?php
		$ids = array();
		if ( '' !== $s['vat_no'] ) {
			/* translators: %s: VAT number */
			$ids[] = sprintf( __( 'VAT %s', 'theme2exsel-core' ), $s['vat_no'] );
		}
		if ( '' !== $s['company_no'] ) {
			/* translators: %s: company registration number */
			$ids[] = sprintf( __( 'Company no. %s', 'theme2exsel-core' ), $s['company_no'] );
		}
		if ( $ids ) :
			?>
		<p class="small"><?php echo esc_html( implode( ' · ', $ids ) ); ?></p>
		<?php endif; ?>
	</div>
	<div>
		<h1><?php echo esc_html( $d['title'] ); ?></h1>
		<dl class="meta">
			<?php if ( $d['numbered'] ) : ?>
			<dt><?php esc_html_e( 'Invoice number', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $d['number'] ); ?></dd>
			<dt><?php esc_html_e( 'Invoice date', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $d['inv_date'] ); ?></dd>
			<dt><?php esc_html_e( 'Time of supply', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $d['supply_date'] ); ?></dd>
			<?php else : ?>
			<dt><?php esc_html_e( 'Status', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $d['status_name'] ); ?></dd>
			<?php endif; ?>
			<dt><?php esc_html_e( 'Order number', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $order->get_order_number() ); ?></dd>
			<dt><?php esc_html_e( 'Order date', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $d['created'] ); ?></dd>
			<?php if ( '' !== $d['po'] ) : ?>
			<dt><?php esc_html_e( 'PO number', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $d['po'] ); ?></dd>
			<?php endif; ?>
			<?php if ( '' !== $s['vat_no'] ) : ?>
			<dt><?php esc_html_e( 'Supplier VAT no.', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $s['vat_no'] ); ?></dd>
			<?php endif; ?>
			<dt><?php esc_html_e( 'Currency', 'theme2exsel-core' ); ?></dt><dd><?php echo esc_html( $d['currency'] ); ?></dd>
		</dl>
	</div>
</header>
			<?php if ( ! $d['numbered'] ) : ?>
<p class="notice">
				<?php
				/* translators: %s: invoice label such as "VAT invoice" */
				echo esc_html( sprintf( __( 'This is a pro forma invoice, not a %1$s, and cannot be used to reclaim VAT. Your %1$s is issued when payment is received.', 'theme2exsel-core' ), strtolower( self::final_label() ) ) );
				?>
</p>
				<?php
			endif;
		}

		/**
		 * Invoice to, deliver to, customer.
		 *
		 * @param WC_Order $order Order.
		 * @param array    $d     Data.
		 */
		private static function render_parties( $order, $d ) {
			?>
<section class="grid">
	<div>
		<h2><?php esc_html_e( 'Invoice to', 'theme2exsel-core' ); ?></h2>
		<p><?php echo implode( '<br>', array_map( 'esc_html', self::address_lines( $order, 'billing' ) ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- each line escaped. ?></p>
		<?php if ( '' !== $d['cust_vat'] ) : ?>
		<p><?php esc_html_e( 'VAT number:', 'theme2exsel-core' ); ?> <strong><?php echo esc_html( $d['cust_vat'] ); ?></strong></p>
		<?php endif; ?>
	</div>
	<div>
		<h2><?php esc_html_e( 'Deliver to', 'theme2exsel-core' ); ?></h2>
		<p><?php echo implode( '<br>', array_map( 'esc_html', $d['deliver_to'] ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- each line escaped. ?></p>
	</div>
	<div>
		<h2><?php esc_html_e( 'Customer', 'theme2exsel-core' ); ?></h2>
		<p><?php echo esc_html( trim( $order->get_billing_first_name() . ' ' . $order->get_billing_last_name() ) ); ?>
		<?php foreach ( array( $order->get_billing_company(), $order->get_billing_email(), $order->get_billing_phone() ) as $line ) : ?>
			<?php if ( '' !== (string) $line ) : ?><br><?php echo esc_html( $line ); ?><?php endif; ?>
		<?php endforeach; ?></p>
	</div>
</section>
			<?php
		}

		/**
		 * Lines and totals.
		 *
		 * @param WC_Order $order Order.
		 * @param array    $d     Data.
		 */
		private static function render_lines( $order, $d ) {
			$c = $d['currency'];
			?>
<table>
	<thead>
		<tr><th><?php esc_html_e( 'Description', 'theme2exsel-core' ); ?></th><th><?php esc_html_e( 'SKU', 'theme2exsel-core' ); ?></th><th class="n"><?php esc_html_e( 'Qty', 'theme2exsel-core' ); ?></th><th class="n"><?php esc_html_e( 'Unit price excl. VAT', 'theme2exsel-core' ); ?></th><th class="n"><?php esc_html_e( 'VAT rate', 'theme2exsel-core' ); ?></th><th class="n"><?php esc_html_e( 'Net', 'theme2exsel-core' ); ?></th><th class="n"><?php esc_html_e( 'VAT', 'theme2exsel-core' ); ?></th></tr>
	</thead>
	<tbody>
		<?php foreach ( $d['rows'] as $row ) : ?>
		<tr>
			<td><?php echo esc_html( $row['name'] ); ?></td>
			<td><?php echo esc_html( $row['sku'] ); ?></td>
			<td class="n"><?php echo esc_html( wc_format_decimal( $row['qty'], '', true ) ); ?></td>
			<td class="n"><?php echo self::money( $row['unit'], $c ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post. ?></td>
			<td class="n"><?php echo esc_html( $row['rate'] ); ?></td>
			<td class="n"><?php echo self::money( $row['net'], $c ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post. ?></td>
			<td class="n"><?php echo self::money( $row['vat'], $c ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post. ?></td>
		</tr>
		<?php endforeach; ?>
	</tbody>
</table>
			<?php if ( (float) $order->get_total_discount() > 0 ) : ?>
<p class="small">
				<?php
				/* translators: %s: discount amount */
				echo esc_html( sprintf( __( 'Prices above are after a discount of %s excl. VAT.', 'theme2exsel-core' ), self::money_text( $order->get_total_discount(), $c ) ) );
				?>
</p>
			<?php endif; ?>
<table class="totals">
	<tr><th><?php esc_html_e( 'Total excl. VAT', 'theme2exsel-core' ); ?></th><td class="n"><?php echo self::money( $d['net'], $c ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post. ?></td></tr>
			<?php foreach ( $d['summary'] as $line ) : ?>
	<tr><th>
				<?php
				/* translators: 1: tax rate percent, 2: net amount taxed at that rate */
				echo esc_html( sprintf( __( 'VAT %1$s%% on %2$s', 'theme2exsel-core' ), wc_format_decimal( $line['percent'], '', true ), self::money_text( $line['net'], $c ) ) );
				if ( '' !== $line['label'] ) {
					echo '<br><span class="small">' . esc_html( $line['label'] ) . '</span>';
				}
				?>
	</th><td class="n"><?php echo self::money( $line['vat'], $c ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post. ?></td></tr>
			<?php endforeach; ?>
	<tr><th><?php esc_html_e( 'Total VAT', 'theme2exsel-core' ); ?></th><td class="n"><?php echo self::money( $order->get_total_tax(), $c ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post. ?></td></tr>
	<tr class="grand"><th>
			<?php
			/* translators: %s: currency code */
			echo esc_html( sprintf( __( 'Total incl. VAT (%s)', 'theme2exsel-core' ), $c ) );
			?>
	</th><td class="n"><strong><?php echo self::money( $order->get_total(), $c ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post. ?></strong></td></tr>
			<?php if ( $d['refunded'] > 0 ) : ?>
	<tr><th><?php esc_html_e( 'Refunded (see credit note)', 'theme2exsel-core' ); ?></th><td class="n">&minus;<?php echo self::money( $d['refunded'], $c ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post. ?></td></tr>
			<?php endif; ?>
</table>
			<?php if ( $d['exempt'] && '' !== $d['cust_vat'] ) : ?>
<p><?php esc_html_e( 'No VAT has been charged on this order. Where the reverse-charge rules apply, the customer accounts for the VAT.', 'theme2exsel-core' ); ?></p>
				<?php
			endif;
		}

		/**
		 * Paid line, how-to-pay block or no-payment-due line.
		 *
		 * @param WC_Order $order Order.
		 * @param array    $d     Data.
		 */
		private static function render_payment( $order, $d ) {
			if ( $d['numbered'] ) {
				$text = $d['paid']
					/* translators: %s: payment date */
					? sprintf( __( 'Paid on %s.', 'theme2exsel-core' ), self::date_text( $d['paid'] ) )
					: __( 'Paid.', 'theme2exsel-core' );
				if ( $order->get_payment_method_title() ) {
					/* translators: %s: payment method */
					$text .= ' ' . sprintf( __( 'Payment method: %s.', 'theme2exsel-core' ), $order->get_payment_method_title() );
				}
				echo '<p class="small">' . esc_html( $text . ' ' . __( 'Thank you for your order.', 'theme2exsel-core' ) ) . '</p>';
				return;
			}
			if ( ! $order->has_status( array( 'pending', 'on-hold' ) ) ) {
				/* translators: %s: order status */
				echo '<p class="small">' . esc_html( sprintf( __( 'Order status: %s. No payment is due on this document.', 'theme2exsel-core' ), $d['status_name'] ) ) . '</p>';
				return;
			}
			echo '<section><h2 class="pay">' . esc_html__( 'How to pay', 'theme2exsel-core' ) . '</h2>';
			if ( $d['bank'] ) {
				echo '<dl class="meta">';
				foreach ( $d['bank'] as $pair ) {
					echo '<dt>' . esc_html( $pair[0] ) . '</dt><dd>' . esc_html( $pair[1] ) . '</dd>';
				}
				echo '</dl>';
			}
			echo '<p>' . wp_kses_post(
				sprintf(
					/* translators: 1: order total, 2: order number */
					__( 'Pay %1$s and quote your order number %2$s as the payment reference. We dispatch once the payment has cleared.', 'theme2exsel-core' ),
					'<strong>' . self::money( $order->get_total(), $d['currency'] ) . '</strong>',
					'<strong>' . esc_html( $order->get_order_number() ) . '</strong>'
				)
			) . '</p></section>';
		}

		/**
		 * Footer text from the settings plus the seller's contact line.
		 *
		 * @param array $d Data.
		 */
		private static function render_footer( $d ) {
			$s     = $d['seller'];
			$parts = array_filter(
				array(
					$s['name'],
					implode( ', ', $s['address'] ),
					'' !== $s['company_no'] ? sprintf( /* translators: %s: company number */ __( 'Company no. %s', 'theme2exsel-core' ), $s['company_no'] ) : '',
					'' !== $s['vat_no'] ? sprintf( /* translators: %s: VAT number */ __( 'VAT %s', 'theme2exsel-core' ), $s['vat_no'] ) : '',
					$s['email'],
					$s['phone'],
					(string) preg_replace( '#^https?://#', '', untrailingslashit( $s['web'] ) ),
				),
				'strlen'
			);
			$extra = trim( (string) theme2exsel_core_get( 'invoices', 'footer', '' ) );
			echo '<footer>';
			if ( '' !== $extra ) {
				echo '<p>' . nl2br( esc_html( $extra ) ) . '</p>';
			}
			echo esc_html( implode( ' · ', $parts ) ) . '</footer></main></body></html>';
		}

		/* -------------------------------------------------------------- links */

		/**
		 * My account orders list: an invoice action per order.
		 *
		 * @param array    $actions Actions.
		 * @param WC_Order $order   Order.
		 * @return array
		 */
		public static function my_orders_action( $actions, $order ) {
			// A single order (thank-you or view-order page) already has the "View / print" button under its table,
			// so the actions row would show the same invoice twice. The orders list keeps it.
			$single = function_exists( 'is_wc_endpoint_url' ) && ( is_wc_endpoint_url( 'order-received' ) || is_wc_endpoint_url( 'view-order' ) );
			if ( is_array( $actions ) && ! $single && self::linkable( $order ) ) {
				$actions['t2xc-invoice'] = array(
					'url'  => self::url( $order ),
					'name' => self::label( $order ),
				);
			}
			return $actions;
		}

		/**
		 * View-order and thank-you pages both render the order details table.
		 *
		 * @param WC_Order $order Order.
		 */
		public static function order_page_link( $order ) {
			if ( ! self::linkable( $order ) ) {
				return;
			}
			printf(
				'<p class="t2xc-invoice-link"><a class="button btn btn--secondary" href="%1$s" target="_blank" rel="noopener">%2$s</a></p>',
				esc_url( self::url( $order ) ),
				/* translators: %s: document label such as "pro forma invoice" */
				esc_html( sprintf( __( 'View / print %s', 'theme2exsel-core' ), strtolower( self::label( $order ) ) ) )
			);
		}

		/**
		 * Customer on-hold / processing / completed emails only; never the admin copy.
		 *
		 * @param WC_Order $order         Order.
		 * @param bool     $sent_to_admin Admin copy.
		 * @param bool     $plain_text    Plain text.
		 * @param WC_Email $email         Email.
		 * @param string   $phase         primary|fallback.
		 */
		public static function email_link( $order, $sent_to_admin = false, $plain_text = false, $email = null, $phase = 'primary' ) {
			if ( $sent_to_admin || ! self::linkable( $order ) ) {
				return;
			}
			$allowed = array( 'customer_on_hold_order', 'customer_processing_order', 'customer_completed_order', 'customer_invoice' );
			if ( ! is_object( $email ) || ! isset( $email->id ) || ! in_array( $email->id, $allowed, true ) ) {
				return;
			}
			if ( ! theme2exsel_core_orders_email_slot( 'invoice', $email, $order, $phase ) ) {
				return;
			}
			$label = self::label( $order );
			$url   = self::url( $order );
			if ( $plain_text ) {
				// phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- text/plain email body: no HTML context, and esc_url_raw() strips unsafe protocols.
				echo "\n" . esc_html( $label ) . ': ' . esc_url_raw( $url ) . "\n";
				return;
			}
			printf(
				'<p class="t2xc-invoice-link" style="margin:16px 0;"><a href="%1$s" style="color:%3$s;font-weight:bold;">%2$s</a></p>',
				esc_url( $url ),
				/* translators: %s: document label such as "VAT invoice" */
				esc_html( sprintf( __( 'View or print your %s', 'theme2exsel-core' ), strtolower( $label ) ) ),
				esc_attr( theme2exsel_core_orders_accent() )
			);
		}

		/**
		 * Prints the email link only when after_order_table did not already print it for this email and order.
		 *
		 * @param WC_Order $order         Order.
		 * @param bool     $sent_to_admin Admin copy.
		 * @param bool     $plain_text    Plain text.
		 * @param WC_Email $email         Email.
		 */
		public static function email_link_fallback( $order, $sent_to_admin = false, $plain_text = false, $email = null ) {
			self::email_link( $order, $sent_to_admin, $plain_text, $email, 'fallback' );
		}

		/**
		 * Admin order screen: the invoice link and state.
		 *
		 * @param WC_Order $order Order.
		 */
		public static function admin_link( $order ) {
			if ( ! $order instanceof WC_Order || 'shop_order' !== $order->get_type() ) {
				return;
			}
			$number = (string) $order->get_meta( self::META_NUMBER, true );
			if ( '' !== $number ) {
				$text = self::final_label() . ' ' . $number;
			} elseif ( self::is_paid( $order ) ) {
				/* translators: %s: invoice label */
				$text = sprintf( __( '%s (number assigned when opened)', 'theme2exsel-core' ), self::final_label() );
			} else {
				/* translators: %s: invoice label */
				$text = sprintf( __( 'Pro forma invoice (%s issued when paid)', 'theme2exsel-core' ), strtolower( self::final_label() ) );
			}
			printf(
				'<p class="form-field form-field-wide t2xc-invoice-admin"><strong>%1$s</strong> <a href="%2$s" target="_blank" rel="noopener">%3$s</a></p>',
				esc_html__( 'Invoice:', 'theme2exsel-core' ),
				esc_url( self::url( $order ) ),
				esc_html( $text )
			);
		}
	}

	Theme2exsel_Core_Invoices::boot();
}

/* ================================================================================================
 * Shipment tracking
 * ============================================================================================= */

if ( theme2exsel_core_enabled( 'tracking' ) && ! function_exists( 'theme2exsel_core_tracking_carriers' ) ) {

	/*
	 * Storage: the order meta `_wc_shipment_tracking_items`, in the WooCommerce Shipment Tracking item shape, so
	 * the Shipment Tracking extension and anything that reads it see the same rows. Rows written by other tools
	 * are shown and kept; staff remove a row only by ticking it.
	 */

	/**
	 * Carriers from the settings: name => URL template with %s for the number. Lines that do not parse are skipped.
	 *
	 * @return array<string,string>
	 */
	function theme2exsel_core_tracking_carriers() {
		$out = array();
		foreach ( theme2exsel_core_lines( 'tracking', 'carriers' ) as $line ) {
			$parts = array_map( 'trim', explode( '|', $line, 2 ) );
			$name  = sanitize_text_field( $parts[0] );
			$url   = $parts[1] ?? '';
			if ( '' === $name || false === strpos( $url, '%s' ) || ! theme2exsel_core_tracking_url_ok( str_replace( '%s', 'X', $url ) ) ) {
				continue;
			}
			$out[ $name ] = $url;
		}
		return $out;
	}

	/**
	 * An absolute http(s) URL with a host. No DNS lookup (wp_http_validate_url resolves hosts).
	 *
	 * @param string $url URL.
	 * @return bool
	 */
	function theme2exsel_core_tracking_url_ok( $url ) {
		$parts = wp_parse_url( (string) $url );
		return is_array( $parts ) && in_array( strtolower( (string) ( $parts['scheme'] ?? '' ) ), array( 'http', 'https' ), true ) && '' !== (string) ( $parts['host'] ?? '' );
	}

	/**
	 * The tracking link for a number. str_replace, not sprintf: a template may hold other % signs.
	 *
	 * @param string $template URL template.
	 * @param string $number   Tracking number.
	 * @return string
	 */
	function theme2exsel_core_tracking_link( $template, $number ) {
		return '' === $template ? '' : str_replace( '%s', rawurlencode( (string) $number ), (string) $template );
	}

	/**
	 * One stable id per tracking row, used both to display its Remove box and to remove it (Codex r12 Z13): the
	 * stored tracking_id, or for an imported row without one, a hash of its carrier and number.
	 *
	 * @param array $item Stored tracking item.
	 * @return string
	 */
	function theme2exsel_core_tracking_item_id( $item ) {
		$id = trim( (string) ( $item['tracking_id'] ?? '' ) );
		if ( '' !== $id ) {
			return $id;
		}
		$carrier = trim( (string) ( $item['custom_tracking_provider'] ?? '' ) );
		$carrier = '' !== $carrier ? $carrier : trim( (string) ( $item['tracking_provider'] ?? '' ) );
		return md5( $carrier . '|' . strtoupper( trim( (string) ( $item['tracking_number'] ?? '' ) ) ) );
	}

	/**
	 * Splits what staff typed into clean, unique numbers (upper case letters, digits and dashes, 6-40 long,
	 * at most 10). Returns array( numbers, rejected ). Anything else is rejected, never stored.
	 *
	 * @param string $raw Raw input.
	 * @return array
	 */
	function theme2exsel_core_tracking_parse( $raw ) {
		$numbers  = array();
		$rejected = array();
		foreach ( preg_split( '/[\s,;]+/', strtoupper( trim( (string) $raw ) ) ) as $token ) {
			if ( '' === $token ) {
				continue;
			}
			if ( 1 !== preg_match( '/^[A-Z0-9][A-Z0-9-]{5,39}$/', $token ) ) {
				$rejected[] = $token;
				continue;
			}
			$numbers[ $token ] = true;
		}
		$numbers = array_map( 'strval', array_keys( $numbers ) ); // PHP turns an all-digit key into an int.
		if ( count( $numbers ) > 10 ) {
			$rejected = array_merge( $rejected, array_slice( $numbers, 10 ) );
			$numbers  = array_slice( $numbers, 0, 10 );
		}
		return array( $numbers, $rejected );
	}

	/**
	 * The well-formed tracking rows stored on the order.
	 *
	 * @param WC_Order $order Order.
	 * @return array[]
	 */
	function theme2exsel_core_tracking_items( $order ) {
		if ( ! is_object( $order ) || ! method_exists( $order, 'get_meta' ) ) {
			return array();
		}
		$items = $order->get_meta( '_wc_shipment_tracking_items', true );
		return is_array( $items ) ? array_values( array_filter( $items, 'is_array' ) ) : array();
	}

	/**
	 * Display rows: carrier, number, link. Rows without a number are skipped.
	 *
	 * @param WC_Order $order Order.
	 * @return array[] carrier, number, url, id
	 */
	function theme2exsel_core_tracking_rows( $order ) {
		$carriers = theme2exsel_core_tracking_carriers();
		$rows     = array();
		foreach ( theme2exsel_core_tracking_items( $order ) as $item ) {
			$number = strtoupper( trim( (string) ( $item['tracking_number'] ?? '' ) ) );
			if ( '' === $number ) {
				continue;
			}
			$carrier = trim( (string) ( $item['custom_tracking_provider'] ?? '' ) );
			$carrier = '' !== $carrier ? $carrier : trim( (string) ( $item['tracking_provider'] ?? '' ) );
			$url     = (string) ( $item['custom_tracking_link'] ?? '' );
			if ( '' === $url && isset( $carriers[ $carrier ] ) ) {
				$url = theme2exsel_core_tracking_link( $carriers[ $carrier ], $number );
			}
			$rows[] = array(
				'carrier' => $carrier,
				'number'  => $number,
				'url'     => theme2exsel_core_tracking_url_ok( $url ) ? $url : '',
				'id'      => theme2exsel_core_tracking_item_id( $item ),
			);
		}
		return $rows;
	}

	/**
	 * Order screen: the stored numbers (each removable) and a box to add numbers for one carrier. Inside the order
	 * form, so "Update" saves it.
	 *
	 * @param WC_Order $order Order.
	 */
	function theme2exsel_core_tracking_admin_field( $order ) {
		if ( ! is_object( $order ) || ! method_exists( $order, 'get_meta' ) || ! current_user_can( 'manage_woocommerce' ) ) {
			return;
		}
		$carriers = theme2exsel_core_tracking_carriers();
		echo '<div class="form-field form-field-wide t2xc-tracking-admin"><h3>' . esc_html__( 'Shipment tracking', 'theme2exsel-core' ) . '</h3>';
		wp_nonce_field( 't2xc_tracking_save', 't2xc_tracking_nonce' );
		foreach ( theme2exsel_core_tracking_rows( $order ) as $row ) {
			echo '<p class="t2xc-tracking-admin__row"><label><input type="checkbox" name="t2xc_tracking_remove[]" value="' . esc_attr( $row['id'] ) . '"> ' . esc_html__( 'Remove', 'theme2exsel-core' ) . '</label> ';
			echo esc_html( '' !== $row['carrier'] ? $row['carrier'] . ': ' : '' );
			echo '' !== $row['url']
				? '<a href="' . esc_url( $row['url'] ) . '" target="_blank" rel="noopener">' . esc_html( $row['number'] ) . '</a>'
				: esc_html( $row['number'] );
			echo '</p>';
		}
		if ( ! $carriers ) {
			echo '<p class="description">' . esc_html__( 'Add carriers under WooCommerce > theme2exsel > Shipment tracking to record tracking numbers.', 'theme2exsel-core' ) . '</p></div>';
			return;
		}
		echo '<p><label for="t2xc_tracking_carrier">' . esc_html__( 'Carrier', 'theme2exsel-core' ) . '</label><select id="t2xc_tracking_carrier" name="t2xc_tracking_carrier">';
		foreach ( array_keys( $carriers ) as $name ) {
			echo '<option value="' . esc_attr( $name ) . '">' . esc_html( $name ) . '</option>';
		}
		echo '</select></p>';
		echo '<p><label for="t2xc_tracking_numbers">' . esc_html__( 'New tracking numbers (one per line)', 'theme2exsel-core' ) . '</label>';
		echo '<textarea id="t2xc_tracking_numbers" name="t2xc_tracking_numbers" rows="2"></textarea></p>';
		if ( theme2exsel_core_get( 'tracking', 'notify', true ) ) {
			echo '<p><label><input type="checkbox" name="t2xc_tracking_notify" value="1" checked="checked"> ' . esc_html__( 'Email new tracking numbers to the customer', 'theme2exsel-core' ) . '</label></p>';
		}
		echo '</div>';
	}
	add_action( 'woocommerce_admin_order_data_after_shipping_address', 'theme2exsel_core_tracking_admin_field', 20, 1 );

	/**
	 * Saves the tracking box. Runs after WooCommerce saved the order (priority 40).
	 *
	 * @param int $order_id Order id.
	 */
	function theme2exsel_core_tracking_save( $order_id ) {
		if ( ! isset( $_POST['t2xc_tracking_nonce'] ) || ! current_user_can( 'manage_woocommerce' ) ) {
			return;
		}
		if ( ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['t2xc_tracking_nonce'] ) ), 't2xc_tracking_save' ) ) {
			return;
		}
		$order = function_exists( 'wc_get_order' ) ? wc_get_order( $order_id ) : false;
		if ( ! $order ) {
			return;
		}
		$carriers = theme2exsel_core_tracking_carriers();
		$carrier  = isset( $_POST['t2xc_tracking_carrier'] ) ? sanitize_text_field( wp_unslash( $_POST['t2xc_tracking_carrier'] ) ) : '';
		$remove   = isset( $_POST['t2xc_tracking_remove'] ) ? array_map( 'sanitize_text_field', (array) wp_unslash( $_POST['t2xc_tracking_remove'] ) ) : array();
		$raw      = isset( $_POST['t2xc_tracking_numbers'] ) ? sanitize_textarea_field( wp_unslash( $_POST['t2xc_tracking_numbers'] ) ) : '';
		$notify   = ! empty( $_POST['t2xc_tracking_notify'] ) && theme2exsel_core_get( 'tracking', 'notify', true );

		list( $numbers, $rejected ) = theme2exsel_core_tracking_parse( $raw );
		if ( $numbers && ! isset( $carriers[ $carrier ] ) ) {
			$rejected = array_merge( $rejected, $numbers );
			$numbers  = array();
		}
		$existing = theme2exsel_core_tracking_items( $order );
		list( $items, $added ) = theme2exsel_core_tracking_merge( $existing, $remove, $numbers, $carrier, $carriers[ $carrier ] ?? '', time() );

		if ( $items !== $existing ) {
			if ( array() === $items ) {
				$order->delete_meta_data( '_wc_shipment_tracking_items' );
			} else {
				$order->update_meta_data( '_wc_shipment_tracking_items', $items );
			}
			$order->save();
		}
		if ( $rejected ) {
			/* translators: %s: list of rejected tracking numbers */
			$order->add_order_note( sprintf( __( 'Tracking not saved (needs a carrier and 6-40 letters, digits or dashes, at most 10 numbers): %s', 'theme2exsel-core' ), implode( ', ', $rejected ) ) );
		}
		if ( $added && $notify ) {
			// A customer note: WooCommerce sends it as its "customer note" email.
			$order->add_order_note( theme2exsel_core_tracking_note_text( $carrier, $added, $carriers[ $carrier ] ?? '' ), 1, true );
		}
	}
	add_action( 'woocommerce_process_shop_order_meta', 'theme2exsel_core_tracking_save', 50, 1 );

	/**
	 * The new item list: ticked rows removed, rows of other tools kept as they are, a number already stored
	 * (under any carrier) never duplicated. Returns array( items, added numbers ).
	 *
	 * @param array  $existing Stored items.
	 * @param array  $remove   Tracking ids to remove.
	 * @param array  $numbers  New numbers.
	 * @param string $carrier  Carrier name.
	 * @param string $template URL template.
	 * @param int    $now      Timestamp.
	 * @return array
	 */
	function theme2exsel_core_tracking_merge( array $existing, array $remove, array $numbers, $carrier, $template, $now ) {
		$items = array();
		$known = array();
		foreach ( $existing as $item ) {
			if ( ! is_array( $item ) ) {
				continue;
			}
			$number = strtoupper( trim( (string) ( $item['tracking_number'] ?? '' ) ) );
			$id     = theme2exsel_core_tracking_item_id( $item );
			if ( in_array( $id, $remove, true ) ) {
				continue;
			}
			$items[] = $item;
			if ( '' !== $number ) {
				$known[ $number ] = true;
			}
		}
		$added = array();
		foreach ( $numbers as $number ) {
			if ( isset( $known[ $number ] ) ) {
				continue;
			}
			$items[]          = array(
				'tracking_provider'        => '',
				'custom_tracking_provider' => (string) $carrier,
				'custom_tracking_link'     => theme2exsel_core_tracking_link( $template, $number ),
				'tracking_number'          => $number,
				'date_shipped'             => (int) $now,
				'tracking_id'              => md5( $number . '|' . (int) $now ),
			);
			$known[ $number ] = true;
			$added[]          = $number;
		}
		return array( $items, $added );
	}

	/**
	 * The customer note for newly added numbers.
	 *
	 * @param string $carrier  Carrier.
	 * @param array  $added    Numbers.
	 * @param string $template URL template.
	 * @return string
	 */
	function theme2exsel_core_tracking_note_text( $carrier, array $added, $template ) {
		$lines = array();
		foreach ( $added as $number ) {
			$link    = theme2exsel_core_tracking_link( $template, $number );
			$lines[] = $number . ( '' !== $link ? ' - ' . $link : '' );
		}
		$head = 1 === count( $added )
			/* translators: %s: carrier name */
			? sprintf( __( 'Your order is on its way with %s. Tracking number:', 'theme2exsel-core' ), $carrier )
			/* translators: 1: carrier name, 2: number of parcels */
			: sprintf( __( 'Your order is on its way with %1$s in %2$d parcels. Tracking numbers:', 'theme2exsel-core' ), $carrier, count( $added ) );
		return $head . "\n" . implode( "\n", $lines );
	}

	/**
	 * The tracking list as HTML (customer views and emails).
	 *
	 * @param WC_Order $order  Order.
	 * @param bool     $inline Inline styles for email.
	 * @return string
	 */
	function theme2exsel_core_tracking_html( $order, $inline = false ) {
		$rows = theme2exsel_core_tracking_rows( $order );
		if ( ! $rows ) {
			return '';
		}
		$link_style = $inline ? ' style="color:' . esc_attr( theme2exsel_core_orders_accent() ) . ';font-weight:bold;"' : '';
		$html       = '<section class="t2xc-tracking"' . ( $inline ? ' style="margin:16px 0;"' : '' ) . '><h2>' . esc_html__( 'Shipment tracking', 'theme2exsel-core' ) . '</h2><ul>';
		foreach ( $rows as $row ) {
			$label = ( '' !== $row['carrier'] ? $row['carrier'] . ': ' : '' );
			$html .= '<li>' . esc_html( $label ) . ( '' !== $row['url']
				? '<a href="' . esc_url( $row['url'] ) . '" target="_blank" rel="noopener"' . $link_style . '>' . esc_html( $row['number'] ) . '</a>'
				: esc_html( $row['number'] ) ) . '</li>';
		}
		return $html . '</ul></section>';
	}

	/**
	 * Customer view (order received, My account order).
	 *
	 * @param WC_Order $order Order.
	 */
	function theme2exsel_core_tracking_customer_view( $order ) {
		echo theme2exsel_core_tracking_html( $order ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- built from escaped parts.
	}
	add_action( 'woocommerce_order_details_after_order_table', 'theme2exsel_core_tracking_customer_view', 15, 1 );

	/**
	 * Completed-order email (customer copy).
	 *
	 * @param WC_Order $order         Order.
	 * @param bool     $sent_to_admin Admin copy.
	 * @param bool     $plain_text    Plain text.
	 * @param WC_Email $email         Email.
	 * @param string   $phase         primary|fallback.
	 */
	function theme2exsel_core_tracking_email( $order, $sent_to_admin = false, $plain_text = false, $email = null, $phase = 'primary' ) {
		if ( $sent_to_admin || ! is_object( $email ) || 'customer_completed_order' !== ( $email->id ?? '' ) ) {
			return;
		}
		$rows = theme2exsel_core_tracking_rows( $order );
		if ( ! $rows || ! theme2exsel_core_orders_email_slot( 'tracking', $email, $order, $phase ) ) {
			return;
		}
		if ( $plain_text ) {
			echo "\n" . esc_html__( 'Shipment tracking', 'theme2exsel-core' ) . "\n";
			foreach ( $rows as $row ) {
				// phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- text/plain email body: no HTML context, and esc_url_raw() strips unsafe protocols.
				echo esc_html( ( '' !== $row['carrier'] ? $row['carrier'] . ': ' : '' ) . $row['number'] ) . ( '' !== $row['url'] ? ' - ' . esc_url_raw( $row['url'] ) : '' ) . "\n";
			}
			return;
		}
		echo '<div class="t2xc-tracking-link">' . theme2exsel_core_tracking_html( $order, true ) . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- built from escaped parts.
	}
	add_action( 'woocommerce_email_after_order_table', 'theme2exsel_core_tracking_email', 25, 4 );
	add_action(
		'woocommerce_email_customer_details',
		static function ( $order, $sent_to_admin = false, $plain_text = false, $email = null ) {
			theme2exsel_core_tracking_email( $order, $sent_to_admin, $plain_text, $email, 'fallback' );
		},
		35,
		4
	);
}

/* ================================================================================================
 * Order email notes (+ Email Template Customizer markers)
 * ============================================================================================= */

if ( theme2exsel_core_enabled( 'order_notes' ) && ! function_exists( 'theme2exsel_core_order_line_notes' ) ) {

	/**
	 * The product's minimum order: the theme's MOQ field (ff_moq) or the Min/Max Quantities rule, whichever is larger.
	 *
	 * @param WC_Product|null $product Product.
	 * @return int
	 */
	function theme2exsel_core_order_notes_moq( $product ) {
		if ( ! $product instanceof WC_Product ) {
			return 0;
		}
		$moq = absint( $product->get_meta( 'ff_moq', true ) );
		$mmq = 'yes' === (string) $product->get_meta( 'min_max_rules', true ) ? absint( $product->get_meta( 'minimum_allowed_quantity', true ) ) : 0;
		return max( $moq, $mmq );
	}

	/**
	 * The notes for one order line. The delivery note goes on the first line only, and only when the order
	 * needs delivery but carries no shipping method (delivery priced by quote).
	 *
	 * @param WC_Order_Item $item  Item.
	 * @param WC_Order      $order Order.
	 * @return string[]
	 */
	function theme2exsel_core_order_line_notes( $item, $order ) {
		if ( ! $item instanceof WC_Order_Item_Product || ! $order instanceof WC_Order ) {
			return array();
		}
		$notes   = array();
		$product = $item->get_product();
		$moq     = theme2exsel_core_order_notes_moq( $product );
		if ( $moq > 1 ) {
			/* translators: %s: quantity */
			$notes[] = sprintf( __( 'Minimum order: %s units.', 'theme2exsel-core' ), number_format_i18n( $moq ) );
		}
		$items = $order->get_items();
		if ( $items && (int) array_key_first( $items ) === (int) $item->get_id() && ! $order->get_shipping_method() && theme2exsel_core_order_needs_delivery( $order ) ) {
			$notes[] = __( 'Delivery is priced by quote. We will confirm the delivered price before dispatch.', 'theme2exsel-core' );
		}
		return (array) apply_filters( 'theme2exsel_core_order_line_notes', $notes, $item, $order );
	}

	/**
	 * Whether any line of the order is a physical product.
	 *
	 * @param WC_Order $order Order.
	 * @return bool
	 */
	function theme2exsel_core_order_needs_delivery( $order ) {
		foreach ( $order->get_items() as $item ) {
			$product = $item instanceof WC_Order_Item_Product ? $item->get_product() : null;
			if ( $product && $product->needs_shipping() ) {
				return true;
			}
		}
		return false;
	}

	/**
	 * Prints the notes. woocommerce_order_item_meta_end is called by the core order tables (emails and the account
	 * order view) and by both Email Template Customizer order-item styles.
	 *
	 * @param int           $item_id    Item id.
	 * @param WC_Order_Item $item       Item.
	 * @param WC_Order      $order      Order.
	 * @param bool          $plain_text Plain text.
	 */
	function theme2exsel_core_order_line_notes_output( $item_id, $item, $order, $plain_text = false ) {
		foreach ( theme2exsel_core_order_line_notes( $item, $order ) as $note ) {
			if ( $plain_text ) {
				echo "\n" . esc_html( $note );
			} else {
				echo '<br><small class="t2xc-email-note">' . esc_html( $note ) . '</small>';
			}
		}
	}
	add_action( 'woocommerce_order_item_meta_end', 'theme2exsel_core_order_line_notes_output', 20, 4 );

	/**
	 * Whether Email Template Customizer for WooCommerce is active.
	 *
	 * @return bool
	 */
	function theme2exsel_core_etc_active() {
		return defined( 'VIWEC_VER' ) || post_type_exists( 'viwec_template' );
	}

	/**
	 * Inline style fragments shared by the blocks, so every email client shows the same thing.
	 *
	 * @param string $key font|body.
	 * @return string
	 */
	function theme2exsel_core_email_style( $key ) {
		$styles = array(
			'font' => 'font-family:Helvetica,Arial,sans-serif;',
			'body' => 'margin:0;font-size:15px;line-height:24px;color:#334155;',
		);
		return $styles[ $key ] ?? '';
	}

	/**
	 * Order tracker: Order placed, Payment received, Dispatched, Delivered.
	 *
	 * @param string $email_id Email id.
	 * @return string
	 */
	function theme2exsel_core_email_progress_html( $email_id ) {
		$done_by_email = array(
			'customer_on_hold_order'    => 1,
			'customer_processing_order' => 2,
			'customer_completed_order'  => 3,
		);
		if ( ! isset( $done_by_email[ $email_id ] ) ) {
			return '';
		}
		$accent = theme2exsel_core_orders_accent();
		$done   = $done_by_email[ $email_id ];
		$steps  = array( __( 'Order placed', 'theme2exsel-core' ), __( 'Payment received', 'theme2exsel-core' ), __( 'Dispatched', 'theme2exsel-core' ), __( 'Delivered', 'theme2exsel-core' ) );
		$cells  = '';
		foreach ( $steps as $i => $label ) {
			$n       = $i + 1;
			$is_done = $n <= $done;
			$is_next = $n === $done + 1;
			// Future steps: #475569 on #e2e8f0 keeps 12px labels readable (6.2:1).
			$dot_bg = $is_done ? $accent : ( $is_next ? '#ffffff' : '#e2e8f0' );
			$dot_bd = $is_done || $is_next ? $accent : '#e2e8f0';
			$dot_tx = $is_done ? '#ffffff' : ( $is_next ? $accent : '#475569' );
			$text   = $is_done || $is_next ? '#0f172a' : '#475569';
			$mark   = $is_done ? '&#10003;' : (string) $n;
			$cells .= '<td align="center" valign="top" width="25%" style="' . theme2exsel_core_email_style( 'font' ) . 'padding:0 4px;">'
				. '<div style="width:28px;height:28px;line-height:28px;margin:0 auto;border-radius:14px;background:' . esc_attr( $dot_bg ) . ';border:2px solid ' . esc_attr( $dot_bd ) . ';color:' . esc_attr( $dot_tx ) . ';font-size:14px;font-weight:700;text-align:center;">' . $mark . '</div>'
				. '<div style="margin-top:6px;font-size:12px;line-height:16px;color:' . esc_attr( $text ) . ';' . ( $is_next ? 'font-weight:700;' : '' ) . '">' . esc_html( $label ) . '</div></td>';
		}
		return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:26px 0 0;border-collapse:collapse;"><tr>' . $cells . '</tr></table>';
	}

	/**
	 * Bank details for an order waiting on a bank transfer (templates that do not print WooCommerce's own block).
	 * Each account is its own set of rows, so fields from one account never mix with another's.
	 *
	 * @param WC_Order|null $order Order.
	 * @return string
	 */
	function theme2exsel_core_email_bank_html( $order ) {
		if ( ! $order instanceof WC_Order || 'bacs' !== $order->get_payment_method() || ! $order->has_status( 'on-hold' ) ) {
			return '';
		}
		$fields = array(
			'account_name'   => __( 'Account name', 'theme2exsel-core' ),
			'bank_name'      => __( 'Bank', 'theme2exsel-core' ),
			'account_number' => __( 'Account number', 'theme2exsel-core' ),
			'sort_code'      => __( 'Sort code', 'theme2exsel-core' ),
			'iban'           => __( 'IBAN', 'theme2exsel-core' ),
			'bic'            => __( 'BIC', 'theme2exsel-core' ),
		);
		$accounts = array();
		foreach ( (array) get_option( 'woocommerce_bacs_accounts', array() ) as $account ) {
			$rows = array();
			foreach ( $fields as $key => $label ) {
				if ( is_array( $account ) && ! empty( $account[ $key ] ) ) {
					$rows[ $label ] = esc_html( $account[ $key ] );
				}
			}
			if ( $rows ) {
				$accounts[] = $rows;
			}
		}
		if ( ! $accounts ) {
			return '';
		}
		$font  = theme2exsel_core_email_style( 'font' );
		$table = static function ( $rows ) use ( $font ) {
			$html = '';
			foreach ( $rows as $label => $value ) {
				$html .= '<tr><td style="' . $font . 'padding:5px 12px 5px 0;font-size:14px;line-height:20px;color:#64748b;white-space:nowrap;vertical-align:top;">' . esc_html( $label ) . '</td>'
					. '<td style="' . $font . 'padding:5px 0;font-size:15px;line-height:20px;color:#0f172a;font-weight:700;">' . $value . '</td></tr>';
			}
			return '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;margin:0 0 6px;">' . $html . '</table>';
		};
		$body = $table(
			array(
				__( 'Amount to pay', 'theme2exsel-core' )     => wp_kses_post( $order->get_formatted_order_total() ),
				__( 'Payment reference', 'theme2exsel-core' ) => esc_html( $order->get_order_number() ),
			)
		);
		foreach ( $accounts as $n => $rows ) {
			if ( count( $accounts ) > 1 ) {
				/* translators: %d: account number in the list */
				$body .= '<p style="' . $font . 'margin:10px 0 2px;font-size:13px;line-height:18px;font-weight:700;">' . esc_html( sprintf( __( 'Account %d', 'theme2exsel-core' ), $n + 1 ) ) . '</p>';
			}
			$body .= $table( $rows );
		}
		return '<div style="' . $font . 'margin:22px 0 0;padding:18px 20px;background:#ffffff;border:2px solid ' . esc_attr( theme2exsel_core_orders_accent() ) . ';border-radius:8px;text-align:left;">'
			. '<p style="margin:0 0 4px;font-size:17px;line-height:22px;font-weight:700;color:#0f172a;">' . esc_html__( 'Pay by bank transfer', 'theme2exsel-core' ) . '</p>'
			. '<p style="margin:0 0 10px;font-size:14px;line-height:20px;color:#334155;">' . esc_html__( 'Please quote the payment reference so we can match your payment to this order.', 'theme2exsel-core' ) . '</p>'
			. $body . '</div>';
	}

	/**
	 * The refund this email is about: the latest refund for a partial refund email, everything refunded for a full one.
	 *
	 * @param WC_Order|null $order Order.
	 * @param WC_Email|null $email Email.
	 * @return string
	 */
	function theme2exsel_core_email_refund_html( $order, $email ) {
		if ( ! $order instanceof WC_Order ) {
			return '';
		}
		$partial = is_object( $email ) && ! empty( $email->partial_refund );
		$refunds = $order->get_refunds();
		$amount  = ( $partial && $refunds ) ? (float) reset( $refunds )->get_amount() : (float) $order->get_total_refunded();
		return wp_kses_post( wc_price( $amount, array( 'currency' => $order->get_currency() ) ) );
	}

	/**
	 * The buyer's note from checkout, when there is one.
	 *
	 * @param WC_Order|null $order Order.
	 * @return string
	 */
	function theme2exsel_core_email_customer_note_html( $order ) {
		if ( ! $order instanceof WC_Order || '' === trim( (string) $order->get_customer_note() ) ) {
			return '';
		}
		return '<div style="' . theme2exsel_core_email_style( 'font' ) . 'margin:18px 0 0;padding:12px 16px;background:#f8fafc;border-left:3px solid ' . esc_attr( theme2exsel_core_orders_accent() ) . ';">'
			. '<p style="margin:0 0 4px;font-size:13px;line-height:18px;font-weight:700;color:#0f172a;">' . esc_html__( 'Note on this order', 'theme2exsel-core' ) . '</p>'
			. '<p style="' . theme2exsel_core_email_style( 'body' ) . '">' . nl2br( esc_html( $order->get_customer_note() ) ) . '</p></div>';
	}

	/**
	 * The note the store added (customer note email), in a highlighted box.
	 *
	 * @param WC_Email|null $email Email.
	 * @return string
	 */
	function theme2exsel_core_email_order_note_html( $email ) {
		$note = is_object( $email ) && isset( $email->customer_note ) ? (string) $email->customer_note : '';
		if ( '' === trim( $note ) ) {
			return '';
		}
		return '<div style="' . theme2exsel_core_email_style( 'font' ) . 'margin:16px 0 0;padding:16px 18px;background:#ffffff;border-left:4px solid ' . esc_attr( theme2exsel_core_orders_accent() ) . ';border-radius:4px;">'
			. '<div style="' . theme2exsel_core_email_style( 'body' ) . 'font-size:16px;color:#0f172a;">' . wp_kses_post( wpautop( wptexturize( make_clickable( esc_html( $note ) ) ) ) ) . '</div></div>';
	}

	/**
	 * A button to the printable invoice (invoices module).
	 *
	 * @param WC_Order|null $order Order.
	 * @param WC_Email|null $email Email.
	 * @return string
	 */
	function theme2exsel_core_email_invoice_html( $order, $email ) {
		$allowed = array( 'customer_on_hold_order', 'customer_processing_order', 'customer_completed_order', 'customer_invoice' );
		if ( ! class_exists( 'Theme2exsel_Core_Invoices' ) || ! $order instanceof WC_Order || ! is_object( $email ) || ! in_array( $email->id ?? '', $allowed, true ) || ! Theme2exsel_Core_Invoices::linkable( $order ) ) {
			return '';
		}
		$accent = theme2exsel_core_orders_accent();
		/* translators: %s: document label such as "VAT invoice" */
		$text = sprintf( __( 'Download your %s', 'theme2exsel-core' ), strtolower( Theme2exsel_Core_Invoices::label( $order ) ) );
		return '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:22px 0 0;"><tr><td style="' . theme2exsel_core_email_style( 'font' ) . 'border:2px solid ' . esc_attr( $accent ) . ';border-radius:6px;">'
			. '<a href="' . esc_url( Theme2exsel_Core_Invoices::url( $order ) ) . '" style="display:inline-block;padding:10px 22px;font-size:15px;line-height:20px;font-weight:700;color:' . esc_attr( $accent ) . ';text-decoration:none;">'
			. esc_html( $text ) . '</a></td></tr></table>';
	}

	/**
	 * The seller block from the store identity (empty fields omitted).
	 *
	 * @return string
	 */
	function theme2exsel_core_email_company_html() {
		$id    = theme2exsel_core_identity();
		$font  = theme2exsel_core_email_style( 'font' );
		$name  = '' !== $id['legal_name'] ? $id['legal_name'] : $id['store_name'];
		$lines = array();
		if ( '' !== $name ) {
			$lines[] = '<strong style="font-size:16px;color:#0f172a;">' . esc_html( $name ) . '</strong>';
		}
		if ( '' !== $id['email'] ) {
			$lines[] = '<a href="' . esc_url( 'mailto:' . $id['email'], array( 'mailto' ) ) . '" style="color:' . esc_attr( theme2exsel_core_orders_accent() ) . ';text-decoration:none;">' . esc_html( $id['email'] ) . '</a>';
		}
		if ( '' !== $id['phone'] ) {
			$tel     = preg_replace( '/[^0-9+]/', '', $id['phone'] );
			$lines[] = '<a href="' . esc_url( 'tel:' . $tel, array( 'tel' ) ) . '" style="color:#475569;text-decoration:none;">' . esc_html( $id['phone'] ) . '</a>';
		}
		$address = trim( preg_replace( '/\s*(\r\n|\r|\n)+\s*/', ', ', $id['address'] ) );
		if ( '' !== $address ) {
			$lines[] = esc_html( $address );
		}
		$reg = array();
		if ( '' !== $id['company_no'] ) {
			/* translators: %s: company number */
			$reg[] = sprintf( __( 'Company no. %s', 'theme2exsel-core' ), $id['company_no'] );
		}
		if ( '' !== $id['vat_no'] ) {
			/* translators: %s: VAT number */
			$reg[] = sprintf( __( 'VAT %s', 'theme2exsel-core' ), $id['vat_no'] );
		}
		if ( $reg ) {
			$lines[] = esc_html( implode( ' · ', $reg ) );
		}
		if ( ! $lines ) {
			return '';
		}
		return '<div style="' . $font . 'margin:22px 0 0;text-align:center;font-size:13px;line-height:20px;color:#475569;">' . implode( '<br>', $lines ) . '</div>';
	}

	/**
	 * One marker's block.
	 *
	 * @param string        $name  Marker name.
	 * @param WC_Order|null $order Order.
	 * @param WC_Email|null $email Email.
	 * @return string
	 */
	function theme2exsel_core_email_block( $name, $order, $email ) {
		$email_id = is_object( $email ) && isset( $email->id ) ? (string) $email->id : '';
		switch ( $name ) {
			case 'progress':
				return theme2exsel_core_email_progress_html( $email_id );
			case 'bank':
				return theme2exsel_core_email_bank_html( $order );
			case 'refund':
				return theme2exsel_core_email_refund_html( $order, $email );
			case 'note':
				return theme2exsel_core_email_customer_note_html( $order );
			case 'order_note':
				return theme2exsel_core_email_order_note_html( $email );
			case 'invoice':
				return theme2exsel_core_email_invoice_html( $order, $email );
			case 'tracking':
				return function_exists( 'theme2exsel_core_tracking_html' ) && $order ? theme2exsel_core_tracking_html( $order, true ) : '';
			case 'company':
				return theme2exsel_core_email_company_html();
		}
		return '';
	}

	/**
	 * Replaces every [[t2xc:name]] marker (with the paragraph the editor wrapped it in) in a rendered email.
	 * Returns array( html, filled ) where filled lists the markers that produced a block.
	 *
	 * @param string        $html  Email HTML.
	 * @param WC_Order|null $order Order.
	 * @param WC_Email|null $email Email.
	 * @return array
	 */
	function theme2exsel_core_email_fill_markers( $html, $order, $email ) {
		$filled = array();
		$clean  = preg_replace_callback(
			// A marker alone in its paragraph replaces the whole paragraph; a marker inside other text is replaced on its own.
			'#<p\b[^>]*>\s*\[\[t2xc:([a-z_]+)\]\]\s*</p>|\[\[t2xc:([a-z_]+)\]\]#i',
			static function ( $m ) use ( $order, $email, &$filled ) {
				$name  = strtolower( isset( $m[2] ) && '' !== $m[2] ? $m[2] : $m[1] );
				$block = theme2exsel_core_email_block( $name, $order, $email );
				if ( '' !== $block ) {
					$filled[] = $name;
				}
				return $block;
			},
			(string) $html
		);
		return array( null === $clean ? (string) $html : $clean, $filled );
	}

	/**
	 * Email Template Customizer only: fill the markers in the final email, and drop the small invoice link and the
	 * tracking list when their marker block already shows them.
	 *
	 * @param array    $params wp_mail() arguments.
	 * @param WC_Email $email  Email.
	 * @return array
	 */
	function theme2exsel_core_email_markers_filter( $params, $email ) {
		if ( ! theme2exsel_core_etc_active() || ! is_array( $params ) || empty( $params[2] ) || ! is_string( $params[2] ) || false === strpos( $params[2], '[[t2xc:' ) ) {
			return $params;
		}
		$order = ( is_object( $email ) && isset( $email->object ) && $email->object instanceof WC_Order ) ? $email->object : null;
		list( $html, $filled ) = theme2exsel_core_email_fill_markers( $params[2], $order, $email );
		$drop                  = array(
			'invoice'  => '#<p class="t2xc-invoice-link"[^>]*>.*?</p>#is',
			'tracking' => '#<div class="t2xc-tracking-link">.*?</section></div>#is',
		);
		foreach ( $drop as $name => $pattern ) {
			if ( in_array( $name, $filled, true ) ) {
				$clean = preg_replace( $pattern, '', $html );
				$html  = null === $clean ? $html : $clean;
			}
		}
		$params[2] = $html;
		return $params;
	}
	add_filter( 'woocommerce_mail_callback_params', 'theme2exsel_core_email_markers_filter', 1000, 2 );

	/*
	 * Email Template Customizer takes the refund subject from the full-refund template even for a partial refund,
	 * because WooCommerce fires one subject filter for both.
	 */
	add_filter(
		'woocommerce_email_subject_customer_refunded_order',
		static function ( $subject, $order = null, $email = null ) {
			if ( theme2exsel_core_etc_active() && is_object( $email ) && ! empty( $email->partial_refund ) && $order instanceof WC_Order ) {
				/* translators: %s: order number */
				return sprintf( __( 'Partial refund issued for your order #%s', 'theme2exsel-core' ), $order->get_order_number() );
			}
			return $subject;
		},
		100,
		3
	);
}

/* ================================================================================================
 * Styles: order screen (admin) and the account order pages (front)
 * ============================================================================================= */

if ( ( theme2exsel_core_enabled( 'invoices' ) || theme2exsel_core_enabled( 'tracking' ) ) && ! function_exists( 'theme2exsel_core_orders_assets' ) ) {
	/**
	 * Admin: the order edit screens (classic and HPOS).
	 *
	 * @param string $hook Admin page hook.
	 */
	function theme2exsel_core_orders_admin_assets( $hook ) {
		$screen = function_exists( 'get_current_screen' ) ? get_current_screen() : null;
		$id     = $screen ? (string) $screen->id : '';
		if ( 'shop_order' === $id || 'woocommerce_page_wc-orders' === $id || false !== strpos( (string) $hook, 'wc-orders' ) ) {
			wp_enqueue_style( 'theme2exsel-core-admin', THEME2EXSEL_CORE_URL . 'assets/core.css', array(), THEME2EXSEL_CORE_VERSION );
		}
	}
	add_action( 'admin_enqueue_scripts', 'theme2exsel_core_orders_admin_assets' );

	/** Front: the account and order-received pages, where the invoice link and tracking list appear. */
	function theme2exsel_core_orders_assets() {
		if ( ( function_exists( 'is_account_page' ) && is_account_page() ) || ( function_exists( 'is_order_received_page' ) && is_order_received_page() ) ) {
			wp_enqueue_style( 't2xc-core', THEME2EXSEL_CORE_URL . 'assets/core.css', array(), THEME2EXSEL_CORE_VERSION );
		}
	}
	add_action( 'wp_enqueue_scripts', 'theme2exsel_core_orders_assets' );
}
