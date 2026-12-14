# DEPLOY — fairfields.shop OWN Amazon-anatomy templates (STRATEGY PIVOT)

Task card: `amz-own-001`
Artifacts: `roadmap/phase2/amazon_own/`
Theme: **electro-child** (LIVE, active)
Geometry source of truth: `reports/roadmap/phase2/amazon_measured_spec.json`

> **Why this build exists.** Three days of hook/CSS restyling on top of
> Electro's own markup (`roadmap/phase2/amazon_exact/`) failed founder review:
> dark tab band on the PDP, buy-box fragments split across containers,
> hover-clone duplicate rows on category pages, pink prices, an empty sidebar
> gutter. Every one of those defects is Electro's own DOM/CSS reasserting
> itself underneath the restyle. This build stops restyling Electro's markup
> and instead ships **self-contained theme-root templates we own** — the same
> pattern already proven live at
> `roadmap/phase2/homepage_build/amazon-home.php` (the front page, works
> perfectly, zero Electro-fight defects). We own 100% of the DOM between the
> chrome header and chrome footer; there is nothing left for Electro's own
> template parts to reassert.

---

## 0. What ships

| Artifact | Deploy target (under `wp-content/themes/electro-child/`) | Purpose |
|---|---|---|
| `single-product.php` | `single-product.php` | Self-contained Amazon PDP: 652/minmax(0,1fr)/244 grid inside a 1485px container, bordered sticky buy-box, 40×40 vertical thumb-strip gallery, full below-the-fold section stack. |
| `ff-amz-own-shop-shell.php` | `ff-amz-own-shop-shell.php` | Shared, self-contained Amazon search-results implementation (286px sidebar + list rows) used by BOTH files below — one implementation, zero duplication. Not itself a template WordPress selects. |
| `taxonomy-product_cat.php` | `taxonomy-product_cat.php` | Thin wrapper (4 lines) — `require`s the shell above. Covers every `product_cat` term archive. |
| `archive-product.php` | `archive-product.php` | Thin wrapper (4 lines) — `require`s the same shell. Covers the WooCommerce Shop page. |
| `search.php` | `search.php` | Thin wrapper — `require`s the same shop shell. Covers product search results (`?s=...&post_type=product`); the shell's `is_search()` branch derives loop props from the main `$wp_query` (WC_Query sets none on search). Closes the former §9 limitation. |
| `ff-amz-woo-page-shell.php` | `ff-amz-woo-page-shell.php` | Shared, self-contained Amazon-anatomy shell for the transactional pages (cart/checkout/my-account). Renders native Woo shortcodes via `the_content()` — forms/nonces/AJAX untouched, wrap-and-style only. Not itself a template WordPress selects. |
| `page-cart.php` | `page-cart.php` | Thin wrapper — binds ONLY the page with slug `cart`; sets `$ffw_body_mod` then `require`s the woo page shell. Rollback = delete the file. |
| `page-checkout.php` | `page-checkout.php` | Thin wrapper — slug `checkout`, same pattern. |
| `page-my-account.php` | `page-my-account.php` | Thin wrapper — slug `my-account`, same pattern. |
| `verify_amazon_own_build.py` | *(not deployed — local Lane-0 pre-flight check only)* | Structural self-check over ALL 9 PHP files above: shell ingredients present, no banned recursion-prone calls, DRY wrapper pattern, `is_search()` branch present, DMCC compliance backstops. |
| `deploy_amazon_own.py` | *(not deployed — Lane-0 deploy runner)* | Scripted DEPLOY.md sequence: backup → SFTP upload of the 9 files + `amazon-home.php` → on-box `php -l` (auto-rollback on failure) → LiteSpeed/cache purge → live accept probes (`--probe-only` to probe without deploying). |
| `restore_amazon_stack.py` | *(not deployed — Lane-0 disaster recovery)* | Full-stack restore after theme loss (2026-07-16 incident): re-uploads the 7 `ff-*` hook layers, re-wires `functions.php`, re-activates electro-child, purges. |

> The 3-EAN payload evidence + payload contract live in `prototype/`
> (`PAYLOAD_CONTRACT.md`, `build_prototype.py`, `verify_payload_contract.py`,
> `shots/v7/`). Behavioural DMCC tests: `tests/test_pdp_prototype_dmcc.py` +
> `tests/test_pdp_packages.py` — re-run BOTH after any `_DMCC_RE`/scrubber edit.

No `header.php`/`footer.php`/`header-shop.php`/`footer-shop.php` anywhere in
this build, and no calls to `get_header()`/`get_footer()`/`get_sidebar()`
anywhere — `verify_amazon_own_build.py` hard-fails if any of those patterns
appear.

**Does NOT touch** any already-deployed `ff-*.php` file. The site-wide Amazon
chrome (dark belt + nav, dark footer) is **already live** at
`roadmap/phase2/amazon_exact/ff-amz-chrome.php`, injected on the core
`wp_body_open()` / `wp_footer()` actions — every template in this build calls
both of those exactly once, which is what makes the chrome appear
automatically, with zero changes to that file. The two prior CSS-restyling
layers (`ff-amz-pdp-exact.php`, `ff-amz-category.php`) and the underlying
hook-based render layers (`ff-pdp-functions.php`, `ff-amazon-pdp-functions.php`)
also stay untouched and stay deployed — see §8 for exactly why that is safe.

---

## 1. Pre-flight (local — run before every deploy)

```bash
python roadmap/phase2/amazon_own/verify_amazon_own_build.py
# expect: "amazon_own build OK=True | ... | all structural + no-recursion + DRY + compliance checks passed"
```

If this prints `OK=False`, **stop** — do not deploy. Every failure line names
the exact defect.

```bash
grep -RniE "get_header\(|get_footer\(|get_sidebar\(|locate_template\(\s*['\"](header|footer|sidebar)" roadmap/phase2/amazon_own/
# expect: no output
```

```bash
php -l roadmap/phase2/amazon_own/single-product.php
php -l roadmap/phase2/amazon_own/ff-amz-own-shop-shell.php
php -l roadmap/phase2/amazon_own/taxonomy-product_cat.php
php -l roadmap/phase2/amazon_own/archive-product.php
# each must print: No syntax errors detected in ... (run wherever a PHP CLI is available;
# if none locally, run this same command on-box in §4 BEFORE going further)
```

---

## 2. STAGING FIRST — mandatory order

This project's standing rule (paid for twice — see
`reports/incidents/2026-07-13-electro-archive-500.md`): **never deploy a new
template file straight to live.** Deploy to the staging clone theme
(`staging-fx7`) first, run the full accept-test in §7 there, and only then
repeat §3–§7 against the live docroot.

```bash
STG_DOCROOT="~/domains/fairfields.shop/public_html/staging-fx7"
LIVE_DOCROOT="~/domains/fairfields.shop/public_html"
THEME_REL="wp-content/themes/electro-child"
```

Run every step below twice: once with `DOCROOT="$STG_DOCROOT"`, confirm §7
passes on staging, THEN repeat with `DOCROOT="$LIVE_DOCROOT"`.

---

## 3. Back up (whichever docroot is being deployed to)

```bash
HOST="$WP_SSH_USER@$WP_SSH_HOST"
THEME="$DOCROOT/$THEME_REL"

ssh "$HOST" "TS=\$(date +%Y%m%dT%H%M%S); \
  for f in single-product.php ff-amz-own-shop-shell.php taxonomy-product_cat.php archive-product.php; do \
    [ -f $THEME/\$f ] && cp -a $THEME/\$f $THEME/\$f.bak.\$TS || true; done; \
  echo backed-up \$TS"
```

(A pre-existing `single-product.php`/`taxonomy-product_cat.php`/
`archive-product.php` is very unlikely on this theme — Electro renders those
routes via WooCommerce's own `templates/single-product.php` /
`templates/taxonomy-product_cat.php` today, which is exactly the gap this
build fills. The backup step is a no-op if none exist yet.)

---

## 4. Upload the files (SFTP) + `php -l` on-box

```bash
sftp "$HOST" <<SFTP
put roadmap/phase2/amazon_own/single-product.php          $THEME/single-product.php
put roadmap/phase2/amazon_own/ff-amz-own-shop-shell.php   $THEME/ff-amz-own-shop-shell.php
put roadmap/phase2/amazon_own/taxonomy-product_cat.php    $THEME/taxonomy-product_cat.php
put roadmap/phase2/amazon_own/archive-product.php         $THEME/archive-product.php
SFTP

ssh "$HOST" "cd $THEME && for f in single-product.php ff-amz-own-shop-shell.php taxonomy-product_cat.php archive-product.php; do \
  php -l \$f || exit 1; done"
# each must print: No syntax errors detected in ...
```

If any `php -l` fails, **stop** — return the exact output for a targeted fix
(do not retry blindly, do not touch the other files).

**No `functions.php` edit is required for this build.** Unlike the `ff-*.php`
hook-library files (which need one guarded `require` line each), these are
plain WordPress/WooCommerce *template* files — WordPress's own template
hierarchy / `WC_Template_Loader::template_loader()` auto-discovers them by
filename via `locate_template()` the moment they exist in the theme root. No
include, no registration, nothing else to wire.

---

## 5. Purge caches

```bash
ssh "$HOST" "cd $DOCROOT && wp cache flush; \
  wp litespeed-purge all 2>/dev/null || true; \
  wp w3-total-cache flush all 2>/dev/null || true; \
  wp super-cache flush 2>/dev/null || true"
```

All load-bearing CSS in this build is inline (`<style>` inside each
template's own `<head>`, not an enqueued file), so a stale page-cache purge
only delays the visual refresh — it can never serve a broken page.

---

## 6. Rollback (per-file, smallest blast radius first)

```bash
# Templates are picked up purely by filename presence -- deleting them
# instantly reverts rendering to whatever WordPress/WooCommerce used before
# (WooCommerce's own bundled single-product.php / taxonomy-product_cat.php
# templates, restyled by the still-deployed ff-amz-pdp-exact.php /
# ff-amz-category.php CSS layers -- i.e. exactly the PRIOR live state).
ssh "$HOST" "cd $THEME && rm -f single-product.php ff-amz-own-shop-shell.php taxonomy-product_cat.php archive-product.php"

# OR restore the §3 backups instead of deleting:
ssh "$HOST" "cd $THEME && for f in single-product.php ff-amz-own-shop-shell.php taxonomy-product_cat.php archive-product.php; do \
  [ -f $THEME/\$f.bak.<TS> ] && cp -a $THEME/\$f.bak.<TS> $THEME/\$f; done"
```

No `functions.php` change was made, so there is nothing to revert there.
Every already-deployed `ff-*.php` file (chrome, PDP hooks, category hooks) is
untouched by this build and untouched by this rollback.

---

## 7. Accept-test — this is the gate

**Live-DOM probes** (cache-busted `curl`):

```bash
PDP_URL="https://$HOST_DOMAIN/product/<a-live-product-slug>/?x=$(date +%s)"
CAT_URL="https://$HOST_DOMAIN/product-category/<a-live-category-slug>/?x=$(date +%s)"
SHOP_URL="https://$HOST_DOMAIN/shop/?x=$(date +%s)"

echo "== PDP =="
H=$(curl -fsS "$PDP_URL")
echo -n "grid 652/minmax/244:        "; echo "$H" | grep -o '652px minmax(0,1fr) 244px' | head -1
echo -n "buybox border+radius:       "; echo "$H" | grep -o 'border:1px solid var(--ffo-line);border-radius:8px' | head -1
echo -n "ONE buybox (not fragmented):"; echo "$H" | grep -o 'class="ffo-buybox"' | wc -l   # expect exactly 1
echo -n "chrome belt #131921:        "; echo "$H" | grep -o 'background:#131921' | head -1
echo -n "no Electro tabs:            "; echo "$H" | grep -ciE 'woocommerce-tabs|wc-tab'     # expect 0
echo -n "no dark band (Electro hdr): "; echo "$H" | grep -ciE 'header-v[0-9]|electro-header' # expect 0
echo -n "no PHP fatal:               "; echo "$H" | grep -ciE 'fatal error|there has been a critical error'  # expect 0

echo "== category =="
H=$(curl -fsS "$CAT_URL")
echo -n "sidebar 286px:              "; echo "$H" | grep -o '286px' | head -1
echo -n "row grid 175/1fr/240:       "; echo "$H" | grep -o '175px minmax(0,1fr) 240px' | head -1
echo -n "no hover-clone li.product:  "; echo "$H" | grep -ciE 'class="product' # expect 0 (we never emit li.product)
echo -n "no PHP fatal:               "; echo "$H" | grep -ciE 'fatal error|there has been a critical error'

echo "== shop =="
H=$(curl -fsS "$SHOP_URL")
echo -n "same row grid on /shop:     "; echo "$H" | grep -o '175px minmax(0,1fr) 240px' | head -1
echo -n "no PHP fatal:               "; echo "$H" | grep -ciE 'fatal error|there has been a critical error'
```

**Manual browser spot-check (1 category + 1 PDP + /shop + cart/checkout):**

- [ ] **PDP**: ONE bordered buy-box card containing price + stock + Add to
      Cart together (never split across containers); no dark tab band
      anywhere; gallery shows a 40×40 vertical thumb strip on the left; title
      → optional brand line → About-this-item bullets render above the fold;
      below the fold in order: Product information table → Product
      description → Technical specification → Products related to this item
      (each only if data exists — never an empty void).
  - [ ] Add an item to the basket from the PDP: the confirmation notice
        (`woocommerce_output_all_notices()`) appears at the top of the
        content area, the chrome basket count updates on next load.
- [ ] **Category**: full-width LIST rows (175px image left), no hover-clone
      duplicate rows, no card grid; sidebar (286px) shows a real department
      tree (current category bolded, its children expanded) — never an empty
      gutter; prices render in the normal ink colour (`#0F1111`), never pink;
      Add-to-cart buttons on each row actually add to cart (AJAX).
- [ ] **/shop**: same row layout as category (confirms the shared shell is
      genuinely shared, not drifted).
- [ ] **No star ratings anywhere. No was-price / "-N%" badge anywhere.**
- [ ] **Chrome**: our dark belt + nav render at the very top of every page in
      this build (same as every other page on the site) — confirms
      `wp_body_open()`/`wp_footer()` are firing correctly from inside the new
      self-contained shell.
- [ ] **Cart / checkout / account** (untouched by this build, but verify they
      still render/function normally after the new templates land).

If any check fails, fix **only that failing check** and re-run §7 (max 3
iterations per the project's retry discipline) — never regenerate sections
that already passed.

---

## 8. Why the old restyling layers are safe to leave deployed (not removed)

Per the task card's constraints, this build does not modify or remove
`roadmap/phase2/amazon_exact/ff-amz-pdp-exact.php`,
`roadmap/phase2/amazon_exact/ff-amz-category.php`, or the underlying
`ff-pdp-functions.php` / `ff-amazon-pdp-functions.php` hook layers. Each of
those registers callbacks on the `woocommerce_single_product_summary` /
`woocommerce_after_single_product_summary` actions and/or CSS targeting
Electro's own DOM class names (`.single-product-wrapper`,
`.summary.entry-summary`, `ul.products li.product`, …). Nothing in this
build's templates ever calls `do_action( 'woocommerce_single_product_summary' )`
or renders `<ul class="products"><li class="product">` markup — those
callbacks and selectors simply never fire / never match on the new templates.
This is the same "a hook that never fires, a selector that never matches, is
a silent no-op, never a fatal" discipline already used everywhere else in
this project. Reused *data* functions from those files
(`ff_pdp_bullets()`, `ff_pdp_specs()`, `ff_pdp_moq_buybox()`,
`ff_loop_unit_line()`, `ff_gallery_urls()`, `ff_product_by_ean()`,
`ff_product_card()`, `ff_arr()`, `ff_meta()`) are called *directly*, as plain
function calls — not via the dormant action hooks — so they run exactly once,
with exactly the placement this build's markup gives them.

Once this build passes accept-test on live, a **separate, explicit follow-up
task** can safely delete `ff-amz-pdp-exact.php` and `ff-amz-category.php`
(and remove their two `functions.php` include lines) — they render zero
output once this build's templates are in place. Left in place, they cost
nothing but a few unused, non-matching CSS rules in `<head>`.

---

## 9. RESOLVED (v7) — product search results now covered

The former limitation (WordPress routes `/?s=<query>&post_type=product`
through the standard `search.php` hierarchy, which this build did not
override) is **closed**: `search.php` (task card `amz-own-004`) now ships in
§0 and `require`s the identical shared shop shell, and the shell carries an
`is_search()` branch that derives result-count/pagination loop props from the
main `$wp_query` (WC_Query never sets them for search). The category/shop
code path is byte-identical to the previously certified behaviour.
Rollback = delete `search.php` (search reverts instantly to Electro).

## 10. Scripted deploy / rollback / purge sequence (v7 canonical)

The §1–§7 manual sequence is fully scripted; this is the canonical order:

```bash
# 1. pre-flight (local, must print OK=True)
python roadmap/phase2/amazon_own/verify_amazon_own_build.py
# 1b. payload + DMCC gates (local, must be green)
python roadmap/phase2/amazon_own/prototype/verify_payload_contract.py
python -m pytest tests/test_pdp_packages.py tests/test_pdp_prototype_dmcc.py -q

# 2. deploy (FOUNDER-GATED — never run without explicit founder authorization)
#    backup -> upload 10 files -> on-box php -l (auto-rollback on lint fail)
#    -> `wp litespeed-purge all` + `wp cache flush` -> live accept probes
python roadmap/phase2/amazon_own/deploy_amazon_own.py
# expect final line: ACCEPT=PASS  (rollback stamp printed for step 4)

# 3. probe-only re-check any time (read-only, no mutation)
python roadmap/phase2/amazon_own/deploy_amazon_own.py --probe-only

# 4. rollback options, smallest blast radius first:
#    a. per-file: restore $f.bak.<TS> (stamp from step 2) or delete the file
#       (template selection reverts instantly by filename absence)
#    b. full-stack disaster recovery (theme lost/corrupted):
python roadmap/phase2/amazon_own/restore_amazon_stack.py

# 5. after ANY deploy or bulk meta write: purge LiteSpeed again
#    (ff-specs-theme-shape-contract lesson: stale cache masks meta changes)
ssh "$HOST" "cd $DOCROOT && wp litespeed-purge all && wp cache flush"
```

---

## Notes / guardrails / known risks

- **Display layer only** — no price/stock/status writes anywhere in this
  build; every price is `$product->get_price_html()` (native WooCommerce),
  every stock line is native (`wc_get_stock_html()`, called internally by
  `woocommerce_template_single_add_to_cart()` for simple products — this
  build deliberately does **not** call `wc_get_stock_html()` a second time,
  which would double-render the stock line on every simple product).
- **VAT display convention untouched** — `get_price_html()` already appends
  the store's configured VAT suffix (WooCommerce Tax settings → price display
  suffix); this build never re-adds or duplicates that text.
- **No template-part recursion** — `verify_amazon_own_build.py` hard-fails
  the build if `get_header()`/`get_footer()`/`get_sidebar()` or a
  `locate_template('header'/'footer'/'sidebar'...)` call appears anywhere.
- **No `functions.php` edit** — §4 confirms these are auto-discovered
  template files, nothing to register.
- **Own code/assets only** — no Amazon markup, CSS, sprites, logos, fonts or
  text anywhere; every pixel/colour value traces to
  `reports/roadmap/phase2/amazon_measured_spec.json` or the task card's own
  numbers (which reconcile with that spec: 652 + 42 + 505 + 42 + 244 = 1485).
- **Variable products**: `woocommerce_template_single_add_to_cart()` and
  `woocommerce_template_loop_add_to_cart()` are WooCommerce's own type-aware
  template functions — they automatically render the variation-selection form
  on the PDP and a "Select options" link (to the PDP) in category rows for
  variable products, with zero extra code in this build.
- **Compliance unchanged**: no stars (the sitewide
  `woocommerce_product_get_rating_html` ⇒ `''` filter from
  `ff-pdp-functions.php` still applies; CSS in both shell files hides
  `.star-rating` as a second backstop), no fabricated was-prices (`del`/
  `.onsale` CSS-hidden defensively in both shell files), no fabricated
  bullets/description/spec/brand data (every enrichment section is fail-open
  on missing `ff_*` meta).
- Re-run `python roadmap/phase2/amazon_pdp/enrich_all_products.py` on any
  content refresh — the below-the-fold sections automatically render richer
  as more `ff_specs`/`ff_related`/`ff_bullets` meta lands; no code change
  required for that.
