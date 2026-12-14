# da_DK theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: neutral-professional (I).
Price presentation: all_inclusive for default destination DK.
Typography: CLDR decimal ',' and grouping '.' with currency position after_space.

## Style rules
- Use formal 'De' and 'Dem' for addressing customers (avoid 'Du' and 'Dig').
- Maintain a professional and neutral tone; avoid overly enthusiastic language.
- Use complete sentences and avoid colloquialisms or slang.
- Prioritize clarity and precision in technical descriptions.
- Adhere to Danish grammar and punctuation rules meticulously.
- Translate product names and descriptions accurately, respecting industry terminology.
- Use correct Danish currency format (DKK).
- Avoid direct translations that sound unnatural in Danish; adapt phrasing for fluency.
- Use the 24-hour clock format.
- Capitalize the first word of each sentence.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Spring til produktet |
| Find a product | Find et produkt |
| Delivery | Levering |
| Returns | Returneringer |
| Getting a price | Få en pris |
| Ordering as a business | Bestilling som virksomhed |
| My quote list | Min pristilbudsliste |
| Type what you are looking for: a product name, brand, part number or EAN. | Indtast hvad du søger efter: et produktnavn, mærke, varenummer eller EAN. |
| Matching products loaded on this page: | Matchende produkter indlæst på denne side: |
| Your quote list holds | Din pristilbudsliste indeholder |
| Your quote list is empty. Use Add to quote list on any product. | Din pristilbudsliste er tom. Brug Tilføj til pristilbudsliste på ethvert produkt. |
| Open your quote list | Åbn din pristilbudsliste |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Indtast et gyldigt momsnummer for %s: 8 til 15 bogstaver og tal. |
| Purchase order number | Ordrenummer |
| Printed on our invoice so your accounts team can match it. | Trykt på vores faktura, så dit regnskabsteam kan matche det. |
| VAT number | Momsnummer |
| Enter a VAT number valid for %1$s, for example %2$s. | Indtast et gyldigt momsnummer for %1$s, f.eks. %2$s. |
| Single units welcome; any quantity quoted. | Enkelte enheder er velkomne; enhver mængde kan angives. |
| This page carries no price: trade terms are quoted per customer. | Denne side indeholder ingen pris: handelsbetingelserne er angivet pr. kunde. |
| Trade terms are quoted per customer. | Handelsbetingelserne er angivet pr. kunde. |
| Returns policy and Terms 12 | Returpolitik og Vilkår 12 |
| Store and prices | Butik og priser |
| Show prices | Vis priser |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | En ordre annulleret efter afsendelse medfører et genopfyldningsgebyr; beløbet er angivet i vilkårene. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Når du har videresolgt en vare, kan du ikke returnere den, medmindre den viser sig at være defekt inden for 7 dage efter levering. |
| Returns policy | Returpolitik |
| Account | Konto |
| excl. VAT | eks. moms |
| Product %d | Produkt %d |
| Quote request (%d items) | Prisanmodning (%d varer) |
| Please quote trade pricing, availability and lead time. | Angiv venligst erhvervspriser, tilgængelighed og leveringstid. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Firma: Kontaktnavn: Leveringspostnummer: Momsnummer: Behov for: |
| Continue with your quote list | Fortsæt med din prisliste |
| Open your quote list (%d) | Åbn din prisliste (%d) |
| Added to your quote list | Tilføjet til din prisliste |
| Added %d to your quote list. | Tilføjet %d til din prisliste. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Din prisliste indeholder allerede %d af denne vare; maksimum pr. linje er 999. |
| Start a quote list | Start en prisliste |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Salgsafgift beregnes ved kassen. Tilføj til din kurv, eller opret en prisliste, og vi svarer med erhvervsbetingelser. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Samlede priser vises. Tilføj til din kurv, eller opret en prisliste, og vi svarer med erhvervsbetingelser. |

```check-config
{
  "locale": "da_DK",
  "register": {
    "tone": "neutral-professional",
    "pronoun": "I"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "jeg",
    "min",
    "mit",
    "du",
    "dig",
    "din",
    "dit"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
