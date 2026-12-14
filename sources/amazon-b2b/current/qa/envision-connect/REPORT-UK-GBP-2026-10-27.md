# Envision UK / GBP launch QA — 27 October 2026

GBP setup is live. Launch acceptance remains open for delivery-feed configuration, stock policy and the founder's final payment tests. POD remains inactive; Stripe and PayPal remain running. No order, payment, shipment, pickup or refund was created.

## Verified live changes

- Native WooCommerce base and checkout currency are GBP, including future manual price entry in WordPress. A backed-up, one-time EUR→GBP migration used the existing WooPayments rate0.837283 and verified all16,148 numeric product price entries. Product lookup ranges, monetary coupon values and existing numeric shipping/class amounts were included. Dynamic multi-currency is now off. Existing orders were outside the mutation scope. Brief WordPress maintenance mode was deactivated.
- UK-only sales and shipping destinations, default customer GB, standard UK VAT20%. The merchant's legal base remains NL. EU VIES input/exemptions are inactive for this launch. The existing VAT hook's connector remains available for a future EU rollout; its39 offline checks pass without creating orders.
- Re-enabled6,084 valid, already-saved percentage tier configurations, plus the QA product's existing rule. No discount engine was added. Browser verified quantities1/5/10/25 and restoration to1.
- Stripe and main PayPal enabled; POD disabled and absent from checkout. The existing live Stripe domain reports Apple Pay and Google Pay active. Duplicate PayPal wallet methods were disabled through its native settings model. PayPal's browser SDK initialises with GBP and its existing authorize intent; Stripe initialises GBP. Actual wallet authorization and payment capture remain untested.
- `/price-plans/`, its ordinary query and anonymous preview variants, and `/home/` return301 to the storefront. Authorized editor previews remain possible. The retired plans page is noindexed.
- Updated terms, UK market labels and4,897 product descriptions to remove the former EU-wide/reverse-charge launch claims. Fixed stale basket-count wording and the unconditional delivery-included claim.
- Reproduced and repaired the product-page Elementor configuration error using its installed public initializer, with an already-initialized guard. Fresh product and checkout browser checks have no recorded JavaScript errors. No payment logic was added.

## Amounts verified in the browser

All figures below exclude delivery because no UK rate is currently available.

| Quantity | Unit GBP ex VAT | Line/subtotal GBP | UK VAT20% GBP | Total GBP |
| --- | ---: | ---: | ---: | ---: |
| 1 | 91.18 | 91.18 | 18.24 | 109.42 |
| 5 | 88.44 | 442.20 | 88.44 | 530.64 |
| 10 | 85.71 | 857.10 | 171.42 | 1,028.52 |
| 25 | 82.06 | 2,051.50 | 410.30 | 2,461.80 |

Product, basket and checkout agreed for the tested cases. Terms were left unchecked and payment fields empty. Native permission checks denied another customer's order to both the QA Trade user and a guest.

## Exactly what remains

1. **Delivery feed:** the founder requests NL→UK checkout charges from the WooCommerce feed. No connected feed/import records, product delivery-charge fields or shipping-rate integration were found. All registered shipping methods are the native flat-rate/free-shipping/local-pickup methods; shipping classes have no assigned products. The actual feed URL/file/integration, delivery-charge field and currency are required. No rate was invented and missing data does not produce free shipping; UK checkout remains gated until a valid rate is supplied.
2. **Stock policy:** the QA product has stock100 but native backorders allow orders above available stock. The founder has been asked whether to stop at stock or allow backorders. This policy was not guessed or changed.
3. **Final purchases, last as requested:** after shipping works, the founder completes one Stripe and one PayPal QA purchase. Verify the resulting order, amount/currency/VAT, provider event/webhook, customer/admin emails and invoice. PayPal currently authorizes rather than automatically capturing: verify the intended capture/dispatch step. Success/decline/3DS/cancellation, retries, fulfilment/tracking and refund outcomes still need transaction or sandbox evidence. No sandbox copy is available, so those outcomes are not certified.

## QA scope and evidence

Fresh core audit:14/14 ordinary pages passed HTTP/content checks, zero warnings. The earlier12,146-URL sitemap crawl retains its original dates; it is not represented as a new full browser test. The current39-check PHP harness passes; modified PHP parses and git diff checks pass. Independent reviewer approved the bridge, currency migration and text corrections; shipping class-cost, precision and initialization findings were incorporated. Antigravity live review remains unavailable under the active lane restriction; the equivalent scope/guardrail checklist was performed locally.

Evidence directory: `C:/Users/PC/.codex/artifacts/envision-vies-wallet-20261027`.
Key receipts: `gbp-base-migration-receipt.json`, `final-bridge-deployment.json`, `existing-tier-configured.json`, `final-native-state.json`, `browser-final-proof.json`, `redirect-http-final.json`, `public-copy-final.json`, `core-after-gbp/summary.json` and `checkout-gbp-totals.png`. Historical intermediate evidence is retained with its own timestamps; it is superseded by the final receipts.

The existing QA routine is `qa/envision-connect/RUNBOOK.md`. Private rollback backups are recorded in the deployment receipts under `/home/u859896545/envision-payment-config-backups/`; no credentials are recorded here. Restore the currency backup together with its original options and lookup data, never just the currency label. Do not reactivate POD during rollback.

Task ID: ENVISION-UK-GBP-QA-20261027-11. The authoritative workbook append is pending: its pre-existing Local Audit Files worksheet XML is2,230,270,298 bytes and exceeds the parser limit. It was not loaded or modified again. An exact file/diff packet is saved separately and verified before handoff.
