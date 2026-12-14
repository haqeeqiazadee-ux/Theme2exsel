<?php
/**
 * Plugin Name: Envision Connect — DHL tracking numbers
 * Description: Staff type the DHL tracking number(s) on the order screen; the store keeps them on the order, shows them
 * to the customer (order page, My account, the track page) and emails new ones as an order update.
 *
 * Why: founder ruling 2026-11-16 ("Yes store dhl trackings"). The store recorded no tracking number anywhere, and the
 * DHL sheet only quotes; it never books a waybill. Staff book with DHL and paste the waybill number here.
 * Storage: the order meta `_wc_shipment_tracking_items`, in the WooCommerce Shipment Tracking item shape (the same shape
 * GoDaddy's ShipmentAdapter::convertToSource writes). envision-assistant-bridge.php already reads that meta for the
 * assistant's order status (t2x_bridge_tracking), so nothing else changes.
 * The customer email is a WooCommerce customer note, which the dispatched email already promises ("If your delivery has
 * a tracking number, we'll send it to you in an order update").
 * Fatal-free without WooCommerce: the Woo hooks simply never fire.
 */

defined( 'ABSPATH' ) || exit;

if ( ! class_exists( 'Envision_DHL_Tracking' ) ) {

	final class Envision_DHL_Tracking {

		const META    = '_wc_shipment_tracking_items';
		const FIELD   = 'envision_dhl_tracking';
		const NOTIFY  = 'envision_dhl_tracking_notify';
		const CARRIER = 'DHL';
		const PATTERN = '/^[A-Z0-9]{8,35}$/';
		const MAX     = 10;
		const LINK    = 'https://www.dhl.com/gb-en/home/tracking.html?tracking-id=%s&submit=1';
		/** SH-3: only a paid order in one of these statuses may get the "on its way" email; any other status saves the number but sends nothing. */
		const NOTIFY_STATUSES = array( 'processing', 'completed' );

		public static function boot() {
			add_action( 'woocommerce_admin_order_data_after_shipping_address', array( __CLASS__, 'admin_field' ), 20, 1 );
			add_action( 'woocommerce_process_shop_order_meta', array( __CLASS__, 'save' ), 50, 1 );
			add_action( 'woocommerce_order_details_after_order_table', array( __CLASS__, 'customer_view' ), 15, 1 );
		}

		/** True when the customer may be told the order is on its way: a paid order in Processing or Completed (SH-3). */
		public static function may_notify( $order ) {
			$status = ( is_object( $order ) && method_exists( $order, 'get_status' ) ) ? (string) $order->get_status() : '';
			$paid = ! method_exists( $order, 'is_paid' ) || $order->is_paid();   // WooCommerce's own paid test (its paid-statuses list, filterable) on top of the status
			return $paid && in_array( 0 === strpos( $status, 'wc-' ) ? substr( $status, 3 ) : $status, self::NOTIFY_STATUSES, true );
		}

		/** The reason shown to staff when the email is held back. */
		public static function hold_reason( $order ) {
			$status = ( is_object( $order ) && method_exists( $order, 'get_status' ) ) ? (string) $order->get_status() : '';
			return 'No "on its way" email was sent: this order is "' . $status . '", and only paid orders in Processing or Completed are emailed about dispatch. The tracking number is saved.';
		}

		/** DHL's public tracking page for one number. Numbers are [A-Z0-9] only, so nothing needs encoding. */
		public static function link( $number ) {
			return sprintf( self::LINK, rawurlencode( (string) $number ) );
		}

		/**
		 * Splits what staff typed into clean, unique numbers (upper case, 8-35 letters or digits, at most MAX).
		 * Returns array( numbers, rejected ). Anything else is rejected, never stored.
		 */
		public static function parse( $raw ) {
			$numbers  = array();
			$rejected = array();
			foreach ( preg_split( '/[\s,;]+/', strtoupper( trim( (string) $raw ) ) ) as $token ) {
				if ( '' === $token ) {
					continue;
				}
				if ( 1 !== preg_match( self::PATTERN, $token ) ) {
					$rejected[] = $token;
					continue;
				}
				$numbers[ $token ] = true;
			}
			$numbers = array_map( 'strval', array_keys( $numbers ) );   // PHP turns an all-digit key into an int
			if ( count( $numbers ) > self::MAX ) {
				$rejected = array_merge( $rejected, array_slice( $numbers, self::MAX ) );
				$numbers  = array_slice( $numbers, 0, self::MAX );
			}
			return array( $numbers, $rejected );
		}

		/** The tracking items stored on the order (only well-formed rows). */
		public static function items( $order ) {
			$items = $order->get_meta( self::META, true );
			return is_array( $items ) ? array_values( array_filter( $items, 'is_array' ) ) : array();
		}

		/** True for a DHL row (ours, or a Shipment Tracking row whose provider is DHL). Other carriers are left alone. */
		public static function is_dhl( $item ) {
			if ( ! is_array( $item ) ) {
				return false;
			}
			$custom   = strtolower( trim( (string) ( $item['custom_tracking_provider'] ?? '' ) ) );
			$provider = '' !== $custom ? $custom : strtolower( trim( (string) ( $item['tracking_provider'] ?? '' ) ) );
			return 1 === preg_match( '/^dhl(?![a-z0-9])/', $provider );
		}

		/** The DHL tracking numbers stored on the order, in order. Rows of other carriers are not shown or edited here. */
		public static function numbers( $order ) {
			$out = array();
			foreach ( self::items( $order ) as $item ) {
				$number = strtoupper( trim( (string) ( $item['tracking_number'] ?? '' ) ) );
				if ( '' !== $number && self::is_dhl( $item ) ) {
					$out[] = $number;
				}
			}
			return $out;
		}

		/**
		 * The new item list for the DHL $numbers: rows of other carriers stay exactly as they are, a DHL number already
		 * stored keeps its row (date and id unchanged), a new number gets a new DHL row, and a DHL number no longer listed
		 * is dropped. Returns array( items, added numbers ).
		 */
		public static function merge( array $existing, array $numbers, $now ) {
			$items     = array();
			$by_number = array();
			$other     = array();
			foreach ( $existing as $item ) {
				if ( ! is_array( $item ) ) {
					continue;
				}
				$number = strtoupper( trim( (string) ( $item['tracking_number'] ?? '' ) ) );
				if ( ! self::is_dhl( $item ) ) {
					$items[] = $item;
					if ( '' !== $number ) {
						$other[ $number ] = true;
					}
					continue;
				}
				if ( '' !== $number && ! isset( $by_number[ $number ] ) ) {
					$by_number[ $number ] = $item;
				}
			}
			$added = array();
			foreach ( $numbers as $number ) {
				if ( isset( $other[ $number ] ) ) {
					continue;   // already stored under another carrier; never duplicate it as DHL
				}
				if ( isset( $by_number[ $number ] ) ) {
					$items[] = $by_number[ $number ];
					continue;
				}
				$items[] = array(
					'tracking_provider'        => '',
					'custom_tracking_provider' => self::CARRIER,
					'custom_tracking_link'     => self::link( $number ),
					'tracking_number'          => $number,
					'date_shipped'             => (int) $now,
					'tracking_id'              => md5( $number . '|' . (int) $now ),
				);
				$added[] = $number;
			}
			return array( $items, $added );
		}

		/** The customer note for newly added numbers. */
		public static function note_text( array $added ) {
			$lines = array();
			foreach ( $added as $number ) {
				$lines[] = $number . ' - ' . self::link( $number );
			}
			$head = 1 === count( $added )
				? 'Your order is on its way with DHL. Tracking number:'
				: 'Your order is on its way with DHL in ' . count( $added ) . ' parcels. Tracking numbers:';
			return $head . "\n" . implode( "\n", $lines );
		}

		/** Order screen: the tracking box under the shipping address, inside the order form so "Update" saves it. */
		public static function admin_field( $order ) {
			if ( ! is_object( $order ) || ! method_exists( $order, 'get_meta' ) ) {
				return;
			}
			$numbers = self::numbers( $order );
			echo '<div class="form-field form-field-wide envision-dhl-tracking" style="clear:both;padding-top:8px">';
			echo '<h3>' . esc_html( 'DHL tracking' ) . '</h3>';
			foreach ( $numbers as $number ) {
				echo '<p style="margin:2px 0"><a href="' . esc_url( self::link( $number ) ) . '" target="_blank" rel="noopener">' . esc_html( $number ) . '</a></p>';
			}
			echo '<label for="' . esc_attr( self::FIELD ) . '">' . esc_html( 'Tracking numbers (one per line)' ) . '</label>';
			echo '<textarea id="' . esc_attr( self::FIELD ) . '" name="' . esc_attr( self::FIELD ) . '" rows="2" style="width:100%">' . esc_textarea( implode( "\n", $numbers ) ) . '</textarea>';
			if ( self::may_notify( $order ) ) {
				echo '<label><input type="checkbox" name="' . esc_attr( self::NOTIFY ) . '" value="1" checked="checked" /> ' . esc_html( 'Email new tracking numbers to the customer' ) . '</label>';
			} else {
				echo '<p><em>' . esc_html( self::hold_reason( $order ) ) . '</em></p>';
				echo '<label><input type="checkbox" name="' . esc_attr( self::NOTIFY ) . '" value="1" disabled="disabled" /> ' . esc_html( 'Email new tracking numbers to the customer' ) . '</label>';
			}
			echo '</div>';
		}

		/** Saves the tracking box. Runs after WooCommerce saved the order (priority 40). */
		public static function save( $order_id ) {
			// phpcs:disable WordPress.Security.NonceVerification.Missing -- verified just below.
			if ( ! isset( $_POST[ self::FIELD ] ) || ! current_user_can( 'edit_shop_orders' ) ) {
				return;
			}
			// WooCommerce checks this nonce before firing the hook; check again so a direct do_action cannot skip it.
			$nonce = isset( $_POST['woocommerce_meta_nonce'] ) ? sanitize_text_field( wp_unslash( $_POST['woocommerce_meta_nonce'] ) ) : '';
			if ( '' === $nonce || ! wp_verify_nonce( $nonce, 'woocommerce_save_data' ) ) {
				return;
			}
			$order = wc_get_order( $order_id );
			if ( ! $order ) {
				return;
			}
			list( $numbers, $rejected ) = self::parse( sanitize_textarea_field( wp_unslash( (string) $_POST[ self::FIELD ] ) ) );
			$notify   = ! empty( $_POST[ self::NOTIFY ] );
			// phpcs:enable
			$existing = self::items( $order );
			list( $items, $added ) = self::merge( $existing, $numbers, time() );

			if ( $items !== $existing ) {
				if ( array() === $items ) {
					$order->delete_meta_data( self::META );
				} else {
					$order->update_meta_data( self::META, $items );
				}
				$order->save();
			}
			if ( array() !== $rejected ) {
				$order->add_order_note( 'DHL tracking not saved (needs 8-35 letters or digits, at most ' . self::MAX . ' numbers): ' . implode( ', ', $rejected ) );
			}
			if ( array() !== $added && $notify ) {
				if ( self::may_notify( $order ) ) {
					$order->add_order_note( self::note_text( $added ), 1, true );
				} else {
					$reason = self::hold_reason( $order );
					$order->add_order_note( 'DHL tracking: ' . $reason );   // private note: the staff user sees why on the order screen
					if ( class_exists( 'WC_Admin_Meta_Boxes' ) && method_exists( 'WC_Admin_Meta_Boxes', 'add_error' ) ) {
						WC_Admin_Meta_Boxes::add_error( $reason );
					}
				}
			}
		}

		/** Customer view (order received, My account order, the track page): the numbers with DHL links. */
		public static function customer_view( $order ) {
			if ( ! is_object( $order ) || ! method_exists( $order, 'get_meta' ) ) {
				return;
			}
			$numbers = self::numbers( $order );
			if ( array() === $numbers ) {
				return;
			}
			echo '<section class="envision-dhl-tracking"><h2>' . esc_html( 'DHL tracking' ) . '</h2><ul>';
			foreach ( $numbers as $number ) {
				echo '<li><a href="' . esc_url( self::link( $number ) ) . '" target="_blank" rel="noopener">' . esc_html( $number ) . '</a></li>';
			}
			echo '</ul></section>';
		}
	}

	if ( ! defined( 'ENVISION_DHL_TRACKING_TEST' ) ) {
		Envision_DHL_Tracking::boot();
	}
}
