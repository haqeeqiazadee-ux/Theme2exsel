<?php
/**
 * Family child header (theme-family delta D1): the parent's document head and skip link, then
 * the profile-driven belt.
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
<a class="skip" href="#main"><?php esc_html_e( 'Skip to main content', 'theme2exsel' ); ?></a>
<?php
wp_body_open();
theme2exsel_family_header();
