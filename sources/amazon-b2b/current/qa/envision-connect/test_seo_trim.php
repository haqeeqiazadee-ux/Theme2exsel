<?php
/** Offline tests for envision_seo_trim (Codex backlog R2-01 literal "<", R2-02 early cut / unclosed "("). Run: php -d extension=mbstring qa/envision-connect/test_seo_trim.php */
function wp_strip_all_tags( $s ) { return trim( strip_tags( (string) $s ) ); }
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
$src = (string) file_get_contents( dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-seo.php' );
check( 'function found', 1 === preg_match( '/function envision_seo_trim\(.*?\n}\n/s', $src, $m ) );
eval( $m[0] );
check( 'tags in stored HTML are stripped', 'Fast cable' === envision_seo_trim( '<p>Fast <b>cable</b></p>' ) );
check( 'R2-01: an encoded literal <...> survives', 'Adapter <USB-C> 1m' === envision_seo_trim( 'Adapter &lt;USB-C&gt; 1m' ) );
check( 'R2-01: "<1m" in a name is kept', 'Patch cable <1m Cat6' === envision_seo_trim( 'Patch cable &lt;1m Cat6' ) );
check( 'entities decode once', 'A & B' === envision_seo_trim( 'A &amp; B' ) );
check( 'short text unchanged', 'Short.' === envision_seo_trim( 'Short.' ) );
$long = str_repeat( 'word ', 60 );
$r = envision_seo_trim( $long, 155 );
check( 'long text cut at a word boundary with ellipsis, within the limit', mb_strlen( $r ) <= 155 && '…' === mb_substr( $r, -1 ) && ' ' !== mb_substr( $r, -2, 1 ) );
/* R2-02: a very long second word must not collapse the cut to the first word */
$r = envision_seo_trim( 'HP ' . str_repeat( 'x', 200 ), 70 );
check( 'R2-02: early boundary is ignored, cut near the limit', mb_strlen( $r ) >= 60 && mb_strlen( $r ) <= 70 );
/* R2-02: an unclosed "(" is not left at the end */
$r = envision_seo_trim( 'Rack mount server chassis with redundant power (hot-swap, 800W platinum, 2U depth 650mm, tool-less rails included)', 90 );
check( 'R2-02: unclosed "(" fragment dropped', false === strpos( $r, '(' ) && mb_strlen( $r ) <= 90 );
$r = envision_seo_trim( 'Rack mount (hot-swap) server chassis with redundant power supplies and tool-less rails for 19-inch cabinets', 70 );
check( 'balanced parentheses kept', false !== strpos( $r, '(hot-swap)' ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
