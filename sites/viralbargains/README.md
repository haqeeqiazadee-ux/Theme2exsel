# ViralBargains Gate B

Copy `mu-plugins/vb-gateb.php` directly into `wp-content/mu-plugins/` with
WooCommerce active. No activation step or theme edits are needed; hooks work
with electro-child and can remain when moving to theme2exsel.

Sale prices show the current price only; WooCommerce sale badges disappear.
In-stock availability reads “Available to order”; out-of-stock text is retained.
Only front-end product HTML is buffered: the exact sentence
“Free delivery on trade orders. Returns accepted within 30 days.” changes to
14 days. Other wording and markup are retained. Review this narrow workaround
when replacing the theme template.

Attribution tracking defaults to off. It requires both the explicit
`wp_consent_marketing=allow` cookie and a true `wp_has_consent('marketing')`
result. Another CMP can return boolean `true` on
`vb_gateb_attribution_consent` after checking consent server side. Existing
upstream denials are preserved. Do not cache consent-enabled HTML across
visitors; exclude it from shared page caches or vary caches by consent.
This does not delete existing sbjs cookies.

Place `[vb_cancellation_form]` on a page and set `vb_company_name` and
`vb_company_address` options to verified trader details. The whole form stays
hidden if either is blank. Optional `vb_company_email` adds an escaped trader
email to the To line when valid according to WordPress `is_email`; empty or
invalid values are omitted. Optional `vb_company_vat` adds a VAT line.
The printable form has no online submission handler. Wording follows
[Schedule 3, Part B](https://www.legislation.gov.uk/uksi/2013/3134/schedule/3/made)
of the Consumer Contracts Regulations 2013; company facts are never supplied
by this plugin.

Checks (PHP only, no dependencies):

```sh
php -l sites/viralbargains/mu-plugins/vb-gateb.php
php -l sites/viralbargains/tests/test_vb_gateb.php
php sites/viralbargains/tests/test_vb_gateb.php
```
