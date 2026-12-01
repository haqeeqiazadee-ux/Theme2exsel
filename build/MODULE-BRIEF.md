# Module port brief (shared by every module author)

Goal: theme2exsel is being turned into a sellable ThemeForest (Envato) WooCommerce theme. The live store
envision-connect.com runs the theme plus a set of must-use plugins. You port the generic behaviour of those
mu-plugins into modules of the companion plugin `theme2exsel-core`, with everything unique to Envision removed.

## Read first
- Contract + module table: `C:\Users\PC\Projects\theme2exsel-suite\BUILD-SPEC.md` §4 and §4.1 (binding).
- Bootstrap (the only shared API; do not edit it): `C:\Users\PC\Projects\theme2exsel-suite\plugin\theme2exsel-core\theme2exsel-core.php`.
  Its module table already defines each module id and its setting keys. Use exactly those ids and keys via
  `theme2exsel_core_get( '<id>', '<key>' )`. If you truly need another setting, list it in your report
  (id, key, type, default, label) — the controller adds it to the table; do not edit the bootstrap.
- Live sources (read-only copies): `S:\q\t2x-envato-work\live\mu-plugins\` (ignore `*.bak-*` and `*.disabled`),
  snippets in `S:\q\t2x-envato-work\liveconf\snippets\snippet_NNN.php`.
- The theme the modules sit beside (read-only): `S:\q\t2x-envato\roadmap\phase2\amazon_own\theme2exsel\`
  (functions.php, inc/*.php). Hook into the theme's filters/functions where the live mu-plugin did; guard every
  theme call with `function_exists()`.

## Never
- Never open `S:\q\t2x-envato-work\liveconf\t2x_options.json` or `theme_mods.json` (they hold live secrets) and
  never copy any key, secret, token, pixel ID, account number, URL of a private service (Railway, sheets,
  Apps Script), email address, phone number, company number or VAT number from any source into new code.
- No "Envision", "envision-connect", "Fairfields", "exsel", "Exsel" strings, class names, cookie names, meta keys,
  option names or wording in the new code. New prefix: functions `theme2exsel_core_`, options/meta/cookies/handles
  `t2xc_` (meta keys `_t2xc_...`), CSS classes `t2xc-`, JS globals `t2xc`.
- No remote request unless the module is on and its endpoint/ID is configured. No tracking tag before consent.
- Do not edit any file outside the ones assigned to you. Do not touch git. Do not deploy anything anywhere.

## Code rules (Envato review standard)
- `defined( 'ABSPATH' ) || exit;` at the top. PHP 8.1+, WordPress 6.5+, WooCommerce 9+.
- Every echo escaped (`esc_html`, `esc_attr`, `esc_url`, `wp_kses_post`, `wp_json_encode` for JS data).
- Every state change: nonce + capability (`manage_woocommerce` for shop settings/order actions). Public forms: nonce +
  the shield's honeypot/timing hook if available (`do_action( 't2xc_shield_check_form', ... )` optional).
- REST routes always with a real `permission_callback`.
- All user-facing strings translatable with text domain `theme2exsel-core`.
- Orders: HPOS-safe (`$order->get_meta()`, `$order->update_meta_data()`, `$order->save()`), never `get_post_meta` on orders.
- Graceful no-op when WooCommerce functions are missing (`if ( ! function_exists( 'WC' ) ) return;` at the right places).
- Front-end assets: register per module as `assets/<module-file>.js` / `.css` (e.g. `assets/enquiries.js`), enqueued
  only on pages that need them, with `THEME2EXSEL_CORE_VERSION`. Admin CSS goes in `assets/core.css` only if you own it.
- Identity (store name, legal name, address, email, phone, VAT no., logo) only via `theme2exsel_core_identity()`;
  print nothing for empty fields — no placeholders.
- Keep the logic that made the live behaviour correct (edge cases, guards, comments explaining why) — port, don't
  rewrite from memory. Drop Envision data (lists of names, URLs, patterns, IDs).
- Each module file guards against double loading (several module ids share a file): wrap the per-module parts in
  `if ( theme2exsel_core_enabled( '<id>' ) ) { ... }` blocks.

## Verify before you report
- `"/c/Users/PC/AppData/Local/Microsoft/WinGet/Packages/PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe/php" -l <file>` clean on every PHP file.
- `grep -niE 'envision|fairfield|exsel|railway|script\.google|@gmail|[0-9]{12,}' <your files>` returns nothing.
- Report (short, no code dumps): files written with line counts, what each live source mapped to, what you dropped as
  Envision-only, any extra settings needed, any theme hook you depend on, open risks.
