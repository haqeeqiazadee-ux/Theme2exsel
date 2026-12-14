# WooCommerce transactional emails - nl_NL

> **DRAFT - requires native + legal review.** Not for publication.

No custom email content found in theme2exsel: no *email* file under roadmap/phase2/amazon_own/theme2exsel/, and no `woocommerce_email` hook in the theme (checked 2026-09-25 by grep). The list below is WooCommerce's own core email catalogue, for the reviewer to confirm against the live nl_NL language pack before launch.

| id | EN default | Proposed nl_NL name | Label |
|---|---|---|---|
| `new_order` | New order | Nieuwe bestelling | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `cancelled_order` | Cancelled order | Geannuleerde bestelling | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `failed_order` | Failed order | Mislukte bestelling | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `customer_on_hold_order` | Order on-hold | Bestelling in de wacht | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `customer_processing_order` | Processing order | Bestelling in verwerking | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `customer_completed_order` | Completed order | Voltooide bestelling | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `customer_refunded_order` | Refunded order | Terugbetaalde bestelling | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `customer_invoice` | Customer invoice / Order details | Factuur / bestelgegevens klant | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `customer_note` | Customer note | Notitie voor klant | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `customer_reset_password` | Reset password | Wachtwoord opnieuw instellen | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |
| `customer_new_account` | New account | Nieuw account | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |

No email subject-line or heading COPY is drafted here (there is no bespoke source string to translate); WooCommerce ships its own nl_NL strings for these titles via its core language pack once installed. This table exists so the reviewer can confirm theme2exsel introduces no divergent English-only email copy.