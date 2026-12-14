<?php
/**
 * The header: document head, skip link, belt and department strip.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;
?><!doctype html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo( 'charset' ); ?>">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="#FFFFFF">
<?php wp_head(); ?>
</head>
<body <?php body_class(); ?>>
<a class="skip" href="#main"><?php echo esc_html( 'pdp' === theme2exsel_page_kind() ? __( 'Skip to product', 'theme2exsel' ) : __( 'Skip to main content', 'theme2exsel' ) ); ?></a>
<?php
wp_body_open();
theme2exsel_header();
