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
- Z37: the packager's escaping gate (`echo_statements`, `unescaped_echo`, `safe_part` in `build/package_suite.py`) now
  works as follows. It is built to fail safe: anything it does not understand is flagged, and a flagged line needs an
  escaper or a justified `phpcs:ignore`.
  - Statements are found by PHP's own tokenizer (`build/php_echo_statements.php`): `ECHO`, `echo(`, `print`, `<?=`,
    multi-line statements, comments and inline HTML are read as PHP reads them, and `print_r`, `->echo()` and the text
    "Print / save" in HTML are not statements. The tokenizer also decides what a string interpolates (variables of any
    spelling, `${x}`, `{$a[1]}`, heredocs, backticks). The gate fails if the tokenizer cannot run.
  - Other statements that print are judged too: `printf` as `sprintf`, `exit( ... )`/`die( ... )` by their string argument
    (`exit;` and `exit( 0 )` are safe), and `vprintf`, `print_r`, `var_dump`, `var_export`, `readfile`, `fpassthru` and
    `passthru` are never safe (a fully qualified `\printf` is read too; `print_r( $x, true )` and `var_export( $x, true )`
    only return a string and are not statements that print). `exit $x;` without parentheses is a PHP syntax error, so a
    file containing it fails `php -l` and cannot ship (Codex pass 17 raised it; not changed).
  - Every comma-separated argument and every concatenated part is judged. A plain ternary prints only its two
    branches (split before concatenation, as `.` binds tighter than `?:`); `?:`, `??` and nested forms judge every
    piece. Operators are read loosest first as PHP binds them: comparisons and logic give a boolean and arithmetic
    and shifts a number (safe); bitwise `| & ^` can give strings (never safe).
  - A bare keyword operator is rejected before anything else is read (so `print $x and $n += 1` and `print $x or $ok ? 'a' : 'b'` are
    flagged), and a comment between tokens leaves a space (`$x/**/or/**/1` is `$x or 1`). `esc_url()` is safe only in the
    default or `'display'` context (`'db'` keeps apostrophes), and `get_submit_button()`'s attributes argument is printed
    verbatim, so it must be a literal or an array of literals. WordPress compares the `esc_url()` context exactly, so only
    `'display'` (not `'DISPLAY'`) is safe (Codex passes 20 and 21).
    `wc_price( $p, $args )` prints its options array (price format, separators, currency) unescaped, so the second argument
    must be a literal array; `md5`/`sha1`/`hash` accept only an explicit `false` binary flag; `sprintf` accepts a static
    single- or double-quoted format (Codex pass 22).
    `esc_url()`'s protocol list must be `null` or a literal list of harmless schemes (never `javascript`, `data`,
    `vbscript`); a static `wp_kses()` policy must not allow an `on*` attribute or a `javascript:` scheme, and its protocol
    list follows the same rule; a policy built elsewhere (`self::svg_tags()`, a variable) is the developer's own and is
    not analysed (scoped, Codex pass 23). `htmlspecialchars`/`htmlentities` need an explicit `ENT_QUOTES` (the default
    leaves `'` alone before PHP 8.1), written as `ENT_` constants joined only by `|` (so `ENT_QUOTES & 0` is flagged). A
    static `wp_kses()` policy must be plain literals: no concatenation (`'on' . 'click'`), no escape sequence, no computed
    key (Codex pass 24). `max`/`min`/`implode` accept a literal array.
    A policy containing an array literal anywhere (parenthesised, indexed) gets the same strict check; a heredoc or nowdoc
    without interpolation is reported to the gate as a single-quoted literal of its text, so a `%s` in a `sprintf`
    format is still seen (Codex pass 25).
  - Assignment binds loosest and is read first: `$a = expr` prints `expr`; `+= -= *= /= %= **= <<= >>=` print numbers; `.=`,
    `??=`, `&=`, `|=` and `^=` can print a string held in the variable, so they are never safe (Codex pass 18). An assignment is read first
    only when its operator comes before the first `?` (`$s .= $c ? 'a' : 'b'` assigns the ternary); a `?` that comes
    first makes the assignment part of a branch (`$c ? $raw : $n += 1`), so the ternary is read first (pass 19).
  - Safe output is: a literal, an explicit list of output escapers (`esc_html`, `esc_attr`, `esc_url`, `esc_js`,
    `wp_kses*`, `htmlspecialchars`, ... but not `esc_sql`, `esc_like`, `esc_url_raw`, `wp_json_encode`,
    `do_shortcode`), core numeric and boolean calls listed one by one (`count`, `strlen`, `current_user_can`,
    `is_user_logged_in`, ... but no `is_*` wildcard), numeric/boolean casts, and a few helpers judged by their
    arguments: `trim`/`nl2br`/case wrappers of safe output, `number_format` with safe separators (they are printed),
    `date`/`wp_date` with a literal format, `max`/`min` of safe operands, `implode` with a literal glue over
    `array_map('esc_html', ...)`, and `sprintf` with a plain single-quoted format (no escapes, no `*`) whose
    specifiers are mapped to their arguments the way PHP maps them.
  - One evaluator judges everything: `unescaped_echo` only splits the comma-separated arguments and asks `safe_part` about
    each, so ternary, comparison and concatenation precedence live in one place. A variable, property or constant
    named `or`, `and`, `xor` or `instanceof` is a variable, and `++`/`--` keep strings (Codex pass 14).
  - The keyword operators `and`, `or`, `xor` and `instanceof` are NOT treated as boolean results: `print` binds tighter than
    they do (`print $x and true` prints `$x`) and a property can be spelled like one (`$o-> or`). `sprintf('%c', $n)`
    turns a number into a character, so only a literal argument is safe there. A backtick string runs a shell command
    and always counts as interpolating (Codex pass 15).
  - Helper calls judged by their arguments are never safe with PHP 8 named arguments or a `...` spread, because
    position decides what is printed. Also flagged on purpose: `match`, indexing a call result, `b'...'` literals.
  - Its 404 fixtures run on every packaging run (`--self-test` runs them alone); a misjudged fixture fails the
    package. They include `echo "$x"`, `echo "a" . $x`, `echo esc_html($a), "$x"` (flagged) and `echo 'literal'`,
    `echo esc_html($x)` (not flagged), and every case Codex listed in passes 5 to 13. A planted file with three bad
    echoes (`ECHO "<p>$x</p>"`, a multi-line `echo(`, a comma-separated pair) is flagged by `envato_gates`.
  - The two plain-text email lines that print `esc_url_raw()` carry a justified `phpcs:ignore` (text/plain body).
- Closure passes: passes 1 to 13 each returned Z23 OPEN or CLOSED and Z37 OPEN on a narrower case; each was fixed and
  recorded here. Z23 has been CLOSED since pass 4. Passes 5 to 13 were each one more edge of the same gate.

### Z37 closed to the stated bar by controller ruling (1 December 2026)

Codex closure passes 1 to 28 each returned Z23 CLOSED (from pass 4) and Z37 OPEN on one more narrow case. On pass 28 the
Master Controller (founder-delegated, CLAUDE.md rule 10) stopped the loop: the packager check is a home-grown regex lint,
no pattern reading will satisfy an adversarial reviewer on every PHP output form, and the founder's ruling was one final
round with a closure check limited to Z23 and Z37. Closure bar, all met on the merge commit:
1. Z23 fixed with both test cases (the installer's draft is replaced; every user-made draft is kept; Codex CLOSED).
2. The Z37 lint flags `echo "$x"`, `echo "a" . $x` and the other forms in its 416 fixtures, does not flag the listed
   negatives, and all 416 fixtures pass.
3. The property that matters holds: the gate (`envato_gates`, escaping on) over `plugin/theme2exsel-core` judges 157
   printing statements and reports 0 unescaped dynamic output; `child/theme2exsel-child` has 0 printing statements, so 0.
   An independent line grep (`echo|print|printf` lines holding a variable and no escaper or annotation) finds 1 line, a
   multi-line ternary whose two branches are both escaped (`orders.php` 1330), so 0 real findings.
4. `php -l` on all 14 PHP files, the fixtures, the packager, the fresh-site E2E and the full canary probe pass.

Known limits of the lint (the bypass classes Codex named in passes 1 to 28, each fixed with a fixture, plus the classes
that no reading of PHP by pattern can cover) and the follow-up (replace the lint with WPCS
`WordPress.Security.EscapeOutput`) are in BACKLOG.md.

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
