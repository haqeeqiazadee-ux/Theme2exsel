# sl_SI theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (vi).
Price presentation: all_inclusive for default destination SI.
Typography: CLDR decimal ',' and grouping '.' with currency position after_space.

## Style rules
- Use formal address 'vi' for all interactions.
- Employ precise and technical terminology appropriate for B2B contexts.
- Maintain a professional and respectful tone throughout.
- Avoid colloquialisms, slang, and overly casual language.
- Prioritize clarity and conciseness in all communication.
- Adhere to Slovenian grammatical norms and sentence structure.
- Use correct capitalization and punctuation as per Slovenian standards.
- Translate product descriptions and specifications accurately and completely.
- Ensure consistency in terminology across all content.
- Adapt numerical formats (decimal separators, thousands separators) to Slovenian conventions.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Preskoči na izdelek |
| Find a product | Poišči izdelek |
| Delivery | Dostava |
| Returns | Vračila |
| Getting a price | Pridobivanje cene |
| Ordering as a business | Naročanje kot podjetje |
| My quote list | Moj seznam ponudb |
| Type what you are looking for: a product name, brand, part number or EAN. | Vnesite, kaj iščete: ime izdelka, blagovna znamka, številka dela ali EAN. |
| Matching products loaded on this page: | Na tej strani so naloženi ujemajoči se izdelki: |
| Your quote list holds | Vaš seznam ponudb vsebuje |
| Your quote list is empty. Use Add to quote list on any product. | Vaš seznam ponudb je prazen. Uporabite Dodaj na seznam ponudb na katerem koli izdelku. |
| Open your quote list | Odprite svoj seznam ponudb |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Vnesite davčno številko, veljavno za %s: 8 do 15 črk in številk. |
| Purchase order number | Številka naročilnice |
| Printed on our invoice so your accounts team can match it. | Natisnjeno na našem računu, da ga lahko vaša računovodska ekipa ujema. |
| VAT number | Davčna številka |
| Enter a VAT number valid for %1$s, for example %2$s. | Vnesite davčno številko, veljavno za %1$s, na primer %2$s. |
| Single units welcome; any quantity quoted. | Dobrodošli tudi posamezni izdelki; navedena je količina. |
| This page carries no price: trade terms are quoted per customer. | Na tej strani ni cene: trgovinski pogoji so navedeni za vsakega posameznega kupca. |
| Trade terms are quoted per customer. | Trgovinski pogoji so navedeni za vsakega posameznega kupca. |
| Returns policy and Terms 12 | Pravila vračila in pogoji 12 |
| Store and prices | Trgovina in cene |
| Show prices | Pokaži cene |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Naročilo, preklicano po odpremi, ima strošek ponovnega polnjenja; znesek je naveden v pogojih. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Ko ste artikel ponovno prodali, ga ne morete vrniti, razen če je ugotovljena napaka v 7 dneh od dostave. |
| Returns policy | Pravila vračila |
| Account | Račun |
| excl. VAT | brez DDV |
| Product %d | Izdelek %d |
| Quote request (%d items) | Zahteva za ponudbo (%d artiklov) |
| Please quote trade pricing, availability and lead time. | Prosimo, navedite cene za trgovino, razpoložljivost in dobavni rok. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Podjetje: Kontaktna oseba: Poštna številka dostave: Davčna številka: Potrebno do: |
| Continue with your quote list | Nadaljujte s seznamom ponudb |
| Open your quote list (%d) | Odprite svoj seznam ponudb (%d) |
| Added to your quote list | Dodano na seznam ponudb |
| Added %d to your quote list. | Dodano %d na seznam ponudb. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Vaš seznam ponudb že vsebuje %d tega artikla; največ na vrstici je 999. |
| Start a quote list | Začnite seznam ponudb |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Davek na prodajo se izračuna ob zaključku nakupa. Dodajte v košarico ali sestavite seznam ponudb in odgovorili vam bomo s trgovinskimi pogoji. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Prikazane so skupne cene. Dodajte v košarico ali sestavite seznam ponudb in odgovorili vam bomo s trgovinskimi pogoji. |

```check-config
{
  "locale": "sl_SI",
  "register": {
    "tone": "formal",
    "pronoun": "vi"
  },
  "plural_forms": "nplurals=4; plural=(n % 100 == 1 ? 1 : n % 100 == 2 ? 2 : n % 100 == 3 || n % 100 == 4 ? 3 : 0);",
  "nplurals": 4,
  "forbidden_register_terms": [
    "ti",
    "te",
    "tvoj",
    "tvoja",
    "tvoji",
    "tvojih"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
