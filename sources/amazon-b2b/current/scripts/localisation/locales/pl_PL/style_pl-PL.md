# pl_PL theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (Państwo).
Price presentation: all_inclusive for default destination PL.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal language and address customers as 'Państwo' (You - formal plural).
- Employ correct grammatical gender and declension for all nouns and adjectives.
- Prioritize complete sentences and avoid colloquialisms or slang.
- Maintain a professional and respectful tone throughout all communications.
- Use Polish currency format (PLN) with spaces as thousands separators and commas as decimal separators (e.g., 1 234,56 PLN).
- Dates should be formatted as DD.MM.YYYY.
- Avoid direct translations; adapt content to reflect Polish business culture.
- Ensure all technical terms are accurately translated and consistent with industry standards.
- Use the correct Polish spelling and punctuation, including diacritics (ą, ć, ę, ł, ń, ó, ś, ź, ż).
- When referring to quantities, use the grammatically correct plural forms.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Przejdź do produktu |
| Find a product | Znajdź produkt |
| Delivery | Dostawa |
| Returns | Zwroty |
| Getting a price | Uzyskanie ceny |
| Ordering as a business | Zamawianie jako firma |
| My quote list | Moja lista wycen |
| Type what you are looking for: a product name, brand, part number or EAN. | Wpisz, czego szukasz: nazwa produktu, marka, numer części lub EAN. |
| Matching products loaded on this page: | Dopasowane produkty załadowane na tej stronie: |
| Your quote list holds | Państwa lista wycen zawiera |
| Your quote list is empty. Use Add to quote list on any product. | Państwa lista wycen jest pusta. Użyj Dodaj do listy wycen na dowolnym produkcie. |
| Open your quote list | Otwórz Państwa listę wycen |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Wprowadź ważny numer NIP dla %s: od 8 do 15 liter i cyfr. |
| Purchase order number | Numer zamówienia |
| Printed on our invoice so your accounts team can match it. | Wydrukowany na naszej fakturze, aby Państwa dział księgowości mógł go dopasować. |
| VAT number | Numer NIP |
| Enter a VAT number valid for %1$s, for example %2$s. | Wprowadź ważny numer NIP dla %1$s, na przykład %2$s. |
| Single units welcome; any quantity quoted. | Witamy zamówienia na pojedyncze sztuki; wyceniamy dowolne ilości. |
| This page carries no price: trade terms are quoted per customer. | Na tej stronie nie ma cen: warunki handlowe są wyceniane dla każdego klienta. |
| Trade terms are quoted per customer. | Warunki handlowe są wyceniane dla każdego klienta. |
| Returns policy and Terms 12 | Polityka zwrotów i warunki 12 |
| Store and prices | Sklep i ceny |
| Show prices | Pokaż ceny |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Zamówienie anulowane po wysyłce wiąże się z opłatą za ponowne uzupełnienie zapasów; kwota jest określona w warunkach. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Po ponownej sprzedaży przedmiotu nie można go zwrócić, chyba że zostanie uznany za wadliwy w ciągu 7 dni od dostawy. |
| Returns policy | Polityka zwrotów |
| Account | Konto |
| excl. VAT | bez VAT |
| Product %d | Produkt %d |
| Quote request (%d items) | Zapytanie ofertowe (%d pozycji) |
| Please quote trade pricing, availability and lead time. | Prosimy o podanie cen handlowych, dostępności i czasu realizacji. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Firma: Imię i nazwisko: Kod pocztowy dostawy: Numer VAT: Potrzebne do: |
| Continue with your quote list | Kontynuuj z listą wycen |
| Open your quote list (%d) | Otwórz listę wycen (%d) |
| Added to your quote list | Dodano do listy wycen |
| Added %d to your quote list. | Dodano %d do listy wycen. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Państwa lista wycen zawiera już %d tej pozycji; maksymalna ilość na linię to 999. |
| Start a quote list | Rozpocznij tworzenie listy wycen |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Podatek od sprzedaży obliczany jest przy kasie. Dodaj do koszyka lub utwórz listę wycen, a my odpowiemy warunkami handlowymi. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Wyświetlane są ceny całkowite. Dodaj do koszyka lub utwórz listę wycen, a my odpowiemy warunkami handlowymi. |

```check-config
{
  "locale": "pl_PL",
  "register": {
    "tone": "formal",
    "pronoun": "Państwo"
  },
  "plural_forms": "nplurals=3; plural=(n == 1 ? 0 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? 1 : 2);",
  "nplurals": 3,
  "forbidden_register_terms": [
    "ty",
    "ciebie",
    "was",
    "wami",
    "tobie"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
