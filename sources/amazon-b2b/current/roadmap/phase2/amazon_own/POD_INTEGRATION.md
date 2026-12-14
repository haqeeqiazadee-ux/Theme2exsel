# POD_INTEGRATION — theme2exsel Pay-on-Delivery layer (pod-001)

**Implements:** Unified Payment Strategy v7.5 + Implementation Plan v1.2
(yousell-admin: `docs/strategy/cod-risk-module/`), slices S2.1-client / S2.2 /
S1.7 (theme side) and S2.1 / S2.3-partial / S2.4-core (engine side).
**Product identity:** products are identified by the UPI (full & final product identifier; GTIN-<14> | ASIN-<CC>-<10> | MPN-<BRAND2>-<part>), computed only by upi.gtin14/brand_key/mpn_key and resolved via upi.resolve_product / app.product_upi_final_20261211. ASIN, EAN, SKU, MPN, product_id and store IDs are attributes looked up from/to the UPI; per-SKU pools key on the UPI product. Authority: docs/upi-v5/UPI-CONSUMER-CONTRACT.md.
**Status:** BUILT + Codex-QA rounds 1–4 fixes applied; complete local release
gate green, NOT committed, NOT deployed, NOT activated. Ships **inert** (see
§Dark below).

## What was built

| Artifact | Where | What |
|---|---|---|
| `ff-amz-pod.php` | this directory | Theme layer: engine-gated `WC_Gateway_Exsel_POD` (SHOW/CONFIRM render, silent HIDE, POD-last, trust microcopy), eligibility client (2s timeout, session cache with 10-min TTL + identity-bearing cache key, **fail-safe = HIDE, never fail-open**), quantized fee, statuses `wc-pod-confirm`/`wc-pod-approved`, VAT-ID field, HMAC-signed events with client-minted `event_id` (Action Scheduler, 5 bounded retries) |
| `functions.php` | this directory | +1 **`file_exists`-guarded** require. Rollback = remove that line |
| `deploy_amazon_own.py` / `verify_amazon_own_build.py` | this directory | Manifests updated: the deployer ships `ff-amz-pod.php`; the verifier checks it (deploy↔verify parity restored) |
| `services/pod-engine/` | repo root | FastAPI engine (Phase 0): HMAC `/pod/eligibility` + `/events`, deterministic hard gates, v7.3-corrected band EVs + per-checkout selection layer + λ₀, append-only decisions/events with **UNIQUE event_id** dedupe + 48h freshness window, `config/ro.yaml` pilot config |

## Codex QA round 1 — all 7 findings closed

| # | Finding | Fix | Proof |
|---|---|---|---|
| C1 | Deploy manifest shipped `functions.php` but not `ff-amz-pod.php`; verifier blind to it → possible fatal | Added to **both** manifests; require is now `file_exists`-guarded so a future manifest slip degrades to prepaid-only instead of fataling | verifier `OK=True files=13 php=12`; parity script reports gap `NONE` |
| C2 | Identity keyed `phone:` at decision, `session_id:` at event → velocity/settled counters queried different identities | Events now carry `phone`/`email`/`user_id`/`session_id`; `/events` derives identity with the **same** `engine.identity_key()` inputs as eligibility | `test_identity_continuity_velocity`, `test_identity_frees_after_terminal_status` |
| C3 | Order events omitted `lines` → per-SKU in-flight always 0 | `ff_pod_event_payload()` emits `lines[]` (sku/product_id/qty/line_total_minor) from the order | `test_sku_inflight_counts` (19-unit open order leaves room for 1, blocks 2) |
| H4 | No freshness/nonce/`event_id` → replays and retries double-inserted | Client-minted `event_id` (stable across retries) + `UNIQUE` index + 400 on missing id or ts older than 48h; response reports `deduped` | `test_event_idempotency_replay`, `test_event_requires_event_id_and_fresh_ts` |
| H5 | "Dark" was false — statuses, VAT field, lifecycle hooks registered unconditionally | New constants-only `ff_pod_configured()`; **all 11 hook registrations gated behind it** (the 12th is WooCommerce's own settings hook inside the gateway constructor, which only runs once the gateway is registered — itself gated) | `grep` shows 11 gated, 0 ungated at file scope |
| H6 | Decision cached indefinitely on a hash excluding phone/email/postcode; `process_payment` re-check could return the stale cache | Cache key now includes phone/email/postcode/country; 10-min TTL; `ff_pod_eligibility( true )` at `process_payment` forces a **fresh** engine call | `ff_pod_eligibility( true` present; TTL enforced |
| H7 | "Verified phone" claim inaccurate — only a non-empty check | Renamed in comments/docs to **phone presence**; real verification is explicitly future work (no doc in this repo claims otherwise) | `engine.py:78` comment; this table |

Also closed: **ruff** now `All checks passed` (two unused imports removed).

## Codex QA round 2 — all 6 findings closed

| # | Finding | Fix | Proof |
|---|---|---|---|
| R2-1 (High) | Eligibility **failed open on malformed signed input**: empty `lines`, `qty=-100`, unknown schema all returned `200 CONFIRM`. HMAC proves the sender, not the data | Pydantic `EligibilityRequest`/`EventRequest` models validate every signed body before it reaches the decision core: `qty>0`, non-negative totals, `lines` non-empty, schema string pinned. Malformed ⇒ **400**, never a decision | `test_malformed_signed_input_rejected` (4 rejection cases + a valid control) |
| R2-2 (High) | **Prepaid orders corrupted the POD cap ladder** — events emitted for every gateway; `settled_count()` lacked a gateway predicate. Probe: Stripe completion moved `T0→T1` | Belt **and** braces: theme emits lifecycle events for POD orders only (`ff_pod_is_pod_order()` — also a data-minimisation/DPIA fix, the engine no longer receives non-POD customer data), and `settled_count()` now requires `gateway='exsel_pod'` | `test_prepaid_completion_does_not_raise_pod_cap_tier` (stays T0) + `test_settled_pod_delivery_does_raise_cap_tier` (genuine POD still T0→T1) |
| R2-3 (High) | `order_created` fired on `woocommerce_checkout_order_processed`, which WooCommerce runs **before** payment processing ⇒ a rejected POD attempt created open exposure with an empty `decision_id` ([woocommerce#28113](https://github.com/woocommerce/woocommerce/issues/28113)) | Hook removed entirely; `order_created` is emitted **inside `process_payment()`**, after the forced eligibility call passes and decision metadata is persisted | `grep`: no `woocommerce_checkout_order_processed` registration remains (two comment references documenting the removal) |
| R2-4 (Med) | Freshness one-sided: missing `ts` → 200, year-2099 `ts` → 200 | `ts` is schema-mandatory; window bounded both ways (>48h stale ⇒ 400, >5min future ⇒ 400) | `test_event_freshness_both_directions` (4 cases) |
| R2-5 (Med) | Global manifest parity: deployer had 25 artifacts, verifier 24 — `amazon-home.php` deployed but unverified; doc quoted stale counts | Verifier now **parses the deployer's manifest and enforces two-way parity** (deployed-but-unverified AND verified-but-undeployed), with `amazon-home.php` admitted via `DEPLOYED_EXTERNAL` and subjected to the house checks (ABSPATH, banned calls, brace balance). Counts corrected below | Verifier `OK=True files=14 php=13`; **negative test**: removing `ff-amz-pod.php` from the manifest makes the verifier fail with `parity: verified but NOT deployed -> ff-amz-pod.php`, then the file is restored (sha256 confirmed) |
| R2-6 (Med) | New paths untracked; unignored `.pytest_cache`/`.ruff_cache` | `services/pod-engine/.gitignore` added (caches, `__pycache__`, `*.db`); caches removed; all pod-001 paths **staged** for Codex | `git status`: 10 pod-001 paths staged `A`/`M`; zero untracked under `services/pod-engine` |

## Codex QA round 3 — all 6 findings closed

| # | Finding | Fix | Proof |
|---|---|---|---|
| R3-1 (High) | **Phantom settlements advanced trust**: a signed `completed` event with empty `order_id`, no lines and a negative total returned 200 and moved T0→T1 | Event-type-specific models (`OrderCreatedEvent` / `StatusChangedEvent` / `RefundedEvent`) enforce business invariants — real order id and key, non-empty decision id, `total_minor > 0`, non-empty lines, named from/to; unknown types 400. **Referential integrity in `settled_count()`**: a completion counts only if a POD `order_created` with a non-empty decision exists for that same order | `test_phantom_completion_cannot_advance_trust` (malformed ⇒ 400; well-formed orphan ⇒ 200 but tier stays T0), `test_order_created_business_invariants` (6 cases), `test_unknown_event_type_rejected` |
| R3-2 (High) | **One order advanced multiple tiers** (T0→T1→T2): `event_id` dedupe is transport-level; `settled_count()` counted events, not orders | Second uniqueness axis — `logical_key` = `order_id\|type\|from\|to` with a UNIQUE index, so two distinct signed completions of the same transition collapse to one; and `COUNT(DISTINCT order_id)` | `test_one_order_advances_at_most_one_tier`: second completion returns `deduped: true`, tier stays T1; a genuinely different settled order still advances to T2 |
| R3-3 (High) | `order_created` queued **before** the status update and stock reduction, so a later failure left phantom exposure, and the payload carried the pre-transition status | Outbox ordering: status transition and `wc_reduce_stock_levels()` run inside a try/catch **first**; on failure the customer sees an error, `process_payment` returns failure and **no event is queued**. The order is then re-read so the payload carries the post-transition status | Code path in `process_payment()`; `wc_get_logger()` records the failure branch |
| R3-4 (Med) | "Two-way" parity was **one-and-a-half-way**: reverse parity used `PHP_FILES` only, so dropping `ff-chrome.css` / `ff-chrome-functions.php` / `amazon-home.php` passed silently. The single negative test happened to exercise the one class that worked | Reverse parity now computed from the **complete `covered` set**; a repeatable suite adds **one negative test per artifact class** | `tests/test_manifest_parity.py` — **5 passed**: local-php, wired-cross-dir-php, enqueued-css, deployed-external-template each detected; plus an intact-manifest control. Every case restores the manifest in `finally` with a sha256 assertion |
| R3-5 (Med) | Open-ended `>=` deps are not reproducible | `requirements.txt` pinned exactly; **`requirements.lock.txt`** added — 15 packages (direct + transitive), each with a sha256, installed via `pip install --require-hashes` | 15 packages ↔ 15 hashes, 1:1 verified. Header documents regeneration **and** the platform caveat: `pydantic-core`/`pyyaml` are platform-specific wheels, so the lock must be regenerated on the deploy platform or `--require-hashes` will (correctly) refuse |
| R3-6 (Med) | 65 staged files — not an isolated batch | **`.control-room/cards/pod-001-commit-manifest.txt`** — an explicit 17-path manifest with a pathspec-scoped PowerShell commit command; all pod-001 files fully staged (no mixed staged/unstaged among them) | All 17 paths verified present + staged. Other lanes' staged work deliberately **not** unstaged — see the manifest's provenance note |

**Defect classes now structurally closed:** manifest parity (both directions,
all four artifact classes, per-class negative tests) and lifecycle integrity
(transport idempotency + logical idempotency + referential integrity +
outbox ordering).

## Codex QA round 4 — integrated repair pass
- `order_created` must reference an actual persisted SHOW/CONFIRM decision for
  the same identity; fabricated IDs return 409.
- Creation, completion, and decision identities must agree before a settlement
  can advance the trust ladder.
- A Woo exposure-commit marker suppresses the synchronous initial status hook
  until status transition and stock handling have both succeeded. Failure
  catches `Throwable`, compensates stock/status, and emits no lifecycle event.
- The measured 3px account overflow fix now lives in the shared Woo shell with
  account-only scope; the thin wrapper and strict verifier ceiling remain.
- All 15 hash-locked artifacts were downloaded successfully for Windows and
  Linux x86_64; the engine suite was rerun against the exact locked versions.

## Verification (this box, 2026-07-27, after QA round 4)
- `py -m pytest services/pod-engine/tests -q` → **25 passed** (8 decision-maths
  goldens + 17 API/contract/replay/identity/SKU-pool/validation/ladder/
  integrity tests).
- `py -m pytest tests/test_manifest_parity.py -q` → **5 passed** (one negative
  test per deployed artifact class + intact-manifest control).
- `py -m pytest tests/test_pod_theme_contract.py -q` → **2 passed** (initial
  status suppression + exposure ordering/Throwable regression gates).
- `py -m ruff check` (engine, verifier, parity tests) → **All checks passed**.
- `py roadmap/phase2/amazon_own/verify_amazon_own_build.py` →
  **OK=True | files=14 php=13 | all checks passed**.
- Dependencies: 15 exact packages with hash-verified Windows and Linux x86_64
  artifacts; both platform downloads pass `pip --require-hashes`. Engine tests
  passed against locked FastAPI 0.136.3 / Pydantic 2.12.5 / Uvicorn 0.44.0.
- Git: all 17 pod-001 paths staged and clean; commit manifest filed; zero
  untracked under `services/pod-engine`.
- **PHP lint NOT run** — no PHP runtime on this box. Structural check only
  (braces/parens balanced, ABSPATH guard present, no `get_header/footer/sidebar`
  calls). On-box `php -l` remains a mandatory pre-flight before activation.

## Dark = genuinely dark
With `FF_POD_ENABLED` / `FF_POD_ENGINE_URL` / `FF_POD_ENGINE_HMAC` undefined,
the file defines functions but registers **no** hooks: no gateway, no fee, no
custom statuses, no VAT field, no event emission. Deploying it changes nothing
customer-visible.

## To deploy (Codex/founder — NOT done here)
1. Ship via `deploy_amazon_own.py` (manifest already updated) — on-box `php -l`
   runs in the deployer with auto-rollback.
2. **wp-config.php** (server-side, never in repo): `FF_POD_ENGINE_URL`,
   `FF_POD_ENGINE_HMAC`, `FF_POD_ENABLED` — leave undefined until Track P
   clears strategy §16.
3. Host `services/pod-engine` (uvicorn) reachable from the web host;
   `POD_HMAC_SECRET` == `FF_POD_ENGINE_HMAC`; `POD_CONFIG=config/ro.yaml`.
4. LiteSpeed: confirm cart/checkout excluded from page cache (cache-poisoning
   test: two sessions must never see each other's payment methods).

---

# pod-002 — S4.1 assignment layer (holdout + randomization) — BUILT

**Status:** BUILT, staged separately from pod-001, awaiting Codex QA.
**Why first among the remaining slices:** the strategy classes S4.1 as
**always-on core** and blocks live POD traffic on it. Collecting randomization
is Day 1; consuming it is Tier 1. Without it, cannibalization can never be
measured (POD would be justified by its own conversion, the exact error the
strategy exists to prevent) and Model A would later be fitted on outcomes
generated entirely by its own deterministic policy.

| Artifact | What |
|---|---|
| `services/pod-engine/experiments.py` | Assignment layer: quarterly `decision_epoch`, keyed `_unit`/`_key` draws, `assign()`, holdout share with cumulative floor + per-period ceiling, three-way exploration affordability (value cap · one-per-cluster-per-epoch · monthly currency budget charged to CAC), `coarse_bucket()`, `is_verified()` |
| `engine.py` | Assignment drawn BEFORE any economics; `Decision.assignment` provenance; **hard gates outrank exploration**; holdout ⇒ deterministic HIDE with reason `holdout`; exploration overrides only the EV gate, and only below the unrescuable tail |
| `app.py` | Idempotent column migration (`assignment`, `holdout`, `exploration`, `epoch`, `epsilon`, `order_value_minor`) on `decisions`; three assignment counters on `Store`; **production guard: placeholder assignment secret is fatal when `POD_ENV=production`**, env `POD_ASSIGNMENT_SECRET` always wins |
| `config/ro.yaml` | `experiments:` block — secret, holdout shares/floor/ceiling, ε (0.05 floor), exploration caps, budget, tail threshold |
| `tests/test_experiments.py` | **19 tests** |

**Properties tested (release-gating):**
- *Determinism* — same cluster+epoch ⇒ same arm across 50 draws; **retries cannot re-roll** (the retry-lottery defect); quarterly rotation; secret is load-bearing (different secret ⇒ different arms).
- *Containment* — exploration never overrides a hard gate (off-catalogue SKU and unserved lane both still HIDE with ε=1.0); value cap, per-cluster-per-epoch limit and monthly budget each independently block it; holdout and exploration mutually exclusive; unrescuable tail excluded.
- *Identifiability* — holdout sessions **never** see POD; realized arm, epoch, ε and order value persisted on every decision row (no provenance ⇒ no ITT contrast later).
- *Safety* — placeholder secret fatal in production; ε floor 0.05 enforced even if config sets it lower.

**Test-fixture note:** the arms are always-on in production, so `_client()` and
`load_cfg()` neutralise them by default — otherwise an economics test silently
becomes a test of the coin flip (a 5% holdout across nine identities trips ~37%
of runs; it did, and that failure is what surfaced this). The arms are
exercised deliberately in `test_experiments.py`, where the draw is the subject.

**Verification:** engine **44 passed** (25 pre-existing + 19 new), ruff clean,
manifest/theme contracts **7 passed**, theme verifier **OK=True files=14 php=13**.

**Still out (next slices):** S0.3 PaymentLedger · S2.5 Beta ladder (cap tiers
remain settled-count placeholders behind the same API) · S0.5
identity_cluster_graph · S2.7 carrier adapter · S2.8 confirmation messaging.

---

## Explicitly OUT of this slice
Stripe/PayPal config (S1.1/S1.3), ledgers (S0.3/S3.x), Bayes ladder (S2.5 —
cap tiers are settled-count placeholders behind the same API), carrier adapter
(S2.7), confirmation messaging (S2.8), **holdout/randomization wiring (S4.1 —
always-on core, REQUIRED before any live POD traffic)**, identity_cluster_graph
(S0.5 — Phase-0 uses a strongest-identifier key), real phone verification (H7),
Postgres migration (SQLite is Phase-0 only).

## QA route
Money path ⇒ independent-session Codex QA (five criteria incl. SECURITY: HMAC
on every call, no secrets in DB/options, F10 response contract, replay
protection). Codex is sole committer.
