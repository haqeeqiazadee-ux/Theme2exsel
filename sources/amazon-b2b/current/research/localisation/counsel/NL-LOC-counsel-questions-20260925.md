> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Questions for Dutch counsel — exsel.shop B2B webshop (four rulings)

**Prepared:** 2026-09-25 · **For:** Dutch e-commerce counsel (e.g. ICTRecht) · **From:** [FOUNDER: seller of record, see Appendix A1]
**Purpose:** to get four rulings in one sitting, before we build the Dutch storefront. For each question we set out the facts, our proposed position, what we will do on a yes or a no, and what we relied on.
**Labels:** [V] source read live on 2026-09-25; [R] reported (domain knowledge, a snippet, or read earlier and not re-read); [T] a fact about our own systems. Please confirm or correct any load-bearing [R] source. Facts, cookie register and citations: `NL-LOC-counsel-facts-appendix.md`.
**Out of scope:** UK law and US sales tax (other advisers). Tax is asked only as far as it affects what the site shows.

---

## Ruling 1 — B2B-only audience: price display, consumer rights, residual risk, labelling

### Facts
- The founder has decided the shop sells **only to businesses** [T]. Controls (full detail in Appendix A4):
  - an account needs a company name plus a KvK-nummer **or** an EU VAT id; VAT ids are checked in VIES;
  - while VIES is unavailable or a manual review is needed the account is `pending` and its orders are held (no fulfilment, no invoice, payment not captured); pending over 72 hours expires as rejected; every step is logged;
  - sole traders (eenmanszaak) with a KvK-nummer count as businesses; consumers are refused at checkout;
  - footer: "Wij leveren uitsluitend aan zakelijke klanten", plus an easy-to-find identity block;
  - B2B terms (algemene voorwaarden zakelijk) are accepted and recorded per order.
- The seller is VAT-registered in the UK and the Netherlands only [T]. [FOUNDER: whether the seller has a Dutch establishment and KvK registration.]
- **Price presentation by destination** (founder ruling) [T]:
  - NL and GB: price excl. btw with the btw shown separately;
  - every other destination: **one all-inclusive price**;
  - US: its own tax breakdown.

  Our backend decides VAT and reverse charge per order; the site only displays it. Pending accounts see incl.-btw prices, no reverse charge.

### Questions
1a. Are these controls enough to **show prices excl. btw** to Dutch visitors (labelled e.g. "excl. 21% btw")?
1b. Are they enough to exclude consumer rights: the **herroepingsrecht**, the model form, the **herroepingsknop**, and the consumer order-button wording (BW 6:230v)?
1c. **Residual risk.** If a consumer gets through (someone else's KvK-nummer; a sole trader buying privately), what rights does that buyer have, and does good-faith reliance on the controls limit our exposure? Would a Handelsregister lookup before approval, or a business-purpose declaration at checkout, materially reduce the risk?
1d. Is an **unverified KvK-nummer** (no VAT id) acceptable proof of business status, or must we verify it against the Handelsregister?
1e. **Identity block.** If the seller is a non-Dutch company registered for NL VAT but without a KvK registration, what must the identity block contain in place of the KvK-nummer?
1f. **Destinations where we hold no VAT registration** (e.g. a Belgian business ordering from `/nl/`) get one all-inclusive price. What wording is required on product page, basket and invoice: "inclusief btw" when VAT is charged; "btw verlegd" / "Reverse charge" when the VAT id is valid and VAT is 0; any OSS reference? We understand OSS covers only sales to consumers [R] and so should not arise here. Please confirm.
1g. Does showing **all-inclusive prices** on some destinations weaken the B2B-only position, for example by making the shop look aimed at consumers?

### Our proposed position
The controls meet the Ondernemersplein test that ex-btw prices are allowed only where **only businesses can order** [V]. Business buyers have no statutory cooling-off period, so the withdrawal right and button do not apply [V]. We would add a KvK Handelsregister check before approval (1d). We would use one label, "Totaalprijs — geen bijkomende kosten van ons", and show the VAT treatment in the basket: "incl. X% btw", or "btw verlegd" when reverse charge applies. We would never mention OSS.

### If yes / if no
- **Yes:** build the controls as specified, show ex-btw for NL/GB, finalise the wording in 1f, and do not build a withdrawal button.
- **No (controls insufficient):** add the controls counsel names (for example a mandatory Handelsregister check, a business-purpose declaration, blocking eenmanszaken without a VAT id). If counsel says consumer exposure cannot be made acceptable, show incl. btw on all Dutch pages and build the herroepingsknop and consumer terms (strategy §8 "mixed" branch).
- **No on 1g:** show all-inclusive destinations as "excl. btw + btw" too, and ask the founder to revisit the price-presentation ruling.

### Relied on
Ondernemersplein, online verkoop and bedrijfscorrespondentie (BW 6:230b/c; Handelsregisterwet 2007): identity block; ex-btw only where only businesses can order; no statutory withdrawal right for business buyers; herroepingsknop from 25 June 2026 [V]. ACM, prijzen vermelden [V]. Directive (EU) 2023/2673 applies from 19 June 2026; please confirm the Dutch date [R]. BW 6:230v, 6:233-234 [R]. CJEU C-464/01 *Gruber* and C-105/17 *Kamenova* [R]. VAT Directive 2006/112/EC arts. 138, 196, 226; OSS limited to B2C [R].

---

## Ruling 2 — Destination-preference cookie: strictly necessary or consent?

### Facts
- The URL sets the language; nothing else changes it. The visitor may choose a **destination country** separately, which changes only which offer (price, VAT, delivery) is shown [T].
- Once the visitor **explicitly confirms** a country, we set a first-party cookie (`SameSite=Lax`, 180 days) holding a schema version, the **country** and **confirmed_at** only: no language, no IP-derived data, no user id. (The current build also stores language, currency and timezone; these are removed before launch.) [T]
- Before any choice, a one-line suggestion may appear. It is based on the visitor's `Accept-Language` header and a country header from our edge network, and is used for that request only; nothing is stored [T].
- Without the cookie, each page uses the locale's default destination and the country selector is always visible [T].
- Signed-in users keep the preference in their account, server-side [T].
- There are **no analytics or marketing cookies**. The theme makes **no third-party requests** at page load (fonts, scripts and images are self-hosted) [T]. [FOUNDER: the payment provider is not yet chosen and its hosted checkout may set its own cookies.]
- Full cookie register: Appendix A5 (WooCommerce session/cart 48 h; login and nonce; destination preference; session-only banner-dismissed flag; analytics/marketing none).

### Questions
2a. Is a **180-day** destination cookie, set only after an explicit choice, **strictly necessary** for a service the user asked for (Telecommunicatiewet art. 11.7a(3)(b))? Or must it be **session-only** or consent-based?
2b. If 180 days is too long, what retention would you accept (for example 30 or 90 days, renewed on each visit)?
2c. With only the cookies in Appendix A5, do you agree **no cookie banner** is needed? Which information duties remain: a cookie statement, and privacy-statement entries under the AVG?
2d. Does using the edge-network country header for the suggestion, without storing it, need to be disclosed in the privacy statement (privacyverklaring)?
2e. If the payment provider sets its own cookies on its hosted page, does that change 2c?

### Our proposed position
The preference is exempt: set only after the user acts, it stores only the chosen country, is needed to keep showing the offers the user asked for, and is disclosed in the cookie statement with a one-click reset. No banner is needed. The cookie and privacy statements list every entry in A5 and the transient header use (2d).

### If yes / if no
- **Yes:** keep 180 days; publish the cookie and privacy statements; add a card and a consent review before any future cookie is added.
- **No:** make the preference session-only (the no-cookie behaviour already exists), or use the retention counsel names. If consent is required, the cookie is written only after an opt-in where refusing is one click on the same layer. There is still no cookie wall.

### Relied on
Telecommunicatiewet art. 11.7a(3)(b) [V]; whether a 180-day preference qualifies was left to counsel by our audit. AP cookies page: cookie walls prohibited, site usable after refusal [V]. AP: refusal as easy as acceptance, and enforcement since April 2025 [R] (the primary page returned 404/403). Article 29 Working Party Opinion 04/2012 on user-interface customisation cookies [R].

---

## Ruling 3 — Content-gate scope for a B2B-only NL/EU storefront

### Facts
- The theme was built for UK trade selling under the **Digital Markets, Competition and Consumers Act 2024** (Schedule 20) and CMA guidance [T]. It never shows sale badges, struck-through "was" prices, ratings or reviews, best-seller/deal badges, popularity sorting, countdowns or "only N left", or prices without VAT. Every sentence of shop-entered product text passes a deterministic gate. A sentence with price, rating, rank, urgency, scarcity or endorsement wording is **dropped whole**. The lexicon is English only. A frozen test corpus fails the build on any miss [T].
- For NL and GB the founder has ruled that prices show excl. VAT plus VAT (Ruling 1). That conflicts with the theme's VAT-inclusive lock [T].
- Product copy comes from a licensed feed (Icecat), not from us or Amazon [T].

### Questions
3a. For a shop that sells only to businesses, which Dutch and EU rules still apply to the content? Our understanding, which we ask you to confirm or correct:
  - the Wet oneerlijke handelspraktijken (BW 6:193a-193j) protects consumers only;
  - misleading advertising (misleidende reclame, BW 6:194-196) and comparative advertising (BW 6:194a) also protect businesses;
  - the Omnibus 30-day prior-price rule applies only to prices shown to consumers;
  - the Nederlandse Reclame Code and Reclame Code Commissie rulings (for example unqualified delivery promises) may still apply.
3b. Should the gate be:
  - (a) localised per locale, with the same bans and a Dutch/German/French lexicon;
  - (b) disabled outside en-GB;
  - (c) replaced outside en-GB by a narrower **B2B misleading-advertising gate**, for example banning unverifiable superlatives, unqualified delivery promises, and reference prices that were never charged?
3c. Does anything in the UK set (no reviews, no struck-through prices, labelled automated helper) become a **legal requirement** in NL for B2B, or is it only good practice?

### Our proposed position
Option **(c) with the UK bans kept**. en-GB keeps the current gate. Each EU locale keeps the bans that cost nothing (no struck-through prices, ratings, review counts, urgency or scarcity cues), since such claims are hard to substantiate and are what misleading-advertising rules target, plus a translated lexicon and qualified delivery wording ("verwachte levertijd"). The VAT-inclusive-only price rule is dropped for NL, as Ruling 1 allows.

### If yes / if no
- **Yes:** build a per-locale lexicon and corpus; change the price lock so the theme shows whatever presentation the backend returns.
- **Counsel prefers (a):** full localisation, with the same corpus test in each language.
- **Counsel says (b) is enough:** disable the gate outside en-GB, but keep the structural bans (no rating or "was"-price markup) because they are free.

### Relied on
Theme `docs/DMCC-compliance.md` [T]. ACM Leidraad prijsweergave [R] (snippets); Directive 98/6/EC art. 6a (as amended by 2019/2161), Dutch implementation not read [R]. Reclame Code Commissie, Coolblue ruling [R] (snippets). Ondernemersplein: no fake reviews, transparent ranking [V]. BW 6:193a-j, 6:194-196, 6:194a [R].

---

## Ruling 4 — Amazon-derived data: rights, licence, provenance

### Facts
- We obtain Amazon marketplace data in two ways [T]:
  - **Keepa** (paid API): identifiers, prices, Buy Box, sales rank, offers, rating history, titles and images;
  - **Apify** (paid platform running third-party scrapers of Amazon pages).
- Proposed control [T]: we store only an **allowlist**: ASIN, GTIN, brand, MPN and price, rank and availability signals. Titles, bullet points, descriptions and images are **dropped before storage**. Provenance is recorded per row, and a test fails the build if any other field reaches the product tables.
- Customer-facing product copy and images come only from a licensed feed (Icecat) [T].
- Price and rank signals are used **internally** (product selection, own-price research, internal ranking) and never shown on the site [T].
- **Keepa T&C (27 Aug 2026) §18(7):** use "solely for the user's own internal business purposes"; without consent in text form, no making data available to third parties "as part of, or as an input to, any product or service supplied by the user". §18(8): delete stored data within 60 days of termination; derived records may be kept [R] (quoted in our 2026-09-05 research, not re-read).
- **Not read:** Amazon's Conditions of Use and marketplace/API terms (blocked during our 2026-09-25 audit); Apify platform and actor terms. We make no statement about their content.

### Questions
4a. Would republishing **any** Amazon text or media (titles, bullets, descriptions, images) on our store be a copyright (Auteurswet), database-right (Databankenwet) or contractual exposure? Is dropping it before storage the right control?
4b. Is **internal** use of price, rank and availability signals safe under copyright and database right? In particular, is repeated extraction of such signals from Amazon, directly or through Apify, a "substantial part" or "repeated and systematic" extraction (Databankenwet art. 2; Directive 96/9/EC art. 7)?
4c. Absent a database right, can Amazon's terms still restrict this use (CJEU C-30/14 *Ryanair*), and do they bind us when Keepa and Apify, not we, do the retrieval?
4d. Does Keepa §18(7) allow our intended use? Specifically, is our own selling price, set partly from Keepa price signals and then shown to customers, a use "as an input to any product or service supplied by the user"? Should we get Keepa's written consent?
4e. What provenance records should we keep, and for how long?
4f. Are Apify-scraped signals riskier than Keepa's, so that we should stop using Apify for Amazon data?

### Our proposed position
The allowlist removes the copyright and database-right exposure for customer-facing content. Price, rank and availability signals are facts used internally, so exposure is low. Keepa §18(7) allows internal pricing research; we will still ask Keepa to confirm in writing that setting our own prices from its signals is permitted. Per-row provenance (source, retrieval time, provider terms version, allowlist version) is kept while the derived record exists, plus a §18(8) deletion receipt. We lean towards retiring Apify for Amazon pages until its terms are reviewed.

### If yes / if no
- **Yes:** enforce the allowlist before the first ingest, request Keepa's confirmation, and keep the provenance schema.
- **No on 4b or 4c:** restrict Amazon signals (Keepa only, or aggregates) or stop using them.
- **No on 4d:** get Keepa's written consent or stop using Keepa signals in pricing.

### Relied on
Strategy §4.3; audit finding NLQ-012 [T]. Keepa T&C §18(6)-(8) [R]. Amazon terms: not read (blocked). Apify terms: not read. Auteurswet, Databankenwet / Directive 96/9/EC, CJEU C-30/14 *Ryanair v PR Aviation*, C-762/19 *CV-Online Latvia* [R].

---

## What we need back

A short written ruling on Rulings 1-4 (yes / no / conditions); a quote for the Dutch legal pages (B2B terms, privacyverklaring, cookieverklaring, invoice wording); and a flag on any [R] citation that is wrong or out of date.
