# mt_MT theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (int).
Price presentation: all_inclusive for default destination MT.
Typography: CLDR decimal '.' and grouping ',' with currency position before.

## Style rules
- Use formal Maltese throughout, avoiding colloquialisms.
- Employ the pronoun 'inti' (you - formal singular) and its related forms consistently.
- Maintain grammatical correctness according to standard Maltese.
- Prioritize clarity and precision in technical terminology.
- Avoid direct translation of English idioms; adapt to Maltese expressions.
- Use full forms of words where appropriate for a formal tone.
- Ensure consistent use of terminology across the entire site.
- Adhere to Maltese punctuation rules, including the use of commas and semicolons.
- Capitalize proper nouns and the first word of sentences.
- Numbers should follow Maltese formatting conventions (e.g., decimal separator is a comma).

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Aqbeż għall-prodott |
| Find a product | Sib prodott |
| Delivery | Kunsinna |
| Returns | Ritorni |
| Getting a price | Kif tikseb prezz |
| Ordering as a business | Ordna bħala negozju |
| My quote list | Il-lista tal-kwotazzjonijiet tiegħi |
| Type what you are looking for: a product name, brand, part number or EAN. | Ittajpja dak li qed tfittex: isem tal-prodott, marka, numru tal-parti jew EAN. |
| Matching products loaded on this page: | Prodotti korrispondenti mgħabbija f'din il-paġna: |
| Your quote list holds | Il-lista tal-kwotazzjonijiet tiegħek fiha |
| Your quote list is empty. Use Add to quote list on any product. | Il-lista tal-kwotazzjonijiet tiegħek vojt. Uża Żid mal-lista tal-kwotazzjonijiet fuq kwalunkwe prodott. |
| Open your quote list | Iftaħ il-lista tal-kwotazzjonijiet tiegħek |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Daħħal numru VAT validu għal %s: 8 sa 15-il ittra u ċifra. |
| Purchase order number | Numru tal-ordni tax-xiri |
| Printed on our invoice so your accounts team can match it. | Istampat fuq l-invoice tagħna sabiex it-tim tal-kontijiet tiegħek ikun jista' jgħabbih. |
| VAT number | Numru VAT |
| Enter a VAT number valid for %1$s, for example %2$s. | Daħħal numru VAT validu għal %1$s, pereżempju %2$s. |
| Single units welcome; any quantity quoted. | Unitajiet singoli milqugħa; kwalunkwe kwantità kkwotata. |
| This page carries no price: trade terms are quoted per customer. | Din il-paġna ma ġġorr l-ebda prezz: it-termini tal-kummerċ ikkwotati għal kull klijent. |
| Trade terms are quoted per customer. | It-termini tal-kummerċ ikkwotati għal kull klijent. |
| Returns policy and Terms 12 | Politika tar-Ritorn u Termini 12 |
| Store and prices | Maħżen u Prezzijiet |
| Show prices | Uri Prezzijiet |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Ordni kkanċellata wara l-bgħid tiġbor ħlas ta' restocking; l-ammont huwa kif stipulat fit-termini. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Ladarba rrisellajt oġġett ma tistax tirritornah, ħlief jekk jinstab difettuż fi żmien 7 ijiem mill-konsenja. |
| Returns policy | Politika tar-Ritorn |
| Account | Kont |
| excl. VAT | eskl. VAT |
| Product %d | Prodott %d |
| Quote request (%d items) | Talba għal Kwotazzjoni (%d oġġetti) |
| Please quote trade pricing, availability and lead time. | Jekk jogħġbok ikkwota l-prezzijiet kummerċjali, l-disponibilità u l-ħin ta' tmexxija. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Kumpanija: Isem ta' kuntatt: Kodiċi postali tal-konsenja: Numru VAT: Meħtieġ minn: |
| Continue with your quote list | Kompli bil-lista tal-kwotazzjonijiet tiegħek |
| Open your quote list (%d) | Iftaħ il-lista tal-kwotazzjonijiet tiegħek (%d) |
| Added to your quote list | Żieded mal-lista tal-kwotazzjonijiet tiegħek |
| Added %d to your quote list. | Żied %d mal-lista tal-kwotazzjonijiet tiegħek. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Il-lista tal-kwotazzjonijiet tiegħek diġà għandha %d minn dan l-oġġett; il-massimu għal kull linja huwa 999. |
| Start a quote list | Ibda lista ta' kwotazzjonijiet |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Taxxa fuq il-bejgħ kalkolata fil-checkout. Żid mal-basket tiegħek, jew ibni lista ta' kwotazzjonijiet u nirrispondu bit-termini kummerċjali. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Prezzijiet totali murija. Żid mal-basket tiegħek, jew ibni lista ta' kwotazzjonijiet u nirrispondu bit-termini kummerċjali. |

```check-config
{
  "locale": "mt_MT",
  "register": {
    "tone": "formal",
    "pronoun": "int"
  },
  "plural_forms": "nplurals=4; plural=(n == 1 ? 0 : n == 0 || (n % 100 > 1 && n % 100 < 11) ? 1 : n % 100 > 10 && n % 100 < 20 ? 2 : 3);",
  "nplurals": 4,
  "forbidden_register_terms": [
    "inti",
    "tú",
    "għandek",
    "tiegħek"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
