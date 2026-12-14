# Envision Connect storefront QA and enquiry handover — 2026-11-03

## Status

**Local candidate only. Not deployed or pixel-accepted.** The documented SSH host and user were reached, but the stored `WP_SSH_PASSWORD_ENVISION` was rejected before the read-only live hash audit. No live file, WordPress page, or option was changed by the deployment helper. The user has been asked to refresh the local credential without posting it in chat.

## Candidate implementation

- Four small theme route hooks in `inc/customizer.php`, `inc/home.php`, `inc/product.php`, and `inc/quote.php` let the Envision install keep its shared theme styling while routing trade enquiries and help CTAs to first-party pages.
- `envision-enquiries.php` adds account-first product quote/question routing, preserves product and page IDs, provides a guest contact form, validates nonce and message input, limits repeat submissions, and addresses `sales@envision-connect.com` through `wp_mail`.
- `envision-pages.php` replaces the broken About/Contact content and provides trade-buying and enquiry pages within the theme shell. It shows product or source-page context. `envision-pages.css` uses scoped theme-aligned cards, forms, and buttons. `envision-enquiries.js` captures remaining legacy drawer-generated `mailto:` clicks and directs them to the form.
- `deploy_enquiries.py` checks the active theme and WordPress home URL, audits hashes, backs up affected live files, stages and lints all candidates, then creates the two required pages and verifies uploaded hashes. Its `--audit` failed at SSH authentication; `--apply` has **not** run.

## Browser evidence on the current live site

Chrome headless at 1440×900 checked home, search, Components category, a Supermicro product, cart, checkout, account, About, and Contact. A 390×844 mobile pass checked home, search, category, product, About, Contact, and account. All sampled pages returned HTTP 200, with no page-wide horizontal overflow. Sampled pages showed zero broken images. These checks cover templates and representative routes, not every catalogue URL.

Nine further main department routes (Memory, SSDs, Monitors, Computers, Laptops, Printers, Ink Cartridges, Graphics Cards, Keyboards), Terms, Privacy, and the guest orders route also returned HTTP 200 with a page heading and no page-wide overflow. The guest orders route showed the account page; it did not validate signed-in order history.

| Journey | Observed result |
| --- | --- |
| Home “How trade buying works” | Click goes to `/#ft-terms`, headed “Buying as a business”, rather than a dedicated explainer. |
| Search | Entering “Kingston” returns results; URL contains the submitted query. |
| Category/product | Listing “Full specification” links to the product page. Product “Ask for a quote” and “Ask a question” still expose `mailto:` links live. |
| Contact | Email label overlaps First Name input, and Phone label overlaps Last Name input; each intersection is 21 px high. The old blue MetForm button also differs from the theme’s yellow CTA. |
| About | Old page remains live with unsupported operating claims, including 24/7 service and next-day delivery. Candidate replaces this copy. |
| Account | One account with the `envision_qa_` prefix was registered and signed in. The first click did not navigate; a second POST returned 302 and showed the account dashboard. No password is recorded here. This disposable account remains on the live site until admin access allows cleanup. |
| Basket | Signed-in add-to-basket succeeded for 1 TB KLEVV C715. Cart showed £91.18, estimated UK VAT £18.24, total £109.42, and “Proceed to checkout”. |
| Checkout | Signed-in checkout rendered billing, shipping, order review, Stripe, bank transfer, PayPal, Trustly, and a required terms checkbox. No order was placed. The checkout is live commerce, not a confirmed sandbox; submitting a bank-transfer order would create a real pending order and trigger operations and email. |
| System email | Registration mail delivery and sales mailbox receipt could not be verified. The connected Chrome/Titan tab is readable in inventory but its controls currently return a browser-plan error. `wp_mail` has not been deployed or tested. |

The browser recorded `elementorFrontendConfig is not defined` on home, search, category, and About. Its effect was not established; those pages still rendered. Cart emitted a generic JavaScript `Object` error. These require post-deploy console review.

## Local verification

- PHP syntax: both new MU PHP files and four edited theme PHP files passed `php -l`.
- Enquiry JavaScript passed `node --check`.
- Deployment helper passed `python -m py_compile`.
- Targeted `git diff --check` passed for the four edited theme PHP files.
- No candidate page has been visually verified on the live WordPress install.

The mandatory AI Code Change Log attempt did not return a completion receipt. Its writer stalled during the Windows commit-charge probe, was stopped, and left a stale lock containing the stopped PID. The official writer removes stale PID locks on its next run. The change log is **pending**, not reported as updated; the packet is `C:\Users\PC\.codex\artifacts\envision-code-change-packet-20261103.json`.

## Remaining acceptance steps

1. Restore authorized SSH access, run `python qa/envision-connect/deploy_enquiries.py --audit`, compare any live drift, then run `--apply`. Keep the printed backup path.
2. Browser-check the four changed pages and every CTA on desktop and mobile. Verify no overlapping text, old MetForm, placeholder footer jump, or direct email-client launch remains.
3. Register a second disposable customer only if needed, follow a product quote through sign in to the prefilled form, send a clearly marked QA enquiry, and verify receipt in `sales@envision-connect.com` plus the customer confirmation behavior actually implemented.
4. Run a test order only against a confirmed test gateway or staging copy. The current live checkout has real methods and requires terms acceptance; no order receipt or system order email exists from this run.
5. Recheck console errors, representative search/category/product/cart/checkout/account/legal routes, and screenshots at desktop and mobile widths; then mark the handover accepted only with a live receipt.

## Visual evidence

- Desktop Contact defect: `C:\Users\PC\.codex\artifacts\envision-contact-desktop-20261103.png`
- Mobile Contact defect: `C:\Users\PC\.codex\artifacts\envision-contact-mobile-20261103.png`
- Signed-in cart: `C:\Users\PC\.codex\artifacts\envision-cart-signedin-20261103.png`
- Signed-in checkout: `C:\Users\PC\.codex\artifacts\envision-checkout-signedin-20261103.png`
