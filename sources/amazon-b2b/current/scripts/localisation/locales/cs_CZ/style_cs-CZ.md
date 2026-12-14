# cs_CZ theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (vy).
Price presentation: all_inclusive for default destination CZ.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal language with the pronoun 'vy' for all interactions.
- Maintain a professional and business-oriented tone.
- Avoid colloquialisms, slang, and contractions.
- Use complete sentences and proper grammar.
- Prioritize clarity and precision in all communication.
- Adhere to Czech punctuation rules (e.g., use of commas and quotation marks).
- Translate product descriptions and technical specifications accurately and comprehensively.
- Ensure consistent terminology throughout the localized content.
- Respect Czech cultural norms and business etiquette.
- Use the correct Czech number formatting (decimal comma and space as a thousands separator).

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Přejít k produktu |
| Find a product | Najít produkt |
| Delivery | Doručení |
| Returns | Vrácení |
| Getting a price | Získání ceny |
| Ordering as a business | Objednávání jako firma |
| My quote list | Můj seznam nabídek |
| Type what you are looking for: a product name, brand, part number or EAN. | Zadejte, co hledáte: název produktu, značku, číslo dílu nebo EAN. |
| Matching products loaded on this page: | Shodné produkty načteny na této stránce: |
| Your quote list holds | Váš seznam nabídek obsahuje |
| Your quote list is empty. Use Add to quote list on any product. | Váš seznam nabídek je prázdný. Použijte tlačítko Přidat do seznamu nabídek u jakéhokoli produktu. |
| Open your quote list | Otevřít seznam nabídek |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Zadejte platné DIČ pro %s: 8 až 15 písmen a číslic. |
| Purchase order number | Číslo objednávky |
| Printed on our invoice so your accounts team can match it. | Vytištěno na naší faktuře, aby jej mohla porovnat vaše účetní. |
| VAT number | DIČ |
| Enter a VAT number valid for %1$s, for example %2$s. | Zadejte platné DIČ pro %1$s, například %2$s. |
| Single units welcome; any quantity quoted. | Vítáme i jednotlivé kusy; ceny jsou uváděny pro jakékoli množství. |
| This page carries no price: trade terms are quoted per customer. | Tato stránka neobsahuje ceny: obchodní podmínky jsou uváděny pro každého zákazníka. |
| Trade terms are quoted per customer. | Obchodní podmínky jsou uváděny pro každého zákazníka. |
| Returns policy and Terms 12 | Zásady vracení zboží a podmínky 12 |
| Store and prices | Obchod a ceny |
| Show prices | Zobrazit ceny |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Objednávka zrušená po odeslání podléhá poplatku za opětovné zařazení do skladu; výše poplatku je uvedena v podmínkách. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Jakmile zboží znovu prodáte, nemůžete jej vrátit, pokud se neprokáže vada do 7 dnů od doručení. |
| Returns policy | Zásady vracení zboží |
| Account | Účet |
| excl. VAT | bez DPH |
| Product %d | Produkt %d |
| Quote request (%d items) | Žádost o cenovou nabídku (%d položek) |
| Please quote trade pricing, availability and lead time. | Prosím uveďte velkoobchodní ceny, dostupnost a dodací lhůtu. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Společnost: Kontaktní osoba: PSC dodání: DIČ: Potřebuji do: |
| Continue with your quote list | Pokračovat v seznamu nabídek |
| Open your quote list (%d) | Otevřít seznam nabídek (%d) |
| Added to your quote list | Přidáno do seznamu nabídek |
| Added %d to your quote list. | Přidáno %d do seznamu nabídek. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Váš seznam nabídek již obsahuje %d této položky; maximální množství na řádek je 999. |
| Start a quote list | Vytvořit seznam nabídek |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Daň z prodeje se vypočítá při pokladně. Přidejte do košíku nebo vytvořte seznam nabídek a my vám odpovíme s obchodními podmínkami. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Zobrazeny celkové ceny. Přidejte do košíku nebo vytvořte seznam nabídek a my vám odpovíme s obchodními podmínkami. |

```check-config
{
  "locale": "cs_CZ",
  "register": {
    "tone": "formal",
    "pronoun": "vy"
  },
  "plural_forms": "nplurals=3; plural=(n == 1 ? 0 : n >= 2 && n <= 4 ? 1 : 2);",
  "nplurals": 3,
  "forbidden_register_terms": [
    "ty",
    "tvoje",
    "tvůj",
    "tebe"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
