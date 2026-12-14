> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Dynamic merchandising: one catalogue, live selection, theme2exsel rendering

Status: **proposal v2, 2026-10-25**. Nothing is built. It replaces v1, which synced the products assigned to each
site every 15 minutes using fixed gates and a weighted score. The founder rejected v1 as too static.

R&D behind it:
- `packets/A-wp-woo-mechanisms-2026-10-25.md`: how WordPress, WooCommerce, LiteSpeed, Supabase and Hostinger can serve live selections.
- `packets/B-selection-algorithms-2026-10-25.md`: how merchandising engines and bandit methods select, promote and upgrade products.

Every load-bearing claim there is labelled VERIFIED (URL, checked 2026-10-25) or REPORTED.

Target chain (founder): **Supabase <-> Connector (selection / promotion / upgrade algorithm) <-> WordPress <-> theme2exsel**

---

> **Superseded in part (2026-10-25):** the L1 prior, L0 gates and lifecycle triggers now take their inputs from the
> Intelligence Chain (TabFM sole scorer); see the component contract
> [Exsel-Platform-Component-Contract-2026-10-25.md](Exsel-Platform-Component-Contract-2026-10-25.md) §2 and §6.
>
> **Name (founder, 2026-10-25):** this connector is the **Exsel Dynamic-Merchandising-Connector (EDMC)**. The
> theme2exsel editions it feeds (Trade, Wholesale, Retail, Reseller Supply, Services, Platform, Marketplace, Care)
> are planned in [segments/Theme2exsel-Segment-Editions-Report-2026-10-25.md](segments/Theme2exsel-Segment-Editions-Report-2026-10-25.md).

## 1. What is different from v1

| | v1 (rejected) | v2 |
|---|---|---|
| Who decides | a batch score, once per sync | a learned value per product, per site and per slot, drawn fresh each time a slot is rendered |
| What triggers change | a 15-minute timer | events: a stock, price or compliance change acts within seconds; learning updates every 1-5 min; each render draws a new slate |
| Feedback | none | slot impressions, clicks, quote-list adds, enquiries and orders change the product's value |
| Promotion | none | lifecycle ladder: candidate, trial, promoted, hero, demoted, retired, re-trial |
| Upgrade | none | product-page blocks: better model, complements, substitute when out of stock |
| Site allocation | fixed list | portfolio allocator rebalances nightly, with one primary indexable site per product per language |
| Why | reason codes | reason codes, the product's learned value, the policy version and the selection probability for every decision; any new policy is tested offline before it goes live |

What makes it dynamic: v1 published a *list*. v2 publishes, for each slot, a *pool of candidates with their learned
value distributions*. The site draws from that pool every time it builds the slot (Thompson sampling: each
product's chance of being shown matches the evidence that it is the best choice). Every outcome flows back and
reshapes the pool within minutes. Hard vetoes never wait for any of this.

---

## 2. The chain, layer by layer

```mermaid
flowchart LR
  subgraph SB["1 Supabase: truth + decision store"]
    CAT["catalogue.product (GTIN-14)<br/>Media360 resolver payload"]
    OFF["catalogue.offer_destination<br/>price, stock, margin, as-of"]
    ELIG["merch.eligibility<br/>gates per site x country"]
    LEARN["merch.prior / posterior / lifecycle"]
    POOL["merch.pool (versioned)"]
    EV["merch.event_agg + decision_log"]
  end
  subgraph CON["2 Connector"]
    BRAIN["2a Brain (Railway Python + edge fn)<br/>gates, priors, posteriors,<br/>lifecycle, allocator, upgrades"]
    AGENT["2b exsel-connector plugin (per site)<br/>manifest store, JIT products,<br/>slate sampler, tag purge,<br/>offer bridge, event intake"]
  end
  subgraph WP["3 WordPress + WooCommerce"]
    WOO["product posts = working set<br/>cart, checkout, orders, URLs"]
    LS["LiteSpeed cache, tagged per slot"]
  end
  subgraph TH["4 theme2exsel (network-free, certified)"]
    SEAM["slot seams + destination_offer seam"]
    GATE["DMCC gate, price presentation, SEO"]
  end
  CAT --> BRAIN
  OFF --> BRAIN
  BRAIN --> ELIG --> BRAIN
  BRAIN --> LEARN --> BRAIN
  BRAIN --> POOL
  POOL -- "signed manifest push<br/>+ 1-5 min pull backstop" --> AGENT
  AGENT --> WOO
  AGENT -- "purge slot tag" --> LS
  WOO --> SEAM
  AGENT --> SEAM
  SEAM --> GATE
  GATE -- "beacon: aggregate slot events" --> AGENT
  WOO -- "orders, enquiries" --> AGENT
  AGENT -- "batched events" --> EV --> BRAIN
```

### Layer 1: Supabase (the single truth and the decision store)

It holds the Media360 product data, every offer and every decision. No page ever calls it while rendering.

| Table (proposed `merch` / `catalogue` schemas) | Holds | Written by |
|---|---|---|
| `catalogue.product` | one row per GTIN-14: identity, specs, media, content completeness. Built by the existing `media360_internal.py` resolver | Brain |
| `catalogue.offer_destination` | per product x destination: buy price (FMS only), sell price, VAT mode, stock, margin, `as_of` (the oldest source governs) | Brain / FMS |
| `merch.site`, `merch.slot` | site profile (audience, countries, language, B2B/B2C, VAT display, categories); slot catalogue (page, slot class, capacity, objective, exploration budget, cache TTL) | founder via CRM |
| `merch.eligibility` | gate verdict per site x product x destination, with reasons and `as_of` | Brain, driven by events |
| `merch.prior` | Beta prior per product x country from that country's Keepa demand | Brain, nightly |
| `merch.posterior` | discounted counts per product x site x slot class (position-corrected impressions, clicks, quote adds, enquiries, orders) | Brain, every 1-5 min |
| `merch.lifecycle` | state, date entered, the evidence that moved it | Brain, hourly |
| `merch.pool` | versioned top 50-200 candidates per site x slot class: prior/posterior parameters, value per outcome, boosts, pins, constraints | Brain |
| `merch.override` | founder pins, hides and boosts; **every boost has an expiry**, founder pins a review date | founder via CRM |
| `merch.manifest` | per site: version, sha256, pushed_at, acked_at | Brain / site |
| `merch.decision_log` | slate id, pool version, sampler seed, positions, policy version | site agent |
| `merch.event_agg` | aggregate counts per site x slot x position x product x hour; no visitor ids | site agent |
| `merch.policy_version` | every policy, its offline evaluation result and rollout share | Brain |

Per-country isolation (founder rule): thresholds, margin floors, priors and lifecycle criteria live per site x
country. A UK site's priors come from Keepa UK only. Cross-site data enters only as an explicit, weak, labelled prior.

### Layer 2: the Connector (two halves)

**2a Brain: the selection, promotion and upgrade algorithms.** Python jobs on the existing Railway
scheduler (crm-sync pattern), plus one Supabase edge function for signed site traffic. Section 3 covers the algorithms.
Change events (stock, price, compliance, content) go onto a Postgres queue; a worker recomputes only the affected
pools and pushes a new manifest. Database webhooks and pg_net are not trusted alone. They can drop calls and have
no documented retries (packet A §4), so every site also pulls every 1-5 minutes and compares manifest versions.

**2b `exsel-connector`: a WordPress plugin on each site.** It is a plugin, not theme code; the theme stays
presentation-only.
1. **Manifest receiver**: a signed endpoint (`/wp-json/exsel/v1/manifest`), with a per-site key on the existing
   tenant-credential pattern, plus a WP-cron pull. Pools are stored in a local table and the LiteSpeed object cache.
2. **Just-in-time products**: any product that enters a pool or the site's assortment gets a WooCommerce post.
   It is upserted by GTIN using the theme2exsel data contract, reusing `exsel_pick_worker.php`. Only products
   named in a manifest are ever created, never one taken from a URL (packet A avoid-list). A product that leaves every
   pool is **parked**, never deleted: it drops out of listings and the sitemap, but its page stays live with
   "currently unavailable" plus substitutes. It is redirected only to a genuine replacement.
3. **Slate sampler**: every time a slot is built, it draws one value per candidate from the local pool,
   multiplies it by the country margin, applies boosts and pins, and fills the slot greedily under brand caps,
   diversity rules and a 2-5% uniform exploration floor. Each slate is logged with its seed and pool version. This
   is plain PHP with no network call.
4. **Cache control**: each rendered slot adds a LiteSpeed tag (`t2x_slot_<slot>`). A new manifest purges only
   the changed tags; the next request rebuilds them. Connector-managed pages also send `Cache-Control: no-cache,
   private`, so the Hostinger CDN keeps no HTML copy and a purge (a veto) takes effect at once. Without that header
   a CDN copy at least 12 s old can outlive the purge (P0 probe P2c).
5. **Offer bridge**: it implements the theme's existing `theme2exsel_destination_offer` filter from the manifest's
   offer rows, so live price and stock per destination render through the certified price layer.
6. **Event intake**: a same-origin endpoint receives the theme's aggregate beacon and posts batched counts to
   Supabase (decision D1). WooCommerce orders and enquiry references follow the existing signed CRM intake route.

### Layer 3: WordPress + WooCommerce

WooCommerce stays the commerce kernel: product URLs, cart, checkout, orders, accounts and the sitemap. Product posts
are a **working-set copy** of Supabase, never the source of truth. Replacing Woo's product data store is rejected:
the Store API, admin screens, cart reload and about 16 store methods assume real posts (packet A §1). Listings keep
WooCommerce's default `menu_order` sort and its label. The connector supplies the order by joining its local rank
table on that sort, instead of rewriting `menu_order` on thousands of posts.

### Layer 4: theme2exsel

The theme stays network-free, certified and DMCC-gated. It gains filter seams whose default is today's behaviour,
so with the connector off (or its manifest stale) every page renders exactly as now. Section 8 lists them.

---

## 3. The algorithm stack (Brain + sampler)

| Layer | Runs | Cadence | Does |
|---|---|---|---|
| L0 Gates | Postgres triggers + Python | on each change, plus a 5-min sweep | per-country compliance and brand authorisation, FMS stock, cost known (cogs > 0), margin floor, content complete (the PDP DMCC gate). A gate failure removes the product at once, whatever its state |
| L1 Prior | Python | nightly and on Keepa refresh | demand index per marketplace: `monthlySold` when present (often absent), else `salesRankDrops30`, else rank percentile, plus the 90-day trend. Mapped to a **pessimistic** Beta prior of 20-100 pseudo-impressions, so a new product has about a 3-10% chance of beating the slot incumbent |
| L2 Allocation | Python | nightly | product-to-site assignment under site capacity (greedy or min-cost flow). One primary indexable site per product per language; hero on at most one site per audience per 14 days |
| L3 Posterior | Python | every 1-5 min | discounted Beta-Bernoulli counts, shrunk product -> category -> site, on position-corrected impressions; a per-site linear Thompson model on product features, refit nightly, lets features carry products with little data |
| L4 Pools | Python | every 5 min, plus on events | top 50-200 per site x slot class, ranked by the upper posterior quantile so new products can get in |
| L5 Selection | PHP sampler on the site | each slot build | Thompson draw x expected value per outcome x country unit margin, a bounded time-boxed boost (3-10%), pins and hides, brand caps, a 2-5% exploration floor; no exploration on hero slots |
| L6 Lifecycle | Python | hourly | the state machine in section 4 |
| L7 Evaluation | Python (Open Bandit Pipeline, Apache-2.0) | before any policy change | offline evaluation on the logged decisions, then a 10-20% time-sliced rollout, then full traffic |

Reward per site (decision D2): enquiry-only sites learn on quote-list adds and enquiries x expected margin, priced
sites on margin per impression. Sites below about 100 impressions per slot per day learn at category level only.
Per-product learning pays only for each site's top few hundred products; for the rest, features and pooled estimates
carry it. Telling a 2% click rate from 3% needs about 3,800 impressions per product (packet B, computed).

---

## 4. Promotion ladder (starting defaults, set per country)

"Eff-imp" = position-weighted impressions; "value" = expected margin per impression.

| State | Where it can appear | Moves on |
|---|---|---|
| Candidate | nowhere yet | passes the country gates and has a Keepa prior -> Trial |
| Trial | listing rows 2-4, the New-in rail (if it is genuinely new), PDP related/upgrade blocks | **fail early** if P(value > slot median) < 0.10 at 300+ eff-imp; **promote** if >= 0.80 at 1,000+ eff-imp with >= 2 conversions and >= 7 days; times out at 30 days |
| Promoted | listing row 1, home department cards | -> Hero when its 10th-percentile value beats the hero incumbent's median at 3,000+ eff-imp, with 14+ days of stock and complete content; -> Demoted when P(value > median) < 0.30, with evidence decaying over about 30 days |
| Hero | hero strip tiles, first card row | exploit only. Leaves on decay, stock under 7 days, a margin breach or the end of its exclusivity window |
| Demoted | trial positions only | two demotions within 60 days -> Retired |
| Retired | parked page only | re-trial after 60-90 days from a fresh prior, or straight away if the Keepa demand percentile rises 20+ points, margin rises 25%+ or new content lands |

"Promotion" here means **placement**. It never shows as a badge, a was-price or a claim (section 9).

---

## 5. Upgrade blocks (product page)

The theme already renders a similar-products block from `ff_similar` (GTIN list). It is split into three
connector-fed slots:
- **Better model**: same leaf category, close title and attributes, a step up in capacity, tier or model year,
  1.1-1.6x the price, margin at least the anchor's. Placed under the buy box.
- **Goes with**: complements seeded from Keepa `frequentlyBoughtTogether` plus a category-pair table per country.
  Once this site has enough co-quote and co-cart data, its own data takes over.
- **Alternative in stock**: cheaper or equal substitutes, shown **only** when the anchor is out of stock or parked.
  This is also what keeps parked pages useful.

---

## 6. What moves how fast

| Clock | What changes | Mechanism |
|---|---|---|
| Seconds | out of stock, price change, compliance veto, content withdrawn | queue -> pool recompute -> manifest push -> purge of that slot's tag |
| 1-5 min | learned values from new events | posterior refresh -> pool version -> push |
| Each slot build | which products fill the slot, in what order | PHP Thompson draw from the local pool |
| Cache window | exploration slots rebuild every ~15 min; PDP blocks ~1 h; hero ~6 h (all purged early on change) | LiteSpeed TTL per slot tag |
| Hourly | lifecycle moves | state machine |
| Nightly | Keepa priors, site allocation, feature model | batch |
| Before rollout | a new policy version | offline evaluation, then a 10-20% rollout |

Per-visitor variation is optional, not required. With the Hostinger CDN on, it is not available: ESI works on the
LiteSpeed origin but not behind the CDN (P0 probe P1). So the slate is redrawn at each cache rebuild, after a purge
or when the TTL ends. That is batched Thompson sampling: learning still works, with impressions counted per slate
version.

Per-view variety needs either the CDN off on that site (exploration slots then become ESI blocks with their own short
TTL) or a cached same-origin slot endpoint refreshed in the browser (decision D7). The server-rendered default slate
always stays, for crawlers and JSON-LD (packet A §3, §5).

---

## 7. Why (explainability)

Every slate carries: the gates passed with their `as_of` dates, the lifecycle state, the posterior summary, any
boost or pin (with its author and expiry), the policy version and the pool version. Selection probabilities are
recomputed offline from the logged seed. The CRM control centre answers three questions for any product and site:
**why is it here, why not here, and when will it next be reconsidered.** Every site has a kill switch on the
existing `app.control_switch`. Off means the theme falls back to today's rendering.

---

## 8. theme2exsel alignment: the seams

All seams are filters whose default is the current code path, so the theme passes its existing tests (DMCC suite,
price-presentation harness) unchanged. Proposed version 1.3.0-dev, built through `package_theme.py`.

| Theme layer | File(s) | Seam | Connector supplies |
|---|---|---|---|
| Catalogue data | `inc/catalogue-data.php` | new `theme2exsel_slot_items( $default_ids, $slot, $context )` wrapping `theme2exsel_hero_tiles`, `home_cards`, `home_brands`, `new_in` | the sampled slate as local product ids |
| Home anatomy | `inc/home.php`, `front-page.php` | slot ids: `home.hero`, `home.quad.{1..3}`, `home.departments`, `home.new_in` | slates; founder-approved hero departments become founder pins (D5) |
| Listing / search | `archive-product.php`, `taxonomy-product_cat.php`, `search.php` | the default `menu_order` sort joined to the connector's rank table (search keeps query relevance first, then value) | rank, with trial items in rows 2-4 |
| Product page | `inc/product.php` | new `theme2exsel_pdp_blocks( $default, $product )` beside `theme2exsel_pdp_similar` | better model / goes with / alternative in stock |
| Price + offer | `inc/price-presentation.php` | **existing** `theme2exsel_destination_offer` | live offer per destination; refused offers fall back to "Price on enquiry" as today |
| Cache | `inc/setup.php` | slot reads bypass the 12 h `theme2exsel_cached` transients; connector calls `theme2exsel_cache_bump()` only for structural changes | slot tags + purge |
| Scripts | `inc/enqueue.php`, `assets/js/theme.js` | slot data (slate id, position) in the existing JSON island; an **opt-in** same-origin aggregate beacon (D1), off by default | event intake endpoint |
| Compliance | `inc/dmcc.php`, `inc/dmcc-gate.php` | unchanged; every connector-fed title and text passes `theme2exsel_product_title_ok` and the gate at render | nothing; the gate has the last word |
| SEO | `inc/seo.php` | parked products: still indexable but out of listings and the sitemap; non-primary same-language domains get `noindex` or a different audience page; hreflang across languages | primary-site map per product x language |

Truth-preserving labels: a slot whose heading states a fact keeps its membership true; the engine only orders
within it. "New in" must be genuinely new, "Most stocked departments" stays count-based and is not engine-driven,
and "largest departments" on 404 and zero-result pages stays factual.

---

## 9. Guardrails

- **DMCC and theme bans hold.** No sale flashes, was-prices, star ratings, review tabs, "best seller" or "deal"
  badges, no popularity or rating sorting. The gate lexicon blocks words such as "rank", "popularity" and
  "bestseller", so no new slot label may use them, nor "trending". The engine may use ratings and Amazon demand
  internally, but never displays them.
- **SEO.** Always server-render the default slate (Google does not run interaction-triggered JS). Structured data
  matches what is visible. Products are parked, not 301'd or 410'd, when they rotate out. Enquiry-only pages use
  product-snippet markup, not merchant listings, which need a price. The feed path is the Merchant API (the Content
  API for Shopping shut down on 2026-08-18).
- **Privacy.** Aggregate counts only: no cookies, no visitor id, no IP stored, never joined to a purchase. The
  UK ICO analytics exception needs a notice and an opt-out, and CNIL limits consent-free measurement. Legal sign-off
  per EU country before the beacon goes live there.
- **Source rules.** Supplier prices come from FMS only. Matrix fields come from the five providers. Cost unknown
  means not eligible.
- **Overrides expire.** No boost without an end date; founder pins carry a review date.
- **Kill switch per site** on `app.control_switch`; a stale manifest (more than 30 min without a version check)
  freezes the slates and stops exploration.

---

## 10. Reuse (nothing here is a rewrite)

| Need | Existing code |
|---|---|
| product payload | `scripts/oneshot/media360_internal.py` (identity, specs, media, commerce, provenance, policy) |
| Woo upsert by GTIN/ASIN with receipts | `roadmap/phase2/amazon_own/prototype/publish/exsel_pick_worker.php` |
| delta planning | `roadmap/phase3/woo_price_sync_loop.py` |
| scheduler, job receipts, kill switches | crm-sync steps, `app.job_run`, `app.control_switch` (0094) |
| signed site <-> platform traffic | crm-api signed intake route, `app.inbound_event`, tenant credential binding |
| price per destination | theme `theme2exsel_destination_offer` seam + `ff-amz-region` / `fx` / `money` |
| similar products | theme `ff_similar` block |
| DMCC content gate | `inc/dmcc-gate.php` (port of `build_pdp_v2.py`) |

New code: the `merch` schema, the Brain jobs, the `exsel-connector` plugin and the theme seams.

---

## 11. Rollout

| Phase | Work | Gate |
|---|---|---|
| P0 | probes on dev.fairfields.shop (P1-P3 below); founder decisions D1-D7 | probes DONE 2026-10-25 (section 13); D1-D5 and D7 open |
| P1 | `merch` + `catalogue` schemas (proposed migration; Codex applies); priors from Keepa; eligibility from the existing gates, in **shadow** | row counts + gate parity with the scoring engine |
| P2 | theme 1.3.0-dev seams, all defaulting to today's behaviour | DMCC suite + price harness green, byte-identical pages with the connector off |
| P3 | `exsel-connector` plugin: manifest receiver, JIT products, sampler, tag purge, offer bridge, event intake | staging end to end: a stock-out disappears from every slot in under 60 s |
| P4 | shadow on staging: the site renders defaults and logs what it would have shown | offline evaluation baseline |
| P5 | exsel.shop live, 10-20% time-sliced, then full; then one site at a time | offline evaluation >= baseline; no DMCC or SEO regressions |
| P6 | lifecycle ladder, upgrade blocks, cross-site allocator on | founder review in the CRM control centre |

---

## 12. Founder decisions

| # | Decision | Recommendation |
|---|---|---|
| D1 | Allow a first-party, cookieless, aggregate beacon in theme2exsel (the theme now has a "no analytics" rule)? | **Yes.** Cached pages run no PHP per view, so without it the system learns only from orders and enquiries and runs mostly on Keepa priors |
| D2 | What each site optimises | enquiry-only sites: quote adds + enquiries x expected margin; priced sites: margin per impression |
| D3 | Site roles: which domains are product shops, their audience and countries | founder to fill the site table |
| D4 | Same product on several same-language domains | one primary indexable domain per product per language; the others noindex or serve a different audience |
| D5 | Founder-approved hero departments | keep them as founder pins with a quarterly review; the engine chooses products and photos inside them |
| D6 | Run probes P1-P3 on dev.fairfields.shop (writes one test file and one test endpoint there) | **approved and run 2026-10-25**; results in section 13 |
| D7 | Per-view slot variety: keep the Hostinger CDN on and redraw slates per cache rebuild, or turn the CDN off on one site so ESI blocks re-sample on every view | keep the CDN on and redraw per rebuild for P3-P5; trial CDN-off on one site only if offline evaluation shows per-view sampling pays |

## 13. Open unknowns and probes

Probes P1-P3 ran on dev.fairfields.shop on 2026-10-25, four runs. The results and receipts are in
[probes/P0-Hosting-Probe-Results-2026-10-25.md](probes/P0-Hosting-Probe-Results-2026-10-25.md).

- **P1 ESI: works on the LiteSpeed origin, not behind the Hostinger CDN.**
  - Through the CDN, `<esi:include>` reaches the browser raw.
  - Straight to the origin, a cached page re-renders its live block on every request.
  - Never enable the LSCache ESI option on a CDN-fronted site.
- **P2 cache + tag purge: works, with one correction.**
  - HTML and JSON are cached at the origin, and a tag purge is selective.
  - The Hostinger CDN *does* cache HTML (copies up to 12 s old), and an origin purge does not clear those copies.
    Packet A §3.12 said otherwise.
  - `Cache-Control: no-cache, private` next to the LiteSpeed header keeps the origin cache and keeps the CDN out.
- **P3 latency: DM CRM is in Tokyo; the Hostinger server is in the US East.**
  - A call executed in Tokyo takes p50 270-286 ms and p95 289-319 ms warm; new connections reach 1.7 s at the tail.
  - The TCP round trip alone is about 167 ms.
  - Every Supabase call therefore stays out of page renders. A PostgREST read was estimated, not measured
    (no API key used).
- Still open:
  - a real `/wp-json/exsel/v1/...` route through the LSCache plugin;
  - inbound signed POSTs through the CDN;
  - serve-stale under concurrent load;
  - time-to-first-byte from the UK to the US-East origin.
- Real traffic per site, page and slot. Every exposure floor depends on it; seed position weights and baseline
  click rates from the first two weeks of logs.
- How well Amazon demand predicts interest on our sites, likely weak for B2B. The pessimistic prior and features
  are the hedge.
- Supabase Data API rate limits on our plan, and whether Hostinger's firewall accepts inbound signed POSTs (the
  pull backstop covers it).
