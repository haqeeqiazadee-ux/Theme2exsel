# sv_SE theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: neutral-professional (ni).
Price presentation: all_inclusive for default destination SE.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal Swedish ('ni' for 'you' plural/formal singular).
- Maintain a neutral-professional tone; avoid slang or colloquialisms.
- Prioritize clarity and precision in technical descriptions.
- Adhere to Swedish grammar and punctuation standards.
- Use complete sentences and avoid overly concise phrasing.
- Translate product names and categories consistently.
- Adapt measurements and units to Swedish standards (e.g., metric system).
- Ensure all numbers and currency are formatted correctly for Sweden (e.g., using commas for decimals).
- Avoid direct translation of idioms; find equivalent Swedish expressions.
- Respect Swedish business etiquette and formality.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Hoppa till produkten |
| Find a product | Hitta en produkt |
| Delivery | Leverans |
| Returns | Returer |
| Getting a price | Få ett pris |
| Ordering as a business | Beställ som ett företag |
| My quote list | Min offertlista |
| Type what you are looking for: a product name, brand, part number or EAN. | Skriv vad ni söker: ett produktnamn, märke, artikelnummer eller EAN. |
| Matching products loaded on this page: | Matchande produkter laddade på denna sida: |
| Your quote list holds | Er offertlista innehåller |
| Your quote list is empty. Use Add to quote list on any product. | Er offertlista är tom. Använd Lägg till i offertlista på valfri produkt. |
| Open your quote list | Öppna er offertlista |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Ange ett momsnummer giltigt för %s: 8 till 15 bokstäver och siffror. |
| Purchase order number | Beställningsnummer |
| Printed on our invoice so your accounts team can match it. | Tryckt på vår faktura så att ert redovisningsteam kan matcha det. |
| VAT number | Momsnummer |
| Enter a VAT number valid for %1$s, for example %2$s. | Ange ett momsnummer giltigt för %1$s, till exempel %2$s. |
| Single units welcome; any quantity quoted. | Enstaka enheter välkomnas; valfri kvantitet offereras. |
| This page carries no price: trade terms are quoted per customer. | Denna sida innehåller inget pris: handelsvillkor offereras per kund. |
| Trade terms are quoted per customer. | Handelsvillkor offereras per kund. |
| Returns policy and Terms 12 | Returpolicy och Villkor 12 |
| Store and prices | Butik och priser |
| Show prices | Visa priser |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | En beställning som avbryts efter avsändning medför en återställningsavgift; beloppet anges i villkoren. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | När ni har sålt en vara vidare kan ni inte returnera den, om den inte visar sig vara defekt inom 7 dagar efter leverans. |
| Returns policy | Returpolicy |
| Account | Konto |
| excl. VAT | exkl. moms |
| Product %d | Produkt %d |
| Quote request (%d items) | Offertförfrågan (%d artiklar) |
| Please quote trade pricing, availability and lead time. | Var vänlig och ange partipris, tillgänglighet och ledtid. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Företag: Kontaktperson: Leveranspostnummer: Momsnummer: Behövs senast: |
| Continue with your quote list | Fortsätt med er offertlista |
| Open your quote list (%d) | Öppna er offertlista (%d) |
| Added to your quote list | Tillagd till er offertlista |
| Added %d to your quote list. | Ni har lagt till %d i er offertlista. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Er offertlista innehåller redan %d av denna artikel; det maximala antalet per rad är 999. |
| Start a quote list | Starta en offertlista |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Moms beräknas i kassan. Lägg till i varukorgen, eller skapa en offertlista så svarar vi med partivillkor. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Totalpriserna visas. Lägg till i varukorgen, eller skapa en offertlista så svarar vi med partivillkor. |

```check-config
{
  "locale": "sv_SE",
  "register": {
    "tone": "neutral-professional",
    "pronoun": "ni"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "du",
    "din",
    "dig",
    "de",
    "deras"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
