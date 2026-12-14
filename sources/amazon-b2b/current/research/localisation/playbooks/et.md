# et theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (teie).
Price presentation: all_inclusive for default destination EE.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal language and address customers with 'teie' (you - plural/formal).
- Avoid colloquialisms and slang.
- Maintain a professional and respectful tone.
- Use complete sentences and avoid contractions.
- Ensure accurate technical terminology specific to B2B products.
- Adhere to Estonian grammar and punctuation rules.
- Translate units of measurement and currency correctly (EUR).
- Prioritize clarity and precision in product descriptions.
- Use standard Estonian number formatting (decimal comma).
- Avoid overly promotional language; focus on factual information.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Hüppa tootesse |
| Find a product | Otsi toodet |
| Delivery | Kohaletoimetamine |
| Returns | Tagastused |
| Getting a price | Hinna saamine |
| Ordering as a business | Tellimine ettevõttena |
| My quote list | Minu pakkumiseloend |
| Type what you are looking for: a product name, brand, part number or EAN. | Kirjutage, mida otsite: toote nimi, kaubamärk, osa number või EAN. |
| Matching products loaded on this page: | Sobivad tooted on laaditud sellele lehele: |
| Your quote list holds | Teie pakkumiseloend sisaldab |
| Your quote list is empty. Use Add to quote list on any product. | Teie pakkumiseloend on tühi. Kasutage nuppu Lisa pakkumiseloendisse mis tahes toote juures. |
| Open your quote list | Ava oma pakkumiseloend |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Sisestage käibemaksunumber, mis on kehtiv %s jaoks: 8–15 tähte ja numbrit. |
| Purchase order number | Tellimuse number |
| Printed on our invoice so your accounts team can match it. | Trükitud meie arvele, et teie arvestuste meeskond saaks sellega sobitada. |
| VAT number | Käibemaksunumber |
| Enter a VAT number valid for %1$s, for example %2$s. | Sisestage käibemaksunumber, mis on kehtiv %1$s jaoks, näiteks %2$s. |
| Single units welcome; any quantity quoted. | Üksikud ühikud on teretulnud; hinnatakse mis tahes kogust. |
| This page carries no price: trade terms are quoted per customer. | Sellel lehel pole hinda: äritingimused on kliendi kaupa. |
| Trade terms are quoted per customer. | Äritingimused on kliendi kaupa. |
| Returns policy and Terms 12 | Tagastamispoliitika ja tingimused 12 |
| Store and prices | Kauplus ja hinnad |
| Show prices | Hinnad |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Pärast saatmist tühistatud tellimusel on täiendustasu; summa on sätestatud tingimustes. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Kui olete toote edasi müünud, ei saa te seda tagastada, välja arvatud juhul, kui see on leitud defektseks 7 päeva jooksul pärast kohaletoimetamist. |
| Returns policy | Tagastamispoliitika |
| Account | Konto |
| excl. VAT | KM-ta |
| Product %d | Toode %d |
| Quote request (%d items) | Pakkumistaotlus (%d toodet) |
| Please quote trade pricing, availability and lead time. | Palun esitage hulgihind, saadavus ja tarneaeg. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Ettevõte: Kontaktisik: Postiindeks: KMKR number: Vajalik hiljemalt: |
| Continue with your quote list | Jätkake pakkumisloendiga |
| Open your quote list (%d) | Avage oma pakkumisloend (%d) |
| Added to your quote list | Lisatud pakkumisloendisse |
| Added %d to your quote list. | Lisatud %d pakkumisloendisse. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Teie pakkumisloendis on juba %d sellest tootest; maksimaalne kogus rea kohta on 999. |
| Start a quote list | Alustage pakkumisloendit |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Käibemaks arvutatakse kassas. Lisage ostukorvi või koostage pakkumisloend ja me vastame teile hulgitingimustega. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Näidatud on koguhinnad. Lisage ostukorvi või koostage pakkumisloend ja me vastame teile hulgitingimustega. |

```check-config
{
  "locale": "et",
  "register": {
    "tone": "formal",
    "pronoun": "teie"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "sa",
    "sulle",
    "sinu",
    "sina"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
