<?php
/** Read-only: live state of the Set Prices products for the handover (price, VAT-incl, purchasable, stock, MOQ, tier rules, URL). */
$ids = array_map( 'intval', explode( ',', (string) ( $args[0] ?? '' ) ) );
$out = array();
foreach ( $ids as $id ) {
	$p = wc_get_product( $id );
	if ( ! $p ) { $out[] = array( 'id' => $id, 'missing' => true ); continue; }
	$tiers = array();
	foreach ( array( '_percentage_price_rules', '_fixed_price_rules' ) as $k ) {
		$v = get_post_meta( $id, $k, true );
		if ( ! empty( $v ) ) { $tiers[] = $k; }
	}
	$out[] = array(
		'id' => $id, 'sku' => $p->get_sku(), 'name' => mb_substr( $p->get_name(), 0, 48 ), 'status' => $p->get_status(),
		'price_ex' => $p->get_regular_price(), 'purchasable' => $p->is_purchasable(), 'stock' => $p->get_stock_quantity(),
		'manage_stock' => $p->get_manage_stock(), 'ff_moq' => $p->get_meta( 'ff_moq', true ), 'wcmmq' => $p->get_meta( '_wcmmq_min_qty', true ),
		'tier_rules' => $tiers, 'url' => get_permalink( $id ),
	);
}
echo wp_json_encode( $out, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . "\n";
