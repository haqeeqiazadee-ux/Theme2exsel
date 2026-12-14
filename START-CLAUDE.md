# Claude execution prompt: build eight Theme2exsel variations

## 1. Your task and your access

You are Claude, the implementation agent for this task. Build eight working, project-specific variations of Theme2exsel using the original Theme2exsel structure, design language and reusable functionality. Deliver code, configuration, tests and installable packages—not just a plan or mockups.

**You have access ONLY to `haqeeqiazadee-ux/Theme2exsel` and tools already available in your execution environment.** All necessary reference files for this task are in this repository. Do not access, clone or request other repositories, Windows drives, the second brain, external agents, production sites, databases, credentials or paid services. References to those resources inside the project briefs are historical context, not instructions you can execute. Do not ask the founder to provide them before doing the work that is possible here.

Envision Connect is the visual reference. You cannot inspect its live website. Use the verified repository-local reference below. Never claim a fresh live-site inspection or production parity that you have not measured.

Access to a repository does not imply a shell or WordPress runtime. Check your actual capabilities first. If you cannot write workspace files, deliver the actual implementation as clearly named file contents or a unified patch, with a resume checkpoint for remaining parts; do not claim that files, branches, ZIPs or tests were created. If you can write files but cannot execute tools, still implement and supply the exact unrun verification commands. Report these limitations honestly rather than returning only a plan.

## 2. Read these sources in this order

1. `docs/theme-variants/REPO-ONLY-SOURCE-GUIDE.md`.
2. `references/envision-connect/PROVENANCE.json` and `references/envision-connect/THEME-FILE-HASHES.json`.
3. The original theme at `references/envision-connect/theme2exsel/`: start with `style.css`, `functions.php`, `header.php`, `footer.php`, `front-page.php`, `inc/`, `template-parts/`, `woocommerce/` and `assets/`.
4. All eight root-level project briefs, completely. These are the business source of truth:

| ID | Brief | Variation slug |
|---|---|---|
| P1 | `P1-envision-connect.md` | `theme2exsel-envision-connect` |
| P10 | `P10-exsel-shop.md` | `theme2exsel-exsel-shop` |
| P4 | `P4-yousell-online.md` | `theme2exsel-yousell-online` |
| P5 | `P5-exsel-ai.md` | `theme2exsel-exsel-ai` |
| P6 | `P6-roshni-pins.md` | `theme2exsel-roshni-pins` |
| P7 | `P7-digitalmindset-co.md` | `theme2exsel-digitalmindset` |
| P8 | `P8-exsel-io.md` | `theme2exsel-exsel-io` |
| P9 | `P9-exsel-trade.md` | `theme2exsel-exsel-trade` |

5. `docs/theme-variants/PROJECT-MATRIX.md`; use it as a navigation and conflict checklist, not a replacement for the briefs.
6. Inspect the existing companion plugin at `plugin/theme2exsel-core/` and the relevant copied source paths listed in the source guide before writing replacements.

**Critical baseline distinction:** the supplied reference is the exact `1.2.5-dev` source from commit `870203585c704a6f8f2f3c59d0ff311a0163723e`, which P1 reports as production-matched on 2026-12-02. The other copied theme under `sources/amazon-b2b/current/.../theme2exsel/` declares `2.0.0`; P1 says that rewrite is held. Do not silently substitute it, mix its files into the baseline, or assume that “current” means deployed. The reference is not a new audit of today's production server.

Source precedence: this task's access/output boundaries; explicit dated founder rulings in each brief; that brief's operative requirements; the source guide/matrix; older copied code and reports. Code proves implementation, not approval or deployment. Conflicting unresolved business decisions remain gated off and go in a decision ledger. Preserve passing existing behavior. Scope this task to theme-family implementation; do not execute the briefs' unrelated backend roadmaps.

## 3. Roles, authority and routing

- **Claude owns execution:** design adaptation, implementation, local verification and packaging in this repository.
- **Codex owns task delegation/routing policy and final QA/git authority:** follow the work order below. Your result is a candidate for independent Codex QA, not your own production approval. Codex performs the final QA decision and decides any later merge, push or deployment under founder authority.
- **Antigravity:** unavailable and not activated in this repo-only task. Do not call it or fabricate its review; record the independent check as unavailable and perform the local checklist.
- **Python SaaS Gurus:** apply their architecture, security and testing responsibilities as explicit local review passes; no external Gurus access or delegation is assumed.
- **Jules:** escalation lane only if the founder later enables it. Record a concise escalation brief for a genuine unresolved issue; do not contact Jules or block other work waiting for it.

One executor is sufficient. Do not spawn agents or require other sessions. Route work sequentially: baseline and contracts → P1 reference variation → remaining seven variations → cross-variation regression and packaging. Continue through unblocked work without repeatedly requesting approval. Checkpoint honestly when execution tools or external services are unavailable.

## 4. Architecture and mutation boundaries

Create this new, self-contained implementation area:

```text
theme-family/
  base/theme2exsel/                 # derived from the pinned reference
  variants/<variation-slug>/        # eight child themes
  plugins/theme2exsel-platform-bridge/
  config/sites/<project-id>.json
  schemas/
  fixtures/
  tests/
  tools/
  dist/                            # deterministic install packages
  docs/
```

Keep `references/`, all eight briefs, `sources/`, and the existing root suite read-only. Do not edit existing root `plugin/`, `child/`, `build/`, workflows or deployment files. Put reuse adaptations into the new implementation area; preserve attribution and licences. Do not unpack the large history bundles unless a specific missing dependency requires it.

Start the common parent as an exact copy of the reference. Prefer hooks, filters, template overrides, configuration and thin child themes. If the parent lacks a necessary extension hook, add the smallest reviewed hook to the **new copy** and record the delta and regression proof. Do not duplicate the complete parent into eight independently drifting implementations. Do not redeclare unguarded parent PHP functions from a child theme. Audit the existing Core plugin's compatibility with the pinned parent before reusing it; do not assume a newer plugin can be activated safely.

Keep platform transport, authentication, entitlements and business integration in the bridge/plugin layer, with site-specific configuration. Themes render safe view models. WordPress/WooCommerce remain the theme platform: no replacement React/Next application, new commerce engine, new pricing engine, new identity registry or new orchestration framework. Existing external applications may be represented through an authenticated, configured interface, not rewritten here.

Each variation must install with the shared parent and required compatible plugin(s), and must remain distinct in navigation, page templates, catalogue/service/workspace modes and enabled modules. Ship a clearly documented site kit for each: parent ZIP, child ZIP, required plugin ZIP(s), configuration example and install/rollback instructions. Do not package a child as a standalone parent that cannot run.

## 5. Preserve the design, adapt the customer journey

Use the original typography and tokens, not a newly invented brand system. The reference includes local Mulish display fonts and the actual system body-font stack; do not replace them with Inter, a CDN font or an invented typeface. Preserve the dark header belt, teal links/accents, amber CTA, white/light surfaces, spacing rhythm, borders, focus rings, button treatment and responsive behavior. Extract exact values from the reference CSS rather than guessing.

Preserve familiar Theme2exsel components where the project needs them: search/header, navigation, cards, refinement sidebar, list rows, detail pages, sticky action area, forms, account/quote flow and assistant affordances. Adapt their content and composition to the business. A company showcase is not a wholesale catalogue; an API workspace is not a retail basket. Do not make eight logo swaps or eight unrelated redesigns. Do not copy Envision's company, legal entity, currency, contact details, commercial rules or customer data into the other brands.

Provide all meaningful pages, navigation, empty/loading/error/disabled states and real local interactions for each brief's approved scope. Unsupported external actions must be visibly unavailable, not dead buttons or fabricated success messages. Demo fixtures must be isolated in an explicitly labelled, non-production preview mode. No invented customers, testimonials, performance numbers, prices, margins, certifications, live inventory or operational-status claims.

Accessibility: keyboard-complete navigation, visible focus, labelled forms and errors, semantic headings, screen-reader status announcements, reduced motion, adequate contrast and usable touch targets. Test narrow mobile, tablet and desktop layouts. Preserve localisation infrastructure, but enable public languages only where the individual brief allows them; P9 is US English only. For Roshni, support Urdu RTL and English LTR without downloading unlicensed fonts or breaking the shared layout.

## 6. Implement the eight business profiles

Use the project matrix and complete briefs to derive a requirement-to-file-to-test traceability table. At minimum:

- **P1 Envision Connect:** flagship trade experience; UK GBP and gated EU/EUR configuration; search, catalogue, certified PDP, MOQ/quantity tiers, quote/account and assistant support. Unknown or invalid zero-tier prices must degrade to an honest quote/unavailable state, not a free product or a fabricated price. Do not fix or operate the live pricing backend.
- **P10 exsel.shop:** US/USD B2C retail, single and multiple units, consumer basket/checkout presentation, delivery/tax clarity and returns. Ejobber LLC is the brief's seller. Card/payment activation remains gated on the stated payment, US product, pricing and tax approvals. It is not the quote-only wholesale P9 site. Future “futuristic Shopify” ambitions stay proposals until accepted.
- **P4 YouSell.online:** global seller-services audience, GBP one-off guide/report services, safe upload intake, order progress and protected report downloads. Guide-only; Class C done-for-you services stay closed. Preserve the narrowly named two-package operating exception without describing it as an upstream licence or widening it. Other packages require their own recorded gates and human capacity where applicable.
- **P5 exsel.ai:** US/USD compound-AI platform interface with three separately entitled units—Compound iPaaS, Predictive AI and Prescriptive AI—plus a bundle. Build differentiated product/workspace/output-package surfaces using the same theme. External tenants receive display/copy/download/manual-use outputs; no merchant-account login, OAuth attachment or mutation. Own-store operational write capabilities remain disabled and outside this task's execution authority.
- **P6 Roshni/Pinova:** Pakistan/PKR, mobile and low-bandwidth, English/Urdu. Trend discovery, confidence/manipulation-risk/freshness, unlinked-trend state, saved research and an internal pin-preview flow. Internal-only MVP; public subscriptions, affiliate publishing and social sharing stay off. Trend-feed acceptance, resolved identity and media rights gate pin generation/publishing. No new score formula, crawler or external social source.
- **P7 Digital Mindset:** company/AI-project showcase first; agency enquiry secondary; evidence-backed cases, about/governance and accessible lead intake. Do not import another business's contacts or claim a mailto link captured a lead. The brief leaves the public cross-business portfolio exception unresolved: prepare its data/templates in private preview, but keep named cross-brand cards/links off public output until the recorded approval exists. Do not enable prohibited “Prime” links or trackers.
- **P8 exsel.io:** US/USD Profit Sheet, Match API, Watch and custom-feed presentation; secure upload/results, unmatched lines, plan/usage/entitlement states, API documentation and export UX. Watch/webhooks and proposed USD prices are not sale-ready by default. Show margin only from an accepted marketplace fee model; otherwise “not calculated.” Respect the unresolved external product-ID decision: no raw UPI/product_key and no newly invented customer identifier scheme.
- **P9 exsel.trade:** US/USD, English-only, quote-only wholesale opportunity experience with curated lots, MOQ, approved demand evidence, saved lists and quote handoff. Ejobber LLC; `buy@exsel.trade`. Payment gateways remain off. Do not convert old GBP prices into US offers or reuse UK fee/VAT tables. Resale-margin estimates require an accepted US model and an explicitly approved public-safe field; private supplier cost and internal margin remain private. Retain legal-draft/trading gates.

Do not activate marketing, pixels, feeds, social publishing, purchases, subscriptions or production writes merely because the UI exists. Preserve every brief's hold and release gate.

## 7. Built-in iPaaS support without pretending to have the backend

Build an exhaustive module inventory from **each brief's section 3**, including P5's Connect/Ground/Orchestrate/Deliver layers and governance rail. Map every referenced module, script, workflow and linked service—not just the examples here. Reuse code found in this repo before adding an interface.

Cover the theme-facing contracts for identity/UPI, FMS/supplier freshness, approved provider/ITScope adapters, Media360/evidence/PDPs, capture pump/funnel/scoring, forecasts/causal/prescriptive outputs, Spine/job receipts, UDMC, pricing/MOQ, shipping/DHL/orders, payments, CRM/report delivery, assistant/handoff, entitlements/billing, consent, analytics/ads gates and platform governance. Administrative tools such as db-map, second brain, Donut, local GPU and folder preview are dependencies or private admin capabilities—not public widgets or code to expose in a browser.

For every site × relevant module, record: brief citation, existing repo path or explicit absence, reusable capability, adapter contract, UI surface or reason none, configuration, status, dependencies, test evidence and remaining owner/decision. Allowed statuses: `IMPLEMENTED_LOCAL`, `ADAPTER_READY`, `BLOCKED_EXTERNAL`, `NOT_APPLICABLE`. Each status needs evidence. A mock passing is not a live integration passing. Do not label unavailable modules completed or silently omit them; a blocked row must still have a usable theme-side contract and safe disabled state where feasible. Use “built-in support” to mean implemented integration boundaries and surfaces, not a claim that missing services, licences or approvals exist.

Contracts must specify schema version, permitted fields, freshness, authentication/authorisation, errors, timeouts and idempotency/replay behavior where relevant. Reuse an evidenced contract when present. If absent, label a new interface `PROPOSED_NOT_BACKEND_VERIFIED`, implement/test its local side, leave the endpoint unconfigured and flag-off; do not invent a deployed URL or deploy a duplicate backend. Keep real secrets server-side; examples contain placeholders only. No paid calls, provider credentials, scheduled jobs, migrations, external email or production connections.

Identity/security guardrails: resolve product identity only through the supplied adapter contract; RESOLVED only, never guess or mint a UPI. Product-offer publication and merchandise transactions require resolved product identity. This is **not** a requirement to invent a UPI for a service package: approved P4 service-package purchases and P8 report generation/delivery follow their own release, entitlement and payment gates, and may return explicitly labelled unmatched product lines. A failed match must not falsely resolve a line or unnecessarily block the entire valid report. P6 may show unlinked trends for research, but cannot publish them as resolved product pins. `upi`, `product_key`, private costs, supplier identities, signing secrets and internal score weights must never leak into public HTML, JS/JSON, DOM attributes, JSON-LD, analytics, public exports, cache keys or edge payloads. Customer-visible listing IDs/GTIN/ASIN/MPN attributes follow the brief; P8's external-ID decision remains gated. Apply field allowlists server-side, not just CSS hiding.

Enforce site/tenant/role isolation server-side, including sessions, uploads, downloads, jobs, caches and configuration. Never trust a browser-supplied tenant/store identifier to select another business's data. Use capability checks, CSRF/nonces, signed server-to-server assertions, safe upload validation, authenticated expiring downloads, input validation/output escaping, endpoint allowlists, generic public errors and no secrets in logs. Unknown or stale data must not become zero, approved, paid or in-stock. Pricing/tax/fee policies stay market-specific; share presentation/transport, not UK/US/EU financial assumptions.

## 8. Work order, Python-first automation and speed

1. **Preflight:** record available Python/PHP/Node/browser/test runtimes and repository baseline. Verify the reference manifest. Read all briefs and create the requirements, module and decision ledgers. Classify reuse as `extend_existing`; justify any replacement/new component. Do not recursively ingest history bundles or unrelated generated data.
2. **Foundation:** copy the pinned parent into `theme-family/base/`, establish eight site profiles and schemas, create minimal bridge seams, and implement local fixture adapters with production mode fail-closed. Keep the read-only reference intact.
3. **Pilot:** implement P1 first and compare it with the unchanged reference using identical fixtures and viewports. Prove that the base design, quote/PDP/account flow and disabled-module behavior survive before extending the family.
4. **Variations:** implement P10, P9, P4, P8, P5, P6 and P7; keep passing profiles intact. Finish actual templates, configuration, functional UI interactions and module boundaries for all eight, not only homepages.
5. **Verify and package:** run the commands below and relevant inherited tests, correct failed sections, then produce deterministic ZIPs and the evidence packet. If context is running low, write a precise resume checkpoint and continue when possible; do not silently drop projects.

Use deterministic **Python-first automation** for inventory, reference hash checks, site/config/schema validation, traceability, fixture generation, secret/private-field scans, package construction and checksums. Keep PHP/JS/CSS where WordPress requires them; do not translate the theme into Python. Reuse installed tools and the repo's existing harnesses. No external dependency downloads are assumed or allowed under this access boundary. If a tool is absent, record the exact unavailable check and provide its runnable command; never invent successful output.

Performance rules: derive all children from one parent, load only the current site's assets/modules, self-host licensed fonts, avoid unnecessary JS/dependencies, paginate large results, bound timeouts/retries and keep client bundles free of backend internals. Use explicit cache scope and freshness. Compare resource sizes, request counts and layout behavior against the local parent; do not claim live Core Web Vitals from fixture tests. Batch independent read-only checks, cache parsed inputs and rerun only affected checks plus final cross-profile regression. Print brief stage outcomes; keep long evidence in files.

## 9. Validation workflow and acceptance

Immediately validate this execution prompt before implementation:

```sh
python scripts/oneshot/validate_prompt_contract.py START-CLAUDE.md --write-report
```

Read `docs/theme-variants/PROMPT-REVIEW.md` for the producer's Codex sanity pass and unavailable-review notes. Do not fabricate a live Codex/Antigravity review from within Claude. If independent reviewers are unavailable, apply and record the same local checklist; final independent Codex QA remains required later.

Create the following repo-local commands during implementation, with the stated meanings, then run them if the runtimes are available:

```sh
python theme-family/tools/verify_reference.py
python theme-family/tools/validate_variants.py --all
python -m unittest discover -s theme-family/tests -p 'test_*.py'
python theme-family/tools/build_packages.py --all
python theme-family/tools/verify_packages.py --all
git diff --check
```

`verify_reference.py` must check the immutable manifest, not regenerate expected hashes from changed files. `validate_variants.py` must validate all eight distinct profiles, required pages, business gates, dependency/module coverage, cross-brand leakage and references to unavailable paths. Package checks must verify safe ZIP roots, WordPress headers/parent Template slug, dependencies, licences, required assets, duplicate/slip paths, deterministic contents and checksums. Tests must exercise actual production code/fixtures, not merely search for reassuring strings.

Run `git diff --check` and record its actual result. The exact historical reference contains pre-existing whitespace warnings; identify those separately with baseline provenance. Require newly authored/modified code to pass, and do not mass-format the immutable reference or claim a nonzero check passed. A copied baseline warning is not permission to introduce new whitespace defects.

Also run PHP syntax checks on every changed PHP file and available JS/CSS checks; execute applicable inherited theme/Core harnesses. Where WordPress/WooCommerce and browser tooling exist locally, boot representative sites and test actual page rendering, navigation/search, forms, quotes/cart where allowed, account/download authorisation, module errors and child/parent loading. Capture reference/P1 comparisons and each variation at narrow mobile/tablet/desktop, keyboard/focus/contrast/RTL, console errors and broken asset checks. If that environment is absent, record `NOT_RUN_ENVIRONMENT` and a precise local setup/test recipe; syntax or mock tests are not a substitute for a WordPress runtime pass.

Required negative cases: forged site/tenant ID; cross-store cache/read/download; missing/expired entitlement; bad nonce/signature; unknown UPI; stale stock/price; invalid zero price; unsafe upload; replay/double submit; unavailable backend; private-field leakage; attempted activation of a held payment, language, portfolio link, tracker or public pin. Show that disabling a module does not crash any of the eight themes.

Acceptance: eight identifiable child themes and profiles, genuine parent lineage, inherited visual design, project-appropriate page sets and interactions, complete module traceability with honest blockers, safe gates/isolation, deterministic install packages, and a truthful per-check execution record. Offline implementation can finish while external activation remains blocked. Do not describe the result as production-ready or fully integrated if required runtime/security/business checks remain unrun or blocked.

## 10. Result packet and handoff

Write under `theme-family/docs/`: `IMPLEMENTATION-REPORT.md`, `REQUIREMENTS-TRACEABILITY.csv`, `MODULE-COVERAGE.csv`, `DECISIONS-AND-BLOCKERS.md`, `TEST-RESULTS.md`, `INSTALL-AND-ROLLBACK.md` and `RESUME.md`. Include the base hash/version and parent deltas; all eight deliverables and package hashes; every changed file; commands, exit codes and test counts; screenshots if actually captured; each external contract/decision still needed; and the distinction between implemented, tested locally and not tested live. A useful adapter plus a disabled state is a valid reported result, not evidence of a live backend.

Do not merge, push, deploy, migrate, enable tracking, send messages or spend money. Use a `codex/` working branch only if Git tooling permits; otherwise supply a clean patch/change manifest. Leave existing source files and external systems untouched. Gate B for any later customer-facing, security, pricing, payment or deployment change requires the brief's independent Opus review and **Codex final QA**; if unavailable, checkpoint unmerged. Never impersonate their approval.

Final response: one compact result packet with status per project, paths to code/packages/evidence, checks actually run, exact blockers and `READY_FOR_CODEX_QA` or `PARTIAL_WITH_BLOCKERS`. Include plan completed, output, validation, corrections, lessons and recommendation in the report rather than a long chat narrative. Do not stop at a plan when implementation work is still possible.
