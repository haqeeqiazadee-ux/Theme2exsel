# Eight-project adaptation and conflict matrix

This is a concise reading aid for `START-CLAUDE.md`. Read all eight briefs in full. Citations below refer to their numbered sections; newer explicit founder rulings take precedence over older recommendations. Values marked proposed must not be turned into live pricing or entitlements.

| Project | Audience and mode | Required surface distinction | Gates that must survive |
|---|---|---|---|
| P1 Envision Connect | UK/EU trade; GBP plus gated EUR | Reference catalogue, refined search, certified PDP, MOQ/tiers, quote/account, shipping and assistant states | Zero-tier defect is not a valid free price; UPI/freshness, EU routes, pricing and marketing approvals; no live backend repair from this task |
| P10 exsel.shop | US B2C retail; USD | Retail basket and single/multiple-unit checkout presentation; consumer returns/tax/delivery | US product eligibility, tax/state registration, pricing and payment gates; Ejobber LLC; no quote-only wholesale default; unaccepted futuristic features stay proposed |
| P4 YouSell.online | Global seller guidance/reports; GBP one-off services | Service packages, safe intake/upload, report progress, protected downloads and account | Guide-only; Class C closed; exactly product 4353/4352 exception preserved as an operating decision, not a licence; other packages independently gated |
| P5 exsel.ai | US platform; USD | Three separately entitled units and full-stack bundle; workspaces, evidence, job receipts and output packages | No customer merchant-account mutation or OAuth attachment; no invented SaaS traction, approved pricing or deployed orchestration; own-store writes remain unexecuted |
| P6 Roshni/Pinova | Pakistan; PKR; internal-only MVP | Mobile trend discovery, confidence/manipulation risk, unlinked trends, English/Urdu and private pin previews | Accepted trend feed before pins; rights/identity before publishing; public launch/subscriptions/social sharing off; no new score model or social crawler |
| P7 Digital Mindset | Company showcase, agency secondary | AI-project/company presentation, evidence-backed cases, about/governance and enquiry | Portfolio exception unresolved: no public cross-brand cards/links until approved; no invented client claims; no prohibited Prime links or ungated trackers |
| P8 exsel.io | US matched-market-map/data product; USD | Profit Sheet uploads/results, Match API docs, Watch/custom feeds, plan/usage and exports | Proposed prices not final; Watch/daily/webhooks gated; no raw resale or raw UPI/product_key; external-ID scheme awaits D7; unaccepted marketplace margins “not calculated” |
| P9 exsel.trade | US quote-only reseller wholesale; USD; US English | Curated opportunity lots, MOQ, permitted demand/resale evidence, saved lists and quotes | Payment gateways off; no GBP conversion/UK fees; legal public-review banner and trading hold; 30 other languages parked; Ejobber LLC and buy@exsel.trade |

## Specific interpretation traps

1. **Live reference versus rewrite:** P1 §4 and §10 identify `1.2.5-dev` as the production reference and hold 2.0.0. The new `references/envision-connect/` snapshot removes the need to recover the old parent from a large bundle.
2. **P10 versus P9:** P10 §1's 2026-12-13 retail decision supersedes “quote-only wholesale.” P9 §1 and §11 retain quote-only wholesale, gateways off and US-English-only. Do not unify their purchasing policy.
3. **US market changes:** P5/P8/P9/P10 target US customers and USD under their rulings. Reusing Envision's UI or adapter structure is permitted; reusing UK/EU financial assumptions is not.
4. **P4 package gates:** P4 §6, §11 and the closing founder-rulings section distinguish two existing report-package exceptions from all other packages. It does not authorise reopening done-for-you services or asserting that third-party resale rights exist.
5. **P5 doctrine:** P5 §1 and §6 prohibit external-tenant merchant-account mutation unconditionally. “Human approval” does not make such a write allowed. Output packages/manual use are the external-tenant path.
6. **P6 maturity:** P6 §3 says R-1/R-2 implementation exists in a different, unavailable repo; the older “empty skeleton” observation is obsolete. Do not rebuild that backend here. Expose a configurable adapter and truthful unavailable state. P6 §6 puts accepted trend feed before pins and publishing.
7. **P7 portfolio conflict:** P7 §1 calls for a group showcase, while §11 leaves the cross-business naming exception open. Prepare portfolio templates privately; use a default-off approval flag/allowlist for public named links. Do not invent approval or erase the showcase architecture.
8. **P8 prices and API identity:** P8 §1's USD prices are hypotheses. §6 defers the external identifier decision; §11 D7 remains open. A suggested opaque identifier is not an approved identifier you may mint. Authorised GTIN/ASIN/MPN attributes are not the private registry UPI.
9. **UPI handling:** a backend-resolved UPI remains server-private. `universal_id` or `product_key` must not be substituted as a public UPI. Unmatched/ambiguous records remain unmatched. A theme is not the identity registry.
10. **Forecasts, margins and claims:** code, research or a dated “live” label does not certify current backend output. Preserve provenance, timestamp, model/fee-gate status and unknown states. Distinguish an approved buyer-facing resale-margin estimate from private internal cost/margin.

## Module coverage must be derived, not guessed

Use each brief's §3 and §7, and P5 §3.1's layer map, to build the complete site × module matrix. Inventory numbers and provider names belong in private engineering evidence, not automatic customer-facing copy.

The starting families are ingestion/FMS/providers; identity/UPI; Media360/content/evidence; funnel/scoring; forecasting/causal/prescriptive outputs; workflow/Spine/job receipts; UDMC; pricing/MOQ; shipping/DHL/orders; payments; CRM/intake/reports; assistant/handoff; entitlements/billing; consent/analytics/ads; and governance/admin dependencies. These are a checklist, not a substitute for enumerating every module mentioned in all eight briefs.

The required implementation is a coherent theme family with real local behavior and safe integration contracts. It is not an instruction to rebuild missing services, operate live stores or declare an end-to-end iPaaS deployment from UI fixtures.
