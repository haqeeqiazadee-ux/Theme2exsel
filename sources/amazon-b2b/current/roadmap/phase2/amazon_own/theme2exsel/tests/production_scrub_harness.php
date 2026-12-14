<?php
/**
 * Production locale scrub harness for representative customer-visible surfaces.
 *
 * Run: php tests/production_scrub_harness.php
 */

define( 'T2X_THEME', dirname( __DIR__ ) );
require dirname( __DIR__, 2 ) . '/prototype/scripts/theme_stubs.php';
require T2X_THEME . '/functions.php';

class T2X_Production_Scrub_Product extends WC_Product {
	private $claim_name;
	private $claim_description;

	public function __construct( $id, $claim_name, $claim_description ) {
		parent::__construct( $id );
		$this->claim_name        = $claim_name;
		$this->claim_description = $claim_description;
	}

	public function get_name() {
		return $this->claim_name;
	}

	public function get_short_description() {
		return $this->claim_description;
	}

	public function get_sku() {
		return 'SAFE-SKU-' . $this->get_id();
	}
}

$cases = array(
	'nl_NL' => array(
		'slug'       => 'nl',
		'name'       => 'Bestseller voor bedrijven.',
		'description'=> 'Nog maar 2 stuks beschikbaar.',
		'category'   => 'Van €199 voor €149.',
		'customizer' => 'De goedkoopste keuze.',
		'assistant'  => '4,9 van de 5 sterren.',
		'jsonld'     => 'Alleen vandaag, beperkte voorraad.',
	),
	'de_DE' => array(
		'slug'       => 'de',
		'name'       => 'B3stseller für Unternehmen.',
		'description'=> 'Nur noch 2 Stück verfügbar.',
		'category'   => 'Statt 199 €, jetzt 149 €.',
		'customizer' => 'Die beste Lösung am Markt.',
		'assistant'  => '4,9 von 5 Sternen laut Geschäftskunden.',
		'jsonld'     => 'Letzte Chance – Angebot endet heute.',
	),
	'fr_FR' => array(
		'slug'       => 'fr',
		'name'       => 'M3illeure vente de la catégorie.',
		'description'=> 'Plus que 2 exemplaires disponibles.',
		'category'   => 'Ancien prix 199 €, maintenant 149 €.',
		'customizer' => 'La meilleure solution du marché.',
		'assistant'  => 'Noté 4,9 sur 5 par les clients.',
		'jsonld'     => "Dernière chance, l'offre expire ce soir.",
	),
	'pl_PL' => array(
		'slug'       => 'pl',
		'name'       => 'B3stseller w tej kategorii.',
		'description'=> 'Zostały tylko 2 sztuki.',
		'category'   => 'Poprzednia cena 899 zł, teraz 699 zł.',
		'customizer' => 'Najlepsze rozwiązanie na rynku.',
		'assistant'  => 'Ocena klientów 4,9 na 5.',
		'jsonld'     => 'Ostatnia szansa, oferta kończy się dziś.',
	),
);

$total = 0;
$fail  = array();
$id    = 9000;

function t2x_scrub_assert_absent( $label, $claim, $output ) {
	global $total, $fail;
	++$total;
	if ( false !== strpos( (string) $output, (string) $claim ) ) {
		$fail[] = $label . ' [' . $output . ']';
	}
}

foreach ( $cases as $locale => $case ) {
	$_SERVER['REQUEST_URI'] = '/' . $case['slug'] . '/product/test/';
	$GLOBALS['wp'] = (object) array( 'request' => $case['slug'] . '/product/test/' );
	++$id;
	$product = new T2X_Production_Scrub_Product( $id, $case['name'], $case['jsonld'] );

	// Product name.
	t2x_scrub_assert_absent( $locale . ':product-name', $case['name'], theme2exsel_product_title( $product ) );

	// Product description, including the attribute-text seam.
	$html = '<p title="' . esc_attr( $case['description'] ) . '">' . esc_html( $case['description'] ) . '</p><img alt="' . esc_attr( $case['description'] ) . '" aria-label="' . esc_attr( $case['description'] ) . '"><p>USB-C connectivity.</p>';
	$clean_html = theme2exsel_dmcc_clean_html( $html );
	t2x_scrub_assert_absent( $locale . ':product-description', $case['description'], $clean_html );

	// Category description.
	t2x_scrub_assert_absent( $locale . ':category-description', $case['category'], theme2exsel_dmcc_clean_html( '<div>' . esc_html( $case['category'] ) . '</div>' ) );

	// Customizer tile/answer content.
	t2x_scrub_assert_absent( $locale . ':customizer-tile', $case['customizer'], theme2exsel_display_identity( $case['customizer'] ) );

	// Assistant answer.
	t2x_scrub_assert_absent( $locale . ':assistant-answer', $case['assistant'], theme2exsel_dmcc_clean( $case['assistant'] ) );

	// JSON-LD Product name + description use the same production scrub.
	$ld = theme2exsel_ld_product( $product, true );
	t2x_scrub_assert_absent( $locale . ':jsonld', $case['jsonld'], wp_json_encode( $ld, JSON_UNESCAPED_UNICODE ) );
}

$passed = $total - count( $fail );
echo 'PRODUCTION SCRUB ' . $passed . '/' . $total . "\n";
if ( $fail ) {
	echo 'FAIL ' . implode( ', ', $fail ) . "\n";
	exit( 1 );
}
