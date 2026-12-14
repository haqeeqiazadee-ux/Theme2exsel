# ga theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (sibh).
Price presentation: all_inclusive for default destination IE.
Typography: CLDR decimal '.' and grouping ',' with currency position before.

## Style rules
- Use formal register ('sibh' pronoun).
- Prioritize precise technical terminology.
- Avoid colloquialisms and slang.
- Maintain consistent terminology throughout.
- Adhere to Irish grammar and spelling rules (Caighdeán Oifigiúil).
- Use full forms of words where appropriate (e.g., 'ní' instead of 'n'í').
- Translate units of measurement accurately (metric preferred).
- Ensure cultural appropriateness for a business context.
- Avoid anglicisms; favour native Irish phrasing.
- Use passive voice where natural and appropriate for formal tone.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Léim go dtí an táirge |
| Find a product | Faigh táirge |
| Delivery | Seachadadh |
| Returns | Aistrithe |
| Getting a price | Fáil praghas |
| Ordering as a business | Ordú mar ghnó |
| My quote list | Liosta luachan sibh |
| Type what you are looking for: a product name, brand, part number or EAN. | Clóscríbh an méid atá sibh ag lorg: ainm táirge, branda, uimhir páirte nó EAN. |
| Matching products loaded on this page: | Táirgí comhfhreagrach lódáilte ar an leathanach seo: |
| Your quote list holds | Tá %d luachan i liosta luachan sibh |
| Your quote list is empty. Use Add to quote list on any product. | Tá liosta luachan sibh folamh. Bain úsáid as Cuir le liosta luachan ar aon táirge. |
| Open your quote list | Oscail liosta luachan sibh |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Iontráil uimhir VAT bailí do %s: 8 go 15 litir agus digit. |
| Purchase order number | Uimhir ordú cheannaigh |
| Printed on our invoice so your accounts team can match it. | Clóprinted ar ár n-invoice chun gur féidir le foireann cuntaíocht sibh a chomhtháthú. |
| VAT number | Uimhir VAT |
| Enter a VAT number valid for %1$s, for example %2$s. | Iontráil uimhir VAT bailí do %1$s, mar shampla %2$s. |
| Single units welcome; any quantity quoted. | Fáilte roimh aonad singil; tá aon chainníocht luachaithe. |
| This page carries no price: trade terms are quoted per customer. | Níl aon praghas ar an leathanach seo: tá téarmaí trádála luachaithe in aghaidh an chustaiméara. |
| Trade terms are quoted per customer. | Tá téarmaí trádála luachaithe in aghaidh an chustaiméara. |
| Returns policy and Terms 12 | Beartas fillte agus Téarmaí 12 |
| Store and prices | Stór agus praghsanna |
| Show prices | Taispeáin praghsanna |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Tá táille athstocaithe ag orduithe ar canceladh tar éis an seoladh; tá an méid leagtha amach sna téarmaí. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Nuair a dhíolann sibh míre arís ní féidir leis an méid a chur ar ais, mura bhfuil sé faoi bhráid lochtach laistigh de 7 lá de sheachadadh. |
| Returns policy | Beartas fillte |
| Account | Cuntas |
| excl. VAT | gan VAT |
| Product %d | Táirge %d |
| Quote request (%d items) | Iarratas luachan (%d míre) |
| Please quote trade pricing, availability and lead time. | Tabhair luach saolach, ar fáil agus am luaidh, le do thoil. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Cuideachta: Ainm teagmhála: Cóid poist sheachadta: Uimhir VAT: De dhíth faoi: |
| Continue with your quote list | Lean ar aghaidh le do liosta luachana |
| Open your quote list (%d) | Oscail do liosta luachana (%d) |
| Added to your quote list | Curtha le do liosta luachana |
| Added %d to your quote list. | Curtha %d le do liosta luachana. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Tá %d den mhír seo cheana féin i do liosta luachana; is é 999 an uasmhéid in aghaidh an líne. |
| Start a quote list | Tosaigh liosta luachana |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Tá an díolascán á ríomh ag an seic-amach. Cuir leis an carr, nó tóg liosta luachana agus déanfaimid freagairt le téarmaí trádála. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Praghsanna iomlána taispeánta. Cuir leis an carr, nó tóg liosta luachana agus déanfaimid freagairt le téarmaí trádála. |

```check-config
{
  "locale": "ga",
  "register": {
    "tone": "formal",
    "pronoun": "sibh"
  },
  "plural_forms": "nplurals=5; plural=(n == 1 ? 0 : n == 2 ? 1 : n < 7 ? 2 : n < 11 ? 3 : 4);",
  "nplurals": 5,
  "forbidden_register_terms": [
    "tú",
    "do",
    "you"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
