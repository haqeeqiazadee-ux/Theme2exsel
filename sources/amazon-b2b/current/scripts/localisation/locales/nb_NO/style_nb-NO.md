# nb_NO theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: neutral-professional (dere).
Price presentation: all_inclusive for default destination NO.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal language and avoid slang or colloquialisms.
- Maintain a professional and respectful tone.
- Employ correct grammar and punctuation according to Bokmål standards.
- Prioritize clarity and precision in all phrasing.
- Avoid overly complex sentence structures; favour concise wording.
- Use the pronoun 'dere' consistently for plural 'you'.
- Translate product specifications and technical terms accurately.
- Adapt measurements and units to Norwegian standards (e.g., metric system).
- Ensure consistency in terminology throughout the entire site.
- Avoid direct translation of idioms; use equivalent Norwegian expressions.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Hopp over til produktet |
| Find a product | Finn et produkt |
| Delivery | Levering |
| Returns | Returer |
| Getting a price | Få en pris |
| Ordering as a business | Bestilling som bedrift |
| My quote list | Min tilbudsliste |
| Type what you are looking for: a product name, brand, part number or EAN. | Skriv hva du leter etter: et produktnavn, merke, delenummer eller EAN. |
| Matching products loaded on this page: | Matchende produkter lastet på denne siden: |
| Your quote list holds | Din tilbudsliste inneholder |
| Your quote list is empty. Use Add to quote list on any product. | Din tilbudsliste er tom. Bruk Legg til i tilbudsliste på ethvert produkt. |
| Open your quote list | Åpne din tilbudsliste |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Skriv inn et gyldig mva-nummer for %s: 8 til 15 bokstaver og tall. |
| Purchase order number | Bestillingsnummer |
| Printed on our invoice so your accounts team can match it. | Trykt på vår faktura slik at regnskapsavdelingen din kan matche den. |
| VAT number | Mva-nummer |
| Enter a VAT number valid for %1$s, for example %2$s. | Skriv inn et gyldig mva-nummer for %1$s, for eksempel %2$s. |
| Single units welcome; any quantity quoted. | Enkeltenheter er velkomne; alle mengder oppgis. |
| This page carries no price: trade terms are quoted per customer. | Denne siden har ingen pris: handelsbetingelser oppgis per kunde. |
| Trade terms are quoted per customer. | Handelsbetingelser oppgis per kunde. |
| Returns policy and Terms 12 | Returpolicy og vilkår 12 |
| Store and prices | Butikk og priser |
| Show prices | Vis priser |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | En ordre kansellert etter forsendelse medfører et gebyr for restlagring; beløpet er spesifisert i vilkårene. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Når du har videresolgt en vare kan du ikke returnere den, med mindre den er funnet defekt innen 7 dager etter levering. |
| Returns policy | Returpolicy |
| Account | Konto |
| excl. VAT | eks. MVA |
| Product %d | Produkt %d |
| Quote request (%d items) | Prisforespørsel (%d varer) |
| Please quote trade pricing, availability and lead time. | Vennligst oppgi handelspriser, tilgjengelighet og leveringstid. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Firma: Kontaktperson: Leveringspostnummer: VAT-nummer: Behovs innen: |
| Continue with your quote list | Fortsett med din prisliste |
| Open your quote list (%d) | Åpne din prisliste (%d) |
| Added to your quote list | Lagt til din prisliste |
| Added %d to your quote list. | Lagt til %d til din prisliste. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Din prisliste inneholder allerede %d av denne varen; maksimum per linje er 999. |
| Start a quote list | Start en prisliste |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Salgsskatt beregnes ved utsjekk. Legg til i handlekurven, eller bygg en prisliste og vi svarer med handelsbetingelser. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Totale priser vises. Legg til i handlekurven, eller bygg en prisliste og vi svarer med handelsbetingelser. |

```check-config
{
  "locale": "nb_NO",
  "register": {
    "tone": "neutral-professional",
    "pronoun": "dere"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "du",
    "deg",
    "din",
    "ditt",
    "dere"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
