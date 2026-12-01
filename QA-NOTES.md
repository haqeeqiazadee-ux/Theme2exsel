# QA notes — theme2exsel suite

## Codex review history (companion plugin)

| Round | Commit | Verdict | Scope of findings |
|---|---|---|---|
| 1 | working copy | REJECT | 3 P1 plugin (Store API price leak, pay_for_order bypass, packager relocation) |
| 2 | 2778c03 | REJECT | 2 P1 plugin (Store API price_range/filters, order-pay route) |
| 3 | b001acd | REJECT | 2 P1 plugin (variation price via AJAX, admin-ajax order-pay bypass) |
| 4 | 0a9868b | REJECT | 1 P1 + 1 P2 plugin (theme-independent hiding, subdirectory order-pay) |
| 5 | 217bfc2 | REJECT | 1 P1 plugin (classic price filters/widget) + 1 P2 probe |
| 6 | 56dd7f4 | REJECT | 2 P1 + 1 P2 plugin (block price paths) |
| — | 8ccc4a8 | — | design change: fail-closed hidden prices at the WooCommerce data layer (BUILD-SPEC §9) |
| 7 | 8ccc4a8 | REJECT | 1 P2 plugin (price-sort callback) + 2 P2 probe |
| 8 | 3fed649 | REJECT | 3 P2 probe; no plugin findings |
| 9 | a7cc87e | REJECT | 4 P2 probe; no plugin findings |
| 10 | e79cded | REJECT | 3 P2 probe; no plugin findings |
| 11 | c63c5ac (code = f53370a) | plugin ACCEPT, probe ACCEPT | 1 P3 probe (follow-up list) |
| 12 (final, founder ruling) | 9e538d9 | plugin REJECT, probe REJECT | 38 findings, all fixed in 7bc21ef (table below) |

## Founder ruling, 1 December 2026 — final exhaustive round 12

Founder's words (relayed by the Master Controller session): "Give Codex one last chance to report all failures., fix
them and the n update github". This replaces the split-verdict ruling that followed round 11 (kept below for history):

- Round 12 is the last Codex round. Codex was asked for every failure at every severity, across the plugin, the probe
  and the build tooling.
- Every finding is fixed, each with a test or fixture, or recorded here as disputed with the reason and evidence.
- The fixes are verified by the self-tests, the plugin checks and the full canary probe on the final commit. No
  further Codex round is required.
- `review/round8` is then merged to `main` and pushed. No deploy: the D-E3 theme deploy stays held.

### Round 12 findings and fixes

Severity counts: plugin P1 ×4, P2 ×22, P3 ×4; probe P2 ×4, P3 ×1; build P2 ×3 (38 in total). Fix commit for every
row: 7bc21ef.

| ID | Scope | Sev | Finding | Fix | Verified by |
|---|---|---|---|---|---|
| Z1 | plugin | P1 | order-pay exemption let a checkout POST (`woocommerce_checkout_place_order` + `_wpnonce`) through | `paying_real_order` accepts only a POST with `woocommerce_pay` + `woocommerce-pay-nonce` and no checkout/cart fields; new `woocommerce_checkout_process` guard refuses checkout while prices are withheld | probe `classic_checkout_bypass` (real nonce, real basket) |
| Z2 | plugin | P1 | `min_price`/`max_price` survived in `$wp->query_vars` | removed from `$wp->query_vars`, `pre_get_posts`; fail-closed `posts_clauses` guard (`AND 1=0` on any price-lookup WHERE, ORDER BY reset to date) | probe price-filter crawl cases |
| Z3 | plugin | P1 | WP REST `wc/v3`-style product routes and Product Collection block queries not covered | query-var strip on `query_loop_block_query_vars`, `rest_product_query`, `woocommerce_shortcode_products_query` + the SQL guard above | probe Product Collection page + `rest_ids` crawl |
| Z4 | plugin | P1 | saving pricing settings left page caches serving priced HTML | `theme2exsel_core_on_settings_change` on add/update of `t2xc_pricing`, `t2xc_modules`, `t2xc_seo`, `t2xc_checkout_guards` → `theme2exsel_core_purge_page_caches()` (theme cache bump, major cache plugins, object cache, `theme2exsel_core_visibility_changed` action) | code review |
| Z5 | plugin | P2 | sale status observable through on-sale SQL selection | `pre_transient_wc_products_onsale` returns `array()` while withheld | probe on-sale block/shortcode pages |
| Z6 | plugin | P2 | guest-checkout option out of sync with the model | `pre_option_woocommerce_enable_guest_checkout` derived from the model | code review |
| Z7 | plugin | P2 | zero-quantity updates skipped MOQ; no final cart/checkout MOQ check | `theme2exsel_core_min_order_shortfalls()` checked on `woocommerce_check_cart_items`, `woocommerce_after_checkout_validation`, `woocommerce_store_api_cart_errors` | code review |
| Z8 | plugin | P2 | SQLite `GET_LOCK` emulation returns `'1=1'`, treated as a held lock | `theme2exsel_core_db_lock()` true only on `'1' === (string) $got`; basket save atomic INSERT when no row; invoice number claimed atomically with `add_option('t2xc_inv_claim_<id>')` | E2E on SQLite store |
| Z9 | plugin | P2 | uninstall deleted the invoice/enquiry counters while records stay | counters `t2xc_invoice_counter`, `t2xc_enquiry_counter` are kept on uninstall | uninstall code + readme |
| Z10 | plugin | P2 | multisite uninstall cleaned only the current blog | batched `get_sites()` + `switch_to_blog()` over every site | code review |
| Z11 | plugin | P2 | issued invoice re-rendered from today's data | issued HTML snapshot `_t2xc_invoice_issued_html`; `render($order, $fresh = false)` | code review |
| Z12 | plugin | P2 | tax analysis put the whole base on the first rate | `item_rate_amounts()` with a per-rate, compound-aware base | code review against WooCommerce tax totals |
| Z13 | plugin | P2 | tracking removal compared against a different fallback ID | shared `theme2exsel_core_tracking_item_id()` for display and removal | code review |
| Z14 | plugin | P2 | consent cookie double-encoded | `setrawcookie` + `rawurlencode(json)`; structural validation on read | probe consent pages |
| Z15 | plugin | P2 | essential-only HTML had no parked pixel scripts, so cached pages broke later consent | pixels always output in `parked` mode while consent is on | probe consent pages |
| Z16 | plugin | P2 | pixel values assumed two decimals | `theme2exsel_core_pixels_precision()` / `theme2exsel_core_pixels_money()` per currency | code review |
| Z17 | plugin | P2 | assistant base URL lost `?rest_route=` on plain permalinks | `'base' => untrailingslashit( rest_url( ... ) )` | probe subdirectory plain-permalink site |
| Z18 | plugin | P2 | assistant transcript storage shared across users/sites | `ctx` = HMAC of home URL + user id; storage keys and BroadcastChannel namespaced by it; other contexts cleared | code review |
| Z19 | plugin | P2 | author-sitemap refusal trusted any login-cookie name | verified at `init` with `is_user_logged_in() && current_user_can('list_users')` | probe sitemap crawl |
| Z20 | plugin | P2 | enquiry body lost backslashes | `wp_slash()` on `post_title` and `meta_input` | code review |
| Z21 | plugin | P2 | relocated theme SEO/checkout files loaded with their modules off | `theme2exsel_core_switch_raw()`: `theme-seo.php` only with SEO on, `theme-checkout-fields.php` only with pricing on | packager relocation check |
| Z22 | plugin | P2 | disabled llms/IndexNow routes rendered the home page | explicit 404 for disabled or unmatched routes; rewrite flush via `t2xc_flush_rewrites` | code review |
| Z23 | plugin | P2 | setup overwrote an existing draft privacy page | only an untouched core draft stub is replaced | code review |
| Z24 | plugin | P2 | setup always replaced the front page | front page set only on a fresh/broken site or with `replace_front_page` | E2E fresh site |
| Z25 | plugin | P2 | partial setup marked as done | `t2xc_setup_done` only with no error; wizard shows "Setup incomplete" | code review |
| Z26 | plugin | P2 | no demo product carried data for every PDP block | demo: every product has a GTIN; T2X-DEMO-001 carries reasons, specs, box contents, FAQ, similar (3 EANs), m360 variants, a PDF datasheet and an MP4 video; importer handles `gtin` and `meta_json` assets (see disputed note 1) | E2E `PDP_V2_MARKERS` on T2X-DEMO-001 |
| Z27 | plugin | P3 | "Sign in to see prices" missing from POT | POT regenerated | POT grep |
| Z28 | plugin | P3 | honeypot visible once inline style is stripped | `.t2xc-hp` hiding rule in `enquiries.css`; `aria-hidden` allowed | code review |
| Z29 | plugin | P3 | class typo `t2xc-enquiryuiry-body` | fixed to `t2xc-enquiry-body` | grep |
| Z30 | plugin | P3 | uninstall left `t2xc` transients | transients and site transients deleted | code review |
| Z31 | probe | P2 | probe tested the source folder, not the packaged plugin | `install_packaged_plugin()` installs `dist/theme2exsel-core.zip` | full probe run |
| Z32 | probe | P2 | no Product Collection block in the fixture | Product Collection block on the blocks page; WP REST product endpoint seeded | full probe run |
| Z33 | probe | P2 | API seeds used pretty `/wp-json/` on the plain-permalink site | `api_url()` builds `?rest_route=` URLs; `rest_ids` coverage required | full probe run (subdirectory site) |
| Z34 | probe | P2 | classic checkout test used an empty basket and no nonce | `classic_checkout_bypass` uses a real basket and a real checkout nonce | full probe run |
| Z35 | probe | P3 | exponent glued to a currency code not matched (was Y1) | currency-aware boundaries on the exponent matcher + combined fixtures | matcher self-test |
| Z36 | build | P2 | E2E PDP markers checked only broad containers | `PDP_V2_MARKERS` per block (layout, key facts, spec tables, questions, version chips, similar/brand, box contents); videos/documents checked through the theme builders (see disputed note 2) | E2E PASS, builders 1,1 |
| Z37 | build | P2 | packager gates missed escaping, nonce/capability, prefixes, load-time remote calls, licence headers | `envato_gates()` covers all five; any wrong text domain is an error; negative fixture proves each gate fires | packager PASS + negative fixture |
| Z38 | build | P2 | readiness accepted an older server on the port | `port_free()` before start; `server.poll()` after start (E2E and probe) | E2E + probe start |

### Disputed or scoped (founder ruling: record reason and evidence)

1. Z26, "bought together / ordered with" block: not seeded by the demo. The theme builds it from real order history
   only, and the demo must not create fake orders (standing rule: never fabricate store orders or records). Every
   other PDP block has demo data and is checked by the E2E run.
2. Z36, videos and documents: the theme renders them only from https URLs (a theme rule, not a plugin one). The local
   E2E store runs on http, so the check calls the theme's own builders (`theme2exsel_pdp_videos`,
   `theme2exsel_pdp_documents`) with the demo's attachment URLs served as https through a read-only filter. Result:
   1 video, 1 document.
3. Z9: of the two possible fixes (renumber or keep the counters), the counters are kept on uninstall so numbers are
   never reused. Recorded as a design choice, not a dispute.

### Found during final verification (same fix commit)

- E2E: demo JSON meta was slashed twice on import (WooCommerce slashes meta itself), so the theme could not decode it;
  the importer and the E2E check no longer add `wp_slash`.
- Packaging: the packager drops every folder named `docs`, so the demo's `docs/` datasheet never shipped; the demo
  folder is now `demo/documents/`.
- Probe `sale_badge_hidden`: the Product Collection block added for Z32 brings WooCommerce CSS with widths such as
  `25%`, which the bare `5%` search matched (false positive in enquiry and login modes). Stylesheets are stripped and
  the percentage must stand alone; 6 regex fixtures cover CSS, style attributes, `-5%`, `5 %`, `0.5%`, `15%`.
- Probe `uninstall_removes_options_and_user_meta`: updated to the Z9/Z30 behaviour. It now requires no user meta, no
  other `t2xc_` options, both counters kept and no `t2xc` transients.
- Packager theme source: read from a `git archive` export of Amazon-B2B (`--theme` or `T2X_THEME_SRC`), never from
  a working tree. The export used is from main 0fa39ca4, and the theme folder there is identical to the PR 613
  merge.
- A stray form-feed character in an `enquiries.php` comment was removed.

### Round 12 closure follow-up (Master Controller closure check on main 9275895: Z23 and Z37 only partly closed)

- Z23: `theme2exsel_core_is_untouched_privacy_stub()` replaces only the exact draft row WordPress's installer writes.
  WordPress core (`wp_install_defaults()`, wp-admin/includes/upgrade.php) inserts it directly into the posts table as
  page ID 3 with guid `<home>/?page_id=3`, the translated title and slug, a real GMT date equal to its modified date,
  and the default privacy text. A draft made through any WordPress API (editor, REST, Settings > Privacy > Create,
  `wp_insert_post`) gets an empty slug and the floating GMT date `0000-00-00 00:00:00`, so it can never match, even
  with the same text. `theme2exsel_core_privacy_installer_fingerprint()` checks that row (and a SHA-256 match to the
  default template for the site and locale); the wrapper adds: the site's privacy page, not made by setup, no
  revisions, template meta `default`.
  E2E fixture `def:1,0,0,0,0,0,0:floating`: the installer row is replaced. Six rows are kept: the same draft made
  through an API, the installer row with the user's own text, edited later or under the user's own title, an explicitly
  dated draft with the installer's slug and text under another id, and a real `wp_insert_post` draft (its GMT date
  is checked to be the floating zero date). A real fresh install's draft is replaced.
  Scoped residual (pass 3): a person who deliberately forges the installer's row byte for byte (`wp_insert_post` with
  `import_id` 3, the installer's slug, GMT date, guid and template meta, and WordPress's default text) and then
  never saves it would still be replaced. Two reasons it is accepted: it needs deliberate forgery, since no draft
  made through the editor, REST, Settings > Privacy or `wp_insert_post` without those fields matches; and the text
  replaced is by construction identical to WordPress's own default template, so no text anyone wrote is lost.
  A content-based test cannot tell a byte-identical forged row from the real one.
- Z37: the escaping gate judges every comma-separated argument of an echo and every concatenated part of it:
  - flagged: variables, unlisted calls, and double-quoted strings that interpolate (escapes read left to right, so
    `"\$x"` interpolates);
  - a safe call counts only when it is the whole part (`esc_html($a) + $b` is flagged);
  - a part that starts and ends with a quote counts as a literal only when it is exactly one string
    (`'a' ? $x : 'b'` is flagged);
  - for a plain ternary (parenthesised or not), only its two branches, judged before concatenation is split because
    `.` binds tighter than `?:`; `?:`, `??` and nested forms judge every piece;
  - a `;` inside a string no longer ends the statement;
  - echo statements are found by PHP's own tokenizer (`build/php_echo_statements.php`), not by pattern: keyword
    case (`ECHO`), `echo(`, `print`, `<?=`, multi-line statements and comments are read as PHP reads them, while
    `print_r`, `->echo()` and the text "Print / save" in HTML are not statements. The gate fails if the tokenizer
    cannot run.
  - core boolean checks are listed one by one (`is_user_logged_in`, `is_numeric`, ...); a wildcard `is_*` would
    accept a plugin's own `is_x()` that returns markup (a Codex pass-12 bypass);
  - ordinary safe forms are accepted: literals and constants, numeric-returning calls (`count`, `strlen`, `round`,
    `get_the_ID`, ...), `htmlspecialchars`/`htmlentities`, `trim`/`strtoupper`/`nl2br` of safe output, numeric and
    boolean casts, `(string)` of safe output, arithmetic, comparisons and unary operators, `max`/`min` of safe
    operands, `date`/`wp_date` with a literal format, PHP 8 named arguments, `sprintf` with a literal format and
    safe arguments (numeric conversions such as `%d` take any argument), `implode` with a literal glue over
    `array_map('esc_html', ...)`. `number_format()` is safe only when its separator arguments are literals (they
    are printed: a Codex pass-11 bypass). Left flagged on purpose (the gate fails safe; annotate or rewrite if real
    code ever needs them): `match`, indexing a call result, `b'...'` literals, and `??` conditions inside an
    unparenthesised ternary.
  - what a string interpolates is decided by the tokenizer, not guessed: any double-quoted, backtick or heredoc string
    holding a variable of any spelling (non-ASCII names, `${x}`, `{$a[1]}`) is passed to the gate as interpolating;
  - a call counts as an output escaper only from an explicit list (`esc_html`, `esc_attr`, `esc_url`, `esc_js`, ...);
    `esc_sql`, `esc_like`, `esc_url_raw`, `wp_json_encode` and `do_shortcode` are not, so the two plain-text email lines
    that print `esc_url_raw()` carry a justified `phpcs:ignore` (text/plain body, no HTML context).

  Its 149 fixtures run on every packaging run (`--self-test` runs them alone). They must flag `echo "$x"`,
  `echo "a" . $x` and `echo esc_html($a), "$x"`, and must not flag `echo 'literal'` or `echo esc_html($x)`.
- Closure passes: pass 1 and pass 2 each returned OPEN on a narrower case (no installer provenance and the `"\$x"`
  escape; then the time-window provenance and comma-separated echo arguments). Each was fixed in the code above.

## Superseded: controller ruling, 1 December 2026 — split verdicts from round 11

Ruling by the Master Controller session (founder-delegated, CLAUDE.md rule 10), after the plugin had no P1/P2 for
three straight rounds (8, 9, 10) and every finding since round 8 was on the test probe:

- From round 11, Codex gives two verdicts: `plugin_verdict` (shipped plugin code) and `probe_verdict` (test tooling).
- A probe finding counts as P1/P2 only when Codex cites the concrete WordPress / WooCommerce / plugin / theme code
  path that emits the missed serialisation on this store; otherwise it is P3 and goes to the follow-up list below.
- Merge `review/round8` to `main` when `plugin_verdict` is ACCEPT with no P1/P2 AND the full canary probe passes on
  the same commit. A probe P1/P2 with a cited real output path still blocks.
- No deploy: the D-E3 theme deploy stays held.

## Probe follow-up list (P3)

- Y1 (round 11, P3): exponent notation glued to a currency code. Closed in round 12 as Z35.
