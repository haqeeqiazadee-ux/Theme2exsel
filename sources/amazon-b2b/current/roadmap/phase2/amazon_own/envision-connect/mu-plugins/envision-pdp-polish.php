<?php
/**
 * Plugin Name: Envision Connect — product page polish
 * Description: Fixes from the 2026-11-13 customer E2E and the 2026-11-14 design pass, on top of theme2exsel's v2 product
 * page: one card entry in the Payment row, a readable price in the sticky bar, an inline minimum-order message at the
 * quantity box, uncropped images in the product card rows, a smaller title, the cookie button kept off the sticky bar,
 * and an "Order received" heading on the thank-you page.
 */

defined( 'ABSPATH' ) || exit;

/** True on a single product page on the front end. */
function envision_pdp_is_product() {
	return ! is_admin() && function_exists( 'is_product' ) && is_product();
}

/*
 * Payment row: Stripe ("Credit / Debit Card"), PayPal ("Debit & Credit Cards") and WooPayments ("Card") each add a card
 * gateway, so the row read "Credit / Debit Card, UK bank transfer, Debit & Credit Cards". On the product page every card
 * gateway is named the same way, so the theme's de-duplication leaves one. Stripe Link (an express wallet, shown as
 * "Link") is left out of the row. Checkout keeps the gateways' own titles.
 */
add_filter(
	'woocommerce_gateway_title',
	static function ( $title, $id = '' ) {
		if ( ! envision_pdp_is_product() ) {
			return $title;
		}
		if ( 'stripe_link' === $id ) {
			return '';
		}
		$plain = strtolower( html_entity_decode( wp_strip_all_tags( (string) $title ), ENT_QUOTES, 'UTF-8' ) );
		if ( in_array( $id, array( 'stripe', 'woocommerce_payments', 'ppcp-credit-card-gateway', 'ppcp-axo-gateway' ), true ) || preg_match( '/\bcards?\b/', $plain ) ) {
			return 'Debit and credit cards';
		}
		return $title;
	},
	20,
	2
);

/*
 * Product card rows (similar products, more from the brand): WooCommerce's thumbnail size is a hard 1:1 crop, so a wide
 * picture such as a maker's logo lost both ends ("ontou", "ERRY"). On the product page the cards use the uncropped
 * medium size instead, when the file exists.
 */
add_filter(
	'wp_get_attachment_image_src',
	static function ( $image, $attachment_id, $size ) {
		if ( 'woocommerce_thumbnail' !== $size || ! envision_pdp_is_product() || ! image_get_intermediate_size( $attachment_id, 'medium' ) ) {
			return $image;
		}
		$medium = image_downsize( $attachment_id, 'medium' );
		return $medium ? $medium : $image;
	},
	10,
	3
);

/*
 * Category pages on a phone: the banner is fixed at 96px tall, so "Kit out your business with keyboard & mouse sets"
 * (four lines at 20px) was cut off at the top and bottom. On phones it now grows with its text.
 */
add_action(
	'wp_head',
	static function () {
		if ( is_admin() ) {
			return;
		}
		echo '<style id="envision-catv2-phone">@media (max-width:767px){'
			. '.cv2-hero{height:auto;min-height:96px}'
			. '.cv2-hero__img{height:auto;align-self:stretch;flex-basis:76px}'
			. '.cv2-hero__txt{padding:12px 8px}'
			. '.cv2-hero__txt p{font-size:18px;line-height:1.2;margin:0 0 6px}'
			. '.cv2-hero__txt a{font-size:15px}'
			. '}</style>' . "\n";
	},
	99
);

/* "Minimum order: 8" becomes "Minimum order: 8 units", and on a priced product page "Minimum order: 8 units, total £X incl. VAT (£Y excl. VAT)":
 * the price of the minimum lot, from the same price view as the buy box (envision-seo.php, envision_seo_moq_lot_text). Plain text, in the initial HTML. */
add_filter(
	'gettext_theme2exsel',
	static function ( $translation, $text ) {
		if ( 'Minimum order: %s' === $text ) {
			$lot = ( function_exists( 'envision_seo_moq_lot_text' ) && function_exists( 'is_product' ) && is_product() && function_exists( 'wc_get_product' ) )
				? envision_seo_moq_lot_text( wc_get_product( get_queried_object_id() ) )
				: '';
			return 'Minimum order: %s units' . $lot;
		}
		// The category page's circle row lists sub-categories and then brands; on a leaf category it is brands only.
		if ( 'Featured categories' === $text ) {
			return 'Shop by category or brand';
		}
		if ( ! did_action( 'wp' ) || ! function_exists( 'is_wc_endpoint_url' ) || ! is_wc_endpoint_url( 'order-received' ) ) {
			return $translation;
		}
		// The thank-you page is the checkout page, so it carried the "Checkout" heading and the checkout intro.
		if ( 'Checkout' === $text ) {
			return 'Order received';
		}
		if ( 0 === strpos( $text, 'Your details, delivery and payment on one page.' ) ) {
			return 'Your order details and payment instructions are below.';
		}
		return $translation;
	},
	20,
	2
);

/*
 * R47-B: two lines on a priced lot's buy box, added through the theme's theme2exsel_pdp_buybox_html filter.
 * 1) The delivery estimate beside "In stock", in the words of /delivery/ ("Estimated delivery to a UK mainland address is 1 to 6
 *    working days"). Only where the page says In stock: an "Availability on request" lot makes no delivery promise.
 * 2) The seller row: legal name, "an independent reseller", and a link to the returns and cancellation terms (the returns policy page).
 * Both are plain text in the initial HTML; a buy box without the availability line (quote-only lots, which also print bb__price) and any other language (the theme's
 * "In stock" is translated) are returned untouched.
 */
const ENVISION_PDP_ETA = 'Estimated delivery: 1-6 working days, UK mainland';

function envision_pdp_buybox_lines( $html, $returns_url = '' ) {
	$html = (string) $html;
	if ( false === strpos( $html, 'class="bb__avail"' ) ) { // the availability line exists only in the priced branch; a quote-only box also prints bb__price
		return $html;
	}
	if ( false === strpos( $html, 'bb__eta' ) ) {
		$html = preg_replace( '#(<div class="bb__avail">In stock</div>)#', '$1<p class="bb__eta">' . esc_html( ENVISION_PDP_ETA ) . '</p>', $html, 1 );
	}
	if ( false === strpos( $html, 'independent reseller' ) ) {
		$link = '' !== $returns_url ? ' <a href="' . esc_url( $returns_url ) . '">' . esc_html( 'Returns and cancellation terms' ) . '</a>' : '';
		$html = preg_replace_callback(
			'#(<th scope="row">Sold by</th><td>)([^<]+)(</td>)#',
			static function ( $m ) use ( $link ) {
				return $m[1] . $m[2] . ', an independent reseller.' . $link . $m[3];
			},
			$html,
			1
		);
	}
	return $html;
}

add_filter(
	'theme2exsel_pdp_buybox_html',
	static function ( $html ) {
		$t = function_exists( 'theme2exsel_term' ) ? theme2exsel_term( 3 ) : null;
		return envision_pdp_buybox_lines( $html, is_array( $t ) ? (string) ( $t['url'] ?? '' ) : '' );
	},
	20
);

add_action(
	'wp_head',
	static function () {
		if ( ! envision_pdp_is_product() ) {
			return;
		}
		echo '<style id="envision-pdp-polish">'
			// A product title of 80+ characters ran to four lines at 36px and pushed the price below the fold.
			. '@media (min-width:1100px){.single-product .pdp__head .ttl{font-size:30px;line-height:1.2;letter-spacing:-.015em}}'
			// Maker tiles: auto-fill left empty tracks to the right of four tiles; auto-fit spreads them across the row.
			. '.single-product .v2tiles{grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}'
			// The cookie settings button sat on top of the sticky bar's product picture.
			. '.single-product .xsc-fab{bottom:88px}'
			// Sticky bar price: two lines (net, then total) instead of one run-on string.
			. '.sticky__price{display:flex;flex-direction:column;align-items:flex-end;gap:2px;white-space:nowrap}'
			. '.sticky__gross{font-weight:400;font-size:13px;color:var(--ink-2,#374151)}'
			// Minimum-order message under the quantity box.
			. '.bb__qtymsg{margin:8px 0 0;padding:8px 10px;border-radius:6px;background:#fff4e5;color:#7a3e00;font-size:14px;line-height:1.35}'
			. '.bb__qtymsg[hidden]{display:none}'
			. '.bb form.cart .qty.is-invalid{border-color:#b45309;box-shadow:0 0 0 2px rgba(180,83,9,.25)}'
			// Quantity price table (Tier Pricing Table plugin): the browser centred the headings while the cells sat
			// left, so "Quantity", "Discount (%)" and "Price" did not line up with their figures. Each heading now
			// takes its column's alignment: text columns left, the price column right with even-width digits.
			. '.single-product .tiered-pricing-table th,.single-product .tiered-pricing-table td{text-align:left}'
			. '.single-product .tiered-pricing-table th:last-child,.single-product .tiered-pricing-table td:last-child{text-align:right;font-variant-numeric:tabular-nums}'
			. '</style>' . "\n";
	},
	99
);

add_action(
	'wp_footer',
	static function () {
		if ( ! envision_pdp_is_product() ) {
			return;
		}
		?>
<script id="envision-pdp-polish-js">(function(){
var s=document.querySelector('.sticky .sticky__price'),p=document.querySelector('#col-buybox .bb__price'),busy=false;
function sticky(){if(!s||!p||busy)return;var m=p.querySelector('.t2x-price__main'),g=p.querySelector('.t2x-price__line--gross .woocommerce-Price-amount');if(!m)return;
 busy=true;s.textContent='';var a=document.createElement('span');a.className='sticky__net';a.textContent=m.textContent.replace(/\s+/g,' ').trim();s.appendChild(a);
 if(g){var b=document.createElement('span');b.className='sticky__gross';b.textContent=g.textContent.replace(/\s+/g,' ').trim()+' incl. VAT';s.appendChild(b);}busy=false;}
sticky();
if(p&&window.MutationObserver){new MutationObserver(sticky).observe(p,{childList:true,subtree:true,characterData:true});}
var f=document.querySelector('#col-buybox form.cart'),q=f&&f.querySelector('input.qty');if(!q)return;
var msg=document.createElement('p');msg.className='bb__qtymsg';msg.id=(q.id||'qty')+'-msg';msg.setAttribute('role','alert');msg.hidden=true;
(q.closest('.quantity')||q).insertAdjacentElement('afterend',msg);q.setAttribute('aria-describedby',msg.id);
function num(n,d){var v=parseFloat(q.getAttribute(n));return isFinite(v)&&v>0?v:d;}
function check(){var min=num('min',1),max=num('max',0),step=num('step',1),v=Number(q.value),t='';
 if(!q.value||!isFinite(v)||v<min||Math.floor(v)!==v){t=min>1?'The minimum order for this product is '+min+' units.':'Enter a quantity of 1 or more.';}
 else if(max&&v>max){t='We can take up to '+max+' units online. Ask a question for a larger quantity.';}
 else if(step>1&&Math.abs(((v-min)/step)-Math.round((v-min)/step))>1e-9){t='This product is sold in steps of '+step+' units, for example '+min+', '+(min+step)+' or '+(min+2*step)+'.';}
 msg.textContent=t;msg.hidden=!t;q.classList.toggle('is-invalid',!!t);if(q.setCustomValidity)q.setCustomValidity(t);return !t;}
q.addEventListener('input',check);q.addEventListener('change',check);q.addEventListener('invalid',check);
f.addEventListener('submit',function(e){if(!check()){e.preventDefault();q.focus();}},true);
// Variable products: WooCommerce rewrites min, max and step when an option is chosen or reset.
if(window.MutationObserver){new MutationObserver(function(){if(q.value)check();}).observe(q,{attributes:true,attributeFilter:['min','max','step']});}
if(window.jQuery){window.jQuery(f).on('found_variation reset_data',function(){setTimeout(function(){if(q.value)check();},0);});}
})();</script>
		<?php
	},
	100
);
