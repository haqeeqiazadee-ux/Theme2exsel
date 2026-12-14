> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Envision Connect end-to-end QA routine

Objective: verify the Trade customer journey from a new account through payment,
order confirmation, fulfilment, cancellation and refund. A crawl or gateway logo
alone never establishes acceptance. Record PASS, FAIL, BLOCKED or NOT RUN per case.

## Roles, authority and routing

Codex owns execution as execution controller, task delegation and routing.
The independent Codex sanity/review lane reviews this contract and changed test
code; the primary Codex compiles accepted/rejected feedback and owns final QA
authority and all git decisions. Claude may review only when authorized.
Antigravity, Python SaaS Gurus and Jules escalation are not activated for this
task; record unavailable live passes and apply the same checklist locally.
Do not dispatch to those lanes or message other chats without founder authority.
No commit, push, merge or unrelated deployment is part of this routine.

## Source of truth and scope

- Live target: https://envision-connect.com/ and its authenticated WordPress admin.
- `roadmap/phase2/amazon_own/envision-connect/README.md`: actual hosting mapping.
- `roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-pricing-bridge.php`:
  guest enquiry mode, prices and buying controls after login.
- `roadmap/phase2/amazon_own/theme2exsel/`: shared theme; changes affect other stores.
- `audit_public.py`: read-only HTTP/content check; no browser or payment authority.
- Current run evidence: `C:/Users/PC/.codex/artifacts/envision-qa-20261026/`.

Production domain maps to the xtreme-sols.com hosting docroot, not envisionconnect.shop.
The other storefronts, Amazon workbook, unrelated dirty files, and payment-provider
credentials are non-goals. Mutation boundaries: new clearly identified QA account,
its basket/quote list, evidence files, and documented reversible fixes on this site.
Back up old values before any page/settings change. Never change business minimums,
VAT rules, legal terms, merchant accounts or production payment mode by assumption.

## Python-first automation and code execution workflow

From the repository root, use a NEW output folder for each run:

```powershell
python -m pytest qa/envision-connect/test_audit_public.py -q
python qa/envision-connect/audit_public.py --scope core --output C:/Users/PC/.codex/artifacts/envision-qa-core-NEW
python qa/envision-connect/audit_public.py --scope inventory --output C:/Users/PC/.codex/artifacts/envision-qa-inventory-NEW
python qa/envision-connect/audit_public.py --scope all --workers 4 --resume-from C:/Users/PC/.codex/artifacts/PRIOR/results.jsonl --output C:/Users/PC/.codex/artifacts/envision-qa-full-NEW
```

For every sitemap URL, run `--scope all` with a new folder. It fetches every URL;
the default core run checks all ordinary pages in page-sitemap.xml. Inventory-only
does not check page health. Results flush after every page. Interrupted full runs
remain incomplete; preserve evidence and rerun in a new directory. Do not mark
remaining URLs passed. This HTTP checker does not execute JavaScript, discover
every linked route, check assets, or verify purchases.

Speed/performance: one worker by default, at most four concurrent production GETs;
all workers and redirects share one cap of two starts per second. Each thread has
its own HTTP opener. Keep only one full crawl active. Use a new output directory
when resuming; the prior JSONL is read without changes, validated against the new
sitemap and evidence schema. Clean records are copied with their original
timestamps; previous findings are queued for fresh checks while their original
evidence stays in the prior run. Never relabel older evidence as a fresh check.
Use a 25-second timeout and 8 MiB response limit, with
no retry storm or load testing.
Use deterministic Python scripting for sitemap inventory, summaries and evidence
comparison. Existing cases/tests are extended rather than duplicating the theme.
Use the supported cua browser controls for interactive verification. Capture the
rendered outcome after each action; wait for recalculation before comparing money.

## Browser regression matrix

Run guest and fresh Trade sessions separately. On desktop and a mobile viewport,
check navigation, readable controls, keyboard focus, error announcements, and
horizontal overflow. Restore temporary viewport overrides afterward.

| ID | Workflow and acceptance evidence |
| --- | --- |
| A01 | Guest homepage and categories: no trade price; sign-in route is clear. |
| A02 | New Trade registration with authorized QA inbox; duplicate email, invalid email, empty fields and weak-password handling. No terms acceptance without action-time confirmation. |
| A03 | Welcome email arrives in the intended inbox; record arrival/message identifier. A success screen alone is insufficient. |
| A04 | Logout, wrong password, correct login, account session persistence. |
| A05 | Password reset request, inbox delivery, reset link expiry/use; user enters and submits any replacement credential. |
| A06 | Dashboard, Orders, Downloads, Addresses, Account details and Payment methods; profile save/reload; own-order isolation using two authorized accounts. |
| C01 | Header/footer/category/brand navigation and all sitemap ordinary pages; inspect legacy routes as well as homepage links. |
| C02 | Exact SKU, brand, keyword and zero-result search; department restriction and sort order. |
| C03 | Listing pagination/load more: unique products, correct next URL, filters and counts. |
| C04 | Product title, SKU/GTIN, description, specs filter, gallery/zoom, availability and destination price. |
| C05 | Quantity below minimum, at minimum, above stock, zero/negative/fractional inputs. Displayed minimum and initial value must match actual business rules. |
| Q01 | Add to quote list, adjust quantity, coalesce duplicate GTIN, reload persistence, remove, generated email payload. Browser-local saving must be disclosed. |
| Q02 | Contact and Request a Quote: actual inputs, required-field and invalid-email validation, test submission, stored entry and delivered notification. Label tests 'QA TEST - DO NOT FULFIL'. |
| B01 | Add basket item, reload, update quantity, minimum/stock enforcement, remove, empty state. |
| B02 | Coupon toggle opens; invalid code rejected; an authorized valid code calculates/clears correctly. |
| B03 | Cart and checkout agree on quantities, unit/line amounts, shipping, VAT and final currency total. |
| B04 | NL/DE and each supported destination, separate shipping address, no-shipping region, required postal data, unsupported destinations. |
| B05 | Valid VAT ID via authoritative VIES result, invalid/unavailable validation, reverse-charge decision, rounding and invoice totals. Never use invented VAT credentials. |
| P01 | Verify Stripe live/test mode, connected merchant and currency in admin; card fields and wallet configuration; no provider errors. |
| P02 | Verify PayPal live/sandbox mode, connected merchant and currency; cancel/return behavior. |
| P03 | Sandbox success, decline, 3DS challenge, cancellation, timeout and retry; no duplicate orders or charges. |
| P04 | Sandbox webhooks: valid delivery, signature rejection, retry/idempotency, paid order transition and amount/currency match. |
| O01 | Controlled authorized purchase: order-received page, own account history, stock adjustment, merchant payment record, customer/admin emails and matching invoice. |
| O02 | Fulfilment status, tracking number/link and notification; admin order and customer status agree. |
| O03 | Cancellation and stock release, refund approval/provider result/customer email, partial refund and failed refund in sandbox. |
| L01 | Complete Terms/Privacy/Returns/Shipping/Imprint, correct contact/company/processor details, meaningful links, consistent policy text. Founder approves legal/business edits. |
| T01 | HTTPS, HTTP errors, JavaScript console and failed assets; forms/coupon/payment errors are launch findings. |
| T02 | Cache isolation: signed-in prices and basket never leak to guest or another account; do not disable security to pass. |

## Financial safety and validation workflow

Never print secrets or save passwords, cookies, payment details or tokens in reports.
Never submit test card numbers to live gateways. Keep sandbox testing on staging;
never switch the live shop to test mode for convenience. Obtain the founder's exact
test item and spending limit before an ordinary real purchase; the founder completes
payment approval, any binding terms acceptance, CAPTCHAs or credential changes as
required by the active browser policy. Missing staging/payment access is BLOCKED.
Do not certify webhooks, emails, invoices, shipping or refunds without their own proof.

Prompt validation workflow, immediately after creating or editing this routine:

```powershell
python scripts/oneshot/validate_prompt_contract.py qa/envision-connect/RUNBOOK.md --write-report --report-dir qa/envision-connect/validation
git diff --check
```

Request the project-required quick Codex sanity pass. Antigravity live review is
unavailable under the active founder lane restrictions; record that limitation and
run the roles/scope/guardrails/automation/performance/verification/authority checklist
locally. Codex records accepted and rejected feedback before execution.

## Result packet and final QA decision

Write timestamp, environment, account identifier (no password), exact tested URLs,
case outcomes and evidence paths. Distinguish HTTP/content checks, browser checks,
sandbox verification and real order evidence. Include corrections, rollback values,
remaining launch blockers, catalogue coverage denominator and untested cases.
Update the global AI Code Change Log with every changed file and exact patches;
reopen and verify it. If logging fails, report it pending.

Codex final QA is GO only with no unresolved purchase/email blockers and proof of
the full authorized order lifecycle. Otherwise return NO-GO with precise remaining
actions; never turn an unrun/blocked case into PASS to meet a deadline.
