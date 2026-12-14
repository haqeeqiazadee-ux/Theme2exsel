# hr theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (Vi).
Price presentation: all_inclusive for default destination HR.
Typography: CLDR decimal ',' and grouping '.' with currency position after_space.

## Style rules
- Use formal address 'Vi' for all interactions.
- Maintain a professional and business-oriented tone.
- Avoid colloquialisms, slang, and contractions.
- Employ complete sentences and grammatically correct Croatian.
- Prioritize clarity and precision in all communication.
- Use Croatian numerals and date/time formats.
- Adapt terminology to reflect Croatian business practices.
- Ensure consistent use of technical terms and industry jargon.
- Avoid overly enthusiastic or promotional language.
- Respect Croatian cultural norms regarding politeness and formality.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Preskočiti na proizvod |
| Find a product | Pronađi proizvod |
| Delivery | Dostava |
| Returns | Povrati |
| Getting a price | Dobivanje cijene |
| Ordering as a business | Narudžba kao poduzeće |
| My quote list | Moj popis ponuda |
| Type what you are looking for: a product name, brand, part number or EAN. | Upišite što tražite: naziv proizvoda, marka, broj dijela ili EAN. |
| Matching products loaded on this page: | Usklađeni proizvodi učitani na ovoj stranici: |
| Your quote list holds | Vaš popis ponuda sadrži |
| Your quote list is empty. Use Add to quote list on any product. | Vaš popis ponuda je prazan. Koristite Dodaj na popis ponuda na bilo kojem proizvodu. |
| Open your quote list | Otvorite svoj popis ponuda |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Unesite PDV broj valjan za %s: 8 do 15 slova i brojeva. |
| Purchase order number | Broj narudžbe |
| Printed on our invoice so your accounts team can match it. | Tiskano na našoj fakturi kako bi ga vaša računovodstvena služba mogla uskladiti. |
| VAT number | PDV broj |
| Enter a VAT number valid for %1$s, for example %2$s. | Unesite PDV broj valjan za %1$s, na primjer %2$s. |
| Single units welcome; any quantity quoted. | Dozvoljene i pojedinačne jedinice; navedena je bilo koja količina. |
| This page carries no price: trade terms are quoted per customer. | Ova stranica ne sadrži cijenu: uvjeti trgovine navode se po kupcu. |
| Trade terms are quoted per customer. | Uvjeti trgovine navode se po kupcu. |
| Returns policy and Terms 12 | Pravila povrata i uvjeti 12 |
| Store and prices | Trgovina i cijene |
| Show prices | Prikaži cijene |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Narudžba otkazana nakon slanja podliježe naknadi za ponovno punjenje; iznos je naveden u uvjetima. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Nakon što ste preprodali artikl, ne možete ga vratiti, osim ako se utvrdi da je neispravan unutar 7 dana od isporuke. |
| Returns policy | Pravila povrata |
| Account | Račun |
| excl. VAT | bez PDV-a |
| Product %d | Proizvod %d |
| Quote request (%d items) | Zahtjev za ponudom (%d artikala) |
| Please quote trade pricing, availability and lead time. | Molimo Vas da navedete veleprodajnu cijenu, dostupnost i vrijeme isporuke. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Tvrtka: Kontakt osoba: Poštanski broj dostave: PDV broj: Potrebno do: |
| Continue with your quote list | Nastavite s popisom ponuda |
| Open your quote list (%d) | Otvorite popis ponuda (%d) |
| Added to your quote list | Dodano na popis ponuda |
| Added %d to your quote list. | Dodano %d na popis ponuda. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Vaš popis ponuda već sadrži %d ovog artikla; maksimalna količina po retku je 999. |
| Start a quote list | Pokrenite popis ponuda |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Porez na prodaju izračunava se prilikom odjave. Dodajte u košaricu ili izradite popis ponuda i mi ćemo Vam odgovoriti s uvjetima veleprodaje. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Prikazane ukupne cijene. Dodajte u košaricu ili izradite popis ponuda i mi ćemo Vam odgovoriti s uvjetima veleprodaje. |

```check-config
{
  "locale": "hr",
  "register": {
    "tone": "formal",
    "pronoun": "Vi"
  },
  "plural_forms": "nplurals=3; plural=(n % 10 == 1 && n % 100 != 11 ? 0 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? 1 : 2);",
  "nplurals": 3,
  "forbidden_register_terms": [
    "ti",
    "ja",
    "s tobom"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
