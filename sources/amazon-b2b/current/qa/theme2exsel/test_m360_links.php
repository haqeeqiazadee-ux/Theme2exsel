<?php
/** Offline tests for theme2exsel_m360_internal_links_only (Codex backlog PR 186 N1 unclosed raw-text block, N2 mixed doc__links line). Run: php qa/theme2exsel/test_m360_links.php */
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function home_url() { return 'https://shop.test'; }
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
$src = (string) file_get_contents( dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/theme2exsel/inc/m360.php' );
check( 'function found', 1 === preg_match( '/function theme2exsel_m360_internal_links_only\(.*?\n}\n/s', $src, $m ) );
eval( $m[0] );
$f = 'theme2exsel_m360_internal_links_only';
check( 'off-site anchor loses its link, keeps text', '<p><span class="extl">Maker</span></p>' === $f( '<p><a href="https://maker.example/x">Maker</a></p>' ) );
check( 'same-site anchor untouched', '<a href="https://shop.test/a/">A</a>' === $f( '<a href="https://shop.test/a/">A</a>' ) );
check( 'mailto/tel untouched', '<a href="mailto:a@b.test">m</a><a href="tel:+31">t</a>' === $f( '<a href="mailto:a@b.test">m</a><a href="tel:+31">t</a>' ) );
$closed = '<script>var a="<a href=\'https://x.example/\'>x</a>";</script><a href="https://x.example/">X</a>';
check( 'closed script passes byte for byte, anchor after it unlinked', '<script>var a="<a href=\'https://x.example/\'>x</a>";</script><span class="extl">X</span>' === $f( $closed ) );
/* N1: an unclosed block is protected to the end of the page */
$unclosed = '<p><a href="https://x.example/">X</a></p><template><a href="https://y.example/">Y</a><p>rest';
$r = $f( $unclosed );
check( 'N1: unclosed template content is not rewritten', false !== strpos( $r, '<template><a href="https://y.example/">Y</a><p>rest' ) );
check( 'N1: markup before it is still rewritten', 0 === strpos( $r, '<p><span class="extl">X</span></p>' ) );
check( 'N1: unclosed script too', '<script>if(a<b){x="<a href=\'https://z.example/\'>z</a>"}' === $f( '<script>if(a<b){x="<a href=\'https://z.example/\'>z</a>"}' ) );
/* N2 */
$off = '<p class="doc__links"><a href="https://maker.example/d.pdf" target="_blank">Open in a new tab</a></p>';
check( 'doc line with only an off-site link is dropped', '' === $f( $off ) );
$mixed = '<p class="doc__links"><a href="https://maker.example/d.pdf">Maker copy</a> <a href="https://shop.test/docs/d.pdf">Our copy</a></p>';
$r = $f( $mixed );
check( 'N2: mixed line is kept', false !== strpos( $r, 'doc__links' ) );
check( 'N2: its same-site link survives', false !== strpos( $r, '<a href="https://shop.test/docs/d.pdf">Our copy</a>' ) );
check( 'N2: its off-site link is unlinked', false !== strpos( $r, '<span class="extl">Maker copy</span>' ) && false === strpos( $r, 'maker.example' ) );
$rel = '<p class="doc__links"><a href="https://maker.example/d.pdf">Maker copy</a> <a href="/docs/d.pdf">Our copy</a></p>';
$r = $f( $rel );
check( 'N2: off-site absolute + same-site RELATIVE link: line kept, relative link survives', false !== strpos( $r, 'doc__links' ) && false !== strpos( $r, '<a href="/docs/d.pdf">Our copy</a>' ) && false !== strpos( $r, '<span class="extl">Maker copy</span>' ) );
$tel = '<p class="doc__links"><a href="https://maker.example/d.pdf">Maker copy</a> <a href="mailto:a@b.test">Ask us</a></p>';
check( 'N2: off-site link + mailto: line kept', false !== strpos( $f( $tel ), 'mailto:a@b.test' ) );
$onsite = '<p class="doc__links"><a href="https://shop.test/docs/d.pdf">Our copy</a></p>';
check( 'doc line with only a same-site link is kept', $onsite === $f( $onsite ) );
check( 'empty input returned as is', '' === $f( '' ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
