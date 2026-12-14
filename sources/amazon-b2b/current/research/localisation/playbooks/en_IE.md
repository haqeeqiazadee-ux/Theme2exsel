# en_IE theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: informal-professional (you).
Price presentation: all_inclusive for default destination IE.
Typography: CLDR decimal '.' and grouping ',' with currency position before.

## Style rules
- Use 'you' consistently for direct address, maintaining an informal-professional tone.
- Spell out numbers under ten; use numerals for ten and above.
- Use 'colour' instead of 'color'.
- Prioritise clarity and conciseness; avoid overly complex sentence structures.
- Adhere to Irish English vocabulary and phrasing where natural (e.g., 'petrol' instead of 'gasoline').
- Use the Euro symbol (€) before the amount, with a space between the symbol and the number (e.g., €100).
- Dates should be formatted as DD/MM/YYYY.
- Avoid American slang or colloquialisms; maintain a professional yet approachable voice.
- Use metric units exclusively.
- Ensure all product descriptions are factually accurate and avoid hyperbole.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Skip to product |
| Find a product | Find a product |
| Delivery | Delivery |
| Returns | Returns |
| Getting a price | Getting a price |
| Ordering as a business | Ordering as a business |
| My quote list | My quote list |
| Type what you are looking for: a product name, brand, part number or EAN. | Type what you are looking for: a product name, brand, part number or EAN. |
| Matching products loaded on this page: | Matching products loaded on this page: |
| Your quote list holds | Your quote list holds |
| Your quote list is empty. Use Add to quote list on any product. | Your quote list is empty. Use Add to quote list on any product. |
| Open your quote list | Open your quote list |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Enter a VAT number valid for %s: 8 to 15 letters and digits. |
| Purchase order number | Purchase order number |
| Printed on our invoice so your accounts team can match it. | Printed on our invoice so your accounts team can match it. |
| VAT number | VAT number |
| Enter a VAT number valid for %1$s, for example %2$s. | Enter a VAT number valid for %1$s, for example %2$s. |
| Single units welcome; any quantity quoted. | Single units welcome; any quantity quoted. |
| This page carries no price: trade terms are quoted per customer. | This page carries no price: trade terms are quoted per customer. |
| Trade terms are quoted per customer. | Trade terms are quoted per customer. |
| Returns policy and Terms 12 | Returns Policy and Terms 12 |
| Store and prices | Store and Prices |
| Show prices | Show Prices |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. |
| Returns policy | Returns Policy |
| Account | Account |
| excl. VAT | excl. VAT |
| Product %d | Product %d |
| Quote request (%d items) | Quote request (%d items) |
| Please quote trade pricing, availability and lead time. | Please quote trade pricing, availability and lead time. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Company: Contact name: Delivery postcode: VAT number: Needed by: |
| Continue with your quote list | Continue with your quote list |
| Open your quote list (%d) | Open your quote list (%d) |
| Added to your quote list | Added to your quote list |
| Added %d to your quote list. | Added %d to your quote list. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Your quote list already holds %d of this item; the maximum per line is 999. |
| Start a quote list | Start a quote list |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. |

```check-config
{
  "locale": "en_IE",
  "register": {
    "tone": "informal-professional",
    "pronoun": "you"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "I",
    "we",
    "they",
    "she",
    "he",
    "it"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
