# nl_BE theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: informal (je).
Price presentation: all_inclusive for default destination BE.
Typography: CLDR decimal ',' and grouping '.' with currency position before_space.

## Style rules
- Use informal 'je' pronoun consistently.
- Employ Belgian-Dutch vocabulary and phrasing.
- Avoid overly formal or technical jargon.
- Maintain a conversational and approachable tone.
- Use correct Dutch spelling for Belgium (e.g., 'c' vs. 'k').
- Adapt measurements and units to Belgian standards (e.g., metric system).
- Ensure date and number formats are appropriate for Belgium (e.g., dd/mm/yyyy).
- Prioritize clarity and conciseness in all communication.
- Use 'u' only in very formal contexts (e.g., initial contact with a high-level executive).
- Avoid Anglicisms where a suitable Dutch equivalent exists.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Ga naar het product |
| Find a product | Zoek een product |
| Delivery | Levering |
| Returns | Retourneren |
| Getting a price | Een prijs aanvragen |
| Ordering as a business | Bestellen als bedrijf |
| My quote list | Mijn offerte lijst |
| Type what you are looking for: a product name, brand, part number or EAN. | Typ wat u zoekt: een productnaam, merk, onderdeelnummer of EAN. |
| Matching products loaded on this page: | Overeenkomende producten werden geladen op deze pagina: |
| Your quote list holds | Uw offerte lijst bevat |
| Your quote list is empty. Use Add to quote list on any product. | Uw offerte lijst is leeg. Gebruik 'Toevoegen aan offerte lijst' bij elk product. |
| Open your quote list | Open uw offerte lijst |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Voer een BTW-nummer in dat geldig is voor %s: 8 tot 15 letters en cijfers. |
| Purchase order number | Bestelnummer |
| Printed on our invoice so your accounts team can match it. | Gedrukt op onze factuur zodat uw administratie het kan matchen. |
| VAT number | BTW-nummer |
| Enter a VAT number valid for %1$s, for example %2$s. | Voer een BTW-nummer in dat geldig is voor %1$s, bijvoorbeeld %2$s. |
| Single units welcome; any quantity quoted. | Ook losse eenheden zijn welkom; elke hoeveelheid wordt aangeboden. |
| This page carries no price: trade terms are quoted per customer. | Deze pagina bevat geen prijs: handelsvoorwaarden worden per klant geciteerd. |
| Trade terms are quoted per customer. | Handelsvoorwaarden worden per klant geciteerd. |
| Returns policy and Terms 12 | Retourbeleid en Voorwaarden 12 |
| Store and prices | Winkel en prijzen |
| Show prices | Prijzen tonen |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Een bestelling die na verzending wordt geannuleerd, is onderhevig aan een restocking fee; het bedrag staat vermeld in de voorwaarden. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Zodra u een artikel heeft doorverkocht, kunt u het niet meer retourneren, tenzij het binnen 7 dagen na levering defect wordt geconstateerd. |
| Returns policy | Retourbeleid |
| Account | Account |
| excl. VAT | excl. BTW |
| Product %d | Product %d |
| Quote request (%d items) | Offerteaanvraag (%d items) |
| Please quote trade pricing, availability and lead time. | Gelieve een prijsopgave te doen voor de handelsprijzen, beschikbaarheid en levertijd. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Bedrijf: Contactpersoon: Bezorgpostcode: BTW-nummer: Benodigd tegen: |
| Continue with your quote list | Ga verder met uw offerte lijst |
| Open your quote list (%d) | Open uw offerte lijst (%d) |
| Added to your quote list | Toegevoegd aan uw offerte lijst |
| Added %d to your quote list. | Toegevoegd %d aan uw offerte lijst. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Uw offerte lijst bevat al %d van dit item; het maximum per regel is 999. |
| Start a quote list | Start een offerte lijst |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Omzetbelasting wordt berekend bij het afrekenen. Voeg toe aan uw winkelwagen, of maak een offerte lijst en wij antwoorden met handelstermen. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Totale prijzen worden weergegeven. Voeg toe aan uw winkelwagen, of maak een offerte lijst en wij antwoorden met handelstermen. |

```check-config
{
  "locale": "nl_BE",
  "register": {
    "tone": "informal",
    "pronoun": "je"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "u",
    "Uw"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
