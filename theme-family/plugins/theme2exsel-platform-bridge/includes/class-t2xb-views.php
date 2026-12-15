<?php
/**
 * Module view models (t2x.view.v1) for the family theme. Every view states what it is: live
 * local data, labelled preview data, or an explicit disabled/unavailable/empty state.
 *
 * @package theme2exsel-platform-bridge
 */

defined( 'ABSPATH' ) || exit;

final class T2XB_Views {
	/** Translate when WordPress is loaded. */
	private static function t( $s ) {
		return function_exists( '__' ) ? __( $s, 'theme2exsel-platform-bridge' ) : $s; // phpcs:ignore WordPress.WP.I18n.NonSingularStringLiteralText -- module copy table.
	}

	private static function state( $state, $message, $extra = array() ) {
		return array_merge( array( 'state' => $state, 'message' => self::t( $message ) ), $extra );
	}

	private static function gate( $env, $key ) {
		return T2XB_Config::gate_open( $env['profile'], $key );
	}

	private static function signin( $env ) {
		return empty( $env['user']['id'] ) ? self::state( 'disabled', 'Sign in to see this.' ) : null;
	}

	/**
	 * The view for one module.
	 *
	 * @param string $module Module key.
	 * @param array  $env    See T2XB_Adapters::call plus profile, user, grants and data callables.
	 * @return array
	 */
	public static function get( $module, $env ) {
		$method = 'm_' . preg_replace( '/[^a-z0-9_]/', '', (string) $module );
		if ( ! in_array( $module, (array) ( $env['profile']['modules'] ?? array() ), true ) || ! method_exists( __CLASS__, $method ) ) {
			return self::state( 'unavailable', 'This feature is not connected yet.' );
		}
		try {
			$view = self::$method( $env );
		} catch ( \Throwable $e ) {
			$view = self::state( 'error', 'This section could not be loaded.' );
		}
		$leaks = T2XB_Fields::leaks( $view );
		if ( $leaks ) {
			return self::state( 'error', 'This section could not be loaded.' ); // fail closed on a private field.
		}
		return $view;
	}

	private static function products( $env, $filter ) {
		$rows = is_callable( $env['products'] ?? null ) ? (array) call_user_func( $env['products'], $filter ) : array();
		$out  = array();
		foreach ( $rows as $r ) {
			$id = T2XB_Identity::classify( array( 'status' => $r['identity_status'] ?? '', 'upi' => $r['has_identity'] ?? '', 'attributes' => $r ), (array) ( $env['profile']['privacy']['public_identifier_fields'] ?? array() ) );
			if ( $id['publishable'] ) {
				$r['public'] = $id['attributes'];
				$out[]       = $r;
			}
		}
		return $out;
	}

	private static function price_badge( $env, $offer, $open ) {
		$p = T2XB_Price::present( (array) $offer, array( 'currency' => $env['profile']['market']['currency'] ?? '', 'prices_open' => $open, 'now' => $env['now'] ) );
		$badges = array();
		if ( 'priced' === $p['state'] ) {
			$first    = $p['tiers'][0];
			$badges[] = array( 'label' => sprintf( '%s %s', $env['profile']['market']['currency'], number_format( $first['unit_price'], 2 ) ), 'tone' => 'ok' );
		} else {
			$badges[] = array( 'label' => 'unavailable' === $p['state'] ? self::t( 'Price unavailable' ) : self::t( 'Price on request' ), 'tone' => 'muted' );
		}
		$badges[] = 'in_stock' === $p['stock'] ? array( 'label' => self::t( 'In stock' ), 'tone' => 'ok' ) : ( 'out_of_stock' === $p['stock'] ? array( 'label' => self::t( 'Out of stock' ), 'tone' => 'bad' ) : array( 'label' => self::t( 'Stock: ask us' ), 'tone' => 'muted' ) );
		return array( $p, $badges );
	}

	private static function m_catalogue( $env ) {
		$items = array();
		foreach ( array_slice( self::products( $env, array( 'limit' => 24 ) ), 0, 24 ) as $r ) {
			list( , $badges ) = self::price_badge( $env, $r['offer'] ?? array(), self::gate( $env, 'prices_public' ) && self::gate( $env, 'us_pricing' ) );
			$items[] = array(
				'key'     => (string) $r['ref'],
				'title'   => (string) $r['title'],
				'badges'  => $badges,
				'fields'  => array_values( array_filter( array( isset( $r['public']['brand'] ) ? array( 'label' => self::t( 'Brand' ), 'value' => $r['public']['brand'], 'name' => 'brand' ) : null ) ) ),
				'actions' => array( array( 'label' => self::t( 'View product' ), 'url' => (string) ( $r['url'] ?? '' ), 'enabled' => ! empty( $r['url'] ) ) ),
			);
		}
		return $items ? array( 'state' => 'ok', 'items' => $items, 'message' => '' ) : self::state( 'empty', 'No products are published yet.' );
	}

	private static function m_opportunity_lots( $env ) {
		$items = array();
		$quote = self::gate( $env, 'quote_intake' ) && self::gate( $env, 'trading_open' );
		foreach ( array_slice( self::products( $env, array( 'limit' => 48, 'lots' => true ) ), 0, 48 ) as $r ) {
			$moq = isset( $r['moq'] ) && is_numeric( $r['moq'] ) && (int) $r['moq'] > 0 ? (int) $r['moq'] : 0;
			if ( ! $moq ) {
				continue; // a wholesale lot needs a minimum order quantity.
			}
			list( , $badges ) = self::price_badge( $env, $r['offer'] ?? array(), self::gate( $env, 'prices_public' ) );
			$fields = array(
				array( 'label' => self::t( 'Minimum order' ), 'value' => (string) $moq, 'name' => 'moq' ),
				array( 'label' => self::t( 'Demand evidence' ), 'value' => ! empty( $r['demand_band'] ) ? (string) $r['demand_band'] : self::t( 'Not available' ), 'name' => 'demand_band' ),
				array( 'label' => self::t( 'Resale margin' ), 'value' => self::gate( $env, 'resale_margin' ) && isset( $r['resale_margin_band'] ) ? (string) $r['resale_margin_band'] : self::t( 'Not shown until a US fee model is accepted' ), 'name' => 'resale_margin_band' ),
			);
			if ( ! empty( $r['lead_time_days'] ) ) {
				$fields[] = array( 'label' => self::t( 'Lead time' ), 'value' => sprintf( self::t( '%d days' ), (int) $r['lead_time_days'] ), 'name' => 'lead_time_days' );
			}
			$items[] = array(
				'key'     => (string) $r['ref'],
				'title'   => (string) $r['title'],
				'badges'  => $badges,
				'fields'  => $fields,
				'actions' => array(
					array( 'label' => self::t( 'Save' ), 'action' => 'save', 'enabled' => true, 'data' => array( 'ref' => (string) $r['ref'], 'title' => (string) $r['title'], 'moq' => $moq ) ),
					array( 'label' => self::t( 'Request a quote' ), 'url' => (string) ( $r['url'] ?? '' ), 'enabled' => $quote && ! empty( $r['url'] ), 'reason' => self::t( 'Quotes open when trading opens.' ) ),
				),
			);
		}
		return $items ? array( 'state' => 'ok', 'items' => $items, 'message' => '' ) : self::state( 'empty', 'No wholesale lots are published yet.' );
	}

	private static function m_quote_list( $env ) {
		return self::state( 'ok', 'Your quote list is kept in this browser. Open it from the header to check quantities before you send it.' );
	}

	private static function m_saved_research( $env ) {
		return self::state( 'empty', 'Nothing saved yet. Use "Save" on a trend; saved items stay in this browser.' );
	}

	private static function m_saved_lists( $env ) {
		return self::state( 'empty', 'Nothing saved yet. Use "Save" on a lot; saved lists stay in this browser.' );
	}

	private static function m_pricing_tiers( $env ) {
		if ( self::gate( $env, 'prices_public' ) ) {
			return self::state( 'ok', 'Quantity-tier prices are shown on product pages. A missing, zero or out-of-date tier shows "Price on request".' );
		}
		return self::state( 'disabled', 'Products show "Price on request" while tier prices are being verified. No zero or estimated price is shown.' );
	}

	private static function m_shipping( $env ) {
		if ( 'P1' === $env['site'] ) {
			return self::state( 'disabled', 'Delivery to a UK address is included in a quoted trade price. Order tracking appears in your account once ordering opens.' );
		}
		return self::state( 'unavailable', 'Delivery estimates appear on each product once supplier lead times are connected.' );
	}

	private static function m_account_requests( $env ) {
		if ( $s = self::signin( $env ) ) {
			return $s;
		}
		$rows  = is_callable( $env['requests'] ?? null ) ? (array) call_user_func( $env['requests'], (int) $env['user']['id'] ) : array();
		$items = array();
		foreach ( $rows as $r ) {
			$items[] = array( 'key' => (string) $r['reference'], 'title' => sprintf( self::t( 'Request %s' ), $r['reference'] ), 'subtitle' => (string) $r['date'], 'badges' => array( array( 'label' => self::t( 'Received, awaiting reply' ), 'tone' => 'info' ) ) );
		}
		return $items ? array( 'state' => 'ok', 'items' => $items, 'message' => '' ) : self::state( 'empty', 'You have not sent a request yet.' );
	}

	private static function m_eu_offers( $env ) {
		return self::gate( $env, 'eu_routes' ) ? self::state( 'unavailable', 'EU offers are not connected yet.' ) : self::state( 'disabled', 'EU deliveries and EUR prices are not open yet.' );
	}

	private static function m_assistant( $env ) {
		if ( 'P1' === $env['site'] ) {
			return self::state( 'ok', 'The automated helper answers from the product page and our published terms. Hand-off to a person is not connected yet.' );
		}
		return self::state( 'unavailable', 'The assistant is not connected on this site yet.' );
	}

	private static function m_basket( $env ) {
		return self::state( 'disabled', 'Your basket is saved, but checkout is not open yet.' );
	}

	private static function m_checkout( $env ) {
		return self::gate( $env, 'checkout' ) && self::gate( $env, 'card_payments' ) ? self::state( 'ok', '' ) : self::state( 'disabled', 'Checkout opens after the payment, US pricing and sales-tax approvals.' );
	}

	private static function m_tax_estimate( $env ) {
		return self::gate( $env, 'us_tax_matrix' ) ? self::state( 'unavailable', 'Sales tax estimates are not connected yet.' ) : self::state( 'disabled', 'Estimated sales tax will be shown before checkout once state registrations are approved.' );
	}

	private static function m_returns_policy( $env ) {
		return self::gate( $env, 'returns_policy' ) ? self::state( 'ok', '' ) : self::state( 'disabled', 'The returns and refund policy is under US legal review and is not published yet.' );
	}

	private static function m_service_packages( $env ) {
		$items = array();
		foreach ( (array) ( $env['profile']['packages'] ?? array() ) as $p ) {
			$item = array( 'key' => 'pkg-' . md5( (string) $p['name'] ), 'title' => (string) $p['name'], 'badges' => array(), 'fields' => array( array( 'label' => self::t( 'Type' ), 'value' => 'A' === $p['class'] ? self::t( 'Data report' ) : ( 'B' === $p['class'] ? self::t( 'Data plus human review' ) : self::t( 'Done for you' ) ), 'name' => 'class' ) ), 'actions' => array() );
			$on   = 'on_sale' === $p['state'] && self::gate( $env, 'two_package_exception' ) && in_array( (int) $p['product_id'], array( 4352, 4353 ), true );
			if ( $on ) {
				$wc   = is_callable( $env['wc_product'] ?? null ) ? (array) call_user_func( $env['wc_product'], (int) $p['product_id'] ) : array();
				$item['badges'][] = array( 'label' => self::t( 'Available' ), 'tone' => 'ok' );
				$item['fields'][] = array( 'label' => self::t( 'Price' ), 'value' => sprintf( self::t( 'GBP %d, VAT included, one payment' ), (int) $p['price_gbp'] ), 'name' => 'price' );
				$item['actions'][] = array( 'label' => self::t( 'Order this report' ), 'url' => (string) ( $wc['url'] ?? '' ), 'enabled' => ! empty( $wc['purchasable'] ) && ! empty( $wc['url'] ), 'reason' => self::t( 'Not available in this store right now.' ) );
			} elseif ( 'closed' === $p['state'] ) {
				$item['badges'][] = array( 'label' => self::t( 'Closed' ), 'tone' => 'muted' );
			} else {
				$item['badges'][] = array( 'label' => self::t( 'Not open yet' ), 'tone' => 'muted' );
				$item['actions'][] = array( 'label' => self::t( 'Order this report' ), 'enabled' => false, 'reason' => self::t( 'This report opens after its release checks.' ) );
			}
			$items[] = $item;
		}
		return array( 'state' => 'ok', 'items' => $items, 'message' => '' );
	}

	private static function m_order_progress( $env ) {
		if ( $s = self::signin( $env ) ) {
			return $s;
		}
		$orders = is_callable( $env['orders'] ?? null ) ? (array) call_user_func( $env['orders'], (int) $env['user']['id'] ) : array();
		$items  = array();
		foreach ( $orders as $o ) {
			$items[] = array( 'key' => 'o' . (int) $o['number'], 'title' => sprintf( self::t( 'Order %d' ), (int) $o['number'] ), 'subtitle' => (string) $o['date'], 'badges' => array( array( 'label' => (string) $o['state_label'], 'tone' => 'info' ) ), 'fields' => array( array( 'label' => self::t( 'Report status' ), 'value' => self::t( 'Not connected yet: your report appears under Downloads when it is ready.' ), 'name' => 'report_state' ) ) );
		}
		return $items ? array( 'state' => 'ok', 'items' => $items, 'message' => '' ) : self::state( 'empty', 'No report orders yet.' );
	}

	private static function m_report_downloads( $env ) {
		if ( $s = self::signin( $env ) ) {
			return $s;
		}
		$rows  = is_callable( $env['reports'] ?? null ) ? (array) call_user_func( $env['reports'], (int) $env['user']['id'] ) : array();
		$items = array();
		foreach ( $rows as $r ) {
			$items[] = array( 'key' => 'r-' . t2xb_report_key( (string) $r['id'] ), 'title' => (string) $r['title'], 'subtitle' => (string) $r['date'], 'actions' => array( array( 'label' => self::t( 'Download' ), 'url' => (string) $r['url'], 'enabled' => ! empty( $r['url'] ) ) ) );
		}
		return $items ? array( 'state' => 'ok', 'items' => $items, 'message' => self::t( 'Download links are private to your account. New links expire after 15 minutes; reload the page for a fresh one.' ) ) : self::state( 'empty', 'No reports are ready yet.' );
	}

	private static function unit( $env, $feature ) {
		if ( $s = self::signin( $env ) ) {
			return $s;
		}
		$st = T2XB_Entitlements::state( (array) ( $env['grants'] ?? array() ), $env['site'], $feature, $env['now'] );
		if ( 'active' !== $st && 'active' === T2XB_Entitlements::state( (array) ( $env['grants'] ?? array() ), $env['site'], 'unit.bundle', $env['now'] ) ) {
			$st = 'active';
		}
		if ( 'expired' === $st ) {
			return self::state( 'disabled', 'Your access to this unit has expired.' );
		}
		if ( 'missing' === $st ) {
			return self::state( 'disabled', 'You do not have access to this unit. Tenant sign-up is not open yet.' );
		}
		return null;
	}

	private static function m_entitlement_compound( $env ) {
		return self::unit( $env, 'unit.compound' ) ?? self::state( 'ok', 'Access active.' );
	}

	private static function m_entitlement_predictive( $env ) {
		return self::unit( $env, 'unit.predictive' ) ?? self::state( 'ok', 'Access active.' );
	}

	private static function m_entitlement_prescriptive( $env ) {
		return self::unit( $env, 'unit.prescriptive' ) ?? self::state( 'ok', 'Access active.' );
	}

	private static function m_unit_plans( $env ) {
		$items = array();
		foreach ( (array) ( $env['profile']['units'] ?? array() ) as $u ) {
			$items[] = array( 'key' => (string) $u['key'], 'title' => (string) $u['name'], 'badges' => array( array( 'label' => self::t( 'Price not set' ), 'tone' => 'muted' ) ), 'actions' => array( array( 'label' => self::t( 'Subscribe' ), 'enabled' => false, 'reason' => self::t( 'Billing is not open.' ) ) ) );
		}
		return array( 'state' => 'ok', 'items' => $items, 'message' => '' );
	}

	private static function m_workspace( $env ) {
		if ( $s = self::signin( $env ) ) {
			return $s;
		}
		$items = array();
		foreach ( (array) ( $env['profile']['units'] ?? array() ) as $u ) {
			$st      = T2XB_Entitlements::state( (array) ( $env['grants'] ?? array() ), $env['site'], (string) $u['entitlement'], $env['now'] );
			$items[] = array( 'key' => (string) $u['key'], 'title' => (string) $u['name'], 'badges' => array( array( 'label' => 'active' === $st ? self::t( 'Active' ) : ( 'expired' === $st ? self::t( 'Expired' ) : self::t( 'No access' ) ), 'tone' => 'active' === $st ? 'ok' : 'muted' ) ) );
		}
		return array( 'state' => 'ok', 'items' => $items, 'message' => '' );
	}

	private static function adapter_list( $env, $contract, $unit, $map, $empty ) {
		if ( $unit && ( $s = self::unit( $env, $unit ) ) ) {
			return $s;
		}
		$res = T2XB_Adapters::call( $contract, array(), $env );
		if ( 'blocked' === $res['status'] ) {
			return self::state( 'unavailable', 'This service is not connected yet. Nothing here is a live result.' );
		}
		if ( 'ok' !== $res['status'] ) {
			return self::state( 'error', 'The service did not answer. Please try again later.' );
		}
		$items = array();
		foreach ( array_slice( (array) ( $res['data']['items'] ?? array() ), 0, 50 ) as $row ) {
			$items[] = call_user_func( $map, (array) $row );
		}
		return array( 'state' => $items ? 'ok' : 'empty', 'message' => $items ? '' : self::t( $empty ), 'items' => $items, 'preview' => $res['preview'], 'fetched_at' => $res['fetched_at'] ? gmdate( 'Y-m-d H:i', $res['fetched_at'] ) . ' UTC' : '' );
	}

	private static function m_job_receipts( $env ) {
		return self::adapter_list( $env, 'job_receipts', 'unit.compound', static function ( $r ) {
			return array( 'key' => (string) ( $r['ref'] ?? '' ), 'title' => (string) ( $r['job'] ?? '' ), 'badges' => array( array( 'label' => (string) ( $r['state'] ?? '' ), 'tone' => 'info' ) ), 'fields' => array( array( 'label' => 'Version', 'value' => (string) ( $r['version'] ?? '' ), 'name' => 'version' ), array( 'label' => 'Finished', 'value' => (string) ( $r['finished_at'] ?? '' ), 'name' => 'finished_at' ) ) );
		}, 'No jobs yet.' );
	}

	private static function m_forecasts( $env ) {
		return self::adapter_list( $env, 'forecasts', 'unit.predictive', static function ( $r ) {
			return array( 'key' => (string) ( $r['ref'] ?? '' ), 'title' => (string) ( $r['title'] ?? '' ), 'badges' => array( array( 'label' => 'Shadow', 'tone' => 'warn' ) ), 'fields' => array( array( 'label' => 'Horizon', 'value' => (string) ( $r['horizon'] ?? '' ), 'name' => 'horizon' ), array( 'label' => 'Model version', 'value' => (string) ( $r['model_version'] ?? '' ), 'name' => 'model_version' ), array( 'label' => 'Generated', 'value' => (string) ( $r['generated_at'] ?? '' ), 'name' => 'generated_at' ) ) );
		}, 'No forecasts yet.' );
	}

	private static function m_prescriptive_plans( $env ) {
		return self::adapter_list( $env, 'prescriptive_plans', 'unit.prescriptive', static function ( $r ) {
			return array( 'key' => (string) ( $r['ref'] ?? '' ), 'title' => (string) ( $r['title'] ?? '' ), 'badges' => array( array( 'label' => 'Needs human approval', 'tone' => 'warn' ) ), 'fields' => array( array( 'label' => 'Approval', 'value' => (string) ( $r['approval_state'] ?? 'pending' ), 'name' => 'approval_state' ) ), 'actions' => array( array( 'label' => 'Apply to my store', 'enabled' => false, 'reason' => 'exsel.ai never changes merchant accounts. Download the plan and carry it out yourself.' ) ) );
		}, 'No plans yet.' );
	}

	private static function m_output_packages( $env ) {
		return self::adapter_list( $env, 'output_packages', '', static function ( $r ) {
			return array( 'key' => (string) ( $r['ref'] ?? '' ), 'title' => (string) ( $r['title'] ?? '' ), 'badges' => array( array( 'label' => (string) ( $r['kind'] ?? '' ), 'tone' => 'info' ) ), 'fields' => array( array( 'label' => 'Generated', 'value' => (string) ( $r['generated_at'] ?? '' ), 'name' => 'generated_at' ) ) );
		}, 'No output packages yet.' );
	}

	private static function m_merchant_connection( $env ) {
		return self::state( 'disabled', 'exsel.ai never signs in to, attaches to or changes your merchant accounts. Outputs are for display, copy, download and manual use.' );
	}

	private static function trend_row( $r, $allow_pin ) {
		$fields = array(
			array( 'label' => 'Score', 'value' => isset( $r['score'] ) && is_numeric( $r['score'] ) ? (string) $r['score'] . ' (v' . (string) ( $r['score_version'] ?? '?' ) . ')' : 'Unavailable', 'name' => 'score' ),
			array( 'label' => 'Confidence', 'value' => (string) ( $r['confidence'] ?? 'Unavailable' ), 'name' => 'confidence' ),
			array( 'label' => 'Manipulation risk', 'value' => (string) ( $r['manipulation_risk'] ?? 'Unavailable' ), 'name' => 'manipulation_risk' ),
			array( 'label' => 'Freshness', 'value' => (string) ( $r['freshness'] ?? 'Unavailable' ), 'name' => 'freshness' ),
		);
		foreach ( (array) ( $r['channels'] ?? array() ) as $ch => $v ) {
			$fields[] = array( 'label' => (string) $ch, 'value' => null === $v ? 'Unavailable' : (string) $v, 'name' => 'channel' );
		}
		$linked = 'RESOLVED' === strtoupper( (string) ( $r['identity_status'] ?? '' ) );
		$badges = array( array( 'label' => $linked ? 'Linked product' : 'Unlinked trend', 'tone' => $linked ? 'ok' : 'warn' ) );
		if ( ! empty( $r['provisional'] ) ) {
			$badges[] = array( 'label' => 'Provisional', 'tone' => 'warn' );
		}
		return array(
			'key'     => (string) ( $r['ref'] ?? '' ),
			'title'   => (string) ( $r['title'] ?? '' ),
			'badges'  => $badges,
			'fields'  => $fields,
			'actions' => array(
				array( 'label' => 'Save', 'action' => 'save', 'enabled' => true, 'data' => array( 'ref' => (string) ( $r['ref'] ?? '' ), 'title' => (string) ( $r['title'] ?? '' ) ) ),
				array( 'label' => 'Create pin', 'enabled' => $linked && $allow_pin, 'action' => 'pin', 'reason' => $linked ? 'Pin creation opens after the trend feed is accepted.' : 'Unlinked trends cannot be pinned.' ),
			),
		);
	}

	private static function m_trend_feed( $env ) {
		$pin = self::gate( $env, 'trend_feed_accepted' ) && self::gate( $env, 'pin_generation' );
		return self::adapter_list( $env, 'trend_scores', '', static function ( $r ) use ( $pin ) {
			return self::trend_row( $r, $pin );
		}, 'No trends this week.' );
	}

	private static function m_unlinked_trends( $env ) {
		$view = self::m_trend_feed( $env );
		if ( isset( $view['items'] ) ) {
			$view['items'] = array_values( array_filter( $view['items'], static function ( $i ) {
				return 'Unlinked trend' === $i['badges'][0]['label'];
			} ) );
			if ( ! $view['items'] ) {
				$view['state']   = 'empty';
				$view['message'] = self::t( 'No unlinked trends.' );
			}
		}
		return $view;
	}

	private static function m_pin_preview( $env ) {
		if ( ! self::gate( $env, 'trend_feed_accepted' ) || ! self::gate( $env, 'pin_generation' ) ) {
			return self::state( 'disabled', 'Pin creation is closed until the trend feed is accepted. Nothing is published or shared.' );
		}
		return self::state( 'unavailable', 'Pin creation is not connected yet.' );
	}

	private static function m_portfolio( $env ) {
		$items = array();
		if ( self::gate( $env, 'portfolio_public' ) ) {
			foreach ( (array) ( $env['profile']['portfolio']['public_allowlist'] ?? array() ) as $p ) {
				$items[] = array( 'key' => (string) $p['name'], 'title' => (string) $p['name'], 'subtitle' => (string) ( $p['role'] ?? '' ), 'fields' => array( array( 'label' => 'Market', 'value' => (string) ( $p['market'] ?? '' ), 'name' => 'market' ) ) );
			}
			return $items ? array( 'state' => 'ok', 'items' => $items, 'message' => '' ) : self::state( 'empty', 'Project cards are not published yet.' );
		}
		if ( ! empty( $env['user']['can_preview'] ) ) {
			foreach ( (array) ( $env['profile']['portfolio']['private_preview'] ?? array() ) as $p ) {
				$items[] = array( 'key' => (string) $p['name'], 'title' => (string) $p['name'], 'subtitle' => (string) ( $p['role'] ?? '' ), 'badges' => array( array( 'label' => 'Private preview, not public', 'tone' => 'warn' ) ), 'fields' => array( array( 'label' => 'Market', 'value' => (string) ( $p['market'] ?? '' ), 'name' => 'market' ) ) );
			}
			return array( 'state' => 'ok', 'items' => $items, 'message' => self::t( 'Visible to editors only. Named project cards stay off the public site until the portfolio exception is approved.' ), 'preview' => true );
		}
		return self::state( 'empty', 'Project cards are not published yet.' );
	}

	private static function m_case_studies( $env ) {
		return self::state( 'empty', 'No case studies are published yet. Each needs operational evidence and the client\'s written permission.' );
	}

	private static function m_claims_register( $env ) {
		return self::state( 'empty', 'No figures are published until each has a recorded source, date and approver.' );
	}

	private static function m_profit_sheet_results( $env ) {
		if ( $s = self::signin( $env ) ) {
			return $s;
		}
		$res = is_callable( $env['results'] ?? null ) ? call_user_func( $env['results'], (int) $env['user']['id'] ) : null;
		if ( ! is_array( $res ) || empty( $res['lines'] ) ) {
			return self::state( 'empty', 'Upload a price list to see results here.' );
		}
		$accepted = (array) ( $env['profile']['fee_models_accepted'] ?? array() );
		$items    = array();
		foreach ( array_slice( $res['lines'], 0, 100 ) as $l ) {
			$st     = (string) ( $l['status'] ?? 'NOT_CHECKED' );
			$reasons = array( 'invalid_gtin' => 'GTIN/EAN/UPC check digit is wrong', 'invalid_asin' => 'ASIN is not 10 letters or digits', 'no_identifier' => 'no GTIN, ASIN or MPN in this row' );
			$label  = 'RESOLVED' === $st ? 'Matched' : ( 'NOT_CHECKED' === $st ? 'Not checked: matching service not connected' : ( 'INVALID' === $st ? 'Not read: ' . ( $reasons[ $l['reason'] ?? '' ] ?? 'invalid row' ) : 'Unmatched' ) );
			$fields = array();
			foreach ( array( 'gtin' => 'GTIN', 'asin' => 'ASIN', 'mpn' => 'MPN', 'brand' => 'Brand' ) as $k => $lab ) {
				if ( ! empty( $l[ $k ] ) ) {
					$fields[] = array( 'label' => $lab, 'value' => (string) $l[ $k ], 'name' => $k );
				}
			}
			foreach ( (array) ( $l['offers'] ?? array() ) as $o ) {
				$m        = (string) ( $o['marketplace'] ?? '' );
				$fields[] = array( 'label' => $m . ' price', 'value' => isset( $o['price'] ) && is_numeric( $o['price'] ) && $o['price'] > 0 ? 'USD ' . number_format( (float) $o['price'], 2 ) : 'Unavailable', 'name' => 'offer_price' );
				$fields[] = array( 'label' => $m . ' margin', 'value' => in_array( $m, $accepted, true ) && isset( $o['margin'] ) ? 'USD ' . number_format( (float) $o['margin'], 2 ) : 'Not calculated', 'name' => 'offer_margin' );
			}
			$items[] = array( 'key' => 'l' . (int) $l['line'], 'title' => ! empty( $l['title'] ) ? (string) $l['title'] : sprintf( 'Line %d', (int) $l['line'] ), 'badges' => array( array( 'label' => $label, 'tone' => 'RESOLVED' === $st ? 'ok' : ( 'INVALID' === $st ? 'bad' : 'warn' ) ) ), 'fields' => 'INVALID' === $st && ! empty( $l['raw'] ) ? array( array( 'label' => 'Value in file', 'value' => (string) $l['raw'], 'name' => 'raw' ) ) : $fields );
		}
		return array( 'state' => 'ok', 'items' => $items, 'message' => sprintf( self::t( '%1$d rows read: %2$d could not be read (listed below), %3$d blank rows skipped.' ), count( $res['lines'] ), (int) ( $res['invalid'] ?? 0 ), (int) ( $res['skipped'] ?? 0 ) ), 'preview' => ! empty( $res['preview'] ) );
	}

	private static function m_exports( $env ) {
		if ( $s = self::signin( $env ) ) {
			return $s;
		}
		$url = is_callable( $env['export_url'] ?? null ) ? (string) call_user_func( $env['export_url'], (int) $env['user']['id'] ) : '';
		if ( '' === $url ) {
			return self::state( 'empty', 'Nothing to export yet.' );
		}
		return array( 'state' => 'ok', 'message' => '', 'items' => array( array( 'key' => 'export', 'title' => 'Latest results (CSV)', 'actions' => array( array( 'label' => 'Download CSV', 'url' => $url, 'enabled' => true ) ) ) ) );
	}

	private static function m_api_docs( $env ) {
		return array(
			'state'   => 'ok',
			'message' => self::t( 'The API is not open for sign-up yet. This is the planned request and response shape.' ),
			'code'    => array(
				array( 'label' => 'Request', 'body' => "POST /v1/match\nAuthorization: Bearer <your API key>\nContent-Type: application/json\n\n{\"gtin\": \"00012345678905\"}\n\n# or {\"asin\": \"B000000000\", \"marketplace\": \"amazon_us\"}\n# or {\"mpn\": \"ABC-123\", \"brand\": \"Example\"}\n# or {\"url\": \"https://...\"}" ),
				array( 'label' => 'Response (matched)', 'body' => "{\n  \"status\": \"resolved\",\n  \"attributes\": {\"gtin\": \"00012345678905\", \"asin\": \"B000000000\", \"mpn\": \"ABC-123\", \"brand\": \"Example\"},\n  \"confidence\": \"exact_key\",\n  \"evidence\": [\"gtin\"],\n  \"offers\": [{\"marketplace\": \"amazon_us\", \"price\": null, \"stock\": null, \"seller_count\": null, \"margin\": \"not_calculated\"}]\n}" ),
				array( 'label' => 'Response (no match)', 'body' => "{\n  \"status\": \"unresolved\"\n}" ),
			),
		);
	}

	private static function m_watch( $env ) {
		return self::gate( $env, 'watch' ) ? self::state( 'unavailable', 'Watch is not connected yet.' ) : self::state( 'disabled', 'Watch (daily refresh and webhooks) is not sold until it passes acceptance.' );
	}

	private static function m_plans( $env ) {
		$items = array();
		foreach ( (array) ( $env['profile']['plans'] ?? array() ) as $p ) {
			$items[] = array( 'key' => t2xb_plan_key( (string) $p['name'] ), 'title' => (string) $p['name'], 'badges' => array( array( 'label' => 'Proposed price, not final', 'tone' => 'warn' ) ), 'fields' => array( array( 'label' => 'Proposed price', 'value' => 'USD ' . (int) $p['price_usd'], 'name' => 'proposed_price' ), array( 'label' => 'Price-list lines', 'value' => (string) $p['lines'], 'name' => 'lines' ), array( 'label' => 'Access', 'value' => (string) $p['access'], 'name' => 'access' ) ), 'actions' => array( array( 'label' => 'Choose plan', 'enabled' => false, 'reason' => 'Sign-up and billing are not open.' ) ) );
		}
		return array( 'state' => 'ok', 'items' => $items, 'message' => self::t( 'US sales tax may be added where the subscription is taxable.' ) );
	}

	private static function m_entitlements( $env ) {
		if ( $s = self::signin( $env ) ) {
			return $s;
		}
		foreach ( array( 'plan.business', 'plan.pro', 'plan.starter', 'plan.free' ) as $plan ) {
			$st = T2XB_Entitlements::state( (array) ( $env['grants'] ?? array() ), $env['site'], $plan, $env['now'] );
			if ( 'active' === $st ) {
				return self::state( 'ok', sprintf( self::t( 'Plan: %s.' ), ucfirst( substr( $plan, 5 ) ) ) );
			}
			if ( 'expired' === $st ) {
				return self::state( 'disabled', 'Your plan has expired.' );
			}
		}
		return self::state( 'disabled', 'No plan on this account. Sign-up is not open yet.' );
	}

	private static function m_usage( $env ) {
		return self::state( 'unavailable', 'Usage metering is not connected yet.' );
	}
}

/** A stable item key from a report id. */
function t2xb_report_key( $id ) {
	return strtolower( (string) preg_replace( '/[^a-z0-9-]+/i', '-', $id ) );
}

/** A stable key from a plan name. */
function t2xb_plan_key( $name ) {
	return strtolower( (string) preg_replace( '/[^a-z0-9]+/i', '-', $name ) );
}
