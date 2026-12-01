=== theme2exsel Core ===
Contributors: exselai
Tags: woocommerce, b2b, invoices, cookie consent, shipment tracking
Requires at least: 6.5
Tested up to: 7.1
Requires PHP: 8.1
Stable tag: 2.0.0
License: GPLv2 or later
License URI: https://www.gnu.org/licenses/gpl-2.0.html

Companion plugin for the theme2exsel WooCommerce theme: setup wizard, demo import and the store features that belong in a plugin.

== Description ==

theme2exsel Core keeps everything that is not presentation out of the theme, so you can change theme later without losing store features. Every feature is a module you can switch off under WooCommerce → theme2exsel → Modules.

* Setup wizard (Appearance → theme2exsel Setup) and WP-CLI `wp theme2exsel setup --config=site.json --demo`: store identity, buying model, WooCommerce, pages, menus and demo content in one run.
* Store identity: one place for your business name, address, company and VAT numbers, email and phone, used by invoices, legal page templates and emails.
* Cookie consent with "Accept all" / "Essential only"; marketing tags load only after consent.
* Marketing pixels (Meta, OpenAI Ads) with standard e-commerce events, consent-gated.
* Security and anti-spam: form firewall, login throttling, user-enumeration protection, optional Cloudflare Turnstile.
* Search and AI visibility: structured data, AI-crawler-friendly robots rules, llms.txt, FAQ schema, IndexNow; works alongside Yoast SEO and Rank Math.
* Invoices: numbered, printable VAT invoices and pro formas.
* Shipment tracking with any carrier's tracking URL.
* Trade enquiries with reference numbers.
* Checkout safeguards and three buying models: price on enquiry, prices after sign-in, prices for everyone.
* Social sign-in with Google, Facebook and Amazon.
* Catalogue tools: 301 redirects, display-name overrides, description clean-up.
* Optional connector for an external shopping assistant.

== Installation ==

1. Install and activate the theme2exsel theme. It offers to install this plugin; or upload `theme2exsel-core.zip` under Plugins → Add New → Upload.
2. Activate the plugin. The setup wizard opens.
3. Fill in your business details, choose a buying model and whether to start with demo products, then press "Set up my store".

== Frequently Asked Questions ==

= Does it work without the theme2exsel theme? =

Most modules do (consent, security, invoices, tracking, enquiries, redirects). Theme options and the theme's search layer are only set when theme2exsel is active.

= Does it contact outside services? =

Only modules you switch on and configure: WooCommerce download from wordpress.org during setup, IndexNow pings, pixels after consent, Turnstile, social sign-in providers and your own assistant endpoint. Nothing is sent by default.

= What happens to my data if I delete the plugin? =

Its settings are removed. Orders, invoice numbers stored on orders, enquiries, pages and products stay.

== Changelog ==

= 2.0.0 =
* First release as a companion plugin for theme2exsel 2.0.
