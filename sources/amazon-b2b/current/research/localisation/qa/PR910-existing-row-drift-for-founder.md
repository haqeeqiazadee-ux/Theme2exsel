# PR910: existing wording drift for founder

Shipped packs and review CSVs were not changed. The cache rows were restored exactly to base `46f82a15`. The founder decides which wording is right.

## en_IE

| msgid (context if present) | Restored cache | Shipped pack | Present on main |
|---|---|---|---|
| %s items for trade buyers | Item for trade buyers | %s items for trade buyers | Yes |
| Store and prices | Store and Prices | Store and prices | Yes |
| Show prices | Show Prices | Show prices | Yes |
| Returns policy | Returns Policy | Returns policy | Yes |
| %s items | items | %s items | Yes |
| UK business supplier | Uk business supplier | UK business supplier | Yes |
| Do I need a trade account to order? | Do you need a trade account to order? | Do I need a trade account to order? | Yes |

7 distinct entries differ; pure plural-slot duplicates are excluded. This wording drift already exists on local `main` (`48b7cc9c2da9f81cfeaf08b8a9cc34c4f28c42ad`).

## it_IT

| msgid (context if present) | Restored cache | Shipped pack | Present on main |
|---|---|---|---|
| Checkout | Checkout | Pagamento | Yes |

1 distinct entries differ; pure plural-slot duplicates are excluded. This wording drift already exists on local `main` (`48b7cc9c2da9f81cfeaf08b8a9cc34c4f28c42ad`).

## Rebuild effect

For it_IT, offline replay reads the restored cache (`scripts/localisation/locale_pipeline.py:419`) and would replace shipped `Pagamento` with cached `Checkout`, subject to gates. An ordinary online build instead seeds from the existing shipped pack (`:350`), so it can retain `Pagamento`.

For en_IE, the source-variant override (`:357`) replaces cache forms in memory even during offline replay. Its normal rebuild therefore emits source wording, which matches the shipped wording for the seven entries above; it does not emit those restored cache variants. A different cache-only exporter would risk overwriting them. No rebuild or wording choice was made in this fix.

## Restoration evidence

Agent: codex. Task: `NL-LOC-PACKS-FIX-PR910-1`. Source of truth: `46f82a15`.

| Locale | Existing rows restored |
|---|---:|
| bg_BG | 7 |
| cs_CZ | 2 |
| da_DK | 3 |
| de_AT | 14 |
| de_CH | 10 |
| de_DE | 0 |
| el | 10 |
| en_IE | 15 |
| es_ES | 20 |
| et | 0 |
| fi | 0 |
| fr_BE | 20 |
| fr_FR | 14 |
| ga | 38 |
| hr | 3 |
| hu_HU | 10 |
| it_IT | 5 |
| lt_LT | 5 |
| lv | 7 |
| mt_MT | 48 |
| nb_NO | 3 |
| nl_BE | 10 |
| nl_NL | 10 |
| pl_PL | 4 |
| pt_PT | 10 |
| ro_RO | 28 |
| sk_SK | 3 |
| sl_SI | 12 |
| sv_SE | 14 |

Total: 325 rows across 26 locales. All new row objects, key order, indentation and file line endings are preserved.

All 87 locale/artifact comparisons (29 caches, 29 packs, 29 review CSVs) found zero changed existing rows and zero dropped active rows after restoration. Each pack and review CSV has 608 active keys. The review CSVs removed 62 stale rows per locale. The en_IE cache has 404 active keys; its remaining source variants are synthesized by the existing pipeline. Other caches have 608 active keys. Shipped packs and review CSVs remain byte-identical to the task starting commit.

Prompt validator: PASS 111/111; local Codex sanity pass accepted. Antigravity is excluded by this card.

Localisation tests: 24 passed, 3 failed, matching the three known stale-fixture failures in `test_offline_replay.py`. The first run hit permissions on pytest?s existing global temp directory (12 passed, 1 failed, 14 setup errors); a fresh task-specific `--basetemp` resolved those setup errors. No new test failures. `git diff --check` passed. Detailed proof: `C:/Users/PC/AppData/Local/Temp/PR910-1/verification.json` and `pytest-final.txt`.
