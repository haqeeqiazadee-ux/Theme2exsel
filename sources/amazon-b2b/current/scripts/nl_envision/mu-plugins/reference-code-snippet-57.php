/** Page shell for the older full-width pages: landmark, margins, breadcrumb; legal pages get a titled, centred layout with contents. */
add_filter( 'the_content', function ( $content ) {
    $page_ids = array( 60733, 69636, 47791, 17024, 17026, 69665, 2181 );
    if ( is_admin() || is_feed() || ! in_the_loop() || ! is_main_query()
        || ! is_page( $page_ids ) || ! in_array( get_the_ID(), $page_ids, true )
        || 'elementor_header_footer' !== get_page_template_slug( get_the_ID() ) ) {
        return $content;
    }
    // Preserve a content template that already supplies its own main landmark.
    if ( preg_match( '/<main(?:\s|>)/i', $content ) ) {
        return $content;
    }
    $crumb = '';
    if ( function_exists( 'theme2exsel_breadcrumb' ) ) {
        ob_start();
        theme2exsel_breadcrumb();
        // The theme's name gate shows "Page" for some legal titles; these are our own fixed page titles.
        $crumb = str_replace( '>' . __( 'Page', 'theme2exsel' ) . '<', '>' . esc_html( get_the_title() ) . '<', ob_get_clean() );
    }
    if ( ! in_array( get_the_ID(), array( 47791, 17024, 17026 ), true ) ) {
        $title = preg_match( '/<h1(?:\s|>)/i', $content ) ? ''
            : '<h1 class="ttl">' . esc_html( get_the_title() ) . '</h1>';
        return '<main id="main" class="wrap page-main">' . $crumb . $title . $content . '</main>';
    }

    // Legal pages. Presentation only: the wording stays the same and is only placed differently.
    $clean   = preg_replace( '#^\s*<blockquote>\s*<p>(?:&nbsp;|\xC2\xA0|\s)*</p>\s*</blockquote>\s*#i', '', $content );
    $content = null === $clean ? $content : $clean;
    $clean   = preg_replace( '/\s+style="text-align:\s*justify;?"/i', '', $content );
    $content = null === $clean ? $content : $clean;

    // Everything before the first section heading (title, company details, date) moves to the page header.
    $split = stripos( $content, '<h2' );
    $head  = false === $split ? '' : substr( $content, 0, $split );
    $rest  = false === $split ? $content : substr( $content, $split );
    $title = esc_html( get_the_title() );
    if ( preg_match( '#<h1[^>]*>(.*?)</h1>#si', $head, $m ) ) {
        $title = $m[1];
        $head  = str_replace( $m[0], '', $head );
    }
    $clean = preg_replace( '#<hr\b[^>]*>\s*$#i', '', trim( $head ) );
    $head  = null === $clean ? $head : $clean;

    // Contents list from the section headings.
    $toc   = array();
    $clean = preg_replace_callback( '#<h2\b([^>]*)>(.*?)</h2>#si', function ( $h ) use ( &$toc ) {
        if ( preg_match( '/\sid=["\']([^"\']+)["\']/i', $h[1], $found ) ) {
            $id = $found[1];
            $at = $h[1];
        } else {
            $id = 'section-' . ( count( $toc ) + 1 );
            $at = $h[1] . ' id="' . $id . '"';
        }
        $toc[] = '<li><a href="#' . esc_attr( $id ) . '">' . esc_html( trim( wp_strip_all_tags( $h[2] ) ) ) . '</a></li>';
        return '<h2' . $at . '>' . $h[2] . '</h2>';
    }, $rest );
    $rest = null === $clean ? $rest : $clean;
    $nav  = count( $toc ) > 1 ? '<nav class="env-legal__toc" aria-label="On this page"><p>On this page</p><ol>' . implode( '', $toc ) . '</ol></nav>' : '';

    return '<main id="main" class="wrap env-legal' . ( $nav ? ' env-legal--toc' : '' ) . '">' . $crumb
        . '<header class="env-legal__head"><p class="env-legal__eyebrow">Legal</p><h1>' . $title . '</h1>'
        . ( '' !== trim( $head ) ? '<div class="env-legal__meta">' . $head . '</div>' : '' ) . '</header>'
        . '<div class="env-legal__layout">' . $nav . '<article class="env-legal__body entry-content">' . $rest . '</article></div></main>';
}, 99 );

add_action( 'wp_head', function () {
    if ( ! is_page( array( 47791, 17024, 17026, 2181, 69636 ) ) ) {
        return;
    }
    echo '<style id="env-legal-css">
.env-legal{max-width:1180px;padding-bottom:var(--s-7)}
.env-legal__head{background:var(--surface-2);border:1px solid var(--line);border-radius:var(--r-s);padding:clamp(24px,4vw,44px);margin:0 0 var(--s-5)}
.env-legal__eyebrow{font-size:.82rem;font-weight:800;letter-spacing:.11em;text-transform:uppercase;color:var(--link);margin:0 0 var(--s-2)}
.env-legal__head h1{font:800 clamp(1.75rem,1.2rem + 1.9vw,2.75rem)/1.12 var(--display);letter-spacing:-.025em;color:var(--ink);margin:0}
.env-legal__meta{margin-top:var(--s-4);color:var(--ink-2);font-size:var(--fs-1);line-height:1.6}
.env-legal__meta p{margin:var(--s-2) 0 0}
.env-legal__meta a{color:var(--link)}
.env-legal__meta a[href^="tel:"]{white-space:nowrap}
.env-legal__layout{display:block}
.env-legal--toc .env-legal__layout{display:grid;grid-template-columns:270px minmax(0,1fr);gap:var(--s-5);align-items:start}
.env-legal__toc{position:sticky;top:120px;max-height:calc(100vh - 136px);overflow:auto;border:1px solid var(--line);border-radius:var(--r-s);padding:var(--s-4);background:var(--surface);font-size:var(--fs-1);line-height:1.35}
.env-legal__toc p{font-weight:800;color:var(--ink);margin:0 0 var(--s-2)}
.env-legal__toc ol{list-style:none;margin:0;padding:0}
.env-legal__toc li{margin:0}
.env-legal__toc a{display:block;padding:6px 8px;margin:0 -8px;border-radius:6px;color:var(--ink-2);text-decoration:none}
.env-legal__toc a:hover{background:var(--surface-2);color:var(--link)}
.env-legal__body{min-width:0;border:1px solid var(--line);border-radius:var(--r-s);background:var(--surface);padding:clamp(20px,3.5vw,44px)}
.env-legal__body h2{font-size:1.35rem;margin-top:var(--s-6);padding-top:var(--s-5);border-top:1px solid var(--div);scroll-margin-top:124px}
.admin-bar .env-legal__toc{top:152px;max-height:calc(100vh - 168px)}
.admin-bar .env-legal__body h2{scroll-margin-top:156px}
.env-legal__body h2:first-child{margin-top:0;padding-top:0;border-top:0}
.env-legal__body ul,.env-legal__body ol{padding-left:1.4em}
.env-legal__body hr{display:none}
@media(max-width:900px){.env-legal--toc .env-legal__layout{display:block}.env-legal__toc{display:none}}
.page-id-69636 #main{max-width:1180px}
.page-id-2181 #main{max-width:640px;padding-bottom:var(--s-7)}
.page-id-2181 .woocommerce-form-track-order{margin-top:var(--s-4);padding:clamp(20px,3vw,32px);border:1px solid var(--line);border-radius:var(--r-s);background:var(--surface)}
.page-id-2181 .woocommerce-form-track-order p{margin:0 0 var(--s-4);float:none;width:auto}
.page-id-2181 .woocommerce-form-track-order label{display:block;font-weight:700;margin-bottom:6px}
.page-id-2181 .woocommerce-form-track-order input.input-text{display:block;width:100%;min-height:44px;padding:10px 12px;border:1px solid var(--line-strong);border-radius:6px;background:var(--surface);color:var(--ink)}
.page-id-2181 .woocommerce-form-track-order button{min-height:44px;padding:10px 24px;border:0;border-radius:999px;background:#f8ba3c;color:#101827;font-weight:700;cursor:pointer}
.page-id-2181 .woocommerce-form-track-order button:hover{background:#e4a71d}
</style>';
} );
