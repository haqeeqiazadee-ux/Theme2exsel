# Decisions and blockers

## Decisions taken in this implementation (for review at Codex QA)

| # | Decision | Reason | Reversed by |
|---|---|---|---|
| D1 | One additive parent delta (`inc/family.php`, 4 assets/template parts, 3 lines in `functions.php`) instead of children copying the parent | The 1.2.5-dev parent has no header, footer or page extension hooks, and its functions are not `function_exists`-guarded; eight copies would drift apart. The delta is inert without a family child (byte-identical renders proved) | Removing the include line |
| D2 | The base copy keeps the reference byte for byte, including its inherited whitespace and CRLF files | The reference is immutable; `.gitattributes` (`* -text`) in `theme-family/base` preserves the bytes | - |
| D3 | P1 keeps the parent header, footer, home, PDP and search; only profile pages are added | P1 is the production-matched reference. Its home page is pixel-identical to the reference at 360 and 1366 px | - |
| D4 | P1 product prices are forced to "Price on request" (`prices_public` closed) | P1 §3 and §6: tier prices have shown 0 since about 2026-12-09, and START §6 forbids showing a zero price | Opening the gate with an approval once the defect is fixed and verified |
| D5 | Family sites drop the parent's 31-locale hreflang alternates | Each site publishes only its profile's languages. P9 is US English only; P1's EU locales wait for `eu_routes` | Profile change |
| D6 | Structured data uses the profile's destination (GB, US or PK). Worldwide profiles (P4, P7) publish no site-level JSON-LD | Otherwise the parent falls back to `areaServed: GB`, which is wrong for US/PK sites and unknown for global ones | A decision on areaServed for P4/P7 |
| D7 | P9 quote submission also requires `trading_open` | P9 §1 and §11: trading does not open before legal approval, and a firm-quote handoff counts as trading | Founder and counsel approval |
| D8 | Forms store private local records only: no email, no CRM post | No intake endpoint, email service or CRM exists here, and P7 must not claim that a mailto link captured a lead | Configuring `crm_intake` once it is built |
| D9 | P4 shows prices only for the two packages under the exception; other packages show "Not open yet" without a price | Founder ruling 2026-12-13; prices of unopened packages are not offers | The package release gate |
| D10 | P5 unit prices are not shown ("Price not set"). P8 plan prices are shown labelled "Proposed price, not final" | P5 §11 item 4 leaves unit pricing open; P8 §1 publishes its USD prices explicitly as a hypothesis | Founder pricing decisions (P5 #4, P8 C2) |
| D11 | The Core plugin 2.0.0 is not bundled | It was built and tested with the held 2.0.0 theme. The static audit finds no fatal conflict, but its SEO, consent and checkout overlap with the parent needs a runtime test (`docs/core-plugin-audit.txt`) | A WordPress runtime test |
| D12 | P6's Urdu strings live in the profile (a reviewed copy table), not a new .po file | Interface only, a handful of strings; no unlicensed fonts. The system font stack renders Urdu where the device has the glyphs | A proper translation pass |
| D13 | Preview fixtures contain no prices, scores or customer data; trend scores are null ("Unavailable") | START §5: no invented numbers, even in preview | - |

## Decisions changed after Codex QA on c14fc14

| # | Decision | Reason |
|---|---|---|
| D3 (revised) | P1 runs the parent directly; no P1 child is shipped or activated | The live envision-connect.com mu-plugins require `get_stylesheet() === 'theme2exsel'`; any child switches the enquiry workflow off |
| D4 (withdrawn) | The kit no longer forces P1 prices to "Price on request" | P1's own pricing guards own this; the kit must not change P1 workflows |
| D7 (kept) | P9 quotes stay closed until trading opens | Unchanged |
| D8 (revised) | P1 has no new forms; quotes use the existing /trade-enquiry/ flow | Preserve existing workflows |
| D14 | Purchase gates are enforced server-side in WooCommerce for every family site; P1 is left unchanged; an unconfigured plugin does not touch commerce | QA: test orders were accepted with gates closed |
| D15 | Downloads use a front-end signed link, not REST | REST ignores cookies without a nonce (HTTP 401) |
| D16 | P4 Your reports defers to the live YouSell report authorisation and download route | Preserve existing authorised reports |

## Decisions after re-QA of dda2089

| # | Decision | Reason |
|---|---|---|
| D17 | P4 keeps the existing `theme2exsel-services` child; no P4 child is shipped | That child owns the live report finder, checkout hand-off, CF7 forms and downloads |
| D18 | P4 purchase guard follows the live `_ys_on_sale` release switch, allows 4352/4353, and always blocks Class C | Package openings are a one-line meta change on the live site (P4 §6) |
| D19 | Order uploads attach to the existing intake contract only for services whose worker reads one file | No second intake store; e5_orders.php keeps working unchanged |
| D20 | Legacy catalogue data is read, never backfilled | No writes to live product data; identity validation stays with the registry's own fields |
| D21 | Family children inherit the parent's saved Customizer values | Switching a live site to a child must not drop its settings |

## Blockers by project (external owner or decision needed)

| Project | Blocker | Owner |
|---|---|---|
| ALL | No WordPress/WooCommerce runtime here: real page boot, WooCommerce cart/checkout/account, REST cookie auth and real HTTP uploads are untested in WordPress | Codex QA / staging |
| ALL | Every backend contract is `PROPOSED_NOT_BACKEND_VERIFIED` (`plugins/theme2exsel-platform-bridge/config/module-contracts.json`); no endpoint is configured | Each module owner |
| ALL | Gate B (Opus review plus Codex final QA) for all customer-facing, pricing, payment and security changes | Codex / founder |
| P1 | Tier-price-0 defect; UPI PRs 958/973/974/971; EU routes and EU VAT; assistant hand-off; DPIA; compliance owner (§11 #5) | Pricing owner, registry owner, founder |
| P10 | Payment gates GP1-GP10; US pricing (landed cost and GP thresholds, §11 #5); state tax matrix (§11 #2); legal review of the returns policy; legal pages naming Ejobber LLC | Founder, US adviser |
| P4 | Release gate for each additional package; a hosted report worker registering `t2xb_file` records; CRM workspace; company details in the footer if it is a limited company | Founder, P4 owner |
| P5 | Tenant sequencing (§11 #1); unit pricing (#4); live read-only resolve check (#5); Spine and Intelligence Chain acceptance | Founder, exsel.ai owner |
| P6 | Trend feed acceptance; a permitted social source (§11 #3); the roshni_r2 schema; whether Pinova is public or internal (#4); brand naming (#5) | Founder, P6 owner |
| P7 | Portfolio exception ruling (§11 #1); DM CRM intake endpoint; tracker decision (#3); agency pricing (#4); claims register rows | Founder |
| P8 | D2/D3/D4/D5/D6, C1-C5 and the D7 external id; fee models with reference cases; gold set; Gate 0 | Founder, exsel.io owner |
| P9 | Legal approval and banner removal (§11 #2); US quote-pricing model (#7); store registration in the UPI estate; curated range (#3); US fee model for resale margin | Founder and counsel, registry owner |

## Unavailable review lanes

- **Antigravity:** not activated and not called.
- **Python SaaS Gurus:** their architecture, security and testing responsibilities were applied as local review passes (this file and TEST-RESULTS.md).
- **Jules:** not contacted. Escalation brief, if the founder enables Jules: "Install the eight kits on a WordPress 6.4+ / WooCommerce 9+ staging stack and run the runtime recipe in docs/TEST-RESULTS.md."
