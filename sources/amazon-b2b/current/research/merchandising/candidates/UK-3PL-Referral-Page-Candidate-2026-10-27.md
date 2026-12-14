> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Candidate: UK 3PL referral page (partner warehouses), 2026-10-27

The founder asked, 2026-10-27: "Add a UK 3PL referral page (no custody, partner-warehouse referral under rule 6) as a
candidate: outline the page, the referral model and what we need from a partner warehouse."

**Status:** CANDIDATE. Nothing is built or published. Open founder decisions are at the end.

**Fee model decided, 2026-10-27.** The founder chose model B: "Use model B instead: a one-off fee per seller who
becomes a paying client of the warehouse." §3 now carries model B's terms; model A (a fee per accepted introduction)
is kept only as the option not taken. The founder then asked for the amount to be evaluated ("evaluate yourself and
figure it out"). A flat £250 failed that review, so the fee is now banded by order volume, £50-£1,000 (§3).
Codex then QA'd the fee work (FAIL: 7 P1, 7 P2, 1 P3). The confirmed findings are fixed. The bands no longer overlap
(0-99 / 100-499 / 500-1,999 / 2,000+), and the fee now falls due after two paid billing months. See the QA note at the
end of §3.

**In one paragraph.**
- **What it is.** A free page on yousell.online where a seller describes their fulfilment needs and is introduced to
  up to three vetted UK partner warehouses. The warehouses quote the seller directly, and the seller contracts with
  the warehouse.
- **No custody.** We never hold stock, take payment for fulfilment, or set the warehouse's prices.
- **How we are paid.** A warehouse pays us a one-off fee only when a seller we introduced becomes its paying client,
  meaning the seller has paid its first two months of invoices. The fee is £50-£1,000 plus VAT, set by the seller's
  orders-a-month band. It is the same for every partner, so we gain nothing by steering a seller to one partner over
  another.

## 1. Why it earns a place (demand)

From the demand matrix ([E5 plan demand matrix 2026-10-27.md](../reports/E5%20plan%20demand%20matrix%202026-10-27.md)),
UK, DataForSEO Labs, with the e-commerce context rule applied:

| Measure | Value |
|---|---|
| Service-seeking searches a month (P-weighted) | 361 |
| Topic searches a month (e-commerce fulfilment, prep centres; P-weighted) | 3,819 |
| Expected leads a month from organic search (low / mid / high) | 1.0 / 1.7 / 4.0 |
| Demand-matrix verdict | KEEP (rank 11 of 38) |

- **The lead scenarios** use the same assumptions as the matrix. The mid case is the 18.17% average click-through
  for positions 1-3 times a 2.6% conversion rate. The low case uses position 3 only (11%). The high case uses a
  6.1% conversion rate.
- **Correction.** An earlier version said 5,025 searches and about 24 orders a month. That counted generic freight
  logistics searches, and has been withdrawn.

**Target searches for the page** (UK monthly volume; CPC converted from USD at 0.7503):

| Search | Volume | CPC | Intent |
|---|---|---|---|
| fulfilment ecommerce | 2,900 | £10.21 | topic |
| ecommerce fulfilment uk | 170 | £22.07 | topic |
| ecommerce fulfilment services | 110 | £26.52 | service-seeking |
| ecommerce fulfilment services uk | 70 | - | service-seeking |
| fulfilment services shopify | 70 | £83.28 | service-seeking |
| ecommerce fulfilment companies / company / providers | 20 each | - | service-seeking |
| fba prep centre uk | 40 | £5.89 | topic |
| prep centre uk | 50 | £6.37 | topic |

**What the CPCs tell us.** Warehouses already pay £6-£83 for a single click on these searches. At the 2.6%
conversion rate the matrix uses, one enquiry through their own ads costs them about £393 at £10.21 a click and £849
at £22.07, and that enquiry is not yet a client. Our two smaller fees (£50 and £300) cost less than one such
enquiry. The two larger ones (£900 and £1,000) cost more, but are paid only for a client that has paid two months of
invoices. Whether partners accept the larger fees is untested until onboarding.

**Direct revenue is small.** About 1-4 search leads a month, plus any route-plan buyers who choose a 3PL (§3), gives
roughly £110-£852 a month ex VAT at the band fees, on an assumed sign rate and band mix. The case for the page is that:
- it passes the demand gate;
- it is the rule-6 exit for fulfilment route plan buyers;
- it is automated (delivery class A).

## 2. The page

**URL and title.**
- URL: `yousell.online/fulfilment-warehouse-uk/`.
- Title: "Find a UK fulfilment warehouse (3PL) for Amazon, eBay, TikTok Shop and Shopify".
- Delivery class A: matching is automated and a person spot-checks it.
- EDMC: `offer_type` = quote-only. Services slot ordering follows the class-A gate in contract t2x-edmc/1.0.

**Sections, in order:**

1. **Hero.** One line on what it does: "Tell us what you sell and how much you ship. We introduce up to three vetted
   UK warehouses, and they quote you directly." Free for sellers.
2. **Disclosure,** visible above the form: "If you become a paying client of one of our partner warehouses, that
   warehouse pays us a one-off fee of £50 to £1,000 plus VAT once you have paid its first two months of invoices. The
   fee is set only by the orders-a-month band you choose below. Every partner pays the same fee, and we are paid
   nothing if you choose none of them. We don't store goods, and you contract with the warehouse, not with us."
   - It is intended to address the commercial-transparency duties in the Business Protection from Misleading
     Marketing Regulations 2008 and the CAP Code rule that marketing must be obviously identifiable. That is subject
     to legal review of the final page and its placement.
   - It also tells the seller plainly that we gain when they sign, which is the conflict model B creates.
3. **How it works, in three steps:**
   - you describe your needs (about 2 minutes);
   - we send an anonymous profile to partners whose declared capabilities fit, and email you the names of those that
     accept, within 2 working days;
   - you confirm, we send your details, and each partner quotes you directly. You choose one, or none.
4. **The form.**

   | Field | Asks for |
   |---|---|
   | Sales channels | Amazon FBA prep, Amazon FBM, eBay, TikTok Shop, Shopify, other |
   | Orders a month | 0-99, 100-499, 500-1,999, 2,000+ (disjoint; the band sets the fee) |
   | SKUs | count |
   | Typical size and weight | size band |
   | Storage | shelf, pallet, both |
   | Special handling | batteries or hazmat, food, cosmetics, fragile, oversize, none |
   | Start date | date |
   | Region preference | any, Midlands, North, South, Scotland |
   | Seller location | UK established, or outside the UK (this triggers the FHDDS check, §4) |
   | Contact | name and email |

   - **The consent box** is unticked: "Email me the names of matched partner warehouses first. Nothing is sent to a
     warehouse until I confirm."
   - The seller's confirmation, by reply to that email, is the second step. Partners are named only after they
     accept, and nothing is sent without the confirmation.
   - Under the box, one line: "We'll email you once at 30 days and once at 90 days to ask whether you chose a
     warehouse." These two check-ins are how we confirm wins (§3). They ask only what happened, carry no marketing,
     and the seller can opt out with one click.
   - A short privacy notice under the form covers how we use the details:
     - matching;
     - sharing with the named partners after confirmation;
     - the check-ins;
     - fee verification with partners;
     - keeping the record for 24 months.

     It links the privacy policy (§3, "Data").
5. **What we check every partner for.** A plain list taken from §4: insurance, FHDDS registration where needed,
   published liability terms, marketplace capability, references, and an annual re-check.
6. **Before you choose a warehouse.** A cross-sell to the Fulfilment route plan (£79): compare FBA, FBM, 3PL and
   TikTok FBT costs for up to 20 SKUs. The free first profit passport is offered too.
7. **Typical costs.**
   - Only once there are at least 3 partner rate cards on file: a dated range for pick-and-pack per order, storage
     per pallet per week and returns.
   - Each figure is labelled as the partners' published price, not ours.
   - Until then the section is left out, so the page never shows an invented range.
8. **FAQ:**

   | Question | Answer |
   |---|---|
   | Do you store my stock? | No. |
   | Who do I contract with? | The warehouse, on its own terms. |
   | Is it free? | Yes. If you become a partner's paying client, that warehouse pays us a one-off fee, the same for every partner: £50 (0-99 orders a month), £300 (100-499), £900 (500-1,999) or £1,000 (2,000+), plus VAT, once you have paid its first two months of invoices. |
   | What if something goes wrong? | The warehouse's contract and insurance apply. We don't guarantee the service. |
   | I'm outside the UK, can I use this? | Yes. We only match you to partners registered under HMRC's Fulfilment House Due Diligence Scheme. |
   | Can you prep for Amazon FBA? | We match you to partners who declare FBA prep capability. |
9. **Structured data (JSON-LD):**
   - a `Service` (provider: us; areaServed: GB; an offer at price 0 for sellers);
   - a `FAQPage`;
   - no `AggregateRating` until real, verifiable reviews exist.

**What the page must never do:**
- rank partners as "best", or promise a price, a saving or a service level;
- imply Amazon, eBay or TikTok endorsement (the independence disclaimer applies, as on every E5 page);
- send lead data to a partner without the consent box;
- push a seller to sign. The 30- and 90-day check-ins only ask what happened.

**It keeps all eight least-strings rules:**
- rules 1 and 8: free, a single £0 price;
- rule 2: nothing renews;
- rule 3: a fixed deliverable, up to three introductions;
- rule 4: no outcome promise;
- rule 5: no money, stock or passwords held;
- rule 6: no custody;
- rule 7: no bundle.

## 3. The referral model

**Market evidence** (dated, and terms change; confirm with each provider):

| Programme | Terms | Source |
|---|---|---|
| fulfilmentcrowd (UK 3PL), partner referral scheme | 1% of a referred client's revenue for its first 52 weekly billing cycles, capped at £5,000 per client; the terms ran to 31 Mar 2023 | [fulfilmentcrowd terms PDF](https://www.fulfilmentcrowd.com/hubfs/2022%20Website/pages/partner%20page/Partner%20Referral%20Scheme%202022%20t%26cS.pdf) |
| DHL Fulfilment Network (UK), referral programme | DHL Supply Chain UK employees earn "up to £1,000 for each successful referral" that becomes a customer; page checked in a browser 2026-10-27 | [DHL referral programme](https://www.dhl.com/gb-en/microsites/supply-chain/fulfillment-network/referral-program.html) |
| Fulfill.com (US matchmaker), Performance Plan | network fee + $50-$500 per introduction + commission on closed business; free for brands | [Fulfill.com for 3PLs](https://www.fulfill.com/for-3pls) |
| 3PL Hub (directory) | listing fee, no commissions. Its claim about other matchmakers' commission rates was seen only in a search summary and is not used | [3PL Hub FAQ](https://www.3plhub.co/resources/faq) |
| Racklify | subscription and ads only; no referral fees | [Racklify announcement](https://racklify.com/news/racklify-launches-new-website-transform) |

**Options for us:**

| Model | How it works | Strings on us | Verdict |
|---|---|---|---|
| A. Flat fee per accepted introduction | the partner accepts or declines each matched lead within 2 working days; each acceptance is billable | none after the introduction; no tracking of the partner's billing | not taken |
| B. One-off fee per won client | a fixed fee once an introduced seller has paid the partner's invoices for its first two billing months | we depend on the partner reporting wins, so we need a light way to confirm them | **chosen by the founder, 2026-10-27** |
| C. Revenue share | a % of the client's fulfilment invoices for 12 months or more | monthly reconciliation, audits, disputes | rejected (least strings) |

**Model B terms:**
- **Fee.** One-off, for each introduced seller who becomes the partner's paying client. It is set by the
  orders-a-month band the seller picks on the form, plus VAT at the applicable rate (20% today). A partner may
  reclaim that VAT, subject to its own VAT position; for example, a partner on the Flat Rate Scheme generally can't.

  | Orders a month (form band) | Fee + VAT | Invoice with VAT at 20% |
  |---|---|---|
  | 0-99 | £50 | £60 |
  | 100-499 | £300 | £360 |
  | 500-1,999 | £900 | £1,080 |
  | 2,000+ | £1,000 | £1,200 |

  The founder asked on 2026-10-27 for the amount to be evaluated ("evaluate yourself and figure it out"). The
  working follows. Codex QA'd it the same day; the note at the end of this section lists what changed.
- **When it falls due.** Once the introduced seller has paid the partner's invoices for its first two billing
  months of storage or fulfilment. A quote, a trial, an unpaid invoice or a client who leaves after one month doesn't
  trigger it. Once it falls due there is no refund or clawback.
  - This changed after Codex QA: with a "first paid invoice" trigger, a 2,000-order client that left after one month
    would have paid the partner about £4,000, making the £1,000 fee 25% of it.
- **Why not the flat £250 first proposed.** A self-review found four faults:
  - **Client value varies about 30 times across the form's bands.** At the bands' proxy volumes, pick-and-pack
    billing runs from about £1,600 to £48,000 a year. One flat fee can't fit both ends.
  - **For the smallest band, £250 is 16% of that first-year billing.** fulfilmentcrowd paid 1%. Partners would
    decline the smallest leads, which are likely the most common.
  - **For the largest band it is 0.5%,** below every precedent found, so most of a large client's value to a
    partner goes unpriced.
  - **Its three supports were weak.**
    - DHL's £1,000 is the ceiling of an employee scheme.
    - The enquiry cost shows affordability, not the right level.
    - The model A comparison rested on two different unsourced assumptions.
- **How the bands were set** (generated by
  [e5_3pl_referral_fee.py](../pricing/e5_3pl_referral_fee.py)):
  - **Client value is illustrative, not a floor.** It is the first-year pick-and-pack billing at each band's proxy
    volume: the midpoint of a closed band, or the lower bound of 2,000+. The rates are Eightx's
    [UK Fulfilment Cost Index](https://eightx.co/blog/uk-fulfilment-cost-index-2026), refreshed 1 June 2026:
    £2.25-£3.00 an order under 1,000 orders a month, £1.75-£2.25 at 1,000-10,000. Storage and carriage are left
    out. A seller at the bottom of its band bills less.
  - **Share.** 3% of the mid billing, rounded to the nearest £50. 3% is a proposed pilot share, not a derived one.
    For comparison, fulfilmentcrowd paid 1% of first-year billing for a plain referral. The first partners test it.
  - **Cap.** £1,000, a proposed limit at the ceiling of DHL's UK employee scheme.
  - **Against the partner's own ads.** £50 and £300 cost less than one paid enquiry (about £393-£849, §1); £900 and
    £1,000 cost more than one.
  - **Against what the partner has billed when the fee falls due.** The fee is 14%-22% of two months' billing at
    the band's proxy volume and the low rate, and 2%-3% of first-year billing.
  - **Against gross profit.** At hypothetical margins of 12.7%-41%, the fee is 5%-25% of first-year gross profit.
    The margin sources are weak: one e-commerce 3PL's sale listing for 2023-25, and an all-segment 3PL industry
    figure for 2020.

| Orders a month (form band) | Proxy volume | Pick and pack per order | Illustrative first-year billing at proxy volume | 3% of mid billing | Fee + VAT | With VAT at 20% | Fee as % of first-year billing | Billing when the fee falls due (2 months, low rate) | Fee as % of that | Flat £250 as % of first-year billing | Fee as % of first-year gross profit (hypothetical margins) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-99 | 50 | £2.25-£3.00 | £1,350-£1,800 (mid £1,575) | £47 | **£50** | £60 | 3.2% | £225 | 22.2% | 15.9% | 8%-25% |
| 100-499 | 300 | £2.25-£3.00 | £8,100-£10,800 (mid £9,450) | £284 | **£300** | £360 | 3.2% | £1,350 | 22.2% | 2.6% | 8%-25% |
| 500-1,999 | 1,250 | £1.75-£2.25 | £26,250-£33,750 (mid £30,000) | £900 | **£900** | £1,080 | 3.0% | £4,375 | 20.6% | 0.8% | 7%-24% |
| 2,000+ | 2,000 | £1.75-£2.25 | £42,000-£54,000 (mid £48,000) | £1,440 | **£1,000** | £1,200 | 2.1% | £7,000 | 14.3% | 0.5% | 5%-16% |

- **The band is fixed when the partner accepts.**
  - We first send a partner an anonymous profile of the lead: the band and its fee, channels, volumes, handling and
    region, with no contact details.
  - The partner accepts or rejects within 2 working days.
  - A partner that rejects never receives the seller's details and owes nothing for that lead.
  - A partner that accepts has agreed that band and fee, with no later adjustment either way.
- **The seller confirms before anything is sent.** We email the seller the names of the partners that accepted. Only
  after the seller confirms do we send its details to them.
- **One fee table for everyone.** The fee depends only on the band the seller chose, never on the partner, so we
  gain nothing by steering a seller to one partner over another. The table is published on the page (§2).
- **Introductions.** At most 3 partners per lead.
  - A partner owes the fee only once the seller has paid that partner's own invoices for two billing months.
  - If a seller splits its goods between two partners, each owes the fee once its own trigger is met.
- **Attribution window.** 12 months from the day a partner receives the seller's details. A partner that received
  them and makes the seller a paying client within those 12 months owes the fee, including one that lost the first
  quote.
- **Existing relationships.** No fee if, within 5 working days of receiving the details, the partner shows that the
  seller was already its client or had asked it for a quote in the previous 6 months.
- **How wins are confirmed** (the strings model B adds, kept light):
  - **Partner status report, monthly.** One line per open introduction: quoted; won, with the dates of the first two
    paid invoices; lost; or no reply. It is a short web form, with no access to the partner's books.
  - **Seller check-ins at 30 and 90 days** (§2). These ask whether the seller chose a warehouse and which one, so we
    have a check that does not depend on the partner.
  - **If the two disagree,** we ask the partner to confirm in writing. A confirmed unreported win is invoiced at the
    normal fee, with no penalty, and the partner is removed from matching.
  - **Warranty.** The partner agreement includes a warranty that the status reports are accurate, and a duty to say
    on request whether a named introduced seller is a paying client.
- **Data.** The lead record and the partners' status reports are personal data about the seller. To be confirmed in
  the legal review:
  - **Privacy notice.** A notice at the form covers matching, sharing with the named partners after confirmation, the
    check-ins and fee verification.
  - **Lawful bases.** Matching and introductions are steps taken at the seller's request. The check-ins and fee
    verification rest on legitimate interests, with a one-click opt-out from check-ins.
  - **Retention.** The record is kept for 24 months after the introduction: the 12-month window plus invoicing and
    disputes. It is then deleted. A request to delete it sooner is honoured where no fee is in dispute.
  - **Partners as controllers.** Each partner becomes a controller of the seller details it receives, under its own
    privacy notice.
- **Billing.** We invoice when a win is reported or confirmed, payable in 30 days.
- **No exclusivity, minimum or listing fee** on either side. Either side may end the agreement with 30 days'
  notice. Introductions made before the end stay billable for their 12-month window.
- **Records.** We keep a lead record in the DM CRM, using the existing workspace tenancy rather than a new
  database. It holds:
  - lead ID and partners sent;
  - accept/reject, with timestamps, and the seller's confirmation;
  - monthly status per partner;
  - the seller check-in answers;
  - the dates of the first two paid invoices, and our invoice number.

**Unit economics:**
- Revenue a month, ex VAT = leads × share of leads that become a partner's paying client × average fee.
  - This assumes one fee-bearing partner per converted seller. A seller that splits its goods across partners adds
    fees.
- **Two assumptions**, both to be replaced by measured CRM rates after 6 months:
  - **Share of leads that sign:** 30% / 45% / 60% (low / mid / high). No published introduction-to-client rate was
    found; Fulfill.com's 96% is a renewal rate, not a signing rate.
  - **Band mix of won clients:** 40% / 35% / 20% / 5% from the smallest band to the largest. That gives an average
    fee of £355.
- **Revenue.** At the matrix's 1.03 / 1.70 / 4.00 search leads a month, that is **£110 / £272 / £852 a month ex
  VAT**, before route-plan and dropship/wholesale cross-traffic.
  - The flat £250 would have given £77 / £191 / £600.
  - The conditional extremes, with one partner per seller, are £15 a month (only the smallest band, low case) and
    £2,400 a month (only the largest, high case).

| Scenario | Leads a month (matrix) | Share that sign (assumed) | Won clients a month | Revenue a month ex VAT, band fees | Revenue a month ex VAT, flat £250 |
|---|---|---|---|---|---|
| low | 1.03 | 30% | 0.31 | £110 | £77 |
| mid | 1.70 | 45% | 0.77 | £272 | £191 |
| high | 4.00 | 60% | 2.40 | £852 | £600 |

- **Fees arrive later than under model A.** A fee falls due after two paid billing months, so expect revenue from
  month 3 or 4 after launch.
- **Costs:**
  - partner onboarding, estimated at about 2 hours per partner, one-off;
  - a spot-check of matches;
  - about 10 minutes a month per disagreement between a partner report and a seller check-in.

**Codex QA, 2026-10-27** ([verdict](../../../qa/e5-3pl-fee-codex-20261027/VERDICT.md)): FAIL, 7 P1 / 7 P2 / 1 P3.
- **Controller-verified and fixed:**
  - F01: the enquiry comparison;
  - F02: overlapping bands;
  - F03: the "floor" wording and the short-tenure risk (the trigger moved to two paid billing months);
  - F05: the FHDDS test;
  - F06: data use;
  - F07: VAT recovery;
  - F08-F14: all seven P2s;
  - F15: the generated tables are now embedded unindented, byte for byte.
- **Rejected: F04.** Codex could not load the cited DHL URL and read a different affiliate page. Opened in a browser
  on 2026-10-27, the cited UK page says DHL Supply Chain UK employees earn "up to £1,000 for each successful
  referral". The cap is now worded as a proposed limit at that ceiling.

## 4. What we need from a partner warehouse

**A. Legal and compliance** (evidence collected at onboarding, re-checked every year):

1. **Company.** An active Companies House record, the trading address of every site, VAT registration, and at least
   2 years trading or 2 client references.
2. **FHDDS.** HMRC approval under the Fulfilment House Due Diligence Scheme, with its number, where the law requires
   it ([GOV.UK guidance](https://www.gov.uk/guidance/fulfilment-house-due-diligence-scheme)). It is required when the
   partner stores goods that:
   - were imported from outside the UK;
   - are owned by, or stored for, someone established outside the UK;
   - are offered for sale and have not been sold in the UK before.

   There is a Northern Ireland exception for goods stored there for sellers established in the EU and Great Britain
   only.
   - HMRC says it is a criminal offence to trade before the application has been approved.
   - **Our own routing rule, stricter than the law:** a seller based outside the UK is matched only to
     FHDDS-approved partners.
3. **Data protection.** Registration with the ICO (the data protection fee), and agreement to our lead-sharing
   terms:
   - the partner uses a seller's details to quote and, if it wins, to serve that seller under its own privacy notice;
   - it reports the lead's status to us for fee verification (§3, "Data");
   - it never resells the details, or adds them to marketing lists, without the seller's own consent.
4. **Insurance,** with policy schedules supplied:
   - employers' liability where the law requires it: at least £5m in Great Britain under the Employers' Liability
     (Compulsory Insurance) Act 1969 and its 1998 Regulations. Northern Ireland has its own equivalent law. Exemptions
     exist, so a partner relying on one tells us which;
   - public liability;
   - goods in custody / warehouse legal liability, with the cover limit stated.
5. **Liability terms stated up front.**
   - The partner tells us its standard terms and liability limit. If it uses the UK Warehousing Association
     conditions, their default is £100 per tonne unless the customer declares a higher value and pays for the cover
     ([summary of the UKWA conditions](https://warehousenews.co.uk/2024/04/gold-standard-protection-for-warehouse-keepers/)).
   - The page tells sellers to check this before signing.
6. **Category licences, where relevant:**
   - food: local-authority food business registration;
   - alcohol: AWRS where it applies;
   - batteries and dangerous goods: trained dangerous-goods handling and storage.

   Otherwise the partner declares that it declines those goods.

**B. Operational capability** (declared in a profile we match against):

7. **Channels and integrations.** Amazon (FBA prep and FBM), eBay, TikTok Shop and Shopify, and which are native
   integrations versus CSV.
8. **FBA prep.** Labelling and bagging to Amazon's current prep and labelling requirements, and carton and pallet
   labelling for FBA inbound.
9. **Service levels.**
   - same-day dispatch cut-off time;
   - stated pick accuracy and how it is measured;
   - returns processing time;
   - stock reporting (a portal or daily file).
10. **Storage and limits.** Shelf, pallet, cold or hazmat; minimum and maximum order volumes; SKU limits; onboarding
    lead time.
11. **Carriers.** Which UK carriers the partner uses, and whether the seller can use its own accounts.

**C. Commercial and conduct:**

12. **Rate card.** A published rate card, or a written quote within 2 working days of accepting an introduction.
    Minimum monthly spend, set-up fees and contract length are disclosed in that quote.
13. **No misuse of the listing.** The partner doesn't present itself as endorsed or certified by us beyond "a listed
    partner", and doesn't use our name in its advertising without written approval.
14. **Complaints and reporting.** A named contact, who also files the monthly status report on each introduction
    (§3). Two upheld seller complaints in 12 months, a confirmed unreported win, or any lapse in insurance or FHDDS
    removes the partner from matching.
15. **Coverage target.** 3-5 partners at launch: at least one each in the Midlands, the North and the South, at
    least one FHDDS-registered for overseas sellers, and at least one taking pallets plus FBA prep.

## 5. How it connects to what exists

- **Fulfilment route plan (M37, KEEP, £79).** When the plan recommends a 3PL route, its report links to this page,
  with the lead form pre-filled from the plan's SKU sizes and volumes.
- **Dropship and wholesale set-ups and blocks.** Their pages carry a "need a warehouse?" link.
- **Rule 6 and the dropped 3PL rate card.** The referral page *replaces* the rate card, which stays BLOCKED. We
  never quote £/order prices of our own.
- **Demand matrix.** The page is plan `3pl_referral` in `research/merchandising/pricing/e5_plan_catalogue.py`, ranked
  on the same e-commerce 3PL demand as the dropped rate card.

## 6. Open founder decisions

- **D1 fee.** Closed on 2026-10-27. The founder chose model B, then delegated the amount ("evaluate yourself and
  figure it out"). The fee is banded at £50 / £300 / £900 / £1,000 + VAT (§3). The founder can still override it.
- **D2 partner sourcing.** Who approaches warehouses. The checklist above is the onboarding pack.
- **D3 launch threshold.** Publish once 3 partners have passed onboarding (recommended), or start with 1.

## 7. Limitations

- **Programme terms change.** The fulfilmentcrowd terms are dated (they ran to March 2023). The DHL scheme is for
  employees. Fulfill.com is US-based.
- **Lead estimates assume pre-AI-Overview click-through** and a median conversion rate. Matching forms may convert
  differently.
- **The FHDDS register lookup was not tested here.** Each partner's number must be checked against HMRC's current
  register at onboarding.
- **Model B depends on partners reporting wins.** The seller check-ins give a cross-check, but a seller who doesn't
  reply leaves only the partner's word. The first 6 months of records will show how often the two disagree.
- **Assumed, not sourced (§3):**
  - the 3% share;
  - the 30% / 45% / 60% sign rate;
  - the band mix;
  - the gross margins.

  Partner acceptance of the £900 and £1,000 fees is untested until onboarding.
- **The fee bands rest on one vendor-published price index** (Eightx, June 2026). Partner rate cards collected at
  onboarding should replace it. Re-run `e5_3pl_referral_fee.py` with those rates and re-band if any fee moves by
  more than one £50 step.
- **The band is declared by the seller.** An aspirational seller may pick a higher band than it ships. A partner sees
  the band and fee in the anonymous profile and can reject the lead before receiving any details, owing nothing.
- **Partner minimums.** Many warehouses set minimum monthly volumes or spend. The smallest band may rarely convert,
  which pushes revenue toward the low case.
- **Legal points should be reviewed before launch:**
  - insurance minimums and UKWA terms;
  - the disclosure wording and its placement;
  - the partner agreement's trigger, warranty and attribution clauses;
  - the privacy notice, lawful bases and retention.
