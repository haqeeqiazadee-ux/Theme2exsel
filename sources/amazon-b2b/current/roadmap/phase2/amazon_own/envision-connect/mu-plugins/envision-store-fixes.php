<?php
/**
 * Plugin Name: Envision Connect — store fixes
 * Description: Store-level settings on top of theme2exsel: list every published product, advertise only pages that exist, never store a blank display name, and keep the account page inside a phone screen.
 */

defined( 'ABSPATH' ) || exit;

/*
 * Founder 2026-11-21: priced products show their price to every visitor, but the theme's category, search and listing
 * intros and its fallback product meta description still said every product is priced on enquiry. The live theme is
 * ahead of the repo copy and is not edited, so its sentences are swapped here by their source text. Placeholders are
 * kept. This store runs one language (see the hreflang note below).
 */
function envision_pricing_copy(): array {
	return array(
		'%s products, supplied to trade with pricing on enquiry; delivery to the UK and the Netherlands.'
			=> '%s products for trade buyers: prices shown where available, a quote for the rest; delivery to the UK and the Netherlands.',
		', supplied to trade with pricing on enquiry. Browse by department or brand, add what you need to a quote list, and we reply with trade pricing, availability and lead time.'
			=> ', supplied to trade. Prices are shown where available; for anything else, add it to a quote list and we reply with trade pricing, availability and lead time.',
		'. Pricing is on enquiry: add items to a quote list and we reply with trade pricing.'
			=> '. Prices are shown where available; for anything else, add it to a quote list and we reply with trade pricing.',
		'%s: specifications, documents and trade terms. Pricing on enquiry.'
			=> '%s: specifications, documents and trade terms.',
	);
}

add_filter(
	'gettext',
	static function ( $translation, $text, $domain ) {
		if ( 'theme2exsel' !== $domain ) {
			return $translation;
		}
		static $copy = null;
		if ( null === $copy ) {
			$copy = envision_pricing_copy();
		}
		return isset( $copy[ $text ] ) ? $copy[ $text ] : $translation;
	},
	10,
	3
);

/*
 * The theme's name gate rejects many ordinary product names, usually for their model numbers. Hiding them removed
 * about one product in six from the listings while the counts still included them. They are listed under the
 * theme's safe name (the SKU), so the rejected title itself is still not displayed.
 */
add_filter( 'theme2exsel_list_gated_titles', '__return_true' );

/*
 * This store runs one language at one address. The theme's alternate tags point search engines at
 * /de/, /fr/ and others, which do not exist here and return 404.
 */
add_action(
	'after_setup_theme',
	static function () {
		remove_action( 'wp_head', 'theme2exsel_locale_hreflang_tags', 6 );
	}
);

/* The shop page is the home page, so /shop/ is a 404 and must not be in the product sitemap. */
add_filter(
	'wpseo_sitemap_post_type_archive_link',
	static function ( $url, $post_type ) {
		return 'product' === $post_type ? false : $url;
	},
	10,
	2
);

/*
 * A blank display name shows as "Hello," and "Signed in as ." across the account pages. Fall back to the
 * customer's name, then the login, which is WordPress's own default.
 */
add_filter(
	'wp_pre_insert_user_data',
	static function ( $data, $update, $user_id, $userdata ) {
		if ( '' !== trim( (string) ( $data['display_name'] ?? '' ) ) ) {
			return $data;
		}
		$first = (string) ( $userdata['first_name'] ?? '' );
		$last  = (string) ( $userdata['last_name'] ?? '' );
		if ( $user_id ) {
			$first = '' !== trim( $first ) ? $first : (string) get_user_meta( $user_id, 'first_name', true );
			$last  = '' !== trim( $last ) ? $last : (string) get_user_meta( $user_id, 'last_name', true );
		}
		$name                 = trim( $first . ' ' . $last );
		$data['display_name'] = '' !== $name ? $name : (string) ( $userdata['user_login'] ?? $data['user_login'] ?? '' );
		return $data;
	},
	10,
	4
);

/* The account grid's one automatic column grew to fit the tab list, so the whole page scrolled sideways on phones. */
add_action(
	'wp_head',
	static function () {
		if ( function_exists( 'is_account_page' ) && is_account_page() ) {
			echo '<style id="envision-account-grid">.woocommerce-account main .woocommerce{grid-template-columns:minmax(0,1fr)}</style>' . "\n";
		}
	}
);

/*
 * Basket quantity is capped at real stock (founder 2026-11-11, replacing the 2026-11-06 "backorders on every product"
 * ruling): a product that tracks stock takes no backorders, so WooCommerce refuses any add that would take the basket
 * past the units in stock ("we have 200 in stock and you already have 168 in your basket"). A product that does not
 * track stock keeps its own setting.
 */
foreach ( array( 'woocommerce_product_get_backorders', 'woocommerce_product_variation_get_backorders' ) as $envision_backorder_hook ) {
	add_filter(
		$envision_backorder_hook,
		static function ( $value, $product ) {
			return ( $product instanceof WC_Product && $product->get_manage_stock() ) ? 'no' : $value;
		},
		10,
		2
	);
}
unset( $envision_backorder_hook );

/* The quantity box starts at the product's minimum order, so a buyer sees it before adding to the basket. */
add_filter(
	'woocommerce_quantity_input_args',
	static function ( $args, $product ) {
		$moq = $product instanceof WC_Product ? absint( $product->get_meta( 'ff_moq', true ) ) : 0;
		if ( $moq > 1 ) {
			$args['min_value'] = max( $moq, (int) ( $args['min_value'] ?? 0 ) );
			if ( (int) ( $args['input_value'] ?? 0 ) < $moq ) {
				$args['input_value'] = $moq;
			}
		}
		return $args;
	},
	PHP_INT_MAX, // Last: the min-max quantity plugin and another late filter reset the box to 1.
	2
);
add_action(
	'woocommerce_before_add_to_cart_quantity',
	static function () {
		global $product;
		$moq = $product instanceof WC_Product ? absint( $product->get_meta( 'ff_moq', true ) ) : 0;
		if ( $moq > 1 ) {
			// One line per page: the theme prints it under the price; this prints it only when the theme did not.
			if ( function_exists( 'theme2exsel_pdp_moq_line' ) ) {
				echo theme2exsel_pdp_moq_line( $product ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
			} else {
				/* translators: %s: minimum order quantity */
				echo '<p class="bb__note">' . esc_html( sprintf( __( 'Minimum order: %s', 'theme2exsel' ), number_format_i18n( $moq ) ) ) . '</p>';
			}
		}
	}
);

/**
 * The company block on every customer email. Facts are the ones published in the Terms of Sale.
 *
 * $on_dark is true when the block replaces "Get in Touch" inside the template's navy footer row (#162447),
 * false when it is appended under the light email body. Each colour passes WCAG AA on its background
 * (navy: white 15.3:1, #cbd5e1 10.3:1, #5eead4 10.3:1, #94a3b8 6.0:1). The address and phone numbers are
 * explicit links with their own colour, so Gmail never turns them into blue underlined links on the navy band.
 */
function envision_email_company_html( $on_dark = false ) {
	$c = $on_dark
		? array( 'name' => '#ffffff', 'text' => '#cbd5e1', 'muted' => '#94a3b8', 'link' => '#5eead4', 'rule' => '#2c3a63' )
		: array( 'name' => '#0f172a', 'text' => '#475569', 'muted' => '#64748b', 'link' => '#0f766e', 'rule' => '#e2e8f0' );
	$font = 'font-family:Helvetica,Arial,sans-serif;';
	$link = static function ( $href, $label, $color, $weight = '400' ) {
		return '<a href="' . esc_url( $href, array( 'https', 'mailto', 'tel' ) ) . '" style="color:' . $color . ';text-decoration:none;font-weight:' . $weight . ';">' . $label . '</a>';
	};
	$dot  = '<span style="color:' . $c['muted'] . ';padding:0 6px;">&middot;</span>';
	$cell = static function ( $style, $html ) use ( $font ) {
		return '<tr><td align="center" style="' . $font . $style . '">' . $html . '</td></tr>';
	};
	$maps = 'https://www.google.com/maps/search/?api=1&query=' . rawurlencode( 'Lange Kleiweg 62 B, Rijswijk, Netherlands' );

	return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;margin:0;">'
		. $cell( 'padding:6px 0 14px;font-size:18px;line-height:24px;font-weight:700;letter-spacing:0.3px;color:' . $c['name'] . ';', 'Envision Connect B.V.' )
		. $cell(
			'padding:0 0 4px;font-size:14px;line-height:22px;',
			$link( 'mailto:sales@envision-connect.com', 'sales@envision-connect.com', $c['link'], '700' )
		)
		. $cell(
			'padding:0 0 18px;font-size:14px;line-height:22px;color:' . $c['text'] . ';',
			$link( 'tel:+3197006548145', 'NL +31 970 065 481 45', $c['text'] ) . $dot . $link( 'tel:+442046467221', 'UK ' . ( function_exists( 'envision_uk_phone_shown' ) ? envision_uk_phone_shown() : '+442046467221' ), $c['text'] )
		)
		. '<tr><td style="padding:0 60px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td height="1" style="height:1px;line-height:1px;font-size:1px;background-color:' . $c['rule'] . ';">&nbsp;</td></tr></table></td></tr>'
		. $cell( 'padding:18px 0 4px;font-size:13px;line-height:20px;', $link( $maps, 'Campus Seven Cities, Lange Kleiweg 62 B, Rijswijk, The Netherlands', $c['text'] ) )
		. $cell( 'padding:0 0 14px;font-size:12px;line-height:18px;color:' . $c['muted'] . ';', 'KvK 42063966' . $dot . 'VAT NL869541894B01' . $dot . 'UK VAT GB526156202' )
		. $cell( 'padding:0 0 6px;font-size:13px;line-height:20px;', $link( 'https://envision-connect.com', 'envision-connect.com', $c['name'], '700' ) )
		. '</table>';
}

/** Bank details for an order waiting on a bank transfer. The email template does not print them, so the buyer could not pay. */
function envision_email_bank_html( $order ) {
	if ( ! $order instanceof WC_Order || 'bacs' !== $order->get_payment_method() || ! $order->has_status( 'on-hold' ) ) {
		return '';
	}
	// Each account is its own set of rows, so fields from one account never mix with another's.
	$accounts = array();
	foreach ( (array) get_option( 'woocommerce_bacs_accounts', array() ) as $account ) {
		$rows = array();
		foreach ( array( 'Account name' => 'account_name', 'Bank' => 'bank_name', 'Account number' => 'account_number', 'Sort code' => 'sort_code', 'IBAN' => 'iban', 'BIC' => 'bic' ) as $label => $key ) {
			if ( ! empty( $account[ $key ] ) ) {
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
	$font  = 'font-family:Helvetica,Arial,sans-serif;';
	$table = static function ( $rows ) use ( $font ) {
		$html = '';
		foreach ( $rows as $label => $value ) {
			$html .= '<tr><td style="' . $font . 'padding:5px 12px 5px 0;font-size:14px;line-height:20px;color:#64748b;white-space:nowrap;vertical-align:top;">' . esc_html( $label ) . '</td>'
				. '<td style="' . $font . 'padding:5px 0;font-size:15px;line-height:20px;color:#0f172a;font-weight:700;">' . $value . '</td></tr>';
		}
		return '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;margin:0 0 6px;">' . $html . '</table>';
	};
	$body = $table( array( 'Amount to pay' => wp_kses_post( $order->get_formatted_order_total() ), 'Payment reference' => esc_html( $order->get_order_number() ) ) );
	foreach ( $accounts as $n => $rows ) {
		if ( count( $accounts ) > 1 ) {
			$body .= '<p style="' . $font . 'margin:10px 0 2px;font-size:13px;line-height:18px;font-weight:700;color:#0f766e;">Account ' . ( $n + 1 ) . '</p>';
		}
		$body .= $table( $rows );
	}
	return '<div style="' . $font . 'margin:22px 0 0;padding:18px 20px;background:#ffffff;border:2px solid #0f766e;border-radius:8px;text-align:left;">'
		. '<p style="margin:0 0 4px;font-size:17px;line-height:22px;font-weight:700;color:#0f172a;">Pay by bank transfer</p>'
		. '<p style="margin:0 0 10px;font-size:14px;line-height:20px;color:#334155;">Please quote the payment reference so we can match your payment to this order.</p>'
		. $body . '</div>';
}

/* Branding for the final email. The customizer template shows a very small logo, dead social icons and no company details. */
add_filter(
	'woocommerce_mail_callback_params',
	static function ( $params, $email ) {
		if ( ! is_array( $params ) || empty( $params[2] ) || ! is_string( $params[2] ) ) {
			return $params;
		}
		$html  = $params[2];
		$logo  = 'https://envision-connect.com/wp-content/uploads/2026/06/envision-connect-logo-new-cropped.png';
		$clean = preg_replace_callback(
			'#<img\b[^>]*envision-2\.png[^>]*>#i',
			static function ( $tag ) use ( $logo ) {
				return '<img src="' . esc_url( $logo ) . '" alt="Envision Connect" width="240" style="display:block;margin:0 auto;width:240px;max-width:100%;height:auto;border:0;">';
			},
			$html
		);
		$html  = null === $clean ? $html : $clean;
		$clean = preg_replace( '#<a\b[^>]*href="\#"[^>]*>\s*<img\b[^>]*alt="(?:facebook|twitter|instagram)"[^>]*>\s*</a>#i', '', $html );
		$html  = null === $clean ? $html : $clean;
		$order  = ( is_object( $email ) && isset( $email->object ) && $email->object instanceof WC_Order ) ? $email->object : null;
		$filled = array();
		if ( function_exists( 'envision_email_fill_blocks' ) ) {
			list( $html, $filled ) = envision_email_fill_blocks( $html, $order, $email );   // [[env:*]] markers in the templates (envision-email-blocks.php)
		}
		if ( in_array( 'invoice', $filled, true ) ) {
			$clean = preg_replace( '#<p class="envision-invoice-link"[^>]*>.*?</p>#is', '', $html );   // the invoice button replaces the small link
			$html  = null === $clean ? $html : $clean;
		}
		$bank = in_array( 'bank', $filled, true ) ? '' : envision_email_bank_html( $order );   // already shown in the body
		$count = 0;
		$clean = preg_replace_callback(
			'#<p\b[^>]*>\s*<span\b[^>]*>\s*Get in Touch\s*</span>\s*</p>#i',
			static function () use ( $bank ) {
				return $bank . envision_email_company_html( true );
			},
			$html,
			1,
			$count
		);
		if ( null !== $clean && $count ) {
			$html = $clean;
		} elseif ( false !== stripos( $html, '</body>' ) ) {
			$html = str_ireplace( '</body>', '<div style="max-width:600px;margin:0 auto;">' . $bank . envision_email_company_html( false ) . '</div></body>', $html );
		} else {
			$html .= $bank . envision_email_company_html( false );
		}
		$params[2] = $html;
		return $params;
	},
	1000,
	2
);
