---
name: theme2exsel-page-design
description: Build a certified theme2exsel product page for any ASIN, EAN or SKU - data from /media360-internal, DMCC-safe content gates, buyer Q&A, embedded media, and a negative control that must pass before the page is handed over. Use when asked to build, rebuild or review a product detail page for fairfields.shop or the Amazon-B2B storefront.
---

# theme2exsel page design

One routine, any product. Give it an identifier and it returns a product page that has
been **proved** rather than merely built: content gates that fail closed, a DMCC negative
control over thousands of cases, and receipts bound to the sha256 of the exact file.

```bash
cd C:/Users/PC/Projects/amazon-dropship-scoring/roadmap/phase2/amazon_own/prototype
python -X utf8 theme2exsel_page.py --id B0CFG1PB4P --source media360-internal
```

Product identity: products are identified by the UPI (full & final product identifier; GTIN-<14> | ASIN-<CC>-<10> | MPN-<BRAND2>-<part>), computed only by upi.gtin14/brand_key/mpn_key and resolved via upi.resolve_product / app.product_upi_final_20261211. ASIN, EAN, SKU, MPN and store IDs are attributes looked up from/to the UPI. Authority: docs/upi-v5/UPI-CONSUMER-CONTRACT.md.

`--id` takes an **ASIN**, an **EAN/GTIN** or a **supplier SKU**; the shape decides which. It is only a lookup handle: the identifier resolves to the product's UPI, and the page is built for that UPI.
`--source media360-internal` reads the database only. `--source local-cache` uses the
sqlite caches on this machine and is the fallback while the internal reader is being built.

## Data comes from /media360-internal

`/media360-internal` is **built** — `scripts/oneshot/media360_internal.py` in the repo. It is
the read-only twin of `/media360`: same field universe, same identifiers, but every value
comes from a store already on disk or in the database and it opens no socket to a provider.

```bash
python -X utf8 scripts/oneshot/media360_internal.py --id B0CFG1PB4P --json
python -X utf8 scripts/oneshot/media360_internal.py --id 5397184773338 --kind ean --fields
```

**Every field, always present.** It returns all 302 product fields of the Media-360 v2
collection contract, each with a value or an explicit `null` **and the reason it is null**.
There are four reasons, and they mean different things: *no source is wired*, *a source is
wired but this product has no value*, *defined in the trend contract, collection_status=…,
no observation yet*, and **refused by policy** — a decision, not a gap, for the price, stock,
rank and review fields this reader exists to refuse. A consumer never has to guess whether a
missing key means absent, unchecked, or deliberately withheld. sqlite writes `''` where
Postgres writes `NULL`; both normalise to `None`, so there is one absent-value to test for.

**Read `distinct_facts_held`, not `fields_held`.** Several matrix rows share a sub_dimension
and differ only by the platform they are defined against, so one resolver legitimately answers
more than one row. On the reference product that is 84 rows but **48 distinct facts**; the
second number is the honest one.

**Null means the page says nothing.** Not "N/A", not an empty heading, not a section that
exists to be blank. `null_robustness.py` proves it by demolition: it removes each source in
turn, rebuilds, and fails on any placeholder, empty heading, empty content list or empty
section that survives. Run it on any new product before trusting the page.

**Stores it reads:** `icecat_rich` (specs, gallery, marketing, variants, compliance,
sustainability, packaging), `keepa_rich`, Postgres `keepa_static` (the only source with all
three dimension axes), `rainforest_content`, `enrichment_state` (completeness), Postgres
`trend_signal_field` (the 127 D27 contract rows and their collection status), our own
`STORE_TERMS`, and for identity `inventory.master_product` (181,434 rows),
`media360_id_index`. Postgres being unreachable is not an error — those fields go null with
the reason, like any other.

**Fool-proof, and tested as such.** `media360_internal_chaos.py` runs 72 scenarios: 36
hostile identifiers (NUL bytes, 10,000 characters, RTL marks, emoji, SQL injection, path
traversal, Windows-reserved characters), every store deleted / truncated / filled with random
bytes / left as a header / replaced by text, and every store gone at once. The reader must
return a well-formed 302-field payload in all of them. `--strict` exits 3 when anything
degraded; otherwise degradation is reported in `issues[]` and costs only the fields it holds.

**Three defects worth remembering**, all found by attacking it rather than testing it:

- *An unresolvable identifier returned another product.* `WHERE ean = ''` matched the 1,424
  rainforest rows with an empty barcode; `keepa_static` was worse, where an empty EAN made the
  `LIKE` pattern `%%` and matched the table. Queries are now built only from keys that exist.
- *`--kind` skipped shape validation entirely*, so `--kind asin --id ../../evil` made the
  resolved ASIN a path, which then became a filename — a silent arbitrary file write. A
  declared kind now chooses which check runs; it can never skip one.
- *DENY filtered columns, not values.* `rainforest_content.specs_json` is a permitted column
  whose rows include "Best Sellers Rank: 24,942" and "Customer Reviews: 4.4 out of 5 stars".
  Named spec rows are now filtered on the name each row gives itself, in both the Rainforest
  and Icecat shapes — while keeping technical ratings (Energy Star, PEGI, SEER, TBW, IP) and
  reparability data (EU spare-part duration) that a keyword filter would have deleted.

**What it refuses to read**, named in `DENY`/`DENY_TABLES` with reasons and enforced at
query-build time so a forgotten SELECT cannot reach them: `keepa_dynamic` and
`keepa_history_observation` (the price/rank/rating series), `fms_vendor_offers` and
`supplier_cost` (supplier confidential), and the buybox/rating/rank/coupon/deal columns of
`keepa_rich` and `rainforest_content`.

**Drive assets are inventory, not page content** (founder directive 2026-09-22). They come
back under `media.unpublishable` with the reason and every URL withheld: a `drive_file_id` is
not a public href, and every creator video in the store is `licence=creator, public_ok=0`.

**Free text is returned raw.** Manufacturer copy passes through unscrubbed so the page's own
content gate can strip it *and record what it removed*. Pre-scrubbing at the door would
destroy the audit trail — Icecat's own copy for the reference printer contains "Save up to
70% with Instant Ink… starting at £1.79 a month", which the gate must be seen to remove.

The builder consumes it with `build_pdp_v2.py --payload <payload.json>`, which uses the
payload's `_raw` block. It refuses a payload carrying only the contract view: the rules that
strip cartridge yields, reconcile the 1000×-apart weight pair and attribute quotations run
against source rows, and pre-digested text cannot be audited. A page built this way is
byte-identical to one built by reading the caches directly — that equality is the test that
the door is faithful.

### The legacy adapter

`prototype/media360_internal.py` is a thin client of the above, kept because the routine
calls it. `media360_internal.CONTRACT` is the compact shape it demands:

| key | shape | notes |
|---|---|---|
| `identity` | `{ean, title, brand, asin?, sku?, mpn?, model_short?, colour?}` | `ean` is GTIN-13 with its leading zero |
| `specs` | `[{name, value, group, source}]` | names are matched against the allowlist; unknown names are **dropped** and named in the receipt |
| `marketing` | `{bullets, reasons, description, summary}` | raw copy — do **not** pre-scrub it, or the receipt cannot record what the gate removed |
| `media` | `{gallery, videos, documents}` | absolute https URLs; the builder localises images and builds its own poster |
| `variants` | `[{gtin13, mpn, languages, kit, source_description, current}]` | optional; `kit` is the localisation code |
| `physical` | `{weight_g, dims, number_of_items}` | optional |
| `commerce` | `{box_contents, compliance, comparison_ids, related}` | **never** price, stock, rating, review, rank or seller data |
| `provenance` | `{source: fetched_utc}` | printed on the page |

`python -X utf8 media360_internal.py --contract` prints it. The adapter finds the real reader
at `scripts/oneshot/media360_internal.py`; if that is ever moved it says so precisely, naming
every path it looked in, rather than silently falling back to the cache.

## What the routine does

1. **resolve** — identifier to `(ean, asin)`.
2. **media** — gallery localised and re-encoded (WebP + JPEG at 1600/800/400 plus thumbs);
   a 1920×1080 video poster built from the hero so the player has no letterbox bars.
3. **build** — page, payload and receipt.
4. **self-test** — the builder's own suite (254 checks at time of writing), including the
   content-gate controls and a script-breakout regression.
5. **control** — the DMCC negative control: our corpus plus Codex's 90 adversarial
   constructions, every channel, HTML and JSON-LD checked separately. Parallel by default
   (~5 min; `--jobs 1` gives the serial path for comparison).
6. **bundle** — receipts, allowlist, transcript and report into the evidence directory.

Lighthouse is run separately against a served copy because it needs Chrome; the runner
binds the sha256 of the file it measured so a score can never be quoted for a different build.

**Certify against the content hash, not the raw one.** The page prints the date it was
generated, so its raw sha256 changes at every midnight and a hash certified yesterday stops
matching today — which reads as a regression and is not one. The receipt carries both:
`html_sha256` identifies the exact file, and `html_sha256_dateless` masks every date and
answers the question actually being asked, *did the content change?* The reference page's
content hash is `690b5f3e3fe4ee310ced155c62bafe0358186d2fa4d8abab32f1f2cede597a6b`.

## The rules the page is built on

**Content gates fail closed.** Three of them, because a phrasing blocklist survived four QA
rounds and then let 62 unlisted phrasings through:

- **Numeric binding** — every digit run *and spelled-out number* must bind to a unit from
  an allowlist, sit in an identifier context (ISO/EN/USB/model/EAN/year/clause) or be a
  rate phrase. Unbound number → the sentence goes. This stops money without naming currencies.
- **Concept lexicon by collocation** — money, ratings, rank, marketplace trade dress,
  numberless superlatives ("Nobody undersells us"), non-English rating vocabulary,
  pictographs. Collocation matters: "Reviewed by our team" and "Rank and file" survive.
- **Spec-name allowlist** — `spec_name_allowlist.json`, catalogue-wide (4,285 reviewed
  names from 5,141 products). A missing, empty or implausible file **aborts the build**.
  Extend it with `build_spec_allowlist.py --write`; held names land in `spec_name_review.json`.

Identity fields are shape-checked, not scrubbed: a brand, MPN, GTIN or localisation code
that does not look like one stops the build.

**Identifier leads are per-product.** The numeric binder used to carry one manufacturer's
vocabulary in its regex — `hp|deskjet|laserjet|officejet|envy|tank|ink` — so the reference
printer passed and every other brand's model number read as a loose quantity. "Philips Evnia
5000" had its title scrubbed to nothing and the build died on a product that was never
non-compliant. Leads now come from the product's **own validated brand and model**, and reach
their number only through an unbroken run of proper-noun tokens: `Philips Evnia 5000` binds,
`Philips 5000 for 89` does not, because the 89 is a price. Concept words are refused as leads
outright, so a brand named "Save" can never license "Save 50". Seven self-test checks hold
this open, including one that another manufacturer's model cannot ride on this product's leads.

**Comparison peers and the related shelf are curated per product**, keyed by EAN in
`CURATED_PEERS`. The rows compared ("Print speed", "Document feeder") and the copy around
them belong to a printer range; rendered beside a monitor they produced a page offering to
compare a Philips display with "similar HP models" and to sell the buyer "other HP printers
we stock". A product with no curated set gets neither section — the null rule applied to a
whole section. `/media360-internal` supplies `commerce.comparison_ids` to fill this generally.

**Absence statements are exempt, per match.** The page must be able to say "no ratings and
no reviews are shown" without its own filter censoring it — but the exemption is closed and
per-match, or "No reviews but cheapest online" walks through it.

**Claims policy.** "Hotel-grade finish" is allowed (non-specific puffery, tolerated under
UK CPRs/DMCC, EU UCPD and FTC §5). "5 star hotel grade" is blocked — a number on "star" is
indistinguishable from a rating. "Hotel-grade certified" is blocked — name the scheme in
the compliance section or do not claim it. Rule of thumb: *if a buyer could ask "certified
by whom, to what standard" and we could not answer, the words stay out.*

**Every claim names its source.** Spec groups cite Icecat or the marketplace capture;
trade answers cite the clause; images carry alt text written from the image; the receipt
records what was excluded and why.

## Page anatomy

Title block → gallery → at-a-glance with a numbers-first key-facts strip → buy box
("Price on enquiry", quantity, quote list, and **Buying as a business**: pricing, quantity,
delivery, returns, cancellation, resold goods, warranty, account — each restating a live
clause) → manufacturer's words → video → description → specifications with a filter →
documents (PDFs expand in place) → in the box → regional versions → comparison table
(every column's EAN, per-model enquiry links, "Not fitted" rather than blanks) →
compliance → other products → **questions and answers**.

**The Q&A is the page's own content.** A search box answers instantly from every fact on
the page — specs, answers, box contents, variants, compliance — naming the source of each.
Below it, written questions in two groups: about the product, and *buying from us*. The
second group is what no marketplace has. It only claims an answer on a strong match
(≥60% of the question's words, plus a name match or two independent hits); otherwise it
says nothing answers it and offers the closest facts, labelled as closest.

**Media.** Videos embed and play, `preload="none"`, with a poster built to the file's true
ratio. Before buying captions, **check whether there is any speech**: most manufacturer
videos are music only. `scripts/analyse_audio.py` answers it; a music-only file needs a
caption track saying so and a text description of what it *shows*, which is the real
accessibility gap and the only form a crawler can read.

## Non-negotiables

- No price, rating, review, rank, stock or seller data on the page, ever — including inside
  values and inside images (two gallery images are excluded because they render an offer in
  pixels, which no text scrub can reach).
- No Amazon CDN assets.
- JSON-LD carries no `offers`, `aggregateRating` or `review`; the enquiry funnel is a
  `CommunicateAction` with `provider`, so the funnel is machine-readable without implying a price.
- Light scheme only; dark is opt-in via `data-theme="dark"`.
- The builder touches **no network**. Media metadata is snapshotted locally.
- Never claim a Lighthouse score, a control result or a self-test count that is not bound
  to the sha256 of the file in hand.

## Files

| file | role |
|---|---|
| `theme2exsel_page.py` | the routine — start here |
| `scripts/oneshot/media360_internal.py` | **/media360-internal** — the read-only reader; all 302 fields, value or null (`--self-test`, 102 checks) |
| `scripts/oneshot/media360_internal_chaos.py` | 72 scenarios: hostile identifiers, corrupt stores, every store gone |
| `media360_internal.py` | the adapter the routine calls; `--contract` prints the compact shape |
| `build_pdp_v2.py` | builder, gates, `--payload` and `--self-test` (261 checks) |
| `null_robustness.py` | demolition test: remove each source, rebuild, fail on any empty shell |
| `negative_control_rev5.py` | DMCC corpus harness (`--jobs N`) |
| `build_spec_allowlist.py` | regenerate the catalogue-wide allowlist |
| `pdp_v2_images.py`, `make_video_poster.py` | media localisation |
| `spec_name_allowlist.json` / `_review.json` / `_audit.csv` | the allowlist and its audit trail |
| `image_alt.json`, `video_transcript.json`, `media_meta.json` | written-by-us media content |
| `codex_gate_corpus.json` | an independent reviewer's 90 attacks, kept as regression |
| `RUN_REPORT_rev5.md` | how the current state was reached, including what was got wrong |

## When something fails

A failing stage stops the run. Read the receipt at
`reports/pdp_v2_qa/<ean>/routine_receipt.json`, then:

- **allowlist abort** → the name is new. `build_spec_allowlist.py --write`, review
  `spec_name_review.json`, re-run. Never widen the gate to make a build pass.
- **negative control leak** → a real hole. Fix the *rule*, not the phrase, then add the
  phrasing to the corpus so it cannot come back.
- **positive removed** → equally a defect. The gate ate legitimate copy; usually a missing
  unit or a collocation that needs narrowing.
- **self-test failure naming a claim** → the page is asserting something the data does not
  support. Fix the claim, not the test.
