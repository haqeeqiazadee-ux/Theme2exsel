<?php
/** Plugin Name: YouSell secure report intake */
defined( 'ABSPATH' ) || exit;

function ys_workflow_keys() { return array( 'listing-gap-report', 'expansion-check', 'route-plan', 'supplier-analysis', 'account-audit', 'wholesale-block' ); }
function ys_workflow_fields() {
    $labels = array( 'supplier' => 'Supplier price list', 'supplier2' => 'Second supplier price list', 'business' => 'Sales for the reporting period',
        'fees' => 'Actual fees for the reporting period', 'inventory' => 'Stock and landed unit costs', 'health' => 'Account-health metrics (optional)', 'quotes' => 'Fulfilment quotes' );
    $services = array( 'supplier' => 'supplier-analysis wholesale-block', 'supplier2' => 'wholesale-block', 'business' => 'account-audit',
        'fees' => 'account-audit', 'inventory' => 'account-audit', 'health' => 'account-audit', 'quotes' => 'route-plan' );
    ?>
    <div class="ys-workflow-fields" hidden>
      <p class="ys-workflow-field ys-workflow-intro" data-services="supplier-analysis wholesale-block account-audit route-plan" hidden>Add the details for your report. Files are private to your account. Use CSV or XLSX, one worksheet per file, up to 500 rows and 5 MB per file. Unordered uploads expire after 24 hours; order inputs are removed after 35 days.</p>
      <?php foreach ( $labels as $key => $label ) : ?>
      <div class="ys-workflow-field" data-services="<?php echo esc_attr( $services[$key] ); ?>" hidden><label><?php echo esc_html( $label ); ?><input type="file" name="ys_<?php echo esc_attr( $key ); ?>" accept=".csv,.xlsx" disabled></label><a href="<?php echo esc_url( admin_url( 'admin-post.php?action=ys_intake_template&kind=' . ( 'supplier2' === $key ? 'supplier' : $key ) ) ); ?>">Download column template ↗</a></div>
      <?php endforeach; ?>
      <div class="ys-workflow-field" data-services="listing-gap-report" hidden><label>Competitor ASINs (optional)<textarea name="competitors" rows="3" placeholder="Leave blank for discovery, or enter three competitor ASINs" disabled></textarea></label><p>We find relevant competing listings in your selected country. You can also choose three listings your customers would compare with yours.</p></div>
      <div class="ys-workflow-field" data-services="expansion-check" hidden><label>Target countries<select name="targets" multiple size="5" disabled><option value="UK">United Kingdom</option><option value="US">United States</option><option value="DE">Germany</option><option value="FR">France</option><option value="IT">Italy</option><option value="ES">Spain</option></select></label><label>Additional products (optional)<textarea name="expansion_products" rows="3" placeholder="One identifier per line, up to 20 products in total" disabled></textarea></label><p>Choose different target countries from your current marketplace above. Prices and fees stay in each country's currency.</p></div>
      <div class="ys-workflow-field" data-services="expansion-check" hidden><label>TikTok Shop listings to compare<textarea name="tiktok_links" rows="3" placeholder="ASIN or GTIN, https://shop.tiktok.com/gb/pdp/product-name/1234567890123456789" disabled></textarea></label><p>For a UK target, add one full TikTok Shop product link for each identifier, one pair per line. US links are optional; without one, the US comparison includes search candidates. Variant prices are shown separately.</p></div>
      <div class="ys-workflow-field" data-services="expansion-check" hidden><label>UK/US fee benchmark<select name="fee_profile" disabled><option value="">Choose the comparison basis</option><option value="standard_domestic">Standard domestic fee examples</option></select></label><p>These examples assume domestic sales, standard seller performance and no eBay Shop/Store subscription. TikTok uses standard commission before incentives. Shipping, buyer taxes, international, advertising, affiliate and fulfilment charges are excluded. Actual seller and category rates may differ.</p></div>
      <div class="ys-workflow-field ys-search-options" data-services="account-audit" hidden><label>Reporting period starts<input type="date" name="period_start" disabled></label><label>Reporting period ends<input type="date" name="period_end" disabled></label><p>Use the same period across files. Fees must be actual totals, not a per-unit fee preview. Contribution is calculated before tax and overheads.</p></div>
      <p class="ys-workflow-field" data-services="route-plan" hidden>Use at least two local quotes per SKU, up to 20 SKUs. Include pick/pack, shipping, allocated storage, other per-unit costs, quote date and source, in the selected country's currency.</p>
      <div class="ys-workflow-field" data-services="supplier-analysis wholesale-block expansion-check" hidden><label>Where is your seller business established?<select name="establishment" disabled><option value="">Choose your business location</option><option value="UK">United Kingdom</option><option value="IT_ES">Italy or Spain</option><option value="OTHER">Another country</option></select></label><p>This determines the digital-services fees applicable to your account.</p></div>
    </div>
    <?php
}
function ys_intake_directory() { return dirname( rtrim( ABSPATH, '/\\' ) ) . '/ys-private-intake'; }
function ys_order_start_due( $order ) {
    // Test fixtures do not create a consumer contract. Real orders honour the checkout choice.
    if ( $order->get_meta( '_ys_launch_fixture' ) ) { return true; }
    if ( in_array( $order->get_meta( '_wc_other/yousell/early-start' ), array( true, 1, '1', 'yes' ), true ) ) { return true; }
    $created = $order->get_date_created();
    return $created && time() >= $created->getTimestamp() + 14 * DAY_IN_SECONDS;
}

function ys_order_support_open( $order ) {
    foreach ( $order->get_items() as $item ) {
        $id = $item->get_product_id(); $key = (string) get_post_meta( $id, '_ys_key', true ); $class = (string) get_post_meta( $id, '_ys_class', true );
        if ( ! $key || 'C' === $class || 'done' !== (string) $order->get_meta( '_ys_fulfil_' . $key ) ) { return true; }
        if ( 'account-audit' === $key && ! $order->get_meta( '_ys_appointment_completed' ) ) { return true; }
        if ( 'wholesale-block' === $key && ! $order->get_meta( '_ys_wholesale_edits_completed' ) ) { return true; }
        if ( 'wholesale-block' === $key ) {
            $schedule = (array) $order->get_meta( '_ys_wholesale_schedule' );
            if ( ! $order->get_meta( '_ys_wholesale_started' ) || time() < (int) $order->get_meta( '_ys_wholesale_started' ) + 30 * DAY_IN_SECONDS || count( $schedule ) !== 4 ) { return true; }
            foreach ( $schedule as $row ) { if ( 'done' !== $row['state'] ) { return true; } }
        }
    }
    return false;
}
add_filter( 'woocommerce_order_actions', function( $actions, $order ) {
    foreach ( $order->get_items() as $item ) {
        if ( 'account-audit' === get_post_meta( $item->get_product_id(), '_ys_key', true ) ) { $actions['ys_review_completed'] = 'Record included review call as completed'; break; }
    }
    return $actions;
}, 10, 2 );
add_action( 'woocommerce_order_action_ys_review_completed', function( $order ) {
    $order->update_meta_data( '_ys_appointment_completed', true );
    $order->add_order_note( 'Included review call recorded as completed by the store operator.' ); $order->save();
    if ( $order->is_paid() && ! ys_order_support_open( $order ) ) { $order->update_status( 'completed', 'Reports and included service obligations completed.' ); }
} );
add_filter( 'woocommerce_order_actions', function( $actions, $order ) {
    if ( $order ) { foreach ( $order->get_items() as $item ) {
        if ( 'wholesale-block' === get_post_meta( $item->get_product_id(), '_ys_key', true ) ) { $actions['ys_wholesale_edits_completed'] = 'Record agreed wholesale account edits as completed'; break; }
    } }
    return $actions;
}, 10, 2 );
add_action( 'woocommerce_order_action_ys_wholesale_edits_completed', function( $order ) {
    $order->update_meta_data( '_ys_wholesale_edits_completed', true );
    $order->add_order_note( 'Agreed wholesale account edits recorded as completed by the store operator.' ); $order->save();
    if ( $order->is_paid() && ! ys_order_support_open( $order ) ) { $order->update_status( 'completed', 'Reports and included service obligations completed.' ); }
} );
function ys_intake_number( $value, $negative = false ) {
    $text = trim( (string) $value );
    if ( ! preg_match( '/^-?\d+(?:\.\d+)?$/D', $text ) || ! is_finite( (float) $text ) || abs( (float) $text ) > 1000000000 || ( ! $negative && (float) $text < 0 ) ) { throw new Exception( 'Use finite numbers with a decimal point, without currency symbols or thousands separators.' ); }
    return (float) $text;
}
function ys_intake_text( $value ) {
    $text = trim( (string) $value );
    if ( strlen( $text ) > 10000 || false !== strpos( $text, "\0" ) || preg_match( '/^[=+@]/', $text ) || ( isset( $text[0] ) && '-' === $text[0] && ! preg_match( '/^-\d+(?:\.\d+)?$/D', $text ) ) ) { throw new Exception( 'Replace spreadsheet formulas with their values and remove executable cell content.' ); }
    return $text;
}
function ys_intake_xml( $text ) {
    if ( stripos( $text, '<!DOCTYPE' ) !== false || stripos( $text, '<!ENTITY' ) !== false ) { throw new Exception( 'XML entity declarations are not accepted.' ); }
    $old = libxml_use_internal_errors( true );
    try { $xml = simplexml_load_string( $text, 'SimpleXMLElement', LIBXML_NONET ); }
    finally { libxml_clear_errors(); libxml_use_internal_errors( $old ); }
    if ( false === $xml ) { throw new Exception( 'The workbook XML is invalid.' ); }
    $xml->registerXPathNamespace( 's', 'http://schemas.openxmlformats.org/spreadsheetml/2006/main' );
    return $xml;
}
function ys_intake_table( $file ) {
    if ( ! isset( $file['error'], $file['size'], $file['tmp_name'], $file['name'] ) || UPLOAD_ERR_OK !== $file['error'] || $file['size'] <= 0 || $file['size'] > 5 * 1024 * 1024 || ! is_uploaded_file( $file['tmp_name'] ) ) { throw new Exception( 'Choose a nonempty CSV or XLSX file no larger than 5 MB.' ); }
    $ext = strtolower( pathinfo( $file['name'], PATHINFO_EXTENSION ) );
    $rows = array();
    if ( 'csv' === $ext ) {
        $raw = file_get_contents( $file['tmp_name'] );
        if ( ! preg_match( '//u', $raw ) ) { throw new Exception( 'Save CSV files using UTF-8 encoding.' ); }
        $handle = fopen( $file['tmp_name'], 'rb' );
        try {
            while ( false !== ( $row = fgetcsv( $handle, 0, ',', '"', '' ) ) ) {
                if ( count( $row ) > 40 || count( $rows ) > 500 ) { throw new Exception( 'Use at most 500 data rows and 40 columns per file.' ); }
                $rows[] = $row;
            }
        } finally { fclose( $handle ); }
        if ( isset( $rows[0][0] ) ) { $rows[0][0] = preg_replace( '/^\xEF\xBB\xBF/', '', $rows[0][0] ); }
    } elseif ( 'xlsx' === $ext && class_exists( 'ZipArchive' ) && function_exists( 'simplexml_load_string' ) ) {
        $zip = new ZipArchive();
        if ( true !== $zip->open( $file['tmp_name'] ) ) { throw new Exception( 'The XLSX file is invalid.' ); }
        try {
            $names = array(); $total = 0;
            if ( $zip->numFiles > 2000 ) { throw new Exception( 'The workbook contains too many entries.' ); }
            for ( $i = 0; $i < $zip->numFiles; $i++ ) {
                $stat = $zip->statIndex( $i ); $name = $stat['name']; $total += $stat['size'];
                if ( isset( $names[$name] ) || $total > 25 * 1024 * 1024 || ! empty( $stat['encryption_method'] ) || preg_match( '~(?:^/|(?:^|/)\.\.(?:/|$)|vbaproject|^xl/externalLinks/)~i', $name ) ) { throw new Exception( 'Encrypted, macro-enabled, externally linked or oversized workbooks are not accepted.' ); }
                $names[$name] = true;
                if ( str_ends_with( $name, '.rels' ) && preg_match( '/TargetMode\s*=\s*[\x22\x27]External/i', $zip->getFromIndex( $i ) ) ) { throw new Exception( 'Remove external workbook links before uploading.' ); }
            }
            $book = ys_intake_xml( $zip->getFromName( 'xl/workbook.xml' ) ?: '' );
            if ( count( $book->xpath( '//s:sheets/s:sheet' ) ) !== 1 ) { throw new Exception( 'Use one worksheet per file.' ); }
            $shared = array();
            $strings = $zip->getFromName( 'xl/sharedStrings.xml' );
            if ( false !== $strings ) {
                foreach ( ys_intake_xml( $strings )->xpath( '//s:si' ) as $si ) {
                    $si->registerXPathNamespace( 's', 'http://schemas.openxmlformats.org/spreadsheetml/2006/main' );
                    $shared[] = implode( '', array_map( 'strval', $si->xpath( './/s:t' ) ) );
                }
            }
            $sheet = ys_intake_xml( $zip->getFromName( 'xl/worksheets/sheet1.xml' ) ?: '' );
            foreach ( $sheet->xpath( '//s:sheetData/s:row' ) as $source ) {
                if ( count( $rows ) > 500 ) { throw new Exception( 'Use at most 500 data rows per file.' ); }
                $source->registerXPathNamespace( 's', 'http://schemas.openxmlformats.org/spreadsheetml/2006/main' ); $row = array();
                foreach ( $source->xpath( 's:c' ) as $cell ) {
                    $cell->registerXPathNamespace( 's', 'http://schemas.openxmlformats.org/spreadsheetml/2006/main' );
                    if ( $cell->xpath( 's:f' ) ) { throw new Exception( 'Replace spreadsheet formulas with their values before uploading.' ); }
                    preg_match( '/^([A-Z]+)/', (string) $cell['r'], $match ); $col = 0;
                    foreach ( str_split( $match[1] ?? '' ) as $letter ) { $col = $col * 26 + ord( $letter ) - 64; }
                    if ( $col < 1 || $col > 40 ) { throw new Exception( 'Use at most 40 columns per file.' ); }
                    while ( count( $row ) < $col ) { $row[] = ''; }
                    $value = implode( '', array_map( 'strval', $cell->xpath( 's:v' ) ) );
                    if ( 's' === (string) $cell['t'] ) { $value = $shared[(int) $value] ?? ''; }
                    elseif ( 'inlineStr' === (string) $cell['t'] ) { $value = implode( '', array_map( 'strval', $cell->xpath( './/s:t' ) ) ); }
                    $row[$col - 1] = $value;
                }
                $rows[] = $row;
            }
        } finally { $zip->close(); }
    } else { throw new Exception( 'Only CSV and XLSX files are supported. Use CSV if your workbook cannot be read.' ); }
    if ( count( $rows ) < 2 ) { throw new Exception( 'Include column names and at least one data row.' ); }
    $headers = array_map( function( $v ) { return str_replace( ' ', '_', strtolower( ys_intake_text( $v ) ) ); }, array_shift( $rows ) );
    if ( in_array( '', $headers, true ) || count( $headers ) !== count( array_unique( $headers ) ) ) { throw new Exception( 'Column names must be nonempty and unique.' ); }
    $out = array();
    foreach ( $rows as $row ) {
        if ( ! array_filter( $row, function( $v ) { return '' !== trim( (string) $v ); } ) ) { continue; }
        if ( count( $row ) > count( $headers ) ) { throw new Exception( 'Data rows have more columns than the header.' ); }
        $row = array_pad( $row, count( $headers ), '' );
        $out[] = array_combine( $headers, array_map( 'ys_intake_text', $row ) );
    }
    if ( ! $out || count( $out ) > 500 ) { throw new Exception( 'Use between 1 and 500 data rows.' ); }
    return $out;
}

function ys_workflow_required( $row, $fields ) {
    foreach ( $fields as $field ) { if ( ! isset( $row[$field] ) || '' === $row[$field] ) { throw new Exception( 'Missing required column or value: ' . $field ); } }
}
function ys_tiktok_product_link( $value ) {
    $parts = wp_parse_url( trim( $value ) );
    if ( ! is_array( $parts ) || ( $parts['scheme'] ?? '' ) !== 'https' || strtolower( $parts['host'] ?? '' ) !== 'shop.tiktok.com' || isset( $parts['user'] ) || isset( $parts['pass'] ) || isset( $parts['port'] ) || ! preg_match( '~^/(gb|us)/pdp/(?:[^/?\#]+/)?([0-9]{19})/?$~D', $parts['path'] ?? '', $match ) ) {
        throw new Exception( 'Use the full shop.tiktok.com/gb/pdp/ or /us/pdp/ product link, rather than a short share link.' );
    }
    return array( 'country' => 'gb' === $match[1] ? 'UK' : 'US', 'url' => 'https://shop.tiktok.com/' . $match[1] . '/pdp/' . $match[2] );
}
function ys_tiktok_link_rows( $text ) {
    if ( strlen( $text ) > 20000 ) { throw new Exception( 'Keep TikTok product links to at most 40 lines.' ); }
    $rows = array();
    foreach ( preg_split( '/\r?\n/', trim( $text ), -1, PREG_SPLIT_NO_EMPTY ) as $line ) {
        $pair = explode( ',', $line, 2 );
        if ( count( $pair ) !== 2 || ! ys_search_identifier( trim( $pair[0] ) ) ) { throw new Exception( 'Use one ASIN or GTIN, followed by a comma and its TikTok product link, per line.' ); }
        $rows[] = array_merge( array( 'identifier' => strtoupper( trim( $pair[0] ) ) ), ys_tiktok_product_link( $pair[1] ) );
        if ( count( $rows ) > 40 ) { throw new Exception( 'Use at most 40 TikTok product links.' ); }
    }
    return $rows;
}
function ys_workflow_order_summary( $key, $data ) {
    $market = $data['market']; $files = $data['files'];
    if ( 'listing-gap-report' === $key ) { return 'Listing: ' . $data['identifier'] . ' | Amazon ' . $market . ' | ' . ( $data['competitors'] ? 'Competitors: ' . implode( ', ', $data['competitors'] ) : 'Three relevant competitors to compare' ); }
    if ( 'expansion-check' === $key ) { return 'Products: ' . implode( ', ', $data['identifiers'] ) . ' | Current market: ' . $market . ' | Target markets: ' . implode( ', ', $data['targets'] ) . ' | TikTok comparison links: ' . count( $data['tiktok_links'] ); }
    if ( 'supplier-analysis' === $key ) { return 'Supplier list: ' . count( $files['supplier'] ) . ' rows | Amazon ' . $market; }
    if ( 'wholesale-block' === $key ) { return 'Two supplier lists: ' . count( $files['supplier'] ) . ' and ' . count( $files['supplier2'] ) . ' rows | Amazon ' . $market . ' | 30-day support'; }
    if ( 'account-audit' === $key ) { return 'Reporting period: ' . $data['period_start'] . ' to ' . $data['period_end'] . ' | ' . count( $files['business'] ) . ' sales rows | ' . $market; }
    return count( $files['quotes'] ) . ' fulfilment quotes | Target country: ' . $market;
}
function ys_workflow_validate( $key, $data ) {
    $currencies = array( 'UK' => 'GBP', 'US' => 'USD', 'DE' => 'EUR', 'FR' => 'EUR', 'IT' => 'EUR', 'ES' => 'EUR' );
    if ( ! isset( $currencies[$data['market']] ) ) { throw new Exception( 'Choose one of the six supported marketplace countries.' ); }
    $currency = $currencies[$data['market']];
    if ( in_array( $key, array( 'supplier-analysis', 'wholesale-block', 'expansion-check' ), true ) && ! in_array( $data['establishment'] ?? '', array( 'UK', 'IT_ES', 'OTHER' ), true ) ) { throw new Exception( 'Choose where your seller business is established.' ); }
    foreach ( $data['files'] ?? array() as $name => $rows ) {
        $seen = array();
        foreach ( $rows as $row ) {
            if ( isset( $row['currency'] ) && strtoupper( $row['currency'] ) !== $currency ) { throw new Exception( 'Use ' . $currency . ' consistently for the selected marketplace.' ); }
            if ( in_array( $name, array( 'supplier', 'supplier2' ), true ) ) {
                ys_workflow_required( $row, array( 'identifier', 'cost', 'currency' ) );
                if ( ! ys_search_identifier( $row['identifier'] ) || ys_intake_number( $row['cost'] ) <= 0 ) { throw new Exception( 'Each supplier row needs a valid ASIN/barcode and a positive unit cost.' ); }
            } elseif ( in_array( $name, array( 'business', 'fees', 'inventory' ), true ) ) {
                $fields = array( 'business' => array( 'sku', 'units', 'revenue' ), 'fees' => array( 'sku', 'fees' ), 'inventory' => array( 'sku', 'unit_cost', 'quantity' ) );
                ys_workflow_required( $row, $fields[$name] );
                if ( isset( $seen[$row['sku']] ) ) { throw new Exception( 'Aggregate duplicate SKUs for the same reporting period before uploading.' ); }
                $seen[$row['sku']] = true;
                foreach ( array_slice( $fields[$name], 1 ) as $field ) { ys_intake_number( $row[$field], in_array( $field, array( 'fees', 'revenue' ), true ) ); }
            } elseif ( 'quotes' === $name ) {
                ys_workflow_required( $row, array( 'sku', 'route', 'currency', 'pick_pack', 'shipping', 'storage', 'other', 'source', 'quoted_on' ) );
                if ( ! in_array( strtoupper( $row['route'] ), array( 'FBA', 'FBM', '3PL', 'FBT' ), true ) ) { throw new Exception( 'Route must be FBA, FBM, 3PL or FBT.' ); }
                $date = DateTimeImmutable::createFromFormat( '!Y-m-d', $row['quoted_on'], new DateTimeZone( 'UTC' ) );
                $days = $date ? ( time() - $date->getTimestamp() ) / DAY_IN_SECONDS : -1;
                if ( ! $date || $date->format( 'Y-m-d' ) !== $row['quoted_on'] || $days < 0 || $days >= 91 ) { throw new Exception( 'Use quotes dated within the last 90 days, with dates formatted YYYY-MM-DD.' ); }
                foreach ( array( 'pick_pack', 'shipping', 'storage', 'other' ) as $field ) { ys_intake_number( $row[$field] ); }
            } elseif ( 'health' === $name ) { ys_workflow_required( $row, array( 'metric', 'value' ) ); }
        }
    }
    if ( 'route-plan' === $key ) {
        $groups = array();
        foreach ( $data['files']['quotes'] as $row ) {
            $route = strtoupper( $row['route'] );
            if ( isset( $groups[$row['sku']][$route] ) ) { throw new Exception( 'Use one quote per SKU and route.' ); }
            $groups[$row['sku']][$route] = true;
        }
        if ( count( $groups ) > 20 ) { throw new Exception( 'This report covers up to 20 SKUs.' ); }
        foreach ( $groups as $routes ) { if ( count( $routes ) < 2 ) { throw new Exception( 'Provide at least two quoted routes for each SKU.' ); } }
    }
    if ( 'account-audit' === $key ) {
        foreach ( array( 'period_start', 'period_end' ) as $field ) {
            $date = DateTimeImmutable::createFromFormat( '!Y-m-d', $data[$field], new DateTimeZone( 'UTC' ) );
            if ( ! $date || $date->format( 'Y-m-d' ) !== $data[$field] || $date->getTimestamp() > time() ) { throw new Exception( 'Enter a valid reporting period ending no later than today.' ); }
        }
        if ( $data['period_start'] > $data['period_end'] ) { throw new Exception( 'The reporting start date must precede its end date.' ); }
    }
    if ( 'listing-gap-report' === $key ) {
        if ( ! ys_search_identifier( $data['identifier'] ) || ctype_digit( $data['identifier'] ) ) { throw new Exception( 'Enter the ASIN of your listing.' ); }
        if ( $data['competitors'] && ( count( $data['competitors'] ) !== 3 || count( array_unique( $data['competitors'] ) ) !== 3 || in_array( $data['identifier'], $data['competitors'], true ) ) ) { throw new Exception( 'Enter three different competitor ASINs, excluding your own listing, or leave them blank for discovery.' ); }
        foreach ( $data['competitors'] as $id ) { if ( ! ys_search_identifier( $id ) || ctype_digit( $id ) ) { throw new Exception( 'Competitors must be valid ASINs.' ); } }
    }
    if ( 'expansion-check' === $key ) {
        if ( array_intersect( array( 'UK', 'US' ), $data['targets'] ?? array() ) && ( $data['fee_profile'] ?? '' ) !== 'standard_domestic' ) { throw new Exception( 'Choose the UK/US fee benchmark before continuing. The report shows its assumptions alongside the calculations.' ); }
        if ( ! $data['targets'] || count( $data['targets'] ) > 5 || count( $data['targets'] ) !== count( array_unique( $data['targets'] ) ) ) { throw new Exception( 'Choose one to five different target countries.' ); }
        foreach ( $data['targets'] as $target ) { if ( ! isset( $currencies[$target] ) || $target === $data['market'] ) { throw new Exception( 'Target countries must differ from your current marketplace.' ); } }
        if ( ! $data['identifiers'] || count( $data['identifiers'] ) > 20 || count( $data['identifiers'] ) !== count( array_unique( $data['identifiers'] ) ) ) { throw new Exception( 'Enter up to 20 different product identifiers.' ); }
        foreach ( $data['identifiers'] as $id ) { if ( ! ys_search_identifier( $id ) ) { throw new Exception( 'Check each product identifier and barcode check digit.' ); } }
        $mapped = array();
        foreach ( $data['tiktok_links'] ?? array() as $link ) {
            $checked = ys_tiktok_product_link( $link['url'] ?? '' ); $map_key = ( $link['identifier'] ?? '' ) . ':' . $checked['country'];
            if ( ! in_array( $link['identifier'] ?? '', $data['identifiers'], true ) || ! in_array( $checked['country'], $data['targets'], true ) || isset( $mapped[$map_key] ) ) { throw new Exception( 'Use one TikTok product link per identifier and target country, matching your product list.' ); }
            $mapped[$map_key] = true;
        }
        if ( in_array( 'UK', $data['targets'], true ) ) { foreach ( $data['identifiers'] as $id ) { if ( empty( $mapped[$id . ':UK'] ) ) { throw new Exception( 'Add a UK TikTok Shop product link for every identifier before continuing to payment.' ); } } }
    }
}

/** Called after the existing request nonce/rate/product checks, before any payment. */
function ys_workflow_prepare( $key, $market, $product, $catalog ) {
    if ( ! is_user_logged_in() ) {
        ys_search_session();
        WC()->session->set( 'ys_workflow_resume', array( 'service' => $key, 'market' => $market, 'identifier' => substr( sanitize_text_field( wp_unslash( $_POST['identifier'] ?? '' ) ), 0, 160 ) ) );
        wp_send_json_success( array( 'open' => false, 'title' => $catalog[$key][0], 'identifier' => '', 'scope' => 'Secure report intake', 'price' => '',
            'message' => 'Sign in or create your free account, then return here to securely add the details for your report. You will see the full price before payment.',
            'enquiry' => wc_get_page_permalink( 'myaccount' ), 'signup_required' => true ) );
    }
    $needed = array( 'supplier-analysis' => array( 'supplier' ), 'wholesale-block' => array( 'supplier', 'supplier2' ),
                    'account-audit' => array( 'business', 'fees', 'inventory' ), 'route-plan' => array( 'quotes' ) );
    try {
        $quota_key = 'ys_intake_count_' . get_current_user_id();
        if ( (int) get_transient( $quota_key ) >= 15 ) { throw new Exception( 'You have reached the daily secure-upload allowance. Please contact us for a larger batch.' ); }
        set_transient( $quota_key, (int) get_transient( $quota_key ) + 1, DAY_IN_SECONDS );
        $data = array( 'market' => $market, 'identifier' => strtoupper( sanitize_text_field( wp_unslash( $_POST['identifier'] ?? '' ) ) ), 'files' => array(),
            'establishment' => sanitize_text_field( wp_unslash( $_POST['establishment'] ?? '' ) ),
            'fee_profile' => sanitize_key( wp_unslash( $_POST['fee_profile'] ?? '' ) ),
            'competitors' => preg_split( '/[\s,;]+/', strtoupper( trim( sanitize_textarea_field( wp_unslash( $_POST['competitors'] ?? '' ) ) ) ), -1, PREG_SPLIT_NO_EMPTY ),
            'targets' => array_values( array_filter( array_map( 'sanitize_key', explode( ',', strtolower( sanitize_text_field( wp_unslash( $_POST['targets'] ?? '' ) ) ) ) ) ) ),
            'period_start' => sanitize_text_field( wp_unslash( $_POST['period_start'] ?? '' ) ), 'period_end' => sanitize_text_field( wp_unslash( $_POST['period_end'] ?? '' ) ) );
        $data['targets'] = array_map( 'strtoupper', $data['targets'] );
        $extra = sanitize_textarea_field( wp_unslash( $_POST['expansion_products'] ?? '' ) );
        if ( strlen( $extra ) > 2000 ) { throw new Exception( 'Keep the product list to at most 20 identifiers.' ); }
        $data['identifiers'] = array_merge( array( $data['identifier'] ), preg_split( '/[\s,;]+/', strtoupper( trim( $extra ) ), -1, PREG_SPLIT_NO_EMPTY ) );
        $data['tiktok_links'] = 'expansion-check' === $key ? ys_tiktok_link_rows( sanitize_textarea_field( wp_unslash( $_POST['tiktok_links'] ?? '' ) ) ) : array();
        foreach ( $needed[$key] ?? array() as $name ) { $data['files'][$name] = ys_intake_table( $_FILES['ys_' . $name] ?? array() ); }
        if ( 'account-audit' === $key && ! empty( $_FILES['ys_health']['name'] ) ) { $data['files']['health'] = ys_intake_table( $_FILES['ys_health'] ); }
        ys_workflow_validate( $key, $data );
        $json = wp_json_encode( array( 'owner' => get_current_user_id(), 'created' => time(), 'expires' => time() + DAY_IN_SECONDS, 'service' => $key, 'data' => $data ) );
        if ( strlen( $json ) > 10 * 1024 * 1024 ) { throw new Exception( 'The combined input files are too large.' ); }
        $dir = ys_intake_directory();
        if ( ! is_dir( $dir ) && ! mkdir( $dir, 0700, true ) ) { throw new Exception( 'Secure file storage is unavailable. Please try again later.' ); }
        $ref = bin2hex( random_bytes( 16 ) ); $path = $dir . '/' . $ref . '.json';
        if ( file_put_contents( $path, $json, LOCK_EX ) !== strlen( $json ) || ! chmod( $path, 0600 ) ) { @unlink( $path ); throw new Exception( 'Secure file storage is unavailable.' ); }
        ys_search_session();
        $open = $product->is_purchasable() && ! ys_e5_gated( $product ) && WC()->payment_gateways()->get_available_payment_gateways();
        if ( ! $open ) { unlink( $path ); throw new Exception( 'This report is not open for payment yet. Your files have not been retained.' ); }
        WC()->session->set( 'ys_search_draft', array( 'key' => $key, 'market' => $market, 'note' => ys_workflow_order_summary( $key, $data ),
            'intake_ref' => $ref, 'intake_owner' => get_current_user_id(), 'at' => time() ) );
        wp_send_json_success( array( 'open' => true, 'title' => $catalog[$key][0], 'identifier' => $data['identifier'] ?: 'Your uploaded files',
            'scope' => $catalog[$key][2], 'price' => html_entity_decode( wp_strip_all_tags( wc_price( (float) $product->get_regular_price() ) ), ENT_QUOTES, 'UTF-8' ),
            'message' => 'Your report details are ready. Review the price and continue to secure payment. Your report will be delivered to your account and email.', 'enquiry' => '' ) );
    } catch ( Exception $e ) { wp_send_json_error( array( 'message' => $e->getMessage() ), 400 ); }
}

function ys_intake_load( $ref, $owner, $key ) {
    if ( ! preg_match( '/^[a-f0-9]{32}$/D', $ref ) || $owner <= 0 ) { throw new Exception( 'Invalid secure intake reference.' ); }
    $path = ys_intake_directory() . '/' . $ref . '.json';
    $entry = is_file( $path ) ? json_decode( file_get_contents( $path ), true ) : null;
    if ( ! is_array( $entry ) || (int) $entry['owner'] !== (int) $owner || $entry['service'] !== $key || (int) $entry['expires'] < time() ) { throw new Exception( 'Secure report inputs are unavailable or expired. Please upload them again.' ); }
    return $entry;
}
function ys_workflow_resume() {
    if ( ! is_user_logged_in() || ! function_exists( 'WC' ) || ! WC()->session ) { return array(); }
    $resume = WC()->session->get( 'ys_workflow_resume' );
    if ( ! is_array( $resume ) || ! in_array( $resume['service'] ?? '', ys_workflow_keys(), true ) ) { return array(); }
    WC()->session->__unset( 'ys_workflow_resume' );
    return $resume;
}
foreach ( array( 'woocommerce_registration_redirect', 'woocommerce_login_redirect' ) as $filter ) {
    add_filter( $filter, function( $url ) { return WC()->session && WC()->session->get( 'ys_workflow_resume' ) ? home_url( '/#product-search' ) : $url; }, 20 );
}
add_action( 'woocommerce_checkout_create_order_line_item', function( $item, $cart_key, $values, $order ) {
    $draft = $values['ys_search'] ?? array();
    if ( empty( $draft['intake_ref'] ) ) { return; }
    if ( (int) $draft['intake_owner'] !== get_current_user_id() ) { throw new Exception( 'Sign in to the account that uploaded these files.' ); }
    $entry = ys_intake_load( $draft['intake_ref'], get_current_user_id(), $draft['key'] );
    $entry['expires'] = time() + 35 * DAY_IN_SECONDS;
    $path = ys_intake_directory() . '/' . $draft['intake_ref'] . '.json';
    if ( false === file_put_contents( $path, wp_json_encode( $entry ), LOCK_EX ) ) { throw new Exception( 'Could not retain secure report inputs.' ); }
    $item->add_meta_data( '_ys_intake_ref', $draft['intake_ref'], true );
    $item->add_meta_data( '_ys_intake_owner', get_current_user_id(), true );
}, 9, 4 );

add_action( 'init', function() { if ( ! wp_next_scheduled( 'ys_intake_cleanup' ) ) { wp_schedule_event( time() + HOUR_IN_SECONDS, 'hourly', 'ys_intake_cleanup' ); } } );
add_action( 'ys_intake_cleanup', function() {
    foreach ( glob( ys_intake_directory() . '/*.json' ) ?: array() as $path ) {
        $entry = json_decode( file_get_contents( $path ), true );
        if ( is_array( $entry ) && isset( $entry['expires'] ) && (int) $entry['expires'] < time() ) { unlink( $path ); }
    }
} );

add_action( 'admin_post_ys_intake_template', 'ys_intake_template' );
add_action( 'admin_post_nopriv_ys_intake_template', 'ys_intake_template' );
function ys_intake_template() {
    $templates = array( 'supplier' => 'identifier,cost,currency,sku', 'business' => 'sku,units,revenue,currency', 'fees' => 'sku,fees,currency',
        'inventory' => 'sku,unit_cost,quantity,currency', 'health' => 'metric,value', 'quotes' => 'sku,route,currency,pick_pack,shipping,storage,other,source,quoted_on' );
    $key = sanitize_key( $_GET['kind'] ?? '' );
    if ( ! isset( $templates[$key] ) ) { status_header( 404 ); exit; }
    nocache_headers(); header( 'Content-Type: text/csv; charset=UTF-8' ); header( 'Content-Disposition: attachment; filename="yousell-' . $key . '-template.csv"' );
    echo $templates[$key] . "\r\n"; exit;
}
