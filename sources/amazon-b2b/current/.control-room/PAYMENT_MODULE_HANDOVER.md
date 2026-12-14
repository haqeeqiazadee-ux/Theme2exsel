# Exsel Payment Module — Handover

**Written 2026-08-01 · reconciled against disk 2026-08-11** (42 verified
corrections applied; full audit trail in `RECONCILIATION_2026-08-11.md`).
Everything a fresh session, another project, or another engineer needs to pick
this up cold. Read this first; the per-card files under `.control-room/cards/`
are the depth behind each line here.

---

## 0. Thirty-second orientation

An **intelligent payment platform** for the theme2exsel storefront: a prepaid
rail, an evidence-gated Pay-on-Delivery (POD) rail with a real risk engine,
per-country method availability, and the measurement layer that decides whether
any of it is making money.

| | |
|---|---|
| **Status** | The store's own WooCommerce Stripe plugin is live in test mode on shop.exsel.ai — **the only live payment path**. Our POD rail is built and dark. Our own prepaid rail (`/prepaid/intent` + `stripe_rail.py`) is built and probed but **unwired — no theme file calls it** — and credential-blocked (`STRIPE_SECRET_KEY`); wiring it or declaring it parked is an open decision. Prepaid *telemetry* (`ff-amz-prepaid.php` → `/prepaid/conversion`) is built, dark on `FF_POD_*`. **Prepaid telemetry is not end-to-end** until the Stripe webhook is registered and the `FF_*` constants are live: every link in the chain is unit-tested, the chain has never run as a chain. And the **POD engine is built but not deployed.** — nothing hosts `app.py`, so the `FF_POD_ENGINE_URL` the theme would call resolves to nothing and every eligibility call fails safe to HIDE. That is the intended posture, not an outage, but it means no POD decision has ever been served. |
| **Tests** | **404** engine tests pass and ruff is clean; the five payment-related root tests pass (159 passed) with paramiko 5.0.0 installed. See §5 for the root-suite caveat. |
| **Committed?** | **YES** — the engine and all payment theme files are tracked and the tree matches HEAD (`83d5ff03` at reconciliation; re-verify, it has drifted once already). Untracked: only the map tooling (`build_payment_system_map.py`, `render_payment_map.py`, `payment_system_map.{json,html}`, card pod-008) — **Codex should commit these**. Codex remains the sole committer. |
| **True state map** | 1 of 17 data flows is `live`. See §2's inventory pointer. |

---

## 1. ⚠ THE TWO-REPO SPLIT — read before searching for anything

This trips up every new session — including the founder, who has referenced
this file at a `yousell-admin` path it has never lived at.

| What | Where |
|---|---|
| **Strategy** (the spec — v7.5, 645 lines) | `C:\Users\PC\yousell-admin\docs\strategy\cod-risk-module\COD_PAYMENT_MODULE_STRATEGY_2026-07-26.md` |
| **Implementation plan** (26 slices, D1–D8) | `…\cod-risk-module\PAYMENT_STRATEGY_IMPLEMENTATION_PLAN_2026-07-27.md` |
| **ALL CODE** | `C:\Users\PC\Projects\amazon-dropship-scoring` |
| Task cards / this doc / the system map | `…\amazon-dropship-scoring\.control-room\` |

If you are in `yousell-admin` looking for the engine, you are in the wrong repo.

---

## 2. Where the code is

> **The full scanned inventory** — all 15 routes with their required and
> blocking env vars, 24 SQLite tables, 16 `ro.yaml` keys, every theme constant
> and hook — lives in `.control-room/payment_system_map.json` (card pod-008).
> Regenerate with `py render_payment_map.py` from `services/pod-engine`. Do not
> inline that inventory here; it drifts, the scan does not.

### Risk + payments engine — `services/pod-engine/`
FastAPI, **stdlib-only for all outbound HTTP** (the lockfile is hash-pinned;
`requirements.lock.txt`). SQLite. Python 3.14.

| Module | Owns |
|---|---|
| `engine.py` | The decision: hard gates, band EVs, per-checkout selection layer, λ, `lane_state_for()` |
| `app.py` | 15 HTTP endpoints, DB schema, HMAC verification |
| `identity.py` | Identity cluster graph, alias expansion, merge safety |
| `reliability.py` | Beta-Bernoulli trust ladder, per-method-class evidence anchors |
| `reconciliation.py` | **DEFINES settlement** (three-way match), run via `POST /ops/reconcile` (the daily close, added 2026-08-11 — see §7 invariant 3) |
| `courier_integrity.py` | F4 rider scorecards, refusal attribution, **lane kill switch (actuated 2026-08-11)** |
| `experiments.py` | S4.1 assignment: holdout, ε-exploration, epochs, secret-seeded hashing |
| `outcomes.py` | Contribution rollup, `cac_breakdown()` — **unwired**: nothing imports it; `/events` inserts straight into `events` |
| `analysis.py` | ITT estimator, CR1 SEs, IPW, DecisionCalendar, alpha spending — **unwired by design**: app.py deliberately does not import it; ships DARK until a decision+outcome join carrying `contribution_minor` exists and a calendar-gated readout endpoint is added |
| `dashboard.py` | Strategy §12 guardrails + **`module_pnl`** (the P2 phase gate); reads tables directly |
| `subsidy.py` | Committed-spend ledger so λ sees reservations before they're incurred |
| `banktransfer.py` | B2B B0 pro-forma rail (zero credit surface, enforced by test) |
| `stripe_rail.py` | **Prepaid rail adapter** — PaymentIntents, webhook verification, currency conversion. Built + probed; no caller yet |
| `eushipments.py` / `poller.py` | Carrier API client + polling loop (the feed is PULL, not push) |
| `pricing.py` | Rate-card and FX helpers |
| `ledger.py`, `shipping.py`, `config_contract.py`, `readiness.py` | **Codex-owned — do not edit** (`readiness.py` is a read-only release-gate CLI) |
| `configure_woocommerce.py` | Lane-0 store configurator *(tooling)* |
| `build_payment_system_map.py`, `render_payment_map.py` | Disk-scan system map builder + renderer *(tooling — currently untracked, local-only until Codex commits)* |

**Config:** `services/pod-engine/config/ro.yaml` — the single source for
economics, priors, lanes, guardrails, checkout policy, carrier rate card, FX.

### Storefront — `roadmap/phase2/amazon_own/`
WordPress child theme (Electro Child). **Six payment-affecting files** — five
inert until their `wp-config.php` constants are defined; one is **ACTIVE ON
LOAD**:

| File | Constants | Does |
|---|---|---|
| `ff-amz-pod.php` | `FF_POD_ENABLED`, `FF_POD_ENGINE_URL`, `FF_POD_ENGINE_HMAC` | POD gateway; renders engine decisions, emits signed events |
| `ff-amz-prepaid.php` | **none of its own** — shares the three `FF_POD_*` constants above ("one experiment, one switch") | Prepaid conversion telemetry (the control arm's feed). Enabling POD necessarily enables this; there is no separate switch |
| `ff-amz-country-policy.php` | `FF_COUNTRY_POLICY_ENABLED`, `FF_COUNTRY_POD_LOCK` | Per-country method availability + admin screen |
| `ff-amz-checkout-policy.php` | `FF_CHECKOUT_POLICY_ENABLED`, `FF_CHECKOUT_DENOM_STEP_MINOR`, `FF_CHECKOUT_RANK_SHARE`, `FF_CHECKOUT_RANK_SALT` | Denomination rounding, surcharge guard, ranking randomization |
| `ff-amz-verify.php` | `FF_VERIFY_ENABLED`, `FF_VERIFY_HMAC`, `FF_VERIFY_DOMAIN` | Public "verify this message" anti-phishing lookup |
| `ff-amz-payment-presentation.php` | ⚠ **ACTIVE ON LOAD.** `FF_PAYMENT_PRESENTATION_COPY` is a kill switch that **defaults ON** and governs *copy only*; the fail-closed POD removal (filter priority 100) and POD-last lock (101) are reachable by **no constant at all** | Payment presentation + fail-closed POD gating layer |

Every one is wired in `functions.php` behind a `file_exists` guard.
**Rollback = delete the one require line.**

**Note — `ff-amz-region.php`** (required by `functions.php`, ON by default) is
region/language/currency *display* bootstrap. It is architecturally forbidden
from gating payment (`display_never_gates_payment` in
`config/exsel_region_contract.json`, enforced by test). Collection currency is
`get_woocommerce_currency()`, never the region's display currency. Do not wire
display currency into the payment path when solving the GBP-vs-RON blocker.

### Fraud-control coverage (F1–F15) — stated honestly

The earlier claim "Fraud controls F1–F15 ✅ built, tested" was **false green**:
8 of 15 tokens had no code referent. Actual state:

| Live | F1–F13 exposure/velocity/SKU caps, identity-cluster controls, F4 courier collusion (scorecards + **actuated** lane suspension), F10 oracle hardening, F11 staff-linked exclusion, F12 instrument binding |
|---|---|
| **NOT built** | **F14** settlement-gated affiliate commissions — no affiliate rail exists yet. **F15** BNPL account-takeover — rides the P3 BNPL rail, which is deferred by the strategy. |

Neither gap is latent risk today: F14 has no affiliate programme to abuse and
F15 has no BNPL rail. Both must be built **before** their rail goes live, and
the harness's G4 gate fails the build if the blanket F1–F15 claim reappears.

---

## 3. What was built, card by card

| Card | Delivered |
|---|---|
| **pod-001** | POD gateway + Phase-0 engine. 6 Codex QA rounds, ~20 defects closed. |
| **pod-002** | S4.1 assignment layer — permanent holdout, bounded exploration, deterministic epochs. |
| **pod-003** | 6-agent parallel sprint: identity, reliability, reconciliation, courier integrity, pricing, analysis. Engine 44 → 283 tests. |
| **pod-004** | euShipments carrier integration. **API coverage audit: 8 of 24 endpoints + 1 unverified**, the rest classified with reasons. |
| **pod-005** | Platform layer — dashboard, `module_pnl`, subsidy ledger, `band_counterfactual`, `lane_state`, verify lookup, checkout policy, B2B rail. |
| **pod-006** | Per-country payment availability (WooCommerce has none natively). |
| **pod-007** | Live wiring: Stripe sandbox connected + enabled; WooCommerce connected. |
| **pod-008** | 3D system map from a true disk scan — 125 nodes · 16 flows · 35 edges · 5 layers · 402 tests. Introduced the 7-state status vocabulary and per-node provenance. Codex FINAL QA PASS (round 3): 0 missing, 0 stale extras. |

---

## 4. External systems

**Evidence class: ASSERTION-FROM-PROBE, as of 2026-08-01**, recorded in
`pod-007-live-wiring.md`. No raw probe output was retained. Treat as
historical, not live; `reports/qa/s3p_payment_readiness.json` already labels
these `verified_historical`.

### Live (probed 2026-08-01)
**Storefront** `https://shop.exsel.ai` — **`fairfields.shop` is RETIRED**
(nameservers gone). Fairfields Wholesale Limited, UK trade supplies.
WooCommerce 10.9.4 · WP 7.0.2 · PHP 8.2.30 · **GBP** · sells worldwide ·
Electro Child 3.7.0. Checkout markup: classic shortcode **ASSUMED, not
probed** — the assumption traces to our own undeployed theme file, pre-dating
the store migration. **Re-probe for `wp-block-woocommerce-checkout` before
relying on the country policy in production** (§7 invariant 7 makes this a
money-path guard).

Gateways at probe time: `stripe` (test mode) + `bacs` enabled; WooCommerce's
built-in **`cod` gateway exists, disabled** — it is generic COD with *no risk
engine, no bands, no ladder*; enabling it believing "COD is done" would ship
unguarded COD.

**Stripe** `acct_1TnKrDFqCE8rJBc0` — "Ejobber LLC sandbox", **test mode**,
country US, default currency USD. Payment method configuration restricted to
**card + apple_pay** (the control keeping regulated BNPL off a UK checkout).
The configuration is `pmc_1TnKroFqCE8rJBc0lAhAF2Rh`, now recorded at the probe
that read it (`.control-room/cards/pod-007-live-wiring.md:97`) rather than only
here — this line used to be the id's sole origin on disk, which made the
handover its own evidence. Re-confirm in the Stripe dashboard before acting on
it: a dashboard change is invisible to this repository. Per-currency capability at
probe time, under the then-default PMC: RON → card, link · EUR → bancontact,
eps, mb_way, satispay · GBP → card, link · PLN → blik. **iDEAL (NL) and P24
(PL) are NOT enabled on this account**, and the account is **US/USD while the
corridor is EU & UK** — strategy §9.2 calls the EEA entity question "an
entity-structure blocker, not a config task" (§6 blocker 11). Re-probe with
`POST /prepaid/methods`.

### Contracting entity (from the provided documents)
**Swiss Point Data, a.s.** — Slovak (EEA) entity: company ID 55089453, VAT/EORI
`SK2121868837`, Diaľničná cesta 2, Senec; statutory rep Ing. Ondřej Holík.
Source: `SK entity data` sheet of the Partner Registration workbook at
`E:\Downloads\! Partner Registration & Activation forms_2026.xlsx` (bank
details in the file, deliberately not copied here). This is the entity in the
euShipments arrangement — the commercial proposal is fulfillment **exSlovakia**.

### Never contacted
**euShipments / Cargus** — the API has **never been called** (no token; =
blocker 4). `courierId 832`, free card-at-door, and the 5,000 RON COD cap are
founder statements plus a contract-PDF rate card (`pod-004` card;
`config/ro.yaml`), not probe results. Prod `api1.inout.bg/api/v1`, test
`test-api.inout.bg/api/v1`. (A `clients2.inout.bg` portal URL appeared in an
earlier draft with no provenance anywhere in the repo — treat as unverified.)

### Source documents (provided 2026-07-28, live on disk)
`E:\Downloads\` — key-facts PDF · onboarding manual PDF · Partner Registration
workbook (EN form BLANK; `SK entity data` sheet FILLED) · CP_ENVISION-CONNECT
rate card (exSlovakia, 31-07-2026). Re-read them there; do not rely on chat
context surviving compaction.

### Credentials
`.secrets/payments.env` — **gitignored** at `.gitignore:180`. Contains the Woo
ck/cs and the Stripe test keys.
⚠ **These were pasted into a chat transcript. Rotate both.** The Stripe pair is
sandbox; the WooCommerce pair grants REST access to a live trading store.

---

## 5. How to run and verify

```bash
cd C:/Users/PC/Projects/amazon-dropship-scoring/services/pod-engine
py -m pytest -q                       # 402
py -m ruff check .
```
```bash
cd C:/Users/PC/Projects/amazon-dropship-scoring
py -m pytest tests/test_manifest_parity.py tests/test_pod_theme_contract.py tests/test_country_policy_contract.py tests/test_configure_woocommerce.py tests/test_theme_deploy_transport_guard.py -q
# Requires the repository's locked dependency environment, including paramiko.
# PHP lint gates (pytest-native, run these too — they are NOT in the five above):
py -m pytest tests/test_s3p_payment_presentation.py tests/test_region_bootstrap_behavior.py tests/test_s3e_email_templates.py -q
```
```bash
py roadmap/phase2/amazon_own/verify_amazon_own_build.py
```
Regenerate the system map (rescans everything from disk):
```bash
cd services/pod-engine && py render_payment_map.py
```
Store survey (dry-run; `--apply` writes keys, `--enable` also switches on):
```bash
cd services/pod-engine && set -a && . ../../.secrets/payments.env && set +a && py configure_woocommerce.py
```

**KNOWN: a bare `py -m pytest -q` at the repo root aborts at collection**
(32 errors, zero tests run). Causes: stale unreadable tmp dirs under `qa/tmp/`
+ `reports/qa/` with no root pytest config to exclude them, and
`services/pod-engine/shipping.py` shadowing the `scripts/shipping/` namespace
package once pod-engine tests prepend `sys.path`. Until fixed (root
`pytest.ini` with `norecursedirs`, or `scripts/shipping/__init__.py`), keep
root runs scoped: `py -m pytest tests/ -q`.

A portable PHP 8.5.9 CLI lives under `.codex-temp/runtimes/php-8.5.9-nts/`
(local lint + isolated theme tests; all 23 theme `.php` files lint clean under
it). It is temporary tooling — production runs PHP 8.2.30, so the on-box
`php -l` deploy gate stays mandatory. Note the test suite binds a *different*
php path (`.codex-temp/tools/php/`); the "hash-verified" label used earlier is
unsubstantiated until the zip digest is checked against windows.php.net.

---

## 6. Open blockers — decisions and credentials, plus two code gaps

| # | Blocker | Owner |
|---|---|---|
| 1 | **GBP store vs RON POD lane.** Store prices GBP; Cargus collects RON; engine economics are RON. And §4 of the strategy puts the **UK in prepaid-only, POD excluded**. POD needs a different market or a multi-currency layer. (Region display currency must NOT be the fix — see §2 note.) | Founder decision |
| 2 | ~~Deploy docroot unknown~~ **RESOLVED 2026-08-11** by read-only SSH discovery: `~/domains/shop.exsel.ai/public_html` (theme dir live, on-box PHP 8.2.30 CLI confirmed). Recorded as `DEPLOY_DOCROOT`/`DEPLOY_BASE_URL` in `.secrets/payments.env`. | — |
| 3 | ~~Theme not deployed~~ **DEPLOYED TO STAGING 2026-08-11**: full payment set + `emails/` unit live on `dev.fairfields.shop`, `wp eval` → `BOOTSTRAP_OK`, gateways build `stripe,bacs`, all routes serving. Files sit **dark** (correct) until `FF_*` constants are defined in `wp-config.php`. Live push still blocked — see the new blocker 13. | SFTP for constants |
| 4 | euShipments **token + Client ID (senderId)** → carrier lane blocked. The API *documentation* was provided 2026-07-28 and fully used (whole pod-004 client built from it) — but the credential pair is issued by euShipments at onboarding step 3, **after** the registration form is submitted, and the form in `E:\Downloads\! Partner Registration & Activation forms_2026.xlsx` is still a blank template (every answer cell reads "Enter your information here"). Submit it; the token follows. | Founder |
| 5 | ~~messaging_domain empty~~ **RESOLVED 2026-08-11**: set to `shop.exsel.ai` — the anti-phishing property §4 wants IS the domain the customer already knows; DNS+TLS exist. Override only if a dedicated pay.* subdomain is provisioned. | — |
| 6 | `fx.eur_ron: 5.25` is a mid-market quote, not the realised rate incl. spread. | Bank/PSP terms |
| 7 | NOTE_CODE annex absent → refusals under-attributed (customer-favourable). | Carrier contract |
| 8 | Stripe webhook not registered → prepaid ladder receives nothing. | Ops |
| 9 | ~~Deploy-manifest gap~~ **RESOLVED 2026-08-11**: all three files added to deployer (+`mkdir` support for `emails/`), verifier (now `files=24 php=23`) and provenance gate; new structural gate `tests/test_functions_requires_shipped.py` asserts every `functions.php` require is in the deploy manifest — the shared-omission class `test_manifest_parity.py` cannot see. | — |
| 10 | ~~Engine secrets unset~~ **RESOLVED 2026-08-11**: `POD_ASSIGNMENT_SECRET`, `POD_HMAC_SECRET`, `FF_VERIFY_HMAC`, `FF_CHECKOUT_RANK_SALT` generated (cryptographic, 32/16 bytes) into gitignored `.secrets/payments.env`, awaiting the engine host. `POD_ASSIGNMENT_SECRET` is a launch constant — **never rotate**. | — |
| 11 | ~~No reconcile runner~~ **RESOLVED 2026-08-11** per the strategy's own definition (§6.2: settled = cleared three-way reconciliation): the poller now stages the carrier's payout **claims** (`carrier_payout_claims`, strict ISO-date validation) and **only** `POST /ops/reconcile` — the new signed daily-close endpoint pod-003 specified — writes `reconciliation_settlements`, refusing to run without the delivery-manifest leg. A one-way carrier claim can no longer settle by itself (tested). Operational note: ops must supply `manifest_rows` at each close. | — |
| 13 | **The live deployer is HARD-BLOCKED by design.** `deploy_amazon_own.py --target live` refuses unconditionally: *"no signature, key or flag will open it, because the detached-signature verifier over the deployment-manifest SHA-256 has not been written."* Staging (`parity/deploy_clone.py`) is the only working path. Writing that verifier is a governance/Codex task — it is the gate between a green staging deploy and production. | Codex |
| 12 | ~~EEA entity formation~~ **NARROWED 2026-08-11 — the entity exists and was in the provided documents**: the registration workbook's `SK entity data` sheet carries a filled-in Slovak contracting entity, **Swiss Point Data, a.s.** (VAT/EORI `SK2121868837`, Senec, Tatrabanka; details in the workbook — not copied here). The founder had also stated in-session: EU VAT + UK VAT + 3PLs all in place. Remaining decision is ONE line: which entity holds the **production** Stripe account — Swiss Point Data (SK, unlocks the EU local-rail set per §9.2) or Fairfields Wholesale Ltd (UK). The sandbox ("Ejobber LLC", US) is neither. | Founder — one confirmation |

**Deferred by the strategy, not gaps:** BNPL rail (P3), B2B credit (dormant
§19.2), logistic/ARIMA/hierarchical models (P2–P3), CUPED (P2), `analysis.py`
wiring (parked pending `contribution_minor`).

---

## 7. Invariants — do not break these

1. **The engine is authoritative for POD.** The country policy can only ever
   REMOVE POD, never add it. Two gates, both must pass. Design detail that
   makes it work: two tiers with opposite defaults (card/wallet allow-everywhere
   fail-open; pod/bank/bnpl deny-everywhere fail-closed); POD keyed on
   **shipping** country, all other rails on **billing**; filter priority ladder
   5 → 20 → 99 → 100 → 101 → 102. If the rules would leave zero methods the
   filter now **fails closed** (`return array()` + logged warning) — an earlier
   card line saying it "returns the unfiltered set" is stale.
2. **Fail-safe is HIDE.** Engine unreachable, malformed input, identity-graph
   error → POD absent. There is no path that fails open to POD.
3. **Settlement is a remittance fact, never a courier scan.** The READ rule is
   absolute and holds: only `reconciliation.settled_order_ids()` may advance
   the ladder. **But the table behind it has TWO writers with different
   evidence standards**: `reconciliation.reconcile()` (the real three-way
   match) and `poller.poll_cod_settlements()` (the carrier's one-way
   `payedNumber`+`payedDate` claim — no ledger cross-check, no amount test).
   **Closed 2026-08-11:** the poller now stages claims in
   `carrier_payout_claims`; `POST /ops/reconcile` is the sole production
   writer of settlements and refuses to run without the manifest leg. A courier *scan* still cannot settle (tested),
   so the collusion threat model holds — but do **not** read
   `settled_order_ids()` as proof of three-way agreement. See §6 blocker 11.
   Two docstrings overstate the guarantee (`reconciliation.py`, `poller.py`)
   and must be fixed in the same change that closes the gap.
   **Prepaid twin of this rule** (`stripe_rail.py`): `is_settled` is
   `succeeded` **only** — `requires_capture` is authorised not captured,
   `processing` is in flight; webhook verification raises (never returns a
   boolean), constant-time, 300s replay tolerance; idempotency `pi:{order_id}`;
   conversion payload carries no PII; a live key outside `POD_ENV=production`
   is refused. Anyone wiring the webhook works to THIS bar.
4. **Currency conversion at the Stripe boundary is mandatory.** See §8.
5. **Codex owns** `ledger.py`, `shipping.py`, `config_contract.py`,
   `readiness.py`. Do not edit.
6. **Codex is the sole committer.**
7. **Classic checkout only** — and currently ASSUMED, not probed (§4).
   `woocommerce_available_payment_gateways` is only *partially supported* under
   Cart/Checkout blocks. A blocks migration makes the country policy decorative
   while still looking enforced — re-implement against the Store API if that
   ever happens.
8. **Pauses are lane/depot/flow scoped**, never platform-wide.
9. **Config comes from `wp-config.php` constants, not the options table** (F11)
   — true of pod/prepaid/verify/checkout-policy, **but not of the country
   policy**: its POD ceiling is defaults ← admin-editable option ←
   `FF_COUNTRY_POD_LOCK` *only if defined*. Undefined, the ceiling is a PHP
   default of 7 countries against the engine's served `[RO]`. Contained only
   because invariant 1's engine gate reads a separate versioned YAML — so
   define the lock with blocker 3, don't lean on the containment.
10. **Four payment files are sha256-pinned** in
    `config/s3_protected_file_hashes.json`, enforced by two test modules.
    Changing any of them requires founder/Codex authorization AND a baseline
    update in the same reviewed change — which is why new payment behaviour
    arrives as a new additive file (`ff-amz-payment-presentation.php`), not an
    edit. Known drift for Codex: the manifest still records two now-tracked
    files as `untracked`/`git_blob: null`, and the provenance test silently
    skips null blobs.

---

## 8. Gotchas that cost real time — learn them here, not again

- **The 100× currency defect.** Stripe holds **HUF at exponent-2**; we hold it
  zero-decimal. Verified live: `amount=5000 currency=huf` → *"50.00 Ft"*.
  Unconverted, every Hungarian order charges one hundredth and every settlement
  reads back 100× too large — silently, into contribution and λ's budget.
  `to_stripe_minor`/`from_stripe_minor` are not optional, and an unknown
  currency **raises** rather than defaulting.
- **Enabling `stripe` is not a scoped action.** It auto-enabled 8 sub-gateways
  including Klarna and Affirm — regulated BNPL live on a UK checkout with none
  of the §16 gating. Worse, `enabled:false` via the Woo REST API **does not
  stick**: this plugin version reads its method list from **Stripe's** payment
  method configuration. Fix it in Stripe, then verify by loading the checkout.
- **The country-policy zero-method fallback was a fail-open** (found and fixed
  by Codex 2026-08-03, recorded in `s3_protected_file_hashes.json`): the old
  branch restored *every* rejected gateway — re-enabling country-disallowed
  bank/BNPL rails exactly when the policy was most restrictive, with no second
  gate for non-POD rails. Now fails closed. It never reached POD (doubly
  gated), so invariant 2 held throughout.
- **"Reconciliation" is three different things.** `reconciliation.reconcile()`
  is the three-way close; `ledger.reconciliation_state()` is the subledger leg
  only (returns the literal string `"reconciled"`); `POST
  /payments/reconciliation` serves the *latter*. Check the callee, not the
  route name; check the writer, not the table name.
- **The poller creates the settlements table trigger-less.** `poller.migrate()`
  issues its own bare `CREATE TABLE` without reconciliation's append-only
  triggers; masked in production only because `app.py:_db()` runs
  `reconciliation.migrate()` first. If the poller is ever scheduled outside
  the FastAPI process, call `reconciliation.migrate(conn)` in its startup.
- **`settled_on` is compared as a string.** The poller writes the carrier's
  date unparsed; a non-ISO format (e.g. `28.07.2026`) **fails open** against a
  date cutoff — capitalizing trust on cash not yet received. Capture one real
  `check-cod-by-order` response and replace the slice with a parse that raises.
- **WooCommerce has no native per-country payment restriction.**
  `WC_Payment_Gateway::is_available()` checks enabled + min/max amount only.
  Shipping zones are for shipping. The filter is the only mechanism.
- **The euShipments feed is POLL, not webhook**, and an unknown reference
  returns **HTTP 200 with a null body**, not 404. Treating 200 as success is a
  fail-open. **`delete/{awb}` is not in the official SDK** — unverified.
- **Test fixtures must speak the counterparty's vocabulary.** A fixture using
  our canonical keys instead of the carrier's silently produced incomplete
  bundles and made a correct test look wrong.
- **Concurrent writers are real.** Other lanes edit `roadmap/phase2/amazon_own/`
  during a session. If the verifier fails on a file you did not touch, prove it
  by testing that file at HEAD, then restore theirs byte-identically (`cmp`).
- **A guard that is defined but never called is not a guard.**
- **`__DIR__` requires are invisible to a theme-directory grep — and fatal.**
  `emails/ff-amz-emails.php` pulls `email-tokens.php` + `base-email-layout.php`
  via `require __DIR__ . '/…'`, unguarded. Shipping the entry file alone (which
  the first blocker-9 fix did) white-screens every WooCommerce page. Proven on
  the clone: `/cart/` and `/my-account/` went to 0 bytes. The `emails/` directory
  is ONE UNIT of 25 files; `tests/test_functions_requires_shipped.py` now walks
  the require graph transitively and is negative-tested to fire on exactly this.
- **LiteSpeed makes deploy probes lie.** A cached `/` returns 200 with real
  bytes while PHP is fataling on every uncached route. Bisecting through a cache
  produces contradictory results — purge, or read the fatal via
  `wp eval` over SSH, which is what finally located this one.
- **Map-building lessons (pod-008):** node existence is not causal truth —
  seven flows type-checked while describing execution the code does not
  perform. A static import graph shows module reachability, not call edges
  (`engine.py` never imports `identity` yet executes it via injection). Never
  regex-parse a structured format to describe it — `^([a-z_]+):\s*$` over
  `ro.yaml` silently dropped `economics` and `priors`, the money gate's own
  numbers. Decorator-to-decorator text slicing mis-attributes in both
  directions.

---

## 9. Picking this up in a new session

1. Read this document, then `RECONCILIATION_2026-08-11.md` for what changed,
   then the card for the area you are touching (pod-001 … pod-008).
2. Open `payment_system_map.html` for the true wiring picture — 1 of 16 flows
   is live; the map's status vocabulary (`live`/`wired`/`unwired`/`dark`/
   `blocked`) is derived from the code, not asserted.
3. Read the strategy section you are implementing — **in the other repo** (§1).
4. Run the suites in §5 to confirm a clean baseline before changing anything.
5. State which strategy section your change serves. Uncited changes to money
   paths are the failure mode this project keeps rediscovering.
6. Declare coverage explicitly. **An integration that does not state what it
   omits reads as complete** — that mistake was made twice here and caught by
   the founder both times.
7. Hand finished work to Codex for QA (five criteria) and commit.

**Memory pointer:** `project_payment_impl_plan.md` in
`C:\Users\PC\.claude\projects\C--Users-PC-yousell-admin\memory\`, indexed from
`MEMORY.md`, points at this file.
