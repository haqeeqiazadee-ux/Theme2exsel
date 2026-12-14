# ro_RO theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (dumneavoastră).
Price presentation: all_inclusive for default destination RO.
Typography: CLDR decimal ',' and grouping '.' with currency position after_space.

## Style rules
- Use formal language and address the customer with 'dumneavoastră' (you - formal).
- Avoid colloquialisms, slang, and contractions.
- Maintain a professional and respectful tone throughout all communications.
- Use complete sentences and avoid overly casual phrasing.
- Prioritize clarity and precision in all translations.
- Adapt numerical formats to Romanian conventions (e.g., decimal separator is a comma).
- Ensure correct grammatical gender and verb conjugation.
- Translate product descriptions with technical accuracy and attention to detail.
- Use Romanian currency (RON) and include VAT where applicable.
- Respect Romanian cultural norms regarding business communication.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Treci la produs |
| Find a product | Găsește un produs |
| Delivery | Livrare |
| Returns | Returnări |
| Getting a price | Obținerea unui preț |
| Ordering as a business | Comandă ca și firmă |
| My quote list | Lista dumneavoastră de oferte |
| Type what you are looking for: a product name, brand, part number or EAN. | Introduceți ce căutați: un nume de produs, marcă, număr de piesă sau EAN. |
| Matching products loaded on this page: | Produse corespunzătoare încărcate pe această pagină: |
| Your quote list holds | Lista dumneavoastră de oferte conține |
| Your quote list is empty. Use Add to quote list on any product. | Lista dumneavoastră de oferte este goală. Utilizați Adaugă în lista de oferte pe orice produs. |
| Open your quote list | Deschideți lista dumneavoastră de oferte |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Introduceți un număr de TVA valid pentru %s: 8 până la 15 litere și cifre. |
| Purchase order number | Număr comandă |
| Printed on our invoice so your accounts team can match it. | Imprimat pe factura noastră pentru a fi identificat de echipa dumneavoastră de contabilitate. |
| VAT number | Număr de TVA |
| Enter a VAT number valid for %1$s, for example %2$s. | Introduceți un număr de TVA valid pentru %1$s, de exemplu %2$s. |
| Single units welcome; any quantity quoted. | Unități individuale binevenite; orice cantitate este cotată. |
| This page carries no price: trade terms are quoted per customer. | Această pagină nu afișează prețuri: condițiile comerciale sunt cotate pentru fiecare client. |
| Trade terms are quoted per customer. | Condițiile comerciale sunt cotate pentru fiecare client. |
| Returns policy and Terms 12 | Politica de returnare și Termeni și condiții 12 |
| Store and prices | Magazin și prețuri |
| Show prices | Afișați prețurile |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | O comandă anulată după expediție implică o taxă de reaprovizionare; suma este specificată în termeni și condiții. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Odată ce ați revândut un articol, nu îl puteți returna, cu excepția cazului în care este găsit defect în termen de 7 zile de la livrare. |
| Returns policy | Politica de returnare |
| Account | Cont |
| excl. VAT | fără TVA |
| Product %d | Produs %d |
| Quote request (%d items) | Cerere de ofertă (%d articole) |
| Please quote trade pricing, availability and lead time. | Vă rugăm să oferiți prețuri comerciale, disponibilitate și termen de livrare. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Companie: Nume contact: Cod poștal livrare: Număr TVA: Necesar până la: |
| Continue with your quote list | Continuați cu lista dumneavoastră de oferte |
| Open your quote list (%d) | Deschideți lista dumneavoastră de oferte (%d) |
| Added to your quote list | Adăugat la lista dumneavoastră de oferte |
| Added %d to your quote list. | Ați adăugat %d la lista dumneavoastră de oferte. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Lista dumneavoastră de oferte conține deja %d din acest articol; cantitatea maximă pe linie este 999. |
| Start a quote list | Începeți o listă de oferte |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Taxa de vânzări este calculată la finalizarea comenzii. Adăugați în coș sau creați o listă de oferte și vă vom răspunde cu termeni comerciali. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Prețurile totale sunt afișate. Adăugați în coș sau creați o listă de oferte și vă vom răspunde cu termeni comerciali. |

```check-config
{
  "locale": "ro_RO",
  "register": {
    "tone": "formal",
    "pronoun": "dumneavoastră"
  },
  "plural_forms": "nplurals=3; plural=(n == 1 ? 0 : n == 0 || (n % 100 > 0 && n % 100 < 20) ? 1 : 2);",
  "nplurals": 3,
  "forbidden_register_terms": [
    "tu",
    "vă",
    "dumneata"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
