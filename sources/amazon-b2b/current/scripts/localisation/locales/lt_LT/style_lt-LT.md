# lt_LT theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (Jūs).
Price presentation: all_inclusive for default destination LT.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal 'Jūs' throughout all communication.
- Maintain a professional and respectful tone.
- Employ precise and technical terminology relevant to B2B contexts.
- Avoid colloquialisms, slang, and overly casual language.
- Prioritize clarity and conciseness in phrasing.
- Adhere to Lithuanian grammar and punctuation rules strictly.
- Use full company names and titles where appropriate.
- Translate measurements and units of measure accurately.
- Ensure consistency in terminology across all content.
- Avoid direct translations that sound unnatural in Lithuanian; adapt for local business customs.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Praleisti prie produkto |
| Find a product | Rasti produktą |
| Delivery | Pristatymas |
| Returns | Grąžinimai |
| Getting a price | Gauti kainą |
| Ordering as a business | Užsakymas kaip įmonei |
| My quote list | Mano pasiūlymų sąrašas |
| Type what you are looking for: a product name, brand, part number or EAN. | Įveskite ką ieškote: produkto pavadinimą, prekės ženklą, dalies numerį arba EAN. |
| Matching products loaded on this page: | Atitinkami produktai įkelti šiame puslapyje: |
| Your quote list holds | Jūsų pasiūlymų sąraše yra |
| Your quote list is empty. Use Add to quote list on any product. | Jūsų pasiūlymų sąrašas yra tuščias. Naudokite Pridėti į pasiūlymų sąrašą bet kuriame produkte. |
| Open your quote list | Atidaryti Jūsų pasiūlymų sąrašą |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Įveskite PVM numerį, galiojantį %s: nuo 8 iki 15 raidžių ir skaičių. |
| Purchase order number | Užsakymo numeris |
| Printed on our invoice so your accounts team can match it. | Atspausdinta mūsų sąskaitoje, kad Jūsų apskaitos komanda galėtų jį susieti. |
| VAT number | PVM numeris |
| Enter a VAT number valid for %1$s, for example %2$s. | Įveskite PVM numerį, galiojantį %1$s, pavyzdžiui %2$s. |
| Single units welcome; any quantity quoted. | Vienetai laukiami; bet koks kiekis nurodytas. |
| This page carries no price: trade terms are quoted per customer. | Šiame puslapyje nėra kainos: prekybos sąlygos nurodomos kiekvienam klientui. |
| Trade terms are quoted per customer. | Prekybos sąlygos nurodomos kiekvienam klientui. |
| Returns policy and Terms 12 | Grąžinimo politika ir sąlygos 12 |
| Store and prices | Parduotuvė ir kainos |
| Show prices | Rodyti kainas |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Už atšuktą užsakymą po išsiuntimo taikomas papildymo mokestis; suma nurodyta sąlygose. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Jei Jūs perpardavėte prekę, jos negalite grąžinti, nebent ji paaiškėtų su defektais per 7 dienas nuo pristatymo. |
| Returns policy | Grąžinimo politika |
| Account | Paskyra |
| excl. VAT | be PVM |
| Product %d | Produktas %d |
| Quote request (%d items) | Citatos užklausa (%d elementų) |
| Please quote trade pricing, availability and lead time. | Prašome nurodyti didmeninę kainą, prieinamumą ir pristatymo laiką. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Įmonė: Kontaktinis asmuo: Pristatymo pašto kodas: PVM numeris: Reikalingas iki: |
| Continue with your quote list | Tęsti su Jūsų citatos sąrašu |
| Open your quote list (%d) | Atidaryti Jūsų citatos sąrašą (%d) |
| Added to your quote list | Pridėta į Jūsų citatos sąrašą |
| Added %d to your quote list. | Pridėta %d į Jūsų citatos sąrašą. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Jūsų citatos sąraše jau yra %d šios prekės; maksimalus kiekis eilutėje yra 999. |
| Start a quote list | Pradėti citatos sąrašą |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Mokesčiai skaičiuojami atsiskaitymo metu. Pridėkite į krepšelį arba susikurkite citatos sąrašą, o mes atsakysime su didmeninėmis sąlygomis. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Rodytos bendros kainos. Pridėkite į krepšelį arba susikurkite citatos sąrašą, o mes atsakysime su didmeninėmis sąlygomis. |

```check-config
{
  "locale": "lt_LT",
  "register": {
    "tone": "formal",
    "pronoun": "Jūs"
  },
  "plural_forms": "nplurals=3; plural=(n % 10 == 1 && n % 100 != 11 ? 0 : n % 10 >= 2 && (n % 100 < 10 || n % 100 >= 20) ? 1 : 2);",
  "nplurals": 3,
  "forbidden_register_terms": [
    "tu",
    "tavo",
    "tau"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
