# envision-connect.com identity stamp

Each WooCommerce product gets the identity that links it to Supabase. The UPI is the join key; GTIN-14 (`envision_gtin14`) is the barcode attribute the UPI is derived from.

Product identity: products are identified by the UPI (full & final product identifier; GTIN-<14> | ASIN-<CC>-<10> | MPN-<BRAND2>-<part>), computed only by upi.gtin14/brand_key/mpn_key and resolved via upi.resolve_product / app.product_upi_final_20261211. ASIN, EAN, SKU, MPN and store IDs are attributes looked up from/to the UPI. Authority: docs/upi-v5/UPI-CONSUMER-CONTRACT.md.

| Meta key | What it holds |
|---|---|
| `envision_gtin14` | Barcode, zero-padded to 14 digits (same form as `inventory.master_product.barcode`) |
| `envision_crm_master_id` | `inventory.master_product.id` (CRM project), only when exactly one row matches |
| `envision_fms_master_id` | `public.fms_master_products.id` (FMS project), only when exactly one row matches |
| `envision_asin` | ASIN, only when the sources agree on one |
| `envision_identity_basis` | Evidence used: `store`, `fms_match`, `mpn_brand` |
| `envision_identity_stamp` | Run tag (`identity-stamp-2026-11-12`) |
| `_global_unique_id` | WooCommerce GTIN field, filled only when the product had none and no other product holds that GTIN |

No existing value is ever overwritten. Data files live in `$IDSTAMP_DIR` (default `C:/q/icqa/identity_stamp_20261112`), never in the repo.

## Run order

1. `export_ids.php`: export store products (run with the Envision WP-CLI runner).
2. `pull_master.py` and `pull_fms.py`: identity columns from the CRM and FMS projects (read-only).
3. `match.py`: writes `plan.json` and `conflicts.json`. Without a store GTIN, a product's own brand-checked FMS match wins. Otherwise every source must agree on one GTIN, or the product is a conflict.
4. `apply_stamp.php ARG:dry`, then take a site backup, then `ARG:apply` with `plan_live.json` staged. The apply writes a journal before each product it changes.
5. `readback.php`: compare live meta and `wc_product_meta_lookup.global_unique_id` with the plan.
6. To undo: stage the run's `journal_<stamp>.jsonl` as `journal.jsonl`, then run `rollback_stamp.php ARG:dry`, then `ARG:apply`.

## 2026-11-12 run

- **First apply:** 5,576 products. Codex round 1 found that master IDs and ASINs could describe a different barcode, and that the brand and barcode checks were too loose. It was rolled back in full (24,908 values).
- **Second apply:** 5,468 products. Codex round 2 found three more problems: an ASIN could come from an FMS match that named more than one barcode, writes were not atomic, and rollback could undo values it had never written. It was rolled back in full (18,827 values, 5,468 stamps and 4,423 GTINs).
- **Final apply** (v3 worker, journal `20261112T093507Z`, 5,468 intent lines and 5,468 done lines):
  - **Products:** 5,468 of 11,963 stamped (4,072 published, 1,396 private).
  - **Fields:** 18,819 identity values and 5,468 stamps, plus 4,423 new `_global_unique_id` values.
  - **Readback:** every value matches. There are 0 canonical duplicate GTINs, and postmeta agrees with the lookup table for every product.
  - **Rollback dry-run:** it would restore 24,287 keys and 4,423 GTINs, with 0 conflicts.
- **Not stamped:** 635 conflicts, and 5,860 products with no valid barcode anywhere (mostly refurbished and server parts).
- **Backup:** `20261112T085034Z`.

## Match rules 4 and 5 (2026-12-02)

Listing 82843 (a PNY RAM module) carried a Transcend memory card's GTIN, ASIN and master id: one FMS daily row (brand PNY, the
RAM's MPN, the card's EAN) fed both the `fms_match` and the `mpn_brand` basis and was read as two agreeing sources.

- **Rule 4, one FMS row counts once.** `mpn_brand` is kept as a second basis only when a CRM or FMS master row holds the GTIN.
- **Rule 5, the master row must describe the same product.** Every master row the chosen GTIN resolves to must agree with the
  listing on MPN (alnum equal), on brand (alias table, prefix of >= 6 characters, or shared words), on swapped brand/mpn columns, or
  on an MPN variant (see `idstamp_master_agrees`). Otherwise the product is a conflict (`conflict_master_mismatch`), never stamped.
  A master row with neither brand nor MPN fails closed. A GTIN that resolves to NO master row is not contradicted and is
  accepted on its single FMS/store evidence (the plan's `basis` shows which); nothing can be verified there.
  Brand families are explicit (`PARENT_BRAND`: SanDisk -> WD; `BRAND_FAMILIES`: HP/HPE/Poly/HyperX, WD/SanDisk, Seagate/LaCie, ASUS/ASUSTeK, AVM/FRITZ!, Intel/MiTAC, APC/Schneider, Cisco, Contour, used only for an equal or variant MPN; a brand belongs to a family by its FIRST word, so Packard Bell and Digital Equipment belong to none; brand words must share the leading brand name); an equal MPN under a known, unrelated brand is a conflict.
  `conflicts.json` lists every resolved master row (CRM or FMS master, with its verdict) for a `conflict_master_mismatch`.
- Dry-run on the 12 Nov inputs:
  220 of the 5,468 stamped products would now be conflicts: 199 confirmed wrong (178 published, 21 private), 5 unclear, 16 same-MPN-different-brand pairs that fail closed (e.g. Samsung/HP printers); per-row evidence stays local. Of the 5,248 still stamped, `verification` is `mpn` for 3,393 listings (every resolved master row agrees on MPN), `brand_only` for 488 (at least one resolved master row agrees only on brand: the GTIN may name another product of that brand, audit these), `no_master` for 1,032 (no master row holds the GTIN, nothing could be checked) and `no_gtin` for 335 (id-only rows). The weakest resolved master row decides.
- Tests: `tests/t2x_envision/test_identity_match_rules.py` (82843 fixture, brand-alias and variant cases, negative controls).
- `plan.json` rows carry `verification` (`mpn`, `brand_only`, `no_master`, `no_gtin`); the receipt prints `master_verification` counts.
