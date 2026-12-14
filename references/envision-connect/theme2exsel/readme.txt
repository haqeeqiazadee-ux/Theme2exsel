=== theme2exsel ===
Contributors: Exsel AI Inc.
Tags: e-commerce, wide-blocks, custom-menu
Requires at least: 6.4
Tested up to: 7.0
Requires PHP: 8.1
Stable tag: 1.2.5-dev
License: GPLv2 or later
License URI: https://www.gnu.org/licenses/gpl-2.0.html

A WordPress and WooCommerce trade catalogue theme with localized storefront routes, a quote list, and price on enquiry by default.

== Description ==

The theme provides a responsive home page, category and search listings, product details, cart, checkout, account and generic WordPress page templates. WooCommerce is needed for catalogue and commerce templates. Payment methods, tax rates, shipping and live merchant credentials are configured separately by the site owner.

The package contains 29 compiled non-default language packs for the configured locale routes. Translation review state is stored in each PO header. Currency presentation follows the locale registry; a payment gateway must independently support each enabled checkout currency.

== Installation ==

1. Upload the ZIP in Appearance > Themes > Add New and activate it.
2. Install WooCommerce 9.0 or later for catalogue, cart and checkout pages.
3. Configure the store's country, tax, shipping, payment and legal pages before enabling priced checkout.
4. Set a public contact page or enquiry email in the Customizer. Inherited trade clauses remain hidden until reviewed and approved by the site owner.
5. Optionally upload a custom logo under Appearance > Customize > Site Identity. The text wordmark remains the fallback.

== Frequently Asked Questions ==

= Does the theme process payments? =

No. The theme styles WooCommerce checkout. WooCommerce and separately installed gateways process orders and payments.

= Are translations and country legal pages ready for every buyer? =

The theme ships language packs and localized routes. A store owner must review translations, legal facts and policies for each market before publication.

== Copyright ==

theme2exsel, Copyright (C) 2026 Exsel AI Inc.
Distributed under the GNU General Public License, version 2 or later.
Mulish font files: Copyright The Mulish Project Authors, SIL Open Font License 1.1.
See LICENSE for bundled resource attribution.

== Changelog ==

= 1.2.5-dev =

* Keep theme-only locale navigation truthful and link returns to its localized review page.

= 1.2.4-dev =

* Balance the footer with buying routes when trade clauses are not approved.
* Group localized legal review pages separately from the compact copyright strip.
* Translate the legal heading in all installed locale packs.

= 1.2.3-dev =

* Align locale packs with the current source catalogue.
* Adapt the footer when trade clauses are withheld pending approval.
