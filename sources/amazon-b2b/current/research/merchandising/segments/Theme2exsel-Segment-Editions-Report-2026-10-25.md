# theme2exsel for every market segment: editions fed by the Exsel Dynamic-Merchandising-Connector

Date: 2026-10-25.

What it is based on:
- A read-only survey of all 14 Hostinger websites ([site_survey.py](site_survey.py),
  [site_survey_2026-10-25.json](site_survey_2026-10-25.json)).
- The theme2exsel 1.2.5-dev source.
- The Digital Mindset portfolio rules in the second brain.
- The connector strategy: [../Dynamic-Merchandising-Connector-Strategy-2026-10-25.md](../Dynamic-Merchandising-Connector-Strategy-2026-10-25.md).

The connector is called the **Exsel Dynamic-Merchandising-Connector (EDMC)** from here on, per the founder's
naming of 2026-10-25.

---

## 1. The answer in brief

Build **one certified theme2exsel core with eight editions**, not eight separate themes. Each edition combines two
switchable parts:
- an **offering pack**: what is sold (goods, services, software plans, regulated health);
- a **buyer mode**: who buys and on what terms (consumer, business buyer, reseller, wholesaler/distributor,
  multi-vendor marketplace).

Every edition takes its products, offers and slot decisions from the same EDMC.

| Edition | Offering x buyer | Sites today | State |
|---|---|---|---|
| **E1 Trade** | goods x business buyer (quote first, prices after login) | exsel.shop, envision-connect.com | **exists** (theme2exsel 1.2.5-dev) |
| **E2 Wholesale** | goods x wholesaler/distributor (case packs, tier prices, quick order, credit terms) | fairfieldsdistribution.co.uk, exsel.trade (as positioned) | new buyer mode |
| **E3 Retail** | goods x consumer, with an optional trade account | dev.fairfields.shop / envisionconnect.shop (fairfields.shop when it is back) | new buyer mode |
| **E4 Reseller Supply** | goods x reseller (dropship, white label, product feeds) | yousell.online and sellontiktok.co.uk catalogues; exsel.shop "Dropshipping" page | new buyer mode |
| **E5 Services** | services x business (packages, consultations, bookings, retainers) | itsprime.co.uk, now redirecting to digisel.co.uk; digital-mindset.co service plans; sellonamazon.uk; sellontiktok.co.uk; yousell.online | new offering pack |
| **E6 Platform** | software plans x business (plans, demos, trials) | digital-mindset.co (Exsel.ai iPaaS); later Scraper and Roshni | new offering pack |
| **E7 Marketplace** | goods x many vendors | none live; Dokan is installed on 4 sites | build on decision only |
| **E8 Care** | regulated health x consumer (pharmacy, procedure referrals) | Superdrugs.pk (not on Hostinger) | build on decision only |

Two Hostinger sites need no storefront theme. **itsprime.net**: the Hostinger copy is a PHP CRM application,
and the domain points elsewhere. **portal-itsprime.net**: the "PrimeFlowtics" internal portal.

---

## 2. What the 14 sites actually are

Counts are published records, read 2026-10-25. Orders were counted, never opened.

| Site | Business | What it sells | Buyer | Theme today | Catalogue / orders |
|---|---|---|---|---|---|
| exsel.shop | Exsel trade catalogue, 20+ languages (Polylang) | IT, office and everyday business supplies | trade buyers; quote list; "Dropshipping" page | **theme2exsel** | 7,457 goods / 8 orders |
| exsel.trade | **copy of exsel.shop** (same products and pages) | same | trade buyers | **theme2exsel** | 7,457 / 0 |
| envision-connect.com (folder xtreme-sols.com) | Envision Connect, NL/EUR | computer hardware, networking, printers | trade buyers; prices after login; tier-pricing plugin; "Request a Quote" | **theme2exsel** | 11,750 (8,074 priced) / 4 |
| fairfieldsdistribution.co.uk | Fairfields Wholesale LTD | IT hardware (memory, laptops, networking) | business, ex-VAT prices, basket on | bevesi | 2,451 / 15 |
| fairfieldsdistribution-...hostingersite.com | **copy of the above** | same | same | bevesi-child | 2,451 / 8 |
| dev.fairfields.shop | Fairfields test clone | multi-category: IT, ink, beauty, health, baby, grocery, "Bulk Buy Deals" | VAT-inclusive prices, "Trade account", Dokan, booking plugin | Electro | 6,722 / 8 |
| envisionconnect.shop | **copy of dev.fairfields.shop** (same products, pages, orders) | same | same | Electro | 6,722 / 8 |
| itsprime.co.uk | Prime Ecommerce Solutions; **now redirects to digisel.co.uk** | service plans: Amazon, eBay, dropshipping, company formation, courses, digital marketing; free consultation | sellers and small businesses | webteck | 495 / **582 orders** |
| digital-mindset.co | Digital Mindset (the company); corporate "decision intelligence" home | Exsel.ai iPaaS on the home page; the same agency plan pages as itsprime | business | webteck | 230 / 338 orders, mostly a copy of itsprime's history |
| yousell.online | "TikTok Shop setup and growth experts UK" | services (account creation, 3PL, shop management) plus a product catalogue, "wholesale or private label" | new TikTok sellers | reliable | 15 / 0 |
| sellontiktok.co.uk | sibling of yousell.online (same template); **no DNS address** | plans plus 12 products | TikTok sellers | reliable | 12 / 0 |
| sellonamazon.uk | agency template, unfinished (USD/US defaults); **domain not in DNS** | price plans, portfolio | sellers | case (itfirm) | 0 / 0 |
| itsprime.net | Hostinger copy is a PHP CRM (leads, accounting, users) | internal app | staff | none | n/a |
| portal-itsprime.net | PrimeFlowtics login portal (clients, HRM, campaigns, Amazon, B2B sales) | internal app | staff | none | n/a |

Context outside the account:
- **fairfields.shop does not resolve** (non-existent domain on 1.1.1.1, 2026-10-25).
- **digisel.co.uk**, where itsprime.co.uk now redirects, is a digital-marketing and web agency site. It is served
  by Hostinger but is not in this account's website list, so there is at least one more Hostinger account.
- Portfolio names from the second brain: Exsel.ai iPaaS, exsel.trade (stated purpose: "an AI-powered wholesale
  platform for buying bestsellers at wholesale prices"), Roshni, Scraper, YouSell.Online and Superdrugs.pk
  (online pharmacy plus cosmetic-procedure referrals).

What the survey shows:
1. **The only real order volume is on the services sites**: 582 orders on itsprime.co.uk. The goods stores hold
   0-15 orders each.
   - Correction, 2026-10-25: digital-mindset.co's 338 orders are almost all a copy of itsprime.co.uk's order
     history. Both start at the same second (2024-11-20 15:27:17) and have identical counts for six payment
     methods, so they are not additional sales.
   - Of the 582, 170 are processing or completed and 368 are on hold or pending.
2. **Four sites are copies** of another site: exsel.trade, envisionconnect.shop, the hostingersite.com Fairfields
   copy, and the agency pages shared by itsprime.co.uk and digital-mindset.co. Copies in the same language compete
   in search and split learning data.
3. Installed plugins already point at the segments:
   - dokan-lite on 4 sites: marketplace;
   - tier-pricing-table on envision-connect: wholesale;
   - wc-min-max-quantities on 7 sites: MOQ and case multiples;
   - rox-appointment-booking on 5 sites: services;
   - advanced-dynamic-pricing on sellontiktok.co.uk: volume pricing.

---

## 3. Segment map: what we sell x who buys

| | Consumer | Business buyer | Reseller | Wholesaler / distributor | Marketplace (many vendors) |
|---|---|---|---|---|---|
| **Physical goods** | E3: dev.fairfields.shop, fairfields.shop | E1: exsel.shop, envision-connect.com | E4: yousell.online and sellontiktok catalogues | E2: fairfieldsdistribution.co.uk, exsel.trade | E7: none live |
| **Services** | (sole traders via E5) | E5: itsprime/digisel, digital-mindset plans, sellonamazon, sellontiktok, yousell | E5 seller-enablement packages | - | - |
| **Software plans** | - | E6: digital-mindset.co (Exsel.ai iPaaS) | - | - | - |
| **Regulated health** | E8: Superdrugs.pk | - | - | - | - |

Most real sites are **hybrids**. yousell.online sells services and supplies resellers; dev.fairfields.shop sells
to consumers and opens a trade account. So an edition is a site's *primary* combination, and a site may switch on
one more offering pack or buyer mode (section 4.3).

---

## 4. Design: one certified core, packs and modes, editions as named combinations

### 4.1 Why not separate themes

theme2exsel carries certified parts:
- the DMCC gate (no rank, popularity, best-seller, deal, countdown or "only N left" wording; no rating sort);
- the destination price layer (net + VAT for GB/NL, all-inclusive elsewhere);
- the 31-locale registry;
- the frozen product-page data contract;
- the same-origin rule (no third-party request at page load);
- the theme test suite.

Every fork would need all of that certified again, and fixes would drift apart.

Editions are therefore **child themes plus a profile**. They may only use the core's seams, and cannot switch off
a certified gate. The one exception is a mode switch that is itself certified, for example verified reviews for
Retail (section 6).

### 4.2 What stays in the core, unchanged

- The shell (belt, department strip, footer) and the design system.
- The locale registry, DMCC gate, price presentation, SEO/JSON-LD and cache seams.
- The quote list, and the checkout's purchase-order and VAT-number fields.
- The same-origin rule and the EDMC plugin interface: slots, `theme2exsel_destination_offer`, `menu_order` rank,
  slot tags.

Existing seams the editions build on:
- `theme2exsel_show_prices` (Envision already uses it for prices after login);
- `theme2exsel_destination_offer`;
- `theme2exsel_default_destination` and `theme2exsel_use_region_layer`;
- `theme2exsel_price_format_args` and `theme2exsel_output_jsonld`;
- `theme2exsel_locale_row` and `theme2exsel_vat_number_vies_result`.

### 4.3 Offering packs (what is sold): templates and data contract

| Pack | Pages | Data contract (new fields in **bold**) |
|---|---|---|
| **Goods** (exists) | datasheet product page with sticky buy box, list rows plus refinements, departments | `ff_specs`, `ff_documents`, `ff_box_contents`, `ff_reasons`, `ff_moq`, `ff_delivery`, `ff_similar` |
| **Services** | service page: outcome, scope, deliverables, packages side by side, process timeline, prerequisites, turnaround, FAQ, case studies, "book a consultation" or enquiry. Listing: services grouped by need ("start selling on Amazon", "run my TikTok Shop") | **`ff_service_scope`, `ff_deliverables`, `ff_packages` [{name, includes, fee_basis, turnaround}], `ff_process`, `ff_prerequisites`, `ff_case_refs`, `ff_booking`** |
| **Plans** | plan cards, feature matrix, monthly/annual switch, trial or demo request, integrations, documentation links | **`ff_plans` [{name, period, fee, limits}], `ff_features`, `ff_integrations`, `ff_trial`** |
| **Regulated** (later) | consultation questionnaire gate, prescriber or pharmacist approval, age check, restricted-category rules, referral (not sale) for procedures | **`ff_restriction`, `ff_consult_form`, `ff_referral_partner`** |

### 4.4 Buyer modes (who buys): commercial rules

| Mode | Prices and terms | Pages and account features |
|---|---|---|
| **Business buyer** (exists, E1) | price on enquiry or after login; net + VAT for GB/NL; trade terms | quote list, PO and VAT number, trade account |
| **Consumer** (E3) | **VAT-inclusive prices always**, with every mandatory charge in the headline price; 14-day cancellation and returns stated | basket first, delivery promise from real stock, optional "open a trade account" that switches the user to business pricing |
| **Reseller** (E4) | reseller price after approval; recommended retail price shown as guidance only; no profit or sales promises | dropship / blind-ship option, white-label and private-label request, per-account product feed (CSV/API), "ready to list" data completeness |
| **Wholesaler / distributor** (E2) | case or pallet price, tier price table, MOQ and case multiples; credit terms or pro-forma | quick order pad (SKU x quantity), CSV upload, reorder lists, stock and lead time by warehouse, pallet freight quote (existing EPN quote API) |
| **Marketplace** (E7) | each vendor's own price and terms | vendor storefront, "sold by" on every offer, vendor shipping and returns, vendor checks, commission |

How a site chooses:
- One primary edition per site, plus an optional second offering pack (yousell.online: Services + Goods).
- Buyer mode per user group: guest = the site's default, trade account = business, approved reseller = reseller,
  wholesale account = wholesale.
- The EDMC sends a separate offer for each mode, so the same product can be quote-only for guests and priced per
  case for a wholesale account.

---

## 5. How the EDMC feeds every edition

Strategy v2 stays as designed. The additions:

1. **Catalogue identity.**
   - A new `catalogue.offering` with `kind` = good | service | plan | bundle.
   - Goods keep GTIN-14 as their key (unchanged). Services and plans get a stable internal code.
   - Offerings can link to each other: a 3PL service attaches to reseller stock, account creation to a product
     catalogue.
2. **Offers per buyer mode.** `catalogue.offer_destination` gains `buyer_mode` and `offer_type`:
   - offer types: unit price, tier table, case price, quote-only, from-price, plan monthly/annual, fixed package
     fee, bookable consultation;
   - consumer offers are always VAT-inclusive, worked out upstream;
   - the theme receives them through the existing `theme2exsel_destination_offer` seam.
3. **Site profile.** `merch.site` records:
   - the edition, buyer modes and offering kinds switched on;
   - locales and countries (per-country isolation unchanged);
   - the reward (decision D2).
4. **A slot set per edition**, all placement-only under the DMCC gate:

   | Edition | Slots |
   |---|---|
   | Retail | hero, new in, departments, product-page "goes with" and alternatives |
   | Wholesale | reorder list, "bulk packs" (never "deals"), lines ready to ship |
   | Reseller | "ready to list" (complete data and images), private-label candidates |
   | Services | featured packages, next-step add-ons, case studies |
   | Platform | plan highlight, integrations |

5. **Reward per edition.**

   | Edition | Reward |
   |---|---|
   | Retail | margin per view |
   | Trade | quote adds and enquiries x expected margin |
   | Wholesale | order value x margin, plus reorders |
   | Reseller | approved reseller accounts and first orders |
   | Services | consultations booked x package value |
   | Platform | demo and trial requests |

6. **Learning where traffic is small.** Services and plans have tens of items, not thousands. There, the
   selection reduces to founder pins plus a small exploration share, judged offline. Goods editions keep full
   Thompson sampling with Keepa priors.
7. **Cross-edition upgrade blocks.** Goods lead to services: a reseller buying stock is offered "we fulfil it for
   you" (3PL). Services lead to goods: account creation is followed by the product catalogue.
8. **Duplicate content (refines D4).** The same product in the same language on E1, E2 and E3 sites is duplicate
   content.
   - One primary indexable site per product per language; the others point their canonical tag to it.
   - Or they differentiate genuinely, for example case packs on Wholesale.
   - The four site copies (section 2) need a decision first.

---

## 6. Compliance by edition (UK and EU; to be confirmed by counsel)

| Edition | Rules that change the pages |
|---|---|
| Retail | **Prices to consumers include VAT** (UK Price Marking Order 2004). **All mandatory fees are in the headline price**: the DMCC Act 2024 unfair-practice rules apply from April 2025. **14-day cancellation** for distance sales (Consumer Contracts Regulations 2013). **Reviews only if genuine**, with reasonable steps against fake ones (DMCC Act banned practices); theme2exsel shows none today and should keep it that way unless a verified-review policy is approved. EU sites: a price-reduction claim must quote the lowest price of the prior 30 days, and reviews must say whether they are verified (Omnibus Directive). |
| Trade / Wholesale / Reseller | Business terms only when the buyer is really a business: an approved trade account and VAT number, as now. If consumers can still buy, consumer rules apply. EU B2B cross-border sales: VAT number checked (the theme already has the VIES hook). |
| Services | Consumers, including sole traders buying as consumers, get 14-day cancellation unless they ask for work to start early and acknowledge the loss of that right. Testimonials and case studies count as reviews and must be genuine. Unsubstantiated superlatives must go: digisel.co.uk says "UK's No.1 Digital Marketing Agency". |
| Platform | Subscription contracts: the DMCC Act subscription regime brings renewal reminders, easy exit and cooling-off periods. Its start date is reported as **January 2027** (moved forward on 9 Aug 2026 per several law firms); one September 2026 source still says spring 2027. Check gov.uk before relying on either date. |
| Care | Pharmacy and medical-referral rules of the selling country (Pakistan for Superdrugs.pk). Needs its own legal review before any build. |

---

## 7. Build order

| Step | Work | Size | Why in this order |
|---|---|---|---|
| 0 | Tidy the estate | small | the next steps depend on it |
| 1 | **Core split**: edition profile, offering-pack and buyer-mode registries in theme2exsel; E1 renders byte-identical | medium | every edition depends on it, and identical E1 pages prove nothing broke |
| 2 | **E5 Services pack** | medium | it is the only segment with real order volume (582 orders on itsprime.co.uk; digital-mindset.co's are a copy) |
| 3 | **E2 Wholesale mode** | medium | reuses the tier-pricing and min/max data already on envision-connect.com and fairfieldsdistribution.co.uk |
| 4 | **E3 Retail mode** | medium | the consumer rules are the strictest, so it comes after the core split is proven |
| 5 | **E4 Reseller mode** | small-medium | builds on E2 terms plus feeds; pairs with yousell.online services |
| 6 | **E6 Plans pack** | small | one site; ready before the subscription regime starts |
| 7 | E7 Marketplace, E8 Care | large | only after the founder decisions below |

Step 0 covers:
- renew Cloud Professional before 2026-10-30;
- decide which copy of each duplicate site stays;
- restore fairfields.shop DNS;
- fix xtreme-sols.com, sellonamazon.uk and sellontiktok.co.uk.

Each edition reaches a site through the EDMC rollout already in the strategy (shadow, then 10-20%, then full), one
site at a time.

---

## 8. Founder decisions (new, S1-S7; D1-D5 and D7 in the strategy are still open)

| # | Decision | Recommendation |
|---|---|---|
| S1 | One certified core with editions, or separate themes per segment | **core + editions** (section 4.1) |
| S2 | Which copy stays for each duplicate: exsel.shop vs exsel.trade; dev.fairfields.shop vs envisionconnect.shop; fairfieldsdistribution.co.uk vs its hostingersite.com copy; itsprime.co.uk vs digital-mindset.co agency pages | keep one indexable site per pair; turn the other into its intended edition or retire it |
| S3 | exsel.trade: the wholesale platform the portfolio describes (E2), or a copy of exsel.shop | **E2 Wholesale** |
| S4 | Build order | Services second, straight after the core split (section 7) |
| S5 | Retail reviews | none until a verified-review policy is approved by counsel |
| S6 | Marketplace: open to third-party sellers or not (Dokan is installed on 4 sites) | not now; revisit when a supplier asks to list directly |
| S7 | Superdrugs.pk in scope for theme2exsel | later, with its own legal review |

---

## 9. Evidence and limits

- **Survey** ([site_survey.py](site_survey.py)): one read-only `wp eval-file` per WordPress install over SSH on both
  accounts, plus one homepage fetch per public URL from this PC. It read settings, counts, page titles, plugin and
  role names. No order, customer or user record was opened.
- **Order counts** prove sales happened, not what was sold. The services reading of itsprime.co.uk and
  digital-mindset.co comes from their page set ("Amazon Plans", "Dropshipping Plans", "Book Your Free
  Consultancy") and their mostly uncategorised products.
- **itsprime.net's live domain points to non-Hostinger servers**, so its public site was not surveyed; only the
  Hostinger copy (a PHP CRM) was.
- **Legal points** are summaries for planning, not advice. Only the subscription date was checked online
  (2026-10-25), and its sources conflict.
- Subscription-date sources:
  [Acquired](https://www.acquired.com/blog/dmcca-subscription-legislation-january-2027/),
  [Stephenson Harwood](https://shlegal.com/insights/subscription-reforms-brought-forward-to-january-2027-is-your-business-ready/),
  [Brodies](https://brodies.com/insights/commercial-contracts-and-outsourcing/the-dmcca-subscription-contracts-the-timeline-just-got-shorter/),
  [Osborne Clarke](https://www.osborneclarke.com/insights/uk-digital-markets-competition-and-consumers-act-subscription-contracts-regime-take-shape),
  [SubTracker](https://subtracker.io/best/uk-dmcc-subscription-rules).
