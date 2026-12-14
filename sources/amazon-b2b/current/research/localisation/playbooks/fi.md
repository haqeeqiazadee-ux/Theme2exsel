# fi theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: neutral-professional (te).
Price presentation: all_inclusive for default destination FI.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal language and avoid slang.
- Employ the 'te' pronoun consistently for politeness and professional distance.
- Prioritize clarity and precision in technical descriptions.
- Adhere to Finnish grammatical rules, including case endings.
- Maintain a neutral tone; avoid overly enthusiastic or promotional language.
- Use complete sentences and avoid contractions.
- Translate units of measurement and currency accurately.
- Ensure consistency in terminology throughout the site.
- Avoid direct translation of idioms; adapt to Finnish cultural norms.
- Respect Finnish naming conventions for companies and products.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Siirry tuotteeseen |
| Find a product | Etsi tuote |
| Delivery | Toimitus |
| Returns | Palautukset |
| Getting a price | Hanki hinta |
| Ordering as a business | Tilaa yrityksenä |
| My quote list | Tarjouslistani |
| Type what you are looking for: a product name, brand, part number or EAN. | Kirjoita mitä etsit: tuotteen nimi, merkki, osanumero tai EAN. |
| Matching products loaded on this page: | Sopivat tuotteet ladattu tälle sivulle: |
| Your quote list holds | Tarjouslistasi sisältää |
| Your quote list is empty. Use Add to quote list on any product. | Tarjouslistasi on tyhjä. Käytä Lisää tarjouslistaan -toimintoa missä tahansa tuotteessa. |
| Open your quote list | Avaa tarjouslistasi |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Syötä %s:lle kelpaava arvonlisäveronumero: 8–15 kirjainta ja numeroa. |
| Purchase order number | Ostotilausnumero |
| Printed on our invoice so your accounts team can match it. | Tulostettu laskullemme, jotta kirjanpitotiimisi voi sovittaa sen. |
| VAT number | Arvonlisäveronumero |
| Enter a VAT number valid for %1$s, for example %2$s. | Syötä %1$s:lle kelpaava arvonlisäveronumero, esimerkiksi %2$s. |
| Single units welcome; any quantity quoted. | Yksittäiset tuotteet ovat tervetulleita; kaikki määrät tarjotaan. |
| This page carries no price: trade terms are quoted per customer. | Tällä sivulla ei ole hintaa: kauppaehdot tarjotaan asiakaskohtaisesti. |
| Trade terms are quoted per customer. | Kauppaehdot tarjotaan asiakaskohtaisesti. |
| Returns policy and Terms 12 | Palautuskäytäntö ja ehdot 12 |
| Store and prices | Kauppa ja hinnat |
| Show prices | Näytä hinnat |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Peruutettu tilaus lähetyksen jälkeen aiheuttaa täydennysmaksua; summa on määritelty ehdoissa. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Kun olet myynyt tuotteen uudelleen, et voi palauttaa sitä, paitsi jos se havaitaan vialliseksi 7 päivän sisällä toimituksesta. |
| Returns policy | Palautuskäytäntö |
| Account | Tili |
| excl. VAT | ALV:tä lukuun ottamatta |
| Product %d | Tuote %d |
| Quote request (%d items) | Tarjouspyyntö (%d tuotetta) |
| Please quote trade pricing, availability and lead time. | Pyydämme kauppahintaa, saatavuutta ja toimitusaikaa. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Yritys: Yhteyshenkilön nimi: Toimitusosoite: ALV-numero: Tarvitaan mennessä: |
| Continue with your quote list | Jatka tarjouslistallasi |
| Open your quote list (%d) | Avaa tarjouslistasi (%d) |
| Added to your quote list | Lisätty tarjouslistallesi |
| Added %d to your quote list. | Lisätty %d tarjouslistallesi. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Tarjouslistallasi on jo %d tätä tuotetta; maksimimäärä riviä kohden on 999. |
| Start a quote list | Aloita tarjouslista |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Myyntivero lasketaan kassalla. Lisää ostoskoriin tai luo tarjouslista, niin vastaamme kauppaehdoilla. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Kokonaishinnat näytetään. Lisää ostoskoriin tai luo tarjouslista, niin vastaamme kauppaehdoilla. |

```check-config
{
  "locale": "fi",
  "register": {
    "tone": "neutral-professional",
    "pronoun": "te"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "sinä",
    "sä",
    "sun",
    "se"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
