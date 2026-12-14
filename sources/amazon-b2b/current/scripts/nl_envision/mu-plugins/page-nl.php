<?php
/**
 * Envision's Dutch about and contact pages in the theme2exsel shell: the same markup and styles as the English
 * pages in envision-templates/page.php, with Dutch wording. Served by envision-nl-storefront.php for the Dutch twins
 * of about-us and contact-us. The contact form posts to the same handler as the English one (envision_enquiry).
 */
defined( 'ABSPATH' ) || exit;

$envision_nlsf_slug = isset( $GLOBALS['envision_nlsf_page_slug'] ) ? (string) $GLOBALS['envision_nlsf_page_slug'] : '';
$status           = isset( $_GET['enquiry_status'] ) && is_string( $_GET['enquiry_status'] ) ? sanitize_key( $_GET['enquiry_status'] ) : '';
get_header();
?>
<main id="main" class="wrap envision-page">
<?php theme2exsel_breadcrumb(); ?>
<?php if ( 'about-us' === $envision_nlsf_slug ) : ?>
	<?php
	$envision_nlsf_contact = function_exists( 'pll_get_post' ) && get_page_by_path( 'contact-us' ) ? (int) pll_get_post( (int) get_page_by_path( 'contact-us' )->ID, 'nl' ) : 0;
	$envision_nlsf_contact = $envision_nlsf_contact ? (string) get_permalink( $envision_nlsf_contact ) : home_url( '/contact-us/' );
	?>
	<section class="envision-page__hero" aria-labelledby="envision-page-title">
		<p class="envision-page__eyebrow">Envision Connect · zakelijke technologie</p>
		<h1 id="envision-page-title">Technologie-inkoop voor zakelijke kopers</h1>
		<p>Envision Connect helpt wederverkopers en bedrijven bij het inkopen van computercomponenten, geheugen, opslag, netwerkapparatuur, monitoren, printers en verbruiksartikelen. Onze catalogus is gebouwd voor praktische productvergelijking en offertes.</p>
		<div class="envision-page__actions"><a class="btn btn--primary" href="<?php echo esc_url( function_exists( 'pll_home_url' ) ? pll_home_url( 'nl' ) : home_url( '/' ) ); ?>">Bekijk de catalogus</a><a class="btn btn--secondary" href="<?php echo esc_url( home_url( '/how-trade-buying-works/' ) ); ?>">Zo werkt zakelijk inkopen</a></div>
	</section>
	<section class="envision-page__grid" aria-label="Wat wij doen">
		<article><span class="envision-page__number">01</span><h2>Vind het juiste product</h2><p>Zoek op categorie, fabrikant of model. Productpagina's tonen de beschikbare specificaties en een referentie die je in je aanvraag kunt gebruiken.</p></article>
		<article><span class="envision-page__number">02</span><h2>Vraag een zakelijke offerte aan</h2><p>Vertel ons welke producten, welke aantallen en naar welk land we moeten leveren. Wij bevestigen prijs, beschikbaarheid en levertijd in een schriftelijke offerte.</p></article>
		<article><span class="envision-page__number">03</span><h2>Koop met heldere voorwaarden</h2><p>In je offerte staan de commerciële details voordat je besluit te bestellen. Accounthouders kunnen hun aanvragen en bestellingen op één plek bewaren.</p></article>
	</section>
	<section class="envision-page__panel"><h2>Praat met ons team</h2><p>Heb je een specifiek model of project in gedachten? Geef ons de details en wij antwoorden namens het verkoopteam.</p><a class="btn btn--primary" href="<?php echo esc_url( $envision_nlsf_contact ); ?>">Neem contact op met Envision Connect</a></section>
<?php else : ?>
	<?php $wa_text = 'Hallo Envision Connect, ik heb een zakelijke vraag.'; ?>
	<section class="envision-enquiry__hero" aria-labelledby="envision-enquiry-h">
		<div class="envision-enquiry__intro">
			<p class="envision-page__eyebrow">Spreek met ons verkoopteam</p>
			<h1 id="envision-enquiry-h">Neem contact op met Envision Connect</h1>
			<p>Spreek nu met ons verkoopteam via WhatsApp of telefoon, of stuur een schriftelijk verzoek, dan antwoorden wij per e-mail.</p>
		</div>
	</section>
	<?php if ( 'sent' === $status ) : ?><p class="envision-page__notice envision-page__notice--success" role="status">Je bericht is verzonden. Ons team antwoordt per e-mail.</p><?php elseif ( 'rate' === $status ) : ?><p class="envision-page__notice" role="alert">Wacht een paar minuten voordat je nog een bericht verstuurt.</p><?php elseif ( 'error' === $status ) : ?><p class="envision-page__notice" role="alert">Het bericht kon niet worden verzonden. Probeer het opnieuw of stuur ons een bericht via WhatsApp.</p><?php elseif ( 'expired' === $status ) : ?><p class="envision-page__notice" role="alert">Deze pagina stond te lang open om te verzenden. Verstuur je bericht opnieuw.</p><?php elseif ( 'invalid' === $status ) : ?><p class="envision-page__notice" role="alert">Controleer het e-mailadres en het bericht en probeer het opnieuw.</p><?php endif; ?>
	<div class="envision-enquiry">
		<div class="envision-enquiry__main">
			<form class="envision-enquiry__card envision-page__form" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" method="post" aria-labelledby="envision-form-h">
				<h2 id="envision-form-h">Stuur ons een bericht</h2>
				<input type="hidden" name="action" value="envision_enquiry"><input type="hidden" name="intent" value="contact"><input type="hidden" name="product_id" value="0"><input type="hidden" name="source_id" value="0"><input type="hidden" name="envision_lang" value="nl">
				<?php wp_nonce_field( 'envision_enquiry', 'envision_nonce' ); ?>
				<div class="envision-page__trap" aria-hidden="true"><label for="envision-website">Laat dit leeg</label><input id="envision-website" name="envision_hp_ref" tabindex="-1" autocomplete="off"></div>
				<div class="envision-enquiry__fields">
					<div class="envision-enquiry__field"><label for="envision-email">Je e-mailadres <span aria-hidden="true">*</span></label><input id="envision-email" name="email" type="email" autocomplete="email" maxlength="200" value="<?php echo esc_attr( is_user_logged_in() ? wp_get_current_user()->user_email : '' ); ?>" required></div>
				</div>
				<label for="envision-message">Je bericht <span aria-hidden="true">*</span></label><textarea id="envision-message" name="message" rows="7" maxlength="5000" minlength="10" required placeholder="Vertel ons wat je nodig hebt, waar het naartoe gaat en of er een deadline is."></textarea>
				<button class="btn btn--primary" type="submit">Verstuur bericht</button><p class="envision-page__small">Verzonden aan het verkoopteam van Envision Connect. We gebruiken je gegevens alleen om deze aanvraag te beantwoorden.</p>
			</form>
			<section class="envision-enquiry__card envision-enquiry__next" aria-labelledby="envision-next-h">
				<h2 id="envision-next-h">Wat gebeurt er daarna</h2>
				<ol class="envision-enquiry__steps">
					<li><strong>Wij ontvangen je aanvraag</strong><span>Met de product- of paginareferentie en je aantal.</span></li>
					<li><strong>Verkoop controleert het</strong><span>Prijs, voorraad en levertijd voor jouw bestemming.</span></li>
					<li><strong>Je krijgt een duidelijk antwoord</strong><span>Alles schriftelijk bevestigd voordat je bestelt.</span></li>
				</ol>
			</section>
		</div>
		<aside class="envision-enquiry__side">
			<section class="envision-enquiry__card envision-enquiry__talk" aria-labelledby="envision-talk-h">
				<h2 id="envision-talk-h">Praat nu met een persoon</h2>
				<p>Onze verkoopkantoren in het Verenigd Koninkrijk en Nederland antwoorden via WhatsApp en telefoon.</p>
				<div class="envc-person__opts">
					<?php if ( function_exists( 'envision_whatsapp_url' ) ) : ?>
					<a class="envc-person__opt envc-person__opt--wa" href="<?php echo esc_url( envision_whatsapp_url( $wa_text ) ); ?>" target="_blank" rel="noopener"><svg class="envc-person__ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3C7 3 3 6.6 3 11c0 2.1.9 4 2.4 5.4L4.6 21l4.8-1.6c.8.2 1.7.4 2.6.4 5 0 9-3.6 9-8s-4-8.8-9-8.8z"/></svg><span class="envc-person__txt"><strong>Chat via WhatsApp</strong><small>Stuur ons verkoopteam een bericht · <?php echo esc_html( envision_whatsapp_shown() ); ?></small></span></a>
					<?php endif; ?>
					<?php foreach ( function_exists( 'envision_sales_phones' ) ? envision_sales_phones() : array() as $phone ) : ?>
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
