# R48 release: private buyers may buy (Terms 7A). NOT PUBLISHED; publishes only on the founder's sign-off relayed by the Controller.

What this release is: ONE page-text swap (`edits_20261203_consumer_terms.json`: 13 Terms edits, 3 Returns edits) plus the mu-plugin
`envision-consumer-terms.php` and four small hooks in `envision-seo.php` / `envision-llms.php`. The plugin is inert until the Terms page contains
"7A.1 If you are buying as a private individual in the UK", so the swap flips every surface at once and `rollback` flips them all back. No DB option, no theme file.

## Before anything
1. Founder sign-off on every sentence (TERMS-SIGNOFF-PACK.md), his 7A.3 choice, the return address, and (optional) the complaints / ADR line.
   If he picks "we pay the return cost" or a UK return address, regenerate the edits and change the plugin text before release (reg 35: the cost statement must match the Terms, the checkout notice, the email and the schema `returnFees`).
2. Fresh `origin/main` after this PR merges. `mkdir DEPLOY-LOCK.d` (R31); release with `rm -r` only after verification. One writer per file with theme2exsel (R47).
3. Complaints line, if given: add a one-line mu-plugin filter `envision_consumer_terms_complaints_line` (or tell SEO); without it the FAQ entry stays out.

## Order (deploy the plugin FIRST, then the swap)
1. Deploy `envision-consumer-terms.php`, `envision-seo.php`, `envision-llms.php` (deploy-mu, tree-only plugin files). Nothing changes yet (flag off). Check: product page, Terms, FAQ and llms.txt unchanged.
2. `python scripts/seo/page_text_swap/swap.py dry --run <RUN> --edits scripts/seo/consumer_terms/edits_20261203_consumer_terms.json`: every edit occurrences == 1 (re-run just before apply; the apply is refused unless the newest dry result is clean and bound to this file).
3. `... apply ...` (journal first, compare-and-write). Terms page + Returns page change; the flag flips.
4. Verify as a guest (read-only): Terms contains 7A.1-7A.7 and no "business-to-business (B2B) only"; Returns heading "Business and private buyers" + form; a product page's term rows and heading "Terms of purchase"; FAQ first answer; Terms/Returns/FAQ meta descriptions; Organization `hasMerchantReturnPolicy` and a priced Offer's; llms.txt buyers line; checkout notice above Place order with a UK address and none with a NL address; place NO order. Confirmation email: render the template preview only (no real order) and check the paragraph once.
5. Clause 13 must be byte-identical before and after (F1 stays with the founder's adviser).
6. Purge caches as the other swaps do; request recrawl of the Terms, Returns and FAQ pages (IndexNow runs on save).
7. Hand PPC the go: Merchant Center return policy = 14 days from delivery, customer pays return postage (MERCHANT-RETURN-POLICY-VALUES.md). PPC applies it only after step 4 is green.

## Rollback (one command)
`python scripts/seo/page_text_swap/swap.py rollback --run <RUN>`: the Terms/Returns text returns, the flag turns false, every surface returns to today's wording. The plugin can stay deployed.

## Known limits (stated, not hidden)
- Schedule 3 model cancellation wording was not extractable from legislation.gov.uk; the form follows the known structure: founder/adviser to compare.
- Checkout and email were not exercised with a real order. The notice and paragraph are covered by the offline PHP test only; the first post-release order email must be inspected.
- Clause 13 (Dutch law) vs a UK consumer is flag F1, for the founder's adviser. 7A rests on "nothing in these Terms limits your legal rights as a consumer".
- Product-page term rows change only if they still hold the exact old stored wording; if the owner edited a row in the Customizer it is left alone and reported.
