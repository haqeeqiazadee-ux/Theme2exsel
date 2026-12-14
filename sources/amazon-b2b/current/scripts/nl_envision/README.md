# envision-connect.com Dutch (nl_NL) page loader: tooling, evidence, runbook

Phase 1 of the Dutch rollout for envision-connect.com, published 9 Dec 2026: 13 Dutch pages (12 core pages + a simple landing page) as Polylang translations of the English originals. Catalogue, menus and the French language are untouched. Dutch text is a machine draft accepted for publication by the founder on 9 Dec 2026 without external review; that provenance is kept in post meta `_nl_load_20261209` and in the receipts, never shown to visitors.

## Files
- `load_nl_pages.php`: WP-CLI loader (`wp eval-file`). Modes `plan`, `apply`, `rollback`, `polish`, `polish-rollback`. Pages are inserted as drafts with the provenance marker inside the insert, linked, then published; recovery state (receipt file + DB option `_nl_load_20261209_state`) is written before the first change and after every page; rollback restores the original language flag and any prior SEO translation. `apply` refuses to run when an unrecorded or unpublished marked page exists.
- `run_loader.py`: uploads the drafts and the loader to `~/nlload`, runs it, keeps the loader's exit status, writes `receipts/content-sha256-*.json` of exactly what was uploaded. Usage: `run_loader.py <stg|live> <plan|apply|rollback|polish|polish-rollback> [slug,slug,(landing)]`.
- `verify_nl_env.py`: host-side verifier (10 checks, exit 1 on any failure).
- `envision-nl-seo.php`: mu-plugin that gives the Dutch front page its own title and description (Yoast ignores the page's own SEO fields on a homepage). Rollback: delete the file.
- `check_nl.py`: structural parity check of the Dutch drafts against the English sources (tags, shortcodes with translated form placeholders, number multisets, URLs, emails). It does not judge meaning; that was the Codex content review.
- `envision-content/en`, `envision-content/nl`: English page sources (public site text) and the Dutch drafts.
- `ssh_lib2.py`: strict SSH helper (pinned host key next to the script, pipefail, non-zero exit raises; credentials are read from the founder PC's project `.env.local` and the staging auth file from `C:/Users/PC/Documents/nl-staging-secrets/`; both paths are machine-specific constants at the top of `ssh_lib2.py`, `probe.py` and `verify_nl_env.py`, and nothing is ever printed).
- `receipts/`: live and staging apply, verify and rollback receipts, interruption-drill logs, content hashes.
- `GO-LIVE-ENVISION.md`: plan, limits, rollback steps.

## Rollback
`python run_loader.py live rollback` deletes exactly the pages in the receipt (and any page carrying the marker), switches `nl` back off if it was off, restores the prior SEO translation. Polish edits alone: `run_loader.py live polish-rollback (landing),about-us,returns-policy`. Backup taken before go-live: `~/t2x-backups/nl-20261209T152817Z-envision` on the Hostinger account (DB dump, theme, mu-plugins).

## Not done, on purpose
The envision 2.0.0 theme language packs (`nl_NL`, `nl_BE`) were built but NOT deployed: the live theme already carries older `nl` packs, and replacing them with packs built for a different theme version could drop translations. The founder's controller ruled to keep the current packs.

## QA
Codex final QA, four rounds (REJECT x3 with 7 P1 in total, all fixed and drilled on staging; ACCEPT on round 4), staging copies torn down after go-live.

## 2026-12-09 storefront + page shell (live)
- `mu-plugins/envision-nl-storefront.php` (-> server `mu-plugins/envision-nl-storefront.php`): NL home real products, header strip/footer, legal/quote/tracking shells, Dutch about/contact/FAQ, link rewriting, string maps. Needs `mu-plugins/page-nl.php` -> `mu-plugins/envision-templates/page-nl.php`. Rollback: delete the file (NL falls back to the placeholder).
- `mu-plugins/page-shell-layout.php` -> `envision-page-shell.php` (envision) and `exsel-page-shell.php` (exsel.shop): card/container CSS for plain pages. Rollback: delete the file.
- Codex: storefront R1 REJECT -> R2 ACCEPT; page-shell R1 REJECT (var fallbacks) -> R2 ACCEPT. Proof: S:\q\nl-staging-work\proof\{final,shell_final}.
