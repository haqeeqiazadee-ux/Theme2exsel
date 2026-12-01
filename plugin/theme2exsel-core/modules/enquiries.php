<?php
/**
 * Trade enquiries (`enquiries`): a form as the [theme2exsel_enquiry] shortcode and the theme2exsel-core/enquiry
 * block, reference numbers, an email to the store with reply-to the customer, a receipt to the customer, an
 * optional WhatsApp route and a private record of every enquiry under WooCommerce > Enquiries.
 *
 * The page that holds the form becomes the theme's "ask a person" / "ask for a quote" route (option
 * t2xc_enquiry_page, set when a published page with the form is saved).
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

if ( theme2exsel_core_enabled( 'enquiries' ) && ! function_exists( 'theme2exsel_core_enquiry_render' ) ) {

	/* ------------------------------------------------------------------------------------------
	 * Registration
	 * --------------------------------------------------------------------------------------- */

	/**
	 * The capability that may read the stored enquiries.
	 *
	 * @return string
	 */
	function theme2exsel_core_enquiry_cap() {
		return function_exists( 'theme2exsel_core_cap' ) ? theme2exsel_core_cap() : 'manage_options';
	}

	/** Post type, shortcode and block. */
	function theme2exsel_core_enquiry_register() {
		$cap = theme2exsel_core_enquiry_cap();
		register_post_type(
			't2xc_enquiry',
			array(
				'labels'              => array(
					'name'          => __( 'Enquiries', 'theme2exsel-core' ),
					'singular_name' => __( 'Enquiry', 'theme2exsel-core' ),
					'menu_name'     => __( 'Enquiries', 'theme2exsel-core' ),
					'all_items'     => __( 'Enquiries', 'theme2exsel-core' ),
					'edit_item'     => __( 'Enquiry', 'theme2exsel-core' ),
					'search_items'  => __( 'Search enquiries', 'theme2exsel-core' ),
					'not_found'     => __( 'No enquiries yet.', 'theme2exsel-core' ),
				),
				'public'              => false,
				'publicly_queryable'  => false,
				'exclude_from_search' => true,
				'show_ui'             => true,
				'show_in_menu'        => class_exists( 'WooCommerce' ) ? 'woocommerce' : true,
				'show_in_rest'        => false,
				'has_archive'         => false,
				'rewrite'             => false,
				'query_var'           => false,
				'supports'            => array( 'title' ),
				'map_meta_cap'        => false,
				'capabilities'        => array(
					'edit_post'              => $cap,
					'read_post'              => $cap,
					'delete_post'            => $cap,
					'edit_posts'             => $cap,
					'edit_others_posts'      => $cap,
					'edit_private_posts'     => $cap,
					'edit_published_posts'   => $cap,
					'delete_posts'           => $cap,
					'delete_others_posts'    => $cap,
					'delete_private_posts'   => $cap,
					'delete_published_posts' => $cap,
					'publish_posts'          => $cap,
					'read_private_posts'     => $cap,
					'create_posts'           => 'do_not_allow',
				),
			)
		);
		add_shortcode( 'theme2exsel_enquiry', 'theme2exsel_core_enquiry_shortcode' );
		wp_register_script(
			't2xc-enquiryuiry-block',
			THEME2EXSEL_CORE_URL . 'assets/enquiries-block.js',
			array( 'wp-blocks', 'wp-element', 'wp-i18n', 'wp-components', 'wp-block-editor', 'wp-server-side-render' ),
			THEME2EXSEL_CORE_VERSION,
			true
		);
		if ( function_exists( 'wp_set_script_translations' ) ) {
			wp_set_script_translations( 't2xc-enquiryuiry-block', 'theme2exsel-core', THEME2EXSEL_CORE_DIR . 'languages' );
		}
		register_block_type(
			'theme2exsel-core/enquiry',
			array(
				'api_version'     => 3,
				'title'           => __( 'Trade enquiry form', 'theme2exsel-core' ),
				'category'        => 'widgets',
				'icon'            => 'email-alt',
				'editor_script'   => 't2xc-enquiryuiry-block',
				'attributes'      => array(
					'type' => array(
						'type'    => 'string',
						'default' => '',
					),
				),
				'supports'        => array( 'html' => false ),
				'render_callback' => static function ( $attributes ) {
					return theme2exsel_core_enquiry_render( array( 'type' => (string) ( $attributes['type'] ?? '' ) ) );
				},
			)
		);
	}
	add_action( 'init', 'theme2exsel_core_enquiry_register' );

	/**
	 * Shortcode callback.
	 *
	 * @param array|string $atts Attributes: type = quote|question|contact.
	 * @return string
	 */
	function theme2exsel_core_enquiry_shortcode( $atts ) {
		$atts = shortcode_atts( array( 'type' => '' ), is_array( $atts ) ? $atts : array(), 'theme2exsel_enquiry' );
		return theme2exsel_core_enquiry_render( $atts );
	}

	/* ------------------------------------------------------------------------------------------
	 * The enquiry page (route for the theme's person and quote links)
	 * --------------------------------------------------------------------------------------- */

	/**
	 * Whether a post holds the form.
	 *
	 * @param WP_Post|null $post Post.
	 * @return bool
	 */
	function theme2exsel_core_enquiry_post_has_form( $post ) {
		if ( ! $post instanceof WP_Post ) {
			return false;
		}
		return has_shortcode( (string) $post->post_content, 'theme2exsel_enquiry' ) || has_block( 'theme2exsel-core/enquiry', $post );
	}

	/**
	 * Remember the published page that holds the form; forget it when it no longer does.
	 *
	 * @param int     $post_id Post id.
	 * @param WP_Post $post    Post.
	 */
	function theme2exsel_core_enquiry_track_page( $post_id, $post ) {
		if ( wp_is_post_revision( $post_id ) || wp_is_post_autosave( $post_id ) || ! $post instanceof WP_Post ) {
			return;
		}
		$current = absint( get_option( 't2xc_enquiry_page', 0 ) );
		if ( 'publish' === $post->post_status && theme2exsel_core_enquiry_post_has_form( $post ) ) {
			if ( $current !== (int) $post_id ) {
				update_option( 't2xc_enquiry_page', (int) $post_id, false );
			}
		} elseif ( $current === (int) $post_id ) {
			delete_option( 't2xc_enquiry_page' );
		}
	}
	add_action( 'save_post_page', 'theme2exsel_core_enquiry_track_page', 20, 2 );

	/**
	 * The enquiry page URL: the setup wizard's page (t2xc_pages['enquiry']), else the published page last saved with
	 * the form, else a published /trade-enquiry/ page; '' when there is none.
	 *
	 * @return string
	 */
	function theme2exsel_core_enquiry_page_url() {
		$pages = get_option( 't2xc_pages', array() );
		$id    = is_array( $pages ) ? absint( $pages['enquiry'] ?? 0 ) : 0;
		if ( ! $id || 'publish' !== get_post_status( $id ) ) {
			$id = absint( get_option( 't2xc_enquiry_page', 0 ) );
		}
		if ( ! $id || 'publish' !== get_post_status( $id ) ) {
			$page = get_page_by_path( 'trade-enquiry', OBJECT, 'page' );
			$id   = $page instanceof WP_Post && 'publish' === $page->post_status ? (int) $page->ID : 0;
		}
		if ( ! $id ) {
			return '';
		}
		if ( function_exists( 'pll_get_post' ) && function_exists( 'pll_current_language' ) ) {
			$translated = absint( pll_get_post( $id, pll_current_language( 'slug' ) ) );
			if ( $translated && 'publish' === get_post_status( $translated ) ) {
				$id = $translated;
			}
		}
		return (string) get_permalink( $id );
	}

	/**
	 * Public helper for the theme's "Request a quote" links: the enquiry page (else /trade-enquiry/) with query args
	 * (intent, product_id, source_id, qty, message).
	 *
	 * @param array $args Query args.
	 * @return string
	 */
	function theme2exsel_core_enquiry_url( array $args = array() ): string {
		$base = theme2exsel_core_enquiry_page_url();
		$base = '' !== $base ? $base : home_url( '/trade-enquiry/' );
		$keep = array_intersect_key( $args, array_flip( array( 'intent', 'product_id', 'source_id', 'qty', 'message', 'quote_list' ) ) );
		$keep = array_filter( array_map( 'strval', array_filter( $keep, 'is_scalar' ) ), 'strlen' );
		return add_query_arg( array_map( 'rawurlencode', $keep ), $base );
	}

	/**
	 * A form URL that names the product (by id only) or the page the visitor came from.
	 *
	 * @param WC_Product|null $product Product.
	 * @param string          $intent  quote|question.
	 * @return string '' when there is no enquiry page.
	 */
	function theme2exsel_core_enquiry_link( $product = null, $intent = 'quote' ) {
		$base = theme2exsel_core_enquiry_page_url();
		if ( '' === $base ) {
			return '';
		}
		$args = array( 'intent' => in_array( $intent, array( 'quote', 'question' ), true ) ? $intent : 'quote' );
		if ( is_object( $product ) && method_exists( $product, 'get_id' ) ) {
			$args['product_id'] = $product->get_id();
		} elseif ( function_exists( 'is_product' ) && is_product() ) {
			$args['product_id'] = get_queried_object_id();
		} elseif ( is_singular() ) {
			$args['source_id'] = get_queried_object_id();
		}
		return add_query_arg( $args, $base );
	}

	add_filter(
		'theme2exsel_person_url',
		static function ( $url ) {
			$route = theme2exsel_core_enquiry_link( null, 'question' );
			return '' !== $route ? $route : $url;
		},
		10,
		1
	);
	add_filter(
		'theme2exsel_product_enquiry_url',
		static function ( $url, $product = null, $intent = 'quote' ) {
			$route = theme2exsel_core_enquiry_link( $product, (string) $intent );
			return '' !== $route ? $route : $url;
		},
		10,
		3
	);

	/* The form carries a nonce, so its page is never served from a page cache, where the nonce would expire. */
	add_action(
		'template_redirect',
		static function () {
			if ( is_singular() && theme2exsel_core_enquiry_post_has_form( get_queried_object() ) ) {
				if ( ! defined( 'DONOTCACHEPAGE' ) ) {
					define( 'DONOTCACHEPAGE', true );
				}
				do_action( 'litespeed_control_set_nocache', 'theme2exsel enquiry form' ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- LiteSpeed Cache's own hook.
				nocache_headers();
			}
		}
	);

	/* ------------------------------------------------------------------------------------------
	 * Data helpers
	 * --------------------------------------------------------------------------------------- */

	/**
	 * A published product as the form's subject, by id only. The theme's safe name is used, so a title that fails
	 * the theme's name gate never reaches the form or the email.
	 *
	 * @param int $id Product id.
	 * @return array|false id, name, sku
	 */
	function theme2exsel_core_enquiry_product( $id ) {
		$id   = absint( $id );
		$post = $id ? get_post( $id ) : null;
		if ( ! $post instanceof WP_Post || 'product' !== $post->post_type || 'publish' !== $post->post_status ) {
			return false;
		}
		$product = function_exists( 'wc_get_product' ) ? wc_get_product( $id ) : false;
		$name    = (string) get_the_title( $id );
		$sku     = '';
		if ( $product ) {
			$name = function_exists( 'theme2exsel_product_title' ) ? (string) theme2exsel_product_title( $product ) : (string) $product->get_name();
			$sku  = (string) $product->get_sku();
		}
		return array(
			'id'      => $id,
			'name'    => wp_strip_all_tags( $name ),
			'sku'     => $sku,
			'product' => $product,
		);
	}

	/**
	 * How soon the buyer needs the items.
	 *
	 * @return array
	 */
	function theme2exsel_core_enquiry_urgencies() {
		return array(
			'urgent'   => __( 'Urgent: within 1-2 working days', 'theme2exsel-core' ),
			'week'     => __( 'Needed this week', 'theme2exsel-core' ),
			'standard' => __( 'Standard timing', 'theme2exsel-core' ),
			'planning' => __( 'Planning or budget quote', 'theme2exsel-core' ),
		);
	}

	/**
	 * Delivery countries: WooCommerce's shipping countries when it is active, else none (free text).
	 *
	 * @return array code => name
	 */
	function theme2exsel_core_enquiry_countries() {
		if ( function_exists( 'WC' ) && WC() && WC()->countries ) {
			$list = WC()->countries->get_shipping_countries();
			if ( is_array( $list ) && $list ) {
				return $list;
			}
		}
		return array();
	}

	/**
	 * Intent labels.
	 *
	 * @return array
	 */
	function theme2exsel_core_enquiry_labels() {
		return array(
			'quote'    => __( 'Quote request', 'theme2exsel-core' ),
			'question' => __( 'Product question', 'theme2exsel-core' ),
			'contact'  => __( 'Contact request', 'theme2exsel-core' ),
		);
	}

	/**
	 * The WhatsApp number from the identity, digits only ('' when unset).
	 *
	 * @return string
	 */
	function theme2exsel_core_enquiry_whatsapp() {
		$digits = preg_replace( '/\D+/', '', theme2exsel_core_identity( 'whatsapp' ) );
		return strlen( (string) $digits ) >= 6 ? (string) $digits : '';
	}

	/**
	 * A wa.me link with an optional first message.
	 *
	 * @param string $text First message.
	 * @return string
	 */
	function theme2exsel_core_enquiry_whatsapp_url( $text = '' ) {
		$digits = theme2exsel_core_enquiry_whatsapp();
		if ( '' === $digits ) {
			return '';
		}
		$url = 'https://wa.me/' . $digits;
		return '' === $text ? $url : $url . '?text=' . rawurlencode( $text );
	}

	/**
	 * Valid reference for this store's prefix.
	 *
	 * @param string $ref Reference.
	 * @return bool
	 */
	function theme2exsel_core_enquiry_ref_valid( $ref ) {
		$prefix = (string) theme2exsel_core_get( 'enquiries', 'prefix', 'ENQ-' );
		return (bool) preg_match( '/^' . preg_quote( $prefix, '/' ) . '\d{1,12}$/', (string) $ref );
	}

	/**
	 * The next reference: prefix + zero-padded sequence. Compare-and-swap on the counter option, so two enquiries
	 * sent at the same moment never share a number (portable: MySQL and SQLite).
	 *
	 * @return string '' on failure.
	 */
	function theme2exsel_core_enquiry_next_ref() {
		global $wpdb;
		if ( false === get_option( 't2xc_enquiry_counter', false ) ) {
			add_option( 't2xc_enquiry_counter', '0', '', false );
		}
		$seq = 0;
		for ( $try = 0; $try < 5 && ! $seq; $try++ ) {
			$raw = $wpdb->get_var( $wpdb->prepare( "SELECT option_value FROM {$wpdb->options} WHERE option_name = %s", 't2xc_enquiry_counter' ) );
			if ( null === $raw ) {
				break;
			}
			$next = absint( $raw ) + 1;
			$done = $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->options} SET option_value = %s WHERE option_name = %s AND option_value = %s", (string) $next, 't2xc_enquiry_counter', (string) $raw ) );
			if ( 1 === (int) $done ) {
				$seq = $next;
			} else {
				usleep( 50000 );
			}
		}
		wp_cache_delete( 't2xc_enquiry_counter', 'options' );
		wp_cache_delete( 'alloptions', 'options' );
		if ( ! $seq ) {
			return '';
		}
		return (string) theme2exsel_core_get( 'enquiries', 'prefix', 'ENQ-' ) . str_pad( (string) $seq, 6, '0', STR_PAD_LEFT );
	}

	/**
	 * A one-line POST field, sanitised and cut to $max characters ('' when absent).
	 *
	 * @param string $key Field.
	 * @param int    $max Max length.
	 * @return string
	 */
	function theme2exsel_core_enquiry_post_line( $key, $max ) {
		$raw = isset( $_POST[ $key ] ) && is_scalar( $_POST[ $key ] ) ? wp_unslash( $_POST[ $key ] ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Missing,WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- nonce checked in the handler; sanitised here.
		return mb_substr( trim( sanitize_text_field( (string) $raw ) ), 0, $max );
	}

	/**
	 * A multi-line field kept as typed (part numbers like "SFP <-> RJ45" survive): control characters removed,
	 * plain text only. It is only ever printed escaped or sent as a plain-text email.
	 *
	 * @param string $key Field.
	 * @param int    $max Max length.
	 * @return string
	 */
	function theme2exsel_core_enquiry_plain_text( $key, $max ) {
		$raw = isset( $_POST[ $key ] ) && is_scalar( $_POST[ $key ] ) ? (string) wp_unslash( $_POST[ $key ] ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Missing,WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- nonce checked in the handler; cleaned below.
		$raw = wp_check_invalid_utf8( str_replace( array( "\r\n", "\r" ), "\n", $raw ), true );
		$raw = (string) preg_replace( '/[^\P{C}\n\t]/u', '', $raw );
		return mb_substr( trim( $raw ), 0, $max );
	}

	/**
	 * The rate-limit subject for a guest: the IPv4 address, or the /64 network of an IPv6 address.
	 *
	 * @param string $ip Remote address.
	 * @return string
	 */
	function theme2exsel_core_enquiry_rate_subject( $ip ) {
		if ( preg_match( '/^::ffff:(\d{1,3}(?:\.\d{1,3}){3})$/i', $ip, $m ) ) {
			return $m[1]; // An IPv4-mapped address is that IPv4 guest, not a shared IPv6 /64.
		}
		$bin = filter_var( $ip, FILTER_VALIDATE_IP, FILTER_FLAG_IPV6 ) ? inet_pton( $ip ) : false;
		return false !== $bin && 16 === strlen( $bin ) ? bin2hex( substr( $bin, 0, 8 ) ) . '::/64' : $ip;
	}

	/**
	 * Same-site return to the enquiry page after signing in from the form.
	 *
	 * @param string $raw Raw URL.
	 * @return string '' when not the enquiry page on this site.
	 */
	function theme2exsel_core_enquiry_return_url( $raw ) {
		$url   = esc_url_raw( (string) $raw );
		$parts = wp_parse_url( $url );
		$page  = wp_parse_url( theme2exsel_core_enquiry_page_url() );
		if ( ! is_array( $parts ) || ! is_array( $page ) || '' === ( $page['host'] ?? '' )
			|| ( $parts['host'] ?? '' ) !== ( $page['host'] ?? '' )
			|| ( $parts['scheme'] ?? '' ) !== ( $page['scheme'] ?? '' )
			|| ( $parts['port'] ?? null ) !== ( $page['port'] ?? null )
			|| ( $parts['path'] ?? '' ) !== ( $page['path'] ?? '' ) ) {
			return '';
		}
		return $url;
	}

	foreach ( array( 'woocommerce_login_form_end', 'woocommerce_register_form_end' ) as $theme2exsel_core_hook ) {
		add_action(
			$theme2exsel_core_hook,
			static function () {
				$raw = isset( $_GET['enquiry_return'] ) && is_scalar( $_GET['enquiry_return'] ) ? wp_unslash( $_GET['enquiry_return'] ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended,WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- validated against the enquiry page.
				$url = theme2exsel_core_enquiry_return_url( (string) $raw );
				if ( '' !== $url ) {
					echo '<input type="hidden" name="enquiry_return" value="' . esc_attr( $url ) . '">';
				}
			}
		);
	}
	foreach ( array( 'woocommerce_login_redirect', 'woocommerce_registration_redirect' ) as $theme2exsel_core_hook ) {
		add_filter(
			$theme2exsel_core_hook,
			static function ( $redirect ) {
				$raw = isset( $_REQUEST['enquiry_return'] ) && is_scalar( $_REQUEST['enquiry_return'] ) ? wp_unslash( $_REQUEST['enquiry_return'] ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended,WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- WooCommerce verified the form nonce; validated against the enquiry page.
				$url = theme2exsel_core_enquiry_return_url( (string) $raw );
				return '' !== $url ? $url : $redirect;
			},
			20
		);
	}
	unset( $theme2exsel_core_hook );

	/* ------------------------------------------------------------------------------------------
	 * The form
	 * --------------------------------------------------------------------------------------- */

	/**
	 * Request context for the form (read-only GET values).
	 *
	 * @param array $atts type.
	 * @return array
	 */
	function theme2exsel_core_enquiry_context( $atts ) {
		// phpcs:disable WordPress.Security.NonceVerification.Recommended -- read-only display state.
		$type   = in_array( $atts['type'] ?? '', array( 'quote', 'question', 'contact' ), true ) ? $atts['type'] : '';
		$intent = isset( $_GET['intent'] ) && in_array( $_GET['intent'], array( 'quote', 'question' ), true ) ? sanitize_key( $_GET['intent'] ) : '';
		$intent = 'contact' === $type ? 'contact' : ( '' !== $intent ? $intent : ( '' !== $type ? $type : 'quote' ) );
		$ref    = isset( $_GET['enquiry_ref'] ) && is_scalar( $_GET['enquiry_ref'] ) ? sanitize_text_field( wp_unslash( $_GET['enquiry_ref'] ) ) : '';
		$ctx    = array(
			'intent'    => $intent,
			'product'   => theme2exsel_core_enquiry_product( isset( $_GET['product_id'] ) && is_scalar( $_GET['product_id'] ) ? absint( $_GET['product_id'] ) : 0 ),
			'source_id' => isset( $_GET['source_id'] ) && is_scalar( $_GET['source_id'] ) ? absint( $_GET['source_id'] ) : 0,
			'status'    => isset( $_GET['enquiry_status'] ) && is_scalar( $_GET['enquiry_status'] ) ? sanitize_key( $_GET['enquiry_status'] ) : '',
			'ref'       => theme2exsel_core_enquiry_ref_valid( $ref ) ? $ref : '',
			'message'   => isset( $_GET['message'] ) && is_scalar( $_GET['message'] ) ? mb_substr( sanitize_textarea_field( wp_unslash( $_GET['message'] ) ), 0, 1800 ) : '',
			'qty'       => isset( $_GET['qty'] ) && is_scalar( $_GET['qty'] ) ? min( 999, max( 1, absint( $_GET['qty'] ) ) ) : 1,
			'page_id'   => (int) get_queried_object_id(),
		);
		// phpcs:enable
		if ( $ctx['source_id'] && 'publish' !== get_post_status( $ctx['source_id'] ) ) {
			$ctx['source_id'] = 0;
		}
		return $ctx;
	}

	/**
	 * The form (shortcode and block).
	 *
	 * @param array $atts type = quote|question|contact ('' = from the link, else quote).
	 * @return string
	 */
	function theme2exsel_core_enquiry_render( $atts = array() ) {
		$ctx = theme2exsel_core_enquiry_context( (array) $atts );
		wp_enqueue_style( 't2xc-enquiryuiries' );
		wp_enqueue_script( 't2xc-enquiryuiries' );
		if ( ! is_user_logged_in() && ! theme2exsel_core_get( 'enquiries', 'guests', true ) ) {
			return theme2exsel_core_enquiry_signin_html( $ctx );
		}
		$out  = '<div class="t2xc-enquiry">';
		$out .= theme2exsel_core_enquiry_hero_html( $ctx );
		$out .= theme2exsel_core_enquiry_status_html( $ctx );
		$out .= '<div class="t2xc-enquiry__grid"><div class="t2xc-enquiry__main">' . theme2exsel_core_enquiry_form_html( $ctx ) . theme2exsel_core_enquiry_next_html() . '</div>';
		$out .= theme2exsel_core_enquiry_side_html( $ctx ) . '</div></div>';
		return $out;
	}

	/**
	 * Sign-in prompt when guests may not send enquiries.
	 *
	 * @param array $ctx Context.
	 * @return string
	 */
	function theme2exsel_core_enquiry_signin_html( $ctx ) {
		$here    = add_query_arg( array_filter( array( 'intent' => $ctx['intent'], 'product_id' => $ctx['product'] ? $ctx['product']['id'] : 0 ) ), (string) get_permalink( $ctx['page_id'] ) );
		$account = function_exists( 'wc_get_page_permalink' ) ? wc_get_page_permalink( 'myaccount' ) : wp_login_url( $here );
		$account = add_query_arg( 'enquiry_return', rawurlencode( $here ), $account );
		return '<div class="t2xc-enquiry"><p class="t2xc-enquiry__notice">' . esc_html__( 'Please sign in to send an enquiry.', 'theme2exsel-core' )
			. ' <a class="btn btn--primary" href="' . esc_url( $account ) . '">' . esc_html__( 'Sign in or create an account', 'theme2exsel-core' ) . '</a></p></div>';
	}

	/**
	 * Heading, introduction and the product (or page) the enquiry is about.
	 *
	 * @param array $ctx Context.
	 * @return string
	 */
	function theme2exsel_core_enquiry_hero_html( $ctx ) {
		$headings = array(
			'quote'    => __( 'Request a trade quote', 'theme2exsel-core' ),
			'question' => __( 'Ask about this product', 'theme2exsel-core' ),
			'contact'  => __( 'Send us a message', 'theme2exsel-core' ),
		);
		$intro    = trim( (string) theme2exsel_core_get( 'enquiries', 'intro', '' ) );
		$eyebrow  = 'contact' === $ctx['intent'] ? __( 'Talk to our team', 'theme2exsel-core' ) : __( 'Trade enquiry', 'theme2exsel-core' );
		$html     = '<section class="t2xc-enquiry__hero"><div class="t2xc-enquiry__intro"><p class="t2xc-enquiry__eyebrow">' . esc_html( $eyebrow ) . '</p><h2 class="t2xc-enquiry__title">' . esc_html( $headings[ $ctx['intent'] ] ) . '</h2>';
		if ( '' !== $intro ) {
			$html .= '<p class="t2xc-enquiry__intro">' . nl2br( esc_html( $intro ) ) . '</p>';
		}
		$html .= '</div>';
		$p     = $ctx['product'];
		if ( $p ) {
			$price = '';
			if ( $p['product'] && function_exists( 'theme2exsel_price_or_enquiry_html' ) ) {
				$price = trim( wp_strip_all_tags( theme2exsel_price_or_enquiry_html( $p['product'], 'listing' ) ) );
			}
			$image = $p['product'] && $p['product']->get_image_id() ? wp_get_attachment_image( $p['product']->get_image_id(), 'woocommerce_thumbnail', false, array( 'alt' => '' ) ) : '';
			$html .= '<a class="t2xc-enquiry__product" href="' . esc_url( get_permalink( $p['id'] ) ) . '">'
				. ( '' !== $image ? '<span class="t2xc-enquiry__thumb">' . $image . '</span>' : '' )
				. '<span class="t2xc-enquiry__pinfo"><strong>' . esc_html( $p['name'] ) . '</strong>'
				/* translators: %s: SKU */
				. ( '' !== $p['sku'] ? '<span>' . esc_html( sprintf( __( 'SKU %s', 'theme2exsel-core' ), $p['sku'] ) ) . '</span>' : '' )
				. ( '' !== $price ? '<b>' . esc_html( $price ) . '</b>' : '' ) . '</span></a>';
		} elseif ( $ctx['source_id'] ) {
			$html .= '<a class="t2xc-enquiry__product" href="' . esc_url( get_permalink( $ctx['source_id'] ) ) . '"><span class="t2xc-enquiry__pinfo"><strong>' . esc_html__( 'Page reference', 'theme2exsel-core' ) . '</strong><span>' . esc_html( get_the_title( $ctx['source_id'] ) ) . '</span></span></a>';
		}
		return $html . '</section>';
	}

	/**
	 * The result notice after a submission.
	 *
	 * @param array $ctx Context.
	 * @return string
	 */
	function theme2exsel_core_enquiry_status_html( $ctx ) {
		switch ( $ctx['status'] ) {
			case 'sent':
				$text = '' !== $ctx['ref']
					/* translators: %s: enquiry reference */
					? sprintf( __( 'Thank you. Your enquiry was received. Your reference is %s. We will reply by email.', 'theme2exsel-core' ), $ctx['ref'] )
					: __( 'Thank you. Your enquiry was received. We will reply by email.', 'theme2exsel-core' );
				return '<p class="t2xc-enquiry__notice t2xc-enquiry__notice--ok" role="status">' . esc_html( $text ) . '</p>';
			case 'rate':
				return '<p class="t2xc-enquiry__notice" role="alert">' . esc_html__( 'Please wait a few minutes before sending another enquiry.', 'theme2exsel-core' ) . '</p>';
			case 'error':
				return '<p class="t2xc-enquiry__notice" role="alert">' . esc_html__( 'Your enquiry could not be sent. Please try again in a moment.', 'theme2exsel-core' ) . '</p>';
			case 'invalid':
				$text = 'quote' === $ctx['intent']
					? __( 'Please check the required fields (email, company, delivery country, timing, the items you need and the business purchase box), then try again.', 'theme2exsel-core' )
					: __( 'Please check the email address and message (at least 10 characters), then try again.', 'theme2exsel-core' );
				return '<p class="t2xc-enquiry__notice" role="alert">' . esc_html( $text ) . '</p>';
		}
		return '';
	}

	/**
	 * Spam-shield fields from the security module, when it is loaded. Its markup is limited to form controls.
	 *
	 * @return string
	 */
	function theme2exsel_core_enquiry_shield_fields() {
		if ( ! function_exists( 'theme2exsel_core_shield_form_fields' ) ) {
			return '';
		}
		ob_start();
		$returned = theme2exsel_core_shield_form_fields();
		$html     = (string) ob_get_clean() . ( is_string( $returned ) ? $returned : '' );
		$allowed  = array(
			'input'  => array( 'type' => true, 'name' => true, 'value' => true, 'id' => true, 'class' => true, 'tabindex' => true, 'autocomplete' => true, 'aria-hidden' => true ),
			'label'  => array( 'for' => true, 'class' => true ),
			'div'    => array( 'class' => true, 'id' => true, 'aria-hidden' => true, 'data-sitekey' => true, 'data-action' => true, 'hidden' => true ),
			'span'   => array( 'class' => true, 'aria-hidden' => true ),
			'script' => array( 'src' => true, 'async' => true, 'defer' => true ),
		);
		return wp_kses( $html, $allowed );
	}

	/**
	 * The form itself.
	 *
	 * @param array $ctx Context.
	 * @return string
	 */
	function theme2exsel_core_enquiry_form_html( $ctx ) {
		$is_quote = 'quote' === $ctx['intent'];
		$p        = $ctx['product'];
		$req      = ' <span class="t2xc-enquiry__req" aria-hidden="true">*</span>';
		$email    = is_user_logged_in() ? wp_get_current_user()->user_email : '';
		$html     = '<form class="t2xc-enquiry__card t2xc-enquiry-form" data-intent="' . esc_attr( $ctx['intent'] ) . '" data-product="' . esc_attr( $p ? (string) $p['id'] : '' ) . '" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '" method="post">';
		$html    .= '<input type="hidden" name="action" value="t2xc_enquiry"><input type="hidden" name="intent" value="' . esc_attr( $ctx['intent'] ) . '">'
			. '<input type="hidden" name="product_id" value="' . esc_attr( $p ? (string) $p['id'] : '0' ) . '"><input type="hidden" name="source_id" value="' . esc_attr( (string) $ctx['source_id'] ) . '">'
			. '<input type="hidden" name="return_id" value="' . esc_attr( (string) $ctx['page_id'] ) . '">'
			. wp_nonce_field( 't2xc_enquiry', 't2xc_enquiry_nonce', false, false )
			. '<div class="t2xc-enquiry__trap" aria-hidden="true"><label for="t2xc-enquiry-website">' . esc_html__( 'Leave this empty', 'theme2exsel-core' ) . '</label><input id="t2xc-enquiry-website" name="website" tabindex="-1" autocomplete="off"></div>'
			. theme2exsel_core_enquiry_shield_fields();
		$html    .= '<h3 class="t2xc-enquiry__form-title">' . esc_html( 'contact' === $ctx['intent'] ? __( 'Send us a message', 'theme2exsel-core' ) : __( 'Send a written request', 'theme2exsel-core' ) ) . '</h3>';
		if ( 'contact' !== $ctx['intent'] && ! is_user_logged_in() && function_exists( 'wc_get_page_permalink' ) ) {
			$back   = theme2exsel_core_enquiry_url( array( 'intent' => $ctx['intent'], 'product_id' => $p ? $p['id'] : 0, 'source_id' => $ctx['source_id'], 'message' => $ctx['message'] ) );
			$signin = add_query_arg( 'enquiry_return', rawurlencode( $back ), wc_get_page_permalink( 'myaccount' ) );
			$html  .= '<p class="t2xc-enquiry__small">' . esc_html__( 'No account needed.', 'theme2exsel-core' ) . ' <a href="' . esc_url( $signin ) . '">' . esc_html__( 'Sign in', 'theme2exsel-core' ) . '</a> ' . esc_html__( 'to see your account prices and order online.', 'theme2exsel-core' ) . '</p>';
		}
		if ( $is_quote ) {
			$html .= '<label for="t2xc-enquiry-parts">' . esc_html( $p ? __( 'Other items and quantities (optional)', 'theme2exsel-core' ) : __( 'Items and quantities', 'theme2exsel-core' ) ) . ( $p ? '' : $req ) . '</label>'
				. '<textarea id="t2xc-enquiry-parts" name="parts" rows="6" maxlength="5000"' . ( $p ? '' : ' minlength="3" required' ) . ' aria-describedby="t2xc-enquiry-parts-hint" placeholder="' . esc_attr__( 'One item per line: part number or product name, and the quantity', 'theme2exsel-core' ) . '"></textarea>'
				. '<p class="t2xc-enquiry__small" id="t2xc-enquiry-parts-hint">' . esc_html__( 'Paste straight from your spreadsheet or email. Items on your quote list are filled in for you.', 'theme2exsel-core' ) . '</p>';
		}
		$html .= '<div class="t2xc-enquiry__fields">';
		if ( $p ) {
			$html .= '<div class="t2xc-enquiry__field t2xc-enquiry__field--qty"><label for="t2xc-enquiry-qty">' . esc_html__( 'Quantity', 'theme2exsel-core' ) . '</label><input id="t2xc-enquiry-qty" name="quantity" type="number" min="1" max="999" value="' . esc_attr( (string) $ctx['qty'] ) . '" required></div>';
		}
		$html .= '<div class="t2xc-enquiry__field"><label for="t2xc-enquiry-email">' . esc_html__( 'Your email', 'theme2exsel-core' ) . $req . '</label><input id="t2xc-enquiry-email" name="email" type="email" autocomplete="email" maxlength="200" value="' . esc_attr( $email ) . '" required></div>';
		$html .= '<div class="t2xc-enquiry__field"><label for="t2xc-enquiry-name">' . esc_html__( 'Your name', 'theme2exsel-core' ) . '</label><input id="t2xc-enquiry-name" name="buyer_name" type="text" autocomplete="name" maxlength="100"></div></div>';
		if ( $is_quote ) {
			$html .= theme2exsel_core_enquiry_quote_fields_html( $req );
		}
		$html .= '<label for="t2xc-enquiry-message">' . esc_html( $is_quote ? __( 'Anything else we should know', 'theme2exsel-core' ) : __( 'Your message', 'theme2exsel-core' ) ) . ( $is_quote ? '' : $req ) . '</label>'
			. '<textarea id="t2xc-enquiry-message" name="message" rows="' . ( $is_quote ? '4' : '7' ) . '" maxlength="5000"' . ( $is_quote ? '' : ' minlength="10" required' ) . '>' . esc_textarea( $ctx['message'] ) . '</textarea>';
		if ( $is_quote ) {
			$html .= '<label class="t2xc-enquiry__check" for="t2xc-enquiry-business"><input id="t2xc-enquiry-business" name="business" type="checkbox" value="1" required> ' . esc_html__( 'I am buying for a business', 'theme2exsel-core' ) . $req . '</label>';
		}
		$html .= '<button class="btn btn--primary" type="submit">' . esc_html( $is_quote ? __( 'Send quote request', 'theme2exsel-core' ) : __( 'Send enquiry', 'theme2exsel-core' ) ) . '</button>'
			. '<p class="t2xc-enquiry__small">' . esc_html__( 'We use your details only to answer this request. You receive a copy with your reference.', 'theme2exsel-core' ) . '</p></form>';
		return $html;
	}

	/**
	 * Company, phone, delivery country and postcode, timing.
	 *
	 * @param string $req Required marker HTML.
	 * @return string
	 */
	function theme2exsel_core_enquiry_quote_fields_html( $req ) {
		$countries = theme2exsel_core_enquiry_countries();
		$html      = '<div class="t2xc-enquiry__fields">'
			. '<div class="t2xc-enquiry__field"><label for="t2xc-enquiry-company">' . esc_html__( 'Company', 'theme2exsel-core' ) . $req . '</label><input id="t2xc-enquiry-company" name="company" type="text" autocomplete="organization" maxlength="150" pattern=".*\S.*" required></div>'
			. '<div class="t2xc-enquiry__field"><label for="t2xc-enquiry-phone">' . esc_html__( 'Phone', 'theme2exsel-core' ) . '</label><input id="t2xc-enquiry-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div></div>';
		$html     .= '<div class="t2xc-enquiry__fields"><div class="t2xc-enquiry__field"><label for="t2xc-enquiry-country">' . esc_html__( 'Delivery country', 'theme2exsel-core' ) . $req . '</label>';
		if ( $countries ) {
			$base  = function_exists( 'wc_get_base_location' ) ? (string) ( wc_get_base_location()['country'] ?? '' ) : '';
			$html .= '<select id="t2xc-enquiry-country" name="country" autocomplete="country" required><option value="">' . esc_html__( 'Choose', 'theme2exsel-core' ) . '</option>';
			foreach ( $countries as $code => $name ) {
				$html .= '<option value="' . esc_attr( $code ) . '"' . selected( $base, $code, false ) . '>' . esc_html( html_entity_decode( (string) $name, ENT_QUOTES, 'UTF-8' ) ) . '</option>';
			}
			$html .= '</select>';
		} else {
			$html .= '<input id="t2xc-enquiry-country" name="country" type="text" autocomplete="country-name" maxlength="60" required>';
		}
		$html .= '</div><div class="t2xc-enquiry__field"><label for="t2xc-enquiry-postcode">' . esc_html__( 'Delivery postcode', 'theme2exsel-core' ) . '</label><input id="t2xc-enquiry-postcode" name="postcode" type="text" autocomplete="postal-code" maxlength="12" pattern="\s*[A-Za-z0-9][A-Za-z0-9 \-]{1,11}\s*"></div>';
		$html .= '<div class="t2xc-enquiry__field"><label for="t2xc-enquiry-urgency">' . esc_html__( 'How soon', 'theme2exsel-core' ) . $req . '</label><select id="t2xc-enquiry-urgency" name="urgency" required><option value="">' . esc_html__( 'Choose', 'theme2exsel-core' ) . '</option>';
		foreach ( theme2exsel_core_enquiry_urgencies() as $code => $label ) {
			$html .= '<option value="' . esc_attr( $code ) . '">' . esc_html( $label ) . '</option>';
		}
		return $html . '</select></div></div>';
	}

	/**
	 * "What happens next".
	 *
	 * @return string
	 */
	function theme2exsel_core_enquiry_next_html() {
		$steps = array(
			array( __( 'We receive your request', 'theme2exsel-core' ), __( 'With the product or page reference and your quantity.', 'theme2exsel-core' ) ),
			array( __( 'A person checks it', 'theme2exsel-core' ), __( 'Price, stock and lead time for your destination.', 'theme2exsel-core' ) ),
			array( __( 'You get a clear reply', 'theme2exsel-core' ), __( 'Everything confirmed in writing before you order.', 'theme2exsel-core' ) ),
		);
		$html  = '<section class="t2xc-enquiry__card t2xc-enquiry__next"><h3>' . esc_html__( 'What happens next', 'theme2exsel-core' ) . '</h3><ol class="t2xc-enquiry__steps">';
		foreach ( $steps as $step ) {
			$html .= '<li><strong>' . esc_html( $step[0] ) . '</strong><span>' . esc_html( $step[1] ) . '</span></li>';
		}
		return $html . '</ol></section>';
	}

	/**
	 * "Talk to a person now": WhatsApp and phone from the store identity. Nothing when neither is set.
	 *
	 * @param array $ctx Context.
	 * @return string
	 */
	function theme2exsel_core_enquiry_side_html( $ctx ) {
		$store = theme2exsel_core_identity( 'store_name' );
		$p     = $ctx['product'];
		$text  = $p
			/* translators: 1: store name, 2: product name */
			? sprintf( __( 'Hello %1$s, I would like a trade quote for %2$s.', 'theme2exsel-core' ), $store, $p['name'] . ( '' !== $p['sku'] ? ' (SKU ' . $p['sku'] . ')' : '' ) )
			/* translators: %s: store name */
			: sprintf( __( 'Hello %s, I have a trade enquiry.', 'theme2exsel-core' ), $store );
		$wa    = theme2exsel_core_enquiry_whatsapp_url( $text );
		$phone = theme2exsel_core_identity( 'phone' );
		$tel   = preg_replace( '/[^0-9+]/', '', $phone );
		if ( '' === $wa && '' === $tel ) {
			return '';
		}
		$html = '<aside class="t2xc-enquiry__side"><section class="t2xc-enquiry__card"><h3>' . esc_html__( 'Talk to a person now', 'theme2exsel-core' ) . '</h3><div class="t2xc-person__opts">';
		if ( '' !== $wa ) {
			$html .= '<a class="t2xc-person__opt t2xc-person__opt--wa" href="' . esc_url( $wa ) . '" target="_blank" rel="noopener"><span class="t2xc-person__txt"><strong>' . esc_html__( 'Chat on WhatsApp', 'theme2exsel-core' ) . '</strong></span></a>';
		}
		if ( '' !== $tel ) {
			$html .= '<a class="t2xc-person__opt t2xc-person__opt--call" href="' . esc_url( 'tel:' . $tel, array( 'tel' ) ) . '"><span class="t2xc-person__txt"><strong>' . esc_html__( 'Call us', 'theme2exsel-core' ) . '</strong><small>' . esc_html( $phone ) . '</small></span></a>';
		}
		$hours = theme2exsel_core_identity( 'support_hours' );
		if ( '' !== $hours ) {
			$html .= '<p class="t2xc-enquiry__small">' . esc_html( $hours ) . '</p>';
		}
		return $html . '</div></section></aside>';
	}

	/* ------------------------------------------------------------------------------------------
	 * Submission
	 * --------------------------------------------------------------------------------------- */

	/**
	 * Redirect back to the form page with a status.
	 *
	 * @param array $base   Base query args.
	 * @param array $status Status args.
	 */
	function theme2exsel_core_enquiry_back( array $base, array $status ) {
		$page   = isset( $_POST['return_id'] ) ? absint( $_POST['return_id'] ) : 0; // phpcs:ignore WordPress.Security.NonceVerification.Missing -- page id only, published check below.
		$target = $page && 'publish' === get_post_status( $page ) ? (string) get_permalink( $page ) : '';
		$target = '' !== $target ? $target : ( '' !== theme2exsel_core_enquiry_page_url() ? theme2exsel_core_enquiry_page_url() : home_url( '/' ) );
		wp_safe_redirect( add_query_arg( array_merge( array_filter( $base ), $status ), $target ) );
		exit;
	}

	/**
	 * Validated fields of a submission, or null when invalid.
	 *
	 * @param string $intent Intent.
	 * @return array|null
	 */
	function theme2exsel_core_enquiry_fields( $intent ) {
		// phpcs:disable WordPress.Security.NonceVerification.Missing -- the handler verified the nonce.
		$is_quote = 'quote' === $intent;
		$raw_mail = isset( $_POST['email'] ) && is_scalar( $_POST['email'] ) ? sanitize_email( wp_unslash( $_POST['email'] ) ) : '';
		$f        = array(
			'email'    => is_email( $raw_mail ) ? $raw_mail : '',
			'message'  => theme2exsel_core_enquiry_plain_text( 'message', 5000 ),
			'product'  => theme2exsel_core_enquiry_product( isset( $_POST['product_id'] ) ? absint( $_POST['product_id'] ) : 0 ),
			'name'     => theme2exsel_core_enquiry_post_line( 'buyer_name', 100 ),
			'company'  => $is_quote ? theme2exsel_core_enquiry_post_line( 'company', 150 ) : '',
			'phone'    => $is_quote ? (string) preg_replace( '/[^0-9+()\s.xX-]/', '', theme2exsel_core_enquiry_post_line( 'phone', 40 ) ) : '',
			'country'  => $is_quote ? theme2exsel_core_enquiry_post_line( 'country', 60 ) : '',
			'postcode' => $is_quote ? strtoupper( theme2exsel_core_enquiry_post_line( 'postcode', 12 ) ) : '',
			'urgency'  => $is_quote ? theme2exsel_core_enquiry_post_line( 'urgency', 10 ) : '',
			'parts'    => $is_quote ? theme2exsel_core_enquiry_plain_text( 'parts', 5000 ) : '',
			'business' => ! empty( $_POST['business'] ),
			'quantity' => isset( $_POST['quantity'] ) ? min( 999, max( 1, absint( $_POST['quantity'] ) ) ) : 1,
		);
		// phpcs:enable
		if ( '' === $f['email'] ) {
			return null;
		}
		if ( ! $is_quote ) {
			return mb_strlen( $f['message'] ) >= 10 ? $f : null;
		}
		$countries = theme2exsel_core_enquiry_countries();
		$country   = $countries ? isset( $countries[ $f['country'] ] ) : '' !== $f['country'];
		$postcode  = '' === $f['postcode'] || (bool) preg_match( '/^[A-Z0-9][A-Z0-9 -]{1,11}$/', $f['postcode'] );
		// A quote needs a business, a destination, a timing and something to price: the product or a list.
		$ok = '' !== $f['company'] && $country && $postcode && isset( theme2exsel_core_enquiry_urgencies()[ $f['urgency'] ] )
			&& $f['business'] && ( $f['product'] || mb_strlen( $f['parts'] ) >= 3 );
		return $ok ? $f : null;
	}

	/**
	 * Per-visitor limit: four enquiries per ten minutes. Returns false when the limit is reached.
	 *
	 * @return bool
	 */
	function theme2exsel_core_enquiry_rate_ok() {
		$ip    = isset( $_SERVER['REMOTE_ADDR'] ) ? sanitize_text_field( wp_unslash( $_SERVER['REMOTE_ADDR'] ) ) : '';
		$key   = 't2xc_enq_' . ( is_user_logged_in() ? get_current_user_id() : hash( 'sha256', theme2exsel_core_enquiry_rate_subject( $ip ) . wp_salt( 'nonce' ) ) );
		$key   = substr( $key, 0, 160 );
		$count = (int) get_transient( $key );
		if ( $count >= 4 ) {
			return false;
		}
		set_transient( $key, $count + 1, 10 * MINUTE_IN_SECONDS );
		return true;
	}

	/**
	 * The plain-text body for the store.
	 *
	 * @param string $ref    Reference.
	 * @param string $intent Intent.
	 * @param array  $f      Fields.
	 * @param int    $source Source page id.
	 * @return string[]
	 */
	function theme2exsel_core_enquiry_lines( $ref, $intent, $f, $source ) {
		$labels = theme2exsel_core_enquiry_labels();
		$lines  = array(
			/* translators: %s: reference */
			sprintf( __( 'Reference: %s', 'theme2exsel-core' ), $ref ),
			/* translators: %s: enquiry type */
			sprintf( __( 'Enquiry type: %s', 'theme2exsel-core' ), $labels[ $intent ] ),
			/* translators: %s: email address */
			sprintf( __( 'Customer email: %s', 'theme2exsel-core' ), $f['email'] ),
		);
		foreach ( array( __( 'Name', 'theme2exsel-core' ) => $f['name'], __( 'Company', 'theme2exsel-core' ) => $f['company'], __( 'Phone', 'theme2exsel-core' ) => $f['phone'] ) as $label => $value ) {
			if ( '' !== $value ) {
				$lines[] = $label . ': ' . $value;
			}
		}
		$lines[] = is_user_logged_in()
			/* translators: %d: user id */
			? sprintf( __( 'Account ID: %d', 'theme2exsel-core' ), get_current_user_id() )
			: __( 'Account: guest (email address not verified)', 'theme2exsel-core' );
		$page    = $f['product'] ? get_permalink( $f['product']['id'] ) : ( $source && 'publish' === get_post_status( $source ) ? get_permalink( $source ) : '' );
		if ( $page ) {
			/* translators: %s: URL */
			$lines[] = sprintf( __( 'Page: %s', 'theme2exsel-core' ), $page );
		}
		if ( 'quote' === $intent ) {
			$countries = theme2exsel_core_enquiry_countries();
			$country   = $countries[ $f['country'] ] ?? $f['country'];
			/* translators: 1: country, 2: postcode */
			$lines[] = sprintf( __( 'Deliver to: %1$s %2$s', 'theme2exsel-core' ), html_entity_decode( (string) $country, ENT_QUOTES, 'UTF-8' ), $f['postcode'] );
			/* translators: %s: urgency */
			$lines[] = sprintf( __( 'Urgency: %s', 'theme2exsel-core' ), theme2exsel_core_enquiry_urgencies()[ $f['urgency'] ] );
			$lines[] = __( 'Business purchase: confirmed by the buyer', 'theme2exsel-core' );
		}
		if ( $f['product'] ) {
			/* translators: %s: product name */
			$lines[] = sprintf( __( 'Product: %s', 'theme2exsel-core' ), $f['product']['name'] );
			if ( '' !== $f['product']['sku'] ) {
				/* translators: %s: SKU */
				$lines[] = sprintf( __( 'SKU: %s', 'theme2exsel-core' ), $f['product']['sku'] );
			}
			/* translators: %d: quantity */
			$lines[] = sprintf( __( 'Quantity: %d', 'theme2exsel-core' ), $f['quantity'] );
		}
		foreach ( array( 'parts' => __( 'Items and quantities:', 'theme2exsel-core' ), 'message' => __( 'Message:', 'theme2exsel-core' ) ) as $key => $head ) {
			if ( '' !== $f[ $key ] ) {
				$lines[] = '';
				$lines[] = $head;
				$lines[] = $f[ $key ];
			}
		}
		return $lines;
	}

	/**
	 * Store the enquiry as a private record. Body text lives in post meta so post-content filters never alter it.
	 *
	 * @param string $ref    Reference.
	 * @param string $intent Intent.
	 * @param array  $f      Fields.
	 * @param string $body   Plain-text body.
	 * @return int Post id, 0 on failure.
	 */
	function theme2exsel_core_enquiry_store( $ref, $intent, $f, $body ) {
		$labels = theme2exsel_core_enquiry_labels();
		$id     = wp_insert_post(
			array(
				'post_type'   => 't2xc_enquiry',
				'post_status' => 'private',
				// wp_insert_post() and the meta API unslash what they store: slash once here so literal backslashes in
				// the request (backslashes in paths, part numbers) survive storage unchanged (Codex r12 Z20).
				'post_title'  => wp_slash( $ref . ' · ' . $labels[ $intent ] . ( $f['product'] ? ' · ' . $f['product']['name'] : '' ) ),
				'post_author' => get_current_user_id(),
				'meta_input'  => wp_slash( array(
					'_t2xc_ref'        => $ref,
					'_t2xc_intent'     => $intent,
					'_t2xc_email'      => $f['email'],
					'_t2xc_product_id' => $f['product'] ? (int) $f['product']['id'] : 0,
					'_t2xc_body'       => $body,
				) ),
			),
			true
		);
		return is_wp_error( $id ) ? 0 : (int) $id;
	}

	/**
	 * The handler (signed in and guests).
	 */
	function theme2exsel_core_enquiry_submit() {
		// phpcs:disable WordPress.Security.NonceVerification.Missing -- verified below before any state change.
		$intent = isset( $_POST['intent'] ) && is_scalar( $_POST['intent'] ) ? sanitize_key( wp_unslash( $_POST['intent'] ) ) : '';
		$intent = isset( theme2exsel_core_enquiry_labels()[ $intent ] ) ? $intent : '';
		$base   = array(
			'intent'     => 'contact' === $intent ? '' : $intent,
			'product_id' => isset( $_POST['product_id'] ) ? absint( $_POST['product_id'] ) : 0,
			'source_id'  => isset( $_POST['source_id'] ) ? absint( $_POST['source_id'] ) : 0,
		);
		$nonce  = isset( $_POST['t2xc_enquiry_nonce'] ) && is_scalar( $_POST['t2xc_enquiry_nonce'] ) ? sanitize_text_field( wp_unslash( $_POST['t2xc_enquiry_nonce'] ) ) : '';
		if ( '' === $intent || ! wp_verify_nonce( $nonce, 't2xc_enquiry' ) ) {
			theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'invalid' ) );
		}
		if ( ! empty( $_POST['website'] ) ) {
			theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'sent' ) ); // Honeypot: a bot is told it worked.
		}
		// phpcs:enable
		// phpcs:ignore WordPress.Security.NonceVerification.Missing,WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- nonce verified above; read-only spam check.
		if ( function_exists( 'theme2exsel_core_shield_form_ok' ) && ! theme2exsel_core_shield_form_ok( wp_unslash( $_POST ) ) ) {
			theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'error' ) );
		}
		if ( ! is_user_logged_in() && ! theme2exsel_core_get( 'enquiries', 'guests', true ) ) {
			theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'invalid' ) );
		}
		$f = theme2exsel_core_enquiry_fields( $intent );
		if ( null === $f ) {
			theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'invalid' ) );
		}
		if ( ! theme2exsel_core_enquiry_rate_ok() ) {
			theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'rate' ) );
		}
		$ref = theme2exsel_core_enquiry_next_ref();
		if ( '' === $ref ) {
			theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'error' ) );
		}
		$body   = implode( "\n", theme2exsel_core_enquiry_lines( $ref, $intent, $f, $base['source_id'] ) );
		$stored = theme2exsel_core_enquiry_store( $ref, $intent, $f, $body );
		$mailed = theme2exsel_core_enquiry_mail( $ref, $intent, $f, $body );
		if ( ! $stored && ! $mailed ) {
			theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'error' ) );
		}
		/**
		 * An enquiry was accepted. The context carries no email, name, phone or message.
		 *
		 * @param array $context reference, intent, product_id, quantity, guest.
		 */
		do_action(
			'theme2exsel_core_enquiry_sent',
			array(
				'reference'  => $ref,
				'intent'     => $intent,
				'product_id' => $f['product'] ? (int) $f['product']['id'] : 0,
				'quantity'   => $f['product'] ? (int) $f['quantity'] : 0,
				'guest'      => ! is_user_logged_in(),
			)
		);
		theme2exsel_core_enquiry_back( $base, array( 'enquiry_status' => 'sent', 'enquiry_ref' => $ref ) );
	}
	add_action( 'admin_post_t2xc_enquiry', 'theme2exsel_core_enquiry_submit' );
	add_action( 'admin_post_nopriv_t2xc_enquiry', 'theme2exsel_core_enquiry_submit' );

	/**
	 * Email the store (reply-to the customer) and send the customer a receipt. The receipt carries only fixed text,
	 * the reference and the product name, never what the visitor typed, so the form cannot relay messages to a
	 * third party's address.
	 *
	 * @param string $ref    Reference.
	 * @param string $intent Intent.
	 * @param array  $f      Fields.
	 * @param string $body   Plain-text body.
	 * @return bool Whether the store email was accepted for delivery.
	 */
	function theme2exsel_core_enquiry_mail( $ref, $intent, $f, $body ) {
		$to = theme2exsel_core_identity( 'email' );
		if ( '' === $to || ! is_email( $to ) ) {
			return false;
		}
		$store   = theme2exsel_core_identity( 'store_name' );
		$labels  = theme2exsel_core_enquiry_labels();
		$subject = '[' . $store . '] ' . $labels[ $intent ] . ' ' . $ref . ( $f['product'] ? ': ' . $f['product']['name'] : '' );
		$subject = trim( (string) preg_replace( '/[\r\n]+/', ' ', wp_strip_all_tags( $subject ) ) );
		$sent    = wp_mail( $to, $subject, $body, array( 'Reply-To: ' . $f['email'] ) );
		if ( ! $sent ) {
			return false;
		}
		$receipt = array(
			/* translators: 1: enquiry type, 2: store name */
			sprintf( __( 'Thank you. We received your %1$s at %2$s.', 'theme2exsel-core' ), strtolower( $labels[ $intent ] ), $store ),
			/* translators: %s: reference */
			sprintf( __( 'Your reference: %s', 'theme2exsel-core' ), $ref ),
		);
		if ( $f['product'] ) {
			/* translators: 1: quantity, 2: product name */
			$receipt[] = sprintf( __( 'Product: %1$d x %2$s', 'theme2exsel-core' ), $f['quantity'], $f['product']['name'] );
		}
		$receipt[] = '';
		$receipt[] = __( 'A person will reply to this address. If you did not send this request, you can ignore this email.', 'theme2exsel-core' );
		/* translators: 1: store name, 2: reference */
		$receipt_subject = trim( (string) preg_replace( '/[\r\n]+/', ' ', sprintf( __( '%1$s: we received your enquiry %2$s', 'theme2exsel-core' ), $store, $ref ) ) );
		wp_mail( $f['email'], $receipt_subject, implode( "\n", $receipt ), array( 'Reply-To: ' . $to ) );
		return true;
	}

	/* ------------------------------------------------------------------------------------------
	 * Admin: list columns and the read-only detail box
	 * --------------------------------------------------------------------------------------- */

	add_filter(
		'manage_t2xc_enquiry_posts_columns',
		static function ( $columns ) {
			return array(
				'cb'          => $columns['cb'] ?? '',
				'title'       => __( 'Enquiry', 'theme2exsel-core' ),
				't2xc_email'  => __( 'Customer email', 'theme2exsel-core' ),
				't2xc_intent' => __( 'Type', 'theme2exsel-core' ),
				'date'        => __( 'Date', 'theme2exsel-core' ),
			);
		}
	);
	add_action(
		'manage_t2xc_enquiry_posts_custom_column',
		static function ( $column, $post_id ) {
			if ( 't2xc_email' === $column ) {
				$email = (string) get_post_meta( $post_id, '_t2xc_email', true );
				echo '' !== $email ? '<a href="' . esc_url( 'mailto:' . $email, array( 'mailto' ) ) . '">' . esc_html( $email ) . '</a>' : '';
			} elseif ( 't2xc_intent' === $column ) {
				$labels = theme2exsel_core_enquiry_labels();
				$intent = (string) get_post_meta( $post_id, '_t2xc_intent', true );
				echo esc_html( $labels[ $intent ] ?? $intent );
			}
		},
		10,
		2
	);
	add_action(
		'add_meta_boxes_t2xc_enquiry',
		static function () {
			add_meta_box(
				't2xc-enquiryuiry-details',
				__( 'Enquiry details', 'theme2exsel-core' ),
				static function ( $post ) {
					$body  = (string) get_post_meta( $post->ID, '_t2xc_body', true );
					$email = (string) get_post_meta( $post->ID, '_t2xc_email', true );
					echo '<pre class="t2xc-enquiry-body">' . esc_html( $body ) . '</pre>';
					if ( '' !== $email ) {
						$ref = (string) get_post_meta( $post->ID, '_t2xc_ref', true );
						echo '<p><a class="button button-primary" href="' . esc_url( 'mailto:' . $email . '?subject=' . rawurlencode( $ref ), array( 'mailto' ) ) . '">' . esc_html__( 'Reply by email', 'theme2exsel-core' ) . '</a></p>';
					}
				},
				't2xc_enquiry',
				'normal',
				'high'
			);
		}
	);

	/* ------------------------------------------------------------------------------------------
	 * Assets
	 * --------------------------------------------------------------------------------------- */

	/**
	 * Front assets. The script runs on every page because it routes the theme's "ask a person" and quote-list
	 * email links to the enquiry page and opens the WhatsApp / phone choice; it loads only when there is an enquiry
	 * page or a WhatsApp number, or the page holds the form.
	 */
	function theme2exsel_core_enquiry_assets() {
		wp_register_style( 't2xc-enquiryuiries', THEME2EXSEL_CORE_URL . 'assets/enquiries.css', array(), THEME2EXSEL_CORE_VERSION );
		wp_register_script( 't2xc-enquiryuiries', THEME2EXSEL_CORE_URL . 'assets/enquiries.js', array(), THEME2EXSEL_CORE_VERSION, true );
		$page  = theme2exsel_core_enquiry_page_url();
		$wa    = theme2exsel_core_enquiry_whatsapp();
		$phone = theme2exsel_core_identity( 'phone' );
		$mails = array_values(
			array_unique(
				array_filter(
					array(
						strtolower( theme2exsel_core_identity( 'email' ) ),
						function_exists( 'theme2exsel_enquiry_email' ) ? strtolower( (string) theme2exsel_enquiry_email() ) : '',
					)
				)
			)
		);
		$data  = array(
			'page'    => $page,
			'mails'   => $mails,
			'wa'      => '' !== $wa ? 'https://wa.me/' . $wa : '',
			'tel'     => preg_replace( '/[^0-9+]/', '', $phone ),
			'telText' => $phone,
			'store'   => theme2exsel_core_identity( 'store_name' ),
			'i18n'    => array(
				'title'    => __( 'Talk to our team', 'theme2exsel-core' ),
				'lead'     => __( 'Choose how you want to reach us.', 'theme2exsel-core' ),
				'wa'       => __( 'Chat on WhatsApp', 'theme2exsel-core' ),
				'waSub'    => __( 'Message our team', 'theme2exsel-core' ),
				'call'     => __( 'Call us', 'theme2exsel-core' ),
				'write'    => __( 'Prefer to write?', 'theme2exsel-core' ),
				'writeCta' => __( 'Send an enquiry', 'theme2exsel-core' ),
				'close'    => __( 'Close', 'theme2exsel-core' ),
				/* translators: 1: store name, 2: page title, 3: page address */
				'hello'    => __( 'Hello %1$s, I have a question about %2$s (%3$s)', 'theme2exsel-core' ),
				'thisPage' => __( 'this page', 'theme2exsel-core' ),
			),
		);
		wp_add_inline_script( 't2xc-enquiryuiries', 'window.t2xc=window.t2xc||{};window.t2xc.enquiry=' . wp_json_encode( $data ) . ';', 'before' );
		if ( '' !== $page || '' !== $wa || ( is_singular() && theme2exsel_core_enquiry_post_has_form( get_queried_object() ) ) ) {
			wp_enqueue_style( 't2xc-enquiryuiries' );
			wp_enqueue_script( 't2xc-enquiryuiries' );
		}
	}
	add_action( 'wp_enqueue_scripts', 'theme2exsel_core_enquiry_assets' );

	add_action(
		'admin_enqueue_scripts',
		static function () {
			$screen = function_exists( 'get_current_screen' ) ? get_current_screen() : null;
			if ( $screen && 't2xc_enquiry' === $screen->post_type ) {
				wp_enqueue_style( 'theme2exsel-core-admin', THEME2EXSEL_CORE_URL . 'assets/core.css', array(), THEME2EXSEL_CORE_VERSION );
			}
		}
	);
}
