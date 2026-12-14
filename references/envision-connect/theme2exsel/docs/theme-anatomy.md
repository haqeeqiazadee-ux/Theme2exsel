# theme2exsel - page anatomy

Every page shares one shell: the skip link, the **header** (belt: text wordmark, "Deliver to",
department select + search + amber button, "Hello, sign in / Account & Lists", "Returns &
Orders", "Your Quote list" with a live count, "Basket" with a Store API count; then the
**department strip** on the darker band), `<main id="main">`, the **footer** (back to top;
content band with *Most stocked departments* and *How trade buying works* - the nine terms with
clause links; four link columns; wordmark and locale pills; legal strip with the page's
provenance line), the quote-list dialog and one toast region. Every non-product page also
carries the automated helper (`#assistant-slot`, launcher bottom-right, hidden until the script
runs). Order below is the order on the page; a section with no data is omitted.

## Home - `front-page.php`

1. **Hero strip** (`#featured`): six flat tiles on the hero accent colours, three photos each,
   pause / dots / arrows shown by the script, autoplay only without reduced motion, a fade into
   the grey card ground. Tiles come from the Customizer or the six largest categories with
   thumbnails.
2. **First card row** overlapping the hero: *Start a quote list* (the four largest departments;
   "Continue with your quote list" once this browser holds one) and three department quad
   cards.
3. **Answer card** (`#about`): kicker, H1, one answer paragraph, "Browse <largest department>",
   "How trade buying works", and *How can we help?* intent chips that open the helper.
4. **Department cards** (`#departments`): the next quad cards (children with pictures, filled
   with products), *Shop by brand* when brand data exists, the tall *New in* card.
5. **New-in rail** (`#new`): the newest products, "Price on enquiry" or the price.
6. **Trade account sign-in strip**.

## Product listing - `archive-product.php`, `taxonomy-product_cat.php`

Breadcrumb · H1 · answer paragraph (products, brands, how trade pricing works) · category
description (gated) · key-fact strip (products, brands, departments, in stock, list updated) ·
**Refine results** sidebar (category tree via `wp_list_categories()` with counts; *Brand* facet
from `pa_brand` or `product_brand`, omitted without brand data; *Availability*; a note that
facets narrow the loaded rows) · **info strip** ("1-48 of N results in X" + sort select, a real
GET form) · **list rows** (photo, title, datasheet facts - brand, SKU, EAN, available, delivery,
minimum order, four attributes - summary; side column: price or "Price on enquiry",
availability, *Add to quote list*, *Full specification*) · **Load more** (a real link to
`/page/N+1/`; the script fetches that page, appends its rows, keeps the address bar in step)
and the numbered **pager** (crawlable; hidden once the scroller runs) · *Need help choosing?*
band · *Buying X from us* FAQ from the trade terms.

## Search - `search.php`

Product searches (`?s=&post_type=product`) are routed here. Head as above ("Results for
"q"", results, brands and departments on this page) · refinements built from the results on
the page · strip · rows · scroller and pager · **Didn't find it?** (add words to narrow the
loaded rows / search again; browse the most common department; email a person with the query
prefilled). **Zero results**: "Nothing matched", search again, the largest departments by item
count, ask a person.

## Product - `woocommerce/single-product.php` + `content-single-product.php`

Breadcrumb · *On this page* jump nav · **head**: H1, "by <Brand>" (link to the brand archive or
a brand search), EAN and SKU · **gallery** (two-column thumbnail rail, stage, Zoom, count;
lightbox on the full-size files, keyboard arrows, focus trap) · **At a glance** (one factual
sentence + the first six attributes as key-fact tiles) · **About this item** (bullets from the
short description, gated) · **buy box**, sticky on desktop (prices off: "Price on enquiry",
availability confirmed on quotation, minimum order, quantity, *Add to quote list*, *Ask a
question*, enquiry reference, trust line, the nine terms with clause links; prices on: the
price in the destination's presentation from `theme2exsel_render_price()` - net + "VAT" line +
"Total incl. VAT" for GB and NL, one total price elsewhere, price + "plus applicable sales
tax" (and sales tax / total lines from an amazon-b2b offer) for the US - availability,
WooCommerce's add-to-basket form, *Add to quote list* beside it) · **In <Brand>'s words** (`ff_reasons`) · **Product description** (post content,
gated paragraph by paragraph) · **Product information** (grouped spec table with a filter:
visible attributes, weight and dimensions, then `ff_specs` groups) · **Product guides &
documents** (`ff_documents`; a PDF on this site loads in place only when opened; a manufacturer's document elsewhere is a plain link opened on demand) · **What's in the box**
(`ff_box_contents`) · **Questions and answers** (search box answering from the spec table and
FAQ; *Buying from us* answers from the terms; *Email this question*) · provenance line. After
`</main>`: the phone quote bar and the lightbox.

Product data contract (all optional):

| Source | Feeds |
|---|---|
| title, SKU, images, gallery | head, gallery, JSON-LD |
| GTIN (`_global_unique_id`, `_ean`, `ean`/`gtin` attribute) | codes, quote button, `gtinN` |
| `pa_brand` / `product_brand` | byline, row facts, facets, JSON-LD brand |
| short description | About bullets, row summary, meta description |
| description | Product description |
| visible attributes | at a glance (first six), spec table, row facts (first four) |
| `ff_specs` JSON `[{"group":"","specs":[{"name":"","value":""}]}]` | spec table groups |
| `ff_documents` JSON `[{"label":"","href":"https://...","meta":""}]` | documents |
| `ff_box_contents` JSON `["..."]` | in the box |
| `ff_reasons` JSON `["Heading. Sentence."]` | in the brand's words |
| `ff_moq`, `ff_delivery` | buy box, row facts |

## Basket, checkout, account - `page-cart.php`, `page-checkout.php`, `page-account.php`

Breadcrumb · H1 ("Your basket" / "Checkout" / "Your trade account") · answer line (item count,
VAT and delivery statements only when true) · `.ff-woo` wrapper with WooCommerce notices and the
classic shortcode (`[woocommerce_cart]`, `[woocommerce_checkout]`, `[woocommerce_my_account]`) ·
basket only: *Request a quote for this basket* (the lines as one prefilled email) · status region
· **Buying from us** trust band (who you are buying from, VAT, and the relevant terms with
clause cites). Checkout adds optional *Purchase order number* and *VAT number* fields
(the VAT number is format-checked against the billing country: GB, NL, DE, FR, BE, AT, IE, IT,
ES, PL, PT, SE, DK, FI, CZ, HU, LU; other countries 8-15 letters and digits; an optional VIES
check hooks `theme2exsel_vat_number_vies_result`) and puts email first. These pages are `noindex,follow`.

## Other

- `page.php`: breadcrumb, H1, content, page links, comments when open.
- `index.php`: posts as rows (title, date, excerpt), core pagination in the pager pills.
- `404.php`: "Page not found", search, largest departments, ask a person.
- `searchform.php`: the belt's department select + input + amber button (unique ids per use).

## Scripts (`assets/js/theme.js`, one deferred IIFE)

Quote list (localStorage `ff_quote_list`, `{ean, title, qty}`, 1-999 per line, coalesced by EAN
on read, emailed as one percent-encoded body) · modal focus trap with the page behind made inert
· footer quote links · Store API basket count (same origin) · sort submit · refinement toggle and
facets · infinite scroll over real page URLs · search refine · gallery and lightbox · lazy PDFs ·
spec filter · product Q&A · hero slider · rail chevrons · home quote card · automated helper
(non-modal region, `role="log"` replies, Escape closes and returns focus; optional same-origin
endpoint contract in the source comments).
