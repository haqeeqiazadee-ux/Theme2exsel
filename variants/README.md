# Design variants

`theme2exsel-designs/` is a child theme of `theme2exsel`. It holds three designs, picked in
Appearance > Customise > Design:

| Design | For | Prices | Buying |
|---|---|---|---|
| `trade` | quote-only trade shops | never shown | quote button; basket and checkout go to the home page |
| `shopfront` | retail shop | shown | basket, guests allowed |
| `finds` (`berry` or `aqua`) | deal shop | shown | basket, guests allowed |

With no design chosen the parent's own look is used, unchanged.

## Build

    python build/package_designs.py --theme <parent theme2exsel folder> --out <dir>

Writes `theme2exsel.zip`, `theme2exsel-core.zip` and `theme2exsel-designs.zip`, and prints their SHA-256. The parent
folder is copied, never edited. Install all three, activate the child, then choose a design.

## Check

    python variants/tests/check_pages.py --base http://127.0.0.1:8794 --design finds --path / --path /shop/

Reads the pages of a running site and fails on: wrong design, more or fewer than one H1, zero prices, images without alt
text, trade wording on a retail shop, and any price or basket form on a trade shop.

## Known limits

- WooCommerce crops shop-list pictures to a square by default. Set Appearance > Customise > WooCommerce > Product
  images to Uncropped, or wide products lose their edges. The design's own cards use the uncropped size.
- The packaged parent leaves out the language registry, so it prints no hreflang links.
- Forms from MetForm, Contact Form 7, WPForms, Fluent Forms and Gravity Forms are printed after the page text, not in it.
- The company footer, menus and legal pages are site content, not part of the theme.
