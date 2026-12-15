<?php
/**
 * Plugin Name:       theme2exsel Platform Bridge
 * Description:       Site profiles, business gates, module view models and safe local intake (quotes, enquiries, uploads, protected downloads) for the theme2exsel family child themes. External services are reached only through configured, signed server-to-server contracts; none is configured in this kit, so production mode shows honest unavailable states.
 * Version:           1.0.0
 * Requires at least: 6.4
 * Requires PHP:      8.1
 * Author:            Exsel AI Inc.
 * License:           GPL-2.0-or-later
 * License URI:       https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:       theme2exsel-platform-bridge
 *
 * @package theme2exsel-platform-bridge
 */

defined( 'ABSPATH' ) || exit;

define( 'T2XB_VERSION', '1.0.0' );
define( 'T2XB_DIR', __DIR__ );

require_once T2XB_DIR . '/includes/class-t2xb-core.php';
require_once T2XB_DIR . '/includes/class-t2xb-adapters.php';
require_once T2XB_DIR . '/includes/class-t2xb-views.php';
require_once T2XB_DIR . '/includes/wp-integration.php';
require_once T2XB_DIR . '/includes/shortcodes.php';
