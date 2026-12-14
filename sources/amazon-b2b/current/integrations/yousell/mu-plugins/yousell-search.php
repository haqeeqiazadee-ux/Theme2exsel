<?php
/** Product search, checkout handoff and owner-only report downloads. */
defined( 'ABSPATH' ) || exit;

function ys_search_catalog() {
    return array(
        'profit-passports' => array( 'Profit check', 'ASIN, EAN, UPC or GTIN', 'Amazon UK · up to 10 products', true ),
        'research-brief' => array( 'Product research', 'Enter a product category', 'Amazon UK · supported categories', true ),
        'expansion-check' => array( 'Market expansion', 'ASIN, EAN, UPC or GTIN', 'Up to 20 products · choose your target markets', false ),
        'route-plan' => array( 'Fulfilment costs', 'Enter an Amazon ASIN', 'Up to 20 products · compare your dated delivery quotes', false ),
        'listing-gap-report' => array( 'Listing review', 'Enter an Amazon ASIN', 'One listing · three competitors', false ),
        'supplier-analysis' => array( 'Supplier analysis', 'Add your report files below', 'One supplier list · up to 500 lines', false ),
        'account-audit' => array( 'Account audit', 'Add your report files below', 'One seller account · up to 10 priorities', false ),
        'wholesale-block' => array( 'Wholesale sourcing', 'Add your report files below', '30 days · two supplier lists', false ),
    );
}

function ys_search_product( $key ) {
    $ids = get_posts( array( 'post_type' => 'product', 'post_status' => 'publish', 'meta_key' => '_ys_key', 'meta_value' => $key, 'numberposts' => 1, 'fields' => 'ids' ) );
    return $ids ? wc_get_product( $ids[0] ) : false;
}

/** Keep barcode zeroes; check the GS1 check digit rather than accepting any number. */
function ys_search_identifier( $value ) {
    $value = strtoupper( trim( $value ) );
    if ( preg_match( '/^[A-Z0-9]{10}$/D', $value ) && ! ctype_digit( $value ) ) { return $value; }
    if ( ! preg_match( '/^(?:[0-9]{8}|[0-9]{12,14})$/D', $value ) ) { return false; }
    $sum = 0; $weight = 3;
    for ( $i = strlen( $value ) - 2; $i >= 0; $i-- ) { $sum += (int) $value[$i] * $weight; $weight = 4 - $weight; }
    return ( 10 - $sum % 10 ) % 10 === (int) substr( $value, -1 ) ? $value : false;
}

function ys_search_session() {
    if ( ! WC()->cart ) { wc_load_cart(); }
    WC()->session->set_customer_session_cookie( true );
}

add_action( 'wp_ajax_ys_search_config', 'ys_search_config' );
add_action( 'wp_ajax_nopriv_ys_search_config', 'ys_search_config' );
function ys_search_config() {
    nocache_headers();
    wp_send_json_success( array( 'nonce' => wp_create_nonce( 'ys_search' ) ) );
}

add_action( 'wp_ajax_ys_search_prepare', 'ys_search_prepare' );
add_action( 'wp_ajax_nopriv_ys_search_prepare', 'ys_search_prepare' );
function ys_search_prepare() {
    check_ajax_referer( 'ys_search', 'nonce' );
    $catalog = ys_search_catalog();
    $key = sanitize_key( wp_unslash( $_POST['service'] ?? '' ) );
    if ( ! isset( $catalog[$key] ) ) { wp_send_json_error( array( 'message' => 'Choose a service.' ), 400 ); }
    $rate = 'ys_search_' . hash_hmac( 'sha256', (string) ( $_SERVER['REMOTE_ADDR'] ?? '' ), wp_salt() );
    $used = (int) get_transient( $rate );
    if ( $used >= 30 ) { wp_send_json_error( array( 'message' => 'Please wait a few minutes before trying again.' ), 429 ); }
    set_transient( $rate, $used + 1, 10 * MINUTE_IN_SECONDS );
    $product = ys_search_product( $key );
    if ( ! $product ) { wp_send_json_error( array( 'message' => 'This service is currently unavailable.' ), 503 ); }
    $identifier = sanitize_text_field( wp_unslash( $_POST['identifier'] ?? '' ) );
    if ( strlen( $identifier ) > 160 ) { wp_send_json_error( array( 'message' => 'Enter a product identifier or a short category name.' ), 400 ); }
    $buy = sanitize_text_field( wp_unslash( $_POST['buy'] ?? '' ) );
    $market = sanitize_text_field( wp_unslash( $_POST['market'] ?? '' ) );
    if ( ! in_array( $market, array( 'UK', 'US', 'DE', 'FR', 'IT', 'ES', 'Other' ), true ) ) { wp_send_json_error( array( 'message' => 'Choose your target marketplace country.' ), 400 ); }
    if ( function_exists( 'ys_workflow_keys' ) && in_array( $key, ys_workflow_keys(), true ) ) {
        ys_workflow_prepare( $key, $market, $product, $catalog );
        return;
    }
    $requires_file = in_array( $key, array( 'supplier-analysis', 'account-audit', 'wholesale-block' ), true );
    if ( ! $requires_file && 'research-brief' !== $key ) {
        $identifier = ys_search_identifier( $identifier );
        if ( ! $identifier ) { wp_send_json_error( array( 'message' => 'Enter a 10-character ASIN or a valid EAN, UPC or GTIN, including its check digit.' ), 400 ); }
        if ( in_array( $key, array( 'route-plan', 'listing-gap-report' ), true ) && strlen( $identifier ) !== 10 ) { wp_send_json_error( array( 'message' => 'This service needs an Amazon ASIN.' ), 400 ); }
    }
    $amount = '' !== $buy && preg_match( '/^\d{1,5}(?:\.\d{1,2})?$/D', $buy ) ? (float) $buy : null;
    if ( in_array( $key, array( 'profit-passports', 'research-brief' ), true ) && ( null === $amount || $amount <= 0 ) ) { wp_send_json_error( array( 'message' => 'Enter your buy price or research budget per unit, using numbers and a decimal point.' ), 400 ); }
    if ( 'research-brief' === $key && ! in_array( strtolower( $identifier ), array( 'computing', 'networking', 'storage', 'monitors', 'printer supplies' ), true ) ) { wp_send_json_error( array( 'message' => 'For product research, choose computing, networking, storage, monitors or printer supplies. Contact us about another category.' ), 400 ); }
    $note = 'research-brief' === $key ? 'Category: ' . strtolower( $identifier ) . '. Budget: ' . $buy : $identifier . ( null !== $amount ? ', ' . $buy : '' );
    if ( 'profit-passports' === $key && ! empty( $_POST['additional'] ) ) {
        $extra = sanitize_textarea_field( wp_unslash( $_POST['additional'] ) );
        $lines = array_values( array_filter( array_map( 'trim', explode( "\n", $extra ) ) ) );
        if ( count( $lines ) > 9 || strlen( $extra ) > 1500 ) { wp_send_json_error( array( 'message' => 'This package covers up to 10 products. Add at most nine more products.' ), 400 ); }
        foreach ( $lines as $line ) {
            if ( ! preg_match( '/^([A-Za-z0-9]+)\s*,\s*(\d{1,5}(?:\.\d{1,2})?)$/D', $line, $row ) || ! ys_search_identifier( $row[1] ) || (float) $row[2] <= 0 ) { wp_send_json_error( array( 'message' => 'For each additional product, enter an ASIN or barcode, then a comma and its buy price. Example: B0CHX3QBCH, 6.50' ), 400 ); }
            $note .= "\n" . ys_search_identifier( $row[1] ) . ', ' . $row[2];
        }
    }
    $supported = $catalog[$key][3] && 'UK' === $market;
    $open = $supported && $product->is_purchasable() && ! ys_e5_gated( $product );
    if ( $open ) { ys_search_session(); $open = count( WC()->payment_gateways()->get_available_payment_gateways() ) > 0; }
    $message = $open ? 'Your request is ready. Sign in or create an account, then continue to checkout and pay to start your report. Results appear in your account when complete.' : ( $supported ? 'This report is opening soon. Your product details have been checked; payment is not available yet.' : 'We’ll confirm coverage and the information needed for this service before you order. Send us your target country and requirements.' );
    if ( $open ) { WC()->session->set( 'ys_search_draft', array( 'key' => $key, 'note' => $note, 'market' => $market, 'at' => time() ) ); }
    wp_send_json_success( array( 'open' => $open, 'title' => $catalog[$key][0], 'identifier' => $requires_file ? 'File-based service' : $identifier, 'price' => html_entity_decode( wp_strip_all_tags( wc_price( (float) $product->get_regular_price() ) ), ENT_QUOTES, 'UTF-8' ), 'scope' => $catalog[$key][2], 'message' => $message, 'enquiry' => 'mailto:admin@yousell.online?subject=' . rawurlencode( 'Enquiry: ' . $catalog[$key][0] . ' / ' . $market ) ) );
}

add_action( 'wp_ajax_ys_search_checkout', 'ys_search_checkout' );
add_action( 'wp_ajax_nopriv_ys_search_checkout', 'ys_search_checkout' );
function ys_search_checkout() {
    check_ajax_referer( 'ys_search', 'nonce' );
    ys_search_session(); $draft = WC()->session->get( 'ys_search_draft' );
    if ( ! $draft || time() - (int) $draft['at'] > 1800 ) { wp_send_json_error( array( 'message' => 'Please search again to refresh your request.' ), 400 ); }
    $product = ys_search_product( $draft['key'] );
    if ( ! empty( $draft['intake_ref'] ) ) {
        if ( ! is_user_logged_in() || (int) $draft['intake_owner'] !== get_current_user_id() ) { wp_send_json_error( array( 'message' => 'Sign in to the account that uploaded these files.' ), 403 ); }
        try { ys_intake_load( $draft['intake_ref'], get_current_user_id(), $draft['key'] ); }
        catch ( Exception $e ) { wp_send_json_error( array( 'message' => 'Your secure inputs have expired. Please upload them again.' ), 409 ); }
    }
    if ( ! $product || ys_e5_gated( $product ) || ! $product->is_purchasable() || ! WC()->payment_gateways()->get_available_payment_gateways() ) { wp_send_json_error( array( 'message' => 'Checkout is not available for this report yet.' ), 409 ); }
    // One draft in the cart; do not erase unrelated purchases.
    foreach ( WC()->cart->get_cart() as $item ) {
        if ( isset( $item['ys_search'] ) ) { wp_send_json_success( array( 'url' => is_user_logged_in() ? wc_get_cart_url() : wc_get_page_permalink( 'myaccount' ), 'message' => 'Review the report already in your cart before adding another.' ) ); }
    }
    $added = WC()->cart->add_to_cart( $product->get_id(), 1, 0, array(), array( 'ys_search' => $draft ) );
    if ( ! $added ) { wp_send_json_error( array( 'message' => 'The report could not be added. Please try again.' ), 409 ); }
    WC()->session->__unset( 'ys_search_draft' );
    wp_send_json_success( array( 'url' => is_user_logged_in() ? wc_get_checkout_url() : wc_get_page_permalink( 'myaccount' ) ) );
}

function ys_search_in_cart() {
    if ( ! function_exists( 'WC' ) || ! WC()->cart ) { return false; }
    foreach ( WC()->cart->get_cart() as $item ) { if ( isset( $item['ys_search'] ) ) { return true; } }
    return false;
}
// Enforce account ownership before payment in both classic and block checkout.
function ys_search_require_owner( $order ) {
    foreach ( $order->get_items() as $item ) {
        if ( $item->get_meta( '_ys_search_note' ) && ! $order->get_customer_id() ) { throw new Exception( 'Create an account or sign in to keep your report in your account.' ); }
    }
}
add_action( 'woocommerce_checkout_create_order', 'ys_search_require_owner', 20 );
add_action( 'woocommerce_store_api_checkout_update_order_from_request', 'ys_search_require_owner', 20 );
add_filter( 'woocommerce_checkout_registration_required', function( $required ) { return ys_search_in_cart() || $required; } );
add_filter( 'woocommerce_checkout_registration_enabled', function( $enabled ) { return ys_search_in_cart() || $enabled; } );
// Checkout Blocks also read these options directly, outside WC_Checkout's filters.
add_filter( 'option_woocommerce_enable_guest_checkout', function( $value ) { return ys_search_in_cart() ? 'no' : $value; } );
add_filter( 'option_woocommerce_enable_signup_and_login_from_checkout', function( $value ) { return ys_search_in_cart() ? 'yes' : $value; } );
add_filter( 'option_woocommerce_enable_myaccount_registration', function() { return 'yes'; } );
add_action( 'woocommerce_checkout_create_order_line_item', function( $item, $cart_key, $values ) {
    if ( ! empty( $values['ys_search'] ) ) {
        $item->add_meta_data( '_ys_search_note', $values['ys_search']['note'], true );
        $item->add_meta_data( 'Target country', $values['ys_search']['market'], true );
        $item->add_meta_data( 'Report inputs', $values['ys_search']['note'], true );
    }
}, 10, 3 );
add_filter( 'woocommerce_get_item_data', function( $data, $item ) {
    if ( ! empty( $item['ys_search'] ) ) { $data[] = array( 'key' => 'Report inputs', 'value' => $item['ys_search']['note'] ); $data[] = array( 'key' => 'Target country', 'value' => $item['ys_search']['market'] ); }
    return $data;
}, 10, 2 );

/** These checks apply to both the account display and the download, including refunded orders. */
function ys_report_allowed( $order, $user_id ) {
    return $order && $user_id > 0 && (int) $order->get_customer_id() === (int) $user_id && $order->is_paid() && $order->get_date_paid() && $order->has_status( array( 'processing', 'completed' ) );
}
function ys_order_reports( $order ) {
    $reports = $order->get_meta( '_ys_reports' );
    if ( ! is_array( $reports ) ) { return array(); }
    return array_filter( $reports, function( $report ) {
        return is_array( $report ) && isset( $report['title'], $report['html'], $report['file'] )
            && is_string( $report['title'] ) && is_string( $report['html'] ) && is_string( $report['file'] );
    } );
}
function ys_report_directory() { return dirname( rtrim( ABSPATH, '/' ) ) . '/ys-private-reports'; }

add_action( 'woocommerce_order_details_after_order_table', function( $order ) {
    if ( ! ys_report_allowed( $order, get_current_user_id() ) ) { return; }
    $reports = ys_order_reports( $order );
    echo '<section class="ys-account-reports"><h2>Your reports</h2>';
    if ( ! $reports ) { echo '<p>Your report will appear here when it is ready. You’ll also receive it by email.</p>'; }
    foreach ( $reports as $key => $report ) {
        $url = wp_nonce_url( admin_url( 'admin-post.php?action=ys_report_download&order=' . $order->get_id() . '&report=' . rawurlencode( $key ) ), 'ys_report_' . $order->get_id() . '_' . $key );
        echo '<h3>' . esc_html( $report['title'] ) . '</h3>' . wp_kses_post( $report['html'] ) . '<p><a class="button" href="' . esc_url( $url ) . '">Download spreadsheet</a></p>';
    }
    echo '</section>';
} );
add_action( 'admin_post_ys_report_download', 'ys_report_download' );
add_action( 'admin_post_nopriv_ys_report_download', 'ys_report_download' );
function ys_report_download() {
    $id = absint( $_GET['order'] ?? 0 ); $key = sanitize_key( wp_unslash( $_GET['report'] ?? '' ) );
    $order = wc_get_order( $id );
    if ( ! ys_report_allowed( $order, get_current_user_id() ) ) { wp_die( 'This report is not available.', '', array( 'response' => 403 ) ); }
    check_admin_referer( 'ys_report_' . $id . '_' . $key );
    $reports = ys_order_reports( $order );
    $file = $reports[$key]['file'] ?? '';
    if ( ! preg_match( '/^[a-f0-9]{32}\.xlsx$/D', $file ) || ! is_file( ys_report_directory() . '/' . $file ) ) { wp_die( 'Report not found.', '', array( 'response' => 404 ) ); }
    nocache_headers(); header( 'Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' ); header( 'X-Content-Type-Options: nosniff' ); header( 'Content-Disposition: attachment; filename="yousell-report.xlsx"' );
    readfile( ys_report_directory() . '/' . $file ); exit;
}

add_shortcode( 'yousell_product_search', function() {
    $sale_gates = array();
    foreach ( array_keys( ys_search_catalog() ) as $key ) {
        $product = ys_search_product( $key );
        $sale_gates[$key] = $product && $product->is_purchasable() && ! ys_e5_gated( $product );
    }
    ob_start(); ?>
    <div class="ys-search-app" data-sale-gates="<?php echo esc_attr( wp_json_encode( $sale_gates ) ); ?>" data-endpoint="<?php echo esc_url( admin_url( 'admin-ajax.php' ) ); ?>" data-resume="<?php echo esc_attr( wp_json_encode( function_exists( 'ys_workflow_resume' ) ? ys_workflow_resume() : array() ) ); ?>">
    <form class="ys-product-search" novalidate>
      <fieldset class="ys-search-tools"><legend>What would you like to know?</legend>
      <?php foreach ( ys_search_catalog() as $key => $info ) : ?>
        <label class="ys-tool"><input type="radio" name="service" value="<?php echo esc_attr( $key ); ?>" <?php checked( $key, 'profit-passports' ); ?> data-placeholder="<?php echo esc_attr( $info[1] ); ?>"><span><?php echo esc_html( $info[0] ); ?></span></label>
      <?php endforeach; ?></fieldset>
      <div class="ys-search-pill"><span class="ys-search-glass" aria-hidden="true">⌕</span><label class="ys-sr" for="ys-product-id">Product identifier or research category</label><input id="ys-product-id" name="identifier" autocomplete="off" maxlength="80" placeholder="ASIN, EAN, UPC or GTIN"><button type="submit" aria-label="Find my report">Explore <span aria-hidden="true">↗</span></button></div>
      <div class="ys-search-options"><label><span class="ys-market-label">Target marketplace country</span><select name="market"><option value="UK">United Kingdom</option><option value="US">United States</option><option value="DE">Germany</option><option value="FR">France</option><option value="IT">Italy</option><option value="ES">Spain</option><option value="Other">Another country</option></select></label><label class="ys-buy-label"><span>Buy price per unit (GBP)</span><input name="buy" type="number" min="0.01" max="99999" step="0.01" placeholder="e.g. 6.50"></label></div>
      <details class="ys-extra-products"><summary>Checking more than one product?</summary><label for="ys-additional">The £49 profit-check package covers up to 10 products. Add up to nine more below, one per line: identifier, buy price in GBP.</label><textarea id="ys-additional" name="additional" rows="3" maxlength="1500" placeholder="B0CHX3QBCH, 6.50"></textarea></details>
      <?php if ( function_exists( 'ys_workflow_fields' ) ) { ys_workflow_fields(); } ?>
      <p class="ys-search-hint">Choose a report, add your product and explore the next step. No charge for checking your request.</p>
    </form>
    <div class="ys-search-response" role="status" aria-live="polite" hidden><span class="ys-eyebrow">Your next step</span><h3></h3><p class="ys-search-selection"></p><p class="ys-search-message"></p><div class="ys-search-response-actions"><button class="ys-btn ys-search-checkout" type="button" hidden><?php echo is_user_logged_in() ? 'Continue to secure payment ↗' : 'Create account &amp; continue to payment ↗'; ?></button><a class="ys-btn ghost ys-search-enquiry" href="mailto:admin@yousell.online" hidden>Ask about this report ↗</a></div></div>
    <noscript><p>Enable JavaScript to check a product, or <a href="mailto:admin@yousell.online">contact us about a report</a>.</p></noscript>
    </div>
    <?php return ob_get_clean();
} );

add_filter( 'woocommerce_registration_redirect', function( $url ) { return ys_search_in_cart() ? wc_get_checkout_url() : $url; } );
add_filter( 'woocommerce_login_redirect', function( $url ) { return ys_search_in_cart() ? wc_get_checkout_url() : $url; } );
