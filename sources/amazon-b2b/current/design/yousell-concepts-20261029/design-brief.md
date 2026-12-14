# YouSell.Online — a bespoke product-decision experience

## Mission and design role

Act as a principal product designer, art director, conversion copywriter and frontend engineer. Redesign YouSell.Online as a distinctive, credible digital service for marketplace sellers worldwide. The outcome is a coherent experience that helps a visitor choose a report, enter the right details, understand the price, register, pay and receive a useful result.

The existing design has been rejected. Its central search placement and one-page structure are worth retaining. The visual composition, typography, service presentation and sales narrative need a substantive redesign. A new palette on the same layout is a failed outcome.

This brief is for a future design task. Its creation does not authorize changing the live website. Begin future execution with a reviewable local visual prototype and the design rationale; production release is outside this brief.

## 1. Art direction: a bright, confident decision studio

Treat a bright, high-contrast direction as a starting hypothesis, not a founder-mandated palette. Present two genuinely contrasting desktop and mobile compositions before committing: each must derive a recognisable YouSell visual idea from report anatomy, such as a margin waterfall, comparison ledger or decision annotation. Differences must include composition, typography, graphic language and interaction presentation, not only colour. Make the page feel energetic through useful graphics and deliberate hierarchy. Reject a concept if removing the logo and copy would make it interchangeable with any SaaS homepage.

Create an original typographic wordmark and a clear editorial hierarchy. Choose a characterful display sans and a highly readable body family; show actual type specimens and confirm font licensing. Avoid repeating the current Space Grotesk/Manrope pairing. Use tabular numerals for prices and report values. Do not make every heading heavy, tightly tracked and oversized.

Avoid the current dark-green/lime aesthetic, neon terminal styling, generic purple gradients, glass panels, floating decorative blobs, robot illustrations and repetitive rounded-card grids. Do not copy Google's branding: borrow the clarity and simplicity of its search interaction.

## 2. First screen: make the next action obvious

Keep the search central. Use five-second comprehension as a design heuristic: a visitor should understand the proposition, see the central input and recognise the next action. Do not claim this has passed user testing without recording the participants, method and results.

Suggested opening copy, to refine as a connected narrative:

**Is it worth selling?**

Check product profit, compare markets and find your next improvement — before you commit more stock, time or money.

Build the desktop opening in this order:

1. A restrained header: wordmark, Reports, Seller services, How it works, Contact and Account. Anchor links lead to the corresponding homepage section.
2. A compact headline and useful supporting sentence. Avoid the oversized empty hero that pushes the search below the fold.
3. One generous, clearly bounded search field with a search icon, a visible label and an explicit action. The selected report determines whether this central slot accepts a product identifier, a category or a file-first action. Never require a placeholder identifier for a file-based service.
4. Eight service choices below the central slot. Two rows are a starting layout, not a fixed requirement; each concept may choose a clearer arrangement. Use concise names and purposeful icons. Implement native radio-group semantics, visible selection and arrow-key navigation, not eight competing primary buttons.
5. A short contextual line explaining the selected report and what information comes next.
6. A compact report-preview composition that begins near the first fold. It should make the output tangible without competing with the search.

At 1440 × 900 and 390 × 844, the first screen must show the proposition, usable search and selected service without scrolling past a giant heading. On mobile, show the selected service clearly and provide an accessible “All report types” disclosure instead of squeezing eight tiny chips into the viewport.

## 3. Search UX: disclose complexity at the right moment

The initial experience must remain simple. After the visitor chooses a report, immediately switch the central interaction to that service's primary input. Product services use identifiers, research uses a category, and supplier analysis, wholesale, fulfilment comparison and account audit use a labelled file-first action. Show file formats, limits, templates and the account notice without demanding an identifier. Reveal secondary fields only when relevant. Preserve the entry when they change a relevant option or return from signup.

- Profit check: identifier, supported marketplace and optional buy price, with currency explicit.
- Product research: category, per-product budget and supported market.
- Market expansion: identifiers, current Amazon market, target countries and the relevant fee-comparison basis. For UK TikTok comparisons, require a full TikTok Shop product link for every product before payment. Use buyer-facing wording for comparisons: “Check the size, model and variant before treating a comparison listing as the same product.” Never substitute a UK category sample for the customer's product.
- Supplier analysis and wholesale: clearly labelled file uploads, a visible sample-template link, accepted formats and limits, plus the relevant market/business fields.
- Fulfilment comparison: dated quote upload and a clear explanation of the minimum routes needed.
- Listing review: the target ASIN and supported marketplace, with optional competitor inputs.
- Account audit: the required account exports and reporting period, with concise help beside each upload.

Use persistent labels, clear selected/focus/error states, plain-language validation and preserved values after an error. Do not require signup merely to read scope or price. Before accepting private uploads, explain the account requirement and return the visitor to their chosen report after signup; do not promise preservation of files that have not been securely uploaded.

Show a focused review panel before checkout: report name, products/markets, required inputs, total price, tax wording, what the buyer receives and expected delivery based on the actual offer. The CTA should say “Continue to secure payment”. Report results remain protected until the relevant order is paid. A payment failure must offer a retry without suggesting that the report has been purchased.

Specify the complete state set: initial, selected, invalid identifier, unsupported market, missing UK TikTok link, upload error, signup return, logged-in header/account, session expiry with draft recovery, unavailable-for-sale, payment failed, payment confirmed, report preparing, report ready and download/email retry. Make selected service, invalid identifier, file-first entry and upload error, signup return, review panel, payment failure/retry and report-ready states interactive in each concept. The remaining states may be clearly labelled static frames in a state gallery. Prototype payments and authentication are simulated only; no customer files, credentials, payment data or network submissions. Availability and timing must come from the actual service contract.

## 4. Information architecture: one story, not a pile of packages

Retain the consolidated homepage and existing functional account, checkout, legal and download destinations. Use this reading sequence:

**Understand the decision → choose the report → see what arrives → compare price and scope → explore related support → resolve objections → contact.**

Replace the wall of equal-weight service cards with a clear report comparison area. Group choices around customer questions:

- **What should I sell?** Product research and profit checks.
- **Where could I sell it?** Market expansion and fulfilment comparisons.
- **What should I improve?** Listing review, supplier analysis and account audit.
- **How do I keep it moving?** Wholesale support and the relevant account services.

These are browsing groups, not extra steps in the search flow. Keep all eight report types directly selectable.

Keep “Set up and improve your shop” and “Run and grow your account” as distinct sections, redesigned as concise editorial service rows with clear outcomes, scope, price and an appropriate next action. Preserve their actual package boundaries. Do not turn bespoke account services into instant automated reports.

## 5. Make the value visible

Create a bespoke report preview using a public or properly anonymised, dated report. Show the relationship between selling price, product cost, fees and estimated contribution. Pair it with a small market-comparison graphic or prioritised listing-review example. Make the graphic explain a decision; decorative charts do not count.

If the prototype uses illustrative values, label the entire example clearly as illustrative. Never present invented numbers as live findings. Include textual equivalents for charts and do not rely on red/green alone.

The following candidate facts were verified in the preceding website task on 29 October 2026: up to 10 profit checks for £49, £4.90 per product when all 10 are used, three competitor comparisons for the listing review, and up to 20 products for the expansion report. Recheck them against `scripts/oneshot/yousell_e5_content.py` for package prices and `scripts/oneshot/yousell_onepage_content.py` for current offer scope before each publication; record source location, verification date and any drift. Do not silently hard-code a fact after the underlying offer changes. Do not invent customer counts, testimonials, accuracy scores, revenue lifts, sales guarantees or delivery promises.

Primary package prices and review-panel totals must be strong visual anchors: start at 44–56 px on desktop and at least 36 px on mobile, adjusting only with demonstrated readability. Secondary service rows and cross-sells use a subordinate, readable scale (normally 24–32 px). Do not make every price equally dominant. Show the total first; any tax breakdown, per-product explanation and included scope sit immediately beside or below it. Do not advertise a per-product figure as the whole package price. Keep visible currency and current tax treatment accurate.

## 6. Sales copy: help the customer choose

Rewrite the page as one connected argument. Each offer needs an outcome-led title, a concrete benefit, its scope and a clear next step. Prefer a short useful sentence over vague language about “AI-powered insights”.

Use relevant cross-sells at decision points:

- Research brief → check the shortlisted products' margins.
- Profit check → compare fulfilment when delivery cost changes the outcome.
- Listing review → listing rewrite where that service is actually available.
- Account audit → defined account support where ongoing help is appropriate.
- Supplier analysis → wholesale support when the buyer needs recurring checks.

Keep suggestions secondary, optional and individually relevant. Do not interrupt the main task with a modal, countdown, fake scarcity or multiple upsells. Recommend one next service, with a sentence explaining why it follows.

Keep the business global while stating report-specific country coverage where it matters. Clearly identify GBP as the charge currency for all visitors. Do not imply automatic local-currency pricing, currency conversion or a uniform global tax treatment unless the real checkout supports it; retain the actual displayed tax basis. Customer copy should explain inputs, outputs, limitations and timing. Internal workers, tokens, providers, “by human” language and backend mechanics do not belong in the sales narrative.

## 7. Visual, accessibility and performance acceptance

- Define colour, type, spacing, radius, border and motion tokens before building components. Use one icon family and a consistent geometry.
- Body copy is normally 16–18 px with comfortable line height; form labels and pricing qualifiers must remain readable. Avoid faint grey text and microscopic captions.
- Meet WCAG 2.2 AA: 4.5:1 contrast for normal text, 3:1 where applicable for large text and controls, keyboard access, visible focus, labelled inputs and announced errors/status updates. Prefer 44 × 44 px touch targets.
- Verify 390, 768, 1440 and 1920 px layouts. No horizontal overflow, overlapping navigation, clipped prices or sticky elements covering fields/errors.
- Respect reduced motion. Use brief functional transitions; no scroll hijacking, cursor effects, autoplay hero video or ornamental animation library.
- Later production targets are LCP ≤2.5 s, INP ≤200 ms and CLS ≤0.1. Prototype measurements are laboratory evidence only; record browser, viewport, network/CPU conditions, tested interactions and comparison baseline where available. A static prototype screenshot cannot establish INP or production real-user performance. Do not claim release readiness from local measurements. Subset/self-host licensed fonts, reserve graphic dimensions and load noncritical previews after the primary interaction.
- Reject the concept if it is merely the existing card layout recoloured, the search is buried, prices are secondary, copy is repetitive, or graphics imply unsupported facts.

## 8. Roles, delegation and authority

Codex owns execution as the execution controller, task routing, implementation review and final QA authority. Codex also owns final git authority: no broad staging, branch resets, commits, pushes or production deployment are authorized by this brief.

Claude may provide a design/copy sanity pass only within the founder's active Claude + Codex coordination rule and explicit routing authorization. Antigravity, Python SaaS Gurus and Jules escalation are inactive for this task unless the founder explicitly reactivates them. Do not send them prompts or files. If independent live passes are unavailable, record that limitation and run the same checklist locally; do not claim independent review.

## 9. Source of truth, scope and guardrails

Repository: `C:/Users/PC/Projects/amazon-dropship-scoring`.

Query the project graph first and then the shared brain; record missing/stale graph coverage rather than inventing an answer. Run the pre-code reuse gate and select exactly one classification. Expected starting classification: `extend_existing`, retaining the proven service journey while replacing the presentation.

Source of truth, in precedence order:

1. The founder's current instructions and latest approved service decisions.
2. The real YouSell homepage and supplied screenshots as evidence of the rejected design, not as a visual template.
3. Current Theme2Exsel services assets in `integrations/yousell/theme2exsel-services/` (record if absent) and `scripts/oneshot/yousell_onepage_content.py`, `integrations/yousell/mu-plugins/yousell-search.php`, `integrations/yousell/mu-plugins/yousell-workflows.php` and `integrations/yousell/WORKFLOW_BACKLOG.md` for actual presentation contracts, inputs and service boundaries.
4. `qa/yousell-workflows-20261029/` for proven journey behaviour and permitted report examples.

Inspect the latest local Theme2Exsel services implementation before borrowing a visual pattern; do not assume the rejected screenshots represent its current intended design. Use its useful components only if they support this brief's direction.

Mutation boundaries: initially create a local design prototype, tokens, presentation assets and proposed copy only. Non-goals: changing service prices, inventing global coverage, altering reporting/fees/VAT logic, WordPress order states, Stripe configuration, sale gates, DNS/email, customer data or access controls. Preserve the working search → signup → payment → protected report/email contracts. Never print secrets, expose private reports, submit real charges or change the live site as part of a visual review.

## 10. Code execution and validation workflow

Use Python-first automation for content/asset inventories, repeated checks and deterministic evidence manifests. Use native frontend tools for UI implementation and browser tools for visible-state verification. Prefer scoped edits over another layer of overriding CSS. Do not add a framework or dependency solely for the mockup. Keep outputs concise, batch independent reads and avoid repeated provider calls. Read applicable skills and repository instructions before coding.

Produce two distinct local concepts, each with desktop and mobile views, an interactive identifier-based intake and an interactive file-first intake, pricing comparison, signup-return/review flow and report-ready view. Provide the explicitly required interactive states and a labelled static gallery for the other states. Keep both concepts navigable from one comparison page. Include realistic copy and states; no disconnected mood board as the final deliverable. A later authorized implementation must carry the same design system through account and checkout surfaces without changing payment behaviour.

Prompt validation workflow, immediately after creation or revision:

`python scripts/oneshot/validate_prompt_contract.py docs/prompts/yousell-ui-ux-redesign-20261029.md --write-report`

Request a quick Codex sanity pass and an Antigravity pass only when those live lanes are available and authorized under the active rules. Otherwise record the limitation and perform the local checklist for both roles. Codex compiles accepted/rejected feedback and owns the final prompt. A structural PASS is not evidence that a design is visually good.

For any later implementation: run PHP lint on changed PHP, `node --check` on changed JavaScript, applicable existing `pytest` journey/contract tests, keyboard and contrast checks, browser interaction checks and responsive screenshots. Preserve the already verified payment/report access behaviour; use Stripe TEST mode only when a new payment test is justified.

## Result packet and final verdict

Return the proposed desktop and mobile views, an interactive local prototype, type/colour specimens, connected homepage copy, search-state examples, report preview, and a concise explanation of why the composition is specific to YouSell. Include source provenance for facts, exact changed-file manifest, verification evidence, defects/limitations and performance measurements with conditions.

Codex owns final QA and accepts or rejects the result against the criteria above. Before reporting file-changing work complete, save every changed file and exact patch/hash to `C:/Users/PC/Documents/AI-Code-Change-Log.xlsx`, reopen it and verify the reconstructed records. Do not describe an untested prototype as a production launch.

## Accepted Claude Opus feedback applied — 29 October 2026

Applied F1 and F4–F9; F2 is an accepted creative improvement (two contrasting concepts). F3 is qualified: the offer facts were previously verified, but require dated source rechecks. F10 is rejected as stated because the founder protocol explicitly requests a Codex sanity pass; the independently authorized Claude Opus review is recorded without changing Codex final authority. Source review and disposition: `qa/prompt-validation/2026-10-29/yousell-ui-ux-redesign-20261029_opus-review.md` and `_opus-disposition.json`. No production release is authorized.
