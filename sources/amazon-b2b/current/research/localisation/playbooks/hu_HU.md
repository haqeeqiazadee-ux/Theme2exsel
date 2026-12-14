# hu_HU theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (Ön).
Price presentation: all_inclusive for default destination HU.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal address 'Ön' consistently throughout all interactions.
- Employ complete sentences and avoid colloquialisms.
- Maintain a professional and respectful tone.
- Prioritize clarity and precision in all communication.
- Adhere to Hungarian grammatical rules, including correct case endings.
- Use proper punctuation and capitalization.
- Avoid slang, idioms, and overly casual language.
- Translate product descriptions and technical specifications accurately and comprehensively.
- Numbers should use the Hungarian number format (e.g., 1.000,00 instead of 1,000.00).
- Dates should be formatted as YYYY.MM.DD.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Termékre ugrás |
| Find a product | Termék keresése |
| Delivery | Szállítás |
| Returns | Visszaküldések |
| Getting a price | Árajánlat kérése |
| Ordering as a business | Rendelés vállalkozásként |
| My quote list | Ajánlatlistám |
| Type what you are looking for: a product name, brand, part number or EAN. | Írja be, amit keres: terméknév, márka, cikkszám vagy EAN. |
| Matching products loaded on this page: | A megfelelő termékek betöltve ezen az oldalon: |
| Your quote list holds | Az Ön ajánlatlistája tartalmazza |
| Your quote list is empty. Use Add to quote list on any product. | Az Ön ajánlatlistája üres. Használja az "Hozzáadás az ajánlatlistához" gombot bármely terméknél. |
| Open your quote list | Nyissa meg az ajánlatlistáját |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Adjon meg egy %s érvényes adószámot: 8-15 betű és szám. |
| Purchase order number | Beszerzési rendelési szám |
| Printed on our invoice so your accounts team can match it. | Nyomtatva a számlánkra, hogy Önök számlázó csapata összevethesse. |
| VAT number | Adószám |
| Enter a VAT number valid for %1$s, for example %2$s. | Adjon meg egy %1$s érvényes adószámot, például %2$s. |
| Single units welcome; any quantity quoted. | Egyes darabok is rendelhetők; bármilyen mennyiségre adunk árajánlatot. |
| This page carries no price: trade terms are quoted per customer. | Ezen az oldalon nincsen ár: az üzleti feltételek egyedi árajánlat alapján kerülnek meghatározásra. |
| Trade terms are quoted per customer. | Az üzleti feltételek egyedi árajánlat alapján kerülnek meghatározásra. |
| Returns policy and Terms 12 | Visszatérési szabályzat és Feltételek 12 |
| Store and prices | Áruház és árak |
| Show prices | Árak megjelenítése |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | A feladás után lemondott rendelés után utánpótlási díj kerül felszámításra; az összeg a feltételekben található. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Miután egy terméket továbbértékesített, azt nem tudja visszaküldeni, kivéve, ha a szállítás dátumától számított 7 napon belül hibásnak találják. |
| Returns policy | Visszatérési szabályzat |
| Account | Fiók |
| excl. VAT | ÁFA nélkül |
| Product %d | Termék %d |
| Quote request (%d items) | Árajánlatkérés (%d elem) |
| Please quote trade pricing, availability and lead time. | Kérjük, adja meg a kereskedelmi árat, a rendelkezésre állást és a szállítási időt. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Cég: Kapcsolattartó neve: Szállítási irányítószám: ÁFA-szám: Szükséges: |
| Continue with your quote list | Folytassa az árajánlati listájával |
| Open your quote list (%d) | Nyissa meg az árajánlati listáját (%d) |
| Added to your quote list | Hozzáadva az árajánlati listájához |
| Added %d to your quote list. | %d hozzáadva az árajánlati listájához. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Az árajánlati listája már tartalmaz %d darabot ebből a termékből; a soronkénti maximum 999. |
| Start a quote list | Indítson el egy árajánlati listát |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Az értékesítési adó a pénztárban kerül kiszámításra. Adja hozzá a kosarához, vagy hozzon létre egy árajánlati listát, és mi kereskedelmi feltételekkel válaszolunk Önnek. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | A teljes árak megjelennek. Adja hozzá a kosarához, vagy hozzon létre egy árajánlati listát, és mi kereskedelmi feltételekkel válaszolunk Önnek. |

```check-config
{
  "locale": "hu_HU",
  "register": {
    "tone": "formal",
    "pronoun": "Ön"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "te",
    "ti",
    "magad",
    "magatok"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
