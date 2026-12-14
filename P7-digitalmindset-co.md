# P7 DigitalMindset.co — Standing Project Brief (v1, 2026-12-12)

> Status: standing brief v1, Codex intelligence-chain external QA PASS 2026-12-13 (receipt C:\q\icqa\20261213T091153064294Z\external_qa_receipt.json; per-brief verdict qa\P7-digitalmindset-co.codex.json). Owner: the project session. Changes need a fresh Codex QA.

Labels: **verified** = seen by the brief author in a local file or live page on the stated date; **reported** = stated by a document or third party, not re-checked; **assumption** = author's inference, repeated in section 11.

Naming note (verified 2026-12-12): the live domain is **digital-mindset.co** (with a hyphen), per `C:\Users\PC\Digital Mindset\website\urls.json` and `website\qa\codex-qa-card.md`. "DigitalMindset.co" is the project name. Section 11 asks whether the unhyphenated domain is owned or wanted.

## 1. Mission and business model

**Founder ruling (Master Controller, 2026-12-12):** DigitalMindset.co is **the company showcase of the group's AI projects**. Its job is to present the AI projects and the platform behind them; agency and client work are secondary. The market map the site should reflect: every exsel.* site is US; Envision Connect is UK and EU; ViralBargains.co.uk is UK; YouSell.online is global; Superdrugs.pk and Roshni Pins are Pakistan; every store backend is built on envision-connect.com's backend, except Superdrugs, which keeps its own product database (reported, ruling as relayed by the coordinator and `S:\q\multisite\status.md` header, 2026-12-12).

**Mission:** DigitalMindset.co is the group's company showcase and front door. It does three jobs, in this order (showcase first, per the ruling):

1. **Showcase the AI projects (primary job):** present the group's AI projects and platform (Exsel.ai iPaaS and the approved public portfolio, each with its market per the 2026-12-12 market map) with evidence, so visitors understand what the group has built and click through to each project's own site.
2. **Hold the group brand:** be the one place where the company and its projects are presented together for partners, investors and hires (offices, leadership, governance).
3. **Win agency and platform clients (secondary job):** for visitors the showcase persuades, explain that Digital Mindset builds and runs AI decision workflows for ecommerce operators and convert that into scoped engagements. This job never displaces the showcase on the page.

**Business model:** the site is not itself a revenue line. Its primary value is the showcase (attention and click-through to the AI projects' own sites); secondarily it is the top of funnel for two:

- **Agency engagements** (the "How we work" four-stage model on the live page: share the bottleneck, agree deliverables, build and validate, put it to work; verified in `C:\Users\PC\Digital Mindset\website\src\part4.html`, dated 2026-10-14, read 2026-12-12). Pricing is not published on the site (verified). Market benchmarks for marketplace agencies run 2% to 5% of revenue, or USD 1,500 to 15,000 per month retainers (reported, US-centric, https://amzdudes.com/amazon-agency-pricing/, 2026-12-12).
- **Platform subscriptions** for Exsel.ai and data APIs, which the site's "Six revenue lines" section describes (verified, same file). The commercial product pages live on each product's own domain; DigitalMindset.co only introduces and links.

**Positioning rule from the founder (reported, 2026-10-12):** "Digital Mindset is the company. Exsel.ai iPaaS is its flagship product." Internal sourcing backends are implementation components, not public products. Do not publish internal providers, algorithms, credentials or architecture (`C:\Users\PC\second-brain\wiki\lessons\20261012-digital-mindset-public-portfolio-boundaries.md`).

## 2. Customers, markets and value proposition

| Audience | Market | What they need from the site | Proof the site must show |
|---|---|---|---|
| Visitors evaluating the AI projects (operators, partners, press) | global; each showcased project carries its own market (US for exsel.*, UK/EU for Envision, UK for ViralBargains, global for YouSell, Pakistan for Superdrugs and Roshni) | "Can you take a decision off my desk?" | workflow examples, scoped deliverables, evidence standards |
| Partners and suppliers | UK, EU | is this a real, governed company | offices, entity details, policies |
| Investors | global | what is built versus planned | traction figures dated and verifiable |
| Hires and contractors | UK, PK | what working here means | operating model, values |

**Value proposition (current site headline structure, verified 2026-12-12):** "One company" with "commercial decisions" at its core; "Ecommerce runs on spreadsheets"; "Seven AI layers"; "One product, one identity"; "Know the economics before you buy." This is a strong, specific message. The brief keeps it and makes every number on the page traceable.

**Market context (verified in brain, 2026-10-13):** iPaaS above USD 9B revenue in 2024 heading to over USD 17B by 2028 (Gartner via Informatica); agentic AI market USD 19.33B in 2026 to USD 205.88B by 2033 (MarketsandMarkets); about half of Amazon businesses had used AI to manage channels (Jungle Scout 2024). Source table: `C:\Users\PC\second-brain\wiki\sources\20261013-market-figures-for-digital-mindset-investor-profile.md`, which also carries an avoid-list of wrong figures.

## 3. Place in the Digital Mindset iPaaS (modules consumed and provided)

Module names follow `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md` (2026-12-04, verified read 2026-12-12).

**Consumes:**

| Inventory module | Use on DigitalMindset.co | Maturity per inventory |
|---|---|---|
| #3 Corporate Library (second brain) | approved public facts, market figures, portfolio boundaries | production |
| #1 HQ dispatcher and company map | source for the "digital company" story and any public org view (public-safe subset only) | prototype/pilot |
| #2 Control-room model (lanes, QA gates, ledger) | the "governed" proof points on the site | production (policy) |
| #18 Envision AI sales assistant stack | later: reuse the pattern (bridge, guards, tracing) for a site enquiry assistant under the Digital Mindset brand only | pilot |
| #17 theme2exsel / page-design QA practice | DMCC-style claim discipline applied to B2B claims | production source |
| #25 Ads engines | later, after the marketing hold lifts | pilot |
| OmniForge Evergreen (36-role read-only knowledge and proposal layer, `C:\Users\PC\Digital Marketing Agency\OmniForge Evergreen.md`) | a demonstrable agency capability and the internal engine for proposals; public description only at the level the founder approves | design document |
| OmniForge skill (`/omniforge`) | site builds, design system | production (skill) |

**Provides:**

- **Contact route (today, verified 2026-10-14 QA):** the contact form builds a `mailto:` message; nothing is captured in a system.
- **Lead intake into DM CRM (planned, DM-2):** Digital Mindset as its own business record; never merged with any other business's contacts.
- **Public-safe descriptions** of each portfolio product that other surfaces may link to.
- **Investor and partner profile pages** (the PDF company profile and product portfolio were the content source for the site: `website\qa\source\company-profile-text.txt`, `product-portfolio-text.txt`, reported in the QA card).

**Module status update (supersedes the 2026-12-04 inventory where they differ):** the 2026-12-12 multisite status lists digital-mindset.co as "company site, minimal backend", owner session idle, founder to add a brief; the go-live board lists its modules as unknown and owner "founder to assign" (reported, `S:\q\multisite\status.md` section E and `S:\q\golive\board.md` correction table, 2026-12-12). Any future enquiry intake or chat reuses envision-connect.com's backend modules (founder ruling, 2026-12-12) under the Digital Mindset brand, with its own CRM business record.

**Gaps that block it (verified 2026-12-12 unless marked):**

1. Codex QA round 2 on the live block returned **FAIL** (2026-10-14): one HIGH contrast failure (white text at 0.85 opacity on blue, 3.70:1 against 4.5:1), one MEDIUM email-validation gap in the contact form, one LOW heading note; plus environment findings outside the block: Facebook pixel, Google Analytics and a chat widget injected site-wide, and theme console errors (`C:\Users\PC\Digital Mindset\website\qa\codex-result2.md`).
2. "Prime"-named social links: **decided** by the founder on 2026-12-09 (F3 "No, remove links"; entities marked "not ours"), and removal is reported done by the Marketing session (verified in documents: `C:\Users\PC\Digital Marketing Agency\social\Social_Strategy_20261209.md` line 5; `social\PPC_Integrated_Marketing_Strategy_20261209.md` line 403, which asks for a fresh check). Open item: verify absence on the live site.
3. The public portfolio on the page differs from the founder-approved list of 2026-10-12 (section 4).
4. No enquiry handling behind the form: it generates a `mailto:` (verified, QA result), and group-wide email service and human handoff are down (inventory section 5).
5. Marketing hold (verified, `triage-marketing.md`, 2026-12-09 onwards).

## 4. Current state (verified facts, dated, with source paths)

| Date | Fact | Label | Source |
|---|---|---|---|
| 2026-10-12 | Founder-approved public portfolio: Exsel.ai iPaaS, exsel.trade, Roshni, Scraper, YouSell.Online, Superdrugs.pk; use the 65-workflow portfolio while distinguishing scoped from proven live features | reported (founder direction recorded) | `second-brain\wiki\lessons\20261012-digital-mindset-public-portfolio-boundaries.md` |
| 2026-10-13 | Market figures for investor profile swept and verified, with an avoid-list | verified (in brain) | `second-brain\wiki\sources\20261013-market-figures-for-digital-mindset-investor-profile.md` |
| 2026-10-14 | One-page site built from `src/part1..4.html`, `style.css`, `app.js` by `build.py` (adds `dm-` class prefix, stacks tables, inlines CSS/JS, JSON-LD); output `dist/wp-block.html` is live as WordPress page 44615 | verified (files and QA card) | `C:\Users\PC\Digital Mindset\website\` |
| 2026-10-14 | 21 sections: home, about, opportunity, market, ai, principles, data, platform, ecosystem, passport, suites, workflows, roles, why, model, traction, engage, choose, leadership, contact, offices | verified | `website\src\part1-4.html` |
| 2026-10-14 | Portfolio brands named on the page: Exsel.ai, exsel.trade, exsel.shop, exsel.io, Roshni, YouSell (yousell.online), superdrugs.pk | verified | `website\src\part2-4.html` |
| 2026-10-14 | Traction figures printed: 65 workflows, 7 platforms, 6 marketplaces, 2,000+ evidence fields per product, 1M+ supplier records, 130k+ products ranked, 9M+ market observations, 31 storefront locales | verified (in source) | `website\src\part4.html` |
| 2026-10-14 | Codex QA round 2: FAIL (semantic), syntax/logic/security/business PASS | verified | `website\qa\codex-result2.md` |
| 2026-12-09 | Founder answered F3 "No, remove links": the "Prime" entities are not Digital Mindset's; the links were reported removed from digital-mindset.co the same day (removal not yet re-verified live) | verified (decision, in document); reported (removal) | `social\Social_Strategy_20261209.md` line 5; `social\PPC_Integrated_Marketing_Strategy_20261209.md` line 403 |
| 2026-12-12 | Automated fetch of https://digital-mindset.co/ returned HTTP 403, so live state was not re-checked | verified (live) | brief author's fetch |

**Discrepancies the session must resolve (author's analysis, 2026-12-12):**

- The page names **exsel.shop** and **exsel.io**, which are not on the 2026-10-12 approved list. The PPC strategy of 2026-12-09 says exsel.shop's home is "a near-copy of the Envision catalogue and posting from it would imply a link between businesses" (verified, `social\PPC_Integrated_Marketing_Strategy_20261209.md` line 405). Listing exsel.shop on the group page may therefore create exactly the cross-business link the one-business rule forbids.
- **Scraper** is on the approved list but appears on the page as exsel.io data APIs (likely the public name for it; assumption).
- Traction numbers date from October. The UPI registry now holds 683,930 final UPIs (verified in `Unified-Dynamic-Merchandising-Connector-Strategy-v4-2026-12-12.md`, 2026-12-12); any updated figure must be re-verified on its publish date, not copied from this brief.

## 5. Market R&D (competitors, pricing, demand; every claim cited and labelled verified or reported)

**Agency pricing benchmarks (reported, 2026-12-12):** marketplace agencies charge 2% to 5% of revenue, or 15% of ad spend, or monthly tiers from USD 1,500 to 3,000 (entry) up to USD 7,500 to 15,000 (full service) (https://amzdudes.com/amazon-agency-pricing/). No reliable UK-specific retainer benchmark was found; treat as a gap.

**Seller cost pressure that the site's message answers:** Amazon UK referral fees vary by category, mostly 8% to 15%, with 15% for the general "everything else" category; the fuel and logistics surcharge on UK FBA fulfilment fees rises from 1.5% to 2% from 2026-11-02 (verified live, https://sell.amazon.co.uk/pricing, read 2026-12-12). Historical, reported: a 1.5% surcharge applied from 2026-04-17, and a 15% referral fee costs about 15.3% once a 2% digital services charge is added (https://www.crunch.co.uk/knowledge/article/amazon-fba-fees-uk-2025-a-complete-breakdown-of-costs); that example applies to 15%-rate categories only. Jungle Scout 2025: 38% of sellers cite shipping costs, 34% COGS, 32% advertising as top challenges (verified in brain, 2026-10-13).

**Platform market (verified in brain, 2026-10-13; direct sources, reported: https://www.marketsandmarkets.com/PressReleases/decision-intelligence.asp, https://www.marketsandmarkets.com/PressReleases/agentic-ai.asp, https://www.gartner.com/en/newsroom/press-releases/2025-06-25-gartner-predicts-over-40-percent-of-agentic-ai-projects-will-be-canceled-by-end-of-2027):** iPaaS more than USD 9B (2024) to more than USD 17B (2028); decision intelligence USD 13.3B (2024) to USD 50.1B (2030); Gartner expects over 40% of agentic AI projects cancelled by end-2027. That last figure is the sales argument for governed, evidence-first delivery, which is exactly how the site already positions the company.

**Competitive frame (author's judgement):** clients compare Digital Mindset with (a) marketplace management agencies (people-heavy, percentage-of-sales), (b) SaaS point tools (repricers, trend tools from USD 39 per month such as https://explodingtopics.com/blog/exploding-topics-pro-vs-free), and (c) AI consultancies (slideware). The site's edge is "built, running, proving itself on real trade". That edge only holds if every number is dated and true.

**Claims compliance (reported, 2026-12-12):** the CAP Code requires marketing claims to be substantiated and marketing to be identifiable; influencer and affiliate content must be labelled "#ad" upfront (https://www.asa.org.uk/resource/recognising-ads-social-media.html). The CMA's CMA207 guidance (18 November 2025) covers unfair commercial practices under the DMCC Act (https://www.gov.uk/government/publications/unfair-commercial-practices-cma207); it targets consumer dealings, but sole traders and microbusinesses who read the site behave like consumers, so apply it.

## 6. Product scope (MVP / Next / Later modules)

**MVP (fix and harden; no promotion during the hold):**

1. Close the Codex round-2 findings: contrast fix, native plus strict email validation, hero heading exemption.
2. **Tracker and consent audit:** Facebook pixel, Google Analytics and the chat widget load site-wide (QA 2026-10-14). Under PECR, as amended by the Data (Use and Access) Act with changes in force from 2026-02-05, non-essential storage and access technologies need consent (reported, https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/about-this-guidance/ and https://www.gov.uk/government/publications/data-use-and-access-act-2025-factsheets/data-use-and-access-act-factsheet-pec-regulations). Either remove them or gate them behind a compliant banner with reject equal to accept.
3. **Showcase first (primary job):** portfolio alignment to the founder's ruling (section 8 rule 6 and section 11); the AI-project showcase leads the page and agency copy sits below it; every project card links to a destination that passed a fresh check.
4. **Claims register:** every number on the page gets a row (claim, value, source path, as-of date, approver). The page builder fails if a number lacks a row.
5. Verify on the live site that the "Prime"-named links are gone (founder decided removal on 2026-12-09); re-remove if any remain.

**Next:**

- Real enquiry intake: a form posting to a Digital Mindset CRM intake endpoint (HMAC, rate limit, consent capture), reusing the CRM intake pattern from the assistant stack; human acknowledgement within one business day.
- Case-study pages built from operational evidence (lesson 2026-10-13: positioning follows operational evidence), anonymised, with client permission.
- Multi-page structure (services, platform, portfolio, about, insights) for search; the current single page is about 160 KB of inlined HTML (verified `dist/index.html`, 161,858 bytes).

**Later:**

- Site enquiry assistant (Digital Mindset brand only, its own knowledge base of public pages).
- Investor room (gated), careers.
- Content programme and paid search after the hold lifts, one business at a time.

## 7. Architecture and integration (UPI as the product key, data stores, adapters, APIs)

**UPI position:** DigitalMindset.co does not sell products and does not consume UPI-keyed data at runtime today (verified: no product data in `website\src`, 2026-12-12). Rules for the future:

- It must **never expose a UPI, product_key, cost, margin or supplier name** on any page, demo or download. Product-level examples in case studies are illustrative and anonymised.
- Aggregate figures that derive from UPI-keyed data (for example "683,930 product identities" or "130k+ products ranked") may be published only as dated, founder-approved claims in the claims register, computed by a Lane 0 read-only script on the publish date. Per the founder formula (`C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`, verified 2026-12-12), `row_key` stays every product table's primary key and the UPI is the second unique key, issued in strict priority GTIN-14 > country-qualified ASIN > 2-letter-brand MPN > none. The registry still holds 274,075 MPN displays in an older form whose re-issue awaits a founder decision, so a registry count is a count of registry identities, not of formula-compliant UPIs; any published count must say which, come from approved read-only queries and never be estimated.
- Any future live demo that resolves a product must call `upi.resolve_product` through a read-only, rate-limited, signed service, show only public attributes, and never tie-break AMBIGUOUS or UNKNOWN results.

**Build and hosting (verified 2026-12-12):** static source in `C:\Users\PC\Digital Mindset\website\src`; `python -I build.py urls.json` assembles `dist/wp-block.html` (image URLs from `urls.json` pointing at the WordPress media library); deployed as a WordPress HTML block on page 44615. WordPress `wptexturize`/`wpautop` corrupts `<`, `>` and `&` in inline JS, so `build.py` asserts the inline script contains none of them.

**Data stores:** DM CRM for enquiries (planned, DM-2; Digital Mindset business record only); second brain for approved facts; no Google Sheets dependency.

**Integrations:** analytics only behind consent; chat widget only after a DPIA-style check and consent; email sending only from a Digital Mindset address following the primary email rule.

## 8. Coding reference (repos, paths, conventions, standing rules)

**Standing rule 0, reuse first (founder 2026-12-13).** Before building anything, check the group's shared module registry and use what the Master Controller and its sub-sessions have already built: `S:\q\multisite\status.md` (per-site modules, state, PR and owner; section A Envision clones, B exsel.* US sites, C Superdrugs.pk, D yousell.online, E ViralBargains/Roshni Pins/digital-mindset.co), `S:\q\golive\board.md` (go-live matrix, owners and next actions), the shared component kit `S:\q\multisite\component-kit\`, and the shared skills and workflows (`/FMS`, `/media360`, `/set-prices`, `/keepa`, `/db-map`, `theme2exsel-page-design`, the UPI resolver and the UDMC connector). Extend or configure an existing module rather than writing a new one, and ask the owner named in the registry before changing it (one writer per module). New code is justified only when the registry has no fitting module, and the reason is recorded in the PR. Every founder instruction given in this session's chat is implemented exactly as given and logged with its status (done, in progress, blocked with reason).

**Paths:**

- Site source: `C:\Users\PC\Digital Mindset\website\` (`src/`, `build.py`, `urls.json`, `dist/`, `qa/`).
- Brand assets: `C:\Users\PC\Digital Mindset\signature\` (signature image) and the WordPress media library (logo, icon).
- Company map: `C:\Users\PC\Digital Mindset\hq\` (local console; never exposed publicly).
- Agency reference architecture: `C:\Users\PC\Digital Marketing Agency\OmniForge Evergreen.md` (read-only design).
- QA convention: task card plus independent Codex read-only verdict in `website\qa\`, five criteria (syntax, semantic, logic/content fidelity, security, business).

**Standing rules for the DigitalMindset.co coding session:**

1. **UPI:** the site exposes no UPI-keyed product data; any aggregate derived from it is a dated, founder-approved claim computed by a read-only script. Never guess or estimate a UPI count.
2. **Gate B:** security (forms, trackers, plugins), payments, pricing statements, all customer-facing copy and every deploy need an Opus high-effort review plus a Codex read-only QA; if either is unavailable, checkpoint unmerged.
3. **No secrets** in source, `urls.json`, build output, QA logs or the ledger; WordPress and hosting credentials stay in Windows Credential Manager or the founder's browser profile.
4. **Never merge or deploy without founder approval** (or a valid `FOUNDER-DELEGATED APPROVAL` from the Master Controller for an additive, reversible change). Keep a backup of page 44615 content before every publish and verify the saved bytes after a browser save (lesson 2026-10-27).
5. **Reporting chain:** one compact packet to the parent session at task done or input needed; the Master Controller alone reports to the founder.
6. **Portfolio boundary (the one-business rule applied to the group brand):** customer-facing copy across the group must never name, hint at or compare with another founder-owned business. **Not yet authorised:** the brief proposes that DigitalMindset.co be the single exception, but no current founder ruling reconciles the 2026-10-12 portfolio list with this prohibition (decision 1, section 11). Until the founder rules in writing, the session must not add, edit or extend any naming of other founder-owned businesses, and the existing portfolio content is flagged for that ruling, not treated as approved. **Proposed boundary, for the founder's ruling:**
   - It may list **only the founder-approved public portfolio** (currently, per 2026-10-12: Exsel.ai iPaaS, exsel.trade, Roshni, Scraper, YouSell.Online, Superdrugs.pk), each with a name, a one-line description and an outbound link. Anything else (including exsel.shop, exsel.io, Envision Connect, Viral Bargains) stays off the page until the founder adds it in writing.
   - It must not compare portfolio businesses with each other, rank them, share or imply shared customers, show one brand's customers, reviews, sales or orders on another's behalf, or cross-sell ("customers of X also use Y").
   - It must not show catalogue, price or stock data from any store.
   - Subsidiary sites do not link back to DigitalMindset.co or name sibling businesses unless the founder approves a legal-entity disclosure for that site.
   - Emails sent as Digital Mindset follow the primary email rule: one business per message, no reference to any other business's history.
7. **Marketing hold:** no ads, campaigns, social posts or outreach until the UPI migration finishes and the founder lifts the hold. Fixes to the site are allowed; promotion is not.
8. **Claims discipline:** every number on the page has a claims-register row with a source and as-of date; figures on the brain avoid-list are never printed.
9. **Build rules:** keep `build.py` invariants (no `<`, `>` or `&` in inline JS; `dm-` prefix; no unresolved `{{placeholders}}`); run `python -I build.py urls.json` and a Codex read-only QA before any publish.

## 9. Roadmap, phase gates and KPIs

| Phase | Work | Exit gate |
|---|---|---|
| DM-0 | Founder rules on the portfolio exception and list, own social profiles, domain (section 11); live check that the "Prime" links are gone | decisions recorded in brief v2 |
| DM-1 | Showcase-first page order; close round-2 QA findings; tracker/consent fix; portfolio alignment; claims register | showcase leads the page; every project link passes a fresh destination check; Codex read-only QA PASS on all five criteria; Gate B PASS on copy |
| DM-2 | Enquiry intake to DM CRM with consent; acknowledgement flow | entry requires a working acknowledgement route (repaired email service or an approved alternative) and a named human responder; end-to-end test enquiry reconciled; no third-party send without consent |
| DM-3 | Multi-page structure, case studies, investor page | Lighthouse accessibility 95+, performance 85+ on mobile (targets, assumption) |
| DM-4 | Promotion after hold lifts | founder yes; one business at a time |

**KPIs (targets, assumption; owner = the DigitalMindset.co session reporting monthly by calendar month).** Primary, showcase (source = consented first-party analytics once the DM-1 consent fix ships; no measurement before consent): project click-through rate = sessions with at least one outbound click to an approved project site / consented sessions, target 15%+ (baseline unknown, measure first); every approved project has a live, checked card. Secondary, agency (source = DM CRM enquiry records once DM-2 ships): qualified agency enquiries per month (qualified = ecommerce operator with a stated bottleneck and a reachable contact); enquiry-to-scoped-proposal 25%+ (proposals within 60 days / qualified enquiries in the month); proposal-to-signed 30%+ (signed within 90 days / proposals sent). Cohorts: a month's conversion figures are provisional until its 60-day (proposal) or 90-day (signed) window closes, then matured; only matured figures are compared with targets. Hygiene: zero unsubstantiated claims; zero trackers before consent; WCAG AA contrast on every text style.

## 10. Risks, compliance and avoid-list

- **Cross-business linkage (highest):** listing exsel.shop or any store that shares catalogue with another business can expose the link the founder's rule forbids (section 4). Mitigation: approved-list-only portfolio.
- **PECR/UK GDPR:** site-wide pixel and analytics without verified consent gating (QA 2026-10-14). See the ICO guidance on storage and access technologies, cited above.
- **Claims:** traction numbers are investor- and client-facing; an outdated or unverifiable number is a CAP Code substantiation risk and a credibility risk. The brain's avoid-list (for example the mislabelled "USD 7.4T ecommerce 2025") must never be printed.
- **Third-party social links** naming other entities may confuse clients or imply relationships (reported 2026-12-09).
- **Dead project links:** the website QA recorded DNS/HTTPS failures for exsel.trade and a TLS failure for exsel.io (reported, `C:\Users\PC\Digital Mindset\website\qa\codex-result2.md`). A showcase that links to a dead site defeats its primary job. Mitigation: a fresh destination check (DNS, HTTPS, 200 response, correct market) for every project link before each publish; a failing link is hidden, not shipped.
- **Agentic AI scepticism:** Gartner's forecast that over 40% of agentic projects will be cancelled by end-2027 (verified in brain, 2026-10-13) means buyers will discount hype; keep the "scoped versus proven live" distinction visible.
- **Avoid-list:** naming internal providers, algorithms or architecture; publishing staff-lane or session names; client logos without written permission; "AI transformation" promises without a defined deliverable; any customer data on the page; copying content between the group site and a subsidiary site.

## 11. Open founder decisions

1. **Portfolio exception and list for the group page:** first rule whether the group site may name other founder-owned businesses at all despite the one-business rule (no current ruling exists); if yes, confirm the 2026-10-12 list as the only public portfolio (recommended), or add exsel.shop and exsel.io. Recommendation: drop exsel.shop until it no longer mirrors another business's catalogue; present exsel.io as the public name of Scraper if that is intended.
2. **Digital Mindset's own social profiles:** the "Prime" links were ruled out on 2026-12-09; decide whether to create new Digital Mindset profiles (founder-only account creation) once the hold lifts.
3. **Trackers:** keep Facebook pixel, Google Analytics and the chat widget behind consent, or remove them until the hold lifts. Recommendation: remove until DM-2.
4. **Agency pricing on the site:** publish starting prices or keep "scoped engagement" only.
5. **Domain:** confirm whether digitalmindset.co (no hyphen) is owned or should be bought and redirected (spend needs the founder).

**Market-map note:** the showcase should state each project's market as ruled on 2026-12-12 (section 1); per-project compliance (US FTC and state privacy for exsel.*, Pakistan rules for Superdrugs and Roshni) belongs on each project's own site, not on this page.

**Assumptions flagged:** that exsel.io is the public name for Scraper; KPI targets; that the live page still matches the 2026-10-14 build (live fetch blocked on 2026-12-12).

## 12. Sources

Local (read 2026-12-12):
- `C:\Users\PC\Digital Mindset\website\` (`build.py`, `urls.json`, `src\part1-4.html`, `dist\index.html`, `qa\codex-qa-card.md`, `qa\codex-result2.md`)
- `C:\Users\PC\Digital Mindset\signature\`, `C:\Users\PC\Digital Mindset\hq\` (listing only)
- `C:\Users\PC\second-brain\wiki\projects\digital-mindset.md`
- `C:\Users\PC\second-brain\wiki\lessons\20261012-digital-mindset-public-portfolio-boundaries.md`
- `C:\Users\PC\second-brain\wiki\sources\20261013-market-figures-for-digital-mindset-investor-profile.md`
- `C:\Users\PC\second-brain\wiki\lessons\20261027-wordpress-editor-save-and-domain-backup-preservation.md`
- `C:\Users\PC\Digital Marketing Agency\OmniForge Evergreen.md`
- `C:\Users\PC\Digital Marketing Agency\social\Social_Strategy_20261209.md`, `social\PPC_Integrated_Marketing_Strategy_20261209.md`
- `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`
- `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`
- `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\Unified-Dynamic-Merchandising-Connector-Strategy-v4-2026-12-12.md`, `triage-marketing.md`

Web (accessed 2026-12-12):
- https://digital-mindset.co/ (HTTP 403 to automated fetch)
- https://amzdudes.com/amazon-agency-pricing/
- https://www.crunch.co.uk/knowledge/article/amazon-fba-fees-uk-2025-a-complete-breakdown-of-costs
- https://sell.amazon.co.uk/pricing
- https://explodingtopics.com/blog/exploding-topics-pro-vs-free
- https://www.marketsandmarkets.com/PressReleases/decision-intelligence.asp
- https://www.marketsandmarkets.com/PressReleases/agentic-ai.asp
- https://www.gartner.com/en/newsroom/press-releases/2025-06-25-gartner-predicts-over-40-percent-of-agentic-ai-projects-will-be-canceled-by-end-of-2027
- https://www.asa.org.uk/resource/recognising-ads-social-media.html
- https://www.gov.uk/government/publications/unfair-commercial-practices-cma207
- https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/about-this-guidance/
- https://www.gov.uk/government/publications/data-use-and-access-act-2025-factsheets/data-use-and-access-act-factsheet-pec-regulations
