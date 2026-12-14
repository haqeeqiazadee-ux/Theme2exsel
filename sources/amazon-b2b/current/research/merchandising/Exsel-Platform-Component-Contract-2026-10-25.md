> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# theme2exsel and the Exsel Dynamic-Merchandising-Connector: two components of the Exsel platform

Date: 2026-10-25. Status: proposed contract v1.0 (no code yet).

Why this document exists: the founder asked (2026-10-25) whether the strategy links theme2exsel and the Exsel
Dynamic-Merchandising-Connector (EDMC) properly as two components of the Exsel platform. Not fully. Four gaps:

1. **The EDMC had its own product scoring.** Its L1 prior built a demand index from raw Keepa fields
   ([strategy §3](Dynamic-Merchandising-Connector-Strategy-2026-10-25.md)). That is a second scorer beside the
   Intelligence Chain, which the founder locked on 2026-08-25: TabFM is the sole scorer; business gates qualify or
   veto only, with no score blending; the Keepa 60/40 prior override is retired.
2. **No single versioned interface.** The seams between the two were spread over four documents: the strategy §8,
   the editions report §4-5, the AI commerce report A1-A8 and the probe results.
3. **No place in the platform.** Neither was placed in the Exsel platform component map, and neither was scoped by
   workspace (tenant). They could serve only the founder's own sites, not Exsel.ai iPaaS clients.
4. **Wrong name.** The connector was written "Excel"; it is the **Exsel** Dynamic-Merchandising-Connector.

This document closes all four. It supersedes the conflicting parts of the strategy (section 6) and is the
reference that both components' code must implement.

---

## 1. Where the two components sit in the Exsel platform

```mermaid
flowchart LR
  subgraph DATA["Exsel data layer (Supabase DM CRM, Tokyo)"]
    K["Keepa store<br/>keepa_static / keepa_dynamic"]
    F["FMS supplier offers<br/>(sole price source)"]
    M["inventory.master_product<br/>(GTIN-14 identity)"]
  end
  subgraph IC["Intelligence Chain (locked v1.0)"]
    T["TabFM - sole scorer"] --> FC["Chronos-2 / AutoGluon forecast<br/>app.intelligence_forecasts"]
    FC --> G["business gates<br/>(qualify / veto only)"]
    G --> V["verdicts -> app.ranked_product<br/>(score, action, vetoes, state)"]
  end
  subgraph CP["Control plane (CRM)"]
    SW["app.control_switch (kill switches)"]
    JR["app.job_run, crm-sync (Railway)"]
    TC["tenant credentials, app.inbound_event"]
  end
  subgraph EDMC["Exsel Dynamic-Merchandising-Connector"]
    B["Brain: placement, exploration,<br/>allocation, lifecycle, feeds"]
    P["exsel-connector WP plugin:<br/>manifest, JIT posts, sampler,<br/>offer bridge, purge, abilities"]
  end
  subgraph WEB["Web layer (per site)"]
    WC["WordPress + WooCommerce<br/>(cart, checkout, orders)"]
    TH["theme2exsel core + edition"]
  end
  K --> T
  F --> G
  M --> T
  V --> B
  FC --> B
  SW --> B
  B -- "signed manifest + pull" --> P
  P --> WC
  P -- "contract seams C3/C4" --> TH
  WC -- "orders, enquiries (signed intake)" --> TC
  P -- "aggregate events" --> TC
  TC -- "outcome observations" --> B
  TC -- "realised outcomes" --> IC
```

| Platform layer | Owner of | Never does |
|---|---|---|
| Data layer | product identity (GTIN-14), Keepa observations, FMS supplier prices | scoring |
| **Intelligence Chain** | **merit**: TabFM score, forecast, qualify/veto verdict per product x marketplace | placement on a page |
| Control plane (CRM) | kill switches, schedules, tenant credentials, signed intake, founder review | page rendering |
| **EDMC** | **placement**: which qualified product fills which slot on which site, when; site allocation; lifecycle; feeds; parity | computing or blending a merit score; overriding a chain veto |
| WordPress + WooCommerce | commerce truth: cart, checkout, orders, accounts, URLs | deciding assortment |
| **theme2exsel** | **presentation**: certified page anatomy per edition, DMCC gate, price presentation, locale | choosing products; showing a fact the contract did not supply |

---

## 2. Authority rules (the binding part)

1. **Merit comes only from the Intelligence Chain.** The EDMC prior per product x site is derived from the chain's
   TabFM score and forecast, as a pessimistic Beta prior (strategy L1 shape kept, inputs replaced). A product with
   no chain verdict for that site's marketplace is not a candidate. Raw Keepa fields never enter EDMC ranking.
2. **Vetoes stack, they never blend.** A product is shown only if all of these pass:
   - the chain's business gates;
   - the EDMC site gates (stock, price present, content complete, edition compliance A6);
   - the theme's DMCC page gate.

   Any one failing removes it at once. No gate adjusts a score.
3. **The EDMC learns placement, not merit.**
   - Posteriors measure how a product performs *in a slot on a site* (clicks, quote adds, enquiries, orders).
   - They flow back to the control plane as **outcome observations**, which the chain may use as labelled
     training data. They never write `app.ranked_product.score`.
4. **The theme can refuse.** theme2exsel renders only what the contract supplies and its certified gates allow. A
   manifest field that breaks a gate (a "deal" label, a struck-through price, a rating) is dropped and logged, not
   rendered.
5. **WooCommerce stays the commerce kernel.** Every order carries `site_id`, `edition`, `slot_id` (when from a
   slot) and `pool_version`, and returns to the CRM through the signed intake route.
6. **Per-marketplace isolation holds.** Chain verdicts are per marketplace; a UK site uses UK verdicts only; editions
   never share thresholds.
7. **Kill switch.** One `app.control_switch` row per site and one per edition. Off means the plugin stops applying
   manifests and the theme renders today's defaults, byte-identical.

---

## 3. The interface contract `t2x-edmc/1.0`

Both sides declare the contract version. The theme declares it in `style.css` (`Exsel-Contract: 1.0`) and the
plugin declares the range it supports. If they don't match, the plugin goes inert and the theme renders its
defaults. Each clause has a fixture file and a test on both sides.

| Clause | Direction | What it carries | Where it lives today |
|---|---|---|---|
| **C1 Edition profile** | Brain -> plugin -> theme | `site_id`, `workspace_id`, `edition` (E1-E8), buyer modes on, offering kinds on, locales and countries, reward, kill-switch ids | new; edition list from the editions report §1 |
| **C2 Manifest** | Brain -> plugin (signed push + 1-5 min pull) | pools per slot with prior/posterior parameters, `pool_version`, offers per buyer mode, parity stamp (`as_of`), allocation (primary site per product per language) | strategy §2b-1 |
| **C3 Slot seams** | plugin -> theme | `theme2exsel_slot_items( $default_ids, $slot, $context )`, `theme2exsel_pdp_blocks( $default, $product )`, rank table joined on the default `menu_order` sort, slot tags `t2x_slot_<slot>` | strategy §8 |
| **C4 Offer seam** | plugin -> theme | existing `theme2exsel_destination_offer` with `buyer_mode` and `offer_type` (unit, tier table, case, quote-only, from-price, plan monthly/annual, package fee, booking); consumer offers always VAT-inclusive | theme `inc/price-presentation.php:587`; editions report §4.4 |
| **C5 Data contract per offering pack** | Brain -> plugin -> post meta | goods: `ff_specs`, `ff_documents`, `ff_box_contents`, `ff_reasons`, `ff_moq`, `ff_delivery`, `ff_similar`; services: `ff_service_scope`, `ff_deliverables`, `ff_packages`, `ff_process`, `ff_prerequisites`, `ff_case_refs`, `ff_booking`; plans: `ff_plans`, `ff_features`, `ff_integrations`, `ff_trial` | theme anatomy doc; editions report §4.3 |
| **C6 Events** | theme -> plugin -> control plane | aggregate counts only: `{site_id, slot_id, pool_version, product_ref, event, referrer_class, count, window}`; events are impression, click, quote_add, enquiry, booking, order; `referrer_class` is ai_assistant, ai_search, search, direct, other | strategy §2b-6 + report A7; gated by D1 |
| **C7 Cache** | plugin -> server | `X-LiteSpeed-Cache-Control: public` + `Cache-Control: no-cache, private` on EDMC-managed pages; tag purge on manifest change; no ESI while the Hostinger CDN is on | P0 probe results |
| **C8 Agent abilities** | plugin -> AI agents (WordPress Abilities API + MCP Adapter) | read-only abilities plus one quote request (section 4) | report A3 / S14 |
| **C9 Feeds** | Brain -> Google Merchant API, Microsoft Merchant Center, staged ACP JSONL | the same offer rows as C4, same `as_of` | report A1 / S13 |
| **C10 Parity guard** | Brain | nightly diff of rendered page vs feed vs agent answer; a mismatch vetoes the product until fixed | report A2 |

**Services delivery-class gate** (founder 2026-10-27: data-based services come before services that need a VA's
hours):
- **C5 carries `ff_delivery_class` for every service.** The values are A (data), B (data + review) and C
  (manual), set in the pricing report's priority table.
- **C3 sorts every services slot by class first.** Placement learning may reorder packages only within a class.
  This is a hard gate that stacks with the vetoes, never a blended weight.
- **Class C also carries `ff_weekly_places`.** When those places are used up, the offer shows the next start date
  and takes no payment.

**Failure behaviour:**
- No manifest, or a manifest more than 30 min stale: the theme renders defaults and the plugin keeps the last
  pools for slots only.
- Prices and stock are never served from a stale manifest past `as_of + 15 min`; the product shows "price on
  request" instead.

---

## 4. S14 spec: agent read abilities (C8)

| Ability | Input | Output | Who may call |
|---|---|---|---|
| `exsel/catalogue-search` | query, category, page | products with GTIN, title, key specs, availability class | public |
| `exsel/product` | GTIN or SKU | the full C5 data contract, as server-rendered on the page | public |
| `exsel/offer` | GTIN, quantity, country | guest offer (C4) for the site's default buyer mode | public |
| `exsel/account-offer` | GTIN, quantity | the account's buyer-mode offer: tier/case price, MOQ, lead time | authenticated trade account |
| `exsel/stock-lead-time` | GTIN list (max 50) | stock class and lead time with `as_of` | public |
| `exsel/terms` | none | payment terms, delivery, returns, trade terms text | public |
| `exsel/quote-request` | lines [{GTIN, qty}], contact ref | quote reference; lands in the CRM through signed intake | authenticated trade account |

Guards:
- **No order creation and no checkout**, per the report and the WooCommerce 11.3 state.
- Authentication is per-account WordPress application passwords on a least-privilege role, or per-account OAuth
  when the MCP Adapter supports it.
- Rate-limited per account and per IP.
- Every answer carries `as_of` and `pool_version`, and is identical to the page (C10).

## 5. S15 spec: generative content pipeline (C5 fill, report A5)

1. **Scope:**
   - descriptions under 50 words;
   - missing locales on multilingual sites;
   - "fact blocks" for buying guides, each fact carrying its source.
   - Never product images, never reviews, never claims about performance not on the manufacturer's datasheet.
2. **Gates, in order:**
   1. refusal and placeholder string detector;
   2. attribute consistency with `ff_specs`;
   3. the DMCC banned-word gate;
   4. per-edition compliance A6;
   5. sampled human review (10% per batch, 100% for the first 200).
3. **Labelling:** AI-generated product data is flagged in Merchant Center. Any EU page with machine-generated text
   follows the EU AI Act Article 50 duties.
4. **Provider and budget (founder to name):** about $0.005 per product per language on batched Sonnet 5.5 at list
   price, so about $750 for 7,457 products in 20 languages, before review time. No Anthropic API key exists in this
   estate today (provider credential state, 2026-10-19).

## 6. What changes in the earlier documents

| Document | Change |
|---|---|
| Strategy §3 L1 Prior | inputs replaced: chain TabFM score + forecast (per marketplace) -> pessimistic Beta prior; raw Keepa demand index removed |
| Strategy §3 L0 Gates | consumes chain verdicts (qualify/veto) first; EDMC adds only site gates |
| Strategy §4 lifecycle "Candidate" | "passes the country gates and has a Keepa prior" becomes "has a chain qualify verdict for the site's marketplace" |
| Strategy §5 re-trial triggers | "Keepa demand percentile rises 20+ points" becomes "chain score or forecast moves materially" |
| Editions report, AI commerce report | the connector is the Exsel Dynamic-Merchandising-Connector; the interface is `t2x-edmc/1.0` |

## 7. Tenancy: making both components platform products

- Every `merch.*` and `catalogue.*` row carries `workspace_id`, as `app.ranked_product` already does.
- A site is bound to one workspace through the tenant-credential pattern.
- The plugin authenticates per site, per workspace. The theme is workspace-agnostic: it only reads the contract.
- So an Exsel.ai iPaaS client could run theme2exsel + EDMC on their own WooCommerce store with their own chain
  verdicts, without code changes. Whether to offer that is a founder decision (S18).
