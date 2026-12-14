# theme2exsel QA — Codex final reconciliation

Date: 2026-11-04. Scope: read-only audit of the existing theme source and `https://exsel.shop`. No theme source, package, WordPress content, or production configuration was changed.

## Disposition

**Reject the claim that the theme is fully complete or sale-ready. Accept the documented 31-locale page structure as substantially present.** The non-UK product-independent homepages are intentional per the country-page handover; missing product cards there are not counted as a theme defect. Product catalog data remains a separate workstream.

## What was actually verified

- Claude Opus ran a source and HTTP audit for approximately 40 minutes, pinned SHA-256 hashes of 160 theme files before and after, and observed zero changed theme files. It checked 616 live routes with HTTP 200, including 279 legal pages and 31 checkout pages. It reproduced the authoritative package gate failure in an isolated copy: `171/301`, smoke `0/20`, exit 1.
- Codex separately opened all 31 locale homes at desktop and mobile DOM viewport sizes, 217 canonical linked theme routes, all 279 legal pages, UK search, two matching products, a product page, the quote-list drawer, and the send route in a browser. These checks support route and interaction findings. They are not a pixel-perfect visual sign-off for every page.
- All 31 checkouts show the intended pricing lock. This confirms the lock is rendered, not that an order or payment was attempted or refused by the server.
- The theme's own local harnesses pass (PHP lint 76/76; locale 51/51; price presentation 294/294; production probes 90/90 and labels 58/58; scrub 24/24), but they do not replace the failing package gate or live commerce acceptance.

## Confirmed blockers that do not require rebuilding the theme

1. **Package gate:** the build harness lacks WordPress function stubs (`untrailingslashit`, plus `wp_create_nonce` for the current dirty source), so smoke rendering aborts. This is a test-harness defect, not evidence that WordPress itself lacks those functions. A distributable cannot be accepted until the gate passes.
2. **Deploy drift:** live German `de_DE.mo` has 444 entries; the source has 459, including translations for five footer descriptors. The live footer shows those five English descriptors across the 28 non-English locales inspected. The same version label hides different file bytes. The source translations already exist; this calls for a verified package/deploy, not rewriting those strings.
3. **Legal notice localization and release facts:** all 279 legal pages show the same hardcoded English approval/gaps notice; 270 are in non-English locales. The notice itself names unresolved company-registration, privacy-contact, seller/payment-role, and country-terms facts. The project release matrix has `paid_order_legal_release: false` for 31/31 locales. This is a release gap, not proof the published policy bodies have no text.
4. **Enquiry routing:** from a real UK product and saved quote, “Request a quote” lands on `/contact-us/` without the product or saved-list context. The page has no enquiry form and exposes `mailto:admin@exsel.shop`. A separate non-GTIN product also loses its identity. The US contact page has neither a main enquiry form nor a main email link. The browser still exposes the Chatway widget, so “no contact channel at all” would overstate the finding.
5. **Italian checkout heading:** `Checkout` is left in English on the Italian checkout page. This is a localized copy defect.

Other confirmed but lower-priority items in Claude's report include a generic `Exsel AI` H1 on 30 country homes, a stale `shop.exsel.ai` source kicker that differs from live, draft-notice fallback translations, empty `og:locale:alternate` tags emitted by the SEO plugin, and indexable legacy pages. English legal slugs are a localization choice rather than a demonstrated functional failure. The source-evidence skill's scanner is blocked by an untracked Windows junction outside the theme; that is an audit-tool/process issue, not a storefront defect.

## Corrections to Claude's independent report

- The final report's written matrix totals are stale. Parsing the 60 `B01`–`B60` rows gives **33 VERIFIED, 21 GAP, 5 BLOCKED, 1 NOT_APPLICABLE** (60 total; 33/59 applicable verified). Its written **31/22/6/1** and 52.5% must not be quoted. The corrected verified share is **55.9%**, but this percentage is a coverage count, not a quality score.
- Claude could not pair its own Chrome browser and correctly withheld its own visual claims. Codex independently used the browser as described above. Interactive quote routing is therefore verified at the sampled UK path; exhaustive visual QA remains open.
- Claude's phrase “16 defects” includes release decisions, WordPress content, SEO plugin output, one latent draft branch, and an audit-tool junction. It does not mean 16 theme features need to be rebuilt. Its F1 is a harness defect, F3 is deployed language-pack drift, and F6 is a commercial/legal release gate.
- Claude's closing line calls itself a “live-browser reviewer” despite its documented browser limitation. Treat its live observations as read-only HTTP/DOM probes. Use Codex's separate browser record for actual clicks.

## Release decision

The page structure and generic localized page coverage are real. The current production storefront and saleable theme package are **not accepted**. The shortest credible path is to repair the package gate, package and deploy the existing translated assets with hash verification, localize the approval notice and Italian heading, restore a context-preserving enquiry route, resolve the documented legal release facts, and rerun browser plus package QA on the deployed bytes. No theme recoding was performed in this audit.

Evidence: `C:\Users\PC\.codex\artifacts\theme2exsel-full-qa-20261104\CLAUDE_OPUS_AUDIT.md`, `C:\Users\PC\.codex\artifacts\theme2exsel-full-qa-20261104\CODEX_LIVE_BROWSER_EVIDENCE.md`, and the SHA-256/source/route receipts indexed by the Claude report at `C:\q\t2x\`.
