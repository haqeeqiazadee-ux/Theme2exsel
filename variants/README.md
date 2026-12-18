# Design variants

`theme2exsel-designs/` is a child theme of `theme2exsel`. It holds four designs, picked in
Appearance > Customise > Design:

| Design | For |
|---|---|
| `trade` | quote-only trade shops |
| `shopfront` | retail shop |
| `finds` (`berry` or `aqua`) | deal shop |
| `feed` | dark, phone-first shop: tall 9:16 product tiles in a feed (2, 3, 4 or 5 columns by width) |
| `outlet` | outlet shop: department strip, one lead product, dense ruled grid (5, 3 or 2 columns by width), buy column that stays in view |

**Feed settings.** Choose `Feed` as the design; it has no colourway (the colours are fixed: blue-black ground, lime action
colour and violet labels; no platform's trade dress). Everything on its pages comes from WooCommerce: category and tag terms, the product's own images and
attributes. It shows no ratings, reviews, sold counts, countdowns or discounts. The seller line (Customise > Design >
Seller line) and the company name work as in the other designs. In quote mode the home page has a "How quotes work"
band and product pages have a phone-only bottom "Ask for a quote" bar; in online mode that bar is "Add to basket" and
the quote wording is absent. The product specification table shows only for a product that has attributes.

**Footer note** (Customise > Design > Footer note, any design): one plain line under the footer, empty by default. A shop
whose name mentions a platform it is not part of sets it, for example "Independent service, not affiliated with or
endorsed by TikTok."

**Selling** is a separate setting. `Quote only` is the default for every design: no price anywhere, nothing can be put
in the basket, and each product has a quote button. `Online` (shopfront, finds, feed and outlet only) shows prices, lets guests buy
and replaces the trade wording with shopper wording. Switch it on only when the price list is approved.

**Company name of the seller** is named in the basket and checkout ("You are buying from ...") in place of the site name.

The theme2exsel Core plugin must be active with its Pricing module on. The design sets that module's buying model
itself. Without the module an admin notice appears; a quote-only shop still hides every price.

With no design chosen the parent's own look is used, unchanged.

## Build

    python build/package_designs.py --theme <parent theme2exsel folder> --out <dir>

Writes `theme2exsel.zip`, `theme2exsel-core.zip` and `theme2exsel-designs.zip`, and prints their SHA-256. The parent
folder is copied, never edited. Install all three, activate the child, then choose a design.

## Check

    python variants/tests/check_pages.py --base http://127.0.0.1:8794 --design finds --online --path / --path /shop/

Reads the pages of a running site and fails on: wrong design, more or fewer than one H1, zero prices, images without alt
text, trade wording on an online shop, and any price or basket form on a quote-only shop.

    python -m unittest discover -s variants/tests

## Known limits

- WooCommerce crops shop-list pictures to a square by default. Set Appearance > Customise > WooCommerce > Product
  images to Uncropped, or wide products lose their edges. The design's own cards use the uncropped size.
- The packaged parent leaves out the language registry, so it prints no hreflang links.
- A quote-only shop without the Core plugin's Pricing module shows visitors a "back soon" page (503), so no price can
  leak. Staff still see the shop, and wp-admin says what is missing.
- The shopper wording (instead of trade wording) is English only. Do not sell online in another language until that
  language has its own wording.
- Changing the design or the selling mode empties the page caches the Core plugin knows. Empty any other cache (a CDN or
  the host's own) by hand.
- Switching from the parent copies its settings to the child once, the first time.
- Form shortcodes only (not form blocks) are handled: forms from MetForm, Contact Form 7, WPForms, Fluent Forms and Gravity Forms are printed after the page text, not in it.
- The company footer, menus and legal pages are site content, not part of the theme.
