<?php
/**
 * Plugin Name: Envision Connect — VAT invoice
 * Description: Numbers paid orders (EC-INV-000001…) and serves a printable HTML VAT invoice (pro forma while unpaid) at
 * ?envision_invoice=<order id>&key=<order key>. Links it from My account, the order page, customer emails and the admin order screen.
 *
 * Why: the Terms of Sale and the checkout promise "VAT is shown on our VAT invoice", and nothing generated one.
 * No PDF library: the browser prints the page to PDF. Content follows HMRC's full VAT invoice requirements.
 * Seller facts are the ones envision-store-fixes.php prints in the email company block (Terms of Sale); never invent them here.
 * Fatal-free without WooCommerce: every Woo call sits behind function_exists / instanceof, and the Woo hooks simply never fire.
 */

defined( 'ABSPATH' ) || exit;

if ( ! class_exists( 'Envision_VAT_Invoice' ) ) {

	final class Envision_VAT_Invoice {

		const META_NUMBER  = '_envision_invoice_number';
		const META_DATE    = '_envision_invoice_date';
		const COUNTER      = 'envision_invoice_counter';
		const QUERY_VAR    = 'envision_invoice';
		const PREFIX       = 'EC-INV-';
		const TEST_PREFIX  = 'TEST-';
		const PAD          = 6;
		const LOCK_SECONDS = 10;
		const LOGO         = 'https://envision-connect.com/wp-content/uploads/2026/06/envision-connect-logo-new-cropped.png';

		/** "email_id:order_id" keys whose invoice link after_order_table already printed (core templates). */
		private static $email_printed = array();

		/** Hook registration. Called once at the bottom of this file. */
		public static function boot() {
			add_action( 'woocommerce_order_status_processing', array( __CLASS__, 'on_paid' ), 5, 2 );
			add_action( 'woocommerce_order_status_completed', array( __CLASS__, 'on_paid' ), 5, 2 );
			add_action( 'template_redirect', array( __CLASS__, 'maybe_render_request' ), 0 );
			add_filter( 'woocommerce_my_account_my_orders_actions', array( __CLASS__, 'my_orders_action' ), 20, 2 );
			add_action( 'woocommerce_order_details_after_order_table', array( __CLASS__, 'order_page_link' ), 20, 1 );
			add_action( 'woocommerce_email_after_order_table', array( __CLASS__, 'email_link' ), 20, 4 );
			// The live Email Template Customizer (viwec) skips after_order_table but fires customer_details; core fires both.
			add_action( 'woocommerce_email_customer_details', array( __CLASS__, 'email_link_fallback' ), 30, 4 );
			add_action( 'woocommerce_admin_order_data_after_order_details', array( __CLASS__, 'admin_link' ), 20, 1 );
		}

		/* ------------------------------------------------------------------ seller */

		/** Seller facts, copied from envision_email_company_html() in envision-store-fixes.php (published Terms of Sale). */
		public static function seller() {
			$seller = array(
				'name'     => 'Envision Connect B.V.',
				'address'  => array( 'Campus Seven Cities', 'Lange Kleiweg 62 B', 'Rijswijk', 'The Netherlands' ),
				'vat_nl'   => 'NL869541894B01',
				'vat_gb'   => 'GB526156202',
				'kvk'      => '42063966',
				'email'    => 'sales@envision-connect.com',
				'phone'    => '+31 970 065 481 45',
				'phone_uk' => function_exists( 'envision_uk_phone_shown' ) ? envision_uk_phone_shown() : '+442046467221',
				'web'      => 'https://envision-connect.com',
			);
			return apply_filters( 'envision_vat_invoice_seller', $seller );
		}

		/* ------------------------------------------------------------------ numbering */

		/** Status hook: woocommerce_order_status_processing / _completed pass ( $order_id, $order ). */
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
		 * $counter lets a test use a throwaway option instead of the live counter.
		 */
		public static function assign( $order, $counter = self::COUNTER ) {
			if ( ! $order instanceof WC_Order || 'shop_order' !== $order->get_type() ) {
				return '';
			}
			$existing = (string) $order->get_meta( self::META_NUMBER, true );
			if ( '' !== $existing ) {
				return $existing;
			}
			global $wpdb;
			$lock = substr( 'envision_inv_' . $wpdb->prefix . DB_NAME, 0, 64 );
			if ( 1 !== (int) $wpdb->get_var( $wpdb->prepare( 'SELECT GET_LOCK(%s, %d)', $lock, self::LOCK_SECONDS ) ) ) {
				$order->add_order_note( 'VAT invoice number not assigned: the numbering lock was busy. It is assigned when the invoice is next opened.' );
				return '';
			}
			try {
				// The in-memory order may be stale if another request numbered it a moment ago: ask the database.
				$stored = self::stored_number( $order->get_id() );
				if ( '' !== $stored ) {
					return $stored;
				}
				if ( self::is_test_order( $order ) ) {
					// A test order must not use a number of the legal sequence: it gets a non-sequential TEST- reference, the counter is untouched.
					$number = self::TEST_PREFIX . $order->get_id();
					$order->update_meta_data( self::META_NUMBER, $number );
					$order->update_meta_data( self::META_DATE, gmdate( 'Y-m-d\TH:i:s\Z' ) );
					$order->save();
					$order->add_order_note( sprintf( 'TEST order: reference %s issued, no number of the VAT invoice sequence was used.', $number ) );
					return $number;
				}
				$seq = self::next_number( $counter );
				if ( $seq < 1 ) {
					$order->add_order_note( 'VAT invoice number not assigned: the invoice counter could not be incremented.' );
					return '';
				}
				$number = self::format_number( $seq );
				$order->update_meta_data( self::META_NUMBER, $number );
				$order->update_meta_data( self::META_DATE, gmdate( 'Y-m-d\TH:i:s\Z' ) );
				$order->save();
				$order->add_order_note( sprintf( 'VAT invoice %s issued.', $number ) );
				return $number;
			} finally {
				$wpdb->query( $wpdb->prepare( 'SELECT RELEASE_LOCK(%s)', $lock ) );
			}
		}

		/** Atomically increments the counter option (one UPDATE, value read back via LAST_INSERT_ID) and returns it; 0 on failure. */
		public static function next_number( $counter = self::COUNTER ) {
			global $wpdb;
			$counter = (string) $counter;
			if ( '' === $counter ) {
				return 0;
			}
			if ( false === get_option( $counter, false ) ) {
				add_option( $counter, '0', '', false );
			}
			$updated = $wpdb->query(
				$wpdb->prepare(
					"UPDATE {$wpdb->options} SET option_value = LAST_INSERT_ID( CAST( option_value AS UNSIGNED ) + 1 ) WHERE option_name = %s",
					$counter
				)
			);
			$value = 1 === (int) $updated ? (int) $wpdb->get_var( 'SELECT LAST_INSERT_ID()' ) : 0;
			wp_cache_delete( $counter, 'options' );
			wp_cache_delete( 'alloptions', 'options' );
			return $value;
		}

		public static function format_number( $seq ) {
			return self::PREFIX . str_pad( (string) absint( $seq ), self::PAD, '0', STR_PAD_LEFT );
		}

		/**
		 * A test order is one the test tooling flagged with the _test_order meta (set through the authenticated REST API only). Billing names are
		 * customer-typed at checkout, so they never decide this: a real buyer typing TEST must still get a legal VAT invoice number.
		 * Filterable for the tests.
		 */
		public static function is_test_order( $order ) {
			if ( ! $order instanceof WC_Order ) {
				return false;
			}
			return (bool) apply_filters( 'envision_vat_invoice_is_test_order', '' !== trim( (string) $order->get_meta( '_test_order', true ) ), $order );
		}

		/** True for the non-sequential reference given to test orders. */
		public static function is_test_number( $number ) {
			return 0 === strpos( (string) $number, self::TEST_PREFIX );
		}

		/** Invoice number straight from the order meta table (HPOS or posts), bypassing object caches. */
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

		/** Paid = WooCommerce's paid statuses (processing, completed). */
		public static function is_paid( $order ) {
			return $order instanceof WC_Order && $order->is_paid();
		}

		/** An order that holds a number keeps showing its VAT invoice, whatever happens to its status later. */
		public static function is_vat_invoice( $order ) {
			return $order instanceof WC_Order && '' !== (string) $order->get_meta( self::META_NUMBER, true );
		}

		/* ------------------------------------------------------------------ access + URL */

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

		/** The order key (hash_equals), the logged-in customer who placed the order, or a shop manager. */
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

		/** Show an invoice link for live orders and for any order that already has an invoice. */
		public static function linkable( $order ) {
			if ( ! $order instanceof WC_Order || 'shop_order' !== $order->get_type() ) {
				return false;
			}
			return self::is_vat_invoice( $order ) || $order->has_status( array( 'pending', 'on-hold', 'processing', 'completed' ) );
		}

		public static function label( $order ) {
			if ( self::is_test_number( (string) $order->get_meta( self::META_NUMBER, true ) ) ) {
				return 'TEST invoice';
			}
			return ( self::is_vat_invoice( $order ) || self::is_paid( $order ) ) ? 'VAT invoice' : 'Pro forma invoice';
		}

		/* ------------------------------------------------------------------ request handler */

		public static function maybe_render_request() {
			if ( ! isset( $_GET[ self::QUERY_VAR ] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only, key-gated.
				return;
			}
			if ( ! function_exists( 'wc_get_order' ) ) {
				return;
			}
			$raw   = $_GET[ self::QUERY_VAR ]; // phpcs:ignore WordPress.Security.NonceVerification.Recommended,WordPress.Security.ValidatedSanitizedInput
			$id    = is_string( $raw ) ? absint( $raw ) : 0;
			$key   = isset( $_GET['key'] ) && is_string( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			$order = $id ? wc_get_order( $id ) : false;

			self::no_cache_headers();
			if ( ! self::can_view( $order, $key ) ) {
				status_header( 404 );
				header( 'Content-Type: text/html; charset=utf-8' );
				echo '<!doctype html><html><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow"><title>Invoice not found</title></head><body><p>Invoice not found.</p></body></html>';
				exit;
			}
			// A paid order from before this plugin, or one whose numbering lock was busy, gets its number now.
			if ( self::is_paid( $order ) && ! self::is_vat_invoice( $order ) ) {
				self::assign( $order );
			}
			status_header( 200 );
			header( 'Content-Type: text/html; charset=utf-8' );
			echo self::render( $order ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- render() escapes every value.
			exit;
		}

		private static function no_cache_headers() {
			if ( ! defined( 'DONOTCACHEPAGE' ) ) {
				define( 'DONOTCACHEPAGE', true );
			}
			do_action( 'litespeed_control_set_nocache', 'envision invoice' );
			nocache_headers();
			header( 'X-Robots-Tag: noindex, nofollow', true );
			header( 'X-LiteSpeed-Cache-Control: no-cache', true );
			header( 'Referrer-Policy: no-referrer', true );
			header( 'X-Frame-Options: SAMEORIGIN', true );
		}

		/* ------------------------------------------------------------------ data */

		/** Rate id => [percent, label] from the order's own tax lines (rates as charged, not as configured today). */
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

		/** The non-zero rate ids on one item's taxes. */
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

		/** Invoice rows: products, fees and shipping, each with net, VAT and the rate(s) charged. */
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
					$name = 'Delivery: ' . $name;
				}
				$rows[] = array(
					'name' => $name,
					'sku'  => $sku,
					'qty'  => $qty,
					'unit' => $qty > 0 ? $net / $qty : $net,
					'rate' => self::rate_text( $ids, $rates ),
					'ids'  => $ids,
					'net'  => $net,
					'vat'  => (float) $item->get_total_tax(),
				);
			}
			return $rows;
		}

		/** VAT analysis per rate: net taxed at that rate and the VAT charged (from the order's tax lines). */
		private static function rate_summary( $order, $rows, $rates ) {
			$summary = array();
			foreach ( $rates as $id => $rate ) {
				$summary[ $id ] = array( 'label' => $rate['label'], 'percent' => $rate['percent'], 'net' => 0.0, 'vat' => 0.0 );
			}
			$zero = array( 'label' => 'Zero-rated / no VAT', 'percent' => 0.0, 'net' => 0.0, 'vat' => 0.0 );
			foreach ( $rows as $row ) {
				if ( ! $row['ids'] ) {
					$zero['net'] += $row['net'];
					continue;
				}
				$id = $row['ids'][0]; // One rate per supply on this store (GB 20% or NL 21%).
				if ( isset( $summary[ $id ] ) ) {
					$summary[ $id ]['net'] += $row['net'];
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

		/** Customer VAT number: the checkout field (_billing_vat_number) or the VIES evidence the pricing bridge stores. */
		private static function customer_vat( $order ) {
			$vat = trim( (string) $order->get_meta( '_billing_vat_number', true ) );
			if ( '' === $vat ) {
				$vies = $order->get_meta( '_envision_vies', true );
				$vat  = is_array( $vies ) ? trim( (string) ( $vies['vat_number'] ?? '' ) ) : '';
			}
			return $vat;
		}

		private static function reverse_charge( $order ) {
			$vies = $order->get_meta( '_envision_vies', true );
			return is_array( $vies ) && 'yes' === ( $vies['reverse_charge'] ?? '' );
		}

		private static function date_text( $value ) {
			if ( $value instanceof WC_DateTime ) {
				return wp_date( 'j F Y', $value->getTimestamp() );
			}
			$ts = is_string( $value ) && '' !== $value ? strtotime( $value ) : false;
			return $ts ? wp_date( 'j F Y', $ts ) : '';
		}

		private static function money( $amount, $currency ) {
			return wp_kses_post( wc_price( $amount, array( 'currency' => $currency ) ) );
		}

		private static function money_text( $amount, $currency ) {
			return html_entity_decode( wp_strip_all_tags( wc_price( $amount, array( 'currency' => $currency ) ) ), ENT_QUOTES, 'UTF-8' );
		}

		/** Bank transfer details for an unpaid bacs order. */
		private static function bank_rows( $order ) {
			if ( 'bacs' !== $order->get_payment_method() || ! $order->has_status( array( 'pending', 'on-hold' ) ) ) {
				return array();
			}
			$rows   = array();
			$fields = array( 'Account name' => 'account_name', 'Bank' => 'bank_name', 'Account number' => 'account_number', 'Sort code' => 'sort_code', 'IBAN' => 'iban', 'BIC' => 'bic' );
			foreach ( (array) get_option( 'woocommerce_bacs_accounts', array() ) as $account ) {
				foreach ( $fields as $label => $key ) {
					if ( is_array( $account ) && ! empty( $account[ $key ] ) ) {
						$rows[] = array( $label, (string) $account[ $key ] );
					}
				}
			}
			return $rows;
		}

		/* ------------------------------------------------------------------ page */

		/** The full HTML document. Every dynamic value is escaped here. */
		public static function render( $order ) {
			if ( ! $order instanceof WC_Order ) {
				return '';
			}
			$seller   = self::seller();
			$currency = (string) $order->get_currency();
			$is_vat   = self::is_vat_invoice( $order );
			$number   = (string) $order->get_meta( self::META_NUMBER, true );
			$is_test  = self::is_test_number( $number );
			$title    = $is_test ? 'TEST invoice – not a VAT invoice' : ( $is_vat ? 'VAT invoice' : 'Pro forma invoice – not a VAT invoice' );
			$rates    = self::rates( $order );
			$rows     = self::rows( $order, $rates );
			$summary  = self::rate_summary( $order, $rows, $rates );
			$net      = 0.0;
			foreach ( $rows as $row ) {
				$net += $row['net'];
			}
			$ship_country = (string) ( $order->get_shipping_country() ? $order->get_shipping_country() : $order->get_billing_country() );
			$seller_vat   = 'NL' === $ship_country ? $seller['vat_nl'] : $seller['vat_gb'];
			$paid         = $order->get_date_paid();
			$created      = self::date_text( $order->get_date_created() );
			$inv_date     = self::date_text( (string) $order->get_meta( self::META_DATE, true ) );
			$supply_date  = $paid ? self::date_text( $paid ) : $inv_date;
			$po           = trim( (string) $order->get_meta( '_billing_po_number', true ) );
			$cust_vat     = self::customer_vat( $order );
			$bank         = $is_vat ? array() : self::bank_rows( $order );
			$status_name  = function_exists( 'wc_get_order_status_name' ) ? wc_get_order_status_name( $order->get_status() ) : $order->get_status();
			$doc_name     = $is_vat ? $number : 'Pro forma ' . $order->get_order_number();
			$refunded     = (float) $order->get_total_refunded();
			$deliver_to   = $order->has_shipping_address() ? self::address_lines( $order, 'shipping' ) : self::address_lines( $order, 'billing' );

			ob_start();
			?>
<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title><?php echo esc_html( $doc_name . ' – ' . $seller['name'] ); ?></title>
<style>
:root{--ink:#0f172a;--muted:#475569;--line:#cbd5e1;--soft:#f1f5f9;--brand:#0f766e}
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
footer{margin-top:24px;padding-top:10px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);text-align:center}
@media (max-width:700px){.sheet{padding:16px;margin:8px}.grid{grid-template-columns:1fr}header{flex-direction:column}table{font-size:12px}}
@media print{
  @page{size:A4;margin:12mm}
  body{background:#fff}
  .bar{display:none}
  .sheet{margin:0;padding:0;box-shadow:none;max-width:none}
  tr{page-break-inside:avoid}
}
</style>
</head>
<body>
<div class="bar"><a href="<?php echo esc_url( home_url( '/' ) ); ?>">Back to shop</a><button type="button" onclick="window.print()">Print / save as PDF</button></div>
<main class="sheet">
<header>
	<div>
		<img src="<?php echo esc_url( self::LOGO ); ?>" alt="<?php echo esc_attr( $seller['name'] ); ?>">
		<p><strong><?php echo esc_html( $seller['name'] ); ?></strong><br><?php echo implode( '<br>', array_map( 'esc_html', $seller['address'] ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></p>
		<p class="small">UK VAT <?php echo esc_html( $seller['vat_gb'] ); ?> &middot; NL VAT <?php echo esc_html( $seller['vat_nl'] ); ?> &middot; KvK <?php echo esc_html( $seller['kvk'] ); ?></p>
	</div>
	<div>
		<h1><?php echo esc_html( $title ); ?></h1>
		<dl class="meta">
			<?php if ( $is_vat ) : ?>
			<dt>Invoice number</dt><dd><?php echo esc_html( $number ); ?></dd>
			<dt>Invoice date</dt><dd><?php echo esc_html( $inv_date ); ?></dd>
			<dt>Time of supply</dt><dd><?php echo esc_html( $supply_date ); ?></dd>
			<?php else : ?>
			<dt>Status</dt><dd><?php echo esc_html( $status_name ); ?></dd>
			<?php endif; ?>
			<dt>Order number</dt><dd><?php echo esc_html( $order->get_order_number() ); ?></dd>
			<dt>Order date</dt><dd><?php echo esc_html( $created ); ?></dd>
			<?php if ( '' !== $po ) : ?>
			<dt>PO number</dt><dd><?php echo esc_html( $po ); ?></dd>
			<?php endif; ?>
			<dt>Supplier VAT no.</dt><dd><?php echo esc_html( $seller_vat ); ?></dd>
			<dt>Currency</dt><dd><?php echo esc_html( $currency ); ?></dd>
		</dl>
	</div>
</header>

<?php if ( ! $is_vat ) : ?>
<p class="notice">This is a pro forma invoice, not a VAT invoice, and cannot be used to reclaim VAT. Your VAT invoice is issued when payment is received.</p>
<?php endif; ?>

<section class="grid">
	<div>
		<h2>Invoice to</h2>
		<p><?php echo implode( '<br>', array_map( 'esc_html', self::address_lines( $order, 'billing' ) ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></p>
		<?php if ( '' !== $cust_vat ) : ?>
		<p>VAT number: <strong><?php echo esc_html( $cust_vat ); ?></strong></p>
		<?php endif; ?>
	</div>
	<div>
		<h2>Deliver to</h2>
		<p><?php echo implode( '<br>', array_map( 'esc_html', $deliver_to ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></p>
	</div>
	<div>
		<h2>Customer</h2>
		<p><?php echo esc_html( trim( $order->get_billing_first_name() . ' ' . $order->get_billing_last_name() ) ); ?>
		<?php if ( $order->get_billing_company() ) : ?><br><?php echo esc_html( $order->get_billing_company() ); ?><?php endif; ?>
		<?php if ( $order->get_billing_email() ) : ?><br><?php echo esc_html( $order->get_billing_email() ); ?><?php endif; ?>
		<?php if ( $order->get_billing_phone() ) : ?><br><?php echo esc_html( $order->get_billing_phone() ); ?><?php endif; ?></p>
	</div>
</section>

<table>
	<thead>
		<tr><th>Description</th><th>SKU</th><th class="n">Qty</th><th class="n">Unit price excl. VAT</th><th class="n">VAT rate</th><th class="n">Net</th><th class="n">VAT</th></tr>
	</thead>
	<tbody>
		<?php foreach ( $rows as $row ) : ?>
		<tr>
			<td><?php echo esc_html( $row['name'] ); ?></td>
			<td><?php echo esc_html( $row['sku'] ); ?></td>
			<td class="n"><?php echo esc_html( wc_format_decimal( $row['qty'], '', true ) ); ?></td>
			<td class="n"><?php echo self::money( $row['unit'], $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td>
			<td class="n"><?php echo esc_html( $row['rate'] ); ?></td>
			<td class="n"><?php echo self::money( $row['net'], $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td>
			<td class="n"><?php echo self::money( $row['vat'], $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td>
		</tr>
		<?php endforeach; ?>
	</tbody>
</table>

<?php if ( (float) $order->get_total_discount() > 0 ) : ?>
<p class="small">Prices above are after a discount of <?php echo esc_html( self::money_text( $order->get_total_discount(), $currency ) ); ?> excl. VAT.</p>
<?php endif; ?>

<table class="totals">
	<tr><th>Total excl. VAT</th><td class="n"><?php echo self::money( $net, $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td></tr>
	<?php foreach ( $summary as $line ) : ?>
	<tr><th><?php echo esc_html( sprintf( 'VAT %s%% on %s', wc_format_decimal( $line['percent'], '', true ), self::money_text( $line['net'], $currency ) ) ); ?><?php if ( '' !== $line['label'] ) : ?><br><span class="small"><?php echo esc_html( $line['label'] ); ?></span><?php endif; ?></th><td class="n"><?php echo self::money( $line['vat'], $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td></tr>
	<?php endforeach; ?>
	<tr><th>Total VAT</th><td class="n"><?php echo self::money( $order->get_total_tax(), $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td></tr>
	<tr class="grand"><th>Total incl. VAT (<?php echo esc_html( $currency ); ?>)</th><td class="n"><strong><?php echo self::money( $order->get_total(), $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></strong></td></tr>
	<?php if ( $refunded > 0 ) : ?>
	<tr><th>Refunded (see credit note)</th><td class="n">&minus;<?php echo self::money( $refunded, $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td></tr>
	<?php endif; ?>
</table>

<?php if ( self::reverse_charge( $order ) ) : ?>
<p><strong>Reverse charge:</strong> VAT-exempt intra-community supply (Article 138, Directive 2006/112/EC). The customer accounts for the VAT.</p>
<?php endif; ?>

<?php if ( $is_vat ) : ?>
<p class="small">Paid<?php echo $paid ? ' on ' . esc_html( self::date_text( $paid ) ) : ''; ?><?php echo $order->get_payment_method_title() ? ' by ' . esc_html( $order->get_payment_method_title() ) : ''; ?>. Thank you for your order.</p>
<?php elseif ( $order->has_status( array( 'pending', 'on-hold' ) ) ) : ?>
<section>
	<h2 style="font-size:15px;margin:16px 0 6px;">How to pay</h2>
	<?php if ( $bank ) : ?>
	<dl class="meta">
		<?php foreach ( $bank as $pair ) : ?>
		<dt><?php echo esc_html( $pair[0] ); ?></dt><dd><?php echo esc_html( $pair[1] ); ?></dd>
		<?php endforeach; ?>
	</dl>
	<?php endif; ?>
	<p>Pay <strong><?php echo self::money( $order->get_total(), $currency ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></strong> and quote your order number <strong><?php echo esc_html( $order->get_order_number() ); ?></strong> as the payment reference. We dispatch once the payment has cleared.</p>
</section>
<?php else : ?>
<p class="small">Order status: <?php echo esc_html( $status_name ); ?>. No payment is due on this document.</p>
<?php endif; ?>

<footer>
	<?php echo esc_html( $seller['name'] ); ?> &middot; <?php echo esc_html( implode( ', ', $seller['address'] ) ); ?><br>
	KvK <?php echo esc_html( $seller['kvk'] ); ?> &middot; VAT <?php echo esc_html( $seller['vat_nl'] ); ?> &middot; UK VAT <?php echo esc_html( $seller['vat_gb'] ); ?><br>
	<?php echo esc_html( $seller['email'] ); ?> &middot; <?php echo esc_html( $seller['phone'] ); ?> &middot; UK <?php echo esc_html( $seller['phone_uk'] ); ?> &middot; <?php echo esc_html( preg_replace( '#^https?://#', '', $seller['web'] ) ); ?>
</footer>
</main>
</body>
</html>
			<?php
			return (string) ob_get_clean();
		}

		/* ------------------------------------------------------------------ links */

		public static function my_orders_action( $actions, $order ) {
			// A single order (thank-you or view-order page) already has the "View / print" button under its table,
			// so the actions row would show the same invoice twice (customer E2E 2026-11-13). The orders list keeps it.
			$single = function_exists( 'is_wc_endpoint_url' ) && ( is_wc_endpoint_url( 'order-received' ) || is_wc_endpoint_url( 'view-order' ) );
			if ( is_array( $actions ) && ! $single && self::linkable( $order ) ) {
				$actions['envision-invoice'] = array(
					'url'  => self::url( $order ),
					'name' => self::label( $order ),
				);
			}
			return $actions;
		}

		/** View-order and thank-you pages both render the order details table. */
		public static function order_page_link( $order ) {
			if ( ! self::linkable( $order ) ) {
				return;
			}
			printf(
				'<p class="envision-invoice-link"><a class="button" href="%1$s" target="_blank" rel="noopener">%2$s</a></p>',
				esc_url( self::url( $order ) ),
				esc_html( 'View / print ' . strtolower( self::label( $order ) ) )
			);
		}

		/** Customer on-hold / processing / completed emails only; never the admin copy. */
		public static function email_link( $order, $sent_to_admin = false, $plain_text = false, $email = null ) {
			if ( $sent_to_admin || ! self::linkable( $order ) ) {
				return;
			}
			$allowed = array( 'customer_on_hold_order', 'customer_processing_order', 'customer_completed_order' );
			if ( ! is_object( $email ) || ! isset( $email->id ) || ! in_array( $email->id, $allowed, true ) ) {
				return;
			}
			self::$email_printed[ $email->id . ':' . $order->get_id() ] = true;
			$label = 'customer_on_hold_order' === $email->id ? 'Pro forma invoice' : self::label( $order );
			$url   = self::url( $order );
			if ( $plain_text ) {
				echo "\n" . esc_html( $label ) . ': ' . esc_url_raw( $url ) . "\n";
				return;
			}
			printf(
				'<p class="envision-invoice-link" style="margin:16px 0;"><a href="%1$s" style="color:#0f766e;font-weight:bold;">%2$s</a></p>',
				esc_url( $url ),
				esc_html( 'View or print your ' . strtolower( $label ) )
			);
		}

		/** Prints the email link only when after_order_table did not already print it for this email and order. */
		public static function email_link_fallback( $order, $sent_to_admin = false, $plain_text = false, $email = null ) {
			if ( ! $order instanceof WC_Order || ! is_object( $email ) || ! isset( $email->id ) ) {
				return;
			}
			$key = $email->id . ':' . $order->get_id();
			if ( isset( self::$email_printed[ $key ] ) ) {
				unset( self::$email_printed[ $key ] );
				return;
			}
			self::email_link( $order, $sent_to_admin, $plain_text, $email );
			unset( self::$email_printed[ $key ] );
		}

		public static function admin_link( $order ) {
			if ( ! $order instanceof WC_Order || 'shop_order' !== $order->get_type() ) {
				return;
			}
			$number = (string) $order->get_meta( self::META_NUMBER, true );
			if ( '' !== $number ) {
				$text = ( self::is_test_number( $number ) ? 'TEST invoice ' : 'VAT invoice ' ) . $number;
			} else {
				$text = self::is_paid( $order ) ? 'VAT invoice (number assigned when opened)' : 'Pro forma invoice (VAT invoice issued when paid)';
			}
			printf(
				'<p class="form-field form-field-wide envision-invoice-admin"><strong>Invoice:</strong> <a href="%1$s" target="_blank" rel="noopener">%2$s</a></p>',
				esc_url( self::url( $order ) ),
				esc_html( $text )
			);
		}
	}

	Envision_VAT_Invoice::boot();
}
