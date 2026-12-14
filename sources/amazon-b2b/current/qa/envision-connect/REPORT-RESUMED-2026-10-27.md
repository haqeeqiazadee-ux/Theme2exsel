> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Envision resumed launch QA - 27 October 2026

Task: ENVISION-RESUMED-QA-20261027-13. agent: codex.

The site is publicly accessible, but full launch acceptance is still open. Stripe and PayPal remain enabled; POD remains disabled. Native GBP Revolut bank transfer is enabled and displays correctly. No order, payment, refund, shipment, pickup or email was created during this resumed run. The Trade QA basket was restored to one unit and its terms checkbox remains unchecked.

## Fixed and deployed

- Closed an actual anonymous-price bypass: the WooCommerce Store API returned the QA product's nonzero GBP price despite the guest storefront's Price on enquiry gate. The existing Envision pricing bridge now requires login for Store API products/cart/checkout and blocks guest add-to-cart through Woo's native purchasability filters. OPTIONS and unrelated routes remain available. Native guest requests now return401 without prices and with no-store/private headers; native authenticated Trade dispatch returns200 with GBP prices. No new gateway or authentication service was added.
- Updated the existing header basket request to send WordPress's native REST nonce for signed-in customers. Guest Envision markup emits neither the protected cart URL nor a nonce; existing public-priced theme deployments retain their anonymous behavior. The generated asset uses the existing theme packager. Live browser quantity1 ->2 ->1 produced basket counts1 ->2 ->1 and totals109.42 ->218.83 ->109.42 without manually reloading the page. No fresh browser errors/warnings were recorded after deployment.
- Removed the theme trust section's duplicate terms identifier, preserving WooCommerce's native checkbox and label. The checkout now has one #terms element and a separate #commerce-terms section. Terms were not accepted. The provider's hidden payment-button clone was outside scope and left intact.

Each deployment checked the live source against the captured baseline, preserved private rollback copies outside the webroot, wrote atomically, and verified the resulting hash. Native asset cache version was bumped idempotently and LiteSpeed purge succeeded. Changes target the actual Envision xtreme-sols.com hosting docroot only.

## Acceptance evidence

-42 new offline access/purchasability cases and39 existing UK/VIES cases pass. Changed PHP parses, both JavaScript files pass node --check, and scoped git diff --check passes. Independent existing reviewer approved PHP/security, theme identifiers, nonce behavior and exact generated-asset parity.
- Independent guest session shows no monetary product price or Add to cart; real SKU search resolves to the correct product. Authenticated Trade still sees GBP prices and20% UK VAT:91.18 ex VAT +18.24 VAT =109.42 before delivery.
- A genuine GTIN product added twice to the guest quote list coalesces into one row of quantity2; it survives reload and builds the expected sales enquiry email payload. The browser-only storage disclosure is present. No email link was submitted, and the list was restored empty. A product without GTIN uses the existing direct-enquiry fallback by design.
- Quantity-1/0/1.5 are rejected by native browser constraints without changing the basket total; these are frontend checks, not forged server-payload acceptance.
- At390x844 viewport, document width/page width375/375 with no horizontal overflow. Native terms checkbox is unique and unchecked. Viewport override reset afterward. This is responsive Chromium evidence, not Safari/iOS certification.
- Stable bank-transfer selection displays the native GBP/payment-reference/cleared-funds instructions. Stripe card and PayPal choices remain available, POD absent. Existing Trustly alternative is also displayed; it has not been transaction-tested.

## Exactly what remains

1. **Delivery charges - blocks checkout.** The current WooCommerce export has13,228 rows/169 columns, no delivery-charge column, no assigned shipping class and only27 weights. Native product metadata and shipping registry also expose no connected delivery-rate feed. Supply the actual NL-to-UK feed/file URL or path, its charge field/currency and applicable mapping/rules, or an initial GBP rate. Until configured, checkout correctly offers no shipping rate and requests a delivery quote. No free rate or duplicate shipping engine was invented.
2. **Stock/backorder policy.** The QA item has stock100 and native backorders enabled, so orders beyond100 are allowed. Confirm stop-at-stock or allow-backorders. Existing policy has not been guessed or changed.
3. **Payment purchases last, as instructed.** After shipping works, founder completes one Stripe and one PayPal QA purchase. Verify order numbers, provider events/webhooks, GBP/VAT totals, order status, stock, customer/admin messages and invoice. PayPal retains its existing authorization-only intent; verify the capture/dispatch step. Real wallet/Trustly outcomes, fulfilment/tracking, cancellation and refund remain unaccepted.
4. **Remaining controlled edge/device evidence.** No staging copy or fixtures were provided for decline/3DS/timeout/retry, webhook signature/replay, partial/failed refunds or a valid coupon. Independent second-customer browser ownership checks, Safari/iOS/Firefox, and user-completed password replacement/reset expiry/reuse remain unrun. Earlier native order permission denials are retained, not overstated as two-customer browser coverage. Customer cancellation email is disabled; confirm the operational cancellation communication during lifecycle acceptance. Substantive policy/operating-process review remains a business task.

The UK-only launch does not require an EU VIES exemption workflow: existing EU input/exemptions are inactive; its connector/offline tests remain available for future EU scope. The final fresh core audit checked14 ordinary pages at17:49-17:50 UTC:14 passes,0 failures/warnings. The historical12,146-URL crawl retains its original timestamps. The current repeatable matrix is RUNBOOK.md; HTTP coverage is not transaction acceptance.

## Evidence and audit status

Current artifacts: C:/Users/PC/.codex/artifacts/envision-resumed-qa-20261027. Key receipts: api-guard-deployment.json, anonymous-api-after.json, anonymous-cart-entry-after.json, native-api-access-after.json, terms-id-deployment.json, cart-counter-assets-deployed.json, cache-purge.json, browser-acceptance.json, settled-checkout.json, fresh-console.json, validation.json, woo-export-shipping-summary.json and checkout-payment-final.png. Earlier bank confirmation remains in envision-bank-details-20261027; earlier GBP/VAT/tier/wallet/redirect receipts remain in envision-vies-wallet-20261027.

Authoritative AI-Code-Change-Log.xlsx append is pending because its pre-existing Local Audit Files sheet exceeds the parser limit. The workbook was not loaded or modified again. An exact local changed-file/diff packet is queued and reconstructed before handoff. No project commit or push was made.
