"""Site x module inventory derived from each brief's section 3 (and P5 section 3.1 layer map).

Every row: site, module, brief citation, repo evidence (a path in this repository or ABSENT),
reusable capability, contract, UI surface (or why none), configuration, status, dependencies,
test evidence, owner/decision. Status vocabulary: IMPLEMENTED_LOCAL, ADAPTER_READY,
BLOCKED_EXTERNAL, NOT_APPLICABLE. A mock passing is never recorded as a live integration.
"""

SRC = "sources/amazon-b2b/current"
OWN = SRC + "/roadmap/phase2/amazon_own"
T2X = SRC + "/scripts/t2x_envision"
REF = "references/envision-connect/theme2exsel"
BR = "theme-family/plugins/theme2exsel-platform-bridge"
FAM = "theme-family/base/theme2exsel/inc/family.php"

# Shared module catalogue: key -> (name, repo evidence, reusable capability, contract)
CATALOGUE = {
    "hq_dispatcher": ("#1 HQ dispatcher", "ABSENT", "Governance (private)", "none"),
    "control_room": ("#2 Control room / Gate B / QA lanes", "ABSENT (policy; qa/prompt-validation in repo)", "Review gates recorded in docs/DECISIONS-AND-BLOCKERS.md", "none"),
    "second_brain": ("#3 Corporate Library (second brain)", "ABSENT", "Private dependency", "none"),
    "scoring": ("#4 Amazon-B2B scoring pipeline", SRC + "/scripts (partial copies)", "Ranks offers upstream; theme shows result fields only", "catalogue_offers"),
    "fms": ("#5 FMS supplier feeds", T2X + "/fms_sync/", "Cost and stock upstream; never public", "catalogue_offers"),
    "fetch_suppliers": ("#6 Fetch_Suppliers_Feeds", T2X + "/fms_sync/", "Supplier gate upstream", "catalogue_offers"),
    "media360": ("#7/#8 Media360 and Media360-daily", T2X + "/m360_t0t2/; " + REF + "/inc/m360.php", "PDP evidence panels (parent m360.php)", "catalogue_offers"),
    "keepa": ("#9 Keepa fetch/load", T2X + "/set_prices_keepa.py", "Reference price/history upstream; raw series never resold", "catalogue_offers"),
    "capture_pump": ("#10 Capture pump", "ABSENT", "Forecast inputs upstream", "forecasts"),
    "funnel": ("#11 Product Funnel", "ABSENT", "Tier selection upstream", "catalogue_offers"),
    "provider_adapters": ("#12 Five provider adapters", "ABSENT", "Upstream field envelope", "trend_scores"),
    "itscope": ("#13 ITScope", T2X + "/itscope_cache.py", "Distributor offers upstream (unaccepted)", "catalogue_offers"),
    "spine": ("#14 Spine (job receipts, scheduler)", "ABSENT", "Job receipts view", "job_receipts"),
    "set_prices": ("#15 Set-prices / pricing engine", T2X + "/set_prices.py; " + T2X + "/pricing_engine.py; " + T2X + "/moq_daily.py", "Tier/MOQ data; theme presents via T2XB_Price (zero/stale -> quote)", "catalogue_offers"),
    "revenue_calc": ("#16 uk-revenue-calc / fee models", "ABSENT", "UK fee logic must not be reused for US", "match_offers"),
    "theme2exsel": ("#17 theme2exsel storefront", REF + "/", "Parent theme (exact 1.2.5-dev copy + family delta)", "n/a"),
    "assistant": ("#18 AI sales assistant stack", "sources/yousell-admin/current/services/envision-assistant/; " + REF + "/inc/assistant.php", "Parent page helper; bridge/guards in assistant service", "crm_intake (handoff)"),
    "db_map": ("#19 db-map", "ABSENT", "Private admin tool", "none"),
    "donut": ("#20 Donut browser profiles", "ABSENT", "Private test tool", "none"),
    "folder_preview": ("#21 folder-preview", "ABSENT", "Private admin tool", "none"),
    "local_gpu": ("#22 Local GPU lane", "ABSENT", "Private batch tool", "none"),
    "intelligence_chain": ("#23 Intelligence Chain (forecast/causal)", "ABSENT", "Forecast outputs", "forecasts"),
    "paperclip": ("#24 yousell-admin / Paperclip", "sources/yousell-admin/current", "Not a theme dependency", "none"),
    "ads": ("#25 Ads engines", "ABSENT", "Marketing on hold", "none"),
    "upi": ("UPI registry and resolver", T2X + "/identity_stamp/; " + T2X + "/upi_keys.py; " + T2X + "/page_gate/gate_upi_identity.py", "RESOLVED-only identity; upi server-private (T2XB_Identity)", "identity_resolve"),
    "udmc": ("UDMC v4 connector", "ABSENT (proposal)", "Future price/stock publication", "catalogue_offers"),
    "scraper": ("Scraper platform (scraper.exsel.ai)", "ABSENT", "Match engine behind exsel.io", "match_offers"),
    "payments": ("Payment platform (pod-engine, Exsel Payment Bridge)", OWN + "/exsel-payment-bridge/", "Not activated; theme shows gated checkout", "none"),
    "shipping_dhl": ("Checkout/DHL via Apps Script", SRC + "/apps_script", "Delivery-included copy; tracking later", "none"),
    "crm": ("DM CRM intake / Chatwoot handoff", "ABSENT", "Local private request records until intake exists", "crm_intake"),
    "consent": ("Consent and trackers", REF + "/inc/seo.php (no trackers); " + OWN + "/ff-amz-privacy.php", "No tracker is enqueued by the family; trackers gate closed", "none"),
    "entitlements": ("Entitlements / billing", "ABSENT", "Local per-site grants (user meta) with expiry", "none"),
    "report_worker": ("YouSell report worker + protected downloads", SRC + "/integrations/yousell/mu-plugins/", "Signed expiring downloads in bridge", "report_delivery"),
    "trend_score": ("Roshni trend score service (R-1/R-2)", "ABSENT (E:\\Roshni-pins not in repo)", "Trend view with confidence/risk separate", "trend_scores"),
    "portfolio": ("Group portfolio / showcase cards", "ABSENT (website/src not in repo)", "Private-preview portfolio with default-off public allowlist", "none"),
    "kernel": ("Composite AI iPaaS kernel / Simulator", "ABSENT", "Not exposed", "none"),
}

R = []


def row(site, key, cite, surface, status, config, deps, tests, owner, contract=None, evidence=None, capability=None):
    name, repo, cap, con = CATALOGUE[key]
    R.append({
        "site": site, "module": key, "name": name, "brief_citation": cite,
        "repo_evidence": evidence or repo, "reusable_capability": capability or cap,
        "adapter_contract": contract or con, "ui_surface": surface, "configuration": config,
        "status": status, "dependencies": deps, "test_evidence": tests, "owner_decision": owner,
    })


PRIVATE = "Private admin/governance dependency: no public widget by design"
UNIT = "tests/test_bridge_core.py"
REND = "tests/test_render.py"
RST = "tests/test_rest.py"


def common(site, cite):
    for k in ("hq_dispatcher", "control_room", "second_brain", "db_map", "donut", "folder_preview", "local_gpu", "paperclip", "kernel"):
        row(site, k, cite, PRIVATE, "NOT_APPLICABLE", "none", "-", "n/a (no surface)", "-")
    row(site, "consent", cite, "No tracker markup emitted; gate 'trackers' closed", "IMPLEMENTED_LOCAL", "gates.trackers=false", "-", REND + " (no tracker scripts)", "Founder/marketing: consent banner + tracker approval")
    row(site, "ads", cite, "None: marketing hold", "BLOCKED_EXTERNAL", "gates.marketing=false", "Marketing hold lift", REND, "Founder")


# P1 Envision Connect (P1 section 3)
c = "P1 §3"
common("P1", c)
row("P1", "theme2exsel", c, "Parent runs directly (no child): home/search/PDP/cart and existing mu-plugin workflows unchanged", "IMPLEMENTED_LOCAL", "active theme theme2exsel; home.template=parent_direct", "-", REND + " (stylesheet guard, parent home); browser pixel compare", "-")
row("P1", "set_prices", c + "; §6 MVP 1", "None from this kit: existing envision-pricing-bridge/cart-price-guard mu-plugins keep control", "BLOCKED_EXTERNAL", "commerce.mode=unchanged", "Tier-price-0 fix (pricing owner)", UNIT + " (T2XB_Price available for reuse)", "Pricing owner")
for k in ("fms", "fetch_suppliers", "keepa", "scoring", "funnel", "itscope"):
    row("P1", k, c, "None directly; feeds catalogue_offers fields (never cost/supplier)", "ADAPTER_READY" if k != "itscope" else "BLOCKED_EXTERNAL", "T2XB_ENDPOINT_CATALOGUE_OFFERS unset", "Backend contract", UNIT + " (field allowlist)", "Feed owner (none named)")
row("P1", "media360", c, "Parent PDP m360 panels", "IMPLEMENTED_LOCAL", "parent", "Media360 batch (held)", "parent harnesses (inherited)", "Controller hold on next batch")
row("P1", "upi", c + "; §6 MVP 2", "None from this kit (existing publication path)", "BLOCKED_EXTERNAL", "-", "UPI PRs 958/973/974", UNIT, "Registry owner")
row("P1", "assistant", c, "Parent helper and existing envision-assistant mu-plugins, unchanged", "IMPLEMENTED_LOCAL", "parent t2x_assistant_endpoint", "Handoff not built", REND, "Founder: DPIA, spend ceiling")
row("P1", "crm", c + " gaps", "Existing /trade-enquiry/ workflow (envision-enquiries.php, envision-enquiry-record.php), unchanged", "IMPLEMENTED_LOCAL", "active stylesheet must stay theme2exsel", "CRM intake for real handoff", REND + " (stylesheet guard)", "CRM owner", evidence=OWN + "/envision-connect/mu-plugins/envision-enquiries.php")
row("P1", "shipping_dhl", c, "Existing checkout/DHL path, unchanged", "BLOCKED_EXTERNAL", "-", "UPI on DHL tracker PR 971", "-", "Ops")
row("P1", "payments", c + "; §6 Next", "None: quote-only", "BLOCKED_EXTERNAL", "gates.card_payments=false", "Payment bridge gates", REND, "Founder")
row("P1", "udmc", c, "None", "BLOCKED_EXTERNAL", "-", "UDMC PR", "-", "UDMC owner")
row("P1", "spine", c + " gaps", "None (P1)", "BLOCKED_EXTERNAL", "-", "Scheduler disabled", "-", "Spine owner")
row("P1", "entitlements", c, "Existing WooCommerce trade account, unchanged", "NOT_APPLICABLE", "-", "-", "-", "-")

# P10 exsel.shop (P10 section 3)
c = "P10 §3"
common("P10", c)
row("P10", "theme2exsel", c, "Retail home, delivery/tax, returns, help; parent PDP", "IMPLEMENTED_LOCAL", "child theme2exsel-exsel-shop", "-", REND, "-")
row("P10", "media360", c, "Parent PDP", "IMPLEMENTED_LOCAL", "parent", "-", "inherited", "-")
for k in ("keepa", "fms", "fetch_suppliers", "funnel"):
    row("P10", k, c, "Catalogue fields only", "ADAPTER_READY", "endpoint unset", "US cost basis not started", UNIT, "US pricing lane owner")
row("P10", "itscope", c, "None", "BLOCKED_EXTERNAL", "-", "ITScope acceptance", "-", "Owner")
row("P10", "set_prices", c, "Catalogue price badge: Price on request until gates", "ADAPTER_READY", "gates.us_pricing=false", "Founder US GP rules (§11 item 5)", UNIT + "; " + REND, "Founder")
row("P10", "assistant", c, "help: assistant not connected", "BLOCKED_EXTERNAL", "-", "Assistant stack for shop", REND, "Owner")
row("P10", "upi", c + "; §1 hygiene", "Catalogue shows RESOLVED only", "ADAPTER_READY", "identity meta", "Registry", UNIT + "; " + REND, "Registry owner")
row("P10", "payments", c + " gaps; §6", "Server-side purchase guard blocks add-to-cart, checkout and pay-for-order while gates are closed", "IMPLEMENTED_LOCAL", "commerce.mode=gated (checkout, card_payments, us_pricing, us_tax_matrix)", "GP1-GP10 + Gate B; legal entity text", RST + " (PurchaseGuard)", "Founder")
row("P10", "shipping_dhl", c, "Delivery estimate: unavailable until lead times", "ADAPTER_READY", "-", "Supplier lead times", REND, "Ops")
row("P10", "udmc", c, "None", "BLOCKED_EXTERNAL", "-", "UDMC R6", "-", "UDMC owner")

# P4 YouSell (P4 section 3 table)
c = "P4 §3"
common("P4", c)
row("P4", "theme2exsel", c, "Existing approved child Theme2Exsel Services kept active (report finder, checkout hand-off, CF7, order-page downloads); no new P4 child", "IMPLEMENTED_LOCAL", "home.template=existing_child; theme theme2exsel-services", "-", "tests/test_compat.py (real child + mu-plugins); " + REND + " (services home renders)", "-", evidence=SRC + "/integrations/yousell/theme2exsel-services/style.css")
row("P4", "keepa", c + "; §6 exception", "None in the kit (existing report finder presents packages); purchase guard keeps 4353/4352 plus live _ys_on_sale openings", "IMPLEMENTED_LOCAL", "gates.two_package_exception (founder 2026-12-13); commerce.live_gate", "Keepa terms (risk accepted, not licensed)", RST + " (PurchaseGuard)", "Founder per additional package")
row("P4", "revenue_calc", c, "None (report content)", "BLOCKED_EXTERNAL", "-", "Report worker", "-", "P4 owner")
row("P4", "media360", c, "None (report content)", "BLOCKED_EXTERNAL", "-", "-", "-", "P4 owner")
row("P4", "provider_adapters", c, "None (pinned Apify build in worker)", "BLOCKED_EXTERNAL", "-", "Adapter live check", "-", "P4 owner")
row("P4", "funnel", c, "None", "NOT_APPLICABLE", "-", "-", "-", "-")
row("P4", "fms", c, "None", "NOT_APPLICABLE", "-", "-", "-", "-")
row("P4", "upi", c + "; §6", "Unmatched lines labelled in reports (worker side)", "ADAPTER_READY", "identity_resolve", "UPI acceptance (gate condition 2)", UNIT, "Registry owner")
row("P4", "report_worker", c + " Provides", "[t2xb_order_upload] writes the existing intake contract (ys_intake_table/ys_workflow_validate, JSON in ys_intake_directory, _ys_intake_ref/_ys_intake_owner) for paid, owned, eligible orders; [t2xb_reports] lists every authorised _ys_reports across all order pages", "IMPLEMENTED_LOCAL", "gates.intake_upload; shortcodes", "Worker (e5_orders.php) unchanged", RST + " (P4Intake, real mu-plugin code); " + REND, "P4 owner: hosted runner", evidence=SRC + "/integrations/yousell/mu-plugins/yousell-workflows.php")
row("P4", "payments", c, "Server-side purchase guard: 4353/4352 and live _ys_on_sale openings; Class C never (cart, classic and Store API checkout, pay-for-order)", "IMPLEMENTED_LOCAL", "commerce.mode=allowlist + live_gate", "Existing Stripe set-up (not touched)", RST + " (PurchaseGuard); tests/test_compat.py", "-")
row("P4", "crm", c + " gaps", "None", "BLOCKED_EXTERNAL", "gates.crm=false", "DM CRM workspace", "-", "Founder")

# P5 exsel.ai (P5 section 3.1 layers + governance rail)
c = "P5 §3.1"
common("P5", c)
for k, layer in (("fms", "L1"), ("fetch_suppliers", "L1"), ("keepa", "L1"), ("capture_pump", "L1"), ("provider_adapters", "L1"), ("itscope", "L1"), ("scraper", "L1")):
    row("P5", k, c + " " + layer + " Connect", "Compound iPaaS page (described, not exposed)", "BLOCKED_EXTERNAL", "-", "Tenant ingestion not built", "-", "exsel.ai owner")
row("P5", "upi", c + " L2 Ground", "Compound iPaaS: unmatched report via job outputs", "ADAPTER_READY", "identity_resolve", "Live read-only resolve check (§11 item 5)", UNIT, "Founder Gate B")
row("P5", "scoring", c + " L2", "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P5", "media360", c + " L2", "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P5", "funnel", c + " L3", "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P5", "intelligence_chain", c + " L3", "Predictive AI: forecasts (shadow) panel", "ADAPTER_READY", "T2XB_ENDPOINT_FORECASTS unset; entitlement unit.predictive", "Intelligence Chain acceptance", REND + " (entitlement states, preview label)", "exsel.ai owner")
row("P5", "spine", c + " L3", "Compound iPaaS: job receipts panel", "ADAPTER_READY", "T2XB_ENDPOINT_JOB_RECEIPTS unset", "Spine acceptance", REND, "Spine owner")
row("P5", "set_prices", c + " L4", "None for tenants (own-store writes outside authority)", "NOT_APPLICABLE", "gates.own_store_writes hard-closed", "-", UNIT, "-")
row("P5", "revenue_calc", c + " L4", "None (US fee model absent)", "BLOCKED_EXTERNAL", "-", "US fee models", "-", "Founder")
row("P5", "theme2exsel", c + " L4", "Unit pages, workspace, governance", "IMPLEMENTED_LOCAL", "child theme2exsel-exsel-ai", "-", REND, "-")
row("P5", "assistant", c + " L4", "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P5", "udmc", c + " L4", "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P5", "entitlements", "P5 §6 Next", "Per-unit access states (active/missing/expired) + workspace", "IMPLEMENTED_LOCAL", "user meta t2xb_entitlements[P5]", "Billing (gate closed)", UNIT + "; " + REND, "Founder: unit pricing")
row("P5", "kernel", c + " L3", "Output packages / prescriptive plans panels (merchant writes hard-closed)", "ADAPTER_READY", "output_packages, prescriptive_plans contracts", "Kernel runtime acceptance", REND + " (merchant connection disabled)", "exsel.ai owner", contract="output_packages; prescriptive_plans")

# P6 Roshni (P6 section 3)
c = "P6 §3"
common("P6", c)
row("P6", "trend_score", c + " Provides; §6", "Trends, unlinked trends, saved research", "ADAPTER_READY", "T2XB_ENDPOINT_TREND_SCORES unset", "Trend feed acceptance", REND + " (unavailable not zero, risk separate)", "P6 owner")
row("P6", "provider_adapters", c, "None (channels show Unavailable)", "BLOCKED_EXTERNAL", "-", "Permitted social source (§11 item 3)", REND, "Founder")
for k in ("media360", "keepa", "capture_pump", "intelligence_chain", "funnel", "fms"):
    row("P6", k, c, "Score inputs upstream only", "BLOCKED_EXTERNAL", "-", "R-2 schema not applied", "-", "P6 owner")
row("P6", "upi", c + "; §6 MVP 4", "Linked/unlinked badge; pins only for RESOLVED", "ADAPTER_READY", "identity via trend_scores.identity_status", "Registry", REND, "Registry owner")
row("P6", "theme2exsel", c, "Mobile, English/Urdu (RTL), pin preview gated", "IMPLEMENTED_LOCAL", "child theme2exsel-roshni-pins", "-", REND + " (dir=rtl)", "-")
row("P6", "payments", "P6 §10", "None (subscriptions off)", "BLOCKED_EXTERNAL", "gates.subscriptions=false", "SBP-licensed rail", "-", "Founder")

# P7 Digital Mindset (P7 section 3)
c = "P7 §3"
common("P7", c)
row("P7", "theme2exsel", c, "Showcase home, projects, platform, case studies, about, work with us", "IMPLEMENTED_LOCAL", "child theme2exsel-digitalmindset", "-", REND, "-")
row("P7", "crm", c + " Provides", "Enquiry form disabled (no false capture claim)", "ADAPTER_READY", "gates.enquiry_intake=false; crm_intake contract", "DM CRM intake endpoint", RST + " (closed gate refused)", "Founder/CRM owner")
row("P7", "assistant", c, "None yet", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P7", "portfolio", c + "; §11 item 1", "Projects: empty publicly; editors see labelled private preview", "IMPLEMENTED_LOCAL", "gates.portfolio_public=false; portfolio.public_allowlist=[]", "Founder portfolio ruling", REND + " (no named cards public)", "Founder")
row("P7", "control_room", "P7 §6 MVP 4", "Claims register panel: no figure without source/date/approver", "IMPLEMENTED_LOCAL", "-", "-", REND, "Founder approves each figure", capability="Claims register discipline")

# P8 exsel.io (P8 section 3)
c = "P8 §3"
common("P8", c)
row("P8", "theme2exsel", c, "Profit Sheet, Match API docs, Watch, custom feeds, plans, usage", "IMPLEMENTED_LOCAL", "child theme2exsel-exsel-io", "-", REND, "-")
row("P8", "scraper", c, "Profit Sheet: CSV and XLSX parsed locally, invalid rows listed with reasons; matching via match_offers", "ADAPTER_READY", "T2XB_ENDPOINT_MATCH_OFFERS unset; local parse works", "Gate 0 certification", UNIT + " (csv/xlsx parse); " + RST + " (uploads, concurrency); " + REND, "exsel.io owner")
row("P8", "upi", c, "Matched/unmatched per line; no product id field (D7)", "ADAPTER_READY", "identity_resolve", "Live resolve check", UNIT + "; " + REND + " (fixture upi never rendered)", "Founder D7")
row("P8", "fms", c, "None (supplier cost never output)", "NOT_APPLICABLE", "-", "-", UNIT, "-")
row("P8", "keepa", c, "None (no raw resale)", "BLOCKED_EXTERNAL", "-", "D4 data-rights", "-", "Founder")
row("P8", "provider_adapters", c, "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P8", "revenue_calc", c + "; §6 fee models", "Margin column: Not calculated unless fee_models_accepted", "IMPLEMENTED_LOCAL", "fee_models_accepted=[]", "US fee models + reference cases", REND, "Founder")
row("P8", "media360", c, "None", "NOT_APPLICABLE", "-", "-", "-", "-")
row("P8", "itscope", c, "None (internal later)", "NOT_APPLICABLE", "-", "-", "-", "-")
row("P8", "entitlements", "P8 §6", "Plan/usage states; plans shown as proposed", "IMPLEMENTED_LOCAL", "user meta grants", "Billing D6", REND, "Founder C2")

# P9 exsel.trade (P9 section 3)
c = "P9 §3"
common("P9", c)
row("P9", "theme2exsel", c, "Opportunities, saved lists, quote, how it works, contact; noindex", "IMPLEMENTED_LOCAL", "child theme2exsel-exsel-trade", "-", REND, "-")
for k in ("scoring", "funnel"):
    row("P9", k, c, "Lot ranking upstream; no score weights shown", "ADAPTER_READY", "catalogue_offers", "Funnel later slices", UNIT, "Owner")
for k in ("fms", "fetch_suppliers"):
    row("P9", k, c, "None (supplier identity/cost private)", "ADAPTER_READY", "catalogue_offers", "US supply route", UNIT, "Owner")
row("P9", "itscope", c, "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P9", "media360", c, "Demand evidence band field", "ADAPTER_READY", "demand_band meta", "US Media360 runs", REND, "Owner")
row("P9", "keepa", c, "Demand evidence only", "ADAPTER_READY", "-", "-", "-", "-")
row("P9", "capture_pump", c, "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P9", "revenue_calc", c, "Resale margin: hidden until US fee model accepted", "IMPLEMENTED_LOCAL", "gates.resale_margin=false", "US Amazon.com fee model", REND, "Founder")
row("P9", "set_prices", c, "Lots show Price on request (no GBP conversion)", "IMPLEMENTED_LOCAL", "gates.prices_public=false", "US quote-pricing model", UNIT + " (currency mismatch)", "Founder §11 item 7")
row("P9", "assistant", c, "None", "BLOCKED_EXTERNAL", "-", "-", "-", "-")
row("P9", "upi", c + " gaps", "Lots shown only when RESOLVED", "BLOCKED_EXTERNAL", "-", "exsel.trade not a registered store", UNIT, "Registry owner")
row("P9", "crm", "P9 §6", "Quote form: local private record; disabled while trading closed", "IMPLEMENTED_LOCAL", "gates.quote_intake + trading_open", "Legal approval", RST, "Founder + counsel")
row("P9", "payments", "P9 §1", "Server-side purchase guard: nothing purchasable (gateways off, permanent)", "IMPLEMENTED_LOCAL", "commerce.mode=closed; gates.payments permanent", "-", RST + " (PurchaseGuard)", "-")

ROWS = [r for r in R if r]
