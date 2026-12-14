<?php
/**
 * Envision Connect shop: the "How trade buying works" and "Trade enquiry" pages in the active theme's shell.
 * Ported from envision-connect/mu-plugins/envision-templates/page.php. Theme-specific calls are guarded, so the page renders
 * under theme2exsel or any other theme. No prices, no stock claims, no phone number other than the one in
 * envc_enquiries_facts(), no address.
 */
defined( 'ABSPATH' ) || exit;

// phpcs:disable WordPress.Security.NonceVerification.Recommended -- read-only display parameters, each sanitised.
$envc_slug          = (string) get_post_field( 'post_name', get_queried_object_id() );
$envc_product_id    = isset( $_GET['product_id'] ) && is_scalar( $_GET['product_id'] ) ? absint( $_GET['product_id'] ) : 0;
$envc_source_id     = isset( $_GET['source_id'] ) && is_scalar( $_GET['source_id'] ) ? absint( $_GET['source_id'] ) : 0;
$envc_intent        = isset( $_GET['intent'] ) && 'question' === $_GET['intent'] ? 'question' : 'quote';
$envc_status        = isset( $_GET['enquiry_status'] ) && is_scalar( $_GET['enquiry_status'] ) ? sanitize_key( $_GET['enquiry_status'] ) : '';
$envc_message_draft = isset( $_GET['message'] ) && is_scalar( $_GET['message'] ) ? mb_substr( sanitize_textarea_field( wp_unslash( $_GET['message'] ) ), 0, 1800 ) : '';
$envc_qty           = isset( $_GET['qty'] ) && is_scalar( $_GET['qty'] ) ? min( 999, max( 1, absint( $_GET['qty'] ) ) ) : 1;
$envc_enquiry_id    = isset( $_GET['enquiry_id'] ) && is_scalar( $_GET['enquiry_id'] ) ? sanitize_text_field( wp_unslash( $_GET['enquiry_id'] ) ) : '';
// phpcs:enable
$envc_enquiry_id = envc_enquiry_id_valid( $envc_enquiry_id ) ? $envc_enquiry_id : '';
$envc_product    = envc_public_product_context( $envc_product_id );
$envc_shop_url   = function_exists( 'wc_get_page_permalink' ) ? wc_get_page_permalink( 'shop' ) : home_url( '/' );
$envc_brand      = envc_enquiries_facts()['brand'];

get_header();
?>
<main id="main" class="wrap envc-page">
<?php
if ( function_exists( 'theme2exsel_breadcrumb' ) ) {
	theme2exsel_breadcrumb();
}
?>
<?php if ( 'how-trade-buying-works' === $envc_slug ) : ?>
	<section class="envc-page__hero">
		<h1>How trade buying works</h1>
		<p>Browse the catalogue, request the items you need and review a written quotation before ordering. Prices, availability, delivery charges and lead times are confirmed for your request.</p>
		<p><a class="btn btn--primary button" href="<?php echo esc_url( $envc_shop_url ); ?>">Find a product</a> <a class="btn btn--secondary button" href="<?php echo esc_url( envc_enquiry_url() ); ?>">Ask for a quote</a></p>
	</section>
	<div class="envc-page__grid">
		<section id="business"><h2>1. Send your request</h2><p>No account needed: send the part numbers, quantities and delivery postcode. We sell to business customers only.</p></section>
		<section id="price"><h2>2. Ask for a quotation</h2><p>Open a product page and send the product reference, quantity and your message through the enquiry form. We reply with the current commercial terms.</p></section>
		<section id="delivery"><h2>3. Confirm delivery and payment</h2><p>Tell us the destination and any delivery constraints. Shipping options, timing, taxes and payment terms depend on the confirmed quotation.</p></section>
	</div>
	<section id="returns"><h2>Returns and warranty</h2><p>Raise a return, damage or warranty question with the product and order reference. We will explain the applicable process and the terms for your order.</p></section>
	<section id="warranty"><h2>Need a person to help?</h2><p>Our sales team can clarify specifications, availability or how a quote applies to your order.</p><a class="btn btn--primary button" data-envc-shop-person href="<?php echo esc_url( envc_enquiry_url() ); ?>">Contact the team</a></section>
<?php else : ?>
	<?php
	$envc_is_quote = 'quote' === $envc_intent;
	$envc_wa_text  = $envc_product
		? sprintf( 'Hello %s, I would like a trade quote for %s (SKU %s).', $envc_brand, wp_strip_all_tags( $envc_product['name'] ), $envc_product['sku'] )
		: sprintf( 'Hello %s, I have a trade enquiry.', $envc_brand );
	$envc_heading  = 'question' === $envc_intent ? 'Ask about this product' : 'Request a trade quote';
	?>
	<section class="envc-enquiry__hero" aria-labelledby="envc-enquiry-h">
		<h1 id="envc-enquiry-h"><?php echo esc_html( $envc_heading ); ?></h1>
		<p>Talk to our sales team now on WhatsApp or by phone, or send a written request and we will reply by email.</p>
		<?php if ( $envc_product ) : ?>
			<p class="envc-enquiry__product"><a href="<?php echo esc_url( get_permalink( $envc_product_id ) ); ?>"><strong><?php echo esc_html( $envc_product['name'] ); ?></strong></a><?php if ( '' !== $envc_product['sku'] ) : ?> <span>SKU <?php echo esc_html( $envc_product['sku'] ); ?></span><?php endif; ?></p>
		<?php elseif ( $envc_source_id && 'publish' === get_post_status( $envc_source_id ) ) : ?>
			<p class="envc-enquiry__product"><a href="<?php echo esc_url( get_permalink( $envc_source_id ) ); ?>"><strong>Page reference</strong> <span><?php echo esc_html( get_the_title( $envc_source_id ) ); ?></span></a></p>
		<?php endif; ?>
	</section>
	<?php if ( 'sent' === $envc_status ) : ?>
		<p class="envc-enquiry__notice envc-enquiry__notice--success" role="status">Your enquiry was submitted<?php if ( '' !== $envc_enquiry_id ) : ?>. Your reference is <strong><?php echo esc_html( $envc_enquiry_id ); ?></strong><?php endif; ?>. Our team will reply by email.</p>
	<?php elseif ( 'rate' === $envc_status ) : ?>
		<p class="envc-enquiry__notice" role="alert">Please wait a few minutes before sending another enquiry.</p>
	<?php elseif ( 'error' === $envc_status ) : ?>
		<p class="envc-enquiry__notice" role="alert">The message could not be sent. Please try again, or message us on WhatsApp.</p>
	<?php elseif ( 'invalid' === $envc_status ) : ?>
		<p class="envc-enquiry__notice" role="alert"><?php echo esc_html( $envc_is_quote ? 'Please check the required fields (email, company, delivery country and postcode, urgency, the parts you need and the business purchase box), then try again.' : 'Please check the email address and message, then try again.' ); ?></p>
	<?php endif; ?>
	<div class="envc-enquiry">
		<div class="envc-enquiry__main">
			<form class="envc-enquiry__card" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" method="post" aria-labelledby="envc-form-h">
				<h2 id="envc-form-h">Send a written request</h2>
				<p class="envc-enquiry__small">No account needed.</p>
				<input type="hidden" name="action" value="envc_enquiry">
				<input type="hidden" name="intent" value="<?php echo esc_attr( $envc_intent ); ?>">
				<input type="hidden" name="product_id" value="<?php echo esc_attr( (string) ( $envc_product ? $envc_product['id'] : 0 ) ); ?>">
				<input type="hidden" name="source_id" value="<?php echo esc_attr( (string) $envc_source_id ); ?>">
				<?php wp_nonce_field( 'envc_enquiry', 'envc_nonce' ); ?>
				<div class="envc-trap" aria-hidden="true"><label for="envc-website">Leave this empty</label><input id="envc-website" name="website" tabindex="-1" autocomplete="off"></div>
				<?php if ( $envc_is_quote ) : ?>
					<label for="envc-parts">Part numbers and quantities<?php echo $envc_product ? ' (other items, optional)' : ' <span aria-hidden="true">*</span>'; ?></label>
					<textarea id="envc-parts" name="parts" rows="6" maxlength="5000" aria-describedby="envc-parts-hint"<?php echo $envc_product ? '' : ' minlength="3" required'; ?> placeholder="One item per line: manufacturer part number and quantity"></textarea>
					<p class="envc-enquiry__small" id="envc-parts-hint">One item per line, for example a manufacturer part number followed by the quantity. Paste straight from your spreadsheet or email.</p>
				<?php endif; ?>
				<div class="envc-enquiry__fields">
					<?php if ( $envc_product ) : ?>
						<div><label for="envc-qty">Quantity</label><input id="envc-qty" name="quantity" type="number" min="1" max="999" value="<?php echo esc_attr( (string) $envc_qty ); ?>" required></div>
					<?php endif; ?>
					<div><label for="envc-email">Your email <span aria-hidden="true">*</span></label><input id="envc-email" name="email" type="email" autocomplete="email" maxlength="200" value="<?php echo esc_attr( is_user_logged_in() ? wp_get_current_user()->user_email : '' ); ?>" required></div>
					<div><label for="envc-name">Your name</label><input id="envc-name" name="buyer_name" type="text" autocomplete="name" maxlength="100"></div>
				</div>
				<?php if ( $envc_is_quote ) : ?>
					<div class="envc-enquiry__fields">
						<div><label for="envc-company">Company <span aria-hidden="true">*</span></label><input id="envc-company" name="company" type="text" autocomplete="organization" maxlength="150" pattern=".*\S.*" required></div>
						<div><label for="envc-phone">Phone</label><input id="envc-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div>
					</div>
					<div class="envc-enquiry__fields">
						<div><label for="envc-country">Delivery country <span aria-hidden="true">*</span></label><select id="envc-country" name="country" required><option value="">Choose</option><?php foreach ( envc_enquiry_countries() as $envc_code => $envc_country ) : ?><option value="<?php echo esc_attr( $envc_code ); ?>"><?php echo esc_html( $envc_country ); ?></option><?php endforeach; ?></select></div>
						<div><label for="envc-postcode">Delivery postcode</label><input id="envc-postcode" name="postcode" type="text" autocomplete="postal-code" maxlength="12" pattern="\s*[A-Za-z0-9][A-Za-z0-9 \-]{1,11}\s*" aria-describedby="envc-postcode-hint" required><span class="envc-enquiry__small" id="envc-postcode-hint">Required for UK and Netherlands delivery.</span></div>
						<div><label for="envc-urgency">How soon <span aria-hidden="true">*</span></label><select id="envc-urgency" name="urgency" required><option value="">Choose</option><?php foreach ( envc_enquiry_urgencies() as $envc_code => $envc_urgency ) : ?><option value="<?php echo esc_attr( $envc_code ); ?>"><?php echo esc_html( $envc_urgency ); ?></option><?php endforeach; ?></select></div>
					</div>
				<?php endif; ?>
				<label for="envc-message"><?php echo $envc_is_quote ? 'Anything else we should know' : 'Your message <span aria-hidden="true">*</span>'; ?></label>
				<textarea id="envc-message" name="message" rows="<?php echo $envc_is_quote ? 4 : 7; ?>" maxlength="5000"<?php echo $envc_is_quote ? '' : ' minlength="10" required'; ?> placeholder="<?php echo esc_attr( $envc_is_quote ? 'Delivery constraints, condition (new or refurbished), alternatives you would accept' : 'Tell us what you need, where it is going and any timing constraints.' ); ?>"><?php echo esc_textarea( $envc_message_draft ); ?></textarea>
				<?php if ( $envc_is_quote ) : ?>
					<label class="envc-enquiry__check" for="envc-business"><input id="envc-business" name="business" type="checkbox" value="1" required> I am buying for a business <span aria-hidden="true">*</span></label>
				<?php endif; ?>
				<p><button class="btn btn--primary button" type="submit"><?php echo $envc_is_quote ? 'Send quote request' : 'Send enquiry'; ?></button></p>
				<p class="envc-enquiry__small">Sent to the <?php echo esc_html( $envc_brand ); ?> sales team. We use your details only to answer this request.</p>
			</form>
			<section class="envc-enquiry__card" aria-labelledby="envc-next-h">
				<h2 id="envc-next-h">What happens next</h2>
				<ol>
					<li><strong>We receive your request</strong> with the product or page reference and your quantity.</li>
					<li><strong>Sales checks it:</strong> price, availability and lead time for your destination.</li>
					<li><strong>You get a clear reply</strong>, everything confirmed in writing before you order.</li>
				</ol>
			</section>
		</div>
		<aside class="envc-enquiry__side">
			<section class="envc-enquiry__card" aria-labelledby="envc-talk-h">
				<h2 id="envc-talk-h">Talk to a person now</h2>
				<p>Our sales team answers on WhatsApp and by phone.</p>
				<div class="envc-person__opts">
					<a class="envc-person__opt envc-person__opt--wa" href="<?php echo esc_url( envc_whatsapp_url( $envc_wa_text ) ); ?>" target="_blank" rel="noopener"><svg class="envc-person__ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3C7 3 3 6.6 3 11c0 2.1.9 4 2.4 5.4L4.6 21l4.8-1.6c.8.2 1.7.4 2.6.4 5 0 9-3.6 9-8s-4-8.8-9-8.8z"/></svg><span class="envc-person__txt"><strong>Chat on WhatsApp</strong><small>Message our sales team · <?php echo esc_html( envc_whatsapp_shown() ); ?></small></span></a>
					<?php foreach ( envc_sales_phones() as $envc_phone ) : ?>
						<a class="envc-person__opt envc-person__opt--call" href="<?php echo esc_url( 'tel:' . $envc_phone['tel'], array( 'tel' ) ); ?>"><svg class="envc-person__ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z"/></svg><span class="envc-person__txt"><strong><?php echo esc_html( $envc_phone['label'] ); ?></strong><small><?php echo esc_html( $envc_phone['shown'] ); ?></small></span></a>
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
