> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# NL-LOC-QA-20260925 cycle-2 verdict

**Date:** 2026-09-25  
**Authority:** Codex independent R&D audit and final QA  
**Plan audited:** `research/localisation/Exsel-Shop-EU-Localisation-Strategy-v2.md`  
**Final verdict:** **APPROVE WITH AMENDMENTS**

The consolidated v2 is a coherent exsel.shop execution plan. The superseded Envision document is clearly non-operative, the principal architectural decisions are now expressed as fail-before-dependence gates, and 14 of the 19 round-1 issues are resolved. Five are partially resolved. No round-1 issue is wholly unresolved. Three new HIGH issues arise from the precision and ordering of the new commerce/feed/Icecat material. All remaining defects have deterministic amendments below and do not require another full audit round.

## Resolution summary

| Resolution | Count |
|---|---:|
| RESOLVED | 14 |
| PARTIALLY RESOLVED | 5 |
| NOT RESOLVED | 0 |

## Per-NLQ resolution table

| ID | Prior severity | Ruling | One-line evidence and gate assessment |
|---|---|---|---|
| NLQ-001 | CRITICAL | RESOLVED | v1 begins with a dated `SUPERSEDED` banner and v2 title/§1 identify v2 as the sole authoritative execution plan; Envision material is history only. |
| NLQ-002 | CRITICAL | PARTIALLY RESOLVED | §3.2 assigns amazon-b2b sole price/VAT/shipping authority, names required fields and fail-closed cases, and §9 orders the contract before storefront use; however exact money types/rounding, shipping tax components, supply facts and response-level errors are not contractually fixed (NLQ-020). |
| NLQ-003 | HIGH | RESOLVED | §3.1 makes URL locale the sole language authority, requires removal of `language` from destination state, and names a regression test proving country state cannot alter `/nl/`. |
| NLQ-004 | HIGH | PARTIALLY RESOLVED | §3.3 now defines a no-cookie default offer, canonical JSON-LD, destination-aware cache key and crawler test, but destination-specific Merchant Center feeds lack destination-stable landing offers and price-match tests (NLQ-021). |
| NLQ-005 | HIGH | RESOLVED | §3.4 inventories each store, writer, retention, data, basis and no-cookie behavior; the 180-day preference is gated on written counsel/DPO approval with session-only fallback, so the gate is executable and fail-closed. |
| NLQ-006 | HIGH | PARTIALLY RESOLVED | §4.1 specifies the locale×brand×GTIN×field audit, evidence artifact, provenance/right flags and fail-closed publication rule, but no catalogue coverage threshold chooses Open vs Full and §9 signs D6 before the audit that informs it (NLQ-022). |
| NLQ-007 | HIGH | RESOLVED | §4.2 validates check digits, canonicalizes GTIN-8/12/13/14 to zero-padded GTIN-14, preserves non-zero indicators, and constrains brand+MPN matching with collisions, confidence, review and receipts. |
| NLQ-008 | HIGH | PARTIALLY RESOLVED | §3.5 gives a representative ten-test spike before lock-in, but test 10 has no numeric performance budget and the custom fallback is not required to pass the same contract suite; this leaves the pass/fallback decision non-deterministic. |
| NLQ-009 | HIGH | PARTIALLY RESOLVED | §2 D2 must be signed before build and §8 specifies identity/VIES/manual-review/rejection controls, but it does not state whether a `pending` business may order or the fail-closed hold/release/reject lifecycle. |
| NLQ-010 | HIGH | RESOLVED | §5 covers the previously omitted email, invoice, account, checkout, tax/shipping, feed, schema, sitemap, search, assistant, legal, accessibility and formatting surfaces with mechanism, owner and test. |
| NLQ-011 | HIGH | RESOLVED | §6 removes GPU/QE from MVP, uses packs plus deterministic checks and native review, and permits re-entry only at measured scale or predictive value. |
| NLQ-012 | HIGH | RESOLVED | §4.3 requires an ingestion allowlist, pre-storage dropping of text/media, row provenance, a build-failing schema test and counsel/provider-contract approval before first ingest. |
| NLQ-013 | HIGH | RESOLVED | §9 replaces the obsolete two-migration sequence with one permanent-URL staged foundation kept `noindex` until QA. |
| NLQ-014 | MEDIUM | RESOLVED | The new n=260 JSON recomputes exactly to 163/260 without long copy (62.7%), means 10.4/25.0/96.9, and §11 distinguishes Store API totals from sitemap URL counts. |
| NLQ-015 | MEDIUM | RESOLVED | §11 withdraws unsupported exact iDEAL/Wero dates and retains only Q1 2026 co-branding and end-2027 migration wording. |
| NLQ-016 | MEDIUM | RESOLVED | §2 treats `je` as proposed and gates lock on native-reviewer validation with 3–5 representative buyer types. |
| NLQ-017 | MEDIUM | RESOLVED | §10 replaces word-count pricing with owned one-off/recurring work packages, quote-needed items, per-locale cost and 20% effort contingency. |
| NLQ-018 | MEDIUM | RESOLVED | §7 withdraws the uncalibrated MetricX/3% bars, pre-registers defect classes, calibrates from a 100%-reviewed pilot, and keeps reviewer/Codex launch gates. |
| NLQ-019 | LOW | RESOLVED | §2 D4 makes ccTLDs optional and conditional on RDAP/trademark checks rather than a launch dependency. |

## Repo citation re-verification (§3.1)

Method: Python read/grep of the current UTF-8 PHP and JSON sources, with one-based line numbering.

| Citation | Result | Observed source |
|---|---|---|
| `ff-amz-region.php:132` | PASS | `FF_REGION_CONVERSION_ENABLED` is defined as `false`. |
| `ff-amz-region.php:173-208` | PASS | Every shown market entry carries `language => 'en'`; this is the market table, not the `ff_region_bundle()` body. |
| `ff-amz-region.php:508` | PASS | The bundle output hardcodes `language => 'en'`. |
| `ff-amz-region.php:567` | PASS | Preference parsing overwrites `$out['language'] = 'en'`. |
| `ff-amz-region.php:1397` | PASS (line qualification) | The named cache-bypass function begins at 1397 and unconditionally `return true` at line 1418. |
| `exsel_region_contract.json currency_policy.conversion.enabled` | PASS | Parsed JSON value is boolean `true`, confirming drift against PHP line 132. |

Overall: **6/6 PASS**. The PHP also still lists `language` in stored preference fields, consistent with v2's required drift fix.

## New-material logic pass

| Section | Result | Finding |
|---|---|---|
| §3.2 destination commerce contract | AMEND | Authority and fail-closed scenarios are sound, but a money/tax wire contract needs exact representations, invariants and response-level failure semantics (NLQ-020). |
| §3.3 crawler/default destination/cache | AMEND | Default crawler behavior is coherent; destination-specific feeds cannot safely share a landing URL whose public offer is fixed to another destination (NLQ-021). Also rename the `/` default as a display destination, never “shipping origin.” |
| §3.4 cookie register | PASS | Storage is bounded, hints are not persisted, no-cookie behavior is explicit, and the only persistent preference claim has a fail-closed counsel gate. |
| §3.5 Polylang spike | AMEND | Tests 1–9 are concrete; add numeric budgets to performance test 10 and run the identical acceptance suite against any fallback. |
| §4.2 GTIN canonicalisation | PASS | Check-digit validation, zero-padding and indicator preservation correctly prevent unsafe EAN/GTIN collapse. |
| §4.3 ingestion allowlist | PASS | The allowlist, pre-storage drop, provenance, test and rights gate are enforceable and precede ingest. |
| §5 surface inventory | PASS | Material storefront, transactional, legal, discovery and accessibility surfaces have owners and tests. |
| §8 audience controls | AMEND | The alternatives are legally separated, but B2B `pending` must explicitly block completion/fulfilment until validated or manually approved. |
| §9 sequence | AMEND | The foundation ordering is otherwise sound, but D6 is signed in step 1 before its informing Icecat audit in step 4 (NLQ-022). |

## New issue ledger

### NLQ-020 — HIGH — §3.2 commerce wire contract is not arithmetically executable

**Finding:** `net_amount`, `gross_amount` and `shipping_amount` have no exact type/exponent/rounding or consistency rules; shipping tax is not split; `error_semantics` is incorrectly described as an offer field even when no offer exists; supplier/ship-from facts needed to audit the tax result are absent.  
**Evidence:** v2 §3.2 required-field list and missing-offer case.  
**Required amendment:** Version the schema; use ISO-4217 exact minor units (or decimal strings plus exponent/rounding); provide item and shipping net/VAT/gross with equality invariants; record seller/ship-from tax facts or their audit receipt; put status/error codes in the response envelope.

### NLQ-021 — HIGH — §3.3 destination feeds can disagree with their landing page

**Finding:** v2 calls for one feed per locale×destination but gives each locale only one cookie-free default offer and canonical URL; a non-default destination feed can therefore advertise a price/currency unavailable to Merchant Center's stable landing-page fetch.  
**Evidence:** v2 §3.3 bullets 1 and 3 and its crawler acceptance test.  
**Required amendment:** Give every destination feed a stable crawlable destination-qualified offer URL/state whose visible price, availability, currency and JSON-LD match the feed, or publish only the locale-default feed; add feed-to-landing and A→B→A cache-isolation tests.

### NLQ-022 — HIGH — §9 signs the Icecat licence decision before its evidence gate

**Finding:** sequence step 1 signs D6 (Open vs Full), while step 4 performs the coverage/rights audit that is supposed to determine D6; the gate is therefore ordered after the decision it controls.  
**Evidence:** v2 §2 D6, §4.1 and §9 steps 1/4.  
**Required amendment:** Run a versioned representative Icecat audit first, apply explicit per-locale catalogue coverage/rights thresholds, then sign D6 before any ingest or EN/NL fixture load.

## Amendments accepted without another full audit round

1. Apply the NLQ-020 exact-money, shipping-tax, supply-evidence and response-envelope contract additions.
2. Apply NLQ-021 by choosing stable destination-qualified feed landing offers or limiting feeds to locale defaults, with price/JSON-LD and cache-isolation tests.
3. Move D6 after the Icecat audit and add a recorded denominator plus per-locale Open/Full/launch thresholds (NLQ-006/NLQ-022).
4. Add measurable Polylang performance budgets and require any fallback to pass the same ten-test suite (NLQ-008).
5. Make the B2B `pending` path fail closed: no completed order or fulfilment until validation/manual approval; define hold, review, rejection, expiry and audit receipt states (NLQ-009).

These are bounded, objective amendments. They may be applied by the controller without a cycle-3 full re-audit; execution must still produce the gate artifacts and pass the named contract/acceptance tests.

## Criterion verdicts

| Criterion | Verdict | Reason |
|---|---|---|
| SYNTAX | N/A | Strategy audit; v2 and both evidence/verdict JSON inputs parse. |
| SEMANTIC | PASS WITH AMENDMENTS | One authoritative plan now exists and language, content, audience and surface responsibilities are internally coherent after the listed precision fixes. |
| LOGIC | PASS WITH AMENDMENTS | The main dependency chain is valid; commerce arithmetic, feed landing consistency and D6 ordering require bounded amendments. |
| SECURITY | PASS WITH AMENDMENTS | Cookie behavior is fail-closed and counsel-gated; cache isolation must be included in the NLQ-021 tests. |
| BUSINESS RELEVANCE | PASS WITH AMENDMENTS | Scope, tooling, budget and staged launch now match exsel.shop; the Icecat licence decision must follow measured coverage. |

## Evidence notes

- `evidence/envision-product-sample-260.json` contains 260 unique product IDs and SKUs. Its metadata exactly matches a fresh recomputation: 163 empty long descriptions (62.7%), mean name 10.4 words, mean short 25.0, and mean non-empty long 96.9.
- Round-1 evidence counts remain 42 verified, 6 refuted and 12 unverifiable; this cycle did not re-open unchanged external claims.
- Round-1 theme verification remains 10/10 PASS with 424 POT msgids; this cycle rechecked only the new repo citations requested.

**Mutation statement:** Only this cycle-2 Markdown verdict and its JSON twin were written. No strategy, packet, evidence, theme, runtime, workbook or git state was modified.

## Amendment confirmation

Bounded confirmation performed against the six amended v2.1 sections only:

| Amendment | Ruling | Evidence |
|---|---|---|
| NLQ-020 — destination commerce wire contract (§3.2) | APPLIED | Schema 1.0, exact ISO-4217 minor-unit money, exponent/rounding, item and shipping net/VAT/gross fields, tested arithmetic/reverse-charge/72-hour-FX invariants, supply facts, and response-envelope `errors[]` are all specified. |
| NLQ-021 — feed landing and cache isolation (§3.3) | APPLIED | MVP feeds are limited to locale defaults; non-default feeds require stable no-cookie `?dest=` landing state, and feed-to-page plus cold/warm A→B→A isolation tests are mandatory. |
| NLQ-022 — Icecat audit before D6 (§4.1 and §9 step 4) | APPLIED | A versioned ≥500-GTIN stratified audit and ≥80% Open/Full/launch thresholds now precede D6, and ingest/fixture loading is expressly blocked until D6. |
| Polylang/fallback performance gate (§3.5 test 10) | APPLIED | Six numeric staging budgets are stated for TTFB, search, admin, import throughput and database growth; every fallback must pass the identical ten-test suite and budgets. |
| B2B pending lifecycle (§8) | APPLIED | `pending → approved | rejected | expired`, held orders, no fulfilment/invoice/reverse charge while pending, payment handling, 72-hour expiry and transition audit records are explicit. |

**Final status: APPROVED as the sole execution plan.** All five bounded R2 amendments are applied; no cycle-3 full re-audit is required. The plan's implementation-time evidence and contract gates remain mandatory.
