<?php
/** Envision's first-party information and enquiry pages in the theme2exsel shell. */
defined( 'ABSPATH' ) || exit;

$slug = (string) get_post_field( 'post_name', get_queried_object_id() );
$product_id = isset( $_GET['product_id'] ) && is_scalar( $_GET['product_id'] ) ? absint( $_GET['product_id'] ) : 0;
$source_id = isset( $_GET['source_id'] ) ? absint( $_GET['source_id'] ) : 0;
$intent = isset( $_GET['intent'] ) && 'question' === $_GET['intent'] ? 'question' : 'quote';
$status = isset( $_GET['enquiry_status'] ) ? sanitize_key( $_GET['enquiry_status'] ) : '';
$message_draft = isset( $_GET['message'] ) && is_scalar( $_GET['message'] ) ? mb_substr( sanitize_textarea_field( wp_unslash( $_GET['message'] ) ), 0, 1800 ) : '';
get_header();
$product = envision_public_product_context( $product_id );
$return_url = add_query_arg( array_filter( array( 'intent' => $intent, 'product_id' => $product ? $product_id : 0, 'source_id' => $source_id, 'message' => $message_draft ) ), home_url( '/trade-enquiry/' ) );
$account_url = add_query_arg( 'enquiry_return', rawurlencode( $return_url ), theme2exsel_route( 'account' ) );
?>
<main id="main" class="wrap envision-page">
<?php theme2exsel_breadcrumb(); ?>
<?php if ( 'about-us' === $slug ) : ?>
	<section class="envision-page__hero" aria-labelledby="envision-page-title">
		<p class="envision-page__eyebrow">Envision Connect · business technology</p>
		<h1 id="envision-page-title">Technology sourcing for trade buyers</h1>
		<p>Envision Connect helps resellers and businesses source computer components, memory, storage, networking equipment, monitors, printers and consumables. Our catalogue is built for practical product comparison and quotation.</p>
		<div class="envision-page__actions"><a class="btn btn--primary" href="<?php echo esc_url( theme2exsel_route( 'shop' ) ); ?>">Browse the catalogue</a><a class="btn btn--secondary" href="<?php echo esc_url( home_url( '/how-trade-buying-works/' ) ); ?>">How trade buying works</a></div>
	</section>
	<section class="envision-page__grid" aria-label="What we do">
		<article><span class="envision-page__number">01</span><h2>Find the right product</h2><p>Search by category, manufacturer or model. Product pages show available specifications and a reference you can use in your enquiry.</p></article>
		<article><span class="envision-page__number">02</span><h2>Request a trade quote</h2><p>Tell us the products, quantities and delivery destination. We confirm price, availability and lead time in a written quotation.</p></article>
		<article><span class="envision-page__number">03</span><h2>Buy with clear terms</h2><p>Your quote sets out the commercial details before you decide to order. Account holders can keep their enquiries and orders in one place.</p></article>
	</section>
	<section class="envision-page__panel"><h2>Talk to our team</h2><p>Have a specific model or project in mind? Give us the details and we will reply from the sales team.</p><a class="btn btn--primary" href="<?php echo esc_url( home_url( '/contact-us/' ) ); ?>">Contact Envision Connect</a></section>
<?php elseif ( 'how-trade-buying-works' === $slug ) : ?>
	<section class="envision-page__hero"><p class="envision-page__eyebrow">A clear route from product to quote</p><h1>How trade buying works</h1><p>Browse the catalogue, request the items you need and review a written quotation before ordering. Prices, availability, delivery charges and lead times are confirmed for your request.</p><div class="envision-page__actions"><a class="btn btn--primary" href="<?php echo esc_url( theme2exsel_route( 'shop' ) ); ?>">Find a product</a><a class="btn btn--secondary" href="<?php echo esc_url( envision_enquiry_url() ); ?>">Ask for a quote</a></div></section>
	<div class="envision-page__grid envision-page__grid--steps"><section id="business"><span class="envision-page__number">01</span><h2>Send your request</h2><p>No account needed: send the part numbers, quantities and delivery postcode. A free trade account lets you see trade prices and order online.</p></section><section id="price"><span class="envision-page__number">02</span><h2>Ask for a quotation</h2><p>Open a product page and send the product reference, quantity and your message through the enquiry form. We reply with the current commercial terms.</p></section><section id="delivery"><span class="envision-page__number">03</span><h2>Confirm delivery and payment</h2><p>Tell us the destination and any delivery constraints. Shipping options, timing, taxes and payment terms depend on the confirmed quotation.</p></section></div>
	<section class="envision-page__panel" id="returns"><h2>Returns and warranty</h2><p>Raise a return, damage or warranty question with the product and order reference. We will explain the applicable process and the terms for your order.</p><?php $returns_url = theme2exsel_route( 'returns' ); if ( $returns_url ) : ?><a href="<?php echo esc_url( $returns_url ); ?>">Read the returns policy</a><?php endif; ?></section>
	<section class="envision-page__panel" id="warranty"><h2>Need a person to help?</h2><p>Our sales team can clarify specifications, availability or how a quote applies to your order.</p><a class="btn btn--primary" href="<?php echo esc_url( home_url( '/contact-us/' ) ); ?>">Contact the team</a></section>
<?php else : ?>
<?php
	$is_contact = 'contact-us' === $slug;
	$wc_product = $product && function_exists( 'wc_get_product' ) ? wc_get_product( $product['id'] ) : null;
	$price_line = $wc_product && function_exists( 'theme2exsel_price_or_enquiry_html' ) ? trim( wp_strip_all_tags( theme2exsel_price_or_enquiry_html( $wc_product, 'listing' ) ) ) : '';
	$wa_text = $product
		? sprintf( 'Hello Envision Connect, I would like a trade quote for %s (SKU %s).', wp_strip_all_tags( $product['name'] ), $product['sku'] )
		: 'Hello Envision Connect, I have a trade enquiry.';
	$heading = $is_contact ? 'Contact Envision Connect' : ( 'question' === $intent ? 'Ask about this product' : 'Request a trade quote' );
	?>
	<section class="envision-enquiry__hero" aria-labelledby="envision-enquiry-h">
		<div class="envision-enquiry__intro">
			<p class="envision-page__eyebrow"><?php echo $is_contact ? 'Speak to our sales team' : 'Trade enquiry'; ?></p>
			<h1 id="envision-enquiry-h"><?php echo esc_html( $heading ); ?></h1>
			<p>Talk to our sales team now on WhatsApp or by phone, or send a written request and we will reply by email.</p>
		</div>
		<?php if ( $product ) : ?>
			<a class="envision-enquiry__product" href="<?php echo esc_url( get_permalink( $product_id ) ); ?>">
				<?php if ( $wc_product && $wc_product->get_image_id() ) : ?><span class="envision-enquiry__thumb"><?php echo wp_get_attachment_image( $wc_product->get_image_id(), 'woocommerce_thumbnail', false, array( 'alt' => '' ) ); ?></span><?php endif; ?>
				<span class="envision-enquiry__pinfo"><strong><?php echo esc_html( $product['name'] ); ?></strong><span>SKU <?php echo esc_html( $product['sku'] ); ?></span><?php if ( '' !== $price_line ) : ?><b><?php echo esc_html( $price_line ); ?></b><?php endif; ?></span>
			</a>
		<?php elseif ( $source_id && 'publish' === get_post_status( $source_id ) ) : ?>
			<a class="envision-enquiry__product" href="<?php echo esc_url( get_permalink( $source_id ) ); ?>"><span class="envision-enquiry__pinfo"><strong>Page reference</strong><span><?php echo esc_html( get_the_title( $source_id ) ); ?></span></span></a>
		<?php endif; ?>
	</section>
	<?php
		$enquiry_id = isset( $_GET['enquiry_id'] ) && is_scalar( $_GET['enquiry_id'] ) ? sanitize_text_field( wp_unslash( $_GET['enquiry_id'] ) ) : '';
		$enquiry_id = function_exists( 'envision_enquiry_id_valid' ) && envision_enquiry_id_valid( $enquiry_id ) ? $enquiry_id : '';
		$is_quote   = ! $is_contact && 'quote' === $intent;
		?>
		<?php if ( 'sent' === $status ) : ?><p class="envision-page__notice envision-page__notice--success" role="status">Your enquiry was submitted<?php if ( '' !== $enquiry_id ) : ?>. Your reference is <strong><?php echo esc_html( $enquiry_id ); ?></strong><?php endif; ?>. Our team will reply by email.</p><?php elseif ( 'rate' === $status ) : ?><p class="envision-page__notice" role="alert">Please wait a few minutes before sending another enquiry.</p><?php elseif ( 'error' === $status ) : ?><p class="envision-page__notice" role="alert">The message could not be sent. Please try again, or message us on WhatsApp.</p><?php elseif ( 'expired' === $status ) : ?><p class="envision-page__notice" role="alert">This page was open for too long to send. Please send your request again.</p><?php elseif ( 'invalid' === $status ) : ?><p class="envision-page__notice" role="alert"><?php echo $is_quote ? 'Please check the required fields (your email, and the parts you need with a quantity), then try again.' : 'Please check the email address and message, then try again.'; ?></p><?php endif; ?>
	<div class="envision-enquiry">
		<div class="envision-enquiry__main">
			<?php // Founder 2026-11-24: no sign-in needed to send a request; an account is optional (trade prices, online ordering). ?>
				<form class="envision-enquiry__card envision-page__form" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" method="post" aria-labelledby="envision-form-h">
					<h2 id="envision-form-h"><?php echo $is_contact ? 'Send us a message' : 'Send a written request'; ?></h2>
					<?php if ( ! $is_contact && ! is_user_logged_in() ) : ?><p class="envision-page__small">No account needed. Have a trade account? <a href="<?php echo esc_url( $account_url ); ?>">Sign in</a> to see trade prices and order online.</p><?php endif; ?>
					<input type="hidden" name="action" value="envision_enquiry"><input type="hidden" name="intent" value="<?php echo esc_attr( $is_contact ? 'contact' : $intent ); ?>"><input type="hidden" name="product_id" value="<?php echo esc_attr( $product ? $product['id'] : 0 ); ?>"><input type="hidden" name="source_id" value="<?php echo esc_attr( $source_id ); ?>">
					<?php wp_nonce_field( 'envision_enquiry', 'envision_nonce' ); ?>
					<div class="envision-page__trap" aria-hidden="true"><label for="envision-website">Leave this empty</label><input id="envision-website" name="envision_hp_ref" tabindex="-1" autocomplete="off"></div>
					<?php if ( $is_quote ) : ?>
						<label for="envision-parts">Part numbers and quantities<?php echo $product ? ' (other items, optional)' : ' <span aria-hidden="true">*</span>'; ?></label>
						<textarea id="envision-parts" name="parts" rows="6" maxlength="5000" aria-describedby="envision-parts-hint"<?php echo $product ? '' : ' minlength="3" required'; ?> placeholder="One item per line: manufacturer part number and quantity"></textarea>
						<p class="envision-page__small" id="envision-parts-hint">One item per line, for example a manufacturer part number followed by the quantity. Paste straight from your spreadsheet or email.</p>
					<?php endif; ?>
					<div class="envision-enquiry__fields">
						<?php if ( $product ) : ?><div class="envision-enquiry__field envision-enquiry__field--qty"><label for="envision-qty">Quantity <span aria-hidden="true">*</span></label><input id="envision-qty" name="quantity" type="number" min="1" max="999" value="<?php echo esc_attr( isset( $_GET['qty'] ) ? min( 999, max( 1, absint( $_GET['qty'] ) ) ) : 1 ); ?>" required></div><?php endif; ?>
						<div class="envision-enquiry__field"><label for="envision-email">Your email <span aria-hidden="true">*</span></label><input id="envision-email" name="email" type="email" autocomplete="email" maxlength="200" value="<?php echo esc_attr( is_user_logged_in() ? wp_get_current_user()->user_email : '' ); ?>" required></div>
						<?php if ( ! $is_contact ) : ?><div class="envision-enquiry__field"><label for="envision-name">Your name</label><input id="envision-name" name="buyer_name" type="text" autocomplete="name" maxlength="100"></div><?php endif; ?>
					</div>
					<?php if ( $is_quote ) : ?>
						<div class="envision-enquiry__fields">
							<div class="envision-enquiry__field"><label for="envision-company">Company (optional)</label><input id="envision-company" name="company" type="text" autocomplete="organization" maxlength="150" pattern="[^&lt;&gt;]*\S[^&lt;&gt;]*" title="Company name (no angle brackets)"></div>
							<div class="envision-enquiry__field"><label for="envision-phone">Phone (optional)</label><input id="envision-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div>
						</div>
						<div class="envision-enquiry__fields">
							<div class="envision-enquiry__field"><label for="envision-country">Delivery country (optional)</label><select id="envision-country" name="country"><option value="">Not sure yet</option><?php foreach ( envision_enquiry_countries() as $code => $country_name ) : ?><option value="<?php echo esc_attr( $code ); ?>"><?php echo esc_html( $country_name ); ?></option><?php endforeach; ?></select></div>
							<div class="envision-enquiry__field"><label for="envision-postcode">Delivery postcode (optional)</label><input id="envision-postcode" name="postcode" type="text" autocomplete="postal-code" maxlength="12" pattern="\s*[A-Za-z0-9][A-Za-z0-9 \-]{0,10}[A-Za-z0-9\-]\s*" aria-describedby="envision-postcode-hint"><span class="envision-page__small" id="envision-postcode-hint">Helps us confirm delivery for the UK and Netherlands.</span></div>
							<div class="envision-enquiry__field"><label for="envision-urgency">How soon (optional)</label><select id="envision-urgency" name="urgency"><option value="">Not sure yet</option><?php foreach ( envision_enquiry_urgencies() as $code => $urgency_name ) : ?><option value="<?php echo esc_attr( $code ); ?>"><?php echo esc_html( $urgency_name ); ?></option><?php endforeach; ?></select></div>
						</div>
					<?php endif; ?>
					<label for="envision-message"><?php echo $is_quote ? 'Anything else we should know' : 'Your message <span aria-hidden="true">*</span>'; ?></label><textarea id="envision-message" name="message" rows="<?php echo $is_quote ? 4 : 7; ?>" maxlength="5000"<?php echo $is_quote ? '' : ' minlength="10" required'; ?> placeholder="<?php echo esc_attr( $is_quote ? 'Delivery constraints, condition (new or refurbished), alternatives you would accept' : 'Tell us what you need, where it is going and any timing constraints.' ); ?>"><?php echo esc_textarea( $message_draft ); ?></textarea>
					
					<?php if ( $is_quote ) : ?><label class="envision-enquiry__check" for="envision-business"><input id="envision-business" name="business" type="checkbox" value="1"> I am buying for a business (optional)</label><?php endif; ?>
					<button class="btn btn--primary" type="submit"><?php echo $is_quote ? 'Send quote request' : 'Send enquiry'; ?></button><p class="envision-page__small">Sent to the Envision Connect sales team. We use your details only to answer this request.</p>
					<?php // Keeps what was typed in THIS browser tab only (sessionStorage, never the URL or the server) so a rejected or expired send does not empty the form; removed once the enquiry is sent. Codex backlog GUEST-FORM-01. ?>
					<script>/*envision-draft*/(function(doc,store,status){var K='envision_enq_draft',F=doc.querySelector('form.envision-page__form');if(!F)return;var skip={action:1,intent:1,product_id:1,source_id:1,envision_nonce:1,_wp_http_referer:1,envision_hp_ref:1};function keep(e){return e.name&&!skip[e.name]&&e.type!=='submit'&&e.type!=='hidden'&&e.type!=='password'&&e.type!=='file';}try{if(status==='sent'){store.removeItem(K);return;}if(/^(invalid|expired|rate|error)$/.test(status)){var d=JSON.parse(store.getItem(K)||'null');if(d&&typeof d==='object'){[].forEach.call(F.elements,function(e){if(!keep(e)||!Object.prototype.hasOwnProperty.call(d,e.name))return;if(e.type==='checkbox'||e.type==='radio'){e.checked=d[e.name]===true||d[e.name]===e.value;}else if(!e.value){e.value=String(d[e.name]);}});}}F.addEventListener('submit',function(){try{var o={};[].forEach.call(F.elements,function(e){if(!keep(e))return;if(e.type==='checkbox'||e.type==='radio'){if(e.checked)o[e.name]=e.value||true;}else if(e.value){o[e.name]=e.value;}});store.setItem(K,JSON.stringify(o));}catch(x){}});}catch(x){}})(document,window.sessionStorage,<?php echo wp_json_encode( $status ); ?>);/*end-envision-draft*/</script>
				</form>
			<section class="envision-enquiry__card envision-enquiry__next" aria-labelledby="envision-next-h">
				<h2 id="envision-next-h">What happens next</h2>
				<ol class="envision-enquiry__steps">
					<li><strong>We receive your request</strong><span>With the product or page reference and your quantity.</span></li>
					<li><strong>Sales checks it</strong><span>Price, stock and lead time for your destination.</span></li>
					<li><strong>You get a clear reply</strong><span>Everything confirmed in writing before you order.</span></li>
				</ol>
			</section>
		</div>
		<aside class="envision-enquiry__side">
			<section class="envision-enquiry__card envision-enquiry__talk" aria-labelledby="envision-talk-h">
				<h2 id="envision-talk-h">Talk to a person now</h2>
				<p>Our UK and Netherlands sales offices answer on WhatsApp and by phone.</p>
				<div class="envc-person__opts">
					<a class="envc-person__opt envc-person__opt--wa" href="<?php echo esc_url( envision_whatsapp_url( $wa_text ) ); ?>" target="_blank" rel="noopener"><svg class="envc-person__ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3C7 3 3 6.6 3 11c0 2.1.9 4 2.4 5.4L4.6 21l4.8-1.6c.8.2 1.7.4 2.6.4 5 0 9-3.6 9-8s-4-8.8-9-8.8z"/></svg><span class="envc-person__txt"><strong>Chat on WhatsApp</strong><small>Message our sales team · <?php echo esc_html( envision_whatsapp_shown() ); ?></small></span></a>
					<?php foreach ( envision_sales_phones() as $phone ) : ?>
						<a class="envc-person__opt envc-person__opt--call" href="<?php echo esc_url( 'tel:' . $phone['tel'], array( 'tel' ) ); ?>"><svg class="envc-person__ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z"/></svg><span class="envc-person__txt"><strong><?php echo esc_html( $phone['label'] ); ?></strong><small><?php echo esc_html( $phone['shown'] ); ?></small></span></a>
					<?php endforeach; ?>
				</div>
			</section>
		</aside>
	</div>
<?php endif; ?>
</main>
<?php
if ( function_exists( 'theme2exsel_assistant_slot' ) ) {
	theme2exsel_assistant_slot( 'page' );
}
get_footer();
