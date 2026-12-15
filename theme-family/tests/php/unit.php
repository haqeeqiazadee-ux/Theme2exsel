<?php
/**
 * Unit checks of the bridge's production classes (no WordPress needed). Prints JSON:
 * {"pass": n, "fail": n, "failures": [...]}. Run by tests/test_bridge_core.py.
 */
define( 'ABSPATH', __DIR__ . '/' );
$root = dirname( __DIR__, 2 );
require $root . '/plugins/theme2exsel-platform-bridge/includes/class-t2xb-core.php';
require $root . '/plugins/theme2exsel-platform-bridge/includes/class-t2xb-adapters.php';
$R = array( 'pass' => 0, 'fail' => 0, 'failures' => array() );
function ok( $cond, $name ) {
	global $R;
	if ( $cond ) { $R['pass']++; } else { $R['fail']++; $R['failures'][] = $name; }
}
$now = 1765670400;
$cfg = $root . '/config/sites';

// Profiles and gates.
foreach ( array( 'P1', 'P10', 'P4', 'P5', 'P6', 'P7', 'P8', 'P9' ) as $id ) {
	ok( T2XB_Config::load( $id, $cfg )['id'] === $id, "load $id" );
}
ok( array() === T2XB_Config::load( '../P1', $cfg ), 'path traversal site id rejected' );
ok( array() === T2XB_Config::load( 'P99', $cfg ), 'unknown site id rejected' );
$p9 = T2XB_Config::load( 'P9', $cfg );
ok( ! T2XB_Config::gate_open( $p9, 'payments' ), 'P9 payments closed' );
ok( ! T2XB_Config::gate_open( $p9, 'trading_open' ), 'P9 trading closed' );
ok( T2XB_Config::gate_open( $p9, 'quote_intake' ), 'P9 quote intake open (local)' );
$forged = $p9;
$forged['gates']['payments'] = array( 'open' => true, 'permanent' => false, 'approval' => array( 'ref' => 'x', 'approved_by' => 'x', 'date' => 'x' ) );
ok( T2XB_Config::gate_open( $forged, 'payments' ), 'an edited config with an approval record opens a non-hard gate (documented)' );
$forged['gates']['payments']['approval'] = null;
ok( ! T2XB_Config::gate_open( $forged, 'payments' ), 'open without approval record stays closed' );
$p5 = T2XB_Config::load( 'P5', $cfg );
$p5['gates']['merchant_mutation'] = array( 'open' => true, 'permanent' => false, 'approval' => array( 'ref' => 'x', 'approved_by' => 'x', 'date' => 'x' ) );
ok( ! T2XB_Config::gate_open( $p5, 'merchant_mutation' ), 'P5 merchant mutation hard-closed even if config opens it' );
$p7 = T2XB_Config::load( 'P7', $cfg );
$p7['gates']['prime_links']['open'] = true;
ok( ! T2XB_Config::gate_open( $p7, 'prime_links' ), 'P7 prime links hard-closed' );
ok( ! T2XB_Config::gate_open( T2XB_Config::load( 'P4', $cfg ), 'class_c' ), 'P4 class C closed' );
ok( T2XB_Config::gate_open( T2XB_Config::load( 'P4', $cfg ), 'two_package_exception' ), 'P4 two-package exception open' );

// Price presentation.
$ctx = array( 'currency' => 'GBP', 'prices_open' => true, 'now' => $now );
$good = array( 'currency' => 'GBP', 'fetched_at' => $now - 60, 'tiers' => array( array( 'min_qty' => 10, 'unit_price' => 9.5 ), array( 'min_qty' => 1, 'unit_price' => '12.00' ) ), 'stock' => array( 'state' => 'in_stock', 'fetched_at' => $now - 60 ) );
$r = T2XB_Price::present( $good, $ctx );
ok( 'priced' === $r['state'] && 1 === $r['tiers'][0]['min_qty'] && 'in_stock' === $r['stock'], 'valid tiers priced, sorted' );
$zero = $good; $zero['tiers'][1]['unit_price'] = 0;
ok( 'quote' === T2XB_Price::present( $zero, $ctx )['state'] && 'invalid_tier' === T2XB_Price::present( $zero, $ctx )['reason'], 'zero tier price -> quote, not free' );
$neg = $good; $neg['tiers'][0]['unit_price'] = -1;
ok( 'quote' === T2XB_Price::present( $neg, $ctx )['state'], 'negative price -> quote' );
$nan = $good; $nan['tiers'][0]['unit_price'] = 'NaN';
ok( 'quote' === T2XB_Price::present( $nan, $ctx )['state'], 'non-numeric price -> quote' );
$fq = $good; $fq['tiers'][0]['min_qty'] = 0;
ok( 'quote' === T2XB_Price::present( $fq, $ctx )['state'], 'MOQ 0 -> quote' );
$stale = $good; $stale['fetched_at'] = $now - 200000;
ok( 'stale_price' === T2XB_Price::present( $stale, $ctx )['reason'], 'stale price -> quote' );
$future = $good; $future['fetched_at'] = $now + 99999;
ok( 'quote' === T2XB_Price::present( $future, $ctx )['state'], 'future-dated price -> quote' );
$usd = $good; $usd['currency'] = 'USD';
ok( 'unavailable' === T2XB_Price::present( $usd, $ctx )['state'], 'currency mismatch (no conversion) -> unavailable' );
ok( 'prices_gated' === T2XB_Price::present( $good, array( 'currency' => 'GBP', 'prices_open' => false, 'now' => $now ) )['reason'], 'gate closed -> quote' );
$st = $good; $st['stock']['fetched_at'] = $now - 999999;
ok( 'unknown' === T2XB_Price::present( $st, $ctx )['stock'], 'stale stock -> unknown, never in stock' );
ok( 'unknown' === T2XB_Price::stock( array( 'state' => 'plenty' ), $now, 100 ), 'unknown stock word -> unknown' );

// Identity.
ok( ! T2XB_Identity::classify( array( 'status' => 'RESOLVED' ), array( 'gtin' ) )['publishable'], 'RESOLVED without registry key not publishable' );
ok( 'UNRESOLVED' === T2XB_Identity::classify( array( 'status' => 'UNRESOLVED', 'upi' => 'u' ), array() )['status'], 'unresolved stays unresolved' );
ok( 'ERROR' === T2XB_Identity::classify( array( 'status' => 'probably' ), array() )['status'], 'unknown status -> error' );
ok( 'ERROR' === T2XB_Identity::classify( null, array() )['status'], 'no answer (backend down) -> error, not resolved' );
$c = T2XB_Identity::classify( array( 'status' => 'RESOLVED', 'upi' => 'secret-upi', 'attributes' => array( 'gtin' => '1', 'product_key' => 'k', 'upi' => 'u', 'asin' => 'B0' ) ), array( 'gtin' ) );
ok( $c['publishable'] && array( 'gtin' => '1' ) === $c['attributes'], 'resolved: only public attributes, upi/product_key dropped' );

// Fields.
ok( T2XB_Fields::is_private_key( 'supplier_cost_gbp' ) && T2XB_Fields::is_private_key( 'UPI' ) && T2XB_Fields::is_private_key( 'x_product_key' ), 'private key detection' );
ok( ! T2XB_Fields::is_private_key( 'resale_margin_band' ) && ! T2XB_Fields::is_private_key( 'gtin' ), 'public keys pass' );
ok( array( 'a' => array( 'b' => 1 ) ) === T2XB_Fields::allow( array( 'a' => array( 'b' => 1, 'upi' => 2 ), 'cost' => 3 ), array( 'a', 'b', 'upi', 'cost' ) ), 'allow drops private keys even if allowlisted' );
ok( array( 'x.upi' ) === T2XB_Fields::leaks( array( 'x' => array( 'upi' => 1 ) ) ), 'leak finder' );

// Tokens.
$t = T2XB_Tokens::sign( array( 'site' => 'P4', 'user' => 5, 'obj' => 9 ), 's3cret', 900, $now );
ok( 9 === T2XB_Tokens::verify( $t, 's3cret', $now + 10, array( 'site' => 'P4', 'user' => 5 ) )['obj'], 'valid token' );
ok( 'expired' === T2XB_Tokens::verify( $t, 's3cret', $now + 901, array( 'site' => 'P4', 'user' => 5 ) )['error'], 'expired token' );
ok( 'wrong_subject' === T2XB_Tokens::verify( $t, 's3cret', $now, array( 'site' => 'P4', 'user' => 6 ) )['error'], 'other user cannot use token' );
ok( 'wrong_subject' === T2XB_Tokens::verify( $t, 's3cret', $now, array( 'site' => 'P8', 'user' => 5 ) )['error'], 'other site cannot use token' );
ok( 'bad_signature' === T2XB_Tokens::verify( $t, 'other', $now, array() )['error'], 'bad signature' );
list( $b, $m ) = explode( '.', $t );
$tampered = rtrim( strtr( base64_encode( json_encode( array( 'site' => 'P4', 'user' => 5, 'obj' => 10, 'exp' => $now + 900 ) ) ), '+/', '-_' ), '=' ) . '.' . $m;
ok( 'bad_signature' === T2XB_Tokens::verify( $tampered, 's3cret', $now, array() )['error'], 'tampered payload' );
ok( 'malformed' === T2XB_Tokens::verify( 'abc', 's3cret', $now, array() )['error'], 'malformed token' );

// Uploads.
$tmp = sys_get_temp_dir() . '/t2xb-unit-' . getmypid();
@mkdir( $tmp );
file_put_contents( "$tmp/a.csv", "EAN,Title,Qty\n4006381333931,Pen,5\n123,Bad,1\n,No id,1\n=HYPERLINK(\"x\"),Evil,1\n" );
$v = T2XB_Upload::validate( 'list.csv', filesize( "$tmp/a.csv" ), "$tmp/a.csv" );
ok( $v['ok'] && 'csv' === $v['type'], 'valid csv accepted' );
$parsed = T2XB_Upload::parse_csv( "$tmp/a.csv" );
ok( 4 === count( $parsed['lines'] ) && '04006381333931' === $parsed['lines'][0]['gtin'] && 3 === $parsed['invalid'] && 0 === $parsed['skipped'], 'csv parse keeps invalid rows as INVALID lines (none disappear)' );
ok( 'invalid_gtin' === $parsed['lines'][1]['reason'] && 'no_identifier' === $parsed['lines'][2]['reason'], 'invalid row reasons' );
ok( 'no_identifier_column' === T2XB_Upload::map_rows( array( array( 'Name' ), array( 'x' ) ) )['error'], 'file without identifier column is an error, not an empty success' );
ok( ! T2XB_Upload::validate( 'shell.php.csv', 10, "$tmp/a.csv" )['ok'], 'double extension php rejected' );
ok( ! T2XB_Upload::validate( 'x.svg', 10, "$tmp/a.csv" )['ok'], 'svg rejected' );
ok( ! T2XB_Upload::validate( 'list.csv', 99999999, "$tmp/a.csv" )['ok'], 'size mismatch / oversize rejected' );
file_put_contents( "$tmp/b.csv", "<?php system(\$_GET['c']); ?>" );
ok( ! T2XB_Upload::validate( 'b.csv', filesize( "$tmp/b.csv" ), "$tmp/b.csv" )['ok'], 'php payload in csv rejected' );
file_put_contents( "$tmp/c.csv", "a,b\0c" );
ok( ! T2XB_Upload::validate( 'c.csv', filesize( "$tmp/c.csv" ), "$tmp/c.csv" )['ok'], 'binary csv rejected' );
file_put_contents( "$tmp/d.xlsx", "PK\x03\x04not a zip" );
ok( ! T2XB_Upload::validate( 'd.xlsx', filesize( "$tmp/d.xlsx" ), "$tmp/d.xlsx" )['ok'], 'fake xlsx rejected' );
$z = new ZipArchive();
$z->open( "$tmp/e.xlsx", ZipArchive::CREATE );
$z->addFromString( '[Content_Types].xml', '<Types/>' );
$z->addFromString( 'xl/workbook.xml', '<workbook/>' );
$z->close();
ok( T2XB_Upload::validate( 'e.xlsx', filesize( "$tmp/e.xlsx" ), "$tmp/e.xlsx" )['ok'], 'real xlsx container accepted' );
$z = new ZipArchive();
$z->open( "$tmp/f.xlsx", ZipArchive::CREATE );
$z->addFromString( 'xl/sharedStrings.xml', '<sst><si><t>EAN</t></si><si><t>Pen</t></si><si><r><t>Rich </t></r><r><t>title</t></r></si></sst>' );
$z->addFromString( 'xl/worksheets/sheet1.xml', '<worksheet><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="inlineStr"><is><t>Title</t></is></c></row><row r="2"><c r="A2"><v>4006381333931</v></c><c r="C2" t="s"><v>1</v></c></row><row r="3"><c r="A3"><v>12</v></c><c r="C3" t="s"><v>2</v></c></row></sheetData></worksheet>' );
$z->close();
$x = T2XB_Upload::parse_xlsx( "$tmp/f.xlsx" );
ok( 2 === count( $x['lines'] ) && 'Pen' === $x['lines'][0]['title'] && '04006381333931' === $x['lines'][0]['gtin'] && 'INVALID' === $x['lines'][1]['status'] && 'Rich title' === $x['lines'][1]['title'], 'xlsx rows read (shared, inline, rich text, sparse columns)' );
ok( "'=1+1" === T2XB_Upload::safe_cell( '=1+1' ) && "'@x" === T2XB_Upload::safe_cell( '@x' ) && 'abc' === T2XB_Upload::safe_cell( 'abc' ), 'export cells formula-safe' );
ok( '' === T2XB_Upload::gtin( '4006381333932' ) && '00012345678905' === T2XB_Upload::gtin( '012345678905' ), 'gtin check digit' );

// Idempotency and rate limit.
$store = array();
$get = function ( $k ) use ( &$store ) { return $store[ $k ] ?? false; };
$set = function ( $k, $v, $t ) use ( &$store ) { $store[ $k ] = $v; };
$k = str_repeat( 'a', 32 );
$first = T2XB_Idempotency::check( $get, 'P1|quote|0', $k );
ok( $first['valid'] && null === $first['replay'], 'first submit' );
$store[ $first['slot'] ] = 'P1-REF';
ok( 'P1-REF' === T2XB_Idempotency::check( $get, 'P1|quote|0', $k )['replay'], 'double submit returns first reference' );
ok( null === T2XB_Idempotency::check( $get, 'P9|quote|0', $k )['replay'], 'same key on another site is a different slot' );
ok( ! T2XB_Idempotency::check( $get, 's', 'short' )['valid'], 'bad idempotency key rejected' );
$hits = 0;
for ( $i = 0; $i < 7; $i++ ) { $hits += T2XB_RateLimit::hit( $get, $set, 'ip', 5, 600, $now ) ? 1 : 0; }
ok( 5 === $hits, 'rate limit 5 per window' );

$claims = array();
$ins = function ( $slot, $v ) use ( &$claims ) { if ( isset( $claims[ $slot ] ) ) { return false; } $claims[ $slot ] = $v; return true; };
ok( T2XB_Idempotency::claim( $ins, 's1' ) && ! T2XB_Idempotency::claim( $ins, 's1' ), 'only the first claim of a slot wins' );

// Legacy catalogue adapter.
$f = array( 'regular_price' => '20.00', 'currency' => 'GBP', 'modified' => $now - 60, 'manage_stock' => true, 'stock_quantity' => 3 );
$id = T2XB_Legacy::identity( array( '_exsel_upi' => 'GTIN-04006381333931' ), array( 'global_unique_id' => '4006381333931' ) );
ok( 'RESOLVED' === $id['status'] && $id['has_identity'] && array( 'gtin' => '04006381333931' ) === $id['attributes'], 'legacy _exsel_upi resolves; only attributes returned' );
ok( 'UNRESOLVED' === T2XB_Legacy::identity( array( 'envision_gtin14' => '04006381333931' ), array() )['status'], 'identity stamp alone is not a resolution' );
ok( 'malformed_upi' === T2XB_Legacy::identity( array( '_exsel_upi' => 'GTIN-123' ), array() )['source'], 'malformed legacy UPI rejected' );
ok( 'RESOLVED' === T2XB_Legacy::identity( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '00012345678905' ), array() )['status'], 'M14 store-link GTIN resolves' );
ok( 'UNRESOLVED' === T2XB_Legacy::identity( array( 'exsel_upi_gtin_state' => 'none|ambiguous' ), array() )['status'], 'M14 none state stays unresolved' );
ok( 'UNRESOLVED' === T2XB_Legacy::identity( array( '_t2xb_identity_status' => 'UNRESOLVED', '_exsel_upi' => 'GTIN-04006381333931' ), array() )['status'], 'native bridge status takes precedence' );
$o = T2XB_Legacy::offer( array( '_wcmmq_min_qty' => 10, '_tiered_price_rules_type' => 'percentage', '_percentage_price_rules' => array( 50 => '10' ) ), $f );
$pp = T2XB_Price::present( $o, array( 'currency' => 'GBP', 'prices_open' => true, 'now' => $now ) );
ok( 'priced' === $pp['state'] && array( array( 'min_qty' => 10, 'unit_price' => 20.0 ), array( 'min_qty' => 50, 'unit_price' => 18.0 ) ) === $pp['tiers'] && 'in_stock' === $pp['stock'], 'legacy tiers: base at MOQ, percentage rule applied' );
$zero = T2XB_Legacy::offer( array(), array( 'regular_price' => '0' ) + $f );
ok( 'quote' === T2XB_Price::present( $zero, array( 'currency' => 'GBP', 'prices_open' => true, 'now' => $now ) )['state'], 'legacy zero price -> quote (tier-0 defect never shown)' );
$bad = T2XB_Legacy::offer( array( '_tiered_price_rules_type' => 'percentage', '_percentage_price_rules' => array( 20 => '100' ) ), $f );
ok( 'invalid_tier' === T2XB_Price::present( $bad, array( 'currency' => 'GBP', 'prices_open' => true, 'now' => $now ) )['reason'], 'a 100% rule makes a zero tier -> quote' );
ok( 'stale_price' === T2XB_Price::present( T2XB_Legacy::offer( array(), array( 'modified' => $now - 999999 ) + $f ), array( 'currency' => 'GBP', 'prices_open' => true, 'now' => $now ) )['reason'], 'old modified time -> stale' );
ok( 'quote' === T2XB_Price::present( T2XB_Legacy::offer( array(), array( 'regular_price' => '' ) + $f ), array( 'currency' => 'GBP', 'prices_open' => true, 'now' => $now ) )['state'], 'empty legacy price -> quote' );

// Purchase guard.
$p4 = T2XB_Config::load( 'P4', $cfg );
ok( T2XB_Commerce::allowed( $p4, 4353 ) && T2XB_Commerce::allowed( $p4, 4352 ) && ! T2XB_Commerce::allowed( $p4, 4351 ), 'P4 allowlist' );
$p4['gates']['two_package_exception']['open'] = false;
ok( ! T2XB_Commerce::allowed( $p4, 4353 ), 'P4 allowlist needs its gate' );
ok( ! T2XB_Commerce::allowed( T2XB_Config::load( 'P9', $cfg ), 1 ) && ! T2XB_Commerce::allowed( T2XB_Config::load( 'P10', $cfg ), 1 ), 'P9 closed, P10 gated shut' );
ok( T2XB_Commerce::allowed( T2XB_Config::load( 'P1', $cfg ), 1 ), 'P1 unchanged' );
ok( ! T2XB_Commerce::allowed( array(), 1 ) && ! T2XB_Commerce::allowed( array( 'commerce' => array( 'mode' => 'gated' ) ), 1 ), 'missing commerce config or gated without gates fails closed' );

// Entitlements.
$g = array( 'P5' => array( 'unit.compound' => 0, 'unit.predictive' => $now - 1 ) );
ok( 'active' === T2XB_Entitlements::state( $g, 'P5', 'unit.compound', $now ), 'active entitlement' );
ok( 'expired' === T2XB_Entitlements::state( $g, 'P5', 'unit.predictive', $now ), 'expired entitlement' );
ok( 'missing' === T2XB_Entitlements::state( $g, 'P5', 'unit.prescriptive', $now ), 'missing entitlement' );
ok( 'missing' === T2XB_Entitlements::state( $g, 'P8', 'unit.compound', $now ), 'grant on one site does not apply to another' );

// Adapters.
$env = array( 'site' => 'P8', 'mode' => 'production', 'fixtures' => array( 'match_offers' => array( 'lines' => array() ) ), 'endpoints' => array(), 'secret' => 'x', 'now' => $now );
ok( 'blocked' === T2XB_Adapters::call( 'match_offers', array(), $env )['status'], 'production without endpoint is blocked; no fixture fallback' );
$env['endpoints']['match_offers'] = 'http://insecure.example';
$env['http'] = function () { return array( 200, '{}' ); };
ok( 'blocked' === T2XB_Adapters::call( 'match_offers', array(), $env )['status'], 'non-https endpoint refused' );
$env['endpoints']['match_offers'] = 'https://backend.example/v1';
$env['http'] = function () { return null; };
ok( 'error' === T2XB_Adapters::call( 'match_offers', array(), $env )['status'], 'backend unavailable -> error state' );
$env['http'] = function () { return array( 200, json_encode( array( 'schema' => 't2x.contract.v1', 'site' => 'P9', 'data' => array( 'x' => 1 ) ) ) ); };
ok( 'forbidden_site' === T2XB_Adapters::call( 'match_offers', array(), $env )['error'], 'response for another site discarded' );
$env['http'] = function () { return array( 200, json_encode( array( 'schema' => 'v0' ) ) ); };
ok( 'schema_mismatch' === T2XB_Adapters::call( 'match_offers', array(), $env )['error'], 'schema mismatch' );
$seen = array();
$env['http'] = function ( $u, $h, $b, $t ) use ( &$seen ) { $seen = array( $h, $b, $t ); return array( 200, json_encode( array( 'schema' => 't2x.contract.v1', 'site' => 'P8', 'fetched_at' => 1, 'data' => array( 'lines' => array() ) ) ) ); };
ok( 'ok' === T2XB_Adapters::call( 'match_offers', array( 'request_id' => 'r1' ), $env )['status'], 'signed call ok' );
ok( hash_equals( hash_hmac( 'sha256', $seen[0]['X-T2X-Timestamp'] . '.' . $seen[1], 'x' ), $seen[0]['X-T2X-Signature'] ) && $seen[2] <= 5, 'request signed, timeout bounded' );
$env['mode'] = 'preview';
ok( ! empty( T2XB_Adapters::call( 'match_offers', array(), $env )['preview'] ), 'preview fixture labelled preview' );

array_map( 'unlink', glob( "$tmp/*" ) );
rmdir( $tmp );
echo json_encode( $R );
