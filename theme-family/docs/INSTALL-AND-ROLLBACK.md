# Install and rollback (per site kit)

Each site kit is `dist/kits/<ID>/` (`KIT.json` + `wp-config-example.php`) plus three packages from `dist/`, verified by `dist/SHA256SUMS`. Nothing here has been installed on a live site; no step below was run against production by this task.

| Site | Child package |
|---|---|
| P1 Envision Connect | none: P1 keeps the parent theme (`theme2exsel`) active, because its live mu-plugins require that stylesheet |
| P10 exsel.shop | `theme2exsel-exsel-shop-1.0.0.zip` |
| P4 YouSell.online | none: keep the existing `theme2exsel-services` child active. Optionally place `[t2xb_order_upload]` and `[t2xb_reports]` on pages |
| P5 exsel.ai | `theme2exsel-exsel-ai-1.0.0.zip` |
| P6 Roshni | `theme2exsel-roshni-pins-1.0.0.zip` |
| P7 Digital Mindset | `theme2exsel-digitalmindset-1.0.0.zip` |
| P8 exsel.io | `theme2exsel-exsel-io-1.0.0.zip` |
| P9 exsel.trade | `theme2exsel-exsel-trade-1.0.0.zip` |

Shared by every site: `theme2exsel-parent-1.2.5-dev-family1.zip` (folder `theme2exsel`) and `theme2exsel-platform-bridge-1.0.0.zip`.

## Before you start (every site)

1. Use staging first. Install on a staging copy of the site. Gate B (independent Opus review plus Codex final QA) is required before any customer-facing change goes live.
2. Back up the database, `wp-content/themes/` and `wp-content/plugins/`, and record the active theme (`wp theme list --status=active`).
3. Check hashes: run `sha256sum -c SHA256SUMS` inside `dist/`.

## Install

1. Parent: Appearance > Themes > Add New > Upload `theme2exsel-parent-1.2.5-dev-family1.zip`. **P1 only:** the live site already runs the 1.2.5-dev parent in folder `theme2exsel`. This package is that exact source plus delta D1 (`base/PARENT-DELTA.json`). Replacing the folder changes nothing on P1 pages until a family child is activated (tests show byte-identical renders). Do not swap in the held 2.0.0 theme.
2. Child (not P1 or P4): upload the site's child package. Do not activate it yet.
3. Plugin: upload and activate `theme2exsel-platform-bridge-1.0.0.zip`.
4. Configuration: copy the lines from `kits/<ID>/wp-config-example.php` into `wp-config.php`. `T2XB_SITE_ID` must match the child; if it does not, the bridge disables every module, form and download. Keep `T2XB_MODE` set to `production` on any live site. `preview` only works in a non-production environment and labels all data as examples. Leave every `T2XB_ENDPOINT_*` unset until the backend owner publishes and verifies the contract.
5. Activate the child theme (P1: keep `theme2exsel` active; P4: keep `theme2exsel-services` active). Family children read the parent's saved Customizer values, so the logo, menus and settings carry over.
6. Pages: `wp t2xb install-pages` creates the profile's pages as **drafts** and keeps existing slugs. Review them, then publish.
7. P1 only: no pages are created; the existing /trade-enquiry/ workflow stays in charge.
8. Check Tools > theme2exsel Bridge: site, mode, "Theme match: yes", and the gate table.

## What stays closed after install

Each site's closed gates are listed in its `KIT.json` (`closed_gates`). To open a gate, edit the site profile with a recorded approval (`ref`, `approved_by`, `date`), regenerate the packages and pass Gate B. Some gates are hard-closed and cannot be opened by configuration: P5 merchant mutation, OAuth and own-store writes; P7 Prime links; P4 Class C and naming other businesses; P9 payments.

## Rollback

1. Activate the previous theme (recorded in step 2 of "Before you start").
2. Deactivate the Platform Bridge plugin. Its private records (`t2xb_request` and `t2xb_file` posts) and `wp-content/uploads/t2xb-private/` stay in place for audit; delete them only after a retention decision.
3. Remove the `T2XB_*` lines from `wp-config.php`.
4. P1: if the parent folder was replaced, restore the backed-up `theme2exsel` folder. Leaving it is also safe: without an active family child the delta is inert.
5. Restore the database backup only if published pages must be removed; otherwise unpublish the profile pages.
