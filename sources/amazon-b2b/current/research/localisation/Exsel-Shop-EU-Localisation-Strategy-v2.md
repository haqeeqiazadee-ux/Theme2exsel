> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# exsel.shop EU localisation strategy v2 (authoritative execution plan)

**Date:** 2026-09-25 · **Status:** v2.3 — see §0 for the rulings that supersede earlier sections; previously v2.2 (founder decisions D1–D5 recorded in `.control-room/founder-actions/NL-LOC-decisions-20260925.md`; D3 replaced by the per-destination presentation ruling) — previously v2.1 — Codex round 2 verdict APPROVE WITH AMENDMENTS (`qa/NL-LOC-QA-20260925-R2-verdict.md`); the five bounded amendments (NLQ-020/021/022 + Polylang budgets + B2B pending lifecycle) are applied in §3.2, §3.3, §4.1, §3.5, §8, §9 · **Supersedes:** `Envision-Connect-NL-Localisation-Strategy.md` v1, which is now R&D history only (Codex verdict `qa/NL-LOC-QA-20260925-verdict.md`: REJECT, 2 CRITICAL, 11 HIGH, 5 MEDIUM, 1 LOW; every item is mapped in §13).
**Mission:** launch the founder's theme2exsel storefront on a new domain (exsel.shop) with native Dutch first and every other EU language as a configuration change. The theme, its customizer content, category and attribute vocabularies and the legal pages are translated; product copy is **sourced per locale from a licensed feed, not translated**. Prices and VAT per destination come from the amazon-b2b backend under an explicit contract.
**Labels:** [V] read from source 2026-09-25 (packets A–C, Codex claims register `qa/00_claims_register.json`), [T] read from the theme zip or repo, [E] estimate, [GATE] not asserted, must be proven before the dependent step.


## 0. v2.3 supersessions (2026-09-26) — these override any conflicting sentence below
1. **Multilingual plugin is DECIDED: Polylang Pro 3.8.9 + Polylang for WooCommerce 2.2.5 (Business Pack, purchased 2026-09-25; licence in Windows Credential Locker `Exsel:Polylang:Pro`).** §3.5's "leading candidate / before purchase" wording is historical. The ten-test spike ran on Pro at 12k × en/nl/de: 9/10 PASS, T10 import budget missed on the nl CSV first load (244.6/min vs 300) and is pending a fresh-load re-run with the overlapped importer (`research/localisation/reports/NL-LOC-POLYLANG-PRO-20260925-report.md`). The fallback architecture track is retired.
2. **Drafting engine (D5 amended by founder 2026-09-25): a RunPod Ollama pod (gemma3:27b; translategemma:27b as second opinion) is the bulk language drafter to minimise Claude tokens; Codex is the executor and QA.** Measured: pod drafts fail the Dutch gates 27–39% of the time, so pod output is always gated and shipped as `machine_draft`; the region contract rule "no machine-translated locale may launch" is unchanged. §6's "No GPU in MVP" and §6.4 are historical. The pod was terminated on 2026-09-26 (RunPod balance); 13 locale packs are incomplete until funds are added.
3. **Scope split (founder 2026-09-25): product data, Icecat coverage, catalogue glossary and product import belong to another session (/media360).** This document and the theme deliverable cover the storefront theme, its language packs, currencies, gates, routing and legal/customizer content only. §4 and §5's product-content rows are historical for this deliverable.
4. **Deliverable: a multi-language, multi-currency theme2exsel handover** (`dist/theme2exsel-1.2.0-dev.zip`, 30-locale registry, 27 packs, per-locale B2B gates, CLDR formats), documented in `research/localisation/HANDOVER-theme2exsel-multilanguage.md`; QA record in `research/localisation/qa/NL-LOC-ALL-QA-20260926-verdict.md`.
5. **Price presentation ruling (D3, 2026-09-25):** GB and NL net + VAT shown separately; every other destination one all-inclusive price; US own tax breakdown; amazon-b2b is the authority, the theme renders `price_presentation` from the contract and never computes VAT.
6. **Counsel positions** were approved by the founder in lieu of counsel (`.control-room/founder-actions/NL-LOC-decisions-20260925.md`); legal drafts remain DRAFT pending native/legal review.

---

## 1. Scope, non-scope, and what changed since v1

| | v1 (Envision) | v2 (exsel.shop) |
|---|---|---|
| Target | Re-platform envision-connect.com, translate 11.7k templated products | New domain, no legacy URLs, feed-driven catalogue |
| Translation object | Product free text + theme | Theme strings (424 [T]), customizer content, category/attribute vocabularies, legal pages, transactional surfaces |
| Product copy | LLM from templates | Icecat per-locale content; Amazon data limited to licensed identifiers/price/rank signals |
| Engine | Claude batch + RunPod GPU QE | Official WP/Woo packs + Claude batch drafting + deterministic PO checks + native reviewer + counsel. **No GPU in MVP** |
| Sequencing | Two migrations | One staged foundation build |
| Budget | Word-count model | Work-breakdown with owners and quote-needed items |

Non-scope: building anything in this document; the Envision site; touching the workbook; any change to the region runtime without its own card.

## 2. Founder decisions (must be signed before build, in `.control-room/founder-actions/`)

| # | Decision | Recommendation | What it controls |
|---|---|---|---|
| D1 | Register | **je**, proposed, to be validated by the native reviewer with 3–5 representative buyers (SME, enterprise, public sector) before lock | UI, emails, legal voice, support |
| D2 | Audience | **SIGNED 2026-09-25: B2B-only** with enforceable controls (§8) | VAT display basis, consumer rights, withdrawal button, checkout fields, terms set |
| D3 | Theme price display | **SIGNED 2026-09-25 (founder ruling): per-destination presentation.** UK and NL (the two VAT registrations) show ex-VAT + VAT listed separately; every other destination shows one all-inclusive price; US shows its own tax breakdown. The theme renders the `price_presentation` the contract returns (§3.2) and never computes VAT. Today prices render only in tax-inclusive mode (`inc/customizer.php:148-161`, `inc/dmcc.php:187` [T]) so the theme needs a presentation-driven price component with three renderings | Whether and how prices show |
| D4 | Domain | **SIGNED 2026-09-25.** exsel.shop, language subfolders (§3.1); ccTLDs optional brand protection after RDAP/trademark check, not a launch dependency | SEO, trust |
| D5 | Engine | **SIGNED 2026-09-25.** Packs + Claude batch drafting + native review; GPU only if §6.4 criteria are met later | Cost, risk |
| D6 | Product content licence | Icecat: Open vs Full subscription per the coverage audit (§4.1) | Coverage, rights |

## 3. Architecture

### 3.1 Domain, locale routing, detection
- One WordPress + WooCommerce install at `exsel.shop`. Locale in the URL: `/` (en), `/nl/`, `/de/`, `/fr/`, … **The URL locale is the sole language authority.** Nothing else (cookie, IP, account) may change the rendered language; it may only offer a link to another locale.
- hreflang per language code (`nl`, `de`, …) plus `x-default` → en. No country-language page variants: content is per language; destination only changes non-canonical display (§3.3).
- Detection: `Accept-Language` first, IP country second, both feed a **one-line suggestion banner** only. No automatic redirect (Google Search Central: do not use IP to redirect; crawlers come from the US and would never see other locales [V packet A]).
- Region runtime drift found by Codex, to be fixed under its own card **before** this plan depends on it [T]: (a) `config/exsel_region_contract.json` says `currency_policy.conversion.enabled=true` while `ff-amz-region.php:132` defines `FF_REGION_CONVERSION_ENABLED=false`; (b) `ff_region_bundle()` forces `language='en'` at lines 173–208, 508, 567 and the selector exposes only English; (c) the guest cookie schema still carries a `language` field; (d) `ff_region_public_cache_bypass_required()` (line 1397) returns true for every request. Amendment: remove `language` from the destination cookie and bundle, map locale → Polylang routing, reconcile JSON/PHP and extend `check_region_contract_drift.py` + `test_region_bootstrap_behavior.py` to assert "/nl/ never changes language because of country state".

### 3.2 Destination commerce contract [GATE before implementation]
amazon-b2b is the **authority** for price, VAT and shipping per destination; the region runtime remains display-only (its own header forbids tax/shipping/payment decisions [T]). A written, **versioned** wire schema `config/exsel_destination_commerce_contract.json` (`schema_version` 1.0) must exist and be tested before any storefront reads it.
- **Money:** every amount is an integer in ISO-4217 minor units with an explicit `currency` and `exponent` (EUR = 2); rounding is half-up at line level, once, in the backend; the storefront never rounds or converts.
- **Response envelope:** `{schema_version, status: ok|partial|error, errors[]: {code, message, sku?}, generated_at, offers[]}`. A missing or failed offer is reported in `errors[]` and the storefront renders price on enquiry; it never guesses a price. Response-level `status=error` fails closed for every offer in it.
- **Per offer:** `sku`, `gtin14`, `destination_country`, `item_net`, `item_vat`, `item_gross`, `shipping_net`, `shipping_vat`, `shipping_gross`, `total_net`, `total_vat`, `total_gross`, `vat_jurisdiction`, `vat_rate_bp` (basis points), `vat_rate_evidence` (rule id + effective date), `place_of_supply_rule`, `seller_vat_id`, `ship_from_country`, `b2b_validation_state` (approved / pending / rejected), `reverse_charge` flag, **`price_presentation`** (`net_plus_vat` for destinations where the seller holds a VAT registration, today GB and NL; `all_inclusive` for every other destination; `us_tax_breakdown` for US) with `presentation_rule_id` + effective date (the rule table lives in amazon-b2b, the storefront only renders), `fx_rate_source`, `fx_rate_timestamp`, `shipping_promise` (qualified wording key, never absolute), `cache_ttl_s`, `audit_receipt_id`.
- **Invariants (tested):** `item_gross = item_net + item_vat`; `shipping_gross = shipping_net + shipping_vat`; `total_* = item_* + shipping_*`; `item_vat = round_half_up(item_net × vat_rate_bp / 10000)` unless `reverse_charge`, in which case `*_vat = 0` and `b2b_validation_state = approved`; `shipping_vat` follows the item's VAT treatment for the same destination; `fx_rate_timestamp` older than 72 h ⇒ `status=error`.
- **Contract tests:** golden offers for NL/DE/FR/BE/AT/IE + one non-EU destination; reverse-charge, pending-B2B and consumer cases; stale-rate fail-closed; missing-offer fail-closed; envelope error fail-closed; invariant fuzz over 1,000 random line values.

### 3.3 Crawler and cache contract
- Each locale has a **default destination** (`/nl/` → NL, `/de/` → DE, `/` → NL as the shipping origin, configurable). The default-destination offer is what Googlebot, no-cookie visitors and JSON-LD see. Canonical markup carries only the default offer; JSON-LD `areaServed`/`applicableCountry` and `priceCurrency` follow the locale's default destination (today hardcoded `GB` at `inc/seo.php:207,216` [T]).
- A confirmed destination cookie adjusts the displayed offer on catalogue surfaces only; cart, checkout, emails and invoices always use the authoritative amazon-b2b offer for the billing/shipping country entered at checkout.
- Cache key = locale + destination (or edge-vary on the destination cookie); pages without the cookie are publicly cacheable.
- **Feeds:** the MVP publishes **only locale-default feeds** (one per locale, destination = that locale's default destination), so every feed price is the stable no-cookie landing offer of its URL. A feed for a non-default destination (for example nl → BE) is allowed only once a stable, crawlable, destination-qualified landing state exists (a non-canonical `?dest=BE` variant that renders the BE offer with no cookie, `rel=canonical` to the locale URL, and JSON-LD carrying the BE offer) and the tests below pass for it.
- Acceptance: (1) fetch `/nl/product/x` as Googlebot UA with no cookies and with each destination cookie; assert language identical, canonical self, JSON-LD offer = default destination. (2) **Feed-to-page match:** for a 200-item sample per feed, the feed's price, currency and availability equal the no-cookie landing offer of the feed's URL. (3) **A-B-A cache isolation:** request the same URL with destination A, then B, then A again, from a cold and a warm cache; each response renders only its own destination's offer and the no-cookie request after B still returns the default offer.

### 3.4 Cookie register (no cookie wall; refusal as easy as acceptance; nothing stored from IP or Accept-Language hints)

| Storage | Purpose | Writer | Retention | Data | Legal basis | Behaviour without it |
|---|---|---|---|---|---|---|
| WooCommerce session / cart | cart, checkout | WooCommerce | session (48 h) | session id | strictly necessary (Tw 11.7a(3)) | no persistent cart; one-line notice at cart |
| `wordpress_logged_in_*`, nonce | login, CSRF | WordPress | session | auth token | strictly necessary | account features unavailable |
| Destination preference | shows offers for the destination the user **explicitly chose** | region runtime | proposed 180 days [GATE: counsel/DPO sign-off on exemption; else session-only] | country code, confirmed_at | user-requested service (11.7a(3)(b)); exemption argued from explicit choice | per-request default destination for the locale; selector always visible |
| Banner dismissed / conflict acknowledged | stop re-showing the suggestion | region runtime | session | flag | strictly necessary UX state, session-only | banner shows again on next visit |
| Analytics / marketing | none in MVP | — | — | — | consent (not deployed) | n/a |

Rule: language is never stored (URL carries it). Any addition to this table requires a card and, for consent-based storage, a consent-mode banner where refusing is one click on the same layer (AP enforcement since April 2025 [V packet C]).

### 3.5 Multilingual plugin: Polylang Pro is the leading candidate, not a decision [GATE]
Verified: Polylang Pro + WooCommerce bundle from €139/yr; WooCommerce CSV importer with `Language` and `Translation group` columns; WooCommerce 100% translated for `nl_NL` and `nl_NL_formal` [V packet A, Codex]. Unproven: the feed-driven path. **Staging spike, pass all before purchase/lock-in:** (1) REST `POST /wc/v3/products/batch` with `lang` and `translations` honoured per item; (2) CSV importer driven headlessly via `wp eval-file` applies language columns; (3) SKU uniqueness across languages (Polylang for WooCommerce shares SKU across a translation group); (4) brand taxonomy shared, not duplicated; (5) variable products and variations linked per language; (6) update run is idempotent (no duplicates, translation group intact); (7) stock/price sync across the group; (8) canonical + hreflang + one WebSite JSON-LD node per language; (9) rollback of one locale; (10) performance at 12k products × 3 languages on the staging host with **numeric budgets**: category listing TTFB p95 ≤ 800 ms uncached and ≤ 200 ms cached, product page TTFB p95 ≤ 600 ms uncached, search p95 ≤ 1,000 ms, admin product list p95 ≤ 2,000 ms, import throughput ≥ 300 products/min per language, database growth ≤ 3× the single-language baseline. Fallback if any fails: importer-generated per-locale product posts with a repo-owned translation-group table and theme-emitted hreflang (no plugin), or WPML as the second plugin candidate; **any fallback must pass the same ten tests with the same budgets before lock-in.**

## 4. Product content pipeline (licensed, provenance-tracked)

### 4.1 Icecat coverage and rights audit [GATE before any locale launch]
Run per locale × brand × GTIN × field (title, short, long, specs, images, documents): Open Icecat (free, sponsoring brands) vs Full Icecat (paid, broader; some rich media permission-dependent) [V Icecat pages, Codex]. Output `research/localisation/evidence/icecat-coverage-<locale>-v<n>.json` (versioned; the audit runs on a representative assortment sample of ≥ 500 GTINs stratified by brand and category, then on the full launch assortment) with coverage %, entitlement (Open/Full), per-asset provenance and licence flag. **Thresholds, applied per locale before D6 is signed:** Open Icecat suffices when ≥ 80% of the launch assortment has a licensed title + short description + ≥ 1 image in that locale; below 80% the audit is re-run against Full Icecat, and D6 = Full if that lifts coverage to ≥ 80%; a locale launches only when ≥ 80% of its launch assortment is publishable under §4.1's publication rule and the remaining ≤ 20% is either English-fallback or unpublished by explicit list. Publication rule: a product publishes in a locale only if title + short description + ≥1 image are licensed and present; otherwise it falls back to the English Icecat record with a visible "specificaties in het Engels" note, or stays unpublished in that locale. Rights unknown ⇒ blocked.

### 4.2 Identity join contract
- Canonical key: GTIN-14, zero-padded, **after check-digit validation** of the incoming GTIN-8/12/13/14. Strip only proven zero padding when calling Icecat; **never discard a non-zero indicator digit** (it identifies a different trade item). Existing `master_product.barcode` is `character(14)` zero-padded [memory: gtin14-is-the-identity-key].
- Secondary key: brand + MPN with a normalised MPN, collision detection across brands, confidence score, manual review queue for <0.9. Every mapping decision writes an immutable receipt (source ids, rule, timestamp).

### 4.3 Amazon-derived data: field allowlist at ingestion
Keepa/Apify payloads may carry titles, bullets, images and other Amazon content. Ingestion persists **only** an allowlist: ASIN, GTIN/EAN, brand, MPN, price/rank/availability signals expressly licensed by the provider; all text and media fields are dropped before storage, provenance recorded per row, and a test fails the build if any non-allowlisted field reaches the product tables. Counsel and provider-contract review are required before the first ingest [GATE].

## 5. Localisation surface inventory (every customer-visible string has a mechanism, owner and test)

| Surface | Mechanism | Owner | Test |
|---|---|---|---|
| Theme gettext (424 msgids) | `languages/<locale>.po/.mo/.l10n.php` in theme | translation pipeline + native reviewer | pofilter printf/placeholder/plural (nl `nplurals=2`), length budgets, screenshot per template |
| Customizer content (`theme_mods_theme2exsel`: hero tiles, answer rows, links) | `wpml-config.xml` admin-texts → Polylang Strings | content owner | hero links resolve inside the locale |
| WordPress + WooCommerce core strings | official packs (`wp language core|plugin install`), formal→informal fallback mu-plugin if D1 = u | Lane 0 script | coverage report per plugin |
| WooCommerce emails + custom email copy | packs + `wpml-config.xml` for custom strings; per-locale templates | translation pipeline | send every email type per locale to a mailbox, review |
| PDF invoices / credit notes | invoice plugin locale + legal fields (KvK, btw-id, reverse-charge wording) | finance + counsel | golden invoice per destination case |
| Account, password reset, order status notices | core packs + custom strings | pipeline | walkthrough per locale |
| Checkout fields and errors | per-country validators from a locale registry (NL btw-id `NL` + 9 digits + `B` + 2 digits, optional VIES); today UK-only regex at `inc/checkout-fields.php:66` [T] | theme dev | invalid/valid per country |
| Tax / shipping promises | from §3.2 contract; wording qualified ("verwachte levertijd") | backend + reviewer | golden offers |
| Category and attribute vocabularies | glossary CSV (singular, plural, article, gender, case columns) → Polylang terms import | pipeline + reviewer | round-trip and term-link tests |
| JSON-LD, canonical, hreflang, sitemaps | theme `inc/seo.php` per locale; Polylang hreflang + x-default filter; per-language sitemaps | theme dev | §3.3 acceptance |
| Search synonyms | per-locale synonym list (English model strings kept) | reviewer | query set per locale |
| Assistant intents | per-locale keyword lists (today English arrays at `inc/assistant.php:62-68` [T]) | theme dev | Dutch query set |
| DMCC / consumer-law content gate | per-locale lexicon + corpus (today English at `inc/dmcc-gate.php:278-290` [T]); scope per locale by counsel ruling | counsel + theme dev | corpus 100% per locale |
| Legal pages (voorwaarden, privacy, cookies, retour/garantie, Impressum for DE) | drafted per locale by counsel; never machine-only | counsel | sign-off record |
| Feeds / Merchant Center | per locale × destination | backend | feed validation |
| Accessibility | `lang` attributes per element where language switches; alt text per locale | theme dev | axe run per locale |
| Dates, numbers, currency | `wp_date(get_option('date_format'))` (today `Y-m-d` at `inc/template-tags.php:538` [T]); price separators via locale-keyed WooCommerce filters | theme dev | rendering test |

## 6. Translation tooling for the MVP scope

6.1 **Volume:** 424 theme strings (≈2.5k words [E]), customizer content (≈1k), 174-class category/attribute glossary (≈2k), legal pages (counsel-owned), transactional strings (≈2k). Under 10k words per language.
6.2 **Pipeline:** official packs first (no re-translation of core strings) → Claude Sonnet 5 Batch draft with the packet-C style guide, seed strings and termbase, output as `.po` via `polib` → deterministic checks (`translate-toolkit` pofilter: printf, xmltags, numbers, placeholders; length budgets; nl-BE lexicon; register lexicon) → Weblate (self-hosted, free) review by the native reviewer → compile `.mo`/`.l10n.php` → screenshot pass per template. Translation memory keyed on source + context + locale + style version so language N+1 and re-runs cost only the diff.
6.3 **Human:** 100% native review of everything in §6.1 (it is small); counsel drafts legal pages; reviewer session locks D1 and the termbase (4–8 h at €45–65/h [V packet C]).
6.4 **GPU/QE re-entry criteria:** only if a locale carries >100k words of non-feed free text per run, or the pilot shows automated drafting defect rates that a reference-free QE model demonstrably predicts. Non-commercial licences (Tower+, Aya, CometKiwi, xCOMET) stay out regardless.

## 7. Quality gates, calibrated before they bind
1. Pre-register a defect taxonomy (meaning, terminology, register, grammar/compound, formatting, placeholder/markup, legal) with severities.
2. **Pilot:** translate the theme strings + one category tree for nl, native-review 100%, record defect rate per class. Acceptance bars for later locales are set from the pilot, not assumed (v1's ≤3% and MetricX thresholds are withdrawn as uncalibrated).
3. Launch gate per locale: reviewer sign-off; counsel sign-off on legal pages; §3.3 crawler test; §5 surface tests; `launch_locales.<locale> = reviewed_native` written to the region contract; `/<locale>/` stays `noindex` until then.
4. Codex independent QA on the five criteria at each milestone (M2 before the first write to the live store).

## 8. Audience controls (D2)
**If B2B-only:** onboarding requires company name + KvK-nummer or EU VAT id; VAT id validated via VIES. **Pending-validation lifecycle (fails closed):** states `pending → approved | rejected | expired`; an account is `pending` when VIES is unavailable or the id needs manual review; while `pending`, orders are accepted but **held** (no fulfilment, no invoice, payment authorised but not captured or pay-on-invoice not released), prices are shown with the incl.-btw fallback and no reverse charge is applied; manual review SLA 1 business day; `approved` releases held orders and enables ex-VAT display and reverse charge; `rejected` cancels held orders with a notice and voids authorisations; `pending` older than 72 h becomes `expired` and is treated as `rejected`; every transition writes an audit record (who, when, evidence id). Sole traders handled as businesses with KvK; cross-border reverse-charge evidence stored per order; terms acceptance recorded; consumers refused at checkout with a clear message; footer states "Wij leveren uitsluitend aan zakelijke klanten" with the identity block (statutory + trade name, address, email, phone, KvK-nummer, btw-id: BW 6:230b/c [V packet C]); ex-VAT display allowed and labelled. Withdrawal button not required.
**If mixed:** consumer prices incl. btw, 14-day herroepingsrecht + withdrawal button (NL date to be confirmed by counsel: Ondernemersplein 25 June 2026 vs directive 19 June 2026), "was"-price = lowest of last 30 days, order button wording with payment obligation, separate consumer terms set.

## 9. Sequence (one staged foundation, no temporary indexed URLs)
1. Sign D1–D5. Counsel rulings: audience, cookie exemption, DMCC-gate scope per locale, Amazon-data rights.
2. Freeze permanent URL and locale rules (§3.1) and the destination commerce contract (§3.2) with tests; fix region-runtime drift.
3. Theme gaps: D3 price mode, per-country validators, `areaServed` per locale, date/price formatting, `wpml-config.xml`, assistant keyword lists, hreflang x-default.
4. **Versioned Icecat audit on the representative sample (§4.1) → thresholds applied → sign D6.** No Icecat ingest or fixture load before D6. Polylang staging spike (§3.5) → decision. Identity join + Amazon allowlist with tests (§4.2–4.3).
5. Load EN + NL fixtures (theme strings, glossary, 200-product Icecat slice) on staging behind `noindex`.
6. Pilot translation + native review + legal drafting; calibrate gates (§7).
7. Full NL content load; §5 surface tests; crawler test; Codex QA gate.
8. Launch `/nl/` (and `/` en) on exsel.shop; sitemaps; monitor Search Console, offers, VAT receipts.
9. Language N+1 = registry row (locale, hreflang, URL slug, register, formats, packs, default destination, legal page ids, gate lexicon, validators) + glossary columns + Icecat locale audit + counsel pages + reviewer. Same pipeline, same gates.

## 10. Work-breakdown budget (per first locale unless noted)

| Item | Type | Owner | Estimate |
|---|---|---|---|
| Polylang Pro + WooCommerce bundle | recurring | founder | from €139/yr [V] (after spike) |
| Icecat Open vs Full | recurring | founder | Open free for sponsoring brands; Full: **quote needed** |
| Native reviewer: style session + MVP review (<10k words) | one-off | reviewer | €0,03–0,05/word + 4–8 h ⇒ ≈ €600–1.000 [E]; per extra locale similar |
| Legal localisation (terms, privacy, cookies, returns, invoices) | one-off per locale | counsel | **quote needed** |
| Claude batch drafting | one-off | pipeline | < $5 per locale [E] |
| Weblate self-hosted | recurring | ops | hosting only |
| Theme work (D3 price mode, validators, seo/date/price filters, wpml-config, assistant, gate lexicon) | one-off | theme dev (Codex/Opus lanes) | 3–5 days [E] |
| Destination commerce contract + tests + region drift fix | one-off | backend (amazon-b2b) | 3–5 days [E] |
| Feed pipeline (Icecat ingest, GTIN canonicalisation, Amazon allowlist, provenance, importer) | one-off | backend | 5–10 days [E] |
| Polylang spike | one-off | backend | 2 days [E] |
| Surface tests, crawler tests, email/invoice review | one-off | QA lane | 2–3 days [E] |
| Thuiswinkel Zakelijk (optional trust) | recurring | founder | €75 + €390/yr + membership from €518/yr [V] |
| ccTLDs (optional) | recurring | founder | after RDAP/trademark check |
| Contingency | | | 20% on effort |

## 11. Evidence corrections (Envision R&D history only, non-operative)
- Reproducible dataset added: `evidence/envision-product-sample-260.json` (n=260, 163 without a long description = 62.7%, mean name 10.4 words, short 25.0, long 96.9 where present). The n=60 file is the earlier field sample.
- Counts: Store API totals 11,750 products / 174 categories / 192 brands / 15 pages; sitemap URL counts 11,751 product URLs / 188 category URLs / 192 brand URLs / 14 page URLs. Both measures are retained; they differ because the sitemap includes redirected/hidden entries.
- iDEAL | Wero: official page supports Q1 2026 co-branding and end-2027 migration; exact dates are the PSP's notice, not asserted here.

## 12. Items that remain [GATE] (not claims)
Polylang spike results; Icecat coverage and entitlement; counsel rulings (audience, cookie exemption, DMCC scope, Amazon rights, withdrawal-button date); destination commerce contract tests; register validation with buyers; calibrated quality bars from the pilot; ccTLD availability.

## 13. Traceability to Codex verdict NL-LOC-QA-20260925

| Issue | Resolution in v2 |
|---|---|
| NLQ-001 CRITICAL conflicting strategies | v1 demoted to history; this document is the only execution plan (§1) |
| NLQ-002 CRITICAL price/VAT authority | §3.2 contract with fields and tests; drift defects listed in §3.1 for a separate fix card |
| NLQ-003 language/country separation | §3.1: URL locale sole authority; cookie loses `language`; tests named |
| NLQ-004 SEO/cache contract | §3.3 default-destination offer, canonical JSON-LD, cache keys, Googlebot test |
| NLQ-005 zero-consent overclaim | §3.4 cookie register with retention, basis, no-cookie behaviour; counsel gate on the 180-day preference |
| NLQ-006 Icecat coverage/rights | §4.1 audit + publication rule |
| NLQ-007 GTIN join | §4.2 check-digit canonicalisation, no indicator stripping, brand+MPN secondary with receipts |
| NLQ-008 Polylang unproven | §3.5 ten-test spike before purchase; fallback named |
| NLQ-009 B2B status | §2 D2 signed before build; §8 enforceable controls |
| NLQ-010 surfaces incomplete | §5 inventory (emails, invoices, checkout errors, feeds, schema, search, a11y) |
| NLQ-011 GPU unjustified | §6 packs + drafting + review; §6.4 re-entry criteria |
| NLQ-012 Amazon copy control | §4.3 ingestion allowlist + failing test + counsel gate |
| NLQ-013 migration sequence | §9 single staged foundation |
| NLQ-014 evidence overstated | §11 dataset added, counts corrected |
| NLQ-015 iDEAL dates | §11 wording corrected |
| NLQ-016 register | §2 D1 proposed, validated with buyers before lock |
| NLQ-017 budget | §10 work-breakdown with owners and quote-needed items |
| NLQ-018 uncalibrated gates | §7 pilot-calibrated bars; v1 thresholds withdrawn |
| NLQ-019 ccTLDs | §2 D4 optional after RDAP/trademark check |
| NLQ-020 HIGH money/rounding/envelope | §3.2 versioned schema, minor-unit integers, item/shipping split, invariants, response envelope |
| NLQ-021 HIGH feed vs landing offer | §3.3 locale-default feeds only in MVP; destination-qualified landing state + feed-match + A-B-A tests otherwise |
| NLQ-022 HIGH D6 before audit | §4.1 thresholds; §9 step 4 audit precedes D6 |
| R2 partial NLQ-008 | §3.5 numeric budgets; fallback must pass the same suite |
| R2 partial NLQ-009 | §8 pending lifecycle with hold/approve/reject/expire/audit |
