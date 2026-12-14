> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# NL-LOC-ICECAT-AUDIT-20260925: Icecat coverage and rights audit, nl_NL vs EN (v1)

Card: `.control-room/cards/NL-LOC-ICECAT-AUDIT-20260925.md`. Governing rule: `research/localisation/Exsel-Shop-EU-Localisation-Strategy-v2.md` §4.1 (thresholds), §4.2 (identity). Run date 2026-09-25. Decides founder decision **D6** (Open vs Full Icecat).

## 1. Result

| Headline (whole sample, n = 560) | EN | nl_NL |
|---|---:|---:|
| Publishable (licensed title + short description + at least 1 image, in locale) | **56.6%** (95% CI 52.5–60.7) | **54.5%** (95% CI 50.3–58.5) |
| Publishable among Open-entitled products (n = 317) | 100.0% | 96.2% |
| Fallback to EN (title or short returned in English, base = 317 Open) | n/a | 3.8% (short alone 0.6%) |
| Full Icecat upper bound (Open publishable + every Full-only product) | 77.1% | 75.0% |
| §4.1 verdict | below 80% | below 80% |

**Verdict against §4.1.** On the current assortment, nl_NL is below the 80% launch threshold under Open Icecat (54.5%). The strategy says to re-run against Full next. That re-run cannot be done yet because the account has no Full `app_key`. It would not change the verdict either way: even if every Full-only product (20.5% of the sample) were fully publishable in Dutch, coverage would reach at most 75.0%. The remaining 22.9% is products Icecat does not have (20.0%) or that are brand-restricted (2.9%). No subscription tier can close that gap.

**Recommended D6: Open Icecat suffices, provided the NL launch assortment is scoped to Open-covered GTINs.** Full is not justified on this evidence.
- Within the Open-entitled set, 96.2% is publishable in Dutch, well above 80%. The remaining 3.8% (12 products whose brand-authored title is English) goes to the §4.1 English-fallback lane with the "specificaties in het Engels" note, or to the explicit unpublished list.
- Full would add at most 20.5 points and cannot reach 80% of the current assortment on its own. Buy Full only if the Full-only brands are commercially required: SanDisk, Corsair, Transcend, Western Digital/WD, AMD, Crucial, Ubiquiti, and beauty brands such as Maybelline, L'Oréal Paris, Max Factor, Rimmel, Redken and Wella. Before buying, get a Full trial key and run this audit again as v2 to measure their real Dutch coverage. The current figure is an unverified upper bound.
- The 20% not in Icecat, plus Apple and Logitech (brand-restricted), need a different content source or must stay unpublished in NL. Rights unknown means blocked.

The EN baseline gives the same picture (56.6%), so the gap is about the assortment's coverage in Icecat, not about Dutch localisation.

## 2. Sample composition

- Universe: `reports/roadmap/phase1/icecat_content.sqlite` (read-only), 11,027 EAN rows. After §4.2 canonicalisation there are 10,996 valid GTIN-14 and 31 rejects, all failing the check digit (`research/localisation/evidence/icecat-audit-rejects-v1.json`).
- Canonicalisation: digits only, 8 to 14 characters, zero-padded to GTIN-14, GS1 check digit validated. The call form is the EAN-13 only when the GTIN-14 leading digit is 0. Further proven-zero-pad forms (UPC-12, GTIN-8) are tried only after an Icecat "GTIN not found". A non-zero indicator digit is never stripped. Winning call forms: 517 EAN-13, 41 UPC-12, 2 GTIN-8.
- Stratification: 560 GTINs drawn from 185 strata of brand group × category group (the top 30 brands and top 25 categories, plus OTHER and UNKNOWN). Allocation is proportional using the Hamilton largest-remainder method with seed 20260925. The sample is self-weighting, so unweighted percentages are population estimates. Items sha256 prefix: `9f33f0586ad2`.
- Brand source: Icecat cache 6,175; ledger CSV 3,090; Keepa 207; unknown 1,524. Category source: ledger CSV leaf category 6,043; Keepa sub-category 274; **unknown 4,679 (43%)**. Category strata are therefore coarse (see §7).
- Source identifier widths in the sample: 13 digits 400, 12 digits 81, 11 digits 45, 14 digits 27, 8 digits 7.

## 3. Coverage tables (whole sample, n = 560)

| Field | EN % | nl_NL % |
|---|---:|---:|
| Title (in locale) | 56.6 | 54.5 |
| Short description (Short + Long SummaryDescription, in locale) | 56.6 | 56.2 |
| Long description (in locale) | 52.1 | 26.6 |
| At least 1 image (non-private) | 56.6 | 56.6 |
| Specs (at least 1 feature) | 56.6 | 56.6 |
| Documents (manufacturer PDFs, excluding Icecat's generated leaflet) | 39.6 | 24.8 |
| **Publishable** | **56.6** | **54.5** |

The entitlement split is identical for NL and EN; it is a per-product signal, not a per-language one:

| Entitlement (Icecat's own signal) | % | n |
|---|---:|---:|
| OPEN (HTTP 200) | 56.6 | 317 |
| FULL_ONLY (403, StatusCode 9 "app_key required for Full Icecat content") | 20.5 | 115 |
| NOT_FOUND (400 StatusCode 16 "GTIN can not be found" 96; 404 StatusCode 8 "not present in the Icecat database" 16) | 20.0 | 112 |
| BRAND_RESTRICTED (404, StatusCode 14 "brand restrictions") | 2.9 | 16 |

Among the 317 Open products, NL vs EN: long description 47.0% vs 92.1%, documents 43.8% vs 70.0%. Title, short description, image and specs are all at least 96%. Dutch long descriptions are simply absent for 166 of the 317 Open products; Icecat does not substitute English there. This affects page richness, not publishability.

Language status of NL fields (317 Open):
- Title: 101 detected Dutch, 188 localised (differs from EN, including Icecat-generated local titles), 16 language-neutral, 12 English fallback.
- Short description: 300 Dutch, 15 localised, 2 English fallback.
- Long description: 144 Dutch, 5 localised, 2 English fallback, 166 absent.

Per brand group, NL publishable % (n): HP 97.3 (37), StarTech.com 100 (30), ASUS 79.2 (24), TP-Link 100 (21), Epson 68.4 (19; English brand titles), Kingston 92.9 (14), Zebra/Jabra/Xerox/Brother/Gigabyte/APC/Dell/Philips 100, Canon 90.9, Samsung 80.0, Lenovo 88.9, Seagate 71.4. Apple, Logitech, SanDisk, Corsair, Maybelline, Transcend and Rimmel are all 0. OTHER 27.4 (157), UNKNOWN 0.0 (78).

Per category group, NL publishable %:
- 100%: Toner Cartridges (20), Monitors (19), Headsets.
- 70–82%: Inkjet 82.4, Graphics Cards 80, Motherboards 75, Memory 70.
- 14–57%: Network Switches 57.1, Internal SSD 33.3, External HDD 14.3.
- 0%: Beauty (Foundation, Mascara, Lipstick, Shampoo), CPUs, Tablets, Mice.
- UNKNOWN 66.0 (241), OTHER 31.6 (155).

Full tables are in `by_brand_group` and `by_category_group` of the coverage JSONs.

## 4. Top 20 brands by uncovered count (nl_NL)

UNKNOWN brand 78 (28 Full-only, 50 not in Icecat) · Apple 9 (restricted) · Logitech 7 (restricted) · SanDisk 7 (Full) · Corsair 6 (Full) · Epson 6 of 19 (Open; English titles) · Maybelline 6 (Full) · ASUS 5 of 24 (Open) · OGX 5 (not in Icecat) · Transcend 5 (Full) · Ubiquiti 5 (Full) · Western Digital 5 (Full) · L'Oréal Paris 4 (Full) · Max Factor 4 (Full) · Rimmel London 4 (Full) · AMD 3 (Full) · Redken 3 (Full) · WD 3 (Full) · Wella 3 (Full) · Crucial 2 (Full).

The per-brand entitlement label is inferred from the sampled GTINs. "OPEN_SPONSOR_INFERRED" means at least one Open hit. The API exposes no explicit sponsor flag.

## 5. Rights notes observed in responses

- Entitlement is explicit. The account is Open Icecat: Full-only products return 403 StatusCode 9 asking for an `app_key`. No response exposed a per-brand sponsor field or `DemoAccount: true`.
- There is no per-asset licence field. Gallery and Multimedia items carry `IsPrivate`, and it was 0 on every asset (0 private images, 0 private multimedia). Images are all served from `images.icecat.biz`. Gallery `Type` values include ProductImage, ProductImageAnnotated, LifestyleImage and front/left views. Rights therefore rest on the Open Icecat terms plus brand sponsorship. The legacy cache records the attribution string "Specs Icecat"; confirm the attribution and hot-link versus re-host obligations in counsel's review.
- Generated content:
  - 195 of 317 NL titles equal Icecat's `GeneratedLocalTitle`. These are machine-composed from brand, model and localised category, not brand-authored.
  - `SummaryDescription` short and long are Icecat-generated from specs.
  - 250 Multimedia leaflets in NL are Icecat-generated product PDFs (`icecat.biz/rest/product-pdf`); these are counted separately from manufacturer documents.
  - 78 video items are present (161 in EN).
- 44 NL records carry a `Description.Disclaimer`: manufacturer legal footnotes, for example HP's "not included with printer purchase". Where the long description is used, the disclaimer has to be displayed with it.
- Language labels are not always trustworthy. Example: GTIN 0606449034493 (NETGEAR) returns a French `LongDesc` labelled `Language: NL`. The audit therefore uses a stopword detector plus comparison with the EN response rather than trusting the label.
- The legacy cache agrees with the live EN probe on every GTIN: 200 to Open 317; 403 to Full-only 115; 400 to not found 95; 404 splits into 16 not found and 16 brand-restricted.

## 6. Re-run commands

```bash
# Sample audit (already done; re-running reuses the sample and the probe caches, 0 calls):
C:/Python314/python.exe scripts/icecat_audit/run_audit.py --locales NL --version v1   # v1 outputs are write-once; use a new --version
# Full launch assortment (10,996 GTINs x NL+EN, <= 2 req/s, resumable; about 3-4 h):
C:/Python314/python.exe scripts/icecat_audit/run_audit.py --locales NL --version v2 --full
# Stages individually:
C:/Python314/python.exe scripts/icecat_audit/sample_assortment.py --version v2 --n 560
C:/Python314/python.exe scripts/icecat_audit/probe_icecat.py --locale NL --sample research/localisation/evidence/icecat-audit-sample-v2.json
C:/Python314/python.exe scripts/icecat_audit/coverage_report.py --sample research/localisation/evidence/icecat-audit-sample-v2.json --locales NL --version v2
# Unit checks:
C:/Python314/python.exe -m pytest -q -p no:cacheprovider scripts/icecat_audit/test_audit_units.py
```

To add another locale, pass `--locales NL,DE,FR`. The probe accepts `NL|EN` today; add the code to `probe_icecat.py` `--locale` choices and the language to `_STOP` in `audit_common.py`. The Full re-run needs the Full `app_key` added to the client; it is not wired, because no key exists.

## 7. What could not be done / caveats

1. **The Full Icecat re-run required by §4.1 was not possible.** There is no `app_key`. The Full figure is an unverified upper bound (75.0% NL).
2. **Categories are coarse.** 43% of the universe has no category in the ledger CSV or Keepa, so category strata are mostly UNKNOWN or OTHER. Brand stratification is sound.
3. **The universe is the legacy Icecat cache's EAN set, taken as the current assortment.** It is not a founder-signed NL launch list. Once D2/D6 define the launch assortment, re-run `--full` on that list to get the binding number.
4. **Language detection is heuristic:** a stopword and product-vocabulary vote plus EN comparison. Borderline "localised" titles (188) are counted as in-locale. The 12 English-title fallbacks are brand-authored English names (Epson, HP, Kingston); these may be acceptable to publish, but are counted as not in-locale.
5. **No quota or credential problems occurred.** 1,210 live calls in total (605 NL including an 8-call smoke test, 605 EN), with no 401, 429 or 5xx, and at most 1 attempt per call.
6. **Security:** all three `ICECAT_*` values were scanned across every written artifact, both caches and the scripts: 0 hits. Credentials are only in runtime env; response bodies and exception text are redacted before storage.

## 8. Artifacts

- Scripts: `scripts/icecat_audit/{audit_common,sample_assortment,probe_icecat,coverage_report,run_audit,test_audit_units}.py`; caches `scripts/icecat_audit/cache/{NL,EN}.sqlite`
- Evidence:
  - `research/localisation/evidence/icecat-audit-sample-v1.json`
  - `icecat-audit-rejects-v1.json`
  - `icecat-coverage-nl_NL-v1.json`
  - `icecat-coverage-EN-v1.json`
  - `icecat-coverage-summary-v1.md`
  - `icecat-audit-run-receipt-v1.json`
