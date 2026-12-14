# lv theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (Jūs).
Price presentation: all_inclusive for default destination LV.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal address 'Jūs' consistently throughout all communication.
- Employ grammatically correct Latvian, adhering to standard orthography.
- Maintain a professional and respectful tone suitable for B2B interactions.
- Avoid colloquialisms, slang, and overly casual language.
- Prioritize clarity and precision in all descriptions and explanations.
- Use full company names and titles where appropriate.
- Translate measurements and units of measure according to Latvian standards.
- Ensure consistent terminology across all product categories and content.
- Adapt date and number formats to Latvian conventions (e.g., DD.MM.YYYY).
- Avoid direct translation; prioritize natural-sounding Latvian phrasing.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Pārlēkt uz produktu |
| Find a product | Atrodiet produktu |
| Delivery | Piegāde |
| Returns | Atgriešana |
| Getting a price | Saņemiet cenu |
| Ordering as a business | Pasūtiet kā uzņēmums |
| My quote list | Jūsu piedāvājumu saraksts |
| Type what you are looking for: a product name, brand, part number or EAN. | Ierakstiet to, ko meklējat: produkta nosaukumu, zīmolu, daļas numuru vai EAN. |
| Matching products loaded on this page: | Atbilstošie produkti ielādēti šajā lapā: |
| Your quote list holds | Jūsu piedāvājumu saraksts satur |
| Your quote list is empty. Use Add to quote list on any product. | Jūsu piedāvājumu saraksts ir tukšs. Izmantojiet Pievienot piedāvājumu sarakstam jebkuram produktam. |
| Open your quote list | Atveriet Jūsu piedāvājumu sarakstu |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Ievadiet derīgu PVN numuru valstij %s: 8 līdz 15 burti un cipari. |
| Purchase order number | Iepirkuma pasūtījuma numurs |
| Printed on our invoice so your accounts team can match it. | Iespiests uz mūsu rēķina, lai Jūsu grāmatvedības komanda varētu to saskaņot. |
| VAT number | PVN numurs |
| Enter a VAT number valid for %1$s, for example %2$s. | Ievadiet derīgu PVN numuru valstij %1$s, piemēram, %2$s. |
| Single units welcome; any quantity quoted. | Vienības pieņemam; cena norādīta par jebkuru daudzumu. |
| This page carries no price: trade terms are quoted per customer. | Šajā lapā nav cenas: tirdzniecības noteikumi tiek kotēti katram klientam. |
| Trade terms are quoted per customer. | Tirdzniecības noteikumi tiek kotēti katram klientam. |
| Returns policy and Terms 12 | Atgriešanas politika un Noteikumi 12 |
| Store and prices | Veikals un cenas |
| Show prices | Rādīt cenas |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Atcelts pasūtījums pēc nosūtīšanas prasa papildināšanas maksu; summa ir norādīta noteikumos. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Kad Jūs esat pārdēvējuši preci, Jūs nevarat to atgriezt, ja vien tā nav konstatēta bojāta 7 dienu laikā pēc piegādes. |
| Returns policy | Atgriešanas politika |
| Account | Konts |
| excl. VAT | bez PVN |
| Product %d | Prece %d |
| Quote request (%d items) | Piedāvājuma pieprasījums (%d vienības) |
| Please quote trade pricing, availability and lead time. | Lūdzu, norādiet tirdzniecības cenas, pieejamību un piegādes laiku. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Uzņēmums: Kontakta vārds: Piegādes pasta indekss: PVN numurs: Vajadzīgs līdz: |
| Continue with your quote list | Turpināt ar Jūsu piedāvājumu sarakstu |
| Open your quote list (%d) | Atvērt Jūsu piedāvājumu sarakstu (%d) |
| Added to your quote list | Pievienots Jūsu piedāvājumu sarakstam |
| Added %d to your quote list. | Pievienots %d Jūsu piedāvājumu sarakstam. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Jūsu piedāvājumu sarakstā jau ir %d šī produkta vienības; maksimālais daudzums vienā rindā ir 999. |
| Start a quote list | Sākt piedāvājumu sarakstu |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Pievienotās vērtības nodoklis tiek aprēķināts norēķinu laikā. Pievienojiet grozam, vai izveidojiet piedāvājumu sarakstu, un mēs atbildēsim ar tirdzniecības noteikumiem. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Rādītas kopējās cenas. Pievienojiet grozam, vai izveidojiet piedāvājumu sarakstu, un mēs atbildēsim ar tirdzniecības noteikumiem. |

```check-config
{
  "locale": "lv",
  "register": {
    "tone": "formal",
    "pronoun": "Jūs"
  },
  "plural_forms": "nplurals=3; plural=(n % 10 == 1 && n % 100 != 11 ? 0 : n != 0 ? 1 : 2);",
  "nplurals": 3,
  "forbidden_register_terms": [
    "tu",
    "tev",
    "tevi"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
