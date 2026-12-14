# sk_SK theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (vy).
Price presentation: all_inclusive for default destination SK.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal language consistently throughout.
- Address the user with 'Vy' (formal 'you') and appropriate verb conjugations.
- Maintain a professional and respectful tone.
- Avoid colloquialisms, slang, and contractions.
- Use complete sentences and avoid overly casual phrasing.
- Prioritize clarity and precision in all communication.
- Adhere to Slovak grammatical rules and punctuation standards.
- Use correct Slovak terminology for B2B products and services.
- Translate product descriptions accurately and technically.
- Ensure consistency in terminology across the entire platform.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Preskočiť na produkt |
| Find a product | Nájsť produkt |
| Delivery | Doručenie |
| Returns | Vrátenie tovaru |
| Getting a price | Získanie ceny |
| Ordering as a business | Objednávanie ako firma |
| My quote list | Môj zoznam ponúk |
| Type what you are looking for: a product name, brand, part number or EAN. | Napíšte, čo hľadáte: názov produktu, značku, číslo dielu alebo EAN. |
| Matching products loaded on this page: | Zhodné produkty načítané na tejto stránke: |
| Your quote list holds | Váš zoznam ponúk obsahuje |
| Your quote list is empty. Use Add to quote list on any product. | Váš zoznam ponúk je prázdny. Použite tlačidlo Pridať do zoznamu ponúk na ľubovoľnom produkte. |
| Open your quote list | Otvoriť zoznam ponúk |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Zadajte platné DPH číslo pre %s: 8 až 15 písmen a číslic. |
| Purchase order number | Číslo objednávky |
| Printed on our invoice so your accounts team can match it. | Vytlačené na našej faktúre, aby ho mohol porovnať váš účtovný tím. |
| VAT number | DPH číslo |
| Enter a VAT number valid for %1$s, for example %2$s. | Zadajte platné DPH číslo pre %1$s, napríklad %2$s. |
| Single units welcome; any quantity quoted. | Vítame aj jednotlivé kusy; uvádzané množstvo je akékoľvek. |
| This page carries no price: trade terms are quoted per customer. | Táto stránka neobsahuje cenu: obchodné podmienky sú uvádzané pre každého zákazníka. |
| Trade terms are quoted per customer. | Obchodné podmienky sú uvádzané pre každého zákazníka. |
| Returns policy and Terms 12 | Zásady vrátenia a Podmienky 12 |
| Store and prices | Obchod a ceny |
| Show prices | Zobraziť ceny |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Objednávka zrušená po odoslaní podlieha poplatku za opätovné naskladnenie; výška je uvedená v podmienkach. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Akonáhle ste tovar predali, nemôžete ho vrátiť, pokiaľ sa nezistí, že je vadný do 7 dní od doručenia. |
| Returns policy | Zásady vrátenia |
| Account | Účet |
| excl. VAT | bez DPH |
| Product %d | Produkt %d |
| Quote request (%d items) | Žiadosť o cenovú ponuku (%d položiek) |
| Please quote trade pricing, availability and lead time. | Prosím, uveďte obchodné ceny, dostupnosť a dodaciu dobu. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Spoločnosť: Kontaktná osoba: PSČ doručenia: DIČ: Potrebujem do: |
| Continue with your quote list | Pokračujte so svojím zoznamom cien |
| Open your quote list (%d) | Otvorte si svoj zoznam cien (%d) |
| Added to your quote list | Pridané do vášho zoznamu cien |
| Added %d to your quote list. | Pridal som %d do vášho zoznamu cien. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Váš zoznam cien už obsahuje %d tejto položky; maximum na riadok je 999. |
| Start a quote list | Začnite zoznam cien |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Daň z predaja sa vypočíta pri pokladni. Pridajte do košíka alebo si vytvorte zoznam cien a my vám odpovieme obchodnými podmienkami. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Zobrazené celkové ceny. Pridajte do košíka alebo si vytvorte zoznam cien a my vám odpovieme obchodnými podmienkami. |

```check-config
{
  "locale": "sk_SK",
  "register": {
    "tone": "formal",
    "pronoun": "vy"
  },
  "plural_forms": "nplurals=3; plural=(n == 1 ? 0 : n >= 2 && n <= 4 ? 1 : 2);",
  "nplurals": 3,
  "forbidden_register_terms": [
    "ty",
    "tvoj",
    "tvoja",
    "tvoje",
    "tebou",
    "tebe"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
