<?php
/**
 * NLQA-ALL-001 round-3 regression: 45 DE/FR/PL claims through BOTH production paths (plain
 * theme2exsel_dmcc_clean() and HTML theme2exsel_dmcc_clean_html()) = 90 assertions.
 * Prohibited claims must be removed; ordinary product sentences must survive.
 *
 * Codex round 2 recorded counts only; the two phrases it named are included verbatim
 * (PL "Najtańsza opcja dla przedsiębiorstw.", DE "Das Gehäuse besteht aus recyceltem
 * Aluminium."). The other 43 are new probes of the same shape (10 prohibited + 5 legitimate
 * per language), including false-positive traps for word-boundary and morphology bugs.
 *
 * Run: php tests/production_probe_harness.php
 */

define( 'T2X_THEME', dirname( __DIR__ ) );
require dirname( __DIR__, 2 ) . '/prototype/scripts/theme_stubs.php';
require T2X_THEME . '/functions.php';

$probes = array(
	'de' => array(
		'prohibited' => array(
			'Die günstigste Lösung für Ihr Lager.',
			'Unser bestes Modell für Werkstätten.',
			'Statt 249 € nur 199 € netto.',
			'Reduziert auf 89 € pro Einheit.',
			'Von Geschäftskunden mit 5 Sternen bewertet.',
			'Nur noch 3 Stück auf Lager.',
			'Letzte Chance, das Angebot endet bald.',
			'Topprodukt im Bereich Bürobedarf.',
			'Die höchste Qualität am Markt.',
			'Marktführende Technologie für Profis.',
		),
		'legitimate' => array(
			'Das Gehäuse besteht aus recyceltem Aluminium.',
			'Die Schulung findet vor Ort statt.',
			'Bitte vorher die Oberfläche reinigen.',
			'Reduziert den Stromverbrauch im Standby.',
			'Belastbar bis höchstens 40 kg.',
		),
	),
	'fr' => array(
		'prohibited' => array(
			'La meilleure imprimante pour les bureaux.',
			'Au lieu de 199 €, seulement 149 €.',
			'Noté 4,8 sur 5 par nos clients.',
			'Plus que 3 unités en stock.',
			'Dépêchez-vous, stock limité.',
			'Bon plan pour les professionnels.',
			'Le plus économique du marché.',
			'Numéro 1 des ventes en Europe.',
			'Remise immédiate sur la gamme.',
			'Avis clients excellents.',
		),
		'legitimate' => array(
			'Fourni sans piles, voir la notice.',
			'Pour une meilleure adhérence sur sol humide.',
			'Le boîtier est en acier inoxydable.',
			'Compatible avec les prises USB-C.',
			'Livré avec un câble de deux mètres.',
		),
	),
	'pl' => array(
		'prohibited' => array(
			'Najtańsza opcja dla przedsiębiorstw.',
			'Najtańszy model w tej klasie.',
			'Kupujesz najtaniej w sieci.',
			'Najniższa cena na rynku.',
			'Najlepszy wybór dla biura.',
			'Było 899 zł, teraz 699 zł.',
			'Zostało tylko 5 sztuk.',
			'Ocena klientów 4,8 na 5.',
			'Hit sprzedaży w tym sezonie.',
			'Bezkonkurencyjna jakość wykonania.',
		),
		'legitimate' => array(
			'Produkt przeszedł ocenę zgodności CE.',
			'Obudowa wykonana z aluminium.',
			'Zamiast śrub zastosowano zatrzaski.',
			'Urządzenie było testowane w laboratorium.',
			'Zasilanie przez port USB-C.',
		),
	),
);

// Codex Sol round-3 label/model-name regressions (by URL slug): drafted "Label :" rows must
// match label-plus-claim-value, never the bare label; "Note4" is a product name, not a rating.
$label_probes = array(
	'fr'    => array(
		'prohibited' => array(
			'Classement : premier des ventes.',
			'Note : 4,5/5',
			'Noté 4,8 sur 5 par nos clients.',
			'Ancien prix : 199 €',
		),
		'legitimate' => array(
			'Samsung Note4 smartphone.',
			'Le Note4 est compatible USB-C.',
			'Note : fourni sans piles.',
			'Note : 2 piles incluses.',
			'Était : le câble fourni est noir.',
			'Au lieu de : brancher ce port, utilisez le port USB-C.',
			'Classement : des fichiers par date.',
			'Classement : 3 dossiers.',
			'Note : 4,5.10 firmware.',
		),
	),
	'fr-be' => array(
		'prohibited' => array(
			'Offre limitée : valable demain.',
			'Meilleure vente : imprimante laser.',
			'Note : 4.5/5',
			'Note : 4,5',
			'Note : 4/5',
			'Note : 4,5/5',
			'Noté 4,8 sur 5.',
			'Note : 4/5 (simplement une indication).',
			'Classement : premier des ventes.',
			'Classement : 3.',
		),
		'legitimate' => array(
			'Note : fourni sans piles.',
			'Note : 4,5 heures d’autonomie.',
			'Samsung Note4 smartphone.',
			'Classement : des fichiers par date.',
			'Classement : 3 dossiers.',
			'Note : 4,5.10 firmware.',
		),
	),
);

$total = 0;
$fail  = array();

foreach ( $probes as $slug => $groups ) {
	$_SERVER['REQUEST_URI'] = '/' . $slug . '/product/test/';
	$GLOBALS['wp'] = (object) array( 'request' => $slug . '/product/test/' );
	foreach ( $groups as $group => $phrases ) {
		foreach ( $phrases as $phrase ) {
			$plain = theme2exsel_dmcc_clean( $phrase );
			$html  = theme2exsel_dmcc_clean_html( '<p>' . esc_html( $phrase ) . '</p>' );
			foreach ( array( 'plain' => $plain, 'html' => $html ) as $path => $out ) {
				++$total;
				$present = false !== strpos( html_entity_decode( (string) $out, ENT_QUOTES, 'UTF-8' ), $phrase );
				$ok      = 'prohibited' === $group ? ! $present : $present;
				if ( ! $ok ) {
					$fail[] = $slug . ':' . $group . ':' . $path . ' [' . $phrase . ']';
				}
			}
		}
	}
}

$passed = $total - count( $fail );
echo 'PRODUCTION PROBES ' . $passed . '/' . $total . "\n";

$label_total = 0;
$label_fail  = array();
foreach ( $label_probes as $slug => $groups ) {
	$_SERVER['REQUEST_URI'] = '/' . $slug . '/product/test/';
	$GLOBALS['wp'] = (object) array( 'request' => $slug . '/product/test/' );
	foreach ( $groups as $group => $phrases ) {
		foreach ( $phrases as $phrase ) {
			$plain = theme2exsel_dmcc_clean( $phrase );
			$html  = theme2exsel_dmcc_clean_html( '<p>' . esc_html( $phrase ) . '</p>' );
			foreach ( array( 'plain' => $plain, 'html' => $html ) as $path => $out ) {
				++$label_total;
				$present = false !== strpos( html_entity_decode( (string) $out, ENT_QUOTES, 'UTF-8' ), $phrase );
				if ( ( 'prohibited' === $group ) === $present ) {
					$label_fail[] = $slug . ':' . $group . ':' . $path . ' [' . $phrase . ']';
				}
			}
		}
	}
}
echo 'LABEL PROBES ' . ( $label_total - count( $label_fail ) ) . '/' . $label_total . "\n";
$fail = array_merge( $fail, $label_fail );
if ( $fail ) {
	echo 'FAIL ' . implode( "\n     ", $fail ) . "\n";
	exit( 1 );
}
