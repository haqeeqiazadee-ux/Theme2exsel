"""Every E5 seller-service plan discussed in the 2026-10-25..27 session, with its UK keyword seeds (data only).

Used by e5_demand_matrix_fetch.py (DataForSEO calls) and e5_demand_matrix_score.py (the ranking matrix).
status: current (on the validated list v2), candidate (proposed data package), dropped (discussed, then removed).
cls: delivery class A data / B data + review / C manual. own_pids: itsprime.co.uk product IDs whose genuine paid
lines (e5_sales_paid_bands_2026-10-27.json) count as own purchase evidence. variant_of: a plan whose demand is the
same market as another plan (a bundle or channel variant), so it cannot justify a page on its own.
Seeds are short UK English head terms; DataForSEO Labs returns every tracked phrase that contains each seed.
"""
from __future__ import annotations

# Applied to every plan: job, login, training, media and non-UK queries are not demand for a UK seller service.
GLOBAL_EXCLUDE = (
    r"\b(jobs?|careers?|salary|salaries|hiring|vacanc\w*|work from home|login|log in|sign in|signin|apk|"
    r"customer service|phone number|contact number|helpline|reddit|youtube|course|courses|training|book|pdf|"
    r"usa|india|pakistan|canada|australia|dubai|uae|nigeria|philippines|germany|france|spain|italy|japan|"
    r"mexico|\.com|stock price|share price|shares|news)\b"
)

PLANS: list[dict] = [
    # ---- current: validated list v2 ----
    {"id": "account_setup", "name": "Account set-up for Amazon, eBay or TikTok Shop", "status": "current", "cls": "C",
     "price": 89, "own_pids": ["39251", "39239", "39246", "39258", "45002"],
     "seeds": ["amazon seller account", "set up amazon seller account", "tiktok shop seller", "tiktok shop setup",
               "ebay seller account", "ebay shop setup"],
     "exclude": r"suspend|deactivat|reinstat|appeal|delet|clos|hack|manag|agency|ppc|fees?\b|central"},
    {"id": "wholesale_setup", "name": "Wholesale set-up for Amazon", "status": "current", "cls": "C", "price": 149,
     "own_pids": [], "seeds": ["amazon ungating", "amazon category approval", "amazon brand approval", "ungated",
                              "amazon wholesale account"], "exclude": r"supplier|list\b"},
    {"id": "brand_setup", "name": "Brand set-up for Amazon", "status": "current", "cls": "C", "price": 149,
     "own_pids": [], "seeds": ["amazon brand registry", "brand registry", "amazon brand store"],
     "exclude": r"support|contact|complaint"},
    {"id": "dropship_one", "name": "Dropship set-up, one marketplace", "status": "current", "cls": "C", "price": 149,
     "own_pids": ["39544", "39549"], "seeds": ["amazon dropshipping", "ebay dropshipping", "dropshipping on amazon",
                                              "dropshipping on ebay", "tiktok dropshipping"],
     "exclude": r"supplier"},
    {"id": "dropship_bundle", "name": "Dropship set-up, Amazon + eBay", "status": "current", "cls": "C", "price": 209,
     "own_pids": ["39552"], "variant_of": "dropship_one", "seeds": [], "exclude": ""},
    {"id": "supplier_list_analysis", "name": "Supplier price-list analysis", "status": "current", "cls": "A", "price": 49,
     "own_pids": [], "seeds": ["wholesale list", "supplier list", "price list analysis", "selleramp",
                              "tactical arbitrage", "buybotpro", "wholesale scanner"], "exclude": ""},
    {"id": "profit_passports", "name": "Profit passports, 10-pack", "status": "current", "cls": "A", "price": 49,
     "own_pids": [], "seeds": ["amazon fba calculator", "amazon profit calculator", "fba calculator",
                              "amazon fee calculator", "amazon seller calculator"], "exclude": ""},
    {"id": "research_brief", "name": "Product research brief", "status": "current", "cls": "A", "price": 79,
     "own_pids": ["24370", "26364"], "seeds": ["amazon product research", "winning products",
                                              "best products to sell on amazon", "what to sell on amazon",
                                              "products to sell on amazon"], "exclude": ""},
    {"id": "catalogue", "name": "Product catalogue edition", "status": "current", "cls": "A", "price": 39,
     "own_pids": [], "seeds": ["wholesale products to sell on amazon", "amazon wholesale product list",
                              "amazon product list"], "exclude": ""},
    {"id": "brand_target_list", "name": "Brand target list", "status": "current", "cls": "A", "price": 79,
     "own_pids": [], "seeds": ["wholesale brands", "brand distributors", "brands to sell on amazon",
                              "wholesale distributors uk"], "exclude": ""},
    {"id": "verified_supplier", "name": "Verified supplier report", "status": "current", "cls": "B", "price": 149,
     "own_pids": [], "seeds": ["wholesale suppliers uk", "authorised distributor", "amazon wholesale suppliers",
                              "uk wholesale suppliers", "verified suppliers"], "exclude": ""},
    {"id": "listing_gap", "name": "Listing gap report", "status": "current", "cls": "A", "price": 39, "own_pids": [],
     "seeds": ["amazon listing optimisation", "amazon listing optimization", "amazon listing audit", "amazon seo",
               "amazon keyword research"], "exclude": r"ppc|advert"},
    {"id": "route_plan", "name": "Fulfilment route plan", "status": "current", "cls": "A", "price": 79, "own_pids": [],
     "seeds": ["fba vs fbm", "amazon fba fees", "fbm amazon", "fulfilment by amazon", "amazon fulfilment fees"],
     "exclude": ""},
    {"id": "expansion_check", "name": "Marketplace expansion check", "status": "current", "cls": "A", "price": 79,
     "own_pids": [], "seeds": ["sell on tiktok shop", "sell on ebay", "sell on amazon", "selling on tiktok shop",
                              "selling on ebay", "selling on amazon uk"], "exclude": ""},
    {"id": "listing_aplus", "name": "Listing + A+ content", "status": "current", "cls": "C", "price": 249,
     "own_pids": [], "seeds": ["amazon a+ content", "a+ content", "amazon listing service", "amazon product listing",
                              "amazon product photography", "amazon listing images"], "exclude": ""},
    {"id": "audit", "name": "Account and margin audit", "status": "current", "cls": "B", "price": 99, "own_pids": [],
     "seeds": ["amazon account audit", "amazon seller audit", "amazon consultant", "amazon fba consultant",
               "amazon account health"], "exclude": ""},
    {"id": "appeal", "name": "Account appeal", "status": "current", "cls": "C", "price": 499, "own_pids": [],
     "seeds": ["amazon account suspended", "amazon seller account suspended", "amazon suspension",
               "amazon plan of action", "amazon account deactivated", "amazon appeal"], "exclude": ""},
    {"id": "reinstatement", "name": "Single-listing reinstatement", "status": "current", "cls": "C", "price": 199,
     "own_pids": [], "seeds": ["amazon listing reinstatement", "asin reinstatement", "amazon listing removed",
                              "amazon listing suppressed", "amazon listing deactivated", "ip complaint amazon"],
     "exclude": ""},
    {"id": "management", "name": "30-day management block, one channel", "status": "current", "cls": "C",
     "price": 149, "own_pids": ["39260", "45020"],
     "seeds": ["amazon account management", "amazon agency", "tiktok shop agency", "tiktok shop management",
               "ebay account management", "ebay agency"], "exclude": r"ppc|advertis"},
    {"id": "ppc_block", "name": "30-day PPC block", "status": "current", "cls": "C", "price": 99, "own_pids": [],
     "seeds": ["amazon ppc", "amazon advertising agency", "amazon sponsored ads", "amazon ppc management"],
     "exclude": r"strategy|keyword|budget|calculator"},
    {"id": "wholesale_block", "name": "30-day wholesale sourcing + management", "status": "current", "cls": "B",
     "price": 179, "own_pids": ["24375"], "seeds": ["amazon wholesale", "amazon wholesale management",
                                                   "amazon wholesale business"],
     "exclude": r"supplier|list\b|products?\b|account\b"},
    {"id": "pl_management", "name": "30-day private label management", "status": "current", "cls": "C", "price": 269,
     "own_pids": ["39256", "26362", "37449", "24379"],
     "seeds": ["private label management", "amazon brand management", "amazon brand agency",
               "amazon private label agency"], "exclude": ""},
    {"id": "launch_kit", "name": "Launch kit", "status": "current", "cls": "C", "price": 549, "own_pids": [],
     "seeds": ["amazon product launch", "amazon launch service", "launch product on amazon", "amazon fba launch"],
     "exclude": r"strategy|plan\b"},
    # ---- candidates: proposed data packages on LIVE_PROVED workflows ----
    {"id": "ppc_plan", "name": "PPC keyword and budget plan", "status": "candidate", "cls": "A", "price": 49,
     "own_pids": [], "seeds": ["amazon ppc strategy", "amazon ppc keyword", "amazon ppc budget",
                              "amazon advertising strategy", "amazon ppc calculator"], "exclude": ""},
    {"id": "competitor_storefront", "name": "Competitor storefront report", "status": "candidate", "cls": "A",
     "price": 79, "own_pids": [], "seeds": ["amazon competitor analysis", "amazon seller storefront",
                                           "reverse sourcing", "amazon competitor research", "amazon seller lookup"],
     "exclude": r"influencer"},
    {"id": "listing_watch", "name": "30-day listing watch", "status": "candidate", "cls": "A", "price": 49,
     "own_pids": [], "seeds": ["amazon buy box", "amazon hijacker", "amazon listing hijack", "amazon rank tracker",
                              "buy box monitoring"], "exclude": ""},
    {"id": "repricing", "name": "Repricing advice report", "status": "candidate", "cls": "A", "price": 39,
     "own_pids": [], "seeds": ["amazon repricer", "amazon repricing", "repricer", "repricing software"],
     "exclude": ""},
    {"id": "reorder_forecast", "name": "Reorder forecast", "status": "candidate", "cls": "A", "price": 49,
     "own_pids": [], "seeds": ["amazon inventory management", "inventory forecasting", "amazon restock",
                              "fba inventory", "stock forecasting"], "exclude": ""},
    {"id": "excess_stock", "name": "Excess stock plan", "status": "candidate", "cls": "A", "price": 49, "own_pids": [],
     "seeds": ["amazon excess inventory", "amazon liquidation", "fba liquidation", "excess stock",
               "amazon storage fees", "amazon long term storage"], "exclude": r"pallet|buy|returns? pallet"},
    {"id": "supplier_switch", "name": "Supplier switch comparison", "status": "candidate", "cls": "A", "price": 49,
     "own_pids": [], "seeds": ["alternative suppliers", "compare suppliers", "supplier comparison",
                              "cheaper supplier"], "exclude": ""},
    {"id": "po_plan", "name": "Purchase order plan", "status": "candidate", "cls": "A", "price": 49, "own_pids": [],
     "seeds": ["inventory budget", "stock purchasing", "purchase planning", "inventory planning",
               "reorder quantity"], "exclude": ""},
    {"id": "launch_blueprint", "name": "Launch blueprint", "status": "candidate", "cls": "A", "price": 79,
     "own_pids": [], "seeds": ["amazon launch strategy", "amazon product launch strategy", "product launch plan",
                              "amazon launch plan"], "exclude": ""},
    {"id": "portfolio_scoreboard", "name": "Portfolio scoreboard", "status": "candidate", "cls": "A", "price": 49,
     "own_pids": [], "seeds": ["amazon sales analytics", "amazon seller analytics", "amazon product performance",
                              "amazon business report"], "exclude": ""},
    # ---- dropped earlier in the session ----
    {"id": "pl_launch", "name": "Private label launch (milestones)", "status": "dropped", "cls": "C", "price": 2499,
     "block": "rules 1 and 3 (milestone billing, open-ended scope); returns only as a prepaid fixed-scope package",
     "own_pids": [], "seeds": ["amazon private label", "private label amazon", "start private label",
                              "private label products"], "exclude": r"supplier|manufactur|agency|management"},
    {"id": "pl_sourcing", "name": "Private label sourcing, per product", "status": "dropped", "cls": "C", "price": 299,
     "own_pids": [], "seeds": ["private label manufacturers", "private label suppliers", "sourcing agent",
                              "product sourcing", "manufacturers uk"], "exclude": ""},
    {"id": "fulfilment_3pl", "name": "3PL fulfilment (rate card)", "status": "dropped", "cls": "C", "price": None,
     "block": "rule 6 (custody of goods); stays a partner-warehouse referral", "own_pids": [], "seeds": ["3pl", "fulfilment centre", "fulfilment services", "ecommerce fulfilment",
                              "order fulfilment", "prep centre"], "exclude": ""},
    # candidate added 2026-10-27 (founder): the rule-6-compliant form of 3PL, a free partner-warehouse referral page.
    # Same search market as the dropped rate card; free to sellers. Model B: a partner pays a one-off fee only once an
    # introduced seller becomes its paying client (candidate doc §3).
    {"id": "3pl_referral", "name": "UK 3PL referral page (partner warehouses)", "status": "candidate", "cls": "A",
     "price": None, "service_only": True, "own_pids": [], "seeds": ["3pl", "fulfilment centre", "fulfilment services", "ecommerce fulfilment",
                                             "order fulfilment", "prep centre"], "exclude": ""},
    {"id": "fba_reimbursement", "name": "FBA reimbursement audit (M23, DATA_GAP)", "status": "dropped", "cls": "A",
     "price": None, "block": "M23 is DATA_GAP and the market fee is a share of recovery (rule 4)", "own_pids": [], "seeds": ["fba reimbursement", "amazon reimbursement", "amazon lost inventory",
                                             "amazon fba refund"], "exclude": r"customer|order refund"},
    {"id": "restriction_check", "name": "Restriction and IP check (M07)", "status": "dropped", "cls": "A", "price": None,
     "own_pids": [], "seeds": ["amazon restricted products", "amazon ip complaint", "amazon gated categories",
                              "amazon restricted brands", "amazon hazmat"], "exclude": ""},
]

# Relevance rules (added 2026-10-27 after the first pass counted energy-supplier, car-sale and bike-suspension
# searches). A keyword counts for a plan only if it matches EVERY regex in "require" and none in "exclude" (on top
# of GLOBAL_EXCLUDE and the plan's own "exclude"). MARKET = selling on a marketplace; the rule is conservative on
# purpose: generic searches with no seller context are not counted as demand for a seller service.
MARKET = r"\b(amazon|ebay|tiktok|fba|fbm|asin|marketplace|e-?commerce|online (shop|store|seller)|seller central)\b"
CONSUMER = (r"\b(car|cars|vehicle|clothes|clothing|furniture|phone|iphone|tickets?|books?|vinyl|lego|cards?|coins?|"
            r"stamps?|house|gold|watch|watches|shoes|bike|items?|stuff|used|second hand|old|mystery|return box|"
            r"cardboard|moving box)\b")
RELEVANCE: dict[str, dict] = {
    "account_setup": {"require": [MARKET, r"account|seller|shop|store|regist|set ?up|setting up|create|open|start"]},
    "wholesale_setup": {"require": [MARKET, r"ungat|gated|approval|category|wholesale account"]},
    "brand_setup": {"require": [r"\bamazon\b", r"brand regist|brand store"]},
    "dropship_one": {"require": [MARKET, r"drop ?ship"]},
    "supplier_list_analysis": {"require": [r"\b(amazon|fba|selleramp|tactical arbitrage|buybotpro|scanner|scanning)\b",
                                           r"list|scan|selleramp|tactical arbitrage|buybotpro|analys"],
                               "exclude": r"energy|booker|costco|makro"},
    "profit_passports": {"require": [MARKET, r"calculat|profit|margin|fee"]},
    "research_brief": {"require": [MARKET, r"product|research|sell|winning"], "exclude": CONSUMER},
    "catalogue": {"require": [MARKET, r"wholesale|product list|products to sell|list"]},
    "brand_target_list": {"require": [MARKET, r"brand|distribut|wholesale"]},
    "verified_supplier": {"require": [r"supplier|distribut|wholesale",
                                      r"\b(amazon|fba|ebay|tiktok|resell\w*|authori[sz]ed|verified|trusted|legit\w*|reliable|genuine)\b"]},
    "listing_gap": {"require": [MARKET, r"listing|seo|keyword|optimi"]},
    "route_plan": {"require": [r"\b(fba|fbm|amazon|fulfil\w*|fulfill\w*|prep cent\w*)\b", r"fee|cost|vs\b|fulfil|fulfill|prep"]},
    "expansion_check": {"require": [MARKET, r"\bsell|selling|seller"], "exclude": CONSUMER},
    "listing_aplus": {"require": [MARKET, r"a\+|a plus|listing|photograph|image|content|ebc|enhanced brand"]},
    "audit": {"require": [MARKET, r"audit|consult|health|review"]},
    "appeal": {"require": [r"\bamazon\b", r"suspen|deactivat|appeal|plan of action|\bpoa\b|reinstat|banned"],
               "exclude": r"bike|mountain|fork|seat|car\b|truck|shock|coilover|ovex|lift kit|bridge|trailer|scooter"},
    "reinstatement": {"require": [r"\bamazon\b", r"listing|asin|suppress|removed|reinstat|ip complaint|infring"]},
    "management": {"require": [MARKET, r"agency|agencies|manag|consult|marketing"]},
    "ppc_block": {"require": [r"\bamazon\b", r"ppc|sponsored|advertis|\bads?\b"]},
    "wholesale_block": {"require": [r"\bamazon\b", r"wholesale"],
                        "exclude": r"food|sweet|snack|drink|clearance|bulk|toilet|paper|grocer|cheap|discount|pallet"},
    "pl_management": {"require": [r"\b(amazon|fba|private label)\b", r"manag|agency|agencies"]},
    "launch_kit": {"require": [r"\b(amazon|fba)\b", r"launch"]},
    "ppc_plan": {"require": [r"\bamazon\b", r"ppc|advertis|sponsored", r"strateg|keyword|budget|calculat|plan|bid"]},
    "competitor_storefront": {"require": [MARKET, r"competitor|storefront|reverse sourc|seller lookup|seller search|spy"]},
    "listing_watch": {"require": [r"\bamazon\b", r"buy box|hijack|rank track|monitor|alert|listing change"],
                      "exclude": CONSUMER + r"|buy box on amazon|buy boxes"},
    "repricing": {"require": [r"repric"]},
    "reorder_forecast": {"require": [MARKET, r"\b(amazon|fba|inventory|stock)\b", r"forecast|reorder|restock|replenish|inventory manag|inventory plan"],
                         "exclude": r"stock market|stock price|stocks\b|share|trading|crypto|weather"},
    "excess_stock": {"require": [r"\b(amazon|fba|ebay|excess stock|surplus stock|overstock)\b", r"excess|surplus|overstock|liquidat|storage fee|long term storage"],
                     "exclude": r"irvine|pallet|auction|b-stock|\bbuy\b|near me"},
    "supplier_switch": {"require": [r"supplier", r"\b(amazon|fba|wholesale|product|stock|alternative|switch)\b"],
                        "exclude": r"energy|utility|utilities|gas|electric|broadband|mobile|insurance|water|telecom|internet"},
    "po_plan": {"require": [MARKET, r"inventory|stock|purchase order|reorder|\bpo\b", r"plan|budget|forecast|quantity|software|template|formula"],
                "exclude": r"image|photo|market|share"},
    "launch_blueprint": {"require": [r"\b(amazon|fba|e-?commerce|online)\b", r"launch"]},
    "portfolio_scoreboard": {"require": [MARKET, r"analytic|performance|report|dashboard|scorecard"]},
    "pl_launch": {"require": [r"private label", r"\b(amazon|fba|e-?commerce|online|sell\w*|start\w*|launch\w*)\b"]},
    "pl_sourcing": {"require": [MARKET, r"private label|sourcing"], "exclude": r"vehicle|car\b|automotive|aircraft|energy|staff|talent|recruit"},
    # 2026-10-27 fix: the first 3PL rule had no seller context and counted generic freight/logistics searches
    # ("3pl third party logistics"), 5,025 service-seeking a month. It now needs a marketplace/e-commerce, Shopify or
    # prep-centre context like every other plan.
    "fulfilment_3pl": {"require": [r"3pl|fulfil|fulfill|prep cent|warehous", MARKET + r"|\bshopify\b|prep cent"]},
    "3pl_referral": {"require": [r"3pl|fulfil|fulfill|prep cent|warehous", MARKET + r"|\bshopify\b|prep cent"]},
    "fba_reimbursement": {"require": [r"\b(fba|amazon)\b", r"reimburs|lost|damaged"], "exclude": r"customer|order refund|my refund|refund policy|return"},
    "restriction_check": {"require": [r"\bamazon\b", r"restrict|gated|ip complaint|hazmat|dangerous goods|prohibited"],
                          "exclude": r"suit|suits|glove|mask|boots"},
}


def keyword_counts(plan: dict, kw: str) -> bool:
    """True if this keyword counts as demand for this plan (global, plan and relevance rules)."""
    import re
    if re.search(GLOBAL_EXCLUDE, kw, re.I) or (plan.get("exclude") and re.search(plan["exclude"], kw, re.I)):
        return False
    rule = RELEVANCE.get(plan["id"], {})
    if rule.get("exclude") and re.search(rule["exclude"], kw, re.I):
        return False
    return all(re.search(r, kw, re.I) for r in rule.get("require", []))

# Buyer-intent split (2026-10-27): a relevant keyword is "service-seeking" when it asks for someone to do the job
# (SERVICE) or, for data plans, for a tool or report that does it (TOOL). Only service-seeking demand feeds the
# demand gate; all relevant demand is still reported as topic demand.
SERVICE = (r"\b(service|services|agency|agencies|company|companies|consultant|consultants|consultancy|expert|experts|"
           r"specialist|specialists|freelancer|freelance|hire|outsourc\w*|done for you|management|"
           r"provider|providers)\b")  # "help", "manager", "partner" left out: eBay help pages, job titles, Partner Network
TOOL = (r"\b(tool|tools|software|calculator|checker|tracker|template|report|reports|list|lists|scanner|analy[sz]er|"
        r"analysis|spreadsheet|app|plugin|extension|dashboard|finder|platform)\b")


def service_seeking(plan: dict, kw: str) -> bool:
    import re
    if re.search(SERVICE, kw, re.I):
        return True
    # service_only: a referral page meets "find me a provider" intent, not "find me a tool" intent
    return plan.get("cls") in ("A", "B") and not plan.get("service_only") and bool(re.search(TOOL, kw, re.I))
