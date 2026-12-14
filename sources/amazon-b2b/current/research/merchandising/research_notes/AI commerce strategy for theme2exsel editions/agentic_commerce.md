# Agentic commerce: protocols, payment rails, storefront readiness and adoption (state as of 25 Oct 2026)

Labels: **VERIFIED** = I opened the primary source page. **REPORTED** = trade press, aggregator, or a search-result summary I did not open (marked "(search summary)"; these are the weakest). Items older than 12 months (before 25 Oct 2025) carry their date. Search queries contained no client or site names. Exa was not used; WebSearch and WebFetch only. The OpenAI newsroom (openai.com) returned HTTP 403, so every OpenAI change below is REPORTED unless it comes from developers.openai.com.

---

## Q1. Which agentic-commerce protocols and programmes exist, and what are their status and adoption?

### Takeaway
The protocol layer is real, open and fast-moving: OpenAI/Stripe/Meta's ACP (spec 2026-04-17), Google's UCP (Jan 2026) with AP2 for payment mandates, Visa Trusted Agent Protocol, Mastercard Agent Pay, and MCP. But in-agent checkout has under-delivered. OpenAI retired ChatGPT Instant Checkout in March 2026 after very few merchants went live. Almost every live in-agent checkout (Google AI Mode/Gemini, Copilot, Perplexity) is US-only. The one live European milestone is at the card-network level: Visa says agents are buying from real merchants (July 2026), with no volumes published.

### Cited Findings

**OpenAI / Stripe: Agentic Commerce Protocol (ACP) and ChatGPT Instant Checkout**
- Launched 29 Sep 2025 (older than 12 months): Instant Checkout in ChatGPT powered by ACP, co-developed with Stripe, starting with US Etsy sellers, with Shopify merchants "coming soon". REPORTED: [Stripe newsroom](https://stripe.com/newsroom/news/stripe-openai-instant-checkout) and [OpenAI "Buy it in ChatGPT"](https://openai.com/index/buy-it-in-chatgpt/) (OpenAI page returned 403; launch date per [Storyboard18, 25 Mar 2026](https://www.storyboard18.com/amp/digital/openai-reduces-chatgpt-shopping-focus-shifts-to-product-discovery-ws-l-93192.htm)).
- March 2026: OpenAI moved away from Instant Checkout. Its blog post reportedly said the first version "did not provide the level of flexibility it intended". A spokesperson said Instant Checkout as a standalone feature is "deprioritised". Merchants can use their own checkouts, and the focus shifts to discovery and comparison. ACP "remains the foundation". Reasons cited: users were not widely adopting ChatGPT as a purchasing tool (per The Information), and an October study found ChatGPT referrals were not producing significant e-commerce revenue. REPORTED: [Storyboard18, 25 Mar 2026](https://www.storyboard18.com/amp/digital/openai-reduces-chatgpt-shopping-focus-shifts-to-product-discovery-ws-l-93192.htm). Sources disagree on the announcement date (6 Mar vs 24 Mar 2026). REPORTED: [OpenAI pullback search results](https://marketing4ecommerce.net/en/openai-abandon-instant-checkout/) (search summary).
- Merchant uptake: "only about 12" Shopify merchants went live with ChatGPT checkout across the whole test period. REPORTED, second-hand: [EcomCrew, updated 9 Mar 2026](https://www.ecomcrew.com/openai-pulls-back-on-chatgpt-instant-checkout/), citing The Decoder, not independently verified.
- Replacement models: (a) redirect, where ChatGPT sends the shopper to the merchant site or app; (b) merchant apps inside ChatGPT built on OpenAI's SDK, with checkout on the merchant's own infrastructure through delegated payments. REPORTED: [Checkout.com blog, 20 Apr 2026](https://www.checkout.com/blog/openai-agentic-commerce-shift). EcomCrew names Instacart, Target, Expedia and Booking.com as app-based purchase routes. REPORTED: [EcomCrew](https://www.ecomcrew.com/openai-pulls-back-on-chatgpt-instant-checkout/).
- Seven major retailers, including Target, Sephora, Best Buy and Wayfair, were reported live on ACP after the pivot. REPORTED: [Times of AI](https://www.timesofai.com/news/openai-upgrades-chatgpt-shopping-while-retreating-from-checkout/) (search summary).
- Stripe's ACP docs now describe ACP as "an open standard created by Stripe, OpenAI, and Meta". Building blocks: agentic checkout (create, update and complete sessions), cart and feed, delegate payment (payment handlers), delegate authentication (OAuth 2.0), and orders and webhooks. The current spec folder is `spec/2026-04-17`. VERIFIED: [Stripe docs: ACP](https://docs.stripe.com/agentic-commerce/protocols/acp). The Meta co-creator wording conflicts with the Sept 2025 Stripe+OpenAI launch framing.
- Shopify (24 Mar 2026): "millions of merchants" can sell to ChatGPT users. Products are discoverable in ChatGPT by default. Checkout opens in an in-app browser (a separate tab on desktop). No fees beyond standard processing. Merchant stays merchant of record. VERIFIED: [Shopify news, 24 Mar 2026](https://shopify.com/news/agentic-commerce-momentum).

**Stripe Agentic Commerce Suite**
- Announced 11 Dec 2025. It provides a hosted ACP endpoint, catalog syndication ("product, price, and availability data to each agent in near real time"), Checkout Sessions API, and Shared Payment Tokens (SPTs) scoped to a seller, time limit and amount. Radar relays SPT risk signals. Platforms: Wix, WooCommerce, BigCommerce, Squarespace, commercetools, plus Akeneo, Mirakl, Rithum and others. Brands such as URBN, Etsy, Coach, Kate Spade and Revolve were "already onboarding", which does not confirm they are live. Access was by waitlist, and no regions or volumes were given. Stripe says building per-agent integrations "can take up to six months for each new agent". VERIFIED: [Stripe blog, 11 Dec 2025](https://stripe.com/blog/agentic-commerce-suite).
- Salesforce announced ACP support with Stripe on 14 Oct 2025 (older than 12 months). REPORTED: [Salesforce press release](https://www.salesforce.com/news/press-releases/2025/10/14/stripe-openai-agentic-commerce-protocol-announcement/) (search summary).

**Google: Universal Commerce Protocol (UCP) and Agent Payments Protocol (AP2)**
- UCP launched 11 Jan 2026 as an open standard covering discovery, buying and post-purchase. It is compatible with A2A, AP2 and MCP. Co-developers: Shopify, Etsy, Wayfair, Target, Walmart. 20+ endorsers include Adyen, Amex, Best Buy, Flipkart, Macy's, Mastercard, Stripe, Home Depot, Visa and Zalando. Checkout in AI Mode and Gemini for "eligible U.S. retailers" uses Google Pay, with PayPal "coming soon". Retailer remains seller of record. Business Agent went live 12 Jan 2026 (US). "Dozens of new" Merchant Center attributes were added for conversational commerce (product Q&A, compatible accessories, substitutes). AP2 was "introduced last year" (2025). VERIFIED: [Google blog, 11 Jan 2026](https://blog.google/products/ads-commerce/agentic-commerce-ai-tools-protocol-retailers-platforms/).
- ucp.dev lists these capabilities: catalog search and lookup, multi-item cart, checkout, identity linking (OAuth 2.0), order management, booking (Lodging draft), and food ordering (coming soon). Transports are REST and JSON-RPC, with MCP and A2A compatibility. Payments use "AP2 payment mandates and verifiable credentials". The Shopping co-developers listed now include Google, Shopify, Etsy, Wayfair, Target, Walmart, **Amazon, Microsoft, Meta, Salesforce, Stripe**. VERIFIED: [ucp.dev](https://ucp.dev/). No version number is shown on the page.
- Google Marketing Live (20 May 2026) added Universal Cart (one cart across retailers and across Search and Gemini; checkout with Google Pay or hand-off to the merchant site; "select checkout features" coming "soon"), BNPL via Affirm and Klarna in Google Pay ("coming soon"), and buying from Shopping ads on YouTube and Demand Gen. Named retailers: Nike, Sephora, Target, Ulta, Walmart, Wayfair, plus Shopify merchants Fenty and Steve Madden. **UCP checkout rolls out to Canada and Australia "in the coming months" and "later in the U.K."; Europe is not mentioned.** VERIFIED: [Google blog, 20 May 2026](https://blog.google/products-and-platforms/products/shopping/shopping-updates-google-marketing-live).
- Google Native Checkout is gated: a merchant applies through a UCP integration interest form and Google approves onboarding. REPORTED: [search summary of Google Marketing Live coverage](https://www.searchenginejournal.com/googles-ads-chief-details-ucp-expansion-new-ai-mode-ads/567007/).
- AP2 was reportedly contributed to the FIDO Alliance on 28 Apr 2026, alongside Mastercard's "Verifiable Intent" framework. Nexi and Google Cloud reportedly signed an MoU in March 2026 to support UCP and AP2 across Europe (a partnership, not a merchant product). REPORTED: [Cruxdigits](https://cruxdigits.nl/blog/agentic-commerce-protocols-ucp-acp-ap2/) and [Google Codelabs](https://codelabs.developers.google.com/next26/adk-agent-commerce) (search summary). Not verified against FIDO or Nexi releases.

**Microsoft Copilot Checkout**
- Launched at NRF, reported 8 Jan 2026, US. Partners: PayPal, Shopify, Stripe, Etsy. Early brands: Urban Outfitters, Anthropologie, Ashley Furniture. Retailer remains merchant of record. REPORTED: [Axios, 8 Jan 2026](https://www.axios.com/2026/01/08/microsoft-ai-copilot-checkout); [Retail TouchPoints](https://www.retailtouchpoints.com/news/etsy-shopify-among-early-partners-for-microsofts-copilot-checkout/156346/) (search summary). Shopify said "thousands of merchants already sell" on Copilot. VERIFIED: [Shopify, 24 Mar 2026](https://shopify.com/news/agentic-commerce-momentum).

**Perplexity + PayPal**
- Instant Buy launched 25 Nov 2025, US-only, with about 5,000 PayPal merchants at launch (a later count says 6,000+). Non-compatible merchants are redirected to their own sites. PayPal "Agent Ready" lets existing PayPal merchants accept payments on AI surfaces. REPORTED: [PayPal newsroom](https://newsroom.paypal-corp.com/2025-11-PayPal-and-Perplexity-Launch-Instant-Buy); [PYMNTS](https://www.pymnts.com/news/artificial-intelligence/2025/paypal-and-perplexity-debut-instant-buy-ahead-of-black-friday-shopping/); [EarLeads](https://www.earleads.com/blog/perplexity-shopping-merchant-program/) (search summary).

**Visa Intelligent Commerce / Trusted Agent Protocol (TAP)**
- 2 Jul 2026 (Paris): Visa announced **live agentic transactions in Europe**, with agents buying from participating merchants "in live environments, not controlled test storefronts". Over 30 issuers took part (31 named, including Barclays, NatWest, Revolut, Klarna, ING, BBVA, CaixaBank). Merchants: lastminute.com, Frasers, Cleverbridge, BrickDepot. All transactions were authenticated with Visa Payment Passkeys, which support SCA. TAP and the Agent Directory let merchants tell verified agents from unverified bot traffic, with Cloudflare and Akamai implementing it on merchant sites. Visa is extending the programme to commercial and B2B payments. **No transaction volumes disclosed.** VERIFIED: [Visa UK press release, 2 Jul 2026](https://www.visa.co.uk/about-visa/newsroom/press-releases.3457328.html).

**Mastercard Agent Pay**
- Sept 2025 (older than 12 months): all US Mastercard cardholders were to be enabled for Agent Pay by the 2025 holiday season, with global rollout after. REPORTED: [Mastercard press release, Sept 2025](https://www.mastercard.com/us/en/news-and-trends/press/2025/september/mastercard-unveils-new-tools-and-collaborations-to-power-smarter,-safer-agentic-commerce.html) (search summary).
- 2 Mar 2026: Santander and Mastercard completed "Europe's first live end-to-end AI agent payment", a controlled pilot rather than a commercial rollout. June 2026: Worldline/ING and Nordea/Mastercard announced further live payments. REPORTED: [Yahoo Finance](https://finance.yahoo.com/news/agentic-payments-european-first-mastercard-065600397.html); [Agentic Commerce Atlas](https://agenticcommerceatlas.com/news/european-agentic-commerce-goes-live-2026/) (search summary).

**Amazon (Rufus / Buy for Me)**
- Rufus reportedly drove about $12B of incremental annualized sales in 2025 (up from $10B after Q3 2025) and served 300M+ customers in 2025 (250M at Q3). Rufus users were reported 60% more likely to complete a purchase. Amazon does not break out Rufus revenue, so these are figures from Amazon's commentary repeated by third parties. REPORTED: [Modern Retail](https://www.modernretail.co/technology/amazon-says-its-ai-shopping-assistant-is-gaining-traction-with-rufus-users-up-115/); [Paperclipped](https://www.paperclipped.de/en/blog/amazon-rufus-ai-shopping-agent/) (search summary). Not verified against Amazon filings.

**Model Context Protocol (MCP) for commerce**
- WooCommerce ships MCP abilities through the WordPress Abilities API (details in Q2). UCP and ACP both declare MCP compatibility. VERIFIED: [ucp.dev](https://ucp.dev/); [WooCommerce agentic page](https://woocommerce.com/agentic-commerce/).

### Inferences
- In-agent checkout is consolidating around "agent discovers, merchant checks out". OpenAI's retreat, Google keeping the merchant as seller of record, Shopify's in-app browser and Copilot all keep the merchant's checkout or payment service provider (PSP) in the loop. For a merchant the durable asset is machine-readable catalog data plus an API-addressable checkout, not any single agent integration.
- UCP has the strongest coalition on paper (ucp.dev now lists Amazon, Microsoft, Meta, Salesforce and Stripe as co-developers). ACP survives as a spec and as Stripe's merchant product. Meta appears in both. Expect merchants to need both, mediated by the PSP (Stripe) or the platform (Shopify, or Woo via Stripe and Google extensions).
- Europe's first real agentic volume will come through the card networks (Visa passkeys, Mastercard Agent Pay) on merchants' existing checkouts, not through chat-native checkout, which is not yet offered in the UK or EU.

### Gaps
- No published transaction volume or GMV for any agentic checkout programme (ChatGPT, Google, Copilot, Perplexity, Visa or Mastercard).
- I could not open OpenAI's own March 2026 post (403), so its exact wording and date are unconfirmed.
- I found no primary confirmation that Universal Cart has fully launched, or of a UK date for UCP checkout.

---

## Q2. Is WooCommerce/WordPress supported, and what exactly must a merchant provide?

### Takeaway
WooCommerce supports MCP today (developer preview: product CRUD plus order query, status and notes; no order creation). ACP agentic checkout via Stripe for WooCommerce and Google UCP are both "coming soon" on WooCommerce's own page as of Oct 2026. Discovery feeds already work (Google for WooCommerce to Merchant Center), but ChatGPT's feed spec defaults to the US market only. A UK/EU Woo store can be agent-discoverable now. It cannot use an official agent-native checkout yet.

### Cited Findings
- WooCommerce's official agentic page lists: **MCP Live**, "shipped in WooCommerce 10.3 with 9 built-in abilities" on the WordPress 6.9 Abilities API. **Abilities API Live** in WP core. **UCP (Google) Coming soon**. **ACP via Stripe Agentic Commerce Suite Coming soon**, with checkout in the agent or on the store. WooCommerce AI assistant Coming soon. Google for WooCommerce syncs the catalog to Merchant Center. The page cites an IDC study sponsored by WooCommerce and a survey of 225 commerce leaders at Stripe Sessions 2026. Latest dated post on the page: 6 Aug 2026. VERIFIED: [WooCommerce agentic commerce page](https://woocommerce.com/agentic-commerce/).
- WooCommerce announced in Dec 2025 that Stripe's Agentic Commerce Suite would launch with WooCommerce support "from day one" through the official Stripe extension, with a waitlist. REPORTED: [WooCommerce post](https://woocommerce.com/posts/stripe-agentic-commerce-suite-for-woocommerce/); [The Repository](https://www.therepository.email/woocommerce-named-launch-partner-as-stripe-debuts-agentic-commerce-suite) (search summary). Still "coming" per the live WooCommerce page above.
- WooCommerce MCP developer docs: status is **developer preview**. Abilities: products (query, create, update, delete); orders (query, query notes, update status, add notes). **There are no order-create or checkout abilities.** The MCP Adapter plugin is separate (`wp plugin install mcp-adapter --activate`). Remote HTTP uses an Application Password via `@automattic/mcp-wordpress-remote` to `/wp-json/mcp/mcp-adapter-default-server`. WooCommerce 11.3 removed the old `/wp-json/woocommerce/mcp` endpoint, which now returns HTTP 410. PII warning: use a least-privilege dedicated user. The docs do not address shopper-agent use; the design is merchant- or operator-facing. VERIFIED: [WooCommerce developer docs: MCP](https://developer.woocommerce.com/docs/features/mcp/).
- Third-party WooCommerce ACP plugins exist (AI Checkout for WooCommerce on wordpress.org; a GitHub "Instant Checkout via ACP" plugin with per-product opt-in and test mode; a Webkul ChatGPT Product Feed plugin). The wordpress.org plugin states ChatGPT Instant Checkout only supports Stripe. REPORTED: [wordpress.org](https://wordpress.org/plugins/ai-checkout-for-woocommerce/); [GitHub webvijayi](https://github.com/webvijayi/instant-checkout-via-acp-agentic-commerce-for-woocommerce); [Webkul](https://webkul.com/blog/guide-for-woocommerce-chatgpt-product-feed/) (search summary). These target a checkout mode OpenAI has since deprioritised.
- UCP has "no native support; third-party plugins only" for WooCommerce. REPORTED: [WisdmLabs](https://wisdmlabs.com/blog/agentic-commerce-for-scaling-woocommerce-stores-what-to-build-now/) (search summary). ucp.dev lists no WooCommerce implementation. VERIFIED: [ucp.dev](https://ucp.dev/).
- **OpenAI product feed spec** has 9 required fields: `item_id`, `title` (≤150 chars recommended), `description` (≤5,000, plain text), `url`, `brand`, `seller_name`, `image_url`, `availability` (in_stock / out_of_stock / pre_order / backorder / unknown) and `price`. Optional fields cover variants (`group_id`, `variant_dict`, `gtin`, `mpn`), attributes, `sale_price`, shipping, returns (`accepts_returns`, `return_deadline_in_days`, `return_policy`), reviews (`review_count`, `star_rating`), and ads and checkout flags (`is_eligible_checkout` plus `seller_privacy_policy` and `seller_tos`). Formats: JSONL, CSV or TSV in UTF-8 with public HTTPS URLs. `is_eligible_search` defaults to true; checkout eligibility defaults off and needs separate onboarding. No update frequency is specified, but availability and prices must be updated when they change. **The standard upload "currently targets the US"; the shared format represents US, CA and MX; other markets need OpenAI confirmation of countries and currencies.** VERIFIED: [OpenAI developers: product feed spec](https://developers.openai.com/commerce/specs/feed) (page undated).
- ACP delegated payment: the agent builds a delegated-payment request capped at `max_amount`, scoped to a one-time reason, currency, expiry, checkout session and merchant, and sent to the merchant's PSP. Stripe SPT is the first compatible implementation. The merchant is merchant of record and brings its own PSP. REPORTED: [OpenAI key concepts](https://developers.openai.com/commerce/guides/key-concepts); [Zinc](https://www.zinc.com/blog/what-is-acp) (search summary).
- Stripe Suite requirements: upload a catalog (or connect a syndicator). Stripe syndicates product, price and availability in near real time. Merchants on their own stack can supply tax codes, near-real-time inventory checks and dynamic shipping rates. The merchant handles refunds and disputes. VERIFIED: [Stripe blog, 11 Dec 2025](https://stripe.com/blog/agentic-commerce-suite).
- Google: Merchant Center feed plus "dozens of new" conversational attributes (Q&A, compatible accessories, substitutes), with Business Agent activated in Merchant Center (US). VERIFIED: [Google blog, 11 Jan 2026](https://blog.google/products/ads-commerce/agentic-commerce-ai-tools-protocol-retailers-platforms/). Conversational attributes for product descriptions are available to retailers globally. VERIFIED: [Google blog, 20 May 2026](https://blog.google/products-and-platforms/products/shopping/shopping-updates-google-marketing-live).
- Card-network readiness: recognise verified agents via Visa TAP and Agent Directory (Cloudflare/Akamai) and accept passkey-authenticated agent transactions (SCA). VERIFIED: [Visa UK, 2 Jul 2026](https://www.visa.co.uk/about-visa/newsroom/press-releases.3457328.html).
- Machine-readability gap: Adobe found the LLM visibility of retailer homepages was 61% in July 2026, so 39% of homepage content was not machine-readable. Category scores ranged from Apparel 76% to Grocery 59%. REPORTED: [Digital Commerce 360, 19 Aug 2026](https://www.digitalcommerce360.com/2026/08/19/adobe-ai-referral-traffic-data-july-2026/).
- Merchant capability checklist (Checkout.com): delegated payments and tokenized credentials, structured high-quality product data, API-driven checkout, and resilient payments. REPORTED: [Checkout.com, 20 Apr 2026](https://www.checkout.com/blog/openai-agentic-commerce-shift).

### Inferences
- A practical "agent-ready" spec for a UK/EU WooCommerce storefront as of Oct 2026:
  - (1) A clean Merchant Center feed via Google for WooCommerce, with conversational attributes, GTIN/MPN and returns/shipping data. This is live globally for discovery.
  - (2) An ACP-format JSONL feed, ready for when OpenAI opens UK/EU markets. US/CA/MX is the default today.
  - (3) Real-time price and stock accuracy. Every spec requires updates on change, and stale data is a stated reason ChatGPT checkout struggled.
  - (4) Stripe for WooCommerce installed, to receive Suite/ACP checkout when it ships.
  - (5) A guest-checkout path that tolerates passkey/SCA agent payments and does not block verified-agent traffic. Configure bot management to admit TAP-verified agents.
  - (6) MCP only for operator and merchandising workflows, not as a shopper checkout. It has no order-create ability.
- B2B, quote-led and SaaS editions fit none of the consumer checkout flows above. Their near-term exposure is to buyer agents reading catalogs and pricing, which means MCP/REST read abilities plus structured data.

### Gaps
- No official date for Stripe for WooCommerce agentic checkout, or for WooCommerce UCP support.
- I found no documentation of a `/.well-known/ucp` business profile, or of how a non-Shopify, non-Google-approved merchant self-onboards to UCP checkout.
- No official OpenAI timeline for UK/EU feed markets.

---

## Q3. Market sizing and forecasts to 2030 (who, what, method, date)

### Takeaway
Headline forecasts span roughly 10x because definitions differ. McKinsey counts "orchestrated" revenue that agents influence; Morgan Stanley counts agent-executed purchases; Gartner counts B2B spend that agents "intermediate". None publishes UK/EU-specific agentic GMV that I could find. Treat any single headline as definition-bound.

### Cited Findings
- **McKinsey (Oct 2025, older than 12 months):** up to $1 trillion of US B2C retail "orchestrated revenue" from agentic commerce by 2030, and $3–5 trillion globally. This includes AI-shaped comparison and recommendation, not only agent-completed transactions. REPORTED: [McKinsey report page](https://www.mckinsey.com/industries/retail/our-insights/the-agentic-commerce-opportunity-how-ai-agents-are-ushering-in-a-new-era-for-consumers-and-merchants) (fetch timed out; figures via [Digital Commerce 360, 20 Oct 2025](https://www.digitalcommerce360.com/2025/10/20/mckinsey-forecast-5-trillion-agentic-commerce-sales-2030/), search summary).
- **McKinsey + ICSC (27 Apr 2026):** "Shopping in the Age of AI" repeats up to $1T of US B2C revenue by 2030. Method: a survey of 3,004 US consumers plus interviews with retail and real-estate leaders. REPORTED: [Stellagent](https://stellagent.ai/insights/us-agentic-commerce-1-trillion-2030-forecast); [Luxury Daily](https://www.luxurydaily.com/ai-raises-stakes-for-physical-retail-mckinsey-icsc//?print=1) (search summary).
- **Morgan Stanley (9 Dec 2025):** agentic shoppers could drive up to $385B of US online sales by 2030, about 10–20% of US e-commerce. Grocery and CPG are expected to lead because of replenishment buying. AlphaWise survey: nearly 23% of Americans made at least one AI-assisted purchase in the past month, and LLM adoption is nearing 50% of US consumers. REPORTED: [Digital Commerce 360, 9 Dec 2025](https://www.digitalcommerce360.com/2025/12/09/morgan-stanley-ai-agentic-shoppers-385-billion-online-sales/amp/). The ~$190B "base case" appears only in secondary sources. REPORTED: [Yahoo Finance](https://finance.yahoo.com/news/morgan-stanley-sees-multi-path-093502239.html) (search summary). A separate earlier note cited up to $115B of incremental spend by 2030. REPORTED: [IDN Financials](https://www.idnfinancials.com/news/59189/morgan-stanley-ai-will-drive-us-online-shopping-to-soar) (search summary).
- **Bain:** $300–500B in the US, 15–25% of e-commerce, by 2030, using a broad definition (initiated, influenced or completed by agents). REPORTED via aggregator only: [Stellagent](https://stellagent.ai/insights/agentic-commerce-market-size-forecast-2030) (search summary). Primary not found.
- **Gartner (Symposium, reported 28 Nov 2025):** AI agents will intermediate more than $15 trillion of B2B spending by 2028. By 2030, 20% of monetary transactions will be "programmable". REPORTED: [Digital Commerce 360, 28 Nov 2025](https://www.digitalcommerce360.com/2025/11/28/gartner-ai-agents-15-trillion-in-b2b-purchases-by-2028/); [Two Inc](https://www.two.inc/resources/two-cents-blog/ai-agents-will-run-90-of-b2b-buying-by-2028-what-gartners-15-trillion-forecast-means-for-payments-and-credit) (search summary). The "90% of B2B buying" wording is not confirmed in Gartner's own text.
- **Software-market sizing is not GMV:** estimates such as Grand View's ~$5.7B, or "$547M to $5.2B", measure agentic software spend, not transaction value. REPORTED: [Sanbi](https://sanbi.ai/blog/agentic-shopping-market-trends) (search summary).
- **Salesforce (8 Jan 2026), measured not forecast:** "AI and agents" influenced $262B, or 20% of global retail online sales, across Nov–Dec 2025 holiday shopping, through personalized recommendations and engagement (no formal definition). Data: 1.5B+ shoppers, 89+ countries, 18 focus markets. VERIFIED: [Salesforce, 8 Jan 2026](https://www.salesforce.com/news/stories/2025-holiday-shopping-data/). Season totals ($1.29T global, $294B US) are REPORTED: [Retail TouchPoints](https://www.retailtouchpoints.com/?p=156603) (search summary).

### Inferences
- For a UK/EU planning model, bracket agent-executed purchases at roughly 10–20% of e-commerce by 2030 (Morgan Stanley's US execution-based definition), lagged by UK/EU checkout availability. Use McKinsey and Salesforce "influence" numbers only for AI-assisted discovery, not for agent-placed orders.
- B2B (Gartner's $15T "intermediated") is the biggest headline but the least evidenced in completed orders (see Q5).

### Gaps
- No UK- or EU-specific agentic commerce GMV forecast from McKinsey, Morgan Stanley, Bain, Gartner or Forrester was found.
- The full McKinsey method, and Bain's primary report, were not accessed.

---

## Q4. Measured traffic and conversion from AI assistants to retail sites

### Takeaway
AI referrals are growing fast and, in Adobe's US data, now convert better than other traffic (+42% to +60% in 2026, reversing −38% in March 2025). But they remain a small share of visits: roughly 0.2–1% of site traffic in independent measurements, 0.16% in the UK per one study. No Adobe UK/EU figure was found.

### Cited Findings
- **Adobe, July 2026 (US):** AI-referral traffic to US retail sites rose 62% YoY and 1,219% since Oct 2024. It converted 60% better than non-AI traffic, the 11th straight month of outperformance. Revenue per visit +53%; time on site +59%; bounce rate −33%; items added to cart +28%. Base: more than 1 trillion visits to US retail sites; over 200 of the Top 2000 US online retailers use Adobe. No UK/EU data and no share-of-traffic figure. REPORTED: [Digital Commerce 360, 19 Aug 2026](https://www.digitalcommerce360.com/2026/08/19/adobe-ai-referral-traffic-data-july-2026/).
- **Adobe, earlier 2026:** Q1 2026 AI traffic +393% YoY. March 2026 conversion +42% vs non-AI, revenue per visit +37%, time on site +48%. A May 2026 read was +54% conversion. **March 2025 (older than 12 months): AI traffic converted 38% worse than non-AI.** REPORTED: [Digital Commerce 360, 17 Jun 2026](https://www.digitalcommerce360.com/2026/06/17/adobe-ai-referred-traffic-to-retail-sites-doubles-in-a-year/); [WWD](https://wwd.com/business-news/retail/ai-retail-traffic-boosts-conversions-adobe-report-1239126531/); [Yahoo Finance](https://finance.yahoo.com/sectors/technology/articles/ai-traffic-us-retailers-jumps-160141756.html) (search summary).
- **Salesforce (8 Jan 2026):** the share of global and US traffic from third-party AI search (ChatGPT, Perplexity) doubled YoY over holiday 2025. AI-search referrals converted 9x better than social referrals. VERIFIED: [Salesforce](https://www.salesforce.com/news/stories/2025-holiday-shopping-data/). Retailers running agents on their own sites saw 13% US sales growth vs 2% for those without, over seven weeks in 2025. REPORTED: [Agile Brand Guide](https://agilebrandguide.com/salesforce-data-amid-record-breaking-cyber-week-ai-agents-expected-to-influence-73b-in-sales/) (search summary).
- **Share of traffic (counter-evidence):** SE Ranking measured AI at 0.29% of website traffic in the US, 0.27% in the EU and **0.16% in the UK**. Conductor's 2026 figure is 1.08%. Overall ranges run 0.1–1.08% depending on sample. REPORTED: [Enleaf roundup](https://enleaf.com/ai-referral-traffic-statistics/); [Similarweb AI stats](https://aisearch.similarweb.com/blog/gen-ai-stats/) (search summary; these are cross-site, not retail-only).
- **Similarweb:** an average of 770.7M AI referral visits a month worldwide (Jun 2025–May 2026), up 117.4% YoY. Its State of Ecommerce 2026 says direct AI-platform referrals grew more than 200% but "still do not produce a large volume of traffic" to e-commerce sites. REPORTED: [Similarweb](https://aisearch.similarweb.com/blog/gen-ai-stats/); [StockTitan, Similarweb release](https://www.stocktitan.net/news/SMWB/similarweb-state-of-ecommerce-2026-report-details-how-ai-is-changing-e8130di70dnz.html) (search summary).
- **Shopify:** AI-attributed orders grew 11x from Jan 2025 to Jan 2026. REPORTED: [search summary of Shopify guides](https://askphill.com/blogs/blog/agentic-commerce-for-shopify-protocols-platforms-and-what-to-prioritize-in-2026). This figure is not in Shopify's 24 Mar 2026 post.
- **Contradicting signal:** an October (2025) study found ChatGPT referral traffic "was not generating significant revenue" for e-commerce platforms. REPORTED: [Storyboard18, 25 Mar 2026](https://www.storyboard18.com/amp/digital/openai-reduces-chatgpt-shopping-focus-shifts-to-product-discovery-ws-l-93192.htm).

### Inferences
- AI referrals behave like a high-intent research channel: small volume, high conversion. For the storefronts, the near-term KPI is AI-referral share and conversion (attributable via UTM or referrer), not agent-placed orders.
- Adobe's numbers are US-only, from large retailers using Adobe. Applying them to UK/EU SMB storefronts is extrapolation.

### Gaps
- No Adobe or Salesforce UK/EU-specific AI-referral conversion figures were found.
- No measured data separates "agent-executed visits" (headless or browser agents) from human clicks on AI citations.

---

## Q5. B2B procurement agents: evidence of agents placing orders, RFQs or reorders; distributor readiness

### Takeaway
Buyer-side AI use in B2B is widespread (Deloitte: nearly 40% of US B2B buyers use agentic AI in purchasing). But I found no measured data on agents autonomously placing orders with distributors, and distributors mostly are not scaling agentic AI. The likeliest B2B route is procurement platforms (SAP Ariba, Coupa) and card-network commercial programmes, not storefront chat.

### Cited Findings
- **Deloitte (article 26 Jun 2026; survey Jan 2026, 1,000+ US suppliers and buyers):** nearly 40% of B2B buyers already use agentic AI in purchasing. 24% of suppliers use agents in sales and 67% plan to. 72% of suppliers vs 47% of buyers say their sales processes are mostly or highly automated. Deloitte's Tech Trends 2026: 11% of enterprises use agents in production, 42% are developing a strategy, 35% have none. RFQs appear only as a workflow example. VERIFIED: [Deloitte](https://www.deloitte.com/us/en/what-we-do/capabilities/applied-artificial-intelligence/articles/b2b-agentic-commerce.html).
- **Distribution Strategy Group (May 2026, 146 North American wholesale distribution executives):** three in four distributors are not scaling agentic AI. REPORTED: [Distribution Strategy Group](https://distributionstrategy.com/report/state-of-agentic-ai-in-distribution-2026/) (search summary). A separate survey of 400+ distribution leaders found 73% expected measurable AI results but only 16% had seen them. REPORTED: [Arbling](https://arbling.com/blog/guides/ai-buying-agents-b2b-purchasing-what-sellers-change) (search summary).
- **Forrester:** about one in five B2B sellers will face agent-led quote negotiations by end of 2026. REPORTED: [Elogic](https://elogic.co/blog/ai-agents-b2b-buying/) (search summary).
- **IDC (Aug 2026):** "80% of B2B tech buyers" use AI agents. This applies to tech buyers, not distribution. REPORTED second-hand: [MarketScale](https://www.marketscale.com/industries/software-and-technology/80-of-b2b-tech-buyers-now-use-ai-agents-forcing-procurement-and-sales-teams-to-rebuild-how-enterprise-deals-get-done) (search summary).
- **Procurement platforms:** SAP shipped Joule agents across Ariba and Fieldglass in June 2026. Buyer agents are more likely to reach manufacturers via Coupa, Ariba or JAGGAER than via chat. REPORTED, single blog: [BlueBolt](https://www.blueboltsolutions.com/agentic-commerce-b2b-manufacturing-2026/) (search summary).
- **Visa** is extending its Agentic Ready model to "commercial and B2B payments". VERIFIED: [Visa UK, 2 Jul 2026](https://www.visa.co.uk/about-visa/newsroom/press-releases.3457328.html).
- **Gartner:** more than $15T of B2B spend intermediated by AI agents by 2028. Sellers are advised to make credit terms and settlement machine-readable. REPORTED: [Digital Commerce 360](https://www.digitalcommerce360.com/2025/11/28/gartner-ai-agents-15-trillion-in-b2b-purchases-by-2028/); [Two Inc](https://www.two.inc/resources/two-cents-blog/ai-agents-will-run-90-of-b2b-buying-by-2028-what-gartners-15-trillion-forecast-means-for-payments-and-credit) (search summary).
- UCP is being pitched to B2B sellers (Shopify B2B guides). REPORTED: [Scandiweb](https://scandiweb.com/blog/universal-commerce-protocol/); [Uncap](https://www.uncap.com/post/universal-commerce-protocol-ucp) (search summary). No B2B-specific UCP capabilities appear on ucp.dev. VERIFIED: [ucp.dev](https://ucp.dev/).

### Inferences
- For B2B trade, wholesale and reseller editions, agent-readiness means machine-readable price lists, tiered pricing, MOQ, lead times, stock and credit terms (via REST/MCP read abilities and structured data), plus punch-out or procurement-platform compatibility. Consumer checkout protocols matter less here.

### Gaps
- No measured volume of agent-placed B2B orders, RFQs or reorders.
- No UK/EU B2B buyer-agent survey found.
- Deloitte's sample is US-only and combines buyers and suppliers.

---

## Q6. Risks and open problems: fraud, liability, mandates/consent, merchant visibility loss, UK/EU consumer law

### Takeaway
UK law is clear in direction: the CMA (9 Mar 2026) says existing consumer law applies unchanged, and businesses are liable for AI agents they deploy, including third-party ones, with DMCC fines of up to 10% of global turnover. EU rules (AI Act high-risk duties, PSD3, Digital Fairness Act) are not finalised for agentic purchasing. No card network has a formal agent liability shift. Consumer trust in the UK is low.

### Cited Findings
- **CMA (UK), 9 Mar 2026: "Complying with consumer law when using AI agents".**
  - Use of AI does not change obligations. Businesses remain responsible for AI outputs and actions, even when the agent is supplied or operated by a third party.
  - Flagged risks: steering consumers to choices that benefit the business, withholding material information, and agents consumers cannot understand or override. Firms should disclose AI use.
  - Basis: the Consumer Rights Act 2015 and the DMCC Act 2024, whose consumer enforcement regime came into force in April 2025, with fines of up to 10% of worldwide turnover.
  - A companion CMA paper describes consumers shifting from "using tools to delegating outcomes".
  - REPORTED: [Eversheds Sutherland](https://www.eversheds-sutherland.com/en/global/insights/cma-guidance-issued-on-ai-agent-consumer-compliance); [RPC](https://www.rpclegal.com/snapshots/consumer/summer-2026/cma-guidance-on-complying-with-consumer-law-when-using-ai-agents/); [Cooley, 26 Mar 2026](https://www.cooley.com/news/insight/2026/2026-03-26-ai-agents-and-consumer-law-what-businesses-need-to-know); [Ashurst Perkins Coie](https://www.ashurstperkinscoie.com/en/insights/free-agent-not-quite-new-uk-guidance-on-agentic-ai-for-businesses/) (search summary; consistent across four firms). Not opened on gov.uk.
- **EU:**
  - There is no dedicated agentic-purchasing regime.
  - AI Act high-risk obligations have reportedly been delayed from Aug 2026 to Dec 2027 under the "AI Omnibus".
  - PSD3 final text was expected in H1 2026, with implementation not before late 2027. It is open whether agent-initiated payments fit SCA's authentication model.
  - The Digital Fairness Act was expected in Q3 2026. CERRE recommends clarifying the validity of contracts concluded by agents and distinguishing advisory agents from autonomous ones.
  - REPORTED: [CERRE](https://cerre.eu/publications/agentic-ai-and-consumer-protection/); [MLex](https://www.mlex.com/mlex/articles/2372668/regulate-autonomous-ai-agents-under-eu-digital-fairness-act-research-paper-says); [Chargeflow](https://www.chargeflow.io/blog/agentic-commerce-regulation-what-merchants-need-to-know); [arXiv: AI Agents Under EU Law](https://arxiv.org/pdf/2604.04604) (search summary; timelines may have moved).
- **SCA in practice:** Visa's European live agent transactions all used Visa Payment Passkeys, which support SCA compliance. VERIFIED: [Visa UK, 2 Jul 2026](https://www.visa.co.uk/about-visa/newsroom/press-releases.3457328.html).
- **Liability and chargebacks:**
  - There is no formal liability shift for agent purchases (Worldpay analysis, Jul 2026).
  - A Darwinium survey of 500 fraud leaders assigned blame to the AI provider (39%), customer (20%), merchant (14%) and bank (11%).
  - PYMNTS (Sep 2026): 93% of merchants say agent providers should bear losses from incorrect agent purchases.
  - Visa's April 2026 rules reportedly add agentic requirements but no agent-specific dispute condition.
  - CFPB (US, Jan 2026): consumer dispute rights survive delegation.
  - Public dispute data for agent orders does not exist yet.
  - REPORTED: [Chargeflow](https://www.chargeflow.io/blog/ai-agent-chargeback-liability); [Forkast](https://forkast.news/the-agentic-commerce-liability-gap-who-pays-when-the-agent-buys-wrong/); [Shopappy](https://shopappy.com/payments/card-networks/agent-chargeback-rules-holiday-2026); [Checkout.com](https://www.checkout.com/blog/chargebacks-in-agentic-commerce-how-merchants-can-stay-ahead) (search summary; vendor sources).
- **Mandates and consent:** Stripe SPTs are scoped by seller, time and amount. VERIFIED: [Stripe](https://stripe.com/blog/agentic-commerce-suite). UCP uses AP2 payment mandates and verifiable credentials. VERIFIED: [ucp.dev](https://ucp.dev/). Visa transactions operated "within user-defined controls and parameters". VERIFIED: [Visa UK](https://www.visa.co.uk/about-visa/newsroom/press-releases.3457328.html).
- **Bot and agent identity:** Visa TAP and the Agent Directory exist to separate verified agents from unverified bot traffic. VERIFIED: [Visa UK](https://www.visa.co.uk/about-visa/newsroom/press-releases.3457328.html).
- **Merchant visibility and relationship loss:**
  - The feed spec says eligibility "does not guarantee display". VERIFIED: [OpenAI feed spec](https://developers.openai.com/commerce/specs/feed).
  - Google is adding paid placement in agent flows: Direct Offers in AI Mode, and buying from YouTube and Demand Gen ads. VERIFIED: [Google, 11 Jan 2026](https://blog.google/products/ads-commerce/agentic-commerce-ai-tools-protocol-retailers-platforms/); [Google, 20 May 2026](https://blog.google/products-and-platforms/products/shopping/shopping-updates-google-marketing-live).
  - OpenAI reportedly earns commissions on referred traffic. REPORTED: [EcomCrew](https://www.ecomcrew.com/openai-pulls-back-on-chatgpt-instant-checkout/).
  - Merchant Center now offers "share of voice on AI surfaces" insights. VERIFIED: [Google, 20 May 2026](https://blog.google/products-and-platforms/products/shopping/shopping-updates-google-marketing-live).
- **UK consumer trust (counter-evidence):**
  - ACI Worldwide/YouGov (UK, 2,000+ adults, Jun 2026): 69% do not trust AI even when it follows their rules, and 60% would stop after one mistake. REPORTED: [ACI Worldwide](https://investor.aciworldwide.com/node/26576/pdf).
  - Ping Identity (UK, 2026): 3% trust AI to act without final human approval. REPORTED: [FF News](https://ffnews.com/news/research-just-3-of-brits-are-comfortable-letting-ai-act-on-their-behalf-85ace406).
  - Checkout.com (Jun 2026, multi-market): 24% say they will never delegate purchases, and 27% trust no organisation to run a shopping agent. REPORTED: [Checkout.com newsroom](https://www.checkout.com/newsroom/consumer-demand-for-ai-shopping-is-forming-fast-but-trust-for-agentic-commerce-is-still-catching-up).
  - Forrester (UK, survey March 2025, older than 12 months): 24% of UK online adults trust agents for routine purchases. REPORTED: [Forrester](https://www.forrester.com/report/many-uk-consumers-believe-in-agentic-commerce-but-few-trust-it-to-make-purchases/RES188623).
  - YouGov UK: about 11% trust AI to place orders. REPORTED: [YouGov](https://yougov.com/en-gb/articles/53807-consumer-trust-in-ai-for-retail-remains-low-in-britain-especially-among-older-adults).
  - (All search summary.)
- **Operational risk:** OpenAI reportedly struggled to onboard merchants, show accurate product data, and support multi-item carts and loyalty. REPORTED: [search summary of OpenAI pullback coverage](https://alhena.ai/blog/chatgpt-instant-checkout/).

### Inferences
- For UK storefronts, any merchant-side AI agent (an on-site shopping assistant, or the merchandising connector's generated content) carries DMCC exposure for steering, omissions or drip pricing. That points to disclosure of AI use, no hidden ranking incentives, and complete pricing in agent-readable data. This fits the existing DMCC-safe content gates.
- Until networks define agent dispute codes, merchants carry practical chargeback risk on agent orders. Keep evidence: agent identity (TAP), passkey/SCA results, and order and mandate logs.

### Gaps
- The CMA primary document was not opened on gov.uk.
- Current status of PSD3, the Digital Fairness Act and the AI Omnibus as of Oct 2026 is unverified.
- No measured fraud or dispute rate exists for agent-initiated orders.

---

## Q7. Avoid-list: claims that are hype, unverifiable or contradicted

### Takeaway
Most viral agentic-commerce statistics either blur "AI-influenced" with "agent-executed", describe US-only programmes as global, or rest on single secondary sources. Do not use the claims below as stated.

### Cited Findings
- **"ChatGPT Instant Checkout / Buy it in ChatGPT is available to WooCommerce stores."** Contradicted: OpenAI deprioritised Instant Checkout in March 2026 ([Storyboard18](https://www.storyboard18.com/amp/digital/openai-reduces-chatgpt-shopping-focus-shifts-to-product-discovery-ws-l-93192.htm)), the feed defaults to US/CA/MX ([OpenAI feed spec](https://developers.openai.com/commerce/specs/feed)), and WooCommerce lists ACP as "coming soon" ([WooCommerce](https://woocommerce.com/agentic-commerce/)).
- **"AI assistants can already browse a WooCommerce catalog and complete checkout without a human."** ([Marsad readiness checklist](https://labs.marsadgroup.co/agentic-commerce-woocommerce-readiness/), search summary.) Contradicted: WooCommerce MCP has no order-create ability and is a developer preview ([WooCommerce dev docs](https://developer.woocommerce.com/docs/features/mcp/)).
- **"Agentic commerce will be a $5 trillion market by 2030" (as transactions).** McKinsey's figure is a $3–5T global range of "orchestrated" or influenced revenue, not agent-completed GMV ([Digital Commerce 360](https://www.digitalcommerce360.com/2025/10/20/mckinsey-forecast-5-trillion-agentic-commerce-sales-2030/)).
- **"AI agents drove $262B of holiday sales."** Salesforce says "AI and agents" influenced it, mostly through retailers' own recommendations, with no formal definition. It is not autonomous agent buying ([Salesforce](https://www.salesforce.com/news/stories/2025-holiday-shopping-data/)).
- **"90% of B2B buying will be agent-run by 2028."** The 90% wording is not confirmed in Gartner's own text. Gartner's reported claim is ">$15T intermediated" ([Digital Commerce 360](https://www.digitalcommerce360.com/2025/11/28/gartner-ai-agents-15-trillion-in-b2b-purchases-by-2028/)).
- **"74% of consumers trust an AI agent more than their best friend to buy for them."** ([Accenture via AI News](https://www.artificialintelligence-news.com/news/ai-shopping-agents-consumer-trust-accenture-report/).) A global, routine-task framing, contradicted by UK surveys at 3–24% ([ACI](https://investor.aciworldwide.com/node/26576/pdf), [Ping](https://ffnews.com/news/research-just-3-of-brits-are-comfortable-letting-ai-act-on-their-behalf-85ace406)).
- **"AI traffic converts 42–60% better" applied to UK/EU or SMB stores.** This is Adobe US data from large retailers, and it reversed from −38% in March 2025 ([Digital Commerce 360](https://www.digitalcommerce360.com/2026/08/19/adobe-ai-referral-traffic-data-july-2026/)).
- **"ACP launched in February 2026."** Wrong. It launched 29 Sep 2025 ([Stripe newsroom](https://stripe.com/newsroom/news/stripe-openai-instant-checkout)).
- **"Google Universal Cart launched 15 Oct 2026 with Nike, Target, Walmart."** Unverified. Google's 20 May 2026 post says features come "soon" ([Google](https://blog.google/products-and-platforms/products/shopping/shopping-updates-google-marketing-live)).
- **"Google UCP checkout is live in the UK/EU."** Contradicted: US first, then Canada/Australia, "later" the UK; Europe not mentioned ([Google](https://blog.google/products-and-platforms/products/shopping/shopping-updates-google-marketing-live)).
- **"Amazon retired Rufus on 13 May 2026 and replaced it with Alexa for Shopping."** Single secondary source ([FelloAI](https://felloai.com/alexa-for-shopping/), search summary). Unverified.
- **"Stripe and Advent bid to take over PayPal (July 2026)."** Single aggregator ([SecNews](https://www.secnews.gr/en/725171/paypal-perplexity-instant-buy-agentic-commerce-2026/), search summary). Unverified. Do not use.
- **"All Mastercard European issuers are enabled for Agent Pay."** Network-level claim from a secondary blog ([ai2.work](https://ai2.work/blog/mastercard-agent-pay-goes-live-first-ai-payment-in-europe-2026), search summary). Unverified, and "enabled" does not mean available to consumers.
- **"UCP Tech Council expanded to Amazon, Meta, Microsoft, Salesforce, Stripe" (governance claim).** Sourced to an X post ([X](https://x.com/sanjaykalra/status/2047878437386567790)). ucp.dev does list these as Shopping co-developers ([ucp.dev](https://ucp.dev/)), but council or governance status is unverified.
- **Bain "$300–500B / 15–25%"** and **Morgan Stanley "$190B base case"**. Aggregator-only figures. Cite Morgan Stanley as "up to $385B / 10–20%" ([Digital Commerce 360](https://www.digitalcommerce360.com/2025/12/09/morgan-stanley-ai-agentic-shoppers-385-billion-online-sales/amp/)).
- **"Agentic commerce market $5.7B / $5.2B".** These are software-spend estimates and should not be mixed with GMV forecasts ([Sanbi](https://sanbi.ai/blog/agentic-shopping-market-trends), search summary).
- **"Shopify AI orders up 11x".** Not in Shopify's own 24 Mar 2026 post. Secondary only ([Ask Phill](https://askphill.com/blogs/blog/agentic-commerce-for-shopify-protocols-platforms-and-what-to-prioritize-in-2026)).
- **Amazon "less than 1% of traffic uses agentic features".** Single enterprise-guide claim, unsourced ([Genrise](https://genrise.ai/insights/amazon-rufus-ai-2025), search summary).

### Inferences
- Rule of thumb for the report writer: before using a number, check four things. Is it US or global? Is it influence or execution? Is it a forecast or a measurement? Is the source primary? Most headline numbers fail at least one of these.

### Gaps
- None of the vendor fraud statistics (friendly-fraud shares of 36–80%) are agent-specific. They were excluded from findings for that reason.
