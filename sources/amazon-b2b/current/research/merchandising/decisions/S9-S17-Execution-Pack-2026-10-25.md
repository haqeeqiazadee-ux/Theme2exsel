# Decisions S9-S17: execution pack (2026-10-25)

What the founder said, 2026-10-25: "I'll renew Cloud Professional before 30 October. Go ahead with the next steps on
S9-S17." S8 is closed by the founder's renewal.

Evidence:
- [s9_s17_checks.py](s9_s17_checks.py), read-only over SSH and HTTP: no record changed on any site, and no order,
  customer or user record was read.
- Its output, [s9_s17_checks_2026-10-25.json](s9_s17_checks_2026-10-25.json).
- The component contract [../Exsel-Platform-Component-Contract-2026-10-25.md](../Exsel-Platform-Component-Contract-2026-10-25.md).

| # | Decision | State after this pack | Waiting on |
|---|---|---|---|
| S9 | Which domain carries E5 Services | **DECIDED 2026-10-27 (founder): yousell.online; canonicalise the duplicate package pages to it** (mapping in [E5-Canonical-Map-2026-10-27.md](E5-Canonical-Map-2026-10-27.md)) | - |
| S10 | Recurring plans vs the subscription regime (from 1 Jan 2027) | inventory done; **2 confirmations needed** | founder |
| S11 | E5 positioning | brief written (below); nothing published | S9 domain, plus approval to edit live pages |
| S12 | E4 before E3, E6 alongside E4 | **recorded as approved** | - |
| S13 | Agent channels | checks done; plan below; **2 account steps for the founder** | founder (accounts), payment-route ruling |
| S14 | Agent read abilities for trade accounts | **spec written** (contract §4); build with E2 | - |
| S15 | Generative content | **spec written** (contract §5) | founder: model provider + budget |
| S16 | AI crawler and agent policy | checks done; policy below; the hPanel CDN setting is unchecked | - |
| S17 | No on-site AI assistant now | **recorded**; revisit 2027 | - |

---

## Correction found while checking

**digital-mindset.co's 338 orders are almost all a copy of itsprime.co.uk's order history.**
- Both sites' first order is at 2024-11-20 15:27:17, to the second.
- Six payment methods have identical counts on both: Worldpay 51, PayPal card 24, PayPal 16, PayPal gateway 13,
  PayPal card (ppcp_card) 11, Stripe Link 3.
- digital-mindset.co has 11 orders in the last 12 months.

So the real services volume is about **582 orders**, not 920. The editions report and the AI commerce report are
corrected.

Of itsprime.co.uk's 582:
- 170 are processing or completed;
- 368 are on hold or pending (mostly bank transfer: 239 orders used `bacs`);
- 255 were placed in the last 12 months;
- the latest is 2026-06-22.

---

## S9: which domain carries E5 Services

| Option | For | Against |
|---|---|---|
| **yousell.online** (recommended) | already "TikTok Shop setup and growth experts UK"; matches the research's survivor segment (Amazon + TikTok Shop seller enablement); on this Hostinger account | small today (0 orders); the Amazon packages must move over from itsprime/digital-mindset |
| digisel.co.uk | where itsprime.co.uk now redirects; live agency site | generic digital-marketing agency, the segment AI is cutting (14.2% of UK marketers cut agency spend, 1.9% raised it); in **another Hostinger account** we have no access to; carries an unsubstantiated "UK's No.1" claim |
| digital-mindset.co | the company site | its home page is now the corporate and Exsel.ai iPaaS site (E6 Platform); mixing in agency packages blurs both |

Whichever is chosen, the others:
- canonicalise their duplicate package pages to it;
- keep a single price per package (see S10's inconsistency);
- remain what they are: digital-mindset.co as the company and E6 site; digisel.co.uk outside E5, or retired.

## S10: recurring plans

What the sites show:
- **No subscription plugin is active anywhere.** All services products are "simple".
- **A subscription plugin was used before.** One order on itsprime.co.uk (and its copy) has the status
  `wc-wps_renewal`, which belongs to the WP Swings "Subscriptions for WooCommerce" plugin.
- **Monthly or annual wording** appears on 81 published pages and products on itsprime.co.uk, 21 on
  digital-mindset.co and 3-5 on each of sellonamazon.uk, sellontiktok.co.uk and yousell.online.
  - Examples: "Amazon Account Management" £199, "Amazon Wholesale Account Management (Professional)" £99.
  - These are sold as one-off WooCommerce products. Whether their fee is monthly is not stated in the product
    record, so it is confirmation 1 below.
- **A Stripe payment link** sits on the "Ecommerce Plans" page of both itsprime.co.uk and digital-mindset.co.
  Monthly billing may therefore run outside WooCommerce, through Stripe.
- **The same package has different prices on the two sites:**

  | Package | itsprime.co.uk | digital-mindset.co |
  |---|---|---|
  | Amazon Seller Account Creation | £99 | £49 |
  | Amazon Private Label Account Management | £129, £499 and £125 | £129, £99 and £125 |

  This is the page-versus-page inconsistency the parity guard (contract C10) exists to stop.
- **Card payment is switched off where most orders came from.** itsprime.co.uk now has only bank transfer enabled,
  although 131 past orders used Stripe, 61 Square and 51 Worldpay. yousell.online and sellontiktok.co.uk also accept
  bank transfer only.

- **The E5 domain itself advertises a monthly plan** (added 2026-10-27): yousell.online/price-plans/ offers "TikTok
  Shop Management £99 /Month". Its /pricing/ page is leftover theme demo content with "$14.99 Monthly" offers that
  are not real; see the [E5 canonical map](E5-Canonical-Map-2026-10-27.md).

**Founder confirmations needed before 1 Jan 2027:**
1. Does any customer pay a recurring fee, through the Stripe payment link, a Stripe or PayPal subscription, or
   manual monthly invoices?
2. Do sole traders (consumers in law) buy these packages?

If either answer is yes, the new rules apply from 1 Jan 2027:
- key information before purchase;
- reminder notices before renewals;
- an easy online exit;
- a 14-day cooling-off after a renewal.

They go into E5's plan template (contract C5, `ff_packages.fee_basis`) and into whatever bills the renewal.

## S11: E5 positioning brief (draft, not published)

- **Lead offer:** fixed-scope Amazon and TikTok Shop seller enablement.
  - Account creation, catalogue and listing operations, wholesale and private-label account management, ads with
    measured return, and 3PL (fulfilment).
  - Retire generic SEO, social, content and email retainers from E5. They stay at digisel.co.uk if the founder keeps
    that business.
- **Each package page is a citable answer**, all as server-rendered text:
  - the outcome; scope and deliverables; the fee and how it is charged (one-off or monthly); turnaround;
    prerequisites (documents, VAT, brand);
  - what is not included; genuine, attributable case studies;
  - instant booking with a named person.
  - AI answers draw 58-72% of service sources from business websites (BrightLocal).
- **Package catalogue to rationalise from existing prices:**
  - Amazon Seller Account Creation, Amazon Wholesale Account Creation, Amazon Wholesale Account Management
    (Individual / Professional), Amazon Private Label Account Management, Amazon Private Label Full Package;
  - eBay Seller Account Creation; TikTok Account Creation (£10 on yousell.online).
  - **One price per package across all sites.**
- **Remove** "UK's No.1 Digital Marketing Agency" (digisel.co.uk; it needs access to that account) and any testimonial
  that can't be traced to a real client.
- **Publishing needs the founder's explicit go-ahead per site.** Nothing in this pack edits a live page.

## S13: agent channels

| Finding | Sites |
|---|---|
| Google for WooCommerce installed, version 3.7.3, **connected to Merchant Center on none** | active on exsel.shop, dev.fairfields.shop, envisionconnect.shop; inactive on exsel.trade |
| No site sends Google a product feed today | all 14 |
| WooCommerce Stripe gateway enabled | envision-connect.com, dev.fairfields.shop, envisionconnect.shop |
| Bank transfer only | exsel.shop (the Exsel Payment Bridge plugin is active but registers no enabled gateway), itsprime.co.uk, yousell.online, sellontiktok.co.uk |
| No gateway | exsel.trade, sellonamazon.uk |

Plan:
1. **Founder account steps (I may not create accounts).**
   - Create or confirm a Google Merchant Center account per selling country.
   - Create a Microsoft Merchant Center account.
   - Then authorise the Google for WooCommerce connection on the primary E1/E2 site. That is a consent screen, so
     it is the founder's click.
2. **Before connecting, update Google for WooCommerce** to the current release and confirm it uses Merchant API v1.
   The installed 3.7.3 changelog doesn't mention the Merchant API, and the Content API reached sunset on
   2026-08-18.
3. **The long-term feed comes from the EDMC (contract C9).** Google for WooCommerce only feeds the WooCommerce
   working set. The EDMC feed carries the same offer rows and `as_of` as the page.
4. **Stripe: ruling needed.** The AI commerce report says "install Stripe on every priced goods site". exsel.shop is
   designated for the Exsel Payment Bridge (pod-engine Stripe prepaid adapter, founder ruling 2026-10-15).
   Recommendation: no second Stripe path on exsel.shop or exsel.trade until that bridge is ruled live. The three sites
   with the WooCommerce Stripe gateway keep it.
5. **The OpenAI product feed is staged per country** in EDMC P1. It is US-only today.

## S16: AI crawler and agent policy

Results (requests from this PC with each crawler's user agent; a CDN that verifies crawler IPs may treat these as
spoofs):

| Agent | Result |
|---|---|
| Googlebot, Bingbot, Applebot, OAI-SearchBot, ChatGPT-User, PerplexityBot, ClaudeBot, Claude-User | **200 on all 9 public sites** (one transient connection error, ChatGPT-User on exsel.shop) |
| GPTBot (OpenAI's training crawler, not its search crawler) | **429 (throttled)** on dev.fairfields.shop, envisionconnect.shop, yousell.online, digital-mindset.co, digisel.co.uk; 200 on the other four |
| robots.txt | no site blocks AI agents; exsel.shop and envision-connect.com explicitly allow OAI-SearchBot, PerplexityBot and ClaudeBot |

Policy:
- **Admit AI search and assistant fetchers on every public edition.** That is true today.
- **Leave the GPTBot throttle as it is.** It concerns model training, not appearing in ChatGPT search
  (OAI-SearchBot). Lifting it is the founder's choice.
- **Verified agents** (Visa Trusted Agent Protocol and similar): probe in EDMC P1 whether the Hostinger CDN passes
  signed agent requests.
- **Not checked:** the hPanel CDN bot-protection setting. Chrome stopped responding on that page; recheck when it
  responds.

## S14, S15

The specs are in the component contract:
- **S14:** read-only abilities plus a quote request; no order creation; per-account authentication.
- **S15:** gated drafts for thin descriptions and missing locales; no synthetic images; Merchant Center labels;
  about $750 to write 7,457 products in 20 languages at list price, before review time.

S15 waits for the founder to name the model provider and a budget. No Anthropic API key exists in the estate today.
