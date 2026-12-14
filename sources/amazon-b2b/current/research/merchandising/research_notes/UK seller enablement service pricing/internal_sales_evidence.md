# Internal evidence: what the seller-enablement packages actually sold for (2026-10-27)

Source: [e5_sales_history.py](../../pricing/e5_sales_history.py). It is a read-only aggregate of itsprime.co.uk's
WooCommerce order lines; digital-mindset.co holds a copy of the same history and was excluded. Output:
[e5_sales_history_2026-10-27.json](../../pricing/e5_sales_history_2026-10-27.json). Currency GBP. Prices are the
order-line gross. No customer data was read.

**Totals:** 170 paid orders (status processing or completed), £11,873.89 paid revenue across all products, goods
included. Order history runs from 2024-11-20 to 2026-06-22. Checkout now accepts bank transfer only; past orders used
Stripe (131), Square (61), Worldpay (51) and PayPal (~64).

| Package | Orders | Paid | Unpaid (on hold/pending) | Lost (cancelled/failed/refunded) | Paid £ | Unit price range seen |
|---|---|---|---|---|---|---|
| Professional Amazon Account (set-up) | 45 | 23 | 18 | 4 | 1,357.00 | £59-£249 |
| Amazon Seller Account Creation | 69 | 32 | 30 | 7 | 1,060.00 | £1-£49 (the £1 lines look like tests) |
| We Source We Manage (Wholesale), existing sellers | 25 | 9 | 16 | 0 | 831.60 | £0-£118.80 |
| Amazon Dropshipping | 37 | 13 | 13 | 11 | 651.00 | £1-£59 |
| Individual Amazon Account (set-up) | 62 | 21 | 29 | 12 | 609.00 | £1-£29 |
| eBay Dropshipping | 9 | 5 | 4 | 0 | 495.00 | £99 |
| Amazon Wholesale (package) | 58 | 9 | **45** | 3 | 356.40 | £0-£118.80 |
| Amazon Private Label Account Management (3 product IDs combined) | 16 | 8 | 6 | 2 | 604.80 | £0-£178.80 |
| eBay Seller Account Management | 5 | 2 | 3 | 0 | 198.00 | £99-£199 |
| We Source We Manage (Private Label), existing sellers | 20 | 3 | **17** | 0 | 178.80 | £0-£178.80 |
| Amazon and eBay Dropshipping Bundle | 9 | 1 | 8 | 0 | 139.00 | £139 |
| TikTok Shop Management (monthly) | 9 | 1 | **8** | 0 | 99.00 | £99 |
| TikTok Shop Account Creation | 4 | 1 | 3 | 0 | 99.00 | £99 |
| eBay Seller Account Creation | 4 | 2 | 2 | 0 | 98.00 | £49 |
| Product Hunting Package | 1 | 1 | 0 | 0 | 58.80 | £58.80 |
| Amazon Product Hunting (Wholesale) | 1 | 1 | 0 | 0 | 34.80 | £34.80 |
| Professional / Individual Amazon Account (Starter Plan) | 2 | 2 | 0 | 0 | 28.00 | £19 / £9 |

Readings:
1. **Account set-up is the volume product.** Account set-ups (Professional, Individual and Amazon Seller Account
   Creation) make up 76 of the roughly 125 paid service lines, at £29-£59 typical.
2. **Monthly management sells poorly at checkout.** TikTok Shop Management and the We Source We Manage and Amazon
   Wholesale packages show 70-90% of orders left unpaid. They behave like enquiries, not purchases, which points to
   a consultation-first funnel for retainers.
3. **The site also sold goods.** Korean skincare and household lines were sold in wholesale-sized lines, for example
   £960 for one serum at £6.40 a unit. That is supply to resellers (E4), not E5.
4. **The site carries test and zero-price lines** (£0 and £1). They must be excluded from any price anchor.
