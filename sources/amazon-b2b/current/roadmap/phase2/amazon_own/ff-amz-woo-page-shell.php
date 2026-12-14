<?php
/**
 * ff-amz-woo-page-shell.php  --  shop.exsel.ai OWN Amazon-anatomy shell for the
 * WooCommerce transactional PAGES: Cart, Checkout, My Account.
 * Task card: amz-own-005  (KNOWN GAP #3)
 *
 * WHY A SHELL (same winning pattern as ff-amz-own-shop-shell.php): the three
 * thin theme-root templates page-cart.php / page-checkout.php / page-my-account.php
 * each `require` THIS one file, so there is exactly ONE implementation -- no
 * drift, DRY. This file is inert unless required by one of those wrappers (its
 * name is not in any template hierarchy WordPress resolves directly).
 *
 * WHY page-{slug}.php AND NOT page.php: page-{slug}.php is selected by WordPress
 * ONLY for the page with that exact slug, so this Amazon treatment applies to
 * cart / checkout / my-account and NOTHING else -- every other WP page keeps
 * rendering through Electro. Blast radius is three pages, and rollback is a
 * single-file delete per page (instant revert to Electro). If a store uses a
 * different slug (e.g. "account"), the matching page simply falls through to
 * Electro (fail-open, never fatal) until the wrapper is renamed.
 *
 * HOW WOO MECHANICS STAY 100% INTACT (HARD CONSTRAINT 5/6): this shell renders
 * the page's own content via the native loop + the_content(). The cart form,
 * checkout form, payment box, coupon form, and account endpoints are produced
 * by WooCommerce's own shortcodes/blocks INSIDE the_content() -- their form
 * actions, nonces, AJAX classes, and selectors are never touched. This file
 * ONLY wraps that native output and styles it (inline, cache-proof CSS) to the
 * measured Amazon geometry/colours. WC shortcodes print their own notices, so
 * this shell does NOT emit a second notices region (avoids duplicates).
 *
 * SAFETY RULE (absolute): never calls get_header()/get_footer()/get_sidebar().
 * Self-contained doctype -> wp_head -> body -> wp_body_open (fires sitewide
 * chrome) -> content -> wp_footer. See ff-amz-own-shop-shell.php header for the
 * full incident history.
 *
 * Token source of truth: reports/roadmap/phase2/amazon_measured_spec.json
 * (shared_tokens). DMCC: no was-prices/badges/stars -- del suppressed below.
 * VAT: all prices come from Woo (VAT-inclusive site config); no VAT text added.
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

$ffw_title = wp_get_document_title();
?><!doctype html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo( 'charset' ); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1">
<?php wp_head(); ?>
<style>
/* ---- ffo design tokens: ONE canonical set (consolidated 2026-07-26) ----
   AUTHORITATIVE COPY LIVES HERE. The identical block is mirrored byte-for-
   byte into ff-amz-own-shop-shell.php and single-product.php. Those three
   files are independent TOP-LEVEL shells -- exactly one of them renders on
   any given request, so they never compete in the cascade; the duplication
   is a maintenance concern, not a specificity one.
   Before 2026-07-26 the three copies had DRIFTED: this file alone defined
   --ffo-ground, the other two alone defined --ffo-font-display. They are
   now unified on the union set, so every token resolves identically on
   every page type and the blocks can be hash-compared across the three
   files. Collapsing them into a single required partial is deliberately
   NOT done here -- see the blocker in reports/WP-C-fairfields-v7-report.md
   ("Checkout fix v2"): it needs a 10th deployed file plus a PHP runtime to
   lint the new require, and neither exists on this build box; a partial
   that failed to upload would fatal every page instead of failing open,
   which is the property this shell architecture was built on.
   Value source of truth: reports/roadmap/phase2/amazon_measured_spec.json
   (shared_tokens). --ffo-font-display = the sitewide Mulish (Ember-alike,
   SIL-OFL) already @font-face'd globally by the chrome (ff-amz-chrome.php),
   self-fallbacking to Arial if the woff2 are absent. */
/* wpn-004 (task 2b): the :root block that stood here is now emitted ONCE by
   ff-amz-tokens.php at wp_head priority 9994 (see functions.php). Values were
   lifted verbatim -- this is a de-duplication, not a restyle. */

*{box-sizing:border-box}
html,body{margin:0;padding:0}
/* display/margin are re-asserted here (not just in html,body above) because
   the theme ships page-state-scoped body rules -- e.g. body.search is
   display:flex -- that outrank the element selector and turn every top-level
   block of this shell into a shrink-to-fit flex item. See the matching note
   in ff-amz-own-shop-shell.php, where that exact rule was measured live. */
body.ffo-woo-body{font-family:var(--ffo-font)!important;font-size:14px;line-height:1.4;color:var(--ffo-ink)!important;background:var(--ffo-ground)!important;color-scheme:light;display:block!important;margin:0!important}
.ffo-woo a{color:var(--ffo-link);text-decoration:none}
.ffo-woo a:hover{color:var(--ffo-linkH);text-decoration:underline}
.ffo-woo img{max-width:100%;height:auto}

/* DMCC backstop: never any strike-through was-price, sale badge or rating. */
.ffo-woo del,.ffo-woo .onsale,.ffo-woo .star-rating,.ffo-woo .woocommerce-product-rating{display:none!important}

/* ---- crumb + page frame ---- */
.ffo-woo__crumb{background:#fff;border-bottom:1px solid var(--ffo-div)}
.ffo-woo__crumb .woocommerce-breadcrumb{max-width:1465px;margin:0 auto;padding:10px 20px;font-size:12px;color:var(--ffo-muted)}
.ffo-woo__crumb .woocommerce-breadcrumb a{color:var(--ffo-link)}
.ffo-woo__wrap{max-width:1465px;margin:0 auto;padding:24px 20px 56px}
.ffo-woo__h1{font:700 28px/1.3 var(--ffo-font);margin:0 0 20px;color:var(--ffo-ink)}
.ffo-woo .woocommerce{max-width:100%}

/* ---- shared notices ---- */
.ffo-woo .woocommerce-message,.ffo-woo .woocommerce-info,.ffo-woo .woocommerce-error{
  list-style:none;margin:0 0 18px;padding:12px 16px;border-left:4px solid var(--ffo-link);
  background:#fff;color:var(--ffo-ink);font-size:14px;border-radius:4px;box-shadow:0 1px 2px rgba(15,17,17,.06)}
.ffo-woo .woocommerce-error{border-left-color:var(--ffo-red)}
.ffo-woo .woocommerce-message .button,.ffo-woo .woocommerce-info .button{float:right}

/* ---- buttons: primary = yellow pill, secondary = Amazon grey ---- */
.ffo-woo .button,.ffo-woo button.button,.ffo-woo input.button{
  background:#f7f8f8;border:1px solid var(--ffo-line);border-radius:8px;color:var(--ffo-ink);
  padding:9px 16px;font:400 14px/1 var(--ffo-font);cursor:pointer;box-shadow:0 1px 0 rgba(15,17,17,.05);
  transition:background .12s ease}
.ffo-woo .button:hover{background:#e7e9ec;color:var(--ffo-ink);text-decoration:none}
.ffo-woo .checkout-button,
.ffo-woo #place_order,
.ffo-woo .wc-proceed-to-checkout .button,
.ffo-woo form.login button.button,
.ffo-woo form.woocommerce-form-login button.button,
.ffo-woo form.register button.button,
.ffo-woo .woocommerce-form-login__submit,
.ffo-woo .woocommerce-form-register__submit{
  background:var(--ffo-cta)!important;border:1px solid var(--ffo-ctaB)!important;border-radius:var(--ff-radius-sm,8px);
  color:var(--ffo-ink)!important;font-weight:700;padding:12px 22px;box-shadow:0 2px 5px rgba(15,17,17,.08);width:auto}
.ffo-woo .checkout-button:hover,.ffo-woo #place_order:hover,
.ffo-woo .wc-proceed-to-checkout .button:hover{background:#E8B71C!important}

/* ---- inputs: Amazon bordered fields with a focus ring ---- */
.ffo-woo input[type=text],.ffo-woo input[type=email],.ffo-woo input[type=tel],
.ffo-woo input[type=password],.ffo-woo input[type=number],.ffo-woo textarea,
.ffo-woo select,.ffo-woo .select2-selection{
  width:100%;border:1px solid #888C8C;border-radius:8px;padding:8px 10px;font:400 15px/1.3 var(--ffo-font);
  background:#fff!important;color:var(--ffo-ink)!important;box-shadow:0 1px 2px rgba(15,17,17,.08) inset}
.ffo-woo input:focus,.ffo-woo textarea:focus,.ffo-woo select:focus{
  outline:0;border-color:#036B72;box-shadow:0 0 0 3px rgba(0,113,133,.25)}
.ffo-woo button.show-password-input{min-width:24px;min-height:24px}
.ffo-woo label{font-size:13px;color:var(--ffo-ink)}
.ffo-woo .required{color:var(--ffo-red);text-decoration:none}

/* ---- price colour lock (Woo amount nodes) ---- */
.ffo-woo .woocommerce-Price-amount,.ffo-woo .amount,.ffo-woo bdi{color:var(--ffo-ink)!important}

/* ---- CONTRAST LOCK -- added 2026-07-26 (LIVE-DOM VERIFIED) --------------
   Found while verifying the checkout column fix: the theme runs an
   `electro-dark` body variant whose text rules outrank this shell's, so the
   summary card -- which our own CSS correctly paints #fff -- was rendering
   its table text at #D9D9D9. Measured live: #order_review background
   rgb(255,255,255) vs .shop_table colour rgb(217,217,217) = ~1.3:1 contrast,
   i.e. the order lines, subtotal, shipping and VAT were effectively
   invisible; the billing inputs were likewise #212121 despite the
   `background:#fff` this shell already declares for them.
   This is the SAME failure class as the 144px width bug above -- the
   shell's own declared intent being silently defeated on specificity, not
   a new design decision -- so the fix is to re-assert the existing intent
   with !important rather than to restyle anything. Links keep their teal
   (--ffo-link) and the CTA keeps its yellow: neither is touched here. */
.ffo-woo #order_review,.ffo-woo #order_review *:not(a):not(.button),
.ffo-woo .cart_totals,.ffo-woo .cart_totals *:not(a):not(.button),
.ffo-woo #order_review_heading,.ffo-woo #order_review_heading_v2,
.ffo-woo #payment,.ffo-woo #payment *:not(a):not(.button){color:var(--ffo-ink)!important}
.ffo-woo #order_review a:not(.button),.ffo-woo .cart_totals a:not(.button){color:var(--ffo-link)!important}
/* the wrapper is pure layout -- let the white card inside define the surface */
.ffo-woo .order-review-wrapper{background:transparent!important}

/* ---- CART PRODUCT-TABLE contrast lock -- added 2026-07-26 (LIVE-DOM VERIFIED)
   Codex QA round-3 HIGH. The lock above covers the summary surfaces
   (#order_review / .cart_totals / #payment) but NOT the cart LINE-ITEM table,
   so the populated cart's product names, prices, quantities and subtotals were
   still being painted by the theme's dark variant.
   ROOT CAUSE (measured live, not inferred): body.electro-dark resolves
   --bs-ec-dark-body to rgb(217,217,217) and applies it to the line-item cells,
   which land on this shell's own white table -> rgb(217,217,217) on
   rgb(255,255,255) = 1.41:1 for EVERY td (product-remove, product-thumbnail,
   product-name, product-price, product-quantity, product-subtotal). The header
   row was never affected: `.shop_table.cart th` above sets --ffo-muted (6.78:1).
   MOBILE LABELS: Electro renders the stacked-table labels as
   `table.shop_table.shop_table_responsive tr td::before {content:attr(data-title)}`
   at <=575.98px, and that rule declares NO colour -- the pseudo-element
   INHERITS from its td. Fixing the cell therefore fixes the label; the explicit
   ::before rule below is belt-and-braces for future theme changes.
   Measured after this block, at the live cascade: every cell and every mobile
   label 1.41:1 -> 18.94:1. Links are deliberately re-asserted rather than
   swept up by the `*` rule: the product link keeps --ffo-link (5.67:1) and the
   remove control keeps --ffo-red (6.64:1). The hover rule carries !important
   because `body.electro-dark table.cart .product-name a:hover` (0,4,3)
   outranks this shell's unweighted selector. Same failure class as the locks
   above -- re-asserting declared intent on specificity, not a restyle. */
.ffo-woo .shop_table.cart td,
.ffo-woo .shop_table.cart td *:not(a):not(.button):not(.remove),
.ffo-woo .shop_table.cart tbody th{color:var(--ffo-ink)!important}
.ffo-woo .shop_table.cart td::before{color:var(--ffo-ink)!important}
.ffo-woo .shop_table.cart .product-name a{color:var(--ffo-link)!important}
.ffo-woo .shop_table.cart .product-name a:hover,
.ffo-woo .shop_table.cart .product-name a:focus{color:var(--ffo-linkH)!important}

/* ================= CART ================= */
.ffo-woo .shop_table.cart{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--ffo-line);border-radius:8px;overflow:hidden}
.ffo-woo .shop_table.cart th{text-align:left;font:700 13px/1.3 var(--ffo-font);color:var(--ffo-muted);
  padding:12px 14px;border-bottom:1px solid var(--ffo-div);background:#fafafa}
.ffo-woo .shop_table.cart td{padding:16px 14px;border-bottom:1px solid var(--ffo-div);vertical-align:middle}
.ffo-woo .shop_table.cart tr:last-child td{border-bottom:0}
.ffo-woo .cart_item .product-thumbnail img{width:80px;height:auto;object-fit:contain}
.ffo-woo .cart_item .product-name a{font:400 15px/20px var(--ffo-font);color:var(--ffo-link)}
.ffo-woo .cart_item .product-name a:hover{color:var(--ffo-linkH)}
.ffo-woo .product-remove a.remove{color:var(--ffo-red)!important;font-size:20px;font-weight:400;line-height:1}
.ffo-woo .quantity input.qty{width:64px;text-align:center}
.ffo-woo .cart .actions{padding:16px 0 0;display:flex;flex-wrap:wrap;gap:12px;align-items:center}
.ffo-woo .cart .actions .coupon{display:flex;gap:8px;align-items:center}
.ffo-woo .cart .actions .coupon input#coupon_code{width:170px}
/* wpo-003 (founder screenshot 2026-08-19): "Apply coupon" overlapped "Update
   cart" -- the coupon block is a flex child of td.actions and got SHRUNK to
   154px (measured), so its Apply button spilled over the neighbour. Forbid
   the squeeze and push Update cart to the row's far edge; flex-wrap on the
   parent already handles narrow widths. Woo core also floats .coupon left,
   which fights the flex row -- neutralise it. */
.ffo-woo .cart .actions .coupon{float:none;flex:0 0 auto;width:auto!important;min-width:max-content}
.ffo-woo .cart .actions button[name=update_cart]{margin-left:auto}
/* wpo-004: Dokan renders an empty "Vendor:" meta row on cart/checkout line
   items (single-vendor presentation, founder: ignore Dokan). Hide the pair. */
.ffo-woo dt.variation-Vendor,.ffo-woo dd.variation-Vendor{display:none!important}

/* Amazon two-column: items left, sticky summary right (>=901px) */
.ffo-woo--cart .woocommerce{max-width:1465px;margin:0 auto}
@media(min-width:901px){
  .ffo-woo--cart .woocommerce{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:28px;align-items:start}
  .ffo-woo--cart .woocommerce>.woocommerce-cart-form{grid-column:1;grid-row:2}
  .ffo-woo--cart .woocommerce>.cart-collaterals{grid-column:2;grid-row:2}
  .ffo-woo--cart .woocommerce>.woocommerce-notices-wrapper,
  .ffo-woo--cart .woocommerce>.woocommerce-message,
  .ffo-woo--cart .woocommerce>.woocommerce-info,
  .ffo-woo--cart .woocommerce>.woocommerce-error{grid-column:1/-1;grid-row:1}
}
/* Cart totals containment -- fix 2026-07-26 (LIVE-DOM VERIFIED).
   Measured live at 1440 AND 1024: 188px of horizontal page overflow, with
   .cart_totals' right edge 187.5px past the viewport. Cause is a leftover
   Bootstrap grid-row/offset pattern the theme still ships on these two
   nodes, which our earlier `width:100%!important` then amplified:
     .cart-collaterals -> display:flex + margin-left/right:-15px  (negative
       row gutters, so it renders 330px inside its own 300px grid track)
     .cart_totals      -> margin-left:58.333% (a col-offset-7), which against
       that 330px box resolves to the measured 192.5px push; width:100% then
       makes it a further 330px wide, so it ends 192.5px outside the track.
   Fix = stop treating the collaterals box as a Bootstrap row: force normal
   block flow, zero the gutter/offset margins, and contain every child to
   the track. Mobile benefits too (the same offsets caused a 3px overflow at
   375px) and nothing here is breakpoint-gated because the defect is not. */
.ffo-woo .cart-collaterals{display:block!important;width:100%!important;max-width:100%!important;min-width:0;
  margin-left:0!important;margin-right:0!important;float:none!important}
.ffo-woo .cart-collaterals>*{width:100%!important;max-width:100%!important;min-width:0;
  margin-left:0!important;margin-right:0!important;float:none!important}
.ffo-woo .cart-collaterals .cart_totals{width:100%!important;float:none!important}
.ffo-woo .cart_totals{background:#fff;border:1px solid var(--ffo-line);border-radius:8px;padding:18px}
.ffo-woo .cart_totals h2{font:700 18px/1.3 var(--ffo-font);margin:0 0 12px}
.ffo-woo .cart_totals table{width:100%;border-collapse:collapse}
.ffo-woo .cart_totals th,.ffo-woo .cart_totals td{padding:8px 0;font-size:14px;border-bottom:1px solid var(--ffo-div);text-align:left}
.ffo-woo .cart_totals .order-total .amount{font-size:20px;font-weight:700}
.ffo-woo .wc-proceed-to-checkout{padding:14px 0 0}
.ffo-woo .wc-proceed-to-checkout .checkout-button{display:block;text-align:center;width:100%}

/* ================= CHECKOUT ================= */
.ffo-woo--checkout form.checkout{max-width:1465px;margin:0 auto}
@media(min-width:901px){
  .ffo-woo--checkout form.checkout.woocommerce-checkout{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:36px;align-items:start}
  /* wpo-005 (founder screenshot 2026-08-19): woocommerce-gateway-stripe now
     injects express-checkout children at the TOP of form.checkout; the
     visible zero-height <wc-order-attribution-inputs> became a real grid
     item, auto-took row 1 col 1, and the column-locked #customer_details
     could then only auto-place into row 2 -- BELOW the 1430px order column
     (the measured 1466px void). Strays span both columns in a collapsing
     row 1; the two real columns are pinned to row 2 explicitly. The
     wrapper/fail-safe rules below carry the matching row numbers. */
  .ffo-woo--checkout form.checkout.woocommerce-checkout>*{grid-column:1/-1}
  .ffo-woo--checkout form.checkout>wc-order-attribution-inputs{display:none}
  .ffo-woo--checkout #customer_details{grid-column:1;grid-row:2/span 2;width:100%}
  /* Checkout summary column -- fix v2, 2026-07-26 (LIVE-DOM VERIFIED).
     SUPERSEDES the v1 "WORK PACKAGE G" fix that previously sat here.

     WHY v1 WAS A NO-OP ON THIS SITE: v1 targeted #order_review_heading and
     #order_review as DIRECT children of form.checkout -- genuine classic
     WooCommerce markup, and what a hand-built static fixture reproduces,
     but NOT what fairfields.shop actually rendered. The real live tree
     (captured 2026-07-26 from a populated checkout) is:

         form.checkout.woocommerce-checkout   <- our grid container
           |- div#customer_details            <- grid item, column 1
           |- h3#order_review_heading         <- grid item, "Your order",
           |                                     a LEGACY DUPLICATE that the
           |                                     theme already display:none's
           |- div.order-review-wrapper        <- grid item  ** THE REAL ONE **
                |- h3#order_review_heading_v2
                |- div#order_review

     `grid-column`/`grid-row` only affect real grid items, so v1's rule on
     #order_review (a GRANDchild here) never applied. The actual grid item
     is .order-review-wrapper, which v1 never named; it carries a leftover
     Bootstrap-era explicit `width:40%` plus 15px side padding and a 6px
     left margin from the theme, and 40% of this 360px track is exactly the
     144px crush measured live at both 1440 and 1024.

     WHAT THIS BLOCK DOES: places and resets THE WRAPPER (the real grid
     item), and keeps the classic-markup rules as a fail-safe for stores or
     future WooCommerce/theme updates that render the un-wrapped shape --
     the two shapes never co-exist, so both rule sets are safe together.
     The legacy duplicate heading is neutralized ONLY when the wrapper shape
     is present (:has), so classic markup still shows its one real heading
     rather than losing it. Explicit width/margin/padding resets carry
     !important because wp_head() prints theme/Woo CSS before this block.
     Mobile is untouched: the whole block is gated to min-width:901px, and
     below that the form is not a grid at all (wrapper measured 351px at
     375px viewport -- correct, stacked). */
  .ffo-woo--checkout form.checkout:has(>.order-review-wrapper)>#order_review_heading{display:none!important}
  .ffo-woo--checkout form.checkout>.order-review-wrapper{
    grid-column:2;grid-row:2;width:100%!important;max-width:100%!important;min-width:0;
    margin-left:0!important;margin-right:0!important;padding-left:0!important;padding-right:0!important;
    float:none!important;box-sizing:border-box}
  .ffo-woo--checkout .order-review-wrapper>#order_review_heading_v2{
    margin-top:0;width:100%!important;max-width:100%!important;
    margin-left:0!important;margin-right:0!important;float:none!important;box-sizing:border-box}
  .ffo-woo--checkout .order-review-wrapper>#order_review{
    width:100%!important;max-width:100%!important;min-width:0;
    margin-left:0!important;margin-right:0!important;float:none!important;box-sizing:border-box}
  /* fail-safe: classic (un-wrapped) WooCommerce checkout markup */
  .ffo-woo--checkout form.checkout>#order_review_heading{
    grid-column:2;grid-row:2;margin-top:0;width:100%!important;max-width:100%!important;
    margin-left:0!important;margin-right:0!important;float:none!important;box-sizing:border-box}
  .ffo-woo--checkout form.checkout>#order_review{
    grid-column:2;grid-row:3;width:100%!important;max-width:100%!important;min-width:0;
    margin-left:0!important;margin-right:0!important;float:none!important;box-sizing:border-box}
}
.ffo-woo #customer_details .col-1,.ffo-woo #customer_details .col-2{width:100%;float:none;padding:0;margin:0 0 20px}
.ffo-woo #customer_details h3,.ffo-woo #order_review_heading,.ffo-woo #order_review_heading_v2{font:700 18px/1.3 var(--ffo-font);margin:0 0 14px;padding-bottom:8px;border-bottom:1px solid var(--ffo-div)}
.ffo-woo .form-row{margin:0 0 14px}
.ffo-woo #order_review{background:#fff;border:1px solid var(--ffo-line);border-radius:8px;padding:18px}
.ffo-woo #order_review .shop_table{width:100%;border-collapse:collapse}
.ffo-woo #order_review .shop_table th,.ffo-woo #order_review .shop_table td{padding:8px 0;font-size:14px;border-bottom:1px solid var(--ffo-div);text-align:left}
.ffo-woo #order_review .order-total .amount{font-size:20px;font-weight:700}
.ffo-woo #payment{background:#fbfbfb;border-radius:8px;margin-top:14px}
.ffo-woo #payment ul.payment_methods{list-style:none;margin:0;padding:8px 0;border-bottom:1px solid var(--ffo-div)}
.ffo-woo #payment .place-order{padding:14px 0 0}
.ffo-woo #place_order{width:100%;text-align:center}

/* ================= MY ACCOUNT ================= */
.ffo-woo--account .woocommerce{max-width:1465px;margin:0 auto}
/* WP-O wpo-002: WooCommerce gives #customer_login a -3px row gutter. The
   matching parent padding contains that gutter without flattening it, fixing
   the measured 3px document overflow at 320px and 375px. Scope stays account-
   only so the shared shell cannot alter cart or checkout geometry. */
.ffo-woo--account .customer-login-form{padding-left:3px;padding-right:3px}
@media(min-width:901px){
  .ffo-woo--account .woocommerce-account .woocommerce{display:grid;grid-template-columns:260px minmax(0,1fr);gap:32px;align-items:start}
}
.ffo-woo .woocommerce-MyAccount-navigation ul{list-style:none;margin:0;padding:0;background:#fff;border:1px solid var(--ffo-line);border-radius:8px;overflow:hidden}
.ffo-woo .woocommerce-MyAccount-navigation li{margin:0;border-bottom:1px solid var(--ffo-div)}
.ffo-woo .woocommerce-MyAccount-navigation li:last-child{border-bottom:0}
.ffo-woo .woocommerce-MyAccount-navigation li a{display:block;padding:12px 16px;color:var(--ffo-ink);font-size:14px}
.ffo-woo .woocommerce-MyAccount-navigation li a:hover{background:#f7f8f8;text-decoration:none;color:var(--ffo-linkH)}
.ffo-woo .woocommerce-MyAccount-navigation li.is-active a{font-weight:700;background:#f0f2f2;box-shadow:inset 3px 0 0 var(--ffo-cta)}
.ffo-woo .woocommerce-MyAccount-content{background:#fff;border:1px solid var(--ffo-line);border-radius:8px;padding:24px}
.ffo-woo .woocommerce-MyAccount-content .woocommerce-Address{margin-bottom:16px}

/* login / register cards (logged-out account page) */
.ffo-woo .u-columns#customer_login{display:flex;flex-wrap:wrap;gap:24px}
.ffo-woo .u-columns#customer_login .u-column1,
.ffo-woo .u-columns#customer_login .u-column2{flex:1 1 300px;background:#fff;border:1px solid var(--ffo-line);border-radius:8px;padding:22px}
.ffo-woo #customer_login h2{font:700 18px/1.3 var(--ffo-font);margin:0 0 16px}
.ffo-woo .woocommerce-form-login,.ffo-woo .woocommerce-form-register{margin:0}

/* ---- responsive: single column, larger touch targets ---- */
@media(max-width:900px){
  .ffo-woo__wrap{padding:18px 16px 44px}
  .ffo-woo__h1{font-size:24px}
  .ffo-woo .cart .actions{gap:10px}
}
@media(max-width:600px){
  .ffo-woo__wrap{padding:14px 12px 36px}
  .ffo-woo__h1{font-size:21px}
  .ffo-woo .shop_table.cart th{display:none}
  /* MOBILE STACKED-TABLE FALLBACK -- S3 revision-3 correction (response-S3.json
     finding F1, HIGH). Root cause (measured): this shell hides the cart
     table's <th> at this breakpoint but never takes the <table>/<tr>/<td>
     boxes OUT of table layout, so the 6-column row (remove/thumbnail/name/
     price/quantity/subtotal) keeps its natural table-cell widths -- the long
     product-name cell especially -- and the document reports
     scroll_width=780 against a 320-390px viewport (Codex reproduction).
     On a live store, WooCommerce's OWN stylesheet performs exactly this
     stacking via .shop_table_responsive + `tr td::before{content:
     attr(data-title)}` (see the CONTRAST LOCK comment above); that
     stylesheet is not loaded in this offline harness, so the shell now ships
     a self-contained equivalent instead of depending on it. The fixture
     markup already carries data-title on every cell that needs a label
     (product-name/price/quantity/subtotal, plus the totals table's
     Subtotal/Delivery/Total cells) -- verified in
     reports/qa/s3-visual/fixtures/cart.html; the icon-only remove/thumbnail
     cells intentionally have none, matching the same Woo convention.
     `tr:not(.cart_item)` (the coupon/update-basket actions row) is
     deliberately excluded from the card/label treatment: its td.actions
     display is re-asserted to flex at higher specificity than the generic
     stack rule below, so the existing coupon layout (`.ffo-woo .cart
     .actions`, unscoped rule above) is unaffected regardless of source
     order. Label colour is intentionally NOT redeclared here -- the
     existing `.ffo-woo .shop_table.cart td::before{color:var(--ffo-ink)
     !important}` contrast-lock rule above already wins on !important, so
     every stacked label keeps the measured 18.94:1 ink-on-white contrast. */
  .ffo-woo .shop_table.cart{border:0;background:transparent;box-shadow:none;overflow:visible}
  .ffo-woo .shop_table.cart,
  .ffo-woo .shop_table.cart tbody,
  .ffo-woo .shop_table.cart tr,
  .ffo-woo .shop_table.cart td{display:block;width:100%}
  .ffo-woo .shop_table.cart thead{display:none}
  .ffo-woo .shop_table.cart tr.cart_item{background:#fff;border:1px solid var(--ffo-line);border-radius:8px;margin:0 0 12px;padding:12px}
  .ffo-woo .shop_table.cart tr.cart_item td{border-bottom:0;padding:4px 0;display:flex;align-items:center;justify-content:space-between;gap:12px}
  .ffo-woo .shop_table.cart tr.cart_item td.product-thumbnail{justify-content:flex-start}
  .ffo-woo .shop_table.cart tr.cart_item td.product-remove{justify-content:flex-end}
  .ffo-woo .shop_table.cart tr.cart_item td[data-title]::before{content:attr(data-title);font-weight:700;flex:0 0 auto}
  .ffo-woo .shop_table.cart tr.cart_item td.product-name{flex-direction:column;align-items:flex-start}
  .ffo-woo .shop_table.cart tr.cart_item td.product-name::before{margin-bottom:4px}
  .ffo-woo .shop_table.cart tr:not(.cart_item) td.actions{display:flex}
  .ffo-woo .cart_totals table{border:1px solid var(--ffo-line);border-radius:8px;overflow:hidden}
  .ffo-woo .cart_totals th,.ffo-woo .cart_totals td{padding:8px 12px}
  .ffo-woo .cart_item .product-thumbnail img{width:64px}
  .ffo-woo .button,.ffo-woo .checkout-button,.ffo-woo #place_order{min-height:44px}
  /* Coupon row overflow -- found while re-measuring F1 above (same capture
     run, same mechanism: a flex child that never shrinks below its
     intrinsic/min-content size). <input type=text> has no `size` attribute,
     so its UA-default intrinsic width (~170-190px) is also its flexbox
     "automatic minimum size" unless min-width is reset -- flex:1 1 auto
     alone does NOT let it shrink. Measured: label + unshrunk input + the
     "Apply coupon" button summed past the 320-390px viewport, pushing
     document.documentElement.scrollWidth to 395px at every mobile width
     (the exact right edge of the "Apply coupon" button). min-width:0 is the
     standard flexbox fix; flex-wrap on the row is belt-and-braces so the
     button drops to its own line rather than clipping if a future label/
     placeholder change reintroduces the same overflow. */
  .ffo-woo .cart .actions .coupon{width:100%;flex-wrap:wrap}
  .ffo-woo .cart .actions .coupon input#coupon_code{flex:1 1 auto;width:auto;min-width:0}
  .ffo-woo .u-columns#customer_login{flex-direction:column}
}
</style>
</head>
<body <?php body_class( 'ffo-woo-body' ); ?>>
<?php wp_body_open(); ?>
<main id="main-content" class="ffo-woo <?php echo esc_attr( isset( $ffw_body_mod ) ? $ffw_body_mod : '' ); ?>" tabindex="-1">

	<div class="ffo-woo__crumb">
		<?php
		if ( function_exists( 'woocommerce_breadcrumb' ) ) {
			woocommerce_breadcrumb( array(
				'delimiter' => '&nbsp;&rsaquo;&nbsp;',
				'before'    => '',
				'after'     => '',
			) );
		}
		?>
	</div>

	<div class="ffo-woo__wrap">
		<?php
		while ( have_posts() ) :
			the_post();
			$ffw_page_title = get_the_title();
			if ( $ffw_page_title ) {
				echo '<h1 class="ffo-woo__h1">' . esc_html( $ffw_page_title ) . '</h1>';
			}
			// Native page content: WooCommerce cart/checkout/account shortcodes or
			// blocks render here with their own forms, nonces, notices and AJAX
			// classes fully intact. This shell only wraps + styles them.
			the_content();
		endwhile;
		?>
	</div>

</main>
<?php wp_footer(); ?>
</body>
</html>
