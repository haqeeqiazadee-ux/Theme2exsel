<?php
/**
 * WP-CLI only (wp eval-file). Creates the Dutch (nl) page set for envision-connect.com, links each page as the Polylang translation of its English
 * original, activates the nl language, and writes a receipt that is also the per-page rollback list.
 *   wp --skip-themes eval-file load_nl_pages.php plan|apply|rollback <content_dir> <receipt_path>
 * apply is idempotent: a page already created by this tool (meta _nl_load_20261209) is skipped; nothing existing is edited except the language
 * 'active' flag. Provenance is recorded as post meta and in the receipt only; it is never shown to visitors.
 */
if (!defined('WP_CLI') || !WP_CLI) { exit(2); }
list($mode, $dir, $receipt_path) = array($args[0] ?? '', rtrim($args[1] ?? '', '/'), $args[2] ?? '');
const PROVENANCE_META = '_nl_load_20261209';
const STATE_OPTION = '_nl_load_20261209_state';
const PROVENANCE_TEXT = 'Accepted for publication by the founder, 9 Dec 2026; machine draft, no external review.';
$map = array(   // english slug => english page id (checked below against slug and language)
    'privacy-policy' => 17024, 'returns-policy' => 17026, 'terms-and-conditions-of-sale' => 47791, 'about-us' => 17030, 'request-quote' => 69636,
    'thank-you' => 83037, 'contact-us' => 60733, 'faqs' => 60856, 'my-account' => 3854, 'cart' => 3134, 'checkout' => 3135, 'track-your-order' => 2181,
);
if (!function_exists('pll_set_post_language') || !function_exists('pll_save_post_translations')) { WP_CLI::error('Polylang is not loaded'); }
$lang = PLL()->model->get_language('nl');
if (!$lang) { WP_CLI::error('nl language missing'); }
/** Atomic receipt write plus a copy of the recovery state in the database, so an interrupted run or a lost receipt file never loses the rollback list or the original language flag. */
function nl_save_receipt($path, $receipt) {
    $tmp = $path . '.tmp';
    if (file_put_contents($tmp, wp_json_encode($receipt, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE)) === false || !rename($tmp, $path)) { WP_CLI::error('cannot write receipt ' . $path); }
    update_option(STATE_OPTION, array('language' => $receipt['language'] ?? null, 'created' => $receipt['created'] ?? array(), 'seo_prev' => $receipt['seo_prev'] ?? array(), 'polish' => $receipt['polish'] ?? array(), 'redirect_lang_prev' => $receipt['redirect_lang_prev'] ?? null, 'redirect_lang_undone' => $receipt['redirect_lang_undone'] ?? null), false);
}
$receipt = is_file($receipt_path) ? json_decode(file_get_contents($receipt_path), true) : null;
$db_state = get_option(STATE_OPTION, null);
if (!is_array($receipt)) { $receipt = is_array($db_state) ? $db_state : array('created' => array(), 'language' => null); }
$receipt['created'] = $receipt['created'] ?? array();

if ($mode === 'rollback') {
    foreach (array_reverse($receipt['created']) as $row) {
        if (get_post_meta($row['id'], PROVENANCE_META, true)) { wp_delete_post($row['id'], true); }
    }
    foreach (get_posts(array('post_type' => 'page', 'post_status' => 'any', 'numberposts' => -1, 'meta_key' => PROVENANCE_META, 'fields' => 'ids')) as $stray) { wp_delete_post($stray, true); }   // also pages the receipt lost
    $orig = $receipt['language']['was_active'] ?? ($db_state['language']['was_active'] ?? null);
    if ($orig === false) { nl_set_active(false); }
    elseif ($orig === null) { WP_CLI::warning('original language state unknown: nl active flag left as it is'); }
    $seo_prev = $receipt['seo_prev'] ?? ($db_state['seo_prev'] ?? array());
    nl_seo_strings(false, '', '', $seo_prev);
    $receipt['seo_prev'] = array();
    $n = count($receipt['created']);
    $receipt['history'] = $receipt['history'] ?? array();
    $receipt['history'][] = array('created' => $receipt['created'], 'language' => $receipt['language'] ?? null, 'rolled_back' => gmdate('c'));
    $receipt['created'] = array();      // the next apply starts a clean run and records the language flag as it is then
    $receipt['language'] = null;
    $receipt['rolled_back'] = gmdate('c');
    nl_save_receipt($receipt_path, $receipt);
    WP_CLI::success('rolled back ' . $n . ' pages');
    return;
}

/** Polylang string translations for the SEO plugin's homepage title and description (nl only).
 *  set: snapshots any existing translation once (into $prev) and writes ours. restore: puts the snapshot back (deletes the entry if there was none). */
function nl_seo_strings($set, $title, $desc, &$prev, $persist = null) {
    if (!class_exists('PLL_MO')) { return array(); }
    $titles = get_option('wpseo_titles');
    $pairs = array('title-home-wpseo' => $title, 'metadesc-home-wpseo' => $desc);
    $l = PLL()->model->get_language('nl');
    $mo = new PLL_MO();
    $mo->import_from_db($l);
    $done = array();
    if ($set) {
        foreach ($pairs as $key => $translation) {
            $source = is_array($titles) ? ($titles[$key] ?? '') : '';
            if ($source === '') { continue; }
            if (!isset($prev[$key])) { $t = $mo->translate($source); $prev[$key] = array('source' => $source, 'prev' => ($t !== $source ? $t : null)); }
            $mo->add_entry($mo->make_entry($source, $translation));
            $done[] = $key;
        }
        if ($persist) { $persist(); }   // the snapshot is durable BEFORE the first write to the database
    } else {
        foreach ($prev as $key => $row) {
            if ($row['prev'] === null) { $mo->delete_entry($row['source']); } else { $mo->add_entry($mo->make_entry($row['source'], $row['prev'])); }
            $done[] = $key;
        }
        $prev = array();
    }
    $mo->export_to_db($l);
    return $done;
}

/** Polylang option "redirect_lang": set through Polylang's own options object so its language cache is rebuilt with the NEW value (a plain update_option left a stale home_url). */
function nl_set_redirect_lang($v) {
    $o = PLL()->options;
    $o['redirect_lang'] = (int) $v;
    if (is_object($o) && method_exists($o, 'save')) { $o->save(); }
    else { $po = get_option('polylang'); $po['redirect_lang'] = (int) $v; update_option('polylang', $po); }
    PLL()->model->clean_languages_cache();
}

function nl_set_active($on) {
    $l = PLL()->model->get_language('nl');
    PLL()->model->update_language(array('lang_id' => $l->term_id, 'name' => $l->name, 'slug' => $l->slug, 'locale' => $l->locale, 'rtl' => (int) $l->is_rtl,
        'term_group' => $l->term_group, 'flag' => $l->flag_code, 'active' => $on ? 1 : 0));
}

$plan = array();
foreach ($map as $slug => $en_id) {
    $en = get_post($en_id);
    if (!$en || $en->post_name !== $slug || $en->post_type !== 'page') { WP_CLI::error("English source mismatch for $slug"); }
    if (pll_get_post_language($en_id) !== 'en') { WP_CLI::error("English source is not in the en language: $slug"); }
    $f = "$dir/nl/$slug.json";
    if (!is_file($f)) { WP_CLI::error("missing Dutch draft $slug"); }
    $d = json_decode(file_get_contents($f), true);
    if (!is_array($d) || empty($d['title_nl']) || empty($d['slug_nl']) || !isset($d['content_nl']) || !is_string($d['content_nl'])
        || ($d['content_nl'] === '' && $en->post_content !== '')) { WP_CLI::error("incomplete Dutch draft $slug"); }
    $existing = pll_get_post($en_id, 'nl');
    $plan[] = array('slug' => $slug, 'en_id' => $en_id, 'slug_nl' => $d['slug_nl'], 'title_nl' => $d['title_nl'], 'already_translated' => (bool) $existing);
}
$landing = is_file("$dir/nl/landing.json") ? json_decode(file_get_contents("$dir/nl/landing.json"), true) : null;
if (!is_array($landing) || empty($landing['title_nl']) || !isset($landing['content_nl']) || !is_string($landing['content_nl']) || trim($landing['content_nl']) === '') { WP_CLI::error('incomplete Dutch landing draft'); }
$front_en = (int) get_option('page_on_front');
$plan[] = array('slug' => '(landing)', 'en_id' => $front_en, 'slug_nl' => 'home-nl', 'title_nl' => $landing['title_nl'], 'already_translated' => (bool) pll_get_post($front_en, 'nl'));
if ($mode === 'plan') { echo wp_json_encode($plan, JSON_UNESCAPED_UNICODE), "\n"; return; }
if ($mode === 'polish' || $mode === 'polish-rollback') {
    // polish: re-apply the CURRENT Dutch draft text to pages this tool created earlier (only the slugs listed in args[3], comma separated). The old title and
    // content go into the receipt first, so polish-rollback can put them back. Never touches a page that lacks the tool's provenance marker.
    $only = array_filter(array_map('trim', explode(',', $args[3] ?? '')));
    if (!$only) { WP_CLI::error('polish needs a comma list of slugs as the 4th argument, e.g. about-us,returns-policy,(landing)'); }
    $receipt['polish'] = $receipt['polish'] ?? array();
    if ($mode === 'polish-rollback') {
        if (isset($receipt['redirect_lang_prev']) && empty($receipt['redirect_lang_undone'])) {
            nl_set_redirect_lang((int) $receipt['redirect_lang_prev']);
            $receipt['redirect_lang_undone'] = gmdate('c');
        }
        for ($k = count($receipt['polish']) - 1; $k >= 0; $k--) {
            $h = $receipt['polish'][$k];
            if (!empty($h['undone'])) { continue; }
            if (!get_post_meta($h['id'], PROVENANCE_META, true)) { WP_CLI::error('page ' . $h['id'] . ' lost its provenance marker: not restoring it'); }
            $r = wp_update_post(array('ID' => $h['id'], 'post_title' => $h['old_title'], 'post_content' => wp_slash($h['old_content'])), true);
            if (is_wp_error($r) || !$r) { WP_CLI::error('restore failed for page ' . $h['id'] . ': ' . (is_wp_error($r) ? $r->get_error_message() : 'wp_update_post returned 0')); }   // not marked undone, so a re-run retries it
            $receipt['polish'][$k]['undone'] = gmdate('c');
            nl_save_receipt($receipt_path, $receipt);   // acknowledged only after the restore succeeded
        }
        nl_save_receipt($receipt_path, $receipt);
        WP_CLI::success('polish rolled back');
        return;
    }
    $done = 0;
    if (in_array('@redirect_lang', $only, true)) {
        // Polylang setting "the front page url contains the language code instead of the page name": makes the Dutch front page answer at /nl/ (not 301 to /nl/home-nl/)
        $po = get_option('polylang');
        if (empty($po['redirect_lang'])) {
            $receipt['redirect_lang_prev'] = (int) ($po['redirect_lang'] ?? 0); unset($receipt['redirect_lang_undone']);
            nl_save_receipt($receipt_path, $receipt);
            $done++;
        }
        nl_set_redirect_lang(1);   // always (re)built through Polylang's options object, also when the value is already 1 but the cache is stale
        $hu = PLL()->model->get_language('nl')->home_url;
        WP_CLI::log('nl home_url now: ' . $hu);
        if (substr(rtrim($hu, '/'), -3) !== '/nl') {   // fail closed: put the setting back and stop
            nl_set_redirect_lang((int) ($receipt['redirect_lang_prev'] ?? 0));
            WP_CLI::error('redirect_lang did not make /nl/ the language home (' . $hu . '); setting restored');
        }
    }
    foreach ($plan as $row) {
        if (!in_array($row['slug'], $only, true)) { continue; }
        $nl_id = (int) pll_get_post($row['en_id'], 'nl');
        if (!$nl_id || !get_post_meta($nl_id, PROVENANCE_META, true)) { WP_CLI::error('no tool-created Dutch page for ' . $row['slug'] . ': polish refuses to touch it'); }
        $src = $row['slug'] === '(landing)' ? $landing : json_decode(file_get_contents("$dir/nl/{$row['slug']}.json"), true);
        $cur = get_post($nl_id);
        $receipt['polish'][] = array('slug' => $row['slug'], 'id' => $nl_id, 'at' => gmdate('c'), 'old_title' => $cur->post_title, 'old_content' => $cur->post_content);
        nl_save_receipt($receipt_path, $receipt);   // the old text is on disk and in the database before it is replaced
        $r = wp_update_post(array('ID' => $nl_id, 'post_title' => $src['title_nl'], 'post_content' => wp_slash($src['content_nl'])), true);
        if (is_wp_error($r)) { WP_CLI::error($r->get_error_message()); }
        $done++;
    }
    WP_CLI::success("polished $done pages");
    return;
}
if ($mode !== 'apply') { WP_CLI::error('mode must be plan, apply or rollback'); }

// original language flag: recorded once, never overwritten by a repeated apply; fail closed if pages from an earlier run exist but their state is gone
$prior = $receipt['language']['was_active'] ?? ($db_state['language']['was_active'] ?? null);
if ($prior === null) {
    $stray = get_posts(array('post_type' => 'page', 'post_status' => 'any', 'numberposts' => 1, 'meta_key' => PROVENANCE_META, 'fields' => 'ids'));
    if ($stray) { WP_CLI::error('pages from an earlier run exist but the original language state is lost: run rollback first'); }
    $prior = (bool) ($lang->active ?? false);
}
$receipt['language'] = array('was_active' => (bool) $prior);
$receipt['started'] = gmdate('c');
nl_save_receipt($receipt_path, $receipt);   // recovery state is on disk and in the database before the first change
$known = array_map('intval', array_column($receipt['created'], 'id'));
foreach (get_posts(array('post_type' => 'page', 'post_status' => 'any', 'numberposts' => -1, 'meta_key' => PROVENANCE_META, 'fields' => 'ids')) as $marked) {
    if (!in_array((int) $marked, $known, true) || get_post_status($marked) !== 'publish') { WP_CLI::error("incomplete page $marked from an earlier run: run rollback first"); }
}
foreach ($plan as $row) {
    if ($row['already_translated']) { WP_CLI::log('skip (already has a Dutch translation): ' . $row['slug']); continue; }
    $en = get_post($row['en_id']);
    if ($row['slug'] === '(landing)') { $title = $landing['title_nl']; $content = $landing['content_nl']; $tpl = ''; }
    else {
        $d = json_decode(file_get_contents("$dir/nl/{$row['slug']}.json"), true);
        $title = $d['title_nl']; $content = $d['content_nl']; $tpl = get_post_meta($row['en_id'], '_wp_page_template', true);
    }
    // provenance is recorded as post meta and in the receipt only; nothing about it is shown to visitors (controller ruling 9 Dec)
    $id = wp_insert_post(array('post_type' => 'page', 'post_status' => 'draft', 'post_title' => $title, 'post_name' => $row['slug_nl'] ?? '',
                               'post_content' => wp_slash($content), 'post_author' => $en->post_author, 'post_parent' => 0, 'menu_order' => $en->menu_order,
                               'meta_input' => array(PROVENANCE_META => PROVENANCE_TEXT)), true);   // marker is part of the insert, so a page can never exist outside recovery
    if (is_wp_error($id)) { WP_CLI::error($id->get_error_message()); }
    $receipt['created'][] = array('slug' => $row['slug'], 'en_id' => $row['en_id'], 'id' => $id, 'status' => 'draft');
    nl_save_receipt($receipt_path, $receipt);   // id persisted while the page is still an invisible draft
    pll_set_post_language($id, 'nl');
    $tr = pll_get_post_translations($row['en_id']);
    $tr['nl'] = $id;
    pll_save_post_translations($tr);
    if ($tpl) { update_post_meta($id, '_wp_page_template', $tpl); }
    if ($row['slug'] === '(landing)') {   // the SEO plugin would otherwise reuse the English front-page title and description
        update_post_meta($id, '_yoast_wpseo_title', $landing['title_nl']);
        update_post_meta($id, '_yoast_wpseo_metadesc', "Envision Connect is leverancier van IT-hardware voor MSP's, IT-wederverkopers en zakelijke inkopers, met verkoop in het Verenigd Koninkrijk en Nederland.");
    }
    $mode_ele = get_post_meta($row['en_id'], '_elementor_edit_mode', true);
    if ($mode_ele && $row['slug'] !== '(landing)') {
        update_post_meta($id, '_elementor_edit_mode', $mode_ele);
        update_post_meta($id, '_elementor_template_type', get_post_meta($row['en_id'], '_elementor_template_type', true) ?: 'wp-page');
        $data = get_post_meta($row['en_id'], '_elementor_data', true);
        if ($data) { update_post_meta($id, '_elementor_data', wp_slash($data)); }   // contact form / account shortcode widgets only; no visible English prose
    }
    $pub = wp_update_post(array('ID' => $id, 'post_status' => 'publish'), true);   // visible only now, fully linked and with its meta
    if (is_wp_error($pub)) { WP_CLI::error($pub->get_error_message()); }
    $k = count($receipt['created']) - 1;
    $receipt['created'][$k] = array('slug' => $row['slug'], 'en_id' => $row['en_id'], 'id' => $id, 'status' => 'publish', 'slug_nl' => get_post($id)->post_name, 'url' => get_permalink($id));
    nl_save_receipt($receipt_path, $receipt);   // after every page, so an interruption keeps the rollback list
}
nl_set_active(true);
$receipt['seo_prev'] = $receipt['seo_prev'] ?? array();
$receipt['seo_strings'] = nl_seo_strings(true, $landing['title_nl'], "Envision Connect is leverancier van IT-hardware voor MSP's, IT-wederverkopers en zakelijke inkopers, met verkoop in het Verenigd Koninkrijk en Nederland.", $receipt['seo_prev'], function () use (&$receipt, $receipt_path) { nl_save_receipt($receipt_path, $receipt); });
$receipt['language']['active_now'] = (bool) (PLL()->model->get_language('nl')->active ?? true);
$receipt['applied'] = gmdate('c');
nl_save_receipt($receipt_path, $receipt);
WP_CLI::success('created ' . count($receipt['created']) . ' pages; nl active');
