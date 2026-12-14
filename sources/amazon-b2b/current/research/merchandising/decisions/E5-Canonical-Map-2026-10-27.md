# E5 Services on yousell.online: canonical map (2026-10-27)

Founder ruling, S9, 2026-10-27: "carry E5 Services on yousell.online; canonicalise the duplicate package pages to it."

A canonical tag may point only at an equivalent page. Pointing it at a page with different scope or a different
price is a misleading signal, which Google ignores. So the map has three outcomes:
- **applied**, where an equivalent yousell.online page exists;
- **held**, until the yousell.online page or a single price exists;
- **not E5**: generic agency pages, which S11 takes out of E5 and which are never pointed at yousell.online.

Evidence:
- Inventory: [e5_canonical_inventory.py](e5_canonical_inventory.py) and its JSON (read-only).
- Change: [scripts/oneshot/e5_apply_canonicals.py](../../../scripts/oneshot/e5_apply_canonicals.py), with a dry run,
  an apply receipt and a rollback.
- Receipts are in [receipts/](receipts/).

## Applied (live, verified 2026-10-27)

| digital-mindset.co page | Canonical now points to | Verification |
|---|---|---|
| /fulfilment/ (post 21156) | https://yousell.online/third-party-logistics-services/ | rendered `<link rel="canonical">` checked on the plain cached URL |
| /tiktok-shop/ (post 37628) | https://yousell.online/ (TikTok Shop setup and management) | same |

How it was done:
- The Yoast field `_yoast_wpseo_canonical` was set on each page; both were empty before.
- Each page was purged from LiteSpeed Cache and WP Fastest Cache.
- Receipt: `receipts/e5_canonicals_apply_20261027T114522Z.json`.
- Rollback: `python scripts/oneshot/e5_apply_canonicals.py --rollback <that receipt>` restores the empty values.

The first apply attempt stopped after writing the Fulfilment value, because the cache plugin printed page HTML after
the script's result. The parser was fixed and the run repeated with the original values taken from the dry-run
receipt `receipts/e5_canonicals_dry-run_20261027T114349Z.json`. The rollback therefore restores the true originals.

## Held: the yousell.online page or a single price must exist first

| digital-mindset.co page | Intended yousell.online target | Blocker |
|---|---|---|
| Amazon Account Creation (28927) | /account-creation/ (covers TikTok, Amazon and eBay set-up) | **price conflict**: yousell says "Get Started Now (£10)"; digital-mindset sells it at £49 and £149 |
| Winning Products Access Plan (44053), Product Hunting (28794) | /product-catalogue/ (data-backed product research) | scope and price to confirm |
| Amazon Plans (38045), eBay Plans (38067), Dropshipping Plans (39376), Ecommerce Plans (35693) | new plan pages on yousell | yousell's /price-plans/ only holds "TikTok Shop Management £99 /Month" |
| Amazon Services (8024), Amazon A to Z (8713), Amazon Private Label (28744), Amazon Wholesale (28596), Pay Per Click (27816), eBay Services (33329), Marketplaces (34769), Facebook Shop (37616) | new E5 package pages on yousell | pages not yet created |
| Social Commerce (37596), How to sell on amazon (31950) | none needed for now | already noindex on digital-mindset.co |
| Book Your Free Consultancy (38514) | a yousell booking page (the Rox appointment plugin is already active there) | page not yet created |

Order of work:
1. Build the E5 package pages on yousell.online, through the theme2exsel Services pack, or as interim WordPress
   pages if the founder wants them sooner.
2. Re-run `e5_apply_canonicals.py` with the new pairs added. Each is checked, applied, verified and receipted the
   same way.

## Packages that need one price before yousell.online can carry them

Each of these is a WooCommerce product on digital-mindset.co. The same package appears at different prices, or twice:

| Package | Prices found (product IDs) |
|---|---|
| Amazon seller account creation | £49 (39239), £149 "Amazon Account Creation" (24385), £29 "(Amazon Private Label)" (37445); yousell.online page says £10 |
| Amazon Private Label Account Management | £99 (39256), £125 (26362), £129 (37449) |
| eBay Seller Account Creation | £49 twice (39258, 37457) |
| eBay Seller Account Management | £99 twice (39260, 33146) |
| Product Hunting for eBay | £39 twice (39263, 37455) |
| Amazon account types | Individual £29 / Individual Starter £9 / Professional £59 / Professional Starter £19 (39246, 39244, 39251, 39249) |
| A+ Product Listing & Content Optimisation (Private Label) | £3 (31386); probably a placeholder price |

Once there is one price per package:
- it becomes a yousell.online product;
- the digital-mindset.co product is pointed at it;
- the EDMC parity guard (contract C10) keeps page, feed and agent answer the same from then on.

## Not E5: left on digital-mindset.co, no canonical to yousell.online

Ecommerce Solutions, Shopify Services, WordPress Services, Website Design & Development, SEO, Content Creation,
Social Media Marketing, Search Engine Marketing, Email Marketing, Graphic Designing, Digital Marketing, Digital
Marketing Plans, Google My Business.

These are the generic agency lines S11 retires from E5. Moving them to digisel.co.uk or retiring them is a separate
founder call.

## itsprime.co.uk

Every URL tested (/, /amazon-services/, /shop/) serves a 449-byte page whose script sends the visitor to the
digisel.co.uk home page. So there is nothing on itsprime.co.uk to canonicalise.

Sending its package URLs to yousell.online instead needs two things:
- a change to that redirect, which the founder set up to point at digisel.co.uk;
- the yousell.online pages, which don't exist yet.

The redirect is the founder's call.

## Found on yousell.online while mapping

- **/price-plans/ advertises "TikTok Shop Management £99 /Month"**: a recurring plan on the E5 domain. This is
  confirmation 1 under S10 in the execution pack. If sole traders buy it and it renews, the subscription rules apply
  from 1 Jan 2027.
- **/pricing/ is leftover theme demo content.** It offers "Bespke SEO Services", "Cybersecurity Services" and
  "$14.99 Monthly" plans. Prices that aren't real offers are a misleading-pricing risk under the DMCC Act.
  Recommendation: unpublish it, or set it to noindex and remove it from the menu. That changes a live page, so it
  needs the founder's go-ahead.
