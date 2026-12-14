# pod-006 — per-country payment method availability

**Status: COMPLETE (2026-08-01).** 403 tests (380 engine + 23 repo-root) ·
ruff clean · theme verifier `OK=True files=20 php=19`.

## The premise, checked

Founder asked for country-scoped payment methods and suggested WooCommerce
already has it. **It does not.** `WC_Payment_Gateway::is_available()` checks the
enabled flag and min/max order amount only — there is no `$countries` property,
and shipping zones govern shipping methods, not payment. Verified against the
WooCommerce source (`class-wc-payment-gateways.php`).

What DOES exist is the `woocommerce_available_payment_gateways` filter, which is
the supported mechanism and the one `ff-amz-pod.php` already uses. Built on that.

**Documented limitation, not silently assumed:** WooCommerce states this filter
is only *partially supported* under Cart/Checkout **blocks** — unsetting a
gateway may not take effect there. theme2exsel runs the **classic shortcode**
checkout, so the filter is authoritative today. Recorded in the file header: a
blocks migration must re-implement against the Store API, because a rule that
still *looks* enforced in the admin while doing nothing is worse than an absent
one.

## Design: two tiers with opposite defaults

| Tier | Classes | Default | Rationale |
|---|---|---|---|
| **Baseline** | card, wallet | allowed everywhere, explicit deny-list | can only cost a conversion → fails open |
| **Conditional** | pod, bank/A2A, bnpl, other | denied everywhere, explicit allow-list | can cost real money → fails closed |

Deny-by-default on every tier would leave an unconfigured country with **zero**
payment methods — a silently broken checkout. Allow-by-default on every tier
would let POD leak into a country with no carrier lane, no cash handling and no
3PL. The asymmetry is the design.

Defaults ship the strategy §4 market posture: POD = RO/BG/PL/HU/CZ/SK/GR,
bank/A2A = NL/BE/PL/AT/PT, **BNPL empty** (P3).

## Decisions worth knowing

- **POD keyed on SHIPPING country; everything else on BILLING.** Cash is
  collected at the door, so the destination decides whether a lane exists; a
  local bank rail (iDEAL, BLIK, EPS) belongs to the customer's own bank. One
  country for both is wrong in both directions. Each falls back to the other so
  a virtual order with no shipping address still resolves.
- **This layer can only REMOVE POD, never add it.** The engine stays
  authoritative — a country allow is a *necessary* condition, never sufficient.
  Two independent gates, both must pass.
- **Zero-methods now FAILS CLOSED** *(corrected 2026-08-11; the original
  fail-open — returning the unfiltered set — was itself found to restore
  country-disallowed BNPL/bank rails and was fixed by Codex 2026-08-03, see
  `config/s3_protected_file_hashes.json`)*: the filter returns an empty list
  with a logged warning and a customer notice rather than resurrecting
  rejected gateways.
- **Priority 5** — ahead of the ranking randomizer (20) and POD ordering (99),
  so neither ever reasons about a gateway that should not be on the page.
- **F11 config discipline preserved.** `FF_COUNTRY_POD_LOCK` in `wp-config.php`
  pins POD geography and is applied LAST in the merge, so no database row can
  override it. The save handler ignores the POSTed POD list entirely when
  locked — a disabled input is a UI affordance, not a security control.
  Merchandising decisions (which local rail shows where) stay editable in admin.
- **Malformed country codes are dropped, not repaired.** A typo silently
  becoming a real country is how a live POD lane appears.
- **Rail classification reuses `ff_prepaid_gateway_class()`** rather than
  restating the token table — two copies drift, and a drifted classifier
  reclassifies a whole rail.

## Admin surface
WooCommerce → Settings → Payments → **Country policy**. Five
`multi_select_countries` fields backed by WooCommerce's own country list, so an
invalid code cannot be entered. POD field renders read-only when locked.

## Files
`ff-amz-country-policy.php` (new) · `functions.php` (guarded require) ·
3 manifests · `tests/test_country_policy_contract.py` (16 static gates —
no PHP runtime on the build box, so these enforce direction-of-failure).
