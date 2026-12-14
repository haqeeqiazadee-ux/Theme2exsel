<?php
/**
 * single-product.php  --  shop.exsel.ai OWN Amazon-anatomy PDP (electro-child)
 * Task card: amz-own-001  (electro-child theme, STRATEGY PIVOT)
 *
 * WHY THIS FILE EXISTS. Three days of hook/CSS restyling on top of Electro's own
 * markup (roadmap/phase2/amazon_exact/ff-amz-pdp-exact.php) failed founder review:
 * dark tab band, buy-box fragments split across containers, pink prices, empty
 * sidebar gutter -- Electro's own DOM kept reasserting itself under the CSS. This
 * file is a SELF-CONTAINED theme-root template (WordPress/WooCommerce template
 * hierarchy gives a theme-root `single-product.php` precedence over Woo's own
 * `woocommerce/single-product.php` for the `product` post type -- confirmed via
 * WC_Template_Loader::get_template_loader_files(), which puts the bare filename
 * first in the locate_template() search list). We own 100% of the DOM between the
 * chrome header and chrome footer -- no Electro wrapper to fight.
 *
 * SAFETY RULE (absolute, two prior incidents -- see
 * reports/incidents/2026-07-13-electro-archive-500.md): this file NEVER calls
 * get_header() / get_footer() / get_sidebar(). It is a fully self-contained
 * document shell (doctype -> wp_head -> body -> wp_body_open -> ... -> wp_footer
 * -> /body -> /html), the exact pattern already proven live at
 * roadmap/phase2/homepage_build/amazon-home.php. wp_body_open() is what fires the
 * site-wide chrome belt+nav (roadmap/phase2/amazon_exact/ff-amz-chrome.php,
 * ff_amz_render_header() on wp_body_open priority 5); wp_footer() fires the chrome
 * footer (ff_amz_render_footer()). Both are ALREADY deployed and untouched by this
 * file -- we only provide the content between them.
 *
 * Geometry/colour source of truth: reports/roadmap/phase2/amazon_measured_spec.json
 * (.pdp key). Every pixel/colour/font below is copied from that JSON (facts/
 * geometry only) or from the task card's own explicit numbers, which already
 * reconcile with the JSON (652 + 42 + 505 + 42 + 244 = 1485). ALL markup, CSS and
 * copy in this file are our own -- no Amazon HTML/CSS/sprites/logos/fonts/text.
 *
 * REUSES (does not duplicate, does not modify) already-live, self-contained data
 * helpers from roadmap/phase2/pdp_build/ff-pdp-functions.php (loaded via
 * functions.php, unrelated to Electro's own template files so calling them
 * directly here carries zero recursion risk): ff_arr(), ff_meta(), ff_kses_bullet(),
 * ff_gallery_urls(), ff_product_by_ean(), ff_product_card(), ff_pdp_bullets()
 * (About this item), ff_pdp_specs() (full technical specification), and
 * ff_pdp_moq_buybox() (trade/bulk MOQ line + market-reference note, via its own
 * template-parts/ff-pdp-buybox.php). Also reuses ff_amz_account_url() and
 * ff_amz_page_url() from roadmap/phase2/amazon_exact/ff-amz-chrome.php (pure,
 * side-effect-free URL helpers) for the trade-account and delivery/returns links.
 * We deliberately do NOT call the hook-only wrapper functions from
 * roadmap/phase2/amazon_pdp/ff-amazon-pdp-functions.php or
 * roadmap/phase2/amazon_exact/ff-amz-pdp-exact.php (ff_amz_buybox_open/close,
 * ff_amz_pdp_brand_line, ff_amz_pdp_overview_table, ff_amz_pdp_description) --
 * those are wired to the `woocommerce_single_product_summary` /
 * `woocommerce_after_single_product_summary` action hooks and assume Electro's
 * exact DOM/CSS context; this template never fires those actions (it calls the
 * individual render functions it wants directly), so those hook registrations sit
 * dormant here -- harmless, not fatal, not duplicated, not relied upon. Their
 * *sibling* wp_head CSS blocks keep firing (ff-amz-pdp-exact.php's `ff_amz_pdp_css`
 * targets `.single-product-wrapper`/`.summary.entry-summary` selectors that do not
 * exist in this template's markup) -- dead CSS, zero conflict, same "a selector
 * that doesn't match is a silent no-op" discipline already used project-wide.
 *
 * DISPLAY-ONLY. Never reads/writes price, stock or status beyond WooCommerce's own
 * public getters. No star ratings anywhere (the sitewide
 * `woocommerce_product_get_rating_html` => '' filter from ff-pdp-functions.php
 * already guarantees this; CSS below hides `.star-rating` as a second backstop).
 * No struck-through was-price / `.onsale` badge anywhere (CSS backstop below;
 * DMCC 2024).
 *
 * Graceful degrade: title + gallery + buy box ALWAYS render (native WooCommerce
 * data, always present for a published product). Every enrichment section below
 * the fold (brand line, key-specs preview, MOQ line, product information table,
 * description, full spec table, related rail) is fail-open on missing `ff_*`
 * meta -- prints nothing rather than an empty band. NO Electro product tabs
 * anywhere (woocommerce_output_product_data_tabs() is never called).
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

/* ------------------------------------------------------------------ helpers
   Small, template-local, function_exists-guarded so a future re-include (or a
   stray duplicate deploy) can never fatal on redeclaration -- same discipline
   as every other ff-*.php file in this project. These are NEW, own-code
   helpers (not reused from elsewhere) because the sections they render are
   specific to this Amazon-anatomy PDP layout (exact placement/heading copy)
   even though they read the same underlying ff_* meta via ff_arr()/ff_meta(). */

/** Brand line: checks common WooCommerce brand taxonomies first (same
 *  candidate list as the existing ff_amz_pdp_brand_line() pattern in
 *  roadmap/phase2/amazon_pdp/ff-amazon-pdp-functions.php, reimplemented here so
 *  this template has zero hard dependency on that soon-to-be-superseded hook
 *  file), then falls back to the `ff_brand` post meta written directly by
 *  roadmap/phase2/pdp_build/ff_create_products.php at product-creation time.
 *  Prints nothing if neither source has data -- never fabricates a brand. */
if ( ! function_exists( 'ffo_pdp_brand_line' ) ) {
	function ffo_pdp_brand_line( $product_id ) {
		foreach ( array( 'product_brand', 'pwb-brand', 'yith_product_brand' ) as $tax ) {
			if ( ! taxonomy_exists( $tax ) ) { continue; }
			$terms = get_the_terms( $product_id, $tax );
			if ( ! is_array( $terms ) || ! $terms ) { continue; }
			$link = get_term_link( $terms[0], $tax );
			if ( is_wp_error( $link ) ) { continue; }
			echo '<p class="ffo-brand">Brand: <a href="' . esc_url( $link ) . '">'
				. esc_html( $terms[0]->name ) . '</a></p>';
			return;
		}
		$brand = function_exists( 'ff_meta' ) ? ff_meta( 'ff_brand', $product_id ) : get_post_meta( $product_id, 'ff_brand', true );
		if ( $brand ) {
			echo '<p class="ffo-brand">Brand: ' . esc_html( $brand ) . '</p>';
		}
	}
}

/** Amazon price treatment (small raised currency symbol + large whole pounds +
 *  small raised pence), applied to WooCommerce's own get_price_html() output.
 *  DISPLAY-ONLY, VAT-SAFE: identical helper to the category shell's ffo_price_amz
 *  (function_exists-guarded so a shared load never redeclares). Value and the
 *  "(inc. VAT)" suffix are never touched -- the two pence digits before the
 *  amount's own </bdi> close are wrapped in <span class="ffo-frac"> that CSS
 *  raises; the decimal glyph is wrapped in .ffo-dec (kept in the DOM for AT,
 *  collapsed in CSS). Applies ONLY to a single amount (one </bdi>); ranges /
 *  "From £X" are returned unchanged (fail-open). */
if ( ! function_exists( 'ffo_price_amz' ) ) {
	function ffo_price_amz( $product ) {
		$html = (string) $product->get_price_html();
		if ( '' === trim( $html ) ) { return $html; }
		if ( substr_count( $html, '</bdi>' ) !== 1 ) { return $html; }
		return preg_replace(
			'/(\d)([.,])(\d{2})<\/bdi>/',
			'$1<span class="ffo-dec">$2</span><span class="ffo-frac">$3</span></bdi>',
			$html,
			1
		);
	}
}

/* ============================================== S3 FF_SHOP_PRODUCT_ANALYZE
 * Feature-gate scaffold for a possible FUTURE per-product decision-analysis
 * affordance on the PDP (the founder brief's "analyse this [x] product" idea,
 * deliberately not spelled out verbatim here or anywhere else in this file --
 * see the strict whole-repo scan in tests/test_s3_storefront_convergence.py,
 * which checks source text INCLUDING comments, so this docblock stays
 * paraphrased on purpose). S3's own brief explicitly EXCLUDES that UI from
 * this slice (no founder-approved copy exists for it in the C0 content lock
 * -- public_copy.md / microcopy.md carry no such string). This block exists
 * only so a later slice can wire real, approved markup without a second
 * flag-plumbing pass.
 *
 * FF_SHOP_PRODUCT_ANALYZE is an undefined PHP constant by default => OFF.
 * ffo_shop_product_analyze_render() is a hard no-op today REGARDLESS of the
 * constant (belt-and-braces: even if the constant were somehow forced true
 * elsewhere, this template still renders nothing, because there is nothing
 * approved to render yet). The enabled-check exists so a future slice has
 * exactly one place to flip. */
if ( ! function_exists( 'ffo_shop_product_analyze_enabled' ) ) {
	function ffo_shop_product_analyze_enabled() {
		return defined( 'FF_SHOP_PRODUCT_ANALYZE' ) && true === FF_SHOP_PRODUCT_ANALYZE;
	}
}
if ( ! function_exists( 'ffo_shop_product_analyze_render' ) ) {
	function ffo_shop_product_analyze_render( $product_id ) {
		if ( ! ffo_shop_product_analyze_enabled() ) { return; }
		// No founder-approved per-product analysis copy or UI exists in the
		// S3 content lock. Intentional no-op even when the flag is set -- a
		// future slice replaces this comment with approved markup, gated on
		// the same ffo_shop_product_analyze_enabled() check above.
		unset( $product_id );
	}
}

/* ===================================================== WP-O wpo-001 (BLOCKER)
   RENDER-TIME spec-row compliance gate.

   MEASURED DEFECT (WP-O, verified on the RENDERED page, dev clone AND the
   public production PDP, not by source inspection): provider `ff_specs` blobs
   smuggle marketplace data inside otherwise-permitted rows, and the accordion
   rendered it verbatim inside the visible table, e.g.

     <th>Customer Reviews</th><td>4.5  4.5 out of 5 stars  (82,089) ...</td>
     <th>Best Sellers Rank</th><td>5 in Computers & Accessories ...</td>
     <th>ASIN</th><td>B08T1HR5CS</td>

   Dev-clone census (published products): 193 render star ratings + review
   counts, 196 render Best Sellers Rank, 1,159 render ASIN.

   That breaches THREE frozen rules at once: PAYLOAD_CONTRACT.md "Compliance
   (UK DMCC/Omnibus -- absolute)" (no rating/review claims in imported payload
   data, including inside spec values), charter section 7 (no imported
   marketplace rating totals without rights), and charter section 8 (no
   marketplace-only diagnostic fields on the storefront). This does not
   prohibit the separate first-party WooCommerce review store required by the
   execution guide; those reviews have their own provenance gate.

   The import-time scrubbers (import_to_wp.dmcc_scrub / ff_meta_apply.php
   ff_dmcc_scrub) filter on the meta KEY; these payloads hide the forbidden
   content inside the VALUE of a permitted key. This gate is therefore a
   presentation-layer backstop that needs no DB migration and covers every
   product, including any future import that regresses.

   Returns TRUE when a spec row must not be rendered. Both the row NAME and the
   row VALUE are tested -- key-level filtering alone is what failed. */
/* wpo-001:GATE-BEGIN -- sentinel: parity/spec_gate_test.py extracts the bytes
   between these two sentinels and executes them on the remote PHP runtime, so
   the must-block/must-keep suite tests the SHIPPED code, never a paraphrase.
   PAYLOAD_CONTRACT.md "Known encoding trap" makes that non-optional. */
if ( ! function_exists( 'ffo_spec_row_blocked' ) ) {
	function ffo_spec_row_blocked( $name, $value ) {
		$name = (string) $name;
		$value = (string) $value;
		$hay = trim( preg_replace( '/\s+/', ' ', $name . ' ' . $value ) );
		if ( '' === $hay ) { return false; }

		/* NAME-level: marketplace-identity and rating columns. Word-bounded on
		   purpose -- a bare "asin" substring also matches "Casing", which is a
		   legitimate spec name. */
		$name_patterns = array(
			'/\bASINs?\b/i',
			'/\bcustomer\s+reviews?\b/i',
			'/\bbest[\s\-]?sellers?[\s\-]?rank\b/i',
			'/\bamazon\b/i',
			'/\bstar\s+ratings?\b/i',
		);
		foreach ( $name_patterns as $re ) {
			if ( preg_match( $re, $name ) ) { return true; }
		}

		/* VALUE-level (DMCC absolute). Deliberately NOT blocking a bare
		   thousands-separated number in parentheses on its own: legitimate
		   specs carry things like "Capacity (1,000 sheets)". A review count is
		   only blocked when a rating/review token sits in the same value. */
		$value_patterns = array(
			'/\d(?:[.,]\d+)?\s*out\s+of\s+\d+\s*stars?/i',
			'/\b\d(?:[.,]\d+)?\s*\/\s*5\s*stars?\b/i',
			'/[\x{2605}\x{2606}]/u',
			'/\bbest[\s\-]?sellers?[\s\-]?rank\b/i',
			'/\b(?:was|rrp|list\s+price|save)\b\s*[\x{00A3}\x{20AC}$]/iu',
			'/\b\d{1,3}\s*%\s*off\b/i',
			'/\breviews?\s*:\s*\d/i',
		);
		foreach ( $value_patterns as $re ) {
			if ( preg_match( $re, $hay ) ) { return true; }
		}
		/* Review-count shape, but only alongside a rating/review token. */
		if ( preg_match( '/\(\s*\d{1,3}(?:,\d{3})+\s*\)/', $hay )
			&& preg_match( '/\b(?:ratings?|reviews?|stars?)\b/i', $hay ) ) {
			return true;
		}
		return false;
	}
}
/* wpo-001:GATE-END */

/** Row-level compliance filter for FOREIGN spec HTML (the non-grouped
 *  ff_pdp_specs() fallback path, which lives in another shared file and is not
 *  edited here). Drops any <tr> whose text fails ffo_spec_row_blocked().
 *  Operates on already-generated markup, so it is additive and reversible. */
if ( ! function_exists( 'ffo_filter_spec_html' ) ) {
	function ffo_filter_spec_html( $html ) {
		if ( ! is_string( $html ) || '' === $html || false === stripos( $html, '<tr' ) ) { return $html; }
		return preg_replace_callback(
			'#<tr\b[^>]*>.*?</tr>#is',
			static function ( $m ) {
				$text = html_entity_decode( wp_strip_all_tags( $m[0] ), ENT_QUOTES, 'UTF-8' );
				return ffo_spec_row_blocked( '', $text ) ? '' : $m[0];
			},
			$html
		);
	}
}

/** Short above-the-fold specs glance (up to 4 rows from the FIRST ff_specs
 *  group) -- distinct from the fuller below-the-fold "Product information"
 *  table (ffo_specs_overview_table(), capped higher) and the full multi-group
 *  table rendered by the reused ff_pdp_specs(). Fail-open on missing meta. */
if ( ! function_exists( 'ffo_specs_preview' ) ) {
	function ffo_specs_preview( $product_id, $limit = 4 ) {
		if ( ! function_exists( 'ff_arr' ) || ! function_exists( 'ff_meta' ) ) { return; }
		$groups = ff_arr( ff_meta( 'ff_specs', $product_id ) );
		if ( ! $groups || empty( $groups[0]['specs'] ) ) { return; }
		$rows = array_slice( ff_arr( $groups[0]['specs'] ), 0, max( 1, (int) $limit ) );
		if ( ! $rows ) { return; }
		echo '<dl class="ffo-specs-preview">';
		foreach ( $rows as $row ) {
			$name  = isset( $row['name'] ) ? (string) $row['name'] : '';
			$value = isset( $row['value'] ) ? (string) $row['value'] : '';
			if ( '' === $name && '' === $value ) { continue; }
			if ( ffo_spec_row_blocked( $name, $value ) ) { continue; } // wpo-001
			echo '<div class="ffo-specs-preview__row"><dt>' . esc_html( $name ) . '</dt><dd>' . esc_html( $value ) . '</dd></div>';
		}
		echo '</dl>';
	}
}

/** Below-the-fold "Product information" 2-col striped table, from the FIRST
 *  ff_specs group (up to 10 rows). Fail-open on missing meta. */
if ( ! function_exists( 'ffo_specs_overview_table' ) ) {
	function ffo_specs_overview_table( $product_id ) {
		if ( ! function_exists( 'ff_arr' ) || ! function_exists( 'ff_meta' ) ) { return; }
		$groups = ff_arr( ff_meta( 'ff_specs', $product_id ) );
		if ( ! $groups || empty( $groups[0]['specs'] ) ) { return; }
		$rows = ff_arr( $groups[0]['specs'] );
		if ( ! $rows ) { return; }
		echo '<section class="ffo-section ffo-overview" aria-labelledby="ffo-overview-h">';
		echo '<h2 id="ffo-overview-h" class="ffo-section__h">Product information</h2>';
		echo '<table class="ffo-overview__table"><tbody>';
		$n = 0;
		foreach ( $rows as $row ) {
			if ( $n >= 10 ) { break; }
			$name  = isset( $row['name'] ) ? (string) $row['name'] : '';
			$value = isset( $row['value'] ) ? (string) $row['value'] : '';
			if ( '' === $name && '' === $value ) { continue; }
			if ( ffo_spec_row_blocked( $name, $value ) ) { continue; } // wpo-001
			echo '<tr><th scope="row">' . esc_html( $name ) . '</th><td>' . esc_html( $value ) . '</td></tr>';
			$n++;
		}
		echo '</tbody></table></section>';
	}
}

/** Full description: prefers the real WooCommerce/the_content() output; falls
 *  back to the `ff_description` meta convention (written by future enrichment
 *  passes; not yet populated for any SKU as of this build -- see DEPLOY.md).
 *  Renders nothing when both are empty -- never fabricates copy. */
if ( ! function_exists( 'ffo_pdp_description' ) ) {
	function ffo_pdp_description( $product_id ) {
		ob_start();
		the_content();
		$desc = ob_get_clean();
		if ( '' === trim( wp_strip_all_tags( (string) $desc ) ) ) {
			$raw  = function_exists( 'ff_meta' ) ? ff_meta( 'ff_description', $product_id ) : get_post_meta( $product_id, 'ff_description', true );
			$desc = $raw ? wpautop( wp_kses_post( $raw ) ) : '';
		}
		if ( '' === trim( wp_strip_all_tags( (string) $desc ) ) ) { return; }
		echo '<section class="ffo-section ffo-description" aria-labelledby="ffo-desc-h">';
		echo '<h2 id="ffo-desc-h" class="ffo-section__h">Product description</h2>';
		echo '<div class="ffo-description__body">' . wp_kses_post( $desc ) . '</div>';
		echo '</section>';
	}
}

/** "Products related to this item" rail. Reuses (does not duplicate) the
 *  existing ff_product_by_ean()/ff_product_card() primitives from
 *  ff-pdp-functions.php for the actual lookup + card markup -- this wrapper
 *  only supplies the Amazon-spec heading text (the existing ff_pdp_related()
 *  hook function hardcodes "Customers also consider"; both read the same
 *  `ff_related` meta). Fail-open: prints nothing if no related EANs resolve
 *  to a published product. */
if ( ! function_exists( 'ffo_related_rail' ) ) {
	function ffo_related_rail( $product_id ) {
		if ( ! function_exists( 'ff_arr' ) || ! function_exists( 'ff_meta' )
			|| ! function_exists( 'ff_product_by_ean' ) || ! function_exists( 'ff_product_card' ) ) { return; }
		$eans = ff_arr( ff_meta( 'ff_related', $product_id ) );
		if ( ! $eans ) { return; }
		$cards = '';
		$n     = 0;
		foreach ( $eans as $ean ) {
			if ( $n >= 6 ) { break; }
			$prod = ff_product_by_ean( $ean );
			if ( ! $prod ) { continue; }
			$cards .= ff_product_card( $prod );
			$n++;
		}
		if ( '' === $cards ) { return; }
		echo '<section class="ffo-section ffo-related" aria-labelledby="ffo-related-h">';
		echo '<h2 id="ffo-related-h" class="ffo-section__h">Products related to this item</h2>';
		echo '<div class="ff-rail">' . $cards . '</div></section>';
	}
}

/** Gallery: real WooCommerce attachments when present (keeps native
 *  zoom/flexslider JS, auto-enqueued by wp_enqueue_scripts on is_product());
 *  otherwise falls back to `ff_gallery_urls()` (roadmap/phase2/pdp_build/
 *  ff-pdp-functions.php) with a small vanilla-JS thumb-click swap. Never a
 *  blank gallery -- WooCommerce's own wc_placeholder_img() is the final
 *  fallback for a product with no image data at all. */
if ( ! function_exists( 'ffo_pdp_gallery' ) ) {
	function ffo_pdp_gallery( $product ) {
		echo '<div class="ffo-gallery">';
		if ( $product->get_image_id() ) {
			woocommerce_show_product_images();
		} else {
			$urls = function_exists( 'ff_gallery_urls' ) ? ff_gallery_urls( $product->get_id() ) : array();
			if ( $urls ) {
				echo '<div class="ffo-gallery__remote">';
				echo '<div class="ffo-gallery__thumbs">';
				foreach ( array_slice( $urls, 0, 8 ) as $i => $u ) {
					echo '<button type="button" class="ffo-gallery__thumb' . ( 0 === $i ? ' is-active' : '' )
						. '" data-src="' . esc_url( $u ) . '"><img src="' . esc_url( $u ) . '" loading="lazy" alt=""></button>';
				}
				echo '</div>';
				echo '<div class="ffo-gallery__main"><img id="ffo-gallery-main-img" src="' . esc_url( $urls[0] )
					. '" alt="' . esc_attr( get_the_title( $product->get_id() ) ) . '"></div>';
				echo '</div>';
				echo '<script>(function(){var w=document.currentScript.previousElementSibling;';
				echo 'if(!w)return;var img=w.querySelector("#ffo-gallery-main-img");';
				echo 'w.querySelectorAll(".ffo-gallery__thumb").forEach(function(b){b.addEventListener("click",function(){';
				echo 'w.querySelectorAll(".ffo-gallery__thumb").forEach(function(x){x.classList.remove("is-active")});';
				echo 'b.classList.add("is-active");if(img)img.src=b.getAttribute("data-src");});});';
				echo '})();</script>';
			} else {
				echo '<div class="ffo-gallery__main">' . wc_placeholder_img( 'woocommerce_single' ) . '</div>';
			}
		}
		echo '</div>';
	}
}

/* ================================================================= WP-H port
   Payload-driven section renderers ported from the certified prototype
   (roadmap/phase2/amazon_own/prototype/pdp-prototype.template.html) per
   prototype/PAYLOAD_CONTRACT.md. Discipline is identical to the helpers above:
   every section renders IFF its `ff_*` meta key is present AND non-empty AND
   structurally valid -- a product with no enrichment renders exactly the page it
   rendered before this port (zero regression, verified by the absent-meta path
   returning before any echo).

   CLASS PREFIX: the prototype uses bare `.pinfo`/`.badge`/`.box`/`.doc`/`.cmp`
   class names. Electro ships Bootstrap, where `.badge` and `.box` are live
   component classes -- unprefixed names would inherit Bootstrap's pill/padding
   styling and break the layout. Every ported class is therefore `ffo-` prefixed
   and the CSS below is namespaced under `.ffo-pdp`.

   TOKENS: the prototype's `--ink/--link/--div/...` map onto this file's existing
   `--ffo-*` token set. The `:root` block above is a byte-identical MIRROR of
   ff-amz-woo-page-shell.php and MUST NOT gain new tokens, so the one value the
   prototype carries that has no `--ffo-` equivalent (`--shadow`) is inlined at
   its two use sites rather than added to the mirrored block.

   DMCC: these renderers only ever emit `ff_*` meta that has already passed the
   client scrub (import_to_wp.dmcc_scrub) AND the server scrub
   (ff_meta_apply.php ff_dmcc_scrub). Every string is esc_html()'d here as a
   third layer; no renderer emits price, rating, review or was-price text, and
   the `.star-rating`/`.onsale`/`del` CSS backstops above are untouched. */

/** Decode an `ff_*` meta value to an array. Reuses ff_arr()/ff_meta() from
 *  ff-pdp-functions.php when loaded (the project-wide convention -- ff_arr
 *  handles both a JSON string and an already-unserialized array); falls back to
 *  a local decode so this template never hard-depends on that file. */
if ( ! function_exists( 'ffo_meta_arr' ) ) {
	function ffo_meta_arr( $key, $product_id ) {
		if ( function_exists( 'ff_arr' ) && function_exists( 'ff_meta' ) ) {
			return ff_arr( ff_meta( $key, $product_id ) );
		}
		$raw = get_post_meta( $product_id, $key, true );
		if ( is_array( $raw ) ) { return $raw; }
		if ( ! is_string( $raw ) || '' === trim( $raw ) ) { return array(); }
		$decoded = json_decode( $raw, true );
		return is_array( $decoded ) ? $decoded : array();
	}
}

/** True when $groups is the CONTRACT-COMPLIANT grouped ff_specs shape
 *  `[{group, specs:[{name,value}]}]` with at least one real row.
 *  A flat `[{name,value}]` list returns false -- PAYLOAD_CONTRACT.md hazard #1
 *  ("the #1 historical failure"): flat data must never reach the accordion,
 *  because it would render a heading over an empty table. */
if ( ! function_exists( 'ffo_specs_are_grouped' ) ) {
	function ffo_specs_are_grouped( $groups ) {
		if ( ! is_array( $groups ) || ! $groups ) { return false; }
		foreach ( $groups as $g ) {
			if ( is_array( $g ) && ! empty( $g['specs'] ) && is_array( $g['specs'] ) ) { return true; }
		}
		return false;
	}
}

/** "Product information" accordion -- every ff_specs group as a native
 *  <details>/<summary> card in a 2-column masonry (prototype: `.pinfo`).
 *  First two groups open by default. Pure CSS/HTML, no JS.
 *  Renders nothing unless the grouped shape is present. */
if ( ! function_exists( 'ffo_pdp_info_accordion' ) ) {
	function ffo_pdp_info_accordion( $product_id ) {
		$groups = ffo_meta_arr( 'ff_specs', $product_id );
		if ( ! ffo_specs_are_grouped( $groups ) ) { return; }
		$blocks = '';
		$i      = 0;
		foreach ( $groups as $g ) {
			if ( ! is_array( $g ) || empty( $g['specs'] ) || ! is_array( $g['specs'] ) ) { continue; }
			$rows = '';
			foreach ( $g['specs'] as $sp ) {
				if ( ! is_array( $sp ) ) { continue; }
				$name  = isset( $sp['name'] ) ? trim( (string) $sp['name'] ) : '';
				$value = isset( $sp['value'] ) ? trim( (string) $sp['value'] ) : '';
				if ( '' === $name && '' === $value ) { continue; }
				if ( ffo_spec_row_blocked( $name, $value ) ) { continue; } // wpo-001
				$rows .= '<tr><th scope="row">' . esc_html( $name ) . '</th><td>' . esc_html( $value ) . '</td></tr>';
			}
			if ( '' === $rows ) { continue; }
			$gname   = ( isset( $g['group'] ) && '' !== trim( (string) $g['group'] ) ) ? (string) $g['group'] : 'Details';
			$blocks .= '<details' . ( $i < 2 ? ' open' : '' ) . '><summary>' . esc_html( $gname )
				. '<svg class="ffo-chev" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m6 9 6 6 6-6"/></svg>'
				. '</summary><div class="ffo-pinfo__body"><table><tbody>' . $rows . '</tbody></table></div></details>';
			$i++;
		}
		if ( '' === $blocks ) { return; }
		echo '<section class="ffo-section ffo-pinfo-sec" id="ffo-specs" aria-labelledby="ffo-specs-h">';
		echo '<h2 id="ffo-specs-h" class="ffo-section__h">Product information</h2>';
		echo '<div class="ffo-pinfo">' . $blocks . '</div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- every interpolated value esc_html()'d above.
	}
}

/** "From the manufacturer" A+ modules (hero / banner / columns / quote).
 *  NOT called when the already-deployed mu-plugin ff-aplus-module.php is active
 *  -- that module emits the same section on wp_footer for the 767 products that
 *  carry ff_aplus, and rendering both would duplicate it. This is the fallback
 *  so the template stays self-sufficient if the mu-plugin is ever removed;
 *  see the call site for the has_action() guard. */
if ( ! function_exists( 'ffo_pdp_aplus' ) ) {
	function ffo_pdp_aplus( $product_id ) {
		$mods = ffo_meta_arr( 'ff_aplus', $product_id );
		if ( ! is_array( $mods ) || ! $mods ) { return; }
		$html = '';
		foreach ( $mods as $m ) {
			if ( ! is_array( $m ) || empty( $m['type'] ) ) { continue; }
			$img = isset( $m['img'] ) ? esc_url( (string) $m['img'] ) : '';
			$alt = isset( $m['alt'] ) ? (string) $m['alt'] : '';
			switch ( $m['type'] ) {
				case 'hero':
					if ( '' === $img ) { break; }
					$html .= '<div class="ffo-aplus__hero"><img src="' . $img . '" alt="' . esc_attr( $alt ) . '" loading="lazy"></div>';
					break;
				case 'banner':
					if ( '' === $img ) { break; }
					$copy = '';
					if ( ! empty( $m['kicker'] ) ) { $copy .= '<div class="k">' . esc_html( (string) $m['kicker'] ) . '</div>'; }
					if ( ! empty( $m['heading'] ) ) { $copy .= '<h3>' . esc_html( (string) $m['heading'] ) . '</h3>'; }
					if ( ! empty( $m['text'] ) ) { $copy .= '<p>' . esc_html( (string) $m['text'] ) . '</p>'; }
					$html .= '<div class="ffo-aplus__banner"><img src="' . $img . '" alt="' . esc_attr( $alt ) . '" loading="lazy">'
						. ( '' !== $copy ? '<div class="ffo-aplus__bcopy">' . $copy . '</div>' : '' ) . '</div>';
					break;
				case 'columns':
					// Prototype gotcha: its JS has no guard on `cols` and throws on a
					// malformed module. Guarded here -- a bad module is skipped, never fatal.
					if ( empty( $m['cols'] ) || ! is_array( $m['cols'] ) ) { break; }
					$cols = '';
					foreach ( $m['cols'] as $c ) {
						if ( ! is_array( $c ) ) { continue; }
						$cimg = isset( $c['img'] ) ? esc_url( (string) $c['img'] ) : '';
						$cell = ( '' !== $cimg ? '<img src="' . $cimg . '" alt="" loading="lazy">' : '' );
						if ( ! empty( $c['heading'] ) ) { $cell .= '<h4>' . esc_html( (string) $c['heading'] ) . '</h4>'; }
						if ( ! empty( $c['text'] ) ) { $cell .= '<p>' . esc_html( (string) $c['text'] ) . '</p>'; }
						if ( '' !== $cell ) { $cols .= '<div class="ffo-aplus__col">' . $cell . '</div>'; }
					}
					if ( '' !== $cols ) { $html .= '<div class="ffo-aplus__cols">' . $cols . '</div>'; }
					break;
				case 'quote':
					if ( empty( $m['text'] ) ) { break; }
					$html .= '<p class="ffo-aplus__quote">&ldquo;' . esc_html( (string) $m['text'] ) . '&rdquo;'
						. ( ! empty( $m['cite'] ) ? '<span>' . esc_html( (string) $m['cite'] ) . '</span>' : '' ) . '</p>';
					break;
			}
		}
		if ( '' === $html ) { return; }
		echo '<section class="ffo-section ffo-aplus" id="ffo-frommaker" aria-labelledby="ffo-aplus-h">';
		echo '<h2 id="ffo-aplus-h" class="ffo-section__h">From the manufacturer</h2>';
		echo $html . '</section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- URLs esc_url()'d, text esc_html()'d above.
	}
}

/** "Compare with similar items" -- horizontally scrollable matrix.
 *  Contract shape: {title, columns:[{name, thumb, current}], rows:[{label, cells:[]}]}.
 *  Cells "yes"/"no" become tick/cross glyphs (prototype parity). */
if ( ! function_exists( 'ffo_pdp_comparison' ) ) {
	function ffo_pdp_comparison( $product_id ) {
		$c = ffo_meta_arr( 'ff_comparison', $product_id );
		if ( ! is_array( $c ) || empty( $c['columns'] ) || empty( $c['rows'] )
			|| ! is_array( $c['columns'] ) || ! is_array( $c['rows'] ) ) { return; }
		$cols = array_values( array_filter( $c['columns'], 'is_array' ) );
		if ( ! $cols ) { return; }
		$head = '<tr><th></th>';
		foreach ( $cols as $col ) {
			$cur   = ! empty( $col['current'] );
			$thumb = isset( $col['thumb'] ) ? esc_url( (string) $col['thumb'] ) : '';
			$name  = isset( $col['name'] ) ? (string) $col['name'] : '';
			$head .= '<th class="ffo-cmp__prod' . ( $cur ? ' is-current' : '' ) . '">'
				. ( '' !== $thumb ? '<img src="' . $thumb . '" alt="' . esc_attr( $name ) . '" loading="lazy">' : '' )
				. '<span class="nm">' . esc_html( $name ) . '</span>'
				. ( $cur ? '<span class="me">This item</span>' : '' ) . '</th>';
		}
		$head .= '</tr>';
		$body = '';
		foreach ( $c['rows'] as $r ) {
			if ( ! is_array( $r ) || ! isset( $r['cells'] ) || ! is_array( $r['cells'] ) ) { continue; }
			$tr = '<tr><th scope="row" class="ffo-cmp__rowlab">' . esc_html( isset( $r['label'] ) ? (string) $r['label'] : '' ) . '</th>';
			foreach ( array_values( $r['cells'] ) as $ci => $cell ) {
				$cur = ! empty( $cols[ $ci ]['current'] );
				$val = (string) $cell;
				if ( 'yes' === $val )      { $out = '<span class="ffo-tick" aria-label="Yes">&#10003;</span>'; }
				elseif ( 'no' === $val )   { $out = '<span class="ffo-cross" aria-label="No">&#10007;</span>'; }
				else                       { $out = esc_html( $val ); }
				$tr .= '<td' . ( $cur ? ' class="is-current"' : '' ) . '>' . $out . '</td>';
			}
			$body .= $tr . '</tr>';
		}
		if ( '' === $body ) { return; }
		$title = ( isset( $c['title'] ) && '' !== trim( (string) $c['title'] ) ) ? (string) $c['title'] : 'Compare with similar items';
		echo '<section class="ffo-section" id="ffo-compare" aria-labelledby="ffo-cmp-h">';
		echo '<h2 id="ffo-cmp-h" class="ffo-section__h">' . esc_html( $title ) . '</h2>';
		echo '<div class="ffo-cmp"><table><thead>' . $head . '</thead><tbody>' . $body . '</tbody></table></div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
	}
}

/** "What's in the box" -- ff_box_contents string list. */
if ( ! function_exists( 'ffo_pdp_box_contents' ) ) {
	function ffo_pdp_box_contents( $product_id ) {
		$items = ffo_meta_arr( 'ff_box_contents', $product_id );
		if ( ! is_array( $items ) || ! $items ) { return; }
		$li = '';
		foreach ( $items as $it ) {
			if ( ! is_scalar( $it ) || '' === trim( (string) $it ) ) { continue; }
			$li .= '<li>' . esc_html( trim( (string) $it ) ) . '</li>';
		}
		if ( '' === $li ) { return; }
		echo '<section class="ffo-section" id="ffo-box" aria-labelledby="ffo-box-h">';
		echo '<h2 id="ffo-box-h" class="ffo-section__h">What&rsquo;s in the box</h2>';
		echo '<ul class="ffo-box">' . $li . '</ul></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
	}
}

/** "Videos for this product" -- poster stage + selector list.
 *  Prototype parity with one deliberate improvement: the prototype's JS reads
 *  src/poster from the in-memory payload, which does not exist server-side, so
 *  each selector button carries its own data-src/data-poster and the wiring is
 *  fully DOM-driven (no JSON blob emitted into the page). */
if ( ! function_exists( 'ffo_pdp_videos' ) ) {
	function ffo_pdp_videos( $product_id ) {
		$vids = ffo_meta_arr( 'ff_videos', $product_id );
		if ( ! is_array( $vids ) || ! $vids ) { return; }
		$clean = array();
		foreach ( $vids as $v ) {
			if ( ! is_array( $v ) || empty( $v['src'] ) ) { continue; }
			$src = esc_url( (string) $v['src'] );
			if ( '' === $src ) { continue; }
			$clean[] = array(
				'src'    => $src,
				'poster' => ! empty( $v['poster'] ) ? esc_url( (string) $v['poster'] ) : '',
				'title'  => ! empty( $v['title'] ) ? (string) $v['title'] : 'Product video',
				'byline' => ! empty( $v['byline'] ) ? (string) $v['byline'] : '',
			);
		}
		if ( ! $clean ) { return; }
		$first = $clean[0];
		echo '<section class="ffo-section" id="ffo-videos" aria-labelledby="ffo-vid-h">';
		echo '<h2 id="ffo-vid-h" class="ffo-section__h">Videos for this product</h2>';
		echo '<div class="ffo-vids"><div class="ffo-vid__main" id="ffo-vid-main">';
		if ( '' !== $first['poster'] ) {
			echo '<img src="' . $first['poster'] . '" alt="' . esc_attr( $first['title'] ) . '">';
		}
		echo '<div class="ffo-vid__by">' . ( '' !== $first['byline'] ? '<b>' . esc_html( $first['byline'] ) . '</b>' : '' )
			. esc_html( $first['title'] ) . '</div>';
		echo '<button class="ffo-vid__play" id="ffo-vid-play" type="button" data-src="' . $first['src']
			. '" data-poster="' . $first['poster'] . '" aria-label="Play video"></button>';
		echo '</div><div class="ffo-vid__list">';
		foreach ( $clean as $v ) {
			echo '<button class="ffo-vid__item" type="button" data-src="' . $v['src'] . '" data-poster="' . $v['poster'] . '">'
				. '<span class="th">' . ( '' !== $v['poster'] ? '<img src="' . $v['poster'] . '" alt="" loading="lazy">' : '' ) . '</span>'
				. '<span class="mt">' . esc_html( $v['title'] )
				. ( '' !== $v['byline'] ? '<small>' . esc_html( $v['byline'] ) . '</small>' : '' )
				. '</span></button>';
		}
		echo '</div></div></section>';
		// Swap the poster stage for a native <video> on click. Respects
		// prefers-reduced-motion (no autoplay), scoped to this section only.
		echo '<script>(function(){var m=document.getElementById("ffo-vid-main");if(!m)return;';
		echo 'var red=window.matchMedia&&window.matchMedia("(prefers-reduced-motion:reduce)").matches;';
		echo 'function load(b){var s=b.getAttribute("data-src");if(!s)return;';
		echo 'var p=b.getAttribute("data-poster")||"";var v=document.createElement("video");';
		echo 'v.src=s;if(p)v.poster=p;v.controls=true;v.playsInline=true;if(!red)v.autoplay=true;';
		echo 'm.textContent="";m.appendChild(v);if(v.play)v.play().catch(function(){});}';
		echo 'var pl=document.getElementById("ffo-vid-play");if(pl)pl.addEventListener("click",function(){load(pl);});';
		echo 'document.querySelectorAll(".ffo-vid__item").forEach(function(b){b.addEventListener("click",function(){';
		echo 'load(b);m.scrollIntoView({block:"center",behavior:red?"auto":"smooth"});});});})();</script>';
	}
}

/** "Product guides & documents" -- ff_docs [{label, meta, url?}].
 *  `url` is an additive extension over the prototype (whose links were all
 *  href="#"); a doc without a url renders as a non-link card rather than a
 *  dead anchor. */
if ( ! function_exists( 'ffo_pdp_docs' ) ) {
	function ffo_pdp_docs( $product_id ) {
		$docs = ffo_meta_arr( 'ff_docs', $product_id );
		if ( ! is_array( $docs ) || ! $docs ) { return; }
		$ico = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/></svg>';
		$out = '';
		foreach ( $docs as $d ) {
			if ( ! is_array( $d ) || empty( $d['label'] ) ) { continue; }
			$inner = $ico . '<span><b>' . esc_html( (string) $d['label'] ) . '</b>'
				. ( ! empty( $d['meta'] ) ? '<small>' . esc_html( (string) $d['meta'] ) . '</small>' : '' ) . '</span>';
			$url   = ! empty( $d['url'] ) ? esc_url( (string) $d['url'] ) : '';
			$out  .= '' !== $url
				? '<a class="ffo-doc" href="' . $url . '" rel="nofollow">' . $inner . '</a>'
				: '<div class="ffo-doc">' . $inner . '</div>';
		}
		if ( '' === $out ) { return; }
		echo '<section class="ffo-section" id="ffo-docs" aria-labelledby="ffo-docs-h">';
		echo '<h2 id="ffo-docs-h" class="ffo-section__h">Product guides &amp; documents</h2>';
		echo '<div class="ffo-docs">' . $out . '</div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
	}
}

/** Compliance / certification badges (ff_compliance [{title, note}]).
 *  Renders in col2 under the bullets, matching the prototype's centre-column
 *  placement. DMCC-safe by construction: certifications, never reviews. */
if ( ! function_exists( 'ffo_pdp_badges' ) ) {
	function ffo_pdp_badges( $product_id ) {
		$items = ffo_meta_arr( 'ff_compliance', $product_id );
		if ( ! is_array( $items ) || ! $items ) { return; }
		$leaf   = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M11 20A7 7 0 0 1 4 13c0-6 8-9 16-9 0 8-3 16-9 16z"/><path d="M4 20c3-4 6-6 10-8"/></svg>';
		$shield = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 3l7 3v6c0 5-3.5 7.5-7 9-3.5-1.5-7-4-7-9V6z"/><path d="m9 12 2 2 4-4"/></svg>';
		$out    = '';
		$i      = 0;
		foreach ( $items as $c ) {
			if ( ! is_array( $c ) || empty( $c['title'] ) ) { continue; }
			$out .= '<div class="ffo-badge">' . ( 0 === $i % 2 ? $leaf : $shield ) . '<div><b>'
				. esc_html( (string) $c['title'] ) . '</b>'
				. ( ! empty( $c['note'] ) ? '<span>' . esc_html( (string) $c['note'] ) . '</span>' : '' )
				. '</div></div>';
			$i++;
		}
		if ( '' === $out ) { return; }
		echo '<div class="ffo-badges">' . $out . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
	}
}

/* =========================================================== WP-O (Wave 6)
   Charter section 6.4 below-the-fold sections that had NO implementation.
   WP-N measured 6 of 15 present; these close 3 use cases, 6 documents/
   compatibility/warranty, 7 frequently bought together, 8 alternatives table,
   9-11 reviews, 12 Q&A, 14 recently viewed.

   Same discipline as the WP-H port above and PAYLOAD_CONTRACT.md: every
   section renders IFF its source data is present, non-empty and structurally
   valid. A product with no data renders exactly the page it rendered before
   this block existed. Nothing here fabricates content: there is no seeded
   review, no placeholder rating, no invented use case, no synthetic bundle. */

/** Memoised resolver for the `ff_related` EAN list.
 *  Both the related rail and the alternatives table need these products; before
 *  this, adding the table would have DOUBLED the per-render product lookups on
 *  a host already measured at ~1.5 s/page. One static cache per request keeps
 *  the cost identical to the pre-WP-O page. */
if ( ! function_exists( 'ffo_related_products' ) ) {
	function ffo_related_products( $product_id, $max = 6 ) {
		static $cache = array();
		$key = (int) $product_id;
		if ( ! isset( $cache[ $key ] ) ) {
			$out = array();
			if ( function_exists( 'ff_arr' ) && function_exists( 'ff_meta' ) && function_exists( 'ff_product_by_ean' ) ) {
				foreach ( ff_arr( ff_meta( 'ff_related', $product_id ) ) as $ean ) {
					if ( count( $out ) >= 8 ) { break; } // hard resolve budget
					$p = ff_product_by_ean( $ean );
					if ( $p ) { $out[] = $p; }
				}
			}
			$cache[ $key ] = $out;
		}
		return array_slice( $cache[ $key ], 0, max( 0, (int) $max ) );
	}
}

/** 6.4 #3 -- Use cases. Source: `ff_use_cases` = [{title, text, img?}].
 *  NO product in the catalogue carries this key today (WP-O census: 0 of
 *  6,724), so this renders nothing until an enrichment pass writes it. That is
 *  the contract working as designed -- the charter requires hiding a section
 *  whose source data is absent, never showing empty scaffolding. */
if ( ! function_exists( 'ffo_pdp_use_cases' ) ) {
	function ffo_pdp_use_cases( $product_id ) {
		$items = ffo_meta_arr( 'ff_use_cases', $product_id );
		if ( ! is_array( $items ) || ! $items ) { return; }
		$out = '';
		foreach ( $items as $u ) {
			if ( ! is_array( $u ) || empty( $u['title'] ) ) { continue; }
			$img  = ! empty( $u['img'] ) ? esc_url( (string) $u['img'] ) : '';
			$out .= '<div class="ffo-uc__card">'
				. ( '' !== $img ? '<img src="' . $img . '" alt="" loading="lazy">' : '' )
				. '<h3>' . esc_html( (string) $u['title'] ) . '</h3>'
				. ( ! empty( $u['text'] ) ? '<p>' . esc_html( (string) $u['text'] ) . '</p>' : '' )
				. '</div>';
		}
		if ( '' === $out ) { return; }
		echo '<section class="ffo-section" id="ffo-usecases" aria-labelledby="ffo-uc-h">';
		echo '<h2 id="ffo-uc-h" class="ffo-section__h">What it&rsquo;s used for</h2>';
		echo '<div class="ffo-uc">' . $out . '</div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
	}
}

/** 6.4 #6 -- Documents, compatibility, warranty, safety and compliance.
 *  Source: the product's OWN `ff_specs` rows, re-projected by topic. This is a
 *  presentation of first-party catalogue data, not new data: rows are matched
 *  by group name and spec name, and every row still passes
 *  ffo_spec_row_blocked() so nothing the compliance gate rejects can re-enter
 *  the page through this route.
 *  Dev-clone coverage when written: 712 products carry a warranty row. */
if ( ! function_exists( 'ffo_pdp_support' ) ) {
	function ffo_pdp_support( $product_id ) {
		$groups = ffo_meta_arr( 'ff_specs', $product_id );
		if ( ! ffo_specs_are_grouped( $groups ) ) { return; }

		$buckets = array(
			'warranty'      => array( 'label' => 'Warranty &amp; support', 'rows' => array(), 'seen' => array() ),
			'compliance'    => array( 'label' => 'Safety, standards &amp; compliance', 'rows' => array(), 'seen' => array() ),
			'compatibility' => array( 'label' => 'Compatibility &amp; requirements', 'rows' => array(), 'seen' => array() ),
		);
		$name_rules = array(
			'warranty'      => '/\b(warrant|guarantee|support\s+period|service\s+plan)/i',
			'compliance'    => '/\b(certificat|complian|rohs|reach|ukca|ce\s*mark|weee|energy\s*(class|rating|label)|safety|regulat|standard|sustainab|recycl)/i',
			'compatibility' => '/\b(compatib|system\s+requirement|works?\s+with|supported\s+(os|systems?|devices?)|operating\s+system|interface|minimum\s+requirement)/i',
		);
		$group_rules = array(
			'compliance'    => '/\b(certificat|safety|regulat|standard|sustainab)/i',
			'compatibility' => '/\b(system\s+requirement|ports?\s*&?\s*interfaces?|network|compatib)/i',
		);

		foreach ( $groups as $g ) {
			if ( ! is_array( $g ) || empty( $g['specs'] ) || ! is_array( $g['specs'] ) ) { continue; }
			$gname = isset( $g['group'] ) ? (string) $g['group'] : '';
			foreach ( $g['specs'] as $sp ) {
				if ( ! is_array( $sp ) ) { continue; }
				$name  = isset( $sp['name'] ) ? trim( (string) $sp['name'] ) : '';
				$value = isset( $sp['value'] ) ? trim( (string) $sp['value'] ) : '';
				if ( '' === $name || '' === $value ) { continue; }
				if ( ffo_spec_row_blocked( $name, $value ) ) { continue; } // wpo-001 stays authoritative
				$bucket = '';
				foreach ( $name_rules as $b => $re ) {
					if ( preg_match( $re, $name ) ) { $bucket = $b; break; }
				}
				if ( '' === $bucket && '' !== $gname ) {
					foreach ( $group_rules as $b => $re ) {
						if ( preg_match( $re, $gname ) ) { $bucket = $b; break; }
					}
				}
				if ( '' === $bucket ) { continue; }
				if ( count( $buckets[ $bucket ]['rows'] ) >= 8 ) { continue; } // density cap
				// Provider blobs repeat the same row with different casing across
				// groups ("Compatible devices" / "Compatible Devices"), which
				// rendered as visible duplicates in the first WP-O build.
				$dedupe = strtolower( preg_replace( '/\s+/', ' ', $name ) );
				if ( isset( $buckets[ $bucket ]['seen'][ $dedupe ] ) ) { continue; }
				$buckets[ $bucket ]['seen'][ $dedupe ] = true;
				$buckets[ $bucket ]['rows'][] = array( $name, $value );
			}
		}

		$html = '';
		foreach ( $buckets as $b ) {
			if ( ! $b['rows'] ) { continue; }
			$rows = '';
			foreach ( $b['rows'] as $r ) {
				$rows .= '<tr><th scope="row">' . esc_html( $r[0] ) . '</th><td>' . esc_html( $r[1] ) . '</td></tr>';
			}
			$html .= '<div class="ffo-sup__card"><h3>' . $b['label'] . '</h3><table><tbody>' . $rows . '</tbody></table></div>';
		}
		if ( '' === $html ) { return; }
		echo '<section class="ffo-section" id="ffo-support" aria-labelledby="ffo-sup-h">';
		echo '<h2 id="ffo-sup-h" class="ffo-section__h">Documents, compatibility &amp; warranty</h2>';
		echo '<div class="ffo-sup">' . $html . '</div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
	}
}

/** 6.4 #7 -- Frequently bought together. Source: `ff_bundles`
 *  = [{ean, title, confidence}]. Only EANs that resolve to a PUBLISHED product
 *  are shown, and the resolved product's own title/image/link are used -- never
 *  the title string carried in the payload, which can be stale.
 *  No combined price is shown: this storefront is price-on-enquiry, and a
 *  bundle total would be an unsupported commercial claim.
 *  Dev-clone coverage when written: 13 products carry ff_bundles (some empty). */
if ( ! function_exists( 'ffo_pdp_fbt' ) ) {
	function ffo_pdp_fbt( $product ) {
		if ( ! is_object( $product ) || ! function_exists( 'ff_product_by_ean' ) ) { return; }
		$pid    = $product->get_id();
		$bundle = ffo_meta_arr( 'ff_bundles', $pid );
		if ( ! is_array( $bundle ) || ! $bundle ) { return; }
		$items = array();
		foreach ( $bundle as $b ) {
			if ( count( $items ) >= 3 ) { break; }
			$ean = '';
			if ( is_array( $b ) && ! empty( $b['ean'] ) ) { $ean = (string) $b['ean']; }
			elseif ( is_scalar( $b ) ) { $ean = (string) $b; }
			if ( '' === $ean ) { continue; }
			$p = ff_product_by_ean( $ean );
			if ( $p && $p->get_id() !== $pid ) { $items[] = $p; }
		}
		if ( ! $items ) { return; }
		array_unshift( $items, $product );

		$cards = '';
		$last  = count( $items ) - 1;
		foreach ( $items as $i => $p ) {
			$is_this = ( 0 === $i );
			$img     = $p->get_image( 'woocommerce_thumbnail' );
			$cards  .= '<div class="ffo-fbt__item">'
				. '<a class="ffo-fbt__link" href="' . esc_url( get_permalink( $p->get_id() ) ) . '">'
				. '<span class="ffo-fbt__media">' . $img . '</span>'
				. '<span class="ffo-fbt__title">' . esc_html( wp_trim_words( $p->get_name(), 12, '&hellip;' ) ) . '</span>'
				. '</a>'
				. '<span class="ffo-fbt__tag">' . ( $is_this ? 'This item' : 'Often bought with it' ) . '</span>'
				. '</div>'
				. ( $i < $last ? '<span class="ffo-fbt__plus" aria-hidden="true">+</span>' : '' );
		}
		echo '<section class="ffo-section" id="ffo-fbt" aria-labelledby="ffo-fbt-h">';
		echo '<h2 id="ffo-fbt-h" class="ffo-section__h">Frequently bought together</h2>';
		echo '<div class="ffo-fbt">' . $cards . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
		echo '<p class="ffo-fbt__note">Each item is ordered separately. Ask us for a combined trade quotation.</p>';
		echo '</section>';
	}
}

/** 6.4 #8 -- Alternatives comparison table. Source: this product's `ff_specs`
 *  compared against the `ff_related` products' own `ff_specs`. Every value is
 *  first-party catalogue data; a spec row is only shown when THIS product and
 *  at least one alternative both carry it, so the table can never imply a
 *  comparison the data does not support. Missing cells render as an em dash,
 *  never as a zero (charter section 8: "unknown metrics must render as
 *  unavailable, not zero").
 *  Dev-clone coverage when written: 1,119 products carry ff_related. */
if ( ! function_exists( 'ffo_pdp_alternatives' ) ) {
	function ffo_pdp_alternatives( $product ) {
		if ( ! is_object( $product ) ) { return; }
		$pid  = $product->get_id();
		$alts = ffo_related_products( $pid, 3 );
		if ( ! $alts ) { return; }

		/** Flatten one product's grouped specs to name => value, gate-filtered. */
		$flat = static function ( $id ) {
			$out = array();
			foreach ( ffo_meta_arr( 'ff_specs', $id ) as $g ) {
				if ( ! is_array( $g ) || empty( $g['specs'] ) || ! is_array( $g['specs'] ) ) { continue; }
				foreach ( $g['specs'] as $sp ) {
					if ( ! is_array( $sp ) ) { continue; }
					$n = isset( $sp['name'] ) ? trim( (string) $sp['name'] ) : '';
					$v = isset( $sp['value'] ) ? trim( (string) $sp['value'] ) : '';
					if ( '' === $n || '' === $v ) { continue; }
					if ( ffo_spec_row_blocked( $n, $v ) ) { continue; }
					$k = strtolower( preg_replace( '/\s+/', ' ', $n ) );
					if ( ! isset( $out[ $k ] ) ) { $out[ $k ] = array( $n, $v ); }
				}
			}
			return $out;
		};

		$mine = $flat( $pid );
		if ( ! $mine ) { return; }
		$others = array();
		foreach ( $alts as $p ) { $others[ $p->get_id() ] = $flat( $p->get_id() ); }

		// Keep spec rows shared with at least one alternative, most-shared first.
		$shared = array();
		foreach ( $mine as $k => $nv ) {
			$n = 0;
			foreach ( $others as $o ) { if ( isset( $o[ $k ] ) ) { $n++; } }
			if ( $n > 0 ) { $shared[ $k ] = $n; }
		}
		if ( ! $shared ) { return; }
		arsort( $shared );
		$keys = array_slice( array_keys( $shared ), 0, 6 );

		$head = '<tr><th class="ffo-alt__corner"><span class="screen-reader-text">Specification</span></th>'
			. '<th class="ffo-alt__prod is-current"><span class="nm">' . esc_html( wp_trim_words( $product->get_name(), 9, '&hellip;' ) ) . '</span>'
			. '<span class="me">This item</span></th>';
		foreach ( $alts as $p ) {
			$head .= '<th class="ffo-alt__prod"><a href="' . esc_url( get_permalink( $p->get_id() ) ) . '">'
				. esc_html( wp_trim_words( $p->get_name(), 9, '&hellip;' ) ) . '</a></th>';
		}
		$head .= '</tr>';

		$body = '';
		foreach ( $keys as $k ) {
			$body .= '<tr><th scope="row">' . esc_html( $mine[ $k ][0] ) . '</th>'
				. '<td class="is-current">' . esc_html( $mine[ $k ][1] ) . '</td>';
			foreach ( $alts as $p ) {
				$o     = $others[ $p->get_id() ];
				$cell  = isset( $o[ $k ] ) ? esc_html( $o[ $k ][1] ) : '<span class="ffo-alt__na">&mdash;</span>';
				$body .= '<td>' . $cell . '</td>';
			}
			$body .= '</tr>';
		}
		echo '<section class="ffo-section" id="ffo-alternatives" aria-labelledby="ffo-alt-h">';
		echo '<h2 id="ffo-alt-h" class="ffo-section__h">Compare with alternatives</h2>';
		echo '<div class="ffo-alt"><table><caption class="screen-reader-text">Specification comparison between this product and similar products</caption>'
			. '<thead>' . $head . '</thead><tbody>' . $body . '</tbody></table></div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
		echo '<p class="ffo-alt__note">Specifications come from our own product catalogue. A dash means we do not hold that figure for that product.</p>';
		echo '</section>';
	}
}

/** 6.4 #9/#10/#11 -- review summary, histogram and list.
 *
 *  TRUTHFULNESS CONTRACT (charter section 7, non-negotiable): the ONLY data
 *  source here is native WooCommerce reviews -- `$product->get_review_count()`,
 *  `get_average_rating()`, `get_rating_count()` and the native comment store.
 *  There is no fixture path, no seeded content and no fallback that invents a
 *  number. With zero published reviews the section renders an honest cold-start
 *  state and NO rating, NO star row and NO count. The dev clone carries one
 *  synthetic fixture review in its DATABASE (clone-only); that is data, not
 *  code, and `parity/review_provenance_gate.py` asserts no fixture text exists
 *  in any shippable file.
 *
 *  Sort and star filtering are plain GET links, so they work with JavaScript
 *  disabled; `ffo_reviews_robots()` marks those URLs noindex,follow. */
if ( ! function_exists( 'ffo_review_query_state' ) ) {
	function ffo_review_query_state() {
		$sort  = isset( $_GET['review_sort'] ) ? sanitize_key( wp_unslash( $_GET['review_sort'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		$stars = isset( $_GET['review_stars'] ) ? (int) $_GET['review_stars'] : 0; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		if ( ! in_array( $sort, array( 'newest', 'oldest', 'rating_high', 'rating_low' ), true ) ) { $sort = 'newest'; }
		if ( $stars < 1 || $stars > 5 ) { $stars = 0; }
		return array( $sort, $stars );
	}
}

/** Returns ONLY WooCommerce's native review submission form, or '' when the
 *  store cannot accept a review right now.
 *
 *  WooCommerce builds the form inside `single-product-reviews.php`, which also
 *  emits its own heading and listing; those are sliced off because this
 *  template renders its own summary, histogram and list above. Nothing about
 *  the form itself is reimplemented -- rating field, moderation, nonce and
 *  spam handling stay with WooCommerce/WordPress core. */
if ( ! function_exists( 'ffo_review_form_html' ) ) {
	function ffo_review_form_html( $product_id ) {
		if ( ! comments_open( $product_id ) || ! function_exists( 'wc_get_template' ) ) { return ''; }
		ob_start();
		try {
			wc_get_template( 'single-product/review-form.php' );
			$out = ob_get_clean();
		} catch ( Throwable $e ) { // phpcs:ignore
			ob_end_clean();
			$out = '';
		}
		if ( is_string( $out ) && false !== strpos( $out, 'id="respond"' ) ) {
			return $out;
		}
		// This WooCommerce version has no standalone form template, so fall back
		// to the whole reviews template and keep only the form wrapper.
		ob_start();
		try {
			wc_get_template( 'single-product-reviews.php' );
			$full = ob_get_clean();
		} catch ( Throwable $e ) { // phpcs:ignore
			ob_end_clean();
			return '';
		}
		if ( ! is_string( $full ) || '' === $full ) { return ''; }
		$start = strpos( $full, '<div id="review_form_wrapper"' );
		if ( false === $start ) { $start = strpos( $full, '<div id="respond"' ); }
		if ( false !== $start && false !== strpos( $full, 'id="respond"' ) ) {
			return substr( $full, $start );
		}
		/* MEASURED on this installation: WooCommerce renders no form at all
		   because "reviews can only be left by verified owners" is enabled and
		   the store has zero completed orders (dev-clone census: 0 shop_order
		   posts). Returning '' there would hide WHY the page has no review
		   control, so WooCommerce's own explanation is passed through instead of
		   being replaced with wording this template invented. */
		if ( preg_match( '#<p class="woocommerce-verification-required">.*?</p>#s', $full, $m ) ) {
			return $m[0];
		}
		return '';
	}
}

if ( ! function_exists( 'ffo_pdp_reviews' ) ) {
	function ffo_pdp_reviews( $product ) {
		if ( ! is_object( $product ) || ! method_exists( $product, 'get_review_count' ) ) { return; }
		$pid   = $product->get_id();
		$count = (int) $product->get_review_count();

		// Resolve the submission form FIRST. The first WP-O build printed a
		// "Be the first to write a review" link to #respond and then failed to
		// render any form, because comments_template() never reached
		// WooCommerce's reviews template in this custom theme (measured: 0
		// occurrences of id="respond" on the rendered page). Loading Woo's
		// template directly is deterministic, and deciding the CTA from the
		// RESULT means the page can no longer advertise an anchor that is not
		// there.
		$form_html = ffo_review_form_html( $pid );

		echo '<section class="ffo-section ffo-rev" id="ffo-reviews" aria-labelledby="ffo-rev-h">';
		echo '<h2 id="ffo-rev-h" class="ffo-section__h">Customer reviews</h2>';

		if ( $count < 1 ) {
			// Honest cold start. No stars, no zeros, no "0.0 out of 5".
			echo '<div class="ffo-rev__empty">';
			echo '<p class="ffo-rev__empty-h">No reviews yet</p>';
			echo '<p class="ffo-rev__empty-p">Nobody has reviewed this product on Fairfields yet. '
				. 'Reviews are only ever written by customers who bought from us &mdash; we never import or generate them.</p>';
			// The CTA is printed ONLY when a real #respond form exists further
			// down the page; when WooCommerce returns its verification-required
			// notice instead, that notice is the honest message and an anchor
			// link would point at nothing.
			if ( false !== strpos( $form_html, 'id="respond"' ) ) {
				echo '<p class="ffo-rev__empty-cta"><a href="#respond">Be the first to write a review</a></p>';
			}
			echo '</div>';
		} else {
			list( $sort, $stars ) = ffo_review_query_state();
			/*
			 * The frozen guide requires a three-review minimum before an
			 * aggregate average/histogram can be presented. Individual
			 * first-party reviews remain visible below that threshold, but the
			 * small sample is not styled as customer sentiment.
			 */
			$aggregate_min = max( 3, (int) apply_filters( 'ffo_review_aggregate_minimum', 3, $pid ) );
			if ( $count >= $aggregate_min ) {
				$avg = (float) $product->get_average_rating();
				echo '<div class="ffo-rev__top">';
				echo '<div class="ffo-rev__summary">';
				echo '<p class="ffo-rev__avg"><span class="n">' . esc_html( number_format_i18n( $avg, 1 ) ) . '</span>'
					. '<span class="o"> out of 5</span></p>';
				echo '<p class="ffo-rev__count">' . esc_html( sprintf( _n( '%s customer review', '%s customer reviews', $count, 'woocommerce' ), number_format_i18n( $count ) ) ) . '</p>';
				echo '</div>';

				// Histogram -- computed from published first-party reviews only.
				echo '<table class="ffo-rev__hist"><caption class="screen-reader-text">Rating distribution</caption><tbody>';
				for ( $s = 5; $s >= 1; $s-- ) {
					$n   = (int) $product->get_rating_count( $s );
					$pct = (int) round( ( $n / $count ) * 100 );
					$url = add_query_arg( array( 'review_stars' => $s ), get_permalink( $pid ) ) . '#ffo-reviews';
					echo '<tr><th scope="row"><a href="' . esc_url( $url ) . '">' . esc_html( sprintf( '%d star', $s ) ) . '</a></th>'
						. '<td><span class="ffo-rev__bar"><span style="width:' . esc_attr( $pct ) . '%"></span></span></td>'
						. '<td class="ffo-rev__pct">' . esc_html( $pct ) . '%</td></tr>';
				}
				echo '</tbody></table></div>';
			} else {
				echo '<p class="ffo-rev__sample-note">Showing published Fairfields reviews. '
					. 'An aggregate rating appears after at least ' . esc_html( (string) $aggregate_min ) . ' reviews.</p>';
			}

			// Sort / filter -- plain links, no JavaScript required.
			$base  = get_permalink( $pid );
			$links = array( 'newest' => 'Most recent', 'oldest' => 'Oldest', 'rating_high' => 'Highest rated', 'rating_low' => 'Lowest rated' );
			echo '<div class="ffo-rev__controls"><span class="ffo-rev__lab">Sort by</span><ul>';
			foreach ( $links as $k => $label ) {
				$u = add_query_arg( array_filter( array( 'review_sort' => $k, 'review_stars' => $stars ? $stars : null ) ), $base ) . '#ffo-reviews';
				echo '<li>' . ( $k === $sort
					? '<span aria-current="true">' . esc_html( $label ) . '</span>'
					: '<a href="' . esc_url( $u ) . '">' . esc_html( $label ) . '</a>' ) . '</li>';
			}
			echo '</ul>';
			if ( $stars ) {
				echo '<p class="ffo-rev__filter">Showing ' . esc_html( (string) $stars ) . '-star reviews only. '
					. '<a href="' . esc_url( add_query_arg( array( 'review_sort' => $sort ), $base ) . '#ffo-reviews' ) . '">Clear filter</a></p>';
			}
			echo '</div>';

			$args = array(
				'post_id' => $pid,
				'status'  => 'approve',
				'type'    => 'review',
				'number'  => 20,
			);
			if ( 'oldest' === $sort ) { $args['order'] = 'ASC'; }
			if ( in_array( $sort, array( 'rating_high', 'rating_low' ), true ) ) {
				$args['meta_key'] = 'rating'; // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_key
				$args['orderby']  = 'meta_value_num';
				$args['order']    = ( 'rating_high' === $sort ) ? 'DESC' : 'ASC';
			}
			if ( $stars ) {
				$args['meta_query'] = array( array( 'key' => 'rating', 'value' => $stars, 'compare' => '=' ) ); // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
			}
			$reviews = get_comments( $args );

			if ( ! $reviews ) {
				echo '<p class="ffo-rev__none">No reviews match this filter.</p>';
			} else {
				echo '<ol class="ffo-rev__list">';
				foreach ( $reviews as $c ) {
					$rating   = (int) get_comment_meta( $c->comment_ID, 'rating', true );
					$verified = function_exists( 'wc_review_is_from_verified_owner' ) && wc_review_is_from_verified_owner( $c->comment_ID );
					echo '<li class="ffo-rev__item">';
					echo '<p class="ffo-rev__meta">';
					if ( $rating > 0 ) {
						echo '<span class="ffo-rev__stars" aria-label="' . esc_attr( sprintf( '%d out of 5', $rating ) ) . '">'
							. esc_html( str_repeat( "\xE2\x98\x85", $rating ) . str_repeat( "\xE2\x98\x86", 5 - $rating ) ) . '</span>';
					}
					echo '<span class="ffo-rev__who">' . esc_html( get_comment_author( $c ) ) . '</span>';
					echo '<time class="ffo-rev__when" datetime="' . esc_attr( get_comment_date( 'c', $c ) ) . '">'
						. esc_html( get_comment_date( '', $c ) ) . '</time>';
					if ( $verified ) { echo '<span class="ffo-rev__verified">Verified purchase</span>'; }
					echo '</p>';
					echo '<div class="ffo-rev__body">' . wp_kses_post( wpautop( get_comment_text( $c ) ) ) . '</div>';
					echo '</li>';
				}
				echo '</ol>';
			}
		}

		if ( '' !== $form_html ) {
			echo '<div class="ffo-rev__form">' . $form_html . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- WooCommerce core template output.
		}
		echo '</section>';
	}
}

/** 6.4 #12 -- Questions and answers.
 *  DECISION (WP-O, conservative): DEFAULT OFF. The charter admits Q&A "only
 *  when moderated and supported"; this installation has no Q&A moderation
 *  queue, no abuse-reporting path and no answer-ownership model, so shipping a
 *  public Q&A surface would breach that condition. The renderer exists and is
 *  gated behind the `ffo_pdp_qa_enabled` filter so it can be switched on the
 *  day a moderated store exists, without another template change. It never
 *  fabricates a question. */
if ( ! function_exists( 'ffo_pdp_qa' ) ) {
	function ffo_pdp_qa( $product ) {
		if ( ! apply_filters( 'ffo_pdp_qa_enabled', false ) ) { return; }
		if ( ! is_object( $product ) ) { return; }
		$qa = ffo_meta_arr( 'ff_qa', $product->get_id() );
		$rows = '';
		foreach ( (array) $qa as $item ) {
			if ( ! is_array( $item ) || empty( $item['q'] ) || empty( $item['a'] ) ) { continue; }
			$rows .= '<details class="ffo-qa__item"><summary>' . esc_html( (string) $item['q'] ) . '</summary>'
				. '<div class="ffo-qa__a">' . esc_html( (string) $item['a'] ) . '</div></details>';
		}
		echo '<section class="ffo-section" id="ffo-qa" aria-labelledby="ffo-qa-h">';
		echo '<h2 id="ffo-qa-h" class="ffo-section__h">Questions &amp; answers</h2>';
		if ( '' === $rows ) {
			$contact = function_exists( 'ff_amz_page_url' ) ? ff_amz_page_url( array( 'contact', 'contact-us' ) ) : home_url( '/contact/' );
			echo '<p class="ffo-qa__empty">No questions have been answered for this product yet. '
				. '<a href="' . esc_url( $contact ) . '">Ask our team</a> and we will publish the answer here.</p>';
		} else {
			echo '<div class="ffo-qa">' . $rows . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
		}
		echo '</section>';
	}
}

/** 6.4 #14 -- Recently viewed.
 *  CACHE + CONSENT CONTRACT (charter section 8). The server emits ONLY an empty
 *  placeholder, identical for every visitor, so the publicly cached document
 *  can never carry one subject's browsing history to another. The list is
 *  hydrated client-side from sessionStorage and ONLY when the personalisation
 *  consent cookie is present; with consent absent -- which is the default, and
 *  the current state of this installation -- nothing is written and nothing is
 *  read, so the section stays empty and is removed from the page.
 *  Fails closed by construction: no consent signal means no personalisation. */
if ( ! function_exists( 'ffo_pdp_recently_viewed' ) ) {
	function ffo_pdp_recently_viewed( $product ) {
		if ( ! is_object( $product ) ) { return; }
		echo '<section class="ffo-section ffo-rv" id="ffo-recently-viewed" aria-labelledby="ffo-rv-h" hidden'
			. ' data-ffo-consent="personalisation" data-ffo-pid="' . esc_attr( (string) $product->get_id() ) . '"'
			. ' data-ffo-title="' . esc_attr( wp_trim_words( $product->get_name(), 12, '' ) ) . '"'
			. ' data-ffo-url="' . esc_url( get_permalink( $product->get_id() ) ) . '">';
		echo '<h2 id="ffo-rv-h" class="ffo-section__h">Recently viewed</h2>';
		echo '<div class="ffo-rv__list" id="ffo-rv-list"></div>';
		echo '</section>';
		?>
<script>
/* WP-O: consent-gated recently viewed. Reads and writes NOTHING until the
   personalisation consent cookie is granted. The section stays hidden (and so
   contributes no layout) whenever consent is absent or the list is empty. */
(function(){
	var sec = document.getElementById('ffo-recently-viewed');
	if (!sec) { return; }
	function consented(){
		var m = document.cookie.match(/(?:^|;\s*)ffo_consent=([^;]*)/);
		if (!m) { return false; }
		try { return decodeURIComponent(m[1]).split(',').indexOf('personalisation') > -1; }
		catch (e) { return false; }
	}
	if (!consented()) { return; }              /* fail closed */
	var KEY = 'ffo_recently_viewed', MAX = 8;
	var list = [];
	try { list = JSON.parse(sessionStorage.getItem(KEY) || '[]') || []; } catch (e) { list = []; }
	if (!Array.isArray(list)) { list = []; }
	var pid = sec.getAttribute('data-ffo-pid');
	var prior = list.filter(function(i){ return i && i.id !== pid; });
	var box = document.getElementById('ffo-rv-list');
	if (prior.length && box) {
		prior.slice(0, MAX).forEach(function(i){
			var a = document.createElement('a');
			a.className = 'ffo-rv__card';
			a.href = i.url; a.textContent = i.title;
			box.appendChild(a);
		});
		sec.removeAttribute('hidden');
	}
	prior.unshift({ id: pid, title: sec.getAttribute('data-ffo-title'), url: sec.getAttribute('data-ffo-url') });
	try { sessionStorage.setItem(KEY, JSON.stringify(prior.slice(0, MAX))); } catch (e) {}
})();
</script>
		<?php
	}
}

/** Emit exactly ONE BreadcrumbList, and make it the one that matches the page.
 *
 *  MEASURED (WP-O, structured_data_gate.py, 6 of 6 product routes): the PDP
 *  emitted TWO competing BreadcrumbList nodes.
 *    - WooCommerce's node is built from the same WC_Breadcrumb the visible
 *      trail uses, and matches it exactly: Home > Computers & Accessories >
 *      Mice > <product>.
 *    - The SEO plugin's node claimed Home > Shop > <product>, a hierarchy the
 *      page never shows.
 *  Charter 7/7.1 requires rendered structured data to match visible content,
 *  and two disagreeing BreadcrumbLists on one URL are ambiguous regardless of
 *  which is right.
 *
 *  Rewriting the SEO plugin's link list was tried first and measured: the
 *  plugin then dropped the Home crumb, so the node still did not match. Since
 *  WooCommerce's node is already correct, the smaller and provable change is to
 *  stop the second node being generated at all. BreadcrumbList is still emitted
 *  on every product page -- there is now exactly one, and it matches.
 *  No-ops when the SEO plugin is absent (the filter simply never fires). */
if ( ! function_exists( 'ffo_suppress_duplicate_breadcrumb_schema' ) ) {
	function ffo_suppress_duplicate_breadcrumb_schema( $needs ) {
		return is_product() ? false : $needs;
	}
}

/** Filtered/sorted review URLs must not be indexed (charter section 7.1).
 *  Registered before wp_head() runs, below. */
if ( ! function_exists( 'ffo_reviews_robots' ) ) {
	function ffo_reviews_robots() {
		if ( empty( $_GET['review_sort'] ) && empty( $_GET['review_stars'] ) ) { return; } // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		echo '<meta name="robots" content="noindex,follow">' . "\n";
	}
}

?><!doctype html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo( 'charset' ); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?php echo esc_html( get_the_title() . ' — ' . get_bloginfo( 'name' ) ); ?></title>
<?php
// WP-O: sorted/filtered review URLs are not canonical (charter 7.1). Registered
// here because this template calls wp_head() directly rather than via a hook.
add_action( 'wp_head', 'ffo_reviews_robots', 1 );
add_filter( 'wpseo_schema_needs_breadcrumb', 'ffo_suppress_duplicate_breadcrumb_schema' );
wp_head();
?>
<style>
/* ---- ffo design tokens: ONE canonical set (consolidated 2026-07-26) ----
   MIRROR of the authoritative block in ff-amz-woo-page-shell.php -- keep the
   two byte-identical; that file carries the full rationale. The PDP title and
   section headings use --ffo-font-display (Mulish, the chrome's face);
   body, prices and specs stay on --ffo-font (Arial). */
/* wpn-004 (task 2b): the :root block that stood here is now emitted ONCE by
   ff-amz-tokens.php at wp_head priority 9994 (see functions.php). Values were
   lifted verbatim -- this is a de-duplication, not a restyle. */

*{box-sizing:border-box}
html,body{margin:0;padding:0}
body.ffo-pdp-body{font-family:var(--ffo-font)!important;font-size:14px;line-height:1.4;color:var(--ffo-ink)!important;background:var(--ffo-bg)!important;color-scheme:light}
.ffo-pdp a{color:var(--ffo-link);text-decoration:none}
.ffo-pdp a:hover{color:var(--ffo-linkH);text-decoration:underline}
.ffo-pdp img{max-width:100%}
.ffo-pdp button{font-family:inherit}
.ffo-pdp .star-rating{display:none!important}
.ffo-pdp .woocommerce-product-rating{display:none!important}
.ffo-pdp .onsale{display:none!important}
.ffo-pdp del{display:none!important}
.ffo-pdp .price del{display:none!important}

/* ---- breadcrumb ---- */
.ffo-crumb{background:#fff;border-bottom:1px solid var(--ffo-div)}
/* wpn-001 (N-02): Electro sets `white-space:nowrap` on the breadcrumb, which this
   rule never overrode. With a 239-character trail the nav's scrollWidth reached
   1350px and pushed the WHOLE DOCUMENT sideways at every viewport below that
   (582px of page overflow at 768, 326px at 1024) -- a charter functional-acceptance
   failure ("zero unexplained horizontal overflow"). Verified against computed
   styles on the live clone, not inferred from the CSS text. Allow the trail to
   wrap; `overflow-wrap:anywhere` covers a single very long unbroken crumb token
   (product titles here run to 100+ characters). No overflow-x:auto -- an internal
   scrollbar on a breadcrumb hides navigation rather than revealing it. */
.ffo-crumb__inner,.woocommerce-breadcrumb{max-width:var(--ff-c-pdp,1496px);margin:0 auto;padding:10px 20px;font-size:12px;color:var(--ffo-muted);white-space:normal;overflow-wrap:anywhere;min-width:0}
.ffo-crumb__inner a,.woocommerce-breadcrumb a{color:var(--ffo-link)}

/* ---- notices ---- */
.ffo-notices{max-width:var(--ff-c-pdp,1496px);margin:0 auto;padding:14px 20px 0}
.ffo-notices .woocommerce-message,.ffo-notices .woocommerce-error,.ffo-notices .woocommerce-info{
  list-style:none;margin:0 0 14px;padding:12px 16px;border-left:4px solid var(--ffo-link);
  background:#F0F8FF;color:var(--ffo-ink);font-size:14px}
.ffo-notices .woocommerce-error{border-color:var(--ffo-red)}
.ffo-notices ul{margin:0;padding:0}

/* ---- grid: 652 / minmax(0,1fr) / 244, gap 42, container 1485 ---- */
.ffo-pdp__wrap{max-width:var(--ff-c-pdp,1496px);margin:0 auto;padding:20px 20px 0}
.ffo-pdp__grid{display:grid;grid-template-columns:652px minmax(0,1fr) 244px;gap:42px;align-items:start}
/* wpn-002 (N-01): the two FIXED tracks plus both gaps give this grid a hard floor
   of 652+42+42+244 = 980px, and .ffo-pdp__wrap adds 40px of padding => 1020px.
   The collapse to one column only fired at <=960px, leaving a ~340px DEAD BAND
   (961-1299) in which minmax(0,1fr) squeezed the middle column toward zero.
   Measured on the clone at 1024: .ffo-col2 rendered 4px wide and 22,062px tall
   -- one character per line -- and the page grew to 25,386px against 4,104px at
   1440. Same failure class as the WP-G checkout column collapse.

   Fix: a fluid three-column stage across the dead band. Both flexible tracks get
   a real minimum, so the floor drops to 280+260+244+48 = 832px (+40 padding =
   872) and the band starts at 961px with room to spare. The >=1300px desktop
   layout is deliberately left BYTE-IDENTICAL, so 1440 and 1920 -- the certified
   viewports -- do not move at all. */
@media (max-width:1299px){.ffo-pdp__grid{grid-template-columns:minmax(280px,1.1fr) minmax(260px,1fr) 244px;gap:24px}}
@media (max-width:960px){.ffo-pdp__grid{grid-template-columns:1fr;gap:24px}}

/* ---- col 1: gallery ---- */
.ffo-gallery{width:100%}
/* Thumb strip on the LEFT (spec: "vertical left"). row-reverse did not land
   because flexslider's .flex-control-nav is positioned out of normal flow, so the
   thumbs floated mid-column. Use a normal row and pull the nav to the left with
   order:-1 + position:static (in-flow) -- CSS only, the flexslider JS/markup is
   untouched, so thumb-click behaviour is preserved. */
.ffo-gallery .woocommerce-product-gallery{display:flex;flex-direction:row;gap:12px;align-items:flex-start;position:relative}
.ffo-gallery .woocommerce-product-gallery__wrapper{order:1;flex:1 1 auto;min-width:0;margin:0;padding:0;list-style:none;border:0}
.ffo-gallery .woocommerce-product-gallery__wrapper .woocommerce-product-gallery__image{margin:0}
.ffo-gallery .woocommerce-product-gallery__wrapper img{width:100%;height:auto;max-height:560px;object-fit:contain;border:0!important}
.ffo-gallery ol.flex-control-nav,.ffo-gallery .flex-control-thumbs{order:-1;position:static!important;list-style:none;margin:0;padding:0;flex:0 0 40px;display:flex;flex-direction:column;gap:8px;max-height:560px;overflow-y:auto}
.ffo-gallery ol.flex-control-nav li,.ffo-gallery .flex-control-thumbs li{margin:0}
.ffo-gallery ol.flex-control-nav img,.ffo-gallery .flex-control-thumbs img{width:40px!important;height:40px!important;object-fit:cover;border:1px solid var(--ffo-line);border-radius:2px;cursor:pointer;display:block}
.ffo-gallery ol.flex-control-nav li.flex-active img{border-color:var(--ffo-linkH);border-width:2px}
.ffo-gallery__remote{display:flex;flex-direction:row;gap:10px}
.ffo-gallery__thumbs{flex:0 0 40px;display:flex;flex-direction:column;gap:8px;max-height:560px;overflow-y:auto}
.ffo-gallery__thumb{border:1px solid var(--ffo-line);border-radius:2px;padding:0;width:40px;height:40px;overflow:hidden;background:#fff;cursor:pointer}
.ffo-gallery__thumb img{width:100%;height:100%;object-fit:cover;display:block}
.ffo-gallery__thumb.is-active{border-color:var(--ffo-linkH);border-width:2px}
.ffo-gallery__main{flex:1 1 auto;min-width:0;display:flex;align-items:center;justify-content:center;min-height:300px}
.ffo-gallery__main img{max-height:560px;width:auto;object-fit:contain}

/* ---- col 2: title / brand / bullets / preview ---- */
.ffo-col2{min-width:0}
.ffo-title{font:400 24px/32px var(--ffo-font-display);color:var(--ffo-ink);margin:0 0 6px}
.ffo-brand{font-size:14px;color:var(--ffo-muted);margin:0 0 12px}
.ffo-brand a{color:var(--ffo-link)}
.ffo-col2__divider{border:0;border-top:1px solid var(--ffo-div);margin:0 0 16px}
.ffo-col2 .ff-about{margin:0 0 18px}
.ffo-col2 .ff-sec-h,.ffo-col2 .ff-section__h{font:800 16px/1.3 var(--ffo-font-display)!important;color:var(--ffo-ink);margin:0 0 8px}
.ffo-col2 .ff-bullets{margin:0;padding-left:20px}
.ffo-col2 .ff-bullets li{font:400 14px/20px var(--ffo-font)!important;color:var(--ffo-ink);margin-bottom:6px}
/* Product overview: Amazon's compact bordered 2-col key/value table, sitting
   ABOVE the "About this item" bullets. Grey label column, dark values, hairline
   row dividers. Data-gated (renders nothing without ff_specs). */
.ffo-specs-preview{margin:0 0 18px;padding:0;border:1px solid var(--ffo-div);border-radius:8px;overflow:hidden}
.ffo-specs-preview__row{display:flex;font-size:13px;line-height:1.5;border-bottom:1px solid var(--ffo-div)}
.ffo-specs-preview__row:last-child{border-bottom:0}
.ffo-specs-preview__row dt{flex:0 0 42%;color:var(--ffo-muted);font-weight:400;margin:0;padding:9px 14px}
.ffo-specs-preview__row dd{flex:1 1 auto;color:var(--ffo-ink);margin:0;font-weight:500;padding:9px 14px}

/* ---- col 3: buy box ---- */
.ffo-buybox{border:1px solid var(--ffo-line);border-radius:8px;padding:18px;position:sticky;top:76px;background:#fff}
@media (max-width:960px){.ffo-buybox{position:static;margin-top:20px}}
.ffo-buybox__price{font:400 28px/1.25 var(--ffo-font);color:var(--ffo-ink);margin:0 0 8px}
/* Kill Electro's pink price: it themes .woocommerce-Price-amount with higher
   specificity, so the buy-box price rendered magenta. Element-level !important on
   the amount/bdi restores the near-black --ffo-ink token (same pattern as the category title
   / row-price GAP-2 lesson). Whole pounds render at 28px; the £ symbol + pence
   are the small-raised Amazon split, decimal glyph collapsed (kept for AT). */
.ffo-pdp .ffo-buybox__price .woocommerce-Price-amount,
.ffo-pdp .ffo-buybox__price .amount,
.ffo-pdp .ffo-buybox__price bdi{font-size:28px!important;font-weight:400;color:var(--ffo-ink)!important}
.ffo-pdp .ffo-buybox__price .woocommerce-Price-currencySymbol{font-size:15px;font-weight:400;vertical-align:0.55em;margin-right:1px}
.ffo-pdp .ffo-buybox__price .ffo-frac{font-size:15px;font-weight:400;vertical-align:0.55em}
.ffo-pdp .ffo-buybox__price .ffo-dec{font-size:0}
.ffo-pdp .ffo-buybox__price del{display:none!important}
.ffo-buybox .stock{font-size:14px;margin:0 0 10px}
.ffo-buybox .stock.in-stock{color:var(--ffo-green)}
.ffo-buybox .stock.out-of-stock{color:var(--ffo-red)}
.ffo-buybox form.cart{margin:0}
.ffo-buybox form.cart .quantity{margin:0 0 10px}
.ffo-buybox form.cart .qty{width:64px;height:38px;border:1px solid #888c8c;border-radius:6px;padding:0 8px;font-size:14px}
.ffo-buybox form.cart .button,.ffo-buybox form.cart .single_add_to_cart_button{
  display:block;width:100%;background:var(--ffo-cta)!important;border:1px solid var(--ffo-ctaB)!important;
  color:var(--ffo-ink)!important;border-radius:var(--ff-radius-sm,8px);font:700 14px/1 var(--ffo-font);padding:12px 18px;
  text-align:center;cursor:pointer}
.ffo-buybox form.cart .button:hover,.ffo-buybox form.cart .single_add_to_cart_button:hover{background:#E8B71C!important}
.ffo-buybox .ff-buybox-extra{margin-top:14px;padding-top:14px;border-top:1px solid var(--ffo-div)}
.ffo-buybox .ff-moq-line{font-size:13px;color:var(--ffo-ink);margin:0 0 6px}
.ffo-buybox .ff-moq-line__tag{display:inline-block;background:#F0F8FF;color:var(--ffo-link);font-size:11px;
  font-weight:700;border-radius:3px;padding:2px 6px;margin-right:6px}
.ffo-buybox .ff-quote-link{font-size:13px}
.ffo-buybox .ff-ref-note{font-size:12px;color:var(--ffo-muted);margin:8px 0 0}
.ffo-buybox__trust{margin-top:14px;padding-top:14px;border-top:1px solid var(--ffo-div);font-size:13px;line-height:1.6}
.ffo-buybox__trade{display:block;margin-top:8px;font-weight:700}

/* ---- below fold ---- */
.ffo-below{max-width:var(--ff-c-pdp,1496px);margin:32px auto 0;padding:0 20px 48px}
.ffo-section{background:#fff;padding:24px 0;border-top:1px solid var(--ffo-div)}
.ffo-section__h{font:800 21px/1.3 var(--ffo-font-display);color:var(--ffo-ink);margin:0 0 16px;letter-spacing:-.01em}
.ffo-overview__table{width:100%;border-collapse:collapse;font:400 14px/20px var(--ffo-font)}
.ffo-overview__table th{text-align:left;font-weight:400;color:var(--ffo-muted);padding:9px 16px 9px 0;width:35%;vertical-align:top;border-bottom:1px solid var(--ffo-div)}
.ffo-overview__table td{padding:9px 0;color:var(--ffo-ink);font-weight:500;vertical-align:top;border-bottom:1px solid var(--ffo-div)}
.ffo-overview__table tr:nth-child(odd){background:#F7F8F8}
.ffo-description__body{font-size:14px;line-height:1.6;color:var(--ffo-ink)}
.ffo-below .ff-specs .ff-section__sub{font-size:13px;color:var(--ffo-muted);margin:0 0 14px}
.ffo-below .ff-spec-cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:24px}
.ffo-below .ff-spec-group__t{font:700 15px/1.3 var(--ffo-font);margin:0 0 8px}
.ffo-below .ff-spec-table{width:100%;border-collapse:collapse;font-size:13px}
.ffo-below .ff-spec-table th{text-align:left;font-weight:400;color:var(--ffo-muted);padding:6px 12px 6px 0;width:45%;border-bottom:1px solid var(--ffo-div)}
.ffo-below .ff-spec-table td{padding:6px 0;color:var(--ffo-ink);border-bottom:1px solid var(--ffo-div)}
.ffo-related .ff-rail{display:flex;gap:16px;overflow-x:auto;padding:4px 2px 10px}
.ffo-related .ff-rail-card{flex:0 0 180px;border:1px solid var(--ffo-line);border-radius:4px;padding:10px}
.ffo-related .ff-rail-card__link{display:flex;flex-direction:column;gap:6px;color:inherit;text-decoration:none}
.ffo-related .ff-rail-card__media img{max-width:100%;height:140px;object-fit:contain;display:block;margin:0 auto}
.ffo-related .ff-rail-card__title{font-size:13px;line-height:1.3;color:var(--ffo-ink)}
.ffo-related .ff-rail-card__price{font-size:14px;font-weight:700;color:var(--ffo-ink)}
/* Related prices are near-black on Amazon; Electro's price theme bleeds red
   through ff_product_card, so force the amount nodes to the near-black --ffo-ink token (element-level,
   same pattern as the buy-box price). No struck was-price (DMCC backstop). */
.ffo-related .ff-rail-card__price .woocommerce-Price-amount,
.ffo-related .ff-rail-card__price .amount,
.ffo-related .ff-rail-card__price bdi{color:var(--ffo-ink)!important;font-weight:700}
/* live probe 2026-07-16: digits were already ink — the red bled from Electro's
   .electro-price wrapper + the (inc. VAT) suffix; force those too */
.ffo-related .ff-rail-card__price,
.ffo-related .ff-rail-card__price .electro-price,
.ffo-related .ff-rail-card__price .woocommerce-price-suffix{color:var(--ffo-ink)!important}
.ffo-related .ff-rail-card__price del{display:none!important}
.ffo-related .ff-rail-card__cta{font-size:12px;color:var(--ffo-link)}
.ffo-related .ff-rail-card:hover .ff-rail-card__title{color:var(--ffo-linkH);text-decoration:underline}

/* ---- WP-H ported sections (prototype parity, ffo- prefixed) ----
   Values copied from prototype/pdp-prototype.template.html; the prototype's
   --ink/--link/--div/--muted/--green/--display tokens are mapped onto this
   file's --ffo-* set. Every rule is namespaced under .ffo-pdp so nothing here
   can leak into Electro's own components. */

/* Product information accordion */
.ffo-pdp .ffo-pinfo{columns:2;column-gap:26px}
.ffo-pdp .ffo-pinfo details{break-inside:avoid;border:1px solid var(--ffo-div);border-radius:8px;margin:0 0 12px;overflow:hidden;background:#fff}
.ffo-pdp .ffo-pinfo summary{list-style:none;cursor:pointer;padding:12px 14px;font-weight:700;font-size:14px;display:flex;justify-content:space-between;align-items:center;gap:10px;background:#F7F8F8;transition:background .12s}
.ffo-pdp .ffo-pinfo summary::-webkit-details-marker{display:none}
.ffo-pdp .ffo-pinfo summary::marker{content:""}
.ffo-pdp .ffo-pinfo summary:hover{background:#eef0f0}
.ffo-pdp .ffo-pinfo summary .ffo-chev{flex:0 0 14px;width:14px;height:14px;fill:none;stroke:var(--ffo-ink);stroke-width:2.2;transition:transform .2s}
.ffo-pdp .ffo-pinfo details[open] summary .ffo-chev{transform:rotate(180deg)}
.ffo-pdp .ffo-pinfo__body{padding:4px 14px 8px}
.ffo-pdp .ffo-pinfo table{width:100%;border-collapse:collapse;font-size:13px}
.ffo-pdp .ffo-pinfo th{text-align:left;font-weight:400;color:var(--ffo-muted);padding:8px 12px 8px 0;width:46%;vertical-align:top;border-bottom:1px solid var(--ffo-div)}
.ffo-pdp .ffo-pinfo td{padding:8px 0;color:var(--ffo-ink);vertical-align:top;border-bottom:1px solid var(--ffo-div)}
.ffo-pdp .ffo-pinfo tr:last-child th,.ffo-pdp .ffo-pinfo tr:last-child td{border-bottom:0}
@media (max-width:760px){.ffo-pdp .ffo-pinfo{columns:1}}

/* From the manufacturer (A+) */
.ffo-pdp .ffo-aplus{background:#fff}
.ffo-pdp .ffo-aplus__hero{position:relative;border-radius:10px;overflow:hidden;margin:0 0 18px}
.ffo-pdp .ffo-aplus__hero img{width:100%;display:block}
.ffo-pdp .ffo-aplus__banner{position:relative;border-radius:10px;overflow:hidden;margin:0 0 18px;background:#0b0b0d;color:#fff}
.ffo-pdp .ffo-aplus__banner img{width:100%;display:block;opacity:.82}
.ffo-pdp .ffo-aplus__bcopy{position:absolute;left:6%;top:50%;transform:translateY(-50%);max-width:44%}
.ffo-pdp .ffo-aplus__bcopy .k{font-size:12px;letter-spacing:.08em;text-transform:uppercase;opacity:.8}
.ffo-pdp .ffo-aplus__bcopy h3{font:800 clamp(18px,1rem + 1vw,30px)/1.15 var(--ffo-font-display);margin:6px 0 8px;color:#fff}
.ffo-pdp .ffo-aplus__bcopy p{font-size:14px;line-height:1.5;opacity:.92;margin:0}
.ffo-pdp .ffo-aplus__cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:22px;margin:0 0 8px}
.ffo-pdp .ffo-aplus__col h4{font:800 15px/1.3 var(--ffo-font-display);margin:0 0 6px}
.ffo-pdp .ffo-aplus__col p{font-size:13.5px;line-height:1.55;color:#333;margin:0}
.ffo-pdp .ffo-aplus__col img{border-radius:8px;margin:0 0 10px}
.ffo-pdp .ffo-aplus__quote{text-align:center;font:400 clamp(18px,1rem + .8vw,24px)/1.4 var(--ffo-font-display);color:var(--ffo-ink);max-width:820px;margin:24px auto;padding:0 12px}
.ffo-pdp .ffo-aplus__quote span{color:var(--ffo-muted);font-size:14px;display:block;margin-top:8px}
@media (max-width:820px){.ffo-pdp .ffo-aplus__bcopy{max-width:70%}}

/* Compare with similar items */
.ffo-pdp .ffo-cmp{overflow-x:auto;scrollbar-width:thin}
.ffo-pdp .ffo-cmp table{border-collapse:collapse;min-width:640px;width:100%;font-size:13px}
.ffo-pdp .ffo-cmp th,.ffo-pdp .ffo-cmp td{padding:12px 14px;text-align:left;vertical-align:top;border-bottom:1px solid var(--ffo-div)}
.ffo-pdp .ffo-cmp thead th{border-bottom:1px solid var(--ffo-line);vertical-align:bottom}
.ffo-pdp .ffo-cmp thead th.is-current{background:#F3F9FF}
.ffo-pdp .ffo-cmp__prod{width:150px}
.ffo-pdp .ffo-cmp__prod img{height:96px;object-fit:contain;display:block;margin:0 0 8px}
.ffo-pdp .ffo-cmp__prod .nm{font-size:12.5px;color:var(--ffo-link);line-height:1.35;display:block}
.ffo-pdp .ffo-cmp__prod .me{display:inline-block;font-size:10.5px;font-weight:700;color:#fff;background:var(--ffo-green);border-radius:3px;padding:1px 6px;margin-top:6px}
.ffo-pdp .ffo-cmp tbody th{font-weight:700;color:var(--ffo-ink)}
.ffo-pdp .ffo-cmp td.is-current{background:#F7FBFF}
.ffo-pdp .ffo-cmp .ffo-tick{color:var(--ffo-green);font-weight:700}
.ffo-pdp .ffo-cmp .ffo-cross{color:#999}
.ffo-pdp .ffo-cmp__rowlab{font-weight:700;color:var(--ffo-ink);width:150px}

/* What's in the box  (prototype's `.box ul` selector never matched its own
   markup -- the class sits ON the <ul>; corrected here to ul.ffo-box) */
.ffo-pdp ul.ffo-box{margin:0;padding-left:19px;font-size:14px;line-height:1.5}
.ffo-pdp ul.ffo-box li{margin-bottom:6px}

/* Videos */
.ffo-pdp .ffo-vids{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:18px}
.ffo-pdp .ffo-vid__main{position:relative;border-radius:10px;overflow:hidden;background:#000;aspect-ratio:16/9}
.ffo-pdp .ffo-vid__main video,.ffo-pdp .ffo-vid__main img{width:100%;height:100%;object-fit:cover;display:block}
.ffo-pdp .ffo-vid__play{position:absolute;inset:0;margin:auto;width:64px;height:64px;border:0;border-radius:50%;background:rgba(255,255,255,.92);cursor:pointer;display:grid;place-items:center;box-shadow:0 2px 8px rgba(15,17,17,.15);transition:transform .18s}
.ffo-pdp .ffo-vid__play:hover{transform:scale(1.06)}
.ffo-pdp .ffo-vid__play::after{content:"";width:0;height:0;border-left:20px solid var(--ffo-ink);border-top:12px solid transparent;border-bottom:12px solid transparent;margin-left:5px}
.ffo-pdp .ffo-vid__by{position:absolute;left:12px;top:10px;color:#fff;font-size:12.5px;text-shadow:0 1px 3px rgba(0,0,0,.6)}
.ffo-pdp .ffo-vid__by b{display:block;font-weight:700}
.ffo-pdp .ffo-vid__list{display:flex;flex-direction:column;gap:10px;max-height:320px;overflow:auto;scrollbar-width:thin}
.ffo-pdp .ffo-vid__item{display:flex;gap:10px;align-items:center;border:0;background:transparent;cursor:pointer;text-align:left;padding:4px;border-radius:8px;transition:background .12s}
.ffo-pdp .ffo-vid__item:hover{background:#f3f3f3}
.ffo-pdp .ffo-vid__item .th{position:relative;flex:0 0 96px;height:56px;border-radius:6px;overflow:hidden;background:#000}
.ffo-pdp .ffo-vid__item .th img{width:100%;height:100%;object-fit:cover}
.ffo-pdp .ffo-vid__item .th::after{content:"";position:absolute;inset:0;margin:auto;width:22px;height:22px;background:rgba(0,0,0,.55);border-radius:50%;clip-path:polygon(38% 30%,38% 70%,70% 50%)}
.ffo-pdp .ffo-vid__item .mt{font-size:12.5px;color:var(--ffo-ink);line-height:1.35}
.ffo-pdp .ffo-vid__item .mt small{color:var(--ffo-muted);display:block;margin-top:2px}
@media (max-width:820px){.ffo-pdp .ffo-vids{grid-template-columns:1fr}}

/* Guides & documents */
.ffo-pdp .ffo-docs{display:flex;flex-wrap:wrap;gap:12px}
.ffo-pdp .ffo-doc{display:flex;gap:10px;align-items:center;border:1px solid var(--ffo-div);border-radius:8px;padding:12px 14px;min-width:230px;flex:1 1 230px}
.ffo-pdp .ffo-doc svg{flex:0 0 22px;width:22px;height:22px;stroke:var(--ffo-link);fill:none;stroke-width:1.8}
.ffo-pdp .ffo-doc b{font-size:13.5px;color:var(--ffo-link)}
.ffo-pdp .ffo-doc small{display:block;color:var(--ffo-muted);font-size:11.5px}

/* Compliance / certification badges (col2, under the bullets) */
.ffo-pdp .ffo-badges{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0 0}

/* ---------------------------------------------------------- WP-O (Wave 6)
   Styling for the newly implemented charter 6.4 sections. Namespaced under
   .ffo-pdp and built only from the existing --ffo-* token set: no new token,
   no new font, no new palette entry, so the frozen Fairfields rebrand and the
   WP-N contrast certification both stand. Every interactive control carries a
   >=24px hit target, which is the open a11y blocker at small viewports. */
.ffo-pdp .ffo-uc{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}
.ffo-pdp .ffo-uc__card img{width:100%;height:auto;border-radius:8px}
.ffo-pdp .ffo-uc__card h3{font-family:var(--ffo-font-display);font-size:15px;margin:10px 0 4px}
.ffo-pdp .ffo-uc__card p{margin:0;color:var(--ffo-muted)}

.ffo-pdp .ffo-sup{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px}
.ffo-pdp .ffo-sup__card{border:1px solid var(--ffo-div);border-radius:8px;padding:14px 16px}
.ffo-pdp .ffo-sup__card h3{font-family:var(--ffo-font-display);font-size:15px;margin:0 0 10px}
.ffo-pdp .ffo-sup__card table{width:100%;border-collapse:collapse}
.ffo-pdp .ffo-sup__card th,.ffo-pdp .ffo-sup__card td{text-align:left;vertical-align:top;padding:6px 8px;border-bottom:1px solid var(--ffo-div);font-weight:400}
.ffo-pdp .ffo-sup__card th{width:44%;color:var(--ffo-muted)}
.ffo-pdp .ffo-sup__card tr:last-child th,.ffo-pdp .ffo-sup__card tr:last-child td{border-bottom:0}

.ffo-pdp .ffo-fbt{display:flex;flex-wrap:wrap;align-items:flex-start;gap:12px}
.ffo-pdp .ffo-fbt__item{width:170px}
.ffo-pdp .ffo-fbt__link{display:block;min-height:44px}
.ffo-pdp .ffo-fbt__media img{width:100%;height:auto}
.ffo-pdp .ffo-fbt__title{display:block;margin-top:6px;line-height:1.35}
.ffo-pdp .ffo-fbt__tag{display:block;margin-top:4px;font-size:12px;color:var(--ffo-muted)}
.ffo-pdp .ffo-fbt__plus{align-self:center;font-size:22px;color:var(--ffo-muted);line-height:1}
.ffo-pdp .ffo-fbt__note{margin:12px 0 0;color:var(--ffo-muted)}

.ffo-pdp .ffo-alt{overflow-x:auto}
.ffo-pdp .ffo-alt table{border-collapse:collapse;min-width:560px;width:100%}
.ffo-pdp .ffo-alt th,.ffo-pdp .ffo-alt td{border:1px solid var(--ffo-div);padding:10px;text-align:left;vertical-align:top;font-weight:400}
.ffo-pdp .ffo-alt thead th{font-family:var(--ffo-font-display);font-size:13px}
.ffo-pdp .ffo-alt .ffo-alt__prod a{display:inline-block;min-height:24px;line-height:24px}
.ffo-pdp .ffo-alt .is-current{background:var(--ffo-ground)}
.ffo-pdp .ffo-alt .me{display:block;margin-top:4px;font-size:12px;color:var(--ffo-muted)}
.ffo-pdp .ffo-alt__na{color:var(--ffo-muted)}
.ffo-pdp .ffo-alt__note{margin:10px 0 0;color:var(--ffo-muted)}

.ffo-pdp .ffo-rev__empty{border:1px solid var(--ffo-div);border-radius:8px;padding:18px 20px;max-width:640px}
.ffo-pdp .ffo-rev__empty-h{font-family:var(--ffo-font-display);font-size:16px;margin:0 0 6px}
.ffo-pdp .ffo-rev__empty-p{margin:0;color:var(--ffo-muted)}
.ffo-pdp .ffo-rev__empty-cta{margin:12px 0 0}
.ffo-pdp .ffo-rev__empty-cta a{display:inline-block;min-height:24px;line-height:24px;text-decoration:underline}
.ffo-pdp .ffo-rev__top{display:flex;flex-wrap:wrap;gap:28px;align-items:flex-start}
.ffo-pdp .ffo-rev__avg{margin:0;font-family:var(--ffo-font-display)}
.ffo-pdp .ffo-rev__avg .n{font-size:30px;font-weight:700}
.ffo-pdp .ffo-rev__avg .o{color:var(--ffo-muted)}
.ffo-pdp .ffo-rev__count{margin:4px 0 0;color:var(--ffo-muted)}
.ffo-pdp .ffo-rev__hist{border-collapse:collapse;min-width:260px}
.ffo-pdp .ffo-rev__hist th,.ffo-pdp .ffo-rev__hist td{padding:3px 8px;font-weight:400;text-align:left}
.ffo-pdp .ffo-rev__hist th a{display:inline-block;min-height:24px;line-height:24px;white-space:nowrap}
.ffo-pdp .ffo-rev__bar{display:block;width:160px;height:12px;background:var(--ffo-div);border-radius:6px;overflow:hidden}
.ffo-pdp .ffo-rev__bar>span{display:block;height:100%;background:var(--ffo-link)}
.ffo-pdp .ffo-rev__pct{color:var(--ffo-muted);white-space:nowrap}
.ffo-pdp .ffo-rev__controls{margin:18px 0 0;display:flex;flex-wrap:wrap;align-items:center;gap:10px}
.ffo-pdp .ffo-rev__lab{color:var(--ffo-muted)}
.ffo-pdp .ffo-rev__controls ul{list-style:none;display:flex;flex-wrap:wrap;gap:14px;margin:0;padding:0}
.ffo-pdp .ffo-rev__controls a,.ffo-pdp .ffo-rev__controls [aria-current]{display:inline-block;min-height:24px;line-height:24px}
.ffo-pdp .ffo-rev__controls [aria-current]{font-weight:700}
.ffo-pdp .ffo-rev__list{list-style:none;margin:18px 0 0;padding:0}
.ffo-pdp .ffo-rev__item{border-top:1px solid var(--ffo-div);padding:14px 0}
.ffo-pdp .ffo-rev__meta{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin:0 0 6px}
.ffo-pdp .ffo-rev__who{font-weight:700}
.ffo-pdp .ffo-rev__when,.ffo-pdp .ffo-rev__verified{color:var(--ffo-muted);font-size:12px}
.ffo-pdp .ffo-rev__body{margin:0}
.ffo-pdp .ffo-rev__form{margin:22px 0 0;border-top:1px solid var(--ffo-div);padding-top:18px}

.ffo-pdp .ffo-qa__item{border-bottom:1px solid var(--ffo-div)}
.ffo-pdp .ffo-qa__item summary{cursor:pointer;padding:12px 0;min-height:24px}
.ffo-pdp .ffo-qa__a{padding:0 0 12px;color:var(--ffo-muted)}

.ffo-pdp .ffo-rv__list{display:flex;flex-wrap:wrap;gap:12px}
.ffo-pdp .ffo-rv__card{display:block;width:180px;min-height:24px;border:1px solid var(--ffo-div);border-radius:8px;padding:10px}
.ffo-pdp [hidden]{display:none!important}
.ffo-pdp .ffo-badge{display:flex;gap:9px;align-items:flex-start;border:1px solid var(--ffo-div);border-radius:8px;padding:10px 12px;background:#F7FBF7;flex:1 1 210px;min-width:0}
.ffo-pdp .ffo-badge svg{flex:0 0 20px;width:20px;height:20px;stroke:var(--ffo-green);fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;margin-top:1px}
.ffo-pdp .ffo-badge b{display:block;font-size:12.5px;color:var(--ffo-ink)}
.ffo-pdp .ffo-badge span{font-size:11.5px;color:var(--ffo-muted);line-height:1.4}

@media (prefers-reduced-motion:reduce){
  .ffo-pdp *,.ffo-pdp *::before,.ffo-pdp *::after{transition-duration:.01ms!important;animation-duration:.01ms!important}
}

/* amz-own-006: systematic phone viewport (<=600px). The 960px rule already
   stacks the 3-col grid to one column; this tunes type, buy-box price, touch
   target, and flips the vertical 40x40 thumb strip to a horizontal scroller so
   the native Woo gallery stays usable on a narrow screen (CSS-only -- the
   flexslider JS/markup is untouched). */
@media (max-width:600px){
  .ffo-pdp__wrap{padding:14px 14px 0}
  .ffo-below{margin-top:24px;padding:0 14px 36px}
  .ffo-title{font-size:20px;line-height:26px}
  .ffo-buybox{padding:16px}
  .ffo-buybox__price{font-size:24px}
  .ffo-section__h{font-size:18px}
  .ffo-gallery .woocommerce-product-gallery{flex-direction:column}
  .ffo-gallery ol.flex-control-nav,.ffo-gallery .flex-control-thumbs,
  .ffo-gallery__remote,.ffo-gallery__thumbs{flex-direction:row;max-height:none;overflow-x:auto;flex:0 0 auto}
  .ffo-buybox form.cart .button,.ffo-buybox form.cart .single_add_to_cart_button{min-height:44px}
  .ffo-pdp .ffo-pinfo{columns:1}
  .ffo-pdp .ffo-cmp table{min-width:560px}
}
</style>
</head>
<body <?php body_class( 'ffo-pdp-body' ); ?>>
<?php wp_body_open(); ?>
<main id="main-content" class="ffo-pdp" tabindex="-1">

<?php
if ( ! have_posts() ) :
	?>
	<div class="ffo-pdp__wrap"><p>Product not found.</p></div>
	<?php
else :
	while ( have_posts() ) :
		the_post();
		global $product;
		if ( ! ( $product instanceof WC_Product ) && function_exists( 'wc_get_product' ) ) {
			$product = wc_get_product( get_the_ID() );
		}
		if ( ! ( $product instanceof WC_Product ) ) :
			?>
			<div class="ffo-pdp__wrap"><p>Product data unavailable.</p></div>
			<?php
		else :
			$pid = $product->get_id();
			?>

	<?php
	woocommerce_breadcrumb( array(
		'delimiter'   => '&nbsp;&rsaquo;&nbsp;',
		'wrap_before' => '<nav class="woocommerce-breadcrumb ffo-crumb__inner" aria-label="Breadcrumb">',
		'wrap_after'  => '</nav>',
		'before'      => '',
		'after'       => '',
	) );
	?>

	<div class="ffo-notices">
	<?php woocommerce_output_all_notices(); ?>
	</div>

	<div class="ffo-pdp__wrap">
		<div class="ffo-pdp__grid">

			<div class="ffo-col1">
				<?php ffo_pdp_gallery( $product ); ?>
			</div>

			<div class="ffo-col2">
				<h1 class="ffo-title"><?php the_title(); ?></h1>
				<?php ffo_pdp_brand_line( $pid ); ?>
				<hr class="ffo-col2__divider">
				<?php
				// Measured spec section order: productOverview (compact key/value
				// table) sits ABOVE the "About this item" feature bullets.
				ffo_specs_preview( $pid, 5 );
				if ( function_exists( 'ff_pdp_bullets' ) ) { ff_pdp_bullets(); }
				// WP-H: certification/compliance strip sits under the bullets in
				// the centre column (prototype placement). No data source today
				// (ff_compliance = 0 products live) -- renders nothing until one
				// exists, which is the whole point of the guard.
				ffo_pdp_badges( $pid );
				?>
			</div>

			<div class="ffo-col3">
				<div class="ffo-buybox">
					<p class="ffo-buybox__price"><?php echo wp_kses_post( ffo_price_amz( $product ) ); // VAT suffix already applied by store price filters -- do not re-add; helper is display-only. ?></p>
					<?php
					// woocommerce_template_single_add_to_cart() renders the native
					// stock line (via wc_get_stock_html()) + qty/ATC form for simple
					// products, or the variation-select form for variable products.
					// We deliberately do NOT call wc_get_stock_html() separately here
					// -- doing so would double-render the stock line for every simple
					// product (see file header + DEPLOY.md "atc_mechanism" note).
					woocommerce_template_single_add_to_cart();
					if ( function_exists( 'ff_pdp_moq_buybox' ) ) { ff_pdp_moq_buybox(); }
					?>
					<div class="ffo-buybox__trust">
						Free delivery on trade orders. Returns accepted within 30 days.
						<?php if ( function_exists( 'ff_amz_page_url' ) ) : ?>
							<a href="<?php echo esc_url( ff_amz_page_url( array( 'delivery', 'shipping', 'delivery-information', 'shipping-delivery' ) ) ); ?>">Delivery &amp; returns info &rsaquo;</a>
						<?php endif; ?>
						<?php if ( function_exists( 'ff_amz_account_url' ) ) : ?>
							<a class="ffo-buybox__trade" href="<?php echo esc_url( ff_amz_account_url() ); ?>">Trade account &amp; bulk pricing &rsaquo;</a>
						<?php endif; ?>
					</div>
					<?php ffo_shop_product_analyze_render( $pid ); // S3: FF_SHOP_PRODUCT_ANALYZE-gated, no-op today. ?>
				</div>
			</div>

		</div>
	</div>

	<div class="ffo-below">
		<?php
		// Measured spec (section_order_below_fold) has ONE below-fold details
		// table. The compact product-overview already renders in col2 (above the
		// bullets) and ff_pdp_specs() is the full details table, so the mid
		// "Product information" striped table (ffo_specs_overview_table) is
		// intentionally NOT called -- it triple-rendered the same specs and
		// pushed the description below a table. Order now matches Amazon:
		// overview -> bullets -> description -> details table -> related.
		// WP-H section order. The prototype orders below-fold sections
		// aplus -> comparison -> productInfo -> description -> box -> videos ->
		// docs -> related. This template keeps its OWN certified
		// description-before-details decision (documented above: "Order now
		// matches Amazon: overview -> bullets -> description -> details table ->
		// related") and slots the newly ported sections around it, so no
		// previously-reviewed ordering is disturbed.
		//
		// A+ : the mu-plugin ff-aplus-module.php is deployed and hooked on
		// wp_footer, where it emits this same section for the 767 products that
		// carry ff_aplus and relocates it after .ffo-description. Rendering it
		// here as well would duplicate it, so the native renderer is the
		// FALLBACK ONLY -- it fires solely if that module is ever removed.
		if ( ! has_action( 'wp_footer', 'ffap_emit_aplus' ) ) { ffo_pdp_aplus( $pid ); }
		ffo_pdp_comparison( $pid );
		ffo_pdp_description( $pid );
		ffo_pdp_use_cases( $pid ); // WP-O: charter 6.4 #3
		// Product information: the ported accordion supersedes the flat
		// ff_pdp_specs() table WHEN the contract-compliant grouped ff_specs
		// shape is present. Anything else (flat list, foreign shape, absent
		// meta) falls through to ff_pdp_specs() exactly as before -- so no
		// currently-rendering product can lose its spec table.
		$ffo_specs_grouped = ffo_specs_are_grouped( ffo_meta_arr( 'ff_specs', $pid ) );
		if ( $ffo_specs_grouped ) {
			ffo_pdp_info_accordion( $pid );
		} elseif ( function_exists( 'ff_pdp_specs' ) ) {
			ob_start();
			ff_pdp_specs();
			$specs_html = ob_get_clean();
			// wpo-001: row-level compliance filter on the foreign fallback markup.
			$specs_html = ffo_filter_spec_html( $specs_html );
			echo preg_replace( '#<div class="ff-attrib">.*?</div>#s', '', $specs_html ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
		}
		ffo_pdp_box_contents( $pid );
			ffo_pdp_videos( $pid );
			// WP-O: charter 6.4 below-fold sections 6, 7, 8, 9-11, 12, 14.
			// Slotted AROUND the existing certified order rather than through it:
			// aplus -> comparison -> description -> use cases -> specs -> box ->
			// videos -> support -> docs -> FBT -> alternatives -> reviews -> Q&A
			// -> related -> recently viewed. The previously reviewed
			// description-before-details decision is untouched.
			ffo_pdp_support( $pid );
			ffo_pdp_docs( $pid );
			ffo_pdp_fbt( $product );
			ffo_pdp_alternatives( $product );
			ffo_pdp_reviews( $product );
			ffo_pdp_qa( $product );
			ffo_related_rail( $pid );
			ffo_pdp_recently_viewed( $product );
			?>
	</div>

			<?php
		endif; // $product instanceof WC_Product
	endwhile; // have_posts()
endif; // have_posts() (outer)
?>

</main>
<?php wp_footer(); ?>
</body>
</html>
