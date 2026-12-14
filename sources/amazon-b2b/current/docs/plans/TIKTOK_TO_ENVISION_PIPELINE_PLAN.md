# TikTok top products to envision-connect.com: pipeline plan (draft v2, 2026-11-27)

**Status:** v2.1, APPROVED. On 2026-11-27 the founder accepted Claude's recommendation for every decision, D1-D9
(section 9): "use your recommendations for D1-D9 and start phase 1".
- **Phase 1 is in build.** It is split into P1a and P1b:
  - **P1a:** the tabs, headless UK batches, the compliance pre-check and the identity check.
  - **P1b:** moving spend to an owner-only spreadsheet. It must land before any sales user gets access to the sheet
    (D9); P1a gives nobody access.
**Product identity:** products are identified by the UPI (full & final product identifier; `GTIN-<14>` | `ASIN-<CC>-<10>` | `MPN-<BRAND2>-<part>`), computed only by `upi.gtin14` / `upi.brand_key` / `upi.mpn_key` and resolved via `upi.resolve_product` / `app.product_upi_final_20261211`. ASIN, EAN/GTIN, SKU, MPN and store IDs are attributes looked up from/to the UPI; the identity check resolves a TikTok product to a UPI and holds it if unresolved, never guessing. Authority: `docs/upi-v5/UPI-CONSUMER-CONTRACT.md`.
**Owner:** Claude, as planner and coder. Codex does QA under the two-round rule. Founder decisions are listed in section 9.
**Sheet:** TikTok Shop Top Products (`1nmBWWjtNDZ6NGPrk1nXb_91DRprfUVF0ISE3nXncxyM`), script `scripts/tiktok_sheet/TikTok_Top_Products.gs`.
**Store:** envision-connect.com (Envision, WooCommerce, UK B2B, MOQ-based).
**Sourcing reference:** `research/sourcing/easync-aliexpress-alternatives-2026-INDEX.md`.

## 1. Goal (the founder's request, 2026-11-27)

Turn the sheet into a pipeline that runs without anyone starting it:

1. **Fetch.** Get the top-selling TikTok products per country, in batches of 10.
2. **Match internally.** Look each product up in our own supplier setup: Qogita and ITScope.
3. **Search the web.** If none of our suppliers has it, run the built-in Find Supplier workflow. Most products will be
   unbranded, so the search leans on Alibaba, AliExpress and the platforms in the sourcing index.
4. **Ask sales to sign up.** Email `sales@envision-connect.com` asking them to sign up with that supplier.
5. **Build the page.** Meanwhile, build the product page with the **Media360 page construction** pipeline.
6. **Check the page.** QA it with the **Product Page data integrity issues** gate.
7. **Ask to go live.** Once the supplier is signed up and price and stock are available, email
   `sales@envision-connect.com` again with a **"Make this page live"** button.
8. **Track suppliers.** Keep the supplier state on two new tabs: **TikTok Suppliers** and **TikTok Suppliers API**.

## 2. Facts checked before planning (2026-11-27)

| Fact | How it was checked |
|---|---|
| The "our own suppliers" lookup in the sheet calls the `sheet-supplier-lookup` edge function on My Scraper. That function reads `public.fms_daily_products`. | `TikTok_Top_Products.gs` line 98 (FEED_API); `supabase/functions/sheet-supplier-lookup/index.ts` line 43 |
| `fms_daily_products` holds **525,197 products**, and every row was built in one rebuild at 2026-11-27 07:39 UTC (counted by date). Qogita is the best supplier for 257,333. A distributor is the best supplier for the other 267,864 (Ingram Micro UK, TD SYNNEX, Westcoast, Systeam, ...); these are the distributors ITScope lists. The table has no feed-source column, so the ITScope label comes from the vendor names. **Every row has a brand.** | Read-only SQL on My Scraper; queries and results saved with the QA evidence |
| The lookup matches on **codes only** (ASIN, EAN/GTIN padded to 12/13/14 digits, SKU, MPN). It cannot match by title or photo. | `logic.ts` lines 25-52; the query terms in `index.ts` are ean / mpn / sku / asin |
| The sheet's Search by ID and Find Supplier both need an existing code (ASIN, barcode, SKU or part number). Neither can start from a TikTok title. The load menus (Load top 10 per market) and Find Supplier are interactive: they open dialogs and prompts. | `findPlan_`, `supplierPlan_` and `loadLoop_` in `TikTok_Top_Products.gs` |
| Find Supplier already does: our suppliers first, then UK, EU, US and China web search, with a fallback to Alibaba listing titles. | PR 243 (merged) |
| The Media360 page pipeline (C:/q/m360_t0t2 batch tools; skill `theme2exsel-page-design`) builds content from **brand websites**. The founder stopped the UK long tail on 2026-11-25 because supplier-only data (ITScope specs, one Qogita photo) was too thin for the page standard. | memory `m360-t0t2-build-20261125` |
| The page gate (`page_gate.py`, `collect.php` and `catrules.py`) landed on main under scripts/t2x_envision/page_gate/ with PR 413 (merged) on 2026-11-27, after this branch was cut. Its runtime copy for `post_publish.sh` is still S:/q/catfix2/gate, and verdicts go to `C:/q/page-qa/VERDICTS.csv`. It enforces a brand-only identity rule and DMCC gates. `post_publish.sh` also runs a legacy-price clear (it sets prices back to enquiry) before the gate. | memories `envision-page-gate-20261127`, `m360-t0t2-build-20261125`; `git log origin/main` (merge 33a5f15d), checked 2026-11-27 |
| The store firewall bans the UK route for 10 minutes above 240 requests/min. The store blocks this PC's own IP, so writes go through `via_uk.py`. | memories `exsel-shield-20261113`, `envision-hourly-stock-20261112` |
| Envision's existing price rule is anchored to Amazon (10% below Amazon including VAT and delivery). Supplier cost: EU offers xF_EU plus 20% import VAT; UK offers xF_UK plus 20%; plus 8% of the sale on every product. | memories `set-prices-20261109`, `fms-cost-reduction-eu-to-uk-only` |

### What this means for the design (read before deciding D1-D9)

- **R1. The internal match will almost always miss.** The 525k internal offers are all branded and matched by barcode.
  TikTok top sellers are mostly unbranded and the listing carries no barcode. Qogita/ITScope will find the few
  branded products. Everything else goes to the web or API search. The pipeline treats "no internal match" as the
  normal case. It never makes up a barcode to force a match.
- **R2. An unbranded product has no brand website**, and Media360 v2 pages are built from brand websites. Unbranded
  products need a new **unbranded page profile**: content from the TikTok listing plus the supplier's listing and
  photos, with the right to use those photos checked per supplier (D2).
- **R3. Product-safety duties depend on the destination and on who imports.** For the UK:
  - Skincare, makeup and hair care need a UK Responsible Person, a safety assessment and SCPN notification.
  - Electricals need UKCA/CE marking, and PSTI applies if they connect to the internet.
  - Toys need UKCA/CE marking.

  For DE, the EU rules apply (GPSR, CE, the EU cosmetics regulation). Who the importer is depends on the route. Envision is the importer when it imports.
  DDP shipping or a local warehouse does **not** by itself make the supplier the responsible party. For every route,
  the importer and the product-safety responsible person must be named in documents, or the product stays on hold.
  These are planning assumptions, not legal advice. Each one needs a named owner and documents before anything goes
  live (D4).
- **R4. Most TikTok products have no Amazon price.** Envision's price rule is anchored to Amazon, so TikTok products
  need a rule anchored to cost, with a floor (D3). Existing pricing lanes read FMS/Amazon data and cannot price a
  platform offer that has no barcode. These listings need their own pricing adapter before the first one goes live.

## 3. End-to-end flow

Every record is keyed by **market | TikTok product ID | candidate ID**, where the candidate ID is the source plus the
supplier offer ID. That key is used in every queue, tab row, email, token and publish job, so markets and candidates
never share state.

```
[Sheet: headless time trigger per market]  (no dialogs; resumable; each run under 5 minutes)
   |  load top 10 through the plan B sources + Sold (30 days)
   v
[Identity]  NEW step (P1a): TikTok title -> Amazon search -> best title match recorded as an UNVERIFIED candidate
            (ASIN, brand, barcode); P2 confirms it by image and variant before using it as the product's code;
            if none -> identity = TikTok product ID only (never a made-up barcode)
   v
[Compliance pre-check per market]  category + destination -> allowed / documents needed / excluded       (D4)
   v
[Supplier match, one product per run step]
   1. Internal: sheet-supplier-lookup (Qogita + ITScope), only when a code exists
   2. API platforms (CJ, BigBuy, AliExpress Open Platform, DHGate ...) by keyword + image, as keys arrive
   3. Web: Find Supplier, through a NEW title/image entry point (today it needs a code)
   v
[TikTok Suppliers tab]  one row per market | product | candidate, with separate state columns (section 4.1)
   |                                                     \
   v                                                      v
[Outbox -> Email 1 "Please sign up with supplier X"]  [Page queue -> PC task: build page as PRIVATE draft]
   one digest per market + supplier per day             (Media360, unbranded profile; D2)
   |                                                      v
   |                                               [Page gate QA -> verdicts written back]
   v
[Account = signed up (sales dropdown or API key test)]  +  [Offer fresh: price > 0 and stock >= MOQ]
   \_____________________________  _____________________________/
                                 \/
[Readiness]  account signed up AND offer fresh AND stock >= MOQ AND page QA pass AND compliance documents verified
             AND price >= floor (D3)  -> page revision R is ready
   v
[Outbox -> Email 2]  "Make this page live" link for (market, product, candidate, revision R, action=publish)
   v
[Approval web app]  opening the link (GET) only shows the details; Approve (POST) needs a signed-in allowlisted
                    approver (D9); single-use nonce used up under a lock; records "approved R"
   v
[PC publish task]  re-runs readiness on fresh data AT publish time; if anything changed from R -> revoke, mark
                   "re-approval needed", new Email 2; else publish private -> live via the UK route (shared rate
                   limiter), run post_publish.sh (its legacy-price clear skips listings with the TikTok marker),
                   re-apply the adapter's price, then read back the PUBLIC page: price, stock and the page gate
   v
[All pass -> confirmation email + Publication = LIVE]
[Any fail or timeout -> set the product back to private, Publication = unpublished: <why>, alert email; no retry
                        without a new approval]
```

**Why a PC task builds and publishes, and the sheet does not:** the page pipeline, store credentials, the UK route and
the page gate all live on this PC. Store keys in Apps Script would widen the secret surface. The sheet finds products,
tracks them, sends the emails and records approvals. The PC builds pages, checks them and publishes. They hand over
through rows on the sheet, which the PC reads with the Sheets API.

**Approval works in two separate steps.** The click records an approval for one exact revision. The publish task trusts
nothing until it has re-checked that revision on fresh data. If the offer, stock, price, compliance or page content
changed, the approval is void.

## 4. The two new tabs

### 4.1 `TikTok Suppliers`: one row per market + product + supplier candidate

Key: **Market | Product ID | Candidate ID**. The candidate ID is the source plus the supplier offer ID.

| Column | Meaning |
|---|---|
| Market | UK / DE / US. Part of the key; markets never share rows or rules. |
| Product ID | TikTok product ID |
| Candidate ID | Source + supplier offer ID (for example CJ:offer id, WEB:listing URL hash) |
| Product | Title (shortened), link to the TikTok listing |
| Sold (30 days) / Sold | Copied from the market tab when the row is created |
| Identity | ASIN / EAN when one was verified, else "unbranded" |
| Rank | 1 = best candidate for this market and product |
| Supplier, Source, Supplier location, Supplier link | Who, which route (Our suppliers / platform name / Web region), country, listing |
| Supplier price, MOQ, Stock, Offer checked (UTC) | Price + currency (+ price break), minimum order, units ("unknown" for web-only), time of the last fresh read |
| Tracking within 48 h / Dispute policy / Duty included (DDP) / Importer for this market | The sourcing index's four checks, plus who imports |
| Why we trust it | Same wording rules as Find Supplier (no internal names, no costs we pay) |
| **Account** | `none` -> `sign-up requested` -> `signed up` (sales dropdown or a passing API key test) / `rejected` |
| **Offer** | `unknown` / `fresh` (price > 0, stock >= MOQ, checked within the limit) / `stale` / `short` (stock < MOQ) / `gone` |
| **Compliance** | `allowed` / `documents needed: <which>` / `documents verified (owner, expiry)` / `excluded: <why>` |
| **Page** | `not built` / `queued` / `private draft (revision R)` / `build failed: <why>` |
| **Page QA** | `not run` / `pass (revision R)` / `fail: <defects>` |
| **Approval** | `not requested` / `requested (revision R, expires)` / `approved (revision R, by, at)` / `revoked: <why>` |
| **Publication** | `private` / `LIVE (at, link)` / `unpublished: <why>` |
| Stage | Read-only summary derived from the seven columns above, for sorting |
| Notes | Free text for the sales team |

Each state column changes on its own, so a late sign-up can never overwrite a page-QA result. The Stage column is
always recomputed from them and never edited by hand.

### 4.2 `TikTok Suppliers API`: live offers from platforms with an API, plus the platform list

- **Block A, platforms (one row per platform):**
  - public platform name and website
  - sign-up state and API state (none / requested / key received / tested OK / failing)
  - last test (UTC) and notes

  Key names, key locations and cost models are **not** kept on this tab. They live in Script Properties and in this
  plan's docs.
- **Block B, live offers (one row per market + product + candidate):**
  - the same key as 4.1
  - platform, supplier SKU, supplier name, warehouse
  - price, currency, MOQ, stock
  - shipping to the market, delivery days
  - checked (UTC)

  A headless trigger refreshes Block B. Its rows set the Offer column in 4.1.

*(Assumed split: the founder said both tabs hold product ID, supplier, location, price and stock. The plan reads
"TikTok Suppliers" as every candidate found by any route, and "TikTok Suppliers API" as live, API-backed data.
Confirm with D8.)*

## 5. Phases

Each phase ends with:
- a PR, with Codex QA under the two-round rule
- a live check on the sheet or store with evidence on disk
- an entry in the task code log and the global change log

| Phase | Builds | Done when |
|---|---|---|
| **P0 Decisions + keys** | Founder answers D1-D9. The founder signs up with the platforms and the keys go into Script Properties or Credential Manager. Claude checks each platform's API docs and fills Block A. | Every platform row has a tested call or a stated reason it has none. |
| **P1 Tabs + headless batches** | The two tabs (added next to existing cells without overwriting anything, as addUs_ does). New **headless** entry points for each market, separate from the menu items. They use no getUi or dialogs, open the sheet by ID, keep a per-market checkpoint in Document Properties, hold LockService, stay under a 5-minute run budget, back off and retry, and run on triggers owned by the founder's account. Each run continues from the checkpoint. NEW identity step. Compliance pre-check from a per-market rules table (D4). | Two scheduled runs per market each load 10 new products without any dialog. Rows carry the composite key, identity and compliance. Spend stays under the cap (D6). |
| **P2 Supplier match** | (a) The internal lookup, only for products with a verified code. (b) Platform adapters, one per platform as keys arrive (CJ first), searching by keyword and image. (c) A NEW title/image entry point into the Find Supplier routine, run one product per trigger step so it fits the time budget. Ranking reuses Find Supplier's trust rules. | For a live batch of 10: every product has at least one candidate or an explicit "no supplier found". Codex recomputes the ranking from the saved responses. |
| **P3 Outbox + Email 1** | A hidden Outbox tab keyed by type, market, supplier and day. Each message is marked `sending` before MailApp and `sent` after. A row left in `sending` after a crash is **never resent automatically**: it is flagged for a person to check, so mail goes at most once. MailApp's remaining daily quota is checked first; when it is short, the email waits for the next day. One digest per market and supplier per day lists every product that needs that supplier. Sent from the sheet owner's account (D7). | A test digest arrives at sales@envision-connect.com. A rerun the same day sends nothing. An interrupted send is flagged, not repeated. The email holds no internal names or costs. |
| **P4 Page build handoff** | A page queue on the sheet. A PC scheduled task builds a **private** draft per queued product with the Media360 pipeline and the **unbranded page profile** (D2). It writes the draft link and revision R back. Products are held before building, so nothing leaks live (see the stale-payload lesson in `m360-t0t2-build-20261125`). | Ten drafts exist as private products. None is visible to guests (guest scan). The sheet shows each draft's link and revision. |
| **P5 Page QA** | The page gate (on main since PR 413; the Product Page data integrity session owns it) runs on each draft, with an unbranded rule set in place of the brand identity rule: claims match the supplier listing, no invented specs, compliance text present. Verdicts are written back per revision. | All ten have a verdict. Failures list their defects. A seeded bad draft fails (negative control). |
| **P6 Pricing adapter, readiness, Email 2, approval, publish** | (a) A **pricing adapter** for TikTok-sourced listings, keyed by market + candidate. It prices from the selected offer's landed cost with the D3 floor. These listings carry a marker meta field, and the existing Amazon/FMS lanes skip any listing that has it, so they never overwrite these prices. (b) The readiness rule from section 3 (stock >= MOQ, offer fresh within D6's limit; unknown or failed refresh holds). (c) Email 2 through the Outbox, keyed by market, product, candidate and revision. A new link is issued only when the revision changes or the old one expires, at most 3 per revision. (d) The approval web app from section 6. (e) The PC publish task: re-check on fresh data, publish through the shared rate limiter, run `post_publish.sh`, write a receipt. | One real product goes from email to click to LIVE, with a publish receipt. A forwarded link opened by a non-allowlisted account cannot approve. A link scanner's GET approves nothing. A replayed or expired link does nothing. Stock falling below MOQ between click and publish blocks the publish and asks for re-approval. |
| **P7 Keep it true** | The pricing adapter and offer refresh run on a schedule. Stock below MOQ or a stale offer puts the listing back to "Price on enquiry", or unpublishes it (D3). A weekly digest goes to sales. | Stock falling below MOQ at the source changes the live page within one cycle. Legacy lanes never touch these listings. |

**Order and parallel work:** P0 runs now while the founder gets keys. P1 to P3 are sheet-only and run in sequence. P4
and P5 depend on D2; they can start alongside P2 once D2 is decided. P6 needs P3 to P5. P7 follows P6.

## 6. Security and safety rules

- **Keys:** supplier and store keys never go in the sheet, emails, logs, PR text or the repo. Key names live only in
  Script Properties.
- **Approval web app:**
  - **Deployment:** runs as the user who opens it, open to "anyone with a Google account". It records an approval
    only when that user's address is on the approver allowlist (D9) and the user can edit the sheet.
  - **Link:** carries a token, an HMAC over nonce, market, product, candidate, revision, action and expiry. The web
    app also stores each issued token server-side, with its nonce bound to that exact tuple. A token whose nonce is not
    on record for the same tuple is refused. Links last 7
    days and are single use.
  - **Opening the link (GET):** only shows the product, price, stock, MOQ and the page preview. It changes nothing,
    so email link scanners cannot approve.
  - **Approving (POST):** the Approve button sends a POST with a per-page CSRF value. The token's nonce is checked and
    marked used under LockService, so a replay does nothing.
  - **Afterwards:** the approval is bound to one revision. The PC publish task re-checks readiness on fresh data before
    publishing. Any change voids the approval.
- **Approval is required:** no page goes live without an allowlisted approval for its exact revision.
- **Store load:** every job that calls the store through the UK route takes the same PC-side rate limiter. That covers
  pricing lanes, page builds, page QA, publishing and retries. The limiter is a token bucket of at most 150 requests a
  minute (headroom under the firewall's 240), with backoff when the firewall answers.
- **What the sheet user sees:** the product tabs, the two supplier tabs and both emails show no internal system names
  and no costs we pay. They follow a column allowlist, and the existing `cleanMessage_` filter covers message text.
  Spend sits on the Settings rows today. Every editor of a Google Sheet can read every tab, and hiding or protecting a
  tab does not stop that. So before any sales user gets access (D9), P1 moves spend to an owner-only operator
  spreadsheet.
- **Per market:** UK, DE and US keep their own triggers, checkpoints, caps, rows, rules and keys. Nothing is shared.

## 7. Cost per batch of 10 (estimate; check in P1)

- **TikTok load:** about USD 0.10 per page of 10, plus the 30-day source (about USD 0.03-0.4).
- **Find Supplier web fallback:** varies by product; the current spend is recorded on Settings ("Spend Find Supplier").
- **Platform APIs:** mostly free to query once signed up; subscriptions are per platform (see the index).
- **Page build:** the current Media360 cost per page applies; the unbranded profile needs fewer brand-site fetches.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Wrong supplier match for unbranded items (look-alikes) | Match on image as well as title; show the photo side by side on the tab; sales checks before signing up |
| Supplier photos and text used without permission | The unbranded profile uses only content the supplier licenses for resellers, or our own photos; per-supplier flag (D2) |
| Regulated goods published without paperwork | Compliance column per market; documents verified with owner and expiry before readiness; excluded categories until D4 allows them |
| Emails sent twice or too many emails | Outbox with at-most-once sending; one digest per market and supplier per day |
| Stale price or stock after approval | Approval bound to a revision; publish-time re-check; P7 refresh |
| Too many requests to the store | Shared rate limiter across all store jobs |
| TikTok source outage | The existing plan B sources (main + backup) |

## 9. Founder decisions (all accepted as recommended, 2026-11-27)

| ID | Question | Claude's recommendation |
|---|---|---|
| **D1** | Which TikTok markets feed envision-connect.com? It sells B2B in the UK. | UK first. DE only once an EU route and importer are agreed. US stays research-only. |
| **D2** | Unbranded page standard: may pages use the supplier's photos and text (where the supplier allows resale use)? | Yes, with a per-supplier permission flag. Otherwise unbranded pages cannot be built. |
| **D3** | Price rule for products without an Amazon price | **Computed** with the same net-margin function as Set Prices: VAT-inclusive sale price, minus outbound delivery, minus 8% of the VAT-inclusive sale, minus landed cost. Every amount is converted to GBP at that day's rate first, and a foreign TikTok price is converted and put on the same VAT basis before any comparison. **Floor:** landed cost (unit + freight + duty + import VAT per the existing rule + 3% FX buffer) plus the existing 8% of sale, plus a minimum margin that reaches GBP 250 net at the MOQ. **Then:** 10% below the TikTok price when that is above the floor. **Otherwise:** hold on "Price on enquiry". |
| **D4** | Regulated categories (cosmetics, skincare, electricals, toys) | Exclude them at first. Allow a category per market once its documents route has a named owner. |
| **D5** | Who confirms "signed up"? | Sales sets the Account dropdown. An API key that passes a test call also counts. |
| **D6** | Batch cadence, spend cap and offer freshness limit per market | UK: 1 batch of 10 per day, cap USD 5/day for all paid calls, offers older than 24 h count as stale. |
| **D7** | Sender account for the two emails | The sheet owner's Google account (MailApp), with reply-to sales@. |
| **D8** | Is the split between the two tabs in 4.1/4.2 right? | As written. |
| **D9** | Who may approve going live? sales@envision-connect.com is not a Google account, and the approval web app needs one. | Create a Google account on the sales@ address (or use named staff accounts), give it edit access to the sheet, and put it on the allowlist with the founder. |

## 10. What the founder can do now

- Sign up with the platforms in this order and get API keys:
  1. CJdropshipping
  2. BigBuy
  3. AliExpress Open Platform (dropshipping API)
  4. DHGate
  5. Avasam
  6. Syncee
  7. Spocket
- Put each key in Credential Manager or tell Claude where it is. Do not paste keys into chat or the sheet.
