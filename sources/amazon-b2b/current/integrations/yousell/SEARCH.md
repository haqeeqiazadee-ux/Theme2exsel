# Product search and paid reports

The homepage search is rendered by `mu-plugins/yousell-search.php`. The existing
WooCommerce products own prices and sale gates; the search must never override them.
The services child theme owns interaction and presentation.

1. `ys_search_config` supplies a fresh nonce, avoiding stale nonces in cached HTML.
2. `ys_search_prepare` validates identifiers, barcode check digits, market, required
   prices and supported research categories. It returns a request summary, never a
   report. Closed packages and unsupported markets lead to an enquiry.
3. When the product and a payment method are available, a short-lived draft is
   saved in the WooCommerce session. `ys_search_checkout` rechecks availability,
   adds the request to the cart and returns the existing checkout URL.
4. Checkout requires an account for search reports. Structured inputs are stored
   on the order item, independently of the editable customer order note.
5. The existing scheduled Python worker takes paid orders and reads each item's
   inputs before falling back to the legacy order note. It runs the existing runner.
6. The delivery bridge keeps an account copy outside `public_html`. Customers see
   the summary and download link on their order-details page. Both display and
   download require the matching account, a recorded payment, and processing or
   completed status. A refunded or cancelled order loses access.

The £49 profit-check package allows one initial product and nine additional lines.
ASINs, EAN-8/13, UPC-12 and GTIN-14 keep leading zeroes throughout the flow.
Research briefs use a category and unit budget instead of an identifier.
No marketplace data is fetched before payment, preventing unpaid searches from
consuming the shared data-provider allowance.

## Current availability

Stripe is connected in live mode. Profit checks and supported research briefs are
open for Amazon UK. A guest is sent to My Account before checkout; login and
registration return a report cart to checkout. Other package gates stay closed.
The live card form has been verified. An isolated Stripe TEST PaymentIntent, real
signed webhook, scheduled worker, real product report, mail-transport acceptance
and owner-only HTTP download passed on 28 October 2026. No real-money payment was
made. Evidence: qa/yousell-acceptance-20261028/RESULT.md.

Existing runners cover Amazon UK profit checks and research in computing,
networking, storage, monitors and printer supplies. Other countries and services
accept enquiries; they do not run the UK calculator or show fabricated results.

## Validation and deployment

```powershell
python -m unittest discover -s tests -p 'test_yousell*.py'
php -l integrations/yousell/mu-plugins/yousell-search.php
php -l integrations/yousell/e5_orders.php
node --check integrations/yousell/theme2exsel-services/onepage.js
uv run --no-project --with paramiko python scripts/oneshot/yousell_search_build.py --apply
```

The deployer saves private presentation and content backups, preserves prices,
forms, redirects and gates, and verifies uploaded file hashes. The worker uploads
`e5_orders.php` from this checkout each time it runs. Private account report copies
must be included in the site's server backup policy; do not move them into media
uploads. The original local report copy and email delivery remain in place.

The six deferred report workflows and their acceptance criteria are logged in
WORKFLOW_BACKLOG.md and WORKFLOW_BACKLOG.json.
