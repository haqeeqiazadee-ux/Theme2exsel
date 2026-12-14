> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# NL-LOC-POLYLANG-PRO-20260925: Polylang Pro staging spike report

**Date:** 2026-09-25/26 · **Lane:** 2 (Opus) · **Status:** READY FOR CODEX QA (nothing committed)
**Result: 9 PASS / 1 FAIL** on the ten §3.5 tests at 12,000 products × en/nl/de. Every number below comes from `staging/polylang-spike/results/polylang_pro/*.json` and the evidence file `research/localisation/evidence/polylang-pro-spike-v1.json`. The card `.control-room/cards/NL-LOC-POLYLANG-PRO-20260925.md` did not exist when the run started. The dispatch prompt was used as the card, and the card path was outside the mutation boundary.

## 1. Stack, licence, host

| Item | Value |
|---|---|
| WordPress / PHP / MariaDB | 7.1.2 / 8.3.33 / 11.8.9 (docker `wordpress:latest`, `mariadb:11`, `wordpress:cli`) |
| WooCommerce | 11.1.2 with the nl_NL and de_DE core and plugin packs |
| Polylang Pro / Polylang for WooCommerce | 3.8.9 / 2.2.5, installed with wp-cli from copies of `vendor/polylang/*.zip` (the originals were only read) |
| Languages | en (default, hidden in URL) · nl `/nl/` · de `/de/`. URLs use a directory prefix, hreflang comes from Polylang, x-default points to en, browser redirect is off |
| Licence | **Activated online** through each plugin's own EDD licence class. Both items returned `license: valid`, expiry 2027-09-25, `site_count 0` (localhost does not use the 1-site slot), `activations_left 1`. The key was read at runtime with `keyring` and passed only as the environment of one `docker exec`. It was never printed or written: a post-run scan of 247 output files found 0 occurrences |
| Host | i7-8700 (12 logical CPUs), 32 GB RAM, Windows 11, Docker Desktop WSL2 (12 vCPU, 15.5 GB). The load generator runs on the same machine, so there is no network latency. **This is not the production host** |
| Catalogue | Synthetic: `gen_catalogue.py --products 12000 --with-de`, giving 12,000 products per language (9,000 simple, 3,000 variable) and 9,000 variations per language. It has 40 brands, 60 categories and a global `pa_colour` attribute. The en/nl content is byte-identical to the free-Polylang spike catalogue |

The compose project `plspike-pp` runs on 127.0.0.1:8083. The free-Polylang stack `plspike-pl` was stopped so it would not compete for resources; its volumes were kept.

## 2. Results (12k × 3 languages)

| # | Test | Status | Numbers vs budget |
|---|---|---|---|
| 1 | REST `lang` + `translations` per batch item | **PASS** | 30/30 interleaved en/nl/de items kept their language in one batch. 10/10 same-SKU groups were linked across 3 languages. The **12,000 de translations went through `/wc/v3/products/batch`**: 12,000 created, 12,000 linked, 0 errors. The de variations expose `lang` and `translations` over REST |
| 2 | CSV importer run headlessly via `wp eval-file` | **PASS** | 40-product sample: 120/120 (SKU, Language) rows landed with the right language and name, 40/40 groups complete, 30/30 variations linked. Pass 2 created 0. At scale: 12,000 en (+9,000 variations) and 12,000 nl, 0 errors |
| 3 | SKU shared per group, unique within a locale | **PASS** | SKU shared in 12,000/12,000 groups and 9,000/9,000 variations. Duplicates within a locale: 0. A new product reusing an existing SKU was rejected in 3/3 locales (REST 400). Per-locale lookup was correct. A re-save returned 200 |
| 4 | Brand shared, not duplicated | **PASS** | 40 brand terms, matching the catalogue. The same brand term is on all three members of 12,000/12,000 groups. This needs a config item, see §4 |
| 5 | Variations linked per language | **PASS** | 3,000/3,000 child counts match. 9,000/9,000 variations are linked under the right parent. 9,000/9,000 colour terms are in their own language. Price and stock match in 9,000/9,000 |
| 6 | Idempotent re-import (+10% prices) | **PASS** | Run with the paths swapped: en CSV, nl REST, de CSV. Created 0, errors 0. Post counts unchanged at 36,180 products and 27,090 variations. Groups 12,000, variation links 9,000. The new price is correct in every language: 9,000 simple products and 9,000 variations. Orphans and duplicates: 0 |
| 7 | Stock/price sync across the group | **PASS** | 20/20 cases (10 simple, 10 variations): an en price change reached nl and de, an en stock decrease reached nl and de, an nl stock decrease reached en and de, and the lookup table stayed consistent |
| 8 | Canonical + hreflang + one WebSite JSON-LD node per language | **PASS** (with the theme adaptation) | 27 pages (3 homes, 5 products, 3 categories × 3 languages) passed all 9 checks: self-canonical, en/nl/de/x-default each exactly once with correct targets, one WebSite node pointing at the locale home. **Without the adaptation it FAILS**: no page had x-default, the nl and de homes were canonical to the en home, and 18 pages pointed the WebSite node at `/` |
| 9 | Roll back one locale (nl) | **PASS** | 21,090 nl objects and 66 nl terms deleted in 731 s. The en and de snapshot was byte-identical (sha256 `01af7b21…` over 42,180 objects). 0 orphans, 0 nl alternates left on en/de pages, the nl URLs return 404. `import_terms` plus `import_products` nl restored 12,000 groups and 9,000 variation links |
| 10 | Performance budgets | **FAIL (1 of 7)** | Category p95 uncached **338.6 ms** (≤800), cached **28.0 ms** (≤200, 50/50 cache hits). Product **312.3 ms** (≤600). Search **352.2 ms** (≤1,000). Admin list **453.1 ms** (≤2,000). DB growth **2.776×** (≤3; 127.6 MB → 354.2 MB, measured with 3 languages). **Import:** one measurement is under 300/min, see §3 |

## 3. Import throughput (products per minute, parents; variations included in the wall time)

| Run | Path | Rate |
|---|---|---|
| en initial (12k + 9k variations) | CSV | **361.5** |
| nl initial | CSV, group sync run **serially** | **244.6** (below budget: 1,556 s import + 1,111 s variation sync) |
| de initial | REST | **324.6** (3,363 requests) |
| en update | CSV, pipelined | **301.4** |
| nl update | REST | **345.3** |
| de update | CSV, pipelined | **460.1** |
| nl re-create after rollback (t09, same 12k workload as nl initial) | CSV, pipelined (shipped default `--sync-workers 3`) | **384.9** |

Test 10 counts every measured run, so the serial nl initial run (244.6) makes it fail. After that run the importer was changed so that each chunk's group sync overlaps the next chunk's import. Measured with that change, the identical 12k nl create ran at 384.9/min. **All six runs of the shipped importer are ≥ 300/min.** I left the verdict as FAIL. Codex/controller should decide whether to re-run test 10 on a fresh load.

**Better path: the CSV path is the default.** It was faster on like-for-like translation runs: 460.1 vs 345.3 for updates, and 384.9 vs 324.6 for creates. The default locale can only be loaded through CSV. REST is fully supported for translation locales and is the remote option when wp-cli is not available.

## 4. Findings the contract encodes

1. **One locale per CSV run, default locale first.** The WooCommerce importer parses the whole file before it imports anything. In a mixed en/nl/de file, `Translation group` links failed and nl/de variation rows attached to the en parent (observed in probes PRB/PRC).
2. **Categories through the CSV importer headless:** PLLWC's term-language hack does not work under wp-cli. The importer created a new *default-language* term ("Wandklok reizen" as en) instead of finding the nl term. The contract resolves the `Categories` names itself, as terms in that locale created by `import_terms`, and never creates terms. `--user` must be an admin, otherwise the core importer silently drops terms.
3. **Local per-language attributes are unusable.** PLLWC syncs product attributes across the group, so the last-saved translation overwrites en and wipes the variation attributes. The catalogue must use **global attributes with translated terms** (`pa_colour`). `Attribute 1 default` keeps "used for variations" set in every language.
4. **Variations are owned by the group and copied from en.** Translation files carry parents only. Inside an import request PLLWC creates stub variations with no SKU, price or stock: it filters `pllwc_copy_post_metas` to `[]` and uses a static `$avoid_reverse`. The contract therefore runs `sync_group.php` in a **separate request**. It calls `PLLWC_Data_Store::copy` and `PLLWC()->products->copy_variations`.
5. **An en CSV update does not reach translations inside the import**, for the same meta suppression. Without the group sync, a price-only en feed would leave nl and de stale. The contract makes the **default locale own price and stock**. `sync_group.php` pushes from en after every chunk, and translation runs never send commerce fields on update.
6. **REST:** (a) a `translations` map **replaces** the group. Sending `{en}` dropped de from the group. The contract always sends the full group. (b) Categories sent on create are stored as the en term, so the contract sets them in the link request. (c) Re-saving several parents in one request copies variations only for the first, because `PLLWC_Products::save_product` checks `did_action(...)`. The contract uses one PUT per variable parent, 4 in parallel. (d) Updating a translation re-syncs *its* variations to the whole group, so translations must be synced before a REST update.
7. **Brands:** PLLWC 2.2.5 makes `product_brand` a *translated* taxonomy by default (verified: `yes`). Brands are kept language-neutral with the 12-line mu-plugin `staging/polylang-spike/mu-plugins/exsel-pll-brand-shared.php`. **Production must carry it.**
8. **Theme (test 8):** theme2exsel needs two changes. The WebSite node and the front-page canonical should use `pll_home_url()`. It also needs an x-default through the `pll_rel_hreflang_attributes` filter, because Polylang Pro, like free Polylang, omits x-default when the default language is hidden.

## 5. Pro features exercised

- REST `lang` and `translations` on `/wc/v3/products` and `/batch` (per-item language queue, PLLWC `REST\Translated\Batch`) and on variations.
- The REST `lang` filter on products and categories.
- The PLLWC CSV columns `Language` and `Translation group`.
- A SKU shared across a group with a per-language uniqueness check.
- Metadata synchronisation of price and stock, including the order stock path.
- Variation translation and attribute-term mapping.
- Translated `product_cat` and `pa_*` taxonomies.
- The PLLWC data-store API.
- hreflang with directory URLs.
- Licence activation.

## 6. Importer contract: `scripts/localisation/polylang_import/`

| File | Role |
|---|---|
| `import_terms.py` + `php/import_terms.php` | Imports categories or global-attribute terms per locale. The identity is term meta `_exsel_term_key` per language. Groups are linked with `pll_save_term_translations`. Idempotent (renames only when changed) and verified per group. Accepts `--glossary` (glossary CSV, read-only) or `--payload` |
| `import_products.py` | One locale per run. `--path csv` for any locale; `--path rest` for translation locales. Input is the PLLWC CSV layout (header docstring). Idempotent on (SKU, locale) as an upsert. One JSON receipt per run in `--receipt-dir` (default `scripts/localisation/polylang_import/receipts/`) |
| `php/import_products_csv.php` | Headless core importer. Splits rows into new and existing and runs `update_existing` for each group, applies brands, resolves categories per locale |
| `php/sync_group.php` | Pushes metas and variations from en to translations in its own request |
| `wpbridge.py` | Transport. wp-cli goes through `docker exec` and `docker cp`, so the same PHP runs over SSH in production. REST credentials come from an auth file or `EXSEL_WP_*` env vars and never appear in receipts |

**Glossary term-path proof:** `import_terms.py --glossary research/localisation/glossary/glossary-nl_NL-v1.csv --context category` ran against the stack.
- 50 category groups: 100 terms created (en + nl), 50/50 verified.
- The second run created 0 and left 100 unchanged.
- The 3 `Product colour` values went into a new `pa_product-colour`: 6 terms, 3/3 verified.
- Spot check over REST: nl "Computers en accessoires" is linked to its en term.
- The glossary sha256 `fd2850de…` was unchanged before and after.
- 6 of the 50 category rows are still `needs_review=True`, so this is a staging proof, not reviewed content.

Usage (staging):
```
python scripts/localisation/polylang_import/import_terms.py --container plspike-pp-cli-1 --payload <terms.json> --locales en,nl,de
python scripts/localisation/polylang_import/import_products.py --path csv  --locale en --csv en.csv --container plspike-pp-cli-1
python scripts/localisation/polylang_import/import_products.py --path csv  --locale nl --csv nl.csv --container plspike-pp-cli-1
python scripts/localisation/polylang_import/import_products.py --path rest --locale de --csv de.csv --auth-file staging/polylang-spike/.state/polylang_pro.json --base-url http://localhost:8083
```

## 7. How to re-run

```
cd staging/polylang-spike/scripts
python gen_catalogue.py --products 12000 --with-de          # fixtures (gitignored)
python run_pro_spike.py --fresh --products 12000            # resets plspike-pp, activates licence, loads, runs t1..t10 (~4.5 h)
python run_pro_spike.py --only t10                          # re-run single tests on the loaded stack
python build_pro_evidence.py                                # -> research/localisation/evidence/polylang-pro-spike-v1.json
```
A 300-product smoke run (`--products 300`) writes to `results/polylang_pro_smoke300/` and never overwrites the 12k evidence. The log is `results/run_polylang_pro_12k.log`.

## 8. Blockers and open items

- **Test 10 import verdict:** the serial nl measurement is 244.6/min. The shipped importer measured 384.9/min on the same workload. This needs a controller/Codex ruling or a fresh-load re-run of test 10.
- The theme work in §4.8 and the brand mu-plugin in §4.7 are production prerequisites. They are not built into theme2exsel here, because the theme source is outside this card.
- Glossary: 6 category rows still need native review before any real import.
- The performance numbers come from a workstation, not the production host.
- The licence is activated for `http://localhost:8083`, a dev URL that does not count toward the 1-site limit. Production activation uses the one site slot.
