# Task card pod-001 — theme2exsel POD integration (Phase-0 first slice batch)

- **Objective:** integrate the Unified Payment Strategy v7.5 POD rail into the
  amazon_own ("theme2exsel") WooCommerce build as (a) a theme-side gateway/
  eligibility layer and (b) an external Payment Policy Engine, per
  implementation plan v1.1 (D1–D7). Built dark; no deploy.
- **Inputs:** strategy + plan (yousell-admin docs/strategy/cod-risk-module/);
  live theme state per DEPLOY.md; classic-checkout confirmation from
  ff-amz-woo-page-shell.php.
- **Outputs:** roadmap/phase2/amazon_own/ff-amz-pod.php · functions.php wiring
  · POD_INTEGRATION.md · services/pod-engine/{app.py, engine.py,
  config/ro.yaml, tests/test_engine.py, requirements.txt}.
- **Verification run:** `py -m pytest services/pod-engine/tests -q` → 8 passed
  (formula goldens vs strategy §6.5, φ endpoints, dominated-DEPOSIT, hard
  gates, λ=0 kill-switch, F10 contract). PHP lint NOT run locally (no PHP on
  box) — MUST run on-box per DEPLOY pre-flight before any activation.
- **Constraints / mutation boundaries:** no deploy scripts touched (manifest
  additions are a named follow-up); no live server writes; wp-config constants
  never in repo; DEPOSIT never surfaces (D7); fail-safe never fail-open.
- **Business source of truth:** POD = trust instrument of last resort; RO
  pilot lane; assumed-π ⇒ narrowest envelope (config reflects this).
- **QA route:** independent-session Codex QA (five criteria incl. SECURITY)
  before commit; Codex is sole committer.
- **Status:** QA-ROUNDS-1-2-3-4 FIXES APPLIED + independently re-verified —
  local release gate green; staged per explicit commit manifest (18 paths),
  not deployed or activated (2026-07-27; build + R1-R3 fixes: claude ·
  R4 fixes: codex · R4 independent verification: claude).

## R4 independent verification (claude) — one manifest gap found and corrected
Re-ran every claim rather than accepting the report. All confirmed: engine
**25 passed**, manifest+theme contracts **7 passed**, theme verifier **OK=True
files=14 php=13**, lockfile **17 hashes** (win_amd64 + linux x86_64), ruff
**clean within pod-001 scope** — the 3 ruff errors visible when scanning the
whole `tests/` tree are pre-existing E402/E702/F401 in other lanes' files
(test_autonomous_spend_governor, test_keepa_sheets_transaction_closure,
test_rollback_ff_meta) and are not this batch's.

**GAP FOUND: `ff-amz-woo-page-shell.php` was staged-MODIFIED but absent from
the commit manifest.** It is the only file carrying WP-O's relocated 3px
`.ffo-woo--account .customer-login-form` rule. Proven by simulation against
HEAD: the rule exists in neither the committed wrapper nor the committed shell
— only in the working tree. A manifest-scoped commit would therefore have
restored the thin wrapper and dropped the fix, silently returning the overflow
on the next clean checkout. This is the C1 defect class one level up: an
artifact the outcome depends on, missing from the manifest that governs it.
Added to the manifest under an explicit ownership-confirmation note (safe
default = do not lose work). Codex may reassign it to the WP-O batch, but it
must be committed in the SAME change as the wrapper restoration.

## QA round 4 (Codex): integrated repair pass complete
R4-1 fabricated but non-empty decision IDs could authorize exposure (each
`order_created` now binds to a persisted SHOW/CONFIRM decision and matching
identity) · R4-2 a completion could build trust for a different identity
(decision, creation, and completion identities must agree) · R4-3 the initial
synchronous Woo status hook could emit before stock handling finished
(exposure-commit marker suppresses events until status + stock succeed;
`Throwable` rollback compensates partial work) · R4-4 the concurrent 3px
account-overflow fix lived in a thin wrapper (moved to the shared Woo shell
with account-only scope; size guard unchanged) · R4-5 the first tests used
newer packages than the production lock (all 15 locked wheels downloaded for
Windows and Linux x86_64 with `--require-hashes`; tests rerun against the exact
locked runtime).
- **Re-verification:** engine **25 passed**, parity **5 passed**, theme contract
  **2 passed**, Ruff clean, theme verifier **OK=True files=14 php=13**, lockfile
  15/15 downloaded and hash-verified. PHP lint remains the on-box pre-flight.

## QA round 3 (Codex): verdict FIX_REQUIRED — 3 HIGH, 3 MEDIUM. All closed.
R3-1 phantom settlements advanced trust (event-type-specific business models +
referential integrity: a completion counts only against an authorised POD
order_created) · R3-2 one order advanced multiple tiers (logical_key UNIQUE +
COUNT(DISTINCT order_id)) · R3-3 exposure recorded before processing finished
(outbox ordering: status+stock first inside try/catch, event only on success,
post-transition status re-read) · R3-4 reverse parity covered only PHP_FILES
(now the complete covered set; per-class negative tests in
tests/test_manifest_parity.py) · R3-5 unpinned deps (exact pins +
requirements.lock.txt, 15 hash-verified packages, platform caveat documented) ·
R3-6 non-isolated staged set (explicit commit manifest).
- **Re-verification at round 3:** engine **23 passed**, parity **5 passed**,
  Ruff clean, lockfile 15/15 structurally hashed. The remaining cross-lane
  wrapper conflict and exact-lock runtime proof were completed in round 4.
- PHP lint STILL not run locally (no PHP runtime) — on-box `php -l` remains the
  mandatory pre-flight, performed by the deployer with auto-rollback.

## QA round 2 (Codex): verdict FIX_REQUIRED — 3 HIGH, 3 MEDIUM. All closed.
R2-1 eligibility failed open on malformed signed input (Pydantic models now
validate every signed body; malformed ⇒ 400, never a decision) · R2-2 prepaid
orders raised the POD cap tier (theme emits POD-only events — also a data-
minimisation fix — plus a `gateway='exsel_pod'` predicate in settled_count) ·
R2-3 `order_created` fired before the fresh decision (moved into
process_payment after decision + meta persist; checkout hook removed) ·
R2-4 one-sided freshness (ts mandatory, bounded both directions) · R2-5 global
deploy↔verify parity (verifier now parses the deployer manifest and enforces
two-way parity; amazon-home.php admitted + house-checked; **negative test
proves the check fires**) · R2-6 untracked paths + caches (.gitignore added,
caches cleared, all pod-001 paths staged).
- **Re-verification:** pytest **19 passed**; ruff clean (engine + verifier);
  verifier **OK=True files=14 php=13**; parity negative test passes with file
  restore confirmed by sha256; zero untracked under services/pod-engine.
  PHP lint STILL not run locally (no PHP runtime) — on-box `php -l` remains the
  mandatory pre-flight, performed by the deployer with auto-rollback.

## QA round 1 (Codex): verdict FIX_REQUIRED — 3 CRITICAL, 4 HIGH. All closed.
C1 deploy/verify manifest gap (+ `file_exists` guard so a manifest slip can
never fatal) · C2 identity discontinuity between decisions and events ·
C3 missing `lines[]` so SKU pools never counted · H4 event replay/idempotency
(client-minted `event_id` + UNIQUE index + 48h freshness) · H5 "dark" was
false (all 11 hook registrations now behind `ff_pod_configured()`) · H6 stale
cached decision at submission (identity-bearing cache key + 10-min TTL +
forced fresh call in `process_payment`) · H7 inaccurate "verified phone"
claim (renamed to phone-presence; real verification is future work).
Plus ruff clean.

- **Re-verification:** pytest **15 passed** (8 maths goldens + 7 new
  API/replay/identity/SKU-pool tests reproducing Codex's own probes);
  ruff clean; `verify_amazon_own_build.py` OK=True (13 files, now incl.
  ff-amz-pod.php); deploy↔verify parity gap NONE.
  PHP lint still NOT run locally (no PHP runtime) — on-box `php -l` remains a
  mandatory pre-flight; the deployer performs it with auto-rollback.
- **Untracked-state note (Codex QA):** `services/pod-engine/` and this card are
  new paths; they are staged for Codex to commit — no commit performed here.
