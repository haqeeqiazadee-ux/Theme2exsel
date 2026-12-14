<?php
/**
 * Plugin Name: Envision NL SEO (front page)
 * Description: Gives the Dutch front page its own title and description. Yoast builds the homepage title from its homepage template and ignores the page's own SEO fields,
 *              so on a Polylang translation of the front page that was created by the Dutch page loader (marker _nl_load_20261209) the page's own values are used.
 *              Rollback: delete this one file.
 */
if (!defined('ABSPATH')) { exit; }

/** True only on the Dutch translation of the static front page that the Dutch page loader created. */
function envision_nl_is_front() {
    if (!is_singular('page') || !function_exists('pll_get_post_translations')) { return false; }
    $id = (int) get_queried_object_id();
    if (!$id || !get_post_meta($id, '_nl_load_20261209', true)) { return false; }
    $front = (int) get_option('page_on_front');
    if (!$front) { return false; }
    $tr = pll_get_post_translations($front);
    return !empty($tr['nl']) && (int) $tr['nl'] === $id;
}
function envision_nl_seo_meta($key) {
    if (!envision_nl_is_front()) { return ''; }
    $v = get_post_meta((int) get_queried_object_id(), $key, true);
    return is_string($v) ? $v : '';
}
// canonical of the Dutch front page = the language home (/nl/), the same URL the hreflang pair uses; /nl/home-nl/ only redirects there
add_filter('wpseo_canonical', function ($url) {
    if (envision_nl_is_front() && function_exists('pll_home_url')) { $h = pll_home_url('nl'); if (is_string($h) && $h !== '') { return trailingslashit($h); } }
    return $url;
}, 99);
foreach (array('wpseo_title', 'wpseo_opengraph_title', 'wpseo_twitter_title') as $f) {
    add_filter($f, function ($t) { $v = envision_nl_seo_meta('_yoast_wpseo_title'); return $v !== '' ? $v : $t; }, 99);
}
foreach (array('wpseo_metadesc', 'wpseo_opengraph_desc', 'wpseo_twitter_description') as $f) {
    add_filter($f, function ($d) { $v = envision_nl_seo_meta('_yoast_wpseo_metadesc'); return $v !== '' ? $v : $d; }, 99);
}
