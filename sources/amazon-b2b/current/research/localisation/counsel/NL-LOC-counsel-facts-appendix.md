> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Appendix — facts relied on in the counsel questions packet NL-LOC-20260925

Companion to `NL-LOC-counsel-questions-20260925.md`. Facts, not argument.

**Labels.** [V] = source read live on 2026-09-25 (by our research packet C or by the independent QA claims register). [R] = reported: domain knowledge, a search snippet, or a source read on an earlier date and not re-read on 2026-09-25. [T] = our own code, configuration or founder ruling (a fact about us, not a statement of law). [FOUNDER] = a fact only the founder can supply; it must be filled in before the packet is sent.

---

## A1. Entity and registrations

| Item | Fact | Label |
|---|---|---|
| Storefront | exsel.shop (new domain, no legacy URLs), WordPress + WooCommerce, theme "theme2exsel" 1.0.4; Dutch at `/nl/`, English at `/` | [T] strategy v2.2 §1, §3.1 |
| Seller of record on exsel.shop | [FOUNDER: statutory name, trade name, registered office, company number]. For comparison, the existing site shop.exsel.ai is operated by Fairfields Wholesale Ltd (UK); goods for another programme ship ex-Senec (SK) under a Swiss Point Data, a.s. arrangement | [T] `.control-room/founder-actions/LR-05_COUNSEL_PHI_INSTRUCTION.md` |
| VAT registrations | Two: United Kingdom (GB) and the Netherlands (NL) | [T] founder ruling D3, 2026-09-25 |
| GB VAT number / NL btw-identificatienummer | [FOUNDER] | — |
| KvK-nummer (Handelsregister) | [FOUNDER: does the seller have a Dutch establishment and a KvK registration, or only an NL VAT registration as a non-established taxable person?] | — |
| Ship-from country | [FOUNDER]. The price contract carries `ship_from_country` per offer | [T] strategy §3.2 |
| Payment service provider on exsel.shop | [FOUNDER: not yet chosen; a hosted PSP page may set its own cookies] | — |

## A2. Audience and destinations

| Item | Fact | Label |
|---|---|---|
| Audience | B2B-only. Founder: "Everything is B2B here. We are only serving B2B customers." | [T] founder ruling D2 |
| Launch locales | `/nl/` (Dutch) and `/` (English). Further EU languages added later as configuration | [T] strategy §9 |
| Language vs destination | The URL sets the language. Destination (country) is chosen separately and changes only which offer is shown | [T] strategy §3.1, §3.3 |
| Default destination per locale | `/nl/` → NL; `/de/` → DE; `/` → NL (configurable). Crawlers and visitors with no cookie see the default destination | [T] strategy §3.3 |
| Contract test destinations | NL, DE, FR, BE, AT, IE plus one destination outside the EU | [T] strategy §3.2 |
| Region-runtime market keys | GB, US, EU (euro area), EUROPE-OTHER, NEUTRAL | [T] `config/exsel_region_contract.json` |

## A3. Price presentation rule (founder ruling D3, 2026-09-25)

| Destination | What the buyer sees | Contract value |
|---|---|---|
| GB, NL (the two VAT registrations) | Price excl. VAT, VAT shown separately | `net_plus_vat` |
| All other destinations | One all-inclusive price | `all_inclusive` |
| US | US tax breakdown | `us_tax_breakdown` |

- Our backend (amazon-b2b) computes every price, VAT and shipping amount and returns the presentation. The storefront only displays it and never calculates VAT. Each offer carries `vat_jurisdiction`, `vat_rate_bp`, `place_of_supply_rule`, `seller_vat_id`, `ship_from_country`, `b2b_validation_state`, `reverse_charge` and an audit receipt id [T] strategy §3.2.
- Reverse charge: when `reverse_charge` is set, VAT is 0 and the buyer must be an `approved` business [T] strategy §3.2.
- While a buyer is `pending`, prices display including btw and no reverse charge is applied [T] strategy §8.
- Today the theme can only show VAT-inclusive prices, and prices are off by default ("price on enquiry"). A new price component with the three presentations above is planned [T] `inc/customizer.php:148-161`, `inc/dmcc.php:187`; theme `docs/DMCC-compliance.md`.

## A4. Onboarding and checkout controls (B2B-only)

| Control | Fact | Label |
|---|---|---|
| Account creation | Company name + KvK-nummer **or** EU VAT id required | [T] strategy §8 |
| VAT id check | VIES validation. NL btw-id format `NL` + 9 digits + `B` + 2 digits | [T] strategy §5, §8 |
| KvK-nummer check | Not specified in strategy v2.2 (proposed in the packet: Handelsregister lookup before approval) | [T] |
| Lifecycle | `pending → approved / rejected / expired`. Pending when VIES is unavailable or the id needs manual review. Pending orders are accepted but held: no fulfilment, no invoice, payment authorised but not captured. Manual review within 1 business day. Pending for more than 72 h expires and is treated as rejected. Every transition is audited (who, when, evidence id) | [T] strategy §8 |
| Sole traders (eenmanszaak) | Treated as businesses when they provide a KvK-nummer | [T] strategy §8 |
| Consumers | Refused at checkout with a clear message | [T] strategy §8 |
| Footer statement | "Wij leveren uitsluitend aan zakelijke klanten" | [T] strategy §8 |
| Identity block | Statutory and trade name, address, email, phone, KvK-nummer, btw-id, easy to find (not only in the terms) | [V] Ondernemersplein, BW 6:230b/c (packet C §4.1; claim C039) |
| Terms | B2B terms (algemene voorwaarden zakelijk); acceptance recorded per order | [T] strategy §8 |
| Reverse-charge evidence | Stored per order | [T] strategy §8 |
| Withdrawal button (herroepingsknop) | Not built (B2B-only) | [T] strategy §8 |
| Checkout VAT validation today | UK-only regex at `inc/checkout-fields.php:66`; per-country validators planned | [T] claim C009 |

## A5. Cookie and storage register (strategy v2.2 §3.4, reproduced in full)

No cookie wall. Refusing is as easy as accepting. Nothing is stored from the IP address or from `Accept-Language` hints. Language is never stored (the URL carries it).

| Storage | Purpose | Writer | Retention | Data | Legal basis claimed | Without it |
|---|---|---|---|---|---|---|
| WooCommerce session / cart | cart, checkout | WooCommerce | session (48 h) | session id | strictly necessary (Tw 11.7a(3)) | no persistent cart; one-line notice at cart |
| `wordpress_logged_in_*`, nonce | login, CSRF | WordPress | session | auth token | strictly necessary | account features unavailable |
| Destination preference | shows offers for the destination the user **explicitly chose** | region runtime | proposed 180 days [GATE: counsel sign-off; else session-only] | country code, confirmed_at | user-requested service (Tw 11.7a(3)(b)); argued from explicit choice | per-request default destination for the locale; selector always visible |
| Banner dismissed / conflict acknowledged | stop re-showing the suggestion | region runtime | session | flag | strictly necessary UX state | banner shows again next visit |
| Analytics / marketing | none in MVP | — | — | — | consent (not deployed) | n/a |

**Implementation state today (to be reduced before launch).** The destination cookie is named `exsel_region_v1`, first-party, `SameSite=Lax`, `Path=/`, 180-day max age, written only after explicit confirmation. Its current fields are `v, country, language, currency, timezone, confirmed_at_utc`; forbidden fields are `ip, remote_addr, user_id, email, session_id` [T] `config/exsel_region_contract.json`. Strategy §3.1 removes `language`. The target for launch is `v` (schema version), `country`, `confirmed_at`. [T]

**Other facts.**
- The suggestion banner reads a country header set by the edge network (`CF-IPCountry`, `GEOIP_COUNTRY_CODE` or `X-Geo-Country`) and `Accept-Language` for the current request only; nothing is stored [T] region contract `edge_hint`.
- The theme makes no third-party request at page load: fonts, scripts and images are theme files; there are no trackers [T] theme `docs/DMCC-compliance.md`.
- No analytics or marketing storage exists in the MVP [T] strategy §3.4.
- Signed-in users: their destination preference is stored server-side in the account with an audit timestamp, not in a cookie [T] region contract `signup.persistence`.

## A6. Content gate in the theme (built for UK DMCC)

| Item | Fact | Label |
|---|---|---|
| Legal basis designed for | UK Digital Markets, Competition and Consumers Act 2024, Schedule 20 banned practices; CMA guidance CMA207, CMA208, CMA209; March 2026 CMA guidance on AI agents | [T] theme `docs/DMCC-compliance.md` |
| Never rendered | sale badges; struck-through "was" prices; star ratings, review counts, review tab; best-seller / deal / trending badges; rating or popularity sorting; countdowns, "only N left", "N people viewing"; prices without VAT; placeholder prices in structured data; automated answers presented as a person | [T] same |
| Store-entered text | Every product title, description and spec value passes a deterministic gate. A sentence with price wording, currency, rating/review/rank words, urgency, deadline, scarcity or endorsement wording is dropped whole, never rewritten | [T] `inc/dmcc-gate.php` |
| Language | English lexicon only (`inc/dmcc-gate.php:278-290`) | [T] strategy §5 |
| Test | Frozen corpus of adversarial phrases; the build fails on any miss | [T] `docs/dmcc-corpus.json` |
| Price lock | Prices shown only VAT-inclusive; basket unavailable unless WooCommerce displays prices including tax | [T] theme docs; conflicts with ruling D3 for GB/NL |
| Automated helper | Labelled "automated" on every answer, answers only from page content and trade terms, offers a human route | [T] theme docs |

## A7. Data sources for product and market data

| Source | Access | What it returns | Planned use | Label |
|---|---|---|---|---|
| Keepa API | paid subscription, API key | ASIN, EAN/UPC/GTIN lists, brand, manufacturer, part number (MPN), title, images, price history, Buy Box, sales rank, offers, rating and review-count history (no review text) | Internal: product selection, pricing research, ranking. Ingestion keeps only ASIN, GTIN, brand, MPN and price/rank/availability signals; titles, bullets, descriptions and images are dropped before storage | [T] strategy §4.3; [R] field list, R&D inventory 2026-09-05 |
| Keepa T&C (version 27 Aug 2026) | — | §18(7): data may be stored, reproduced and processed "solely for the user's own internal business purposes"; no resale, licensing, publication or distribution to third parties, and no making it available to third parties "as part of, or as an input to, any product or service supplied by the user", without prior consent in text form. §18(6): the key may not serve requests for anyone other than the contracting party (affiliates count as third parties). §18(8): on termination, delete stored data within 60 days; derived records may be kept | [R] quoted verbatim in `research/media360_v2/03_platform_inventory.csv` (R&D packet 2026-09-05); not re-read 2026-09-25 |
| Apify | paid platform, third-party "actors" that scrape web pages, including Amazon pages | depends on actor; can include titles, bullets, images | Same allowlist as Keepa | [T]; Apify platform terms and actor terms **not read** |
| Amazon Conditions of Use / marketplace terms | — | — | — | **Not read**: pages blocked during the 2026-09-25 audit (claim C055, NLQ-012) |
| Icecat (Open or Full) | subscription per locale | licensed product titles, descriptions, specs, images per language | Sole source of customer-facing product copy; publication requires licensed title + short description + ≥ 1 image, rights unknown ⇒ blocked | [V] Icecat Open/Full pages (Codex audit); [T] strategy §4.1 |

**Allowlist control** [T] strategy §4.3: only ASIN, GTIN/EAN, brand, MPN and price/rank/availability signals are stored; text and media fields are dropped before storage; provenance is recorded per row; a test fails the build if any non-allowlisted field reaches the product tables. Counsel and provider-contract review are required before the first ingest.

**Identity key** [T] strategy §4.2: GTIN-14 after check-digit validation; secondary key brand + normalised MPN, with review below 0.9 confidence and an immutable receipt per mapping.

## A8. Citation register

| # | Source | Used for | Label |
|---|---|---|---|
| S1 | ondernemersplein.overheid.nl — regels voor online verkoop; regels voor bedrijfscorrespondentie (citing BW 6:230b/230c, Handelsregisterwet 2007) | identity block; ex-VAT display only when only businesses can order; no statutory withdrawal right for business buyers; herroepingsknop from 25 June 2026 | [V] claims C039, C040, C045, C046 |
| S2 | acm.nl — prijzen vermelden | consumer prices in euro incl. btw and all costs | [V] claim C040 |
| S3 | wetten.overheid.nl BWBR0009950, Telecommunicatiewet art. 11.7a(3)(b) | strictly-necessary exemption for a user-requested service | [V] claim C042 |
| S4 | autoriteitpersoonsgegevens.nl — cookies | cookie walls prohibited; site must stay usable after refusal | [V] claim C043 |
| S5 | AP: refusal as easy as acceptance; enforcement from April 2025 | banner design if one is ever needed | [R] claim C044 (enforcement page returned 404/403) |
| S6 | ACM Leidraad prijsweergave / Omnibus: "van"-price = lowest price in previous 30 days | struck-through prices (consumer) | [R] acm.nl snippets, packet C §4.6 |
| S7 | Reclame Code Commissie, Coolblue delivery promise ruled misleading | qualified delivery wording | [R] reclamecode.nl snippets, packet C §4.7 |
| S8 | Directive (EU) 2023/2673, withdrawal function applies from 19 June 2026 | withdrawal-button date | [R] packet C §4.3 |
| S9 | BW 6:233-234 (terms made available and accepted) | terms acceptance | [R] packet C §4.4 |
| S10 | BW 6:230v (order button wording) | consumer checkout only | [R] packet C §4.8 |
| S11 | BW 6:193a-193j (Wet oneerlijke handelspraktijken), BW 6:194-196 (misleidende reclame), BW 6:194a (vergelijkende reclame) | content-gate scope | [R] domain knowledge; not read 2026-09-25 |
| S12 | Directive 98/6/EC art. 6a (inserted by Directive (EU) 2019/2161) and its Dutch implementation | 30-day prior-price rule scope | [R] domain knowledge; Dutch implementing provision not read |
| S13 | Article 29 Working Party Opinion 04/2012 on cookie consent exemption (user-interface customisation cookies) | persistent preference cookies after an explicit choice | [R] domain knowledge; not read 2026-09-25 |
| S14 | CJEU C-464/01 Gruber (mixed-purpose contracts); C-105/17 Kamenova (notion of trader) | consumer slipping through | [R] domain knowledge |
| S15 | Auteurswet; Databankenwet / Directive 96/9/EC; CJEU C-30/14 Ryanair v PR Aviation; C-762/19 CV-Online Latvia | Amazon data rights | [R] domain knowledge |
| S16 | Keepa T&C version 27 Aug 2026, §18(6)-(8) | Keepa licence scope | [R] verbatim quote in 2026-09-05 R&D inventory |
| S17 | Council Directive 2006/112/EC arts. 138, 196, 226 (intra-EU supply, reverse charge, invoice wording "Reverse charge"); OSS scope (B2C only) | labelling on all-inclusive destinations | [R] domain knowledge |

## A9. What we could not read

- Amazon Conditions of Use and any Amazon marketplace, API or brand terms: blocked during the 2026-09-25 audit. We make no statement about their content.
- Apify platform terms and the terms of any Amazon scraping actor: not read.
- The AP enforcement page on refusal-as-easy-as-acceptance (April 2025): returned 404/403; the claim rests on snippets.
- The Dutch implementing provision of the Omnibus 30-day price rule: not read.
- Keepa's T&C were not re-read on 2026-09-25; the quote dates from the 2026-09-05 R&D packet.
