# YouSell vibrant infographic update

Agent: codex. Task: YS-E5-VIBRANT-20261028-01. Date: 28 October 2026.

Live at https://yousell.online/. This extends the existing Theme2Exsel Services edition and its E5 renderer; the services theme, fulfilment worker and payment configuration remain in place.

## Delivered

- Deep teal/navy hero with lime typography, a patterned backdrop, a layered report example and a £4.90-per-product price callout derived from the published £49 10-pack.
- Four coloured fact tiles, a sale-to-profit donut chart and reconciled calculation, six illustrated report insights, a UK keyword-demand chart, and a four-stage service journey with actual package prices.
- Coral, lime, teal and blue accents across service cards, facts and calls to action. Secondary pages inherit the new fact-strip and CTA styling.
- All charts are server-rendered HTML/CSS with text labels. No new JavaScript, chart library or third-party page-load request was added.

## Figure provenance

- Prices, quantities and 30-day scope come from the existing `yousell_e5_content.py` catalogue. They are package facts, not performance claims.
- The fictional £19.99 example uses `FEE_PARTS`: referral £3.00, FBA £3.17, VAT £3.33, buy price £5.20 and illustrated profit £5.29. Costs sum to £14.70 and all segments sum to £19.99. Margin rounds to 26.5%. The visible note says it is fictional, simplified, excludes other applicable costs and is not an earnings promise.
- Search estimates come from the existing DataForSEO snapshot `research/merchandising/pricing/ai_keywords/ai_keywords_2026-10-28.json`: UK location 2826, zero recorded errors, AI dropshipping 2,400 and FBA calculator UK 880 monthly searches. The page names the source/date and distinguishes searches from seller counts or sales predictions.

## QA

- Six focused regression tests pass, including arithmetic reconciliation, UK snapshot figures, automatic/manual delivery boundaries and preserved package prices.
- Deployment PHP passed remote lint. Before/after comparisons confirmed all 15 package prices and sale-gate values remained unchanged.
- Desktop at 1440px and mobile at 390px and 320px show no horizontal overflow. One H1; two figures; no unresolved product placeholders.
- Hero, donut legend and six-perspective panels visually inspected in-browser. Screenshots saved alongside this result.
- Deployed stylesheet SHA-256 matched local source. Scoped server backups and content hashes are recorded in `deployment.json`.
- No form submission, email delivery, transaction, credential or worker test was part of this visual update.

The shared-brain lesson about capability-based delivery claims was reused; the new charts preserve its boundaries. The project-native graph had no coverage of this renderer, so the founder's existing permission to read the source files was used. Reuse classification: `extend_existing`.
