# Test results

**Re-run after re-QA of dda2089** (QA-RESPONSE-dda2089.md): 72 unittest tests OK, including test_compat, which loads the real envision-connect mu-plugins and the real YouSell mu-plugins and Services child. Also:

- 94/94 PHP unit assertions.
- 8 profiles PASS.
- 8 packages (parent, bridge, 6 children) and 8 kits PASS.
- compat_inventory: 0 static problems.
- Inherited harnesses identical to the reference.
- 28 browser checks clean; P1 home pixel-identical to the reference.
- 0 whitespace warnings in new or modified files.
- Three regression tests were each confirmed to fail on the pre-fix code.

**Re-run after Codex QA on c14fc14** (see QA-RESPONSE-c14fc14.md): 51 unittest tests OK; 83/83 PHP unit assertions; 8 profiles PASS; 9 packages (parent, bridge, 7 children; P1 has no child) and 8 kits PASS; inherited harnesses identical to the reference; 32 browser checks with 0 console errors, 0 failed requests, 0 overflow, focus visible, P1 home pixel-identical to the reference at 360 and 1366 px; whitespace: 0 warnings in new or modified files. The concurrency regression test was run 8 times (all pass) and confirmed to fail against a non-atomic claim. Figures below this line describe the original c14fc14 run where they differ.

Run on 2026-12-14 in the task sandbox: Python 3.11.18, PHP 8.3.6 CLI, Node 22, Playwright 1.63 with Chromium 158. Repository base commit `a08896d` (origin/main), branch `codex/theme-family-variants`. Every line below is from an actual run; nothing is extrapolated.

## Required commands

| Command | Exit | Result |
|---|---|---|
| `python scripts/oneshot/validate_prompt_contract.py START-CLAUDE.md --write-report` | 0 | PASS 111/111 (100.0%). The run rewrote one path field in the committed JSON report; that change was reverted so Codex's record stays as committed |
| `python theme-family/tools/verify_reference.py` | 0 | 176 files, 7,666,989 bytes, SHA-256 and git blob ids match the manifest; base = 175 unchanged + 1 modified (as declared) + 5 added |
| `python theme-family/tools/validate_variants.py --all` | 0 | 8 profiles PASS (schema, pages, gates, markets, leakage, distinctness, coverage, sync, no redeclared parent functions) |
| `python -m unittest discover -s theme-family/tests -p 'test_*.py'` | 0 | Ran 42 tests, OK (about 11 s) |
| `python theme-family/tools/build_packages.py --all` | 0 | 10 packages and 8 kits; rebuilds are byte-identical (asserted in test_packages) |
| `python theme-family/tools/verify_packages.py --all` | 0 | verified 10 packages, 8 kits: PASS |
| `git diff --check` (via `python theme-family/tools/check_whitespace.py` on the staged change set) | git 2 / tool 0 | 111 warning lines, all in 5 base files byte-identical to the reference (`page-cart.php` 67 and `page-checkout.php` 38 CRLF lines, `theme.min.css` 4, `critical.min.css` 1, `theme.css` 1 blank line at EOF). Zero warnings in new or modified files. The non-zero git exit is the inherited baseline, not a pass |

## Additional checks

| Check | Exit | Result |
|---|---|---|
| `php theme-family/tests/php/unit.php` (bridge production classes) | 0 | 74/74 assertions |
| `python theme-family/tools/run_inherited_harnesses.py` | 0 | Parent harnesses produce identical results on the reference and on the base: locale 51/51, locale cache PASS, localized routes PASS, ordered-with 13/13, production probes 58/58, production scrub 24/24, price presentation **202/247 on both** (a pre-existing baseline failure with the copied `ff-amz-*.php` sources; not introduced here and not fixed here) |
| `php -l` on every new/changed PHP file (test_tools) | 0 | no syntax errors |
| `node --check family.js` (test_tools) | 0 | OK |
| `python theme-family/tools/audit_core_plugin.py` | 0 | No static conflict between Core 2.0.0 and the 1.2.5-dev parent; not bundled (runtime unverified) |
| `python theme-family/tools/browser_check.py` | 0 | 33 page/viewport checks: 0 console errors, 0 failed requests, 0 horizontal overflow, focus visible on the first 8 Tab stops everywhere; P1 home vs unchanged reference **pixel-identical** at 360 and 1366 px. Screenshots in `docs/screenshots/`, details in `docs/browser-check.json` |

## What the 42 tests cover

- **test_render (22):** every page of all 8 sites rendered through the real parent `functions.php`, the child and the bridge. Each page has one h1, landmarks, a skip link and a status region; labels for inputs; disabled controls carry their reason. No private markers, trackers, hreflang alternates or other brands' names appear. Sites render without the bridge (modules show "not connected"). A site/theme mismatch fails closed. Prices stay hidden; US/PK structured data; noindex for P6/P9; P6 Urdu RTL; P9 ignores Urdu. Per-site gate states are checked for P1, P4, P5, P6, P7, P8, P9 and P10. Preview fixtures are used only outside production. RESOLVED-only listings; MOQ required for lots; "Not calculated" margins.
- **test_rest (11):** P1 quote stored once with replay returning the same reference; bad nonce; bad idempotency key; field validation; rate limit 5/10 min; forged site; P9 and P7 closed gates; unknown form; upload requires login and a real HTTP upload; downloads with another user's, expired, other-site or garbage token are refused.
- **test_tools (8):** reference verification; validator passes and **catches seven injected violations**; children in sync; family CSS adds no colours, fonts or remote assets; JS/PHP syntax; parent inert without a family child (renders byte-identical to the reference).
- **test_bridge_core (1)** runs the 74 PHP assertions: zero, negative, NaN, stale and future prices; currency mismatch; stale stock; identity without a registry key; private-key stripping; token tampering, expiry and binding; php/svg/binary/fake-xlsx uploads; formula-safe export; replay; rate limit; entitlements; adapters (production with no fixture fallback, non-https refused, backend down, other-site response, schema mismatch, signed request).

## Required negative cases

| Case | Evidence |
|---|---|
| Forged site/tenant id | test_rest.test_forged_site; test_render.test_site_mismatch; unit: response for another site discarded; path-traversal site id rejected |
| Cross-store cache/read/download | Download token bound to site and user (test_download_negative); idempotency slots scoped per site (unit); entitlements scoped per site (unit) |
| Missing/expired entitlement | unit; test_render.test_p5 |
| Bad nonce/signature | test_rest.test_bad_nonce_and_idempotency; unit: bad/tampered token signature; adapter request signing |
| Unknown UPI | unit identity classification; test_render.test_p10/test_p9_lots (unresolved and key-less listings hidden); test_p8_results (Unmatched) |
| Stale stock/price | unit (stale price -> quote, stale stock -> unknown) |
| Invalid zero price | unit (zero/negative/NaN/MOQ 0 -> quote) |
| Unsafe upload | unit (double extension, svg, size, php payload, NUL bytes, fake xlsx); test_rest (non-upload path refused) |
| Replay/double submit | test_rest.test_p1_quote (one record, same reference) |
| Unavailable backend | unit (adapter error state); every module in production mode shows "not connected" |
| Private-field leakage | unit (allowlist, leak finder); test_render (fixture upi and identity ref never rendered) |
| Held payment / language / portfolio link / tracker / public pin | unit hard-closed gates; validator gate policy; test_render P9 language, P7 portfolio, tracker scan, P6 Create pin disabled, P10 checkout |
| Module disabled does not crash | test_render.test_without_bridge (all 8 sites, all pages) |

## Not run: environment (`NOT_RUN_ENVIRONMENT`)

No WordPress or WooCommerce install, database or web server is available in this sandbox, and no downloads are allowed. The PHP harness (`tests/php/wp-stubs.php`) implements hooks, escaping, theme_mod filters and template lookup, and answers 14 load-time calls (cron, taxonomy, query helpers) with `false` (`tests/php/wp-autostubs.php`). It is not a WordPress runtime. Not yet verified:

- WordPress boot with the real core; template hierarchy; `wp_robots` output; enqueue order.
- WooCommerce shop, PDP, cart, checkout and account pages under each child; the P4 order buttons against live products 4352/4353.
- REST cookie authentication, real multipart uploads, `move_uploaded_file`, private-directory deny rules on the actual web server, and streamed downloads.
- Polylang/WPML interplay, Customizer, WP-CLI `t2xb install-pages`.
- Screen-reader output, full WCAG contrast audit, Lighthouse/Core Web Vitals (no live claims are made).

### Runtime recipe (for Codex QA or staging)

1. WordPress 6.4+ with PHP 8.1+ and WooCommerce 9+; one site per kit (or multisite).
2. Install as in INSTALL-AND-ROLLBACK.md with `T2XB_MODE=preview` and `WP_ENVIRONMENT_TYPE=staging`.
3. `wp t2xb install-pages`, then publish the drafts.
4. For each site, visit home and every profile page at 360/768/1366 px; tab through the header and forms; check the browser console.
5. P1 and P9: add a product with GTIN to the quote list and submit the form (P1 stores a record under Tools > Site requests; P9 must refuse while `trading_open` is closed).
6. P8: sign in, upload a CSV with valid and invalid GTINs; confirm unmatched/not-checked lines and the signed CSV export; confirm a second user cannot use the link.
7. P4: create a `t2xb_file` for a user with `_t2xb_site`/`_t2xb_path` meta; download as that user, then as another user and after 15 minutes.
8. Switch `T2XB_SITE_ID` to another site: every module and form must show the not-configured state.
