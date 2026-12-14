# YouSell workflow readiness - 29 October 2026

agent: codex

All six previously incomplete report runners are implemented and passed paid TEST acceptance. The original profit passport and research brief also passed. New package gates remain closed for the commercial launch release.

| Package | Verified behaviour | Status |
|---|---|---|
| Listing review | Live target and three category-relevant competitors; automatic Rainforest discovery; compares available text/content counts and price. Hidden keyword/conversion data is unavailable. | implemented_verified |
| Marketplace expansion check | Amazon matches and local fees across six markets; eBay observations and UK/US category-verified fee components; TikHub US search candidates or supplied product links; supplied UK TikTok links with all variants and standard local commission examples. No unverified exact equivalence, cross-currency net profit, or complete seller payout is inferred. | implemented_verified |
| Fulfilment cost comparison | Secure local quote uploads; per-unit handling, shipping, storage and other costs reconciled; at least two routes per SKU. This does not acquire carrier contracts or tariffs automatically. | implemented_verified_quote_scope |
| Supplier price-list analysis | Secure CSV/XLSX, preserved GTIN zeroes, local-currency costs, Amazon matches/fees, available demand/rank/restrictions and explicit unknowns. Bounded cached progress. | implemented_verified |
| Account and margin audit | SKU reconciliation of actual sales, actual fees and inventory costs; optional health metrics; up to ten evidenced priorities. Included review call remains an order obligation. | implemented_verified |
| Wholesale support: initial analysis | Two supplier lists, initial report and four saved weekly checkpoints. All four deliveries and the 30-day boundary tested with fixture-only date advances. Agreed account edits remain a separate order obligation. | implemented_verified |

## Acceptance evidence

- Eight Stripe TEST payments succeeded. Signed success webhooks verified for the six new runners and research brief. Browser checkout used actual registration and test-card payment.
- Twelve report files returned HTTP 200 with exact hashes for their owners; another account and anonymous users received 403. A declined test payment produced no report access.
- The browser report arrived directly in admin@yousell.online Inbox. Earlier received-message authentication verified DKIM and DMARC pass; no allowlisting or moving messages was used.
- Valid file intakes, malicious-formula rejection, ownership, service binding, traversal and expiry checks passed. UK TikTok link omissions are rejected before payment.
- Failed email delivery preserved the report; retry sent identical bytes without reacquisition. Four wholesale checkpoints and the 30-day boundary were tested using fixture-only date advances. Calls and agreed edits were tested as simulated operator records, not work actually performed.
- Research taxonomy matching now maps the advertised categories to real supplier catalog categories. The storage test returned four currently profitable opportunities, without lowering the three-product minimum.
- WooCommerce currency precision corrected to two decimals; GBP49 includes GBP8.17 VAT and GBP40.83 net. Historical orders were not recalculated.
- Public LIVE Stripe settings preserved. TEST payments refunded, fixtures cleaned and temporary QA override removed; see cleanup.json.

## Scope and data boundaries

UK TikTok uses the customer-supplied product link as approved. US search results are candidates until identity is evidenced. A supplied comparison listing is not automatically the same GTIN. Variant prices are separate; lifetime sold counts are not monthly demand. UK/US fee sheets calculate explicit standard-domestic components where category evidence is sufficient; missing category rates remain unavailable. Shipping, buyer taxes, international charges, advertising, affiliates and fulfilment are excluded from these examples. They are not complete seller-specific payouts.

Fulfilment reports compare customer-supplied dated quotes. Account audits use supplied account exports. Wholesale includes initial analysis plus four weekly checkpoints; included calls and edits remain tracked service obligations.

## Operations

The existing Windows task runs every two minutes with a single-process lock. Product acquisition saves bounded progress in C:/Users/PC/AppData/Local/YouSell/report-cache.sqlite. Passport/research observations expire after one hour; bulk product observations after 72 hours; channel snapshots after 24 hours. Every report states provenance and observation dates.

UK/US TikTok PDP requests use pinned Apify build 0.1.2 with a USD0.01 per-product charge ceiling. Diagnostic category samples use USD0.07. Conservative local daily admission caps: SerpApi100 queries, ApifyUSD3 and TikHubUSD0.10. No subscription was purchased.

Private uploads remain outside the web root, owner/service-bound, up to 5MB and 500 rows per file. Unordered inputs expire after 24 hours and ordered inputs after 35 days. Paid reports require owner authentication.

Evidence: qa/yousell-workflows-20261029/. Audit task: YS-WORKFLOWS-20261029-01.
