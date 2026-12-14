# bg_BG theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (Вие).
Price presentation: all_inclusive for default destination BG.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal language and address the customer with 'Вие' (You - formal).
- Maintain a professional and respectful tone throughout all communications.
- Avoid slang, colloquialisms, and overly casual phrasing.
- Use complete sentences and proper grammar.
- Translate product descriptions accurately and technically, prioritizing clarity.
- Adapt measurements and units to Bulgarian standards where appropriate.
- Ensure consistent terminology across the entire platform.
- Pay close attention to gender agreement in Bulgarian grammar.
- Localize dates, times, and currency formats to Bulgarian conventions.
- Avoid direct translation of idioms; use equivalent Bulgarian expressions.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Преминете към продукта |
| Find a product | Намерете продукт |
| Delivery | Доставка |
| Returns | Връщания |
| Getting a price | Получаване на цена |
| Ordering as a business | Поръчка като бизнес |
| My quote list | Списък с моите оферти |
| Type what you are looking for: a product name, brand, part number or EAN. | Въведете какво търсите: име на продукт, марка, номер на част или EAN. |
| Matching products loaded on this page: | Съвпадащи продукти, заредени на тази страница: |
| Your quote list holds | Вашият списък с оферти съдържа |
| Your quote list is empty. Use Add to quote list on any product. | Вашият списък с оферти е празен. Използвайте Добавяне към списък с оферти на всеки продукт. |
| Open your quote list | Отворете списъка си с оферти |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Въведете валиден ДДС номер за %s: от 8 до 15 букви и цифри. |
| Purchase order number | Номер на поръчката |
| Printed on our invoice so your accounts team can match it. | Отпечатан на нашата фактура, за да може вашият счетоводен екип да го съпостави. |
| VAT number | ДДС номер |
| Enter a VAT number valid for %1$s, for example %2$s. | Въведете валиден ДДС номер за %1$s, например %2$s. |
| Single units welcome; any quantity quoted. | Единични бройки са добре дошли; всяко количество е посочено. |
| This page carries no price: trade terms are quoted per customer. | Тази страница не съдържа цена: търговските условия се определят за всеки клиент. |
| Trade terms are quoted per customer. | Търговските условия се определят за всеки клиент. |
| Returns policy and Terms 12 | Правила за връщане и Условия 12 |
| Store and prices | Магазин и цени |
| Show prices | Покажи цените |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Поръчка, анулирана след изпращане, носи такса за възстановяване; сумата е посочена в условията. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | След като сте препродали артикул, не можете да го върнете, освен ако не бъде установен дефект в рамките на 7 дни от доставката. |
| Returns policy | Правила за връщане |
| Account | Акаунт |
| excl. VAT | без ДДС |
| Product %d | Продукт %d |
| Quote request (%d items) | Заявка за оферта (%d артикула) |
| Please quote trade pricing, availability and lead time. | Моля, посочете търговски цени, наличност и срок за доставка. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Фирма: Име на контакт: Пощенски код за доставка: ДДС номер: Необходимо до: |
| Continue with your quote list | Продължете със списъка си с оферти |
| Open your quote list (%d) | Отворете списъка си с оферти (%d) |
| Added to your quote list | Добавено към списъка ви с оферти |
| Added %d to your quote list. | Добавени %d към списъка ви с оферти. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Списъкът ви с оферти вече съдържа %d от този артикул; максимумът на ред е 999. |
| Start a quote list | Започнете списък с оферти |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Данък върху продажбите се изчислява при плащане. Добавете към кошницата си или създайте списък с оферти и ще ви отговорим с търговски условия. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Показани са общите цени. Добавете към кошницата си или създайте списък с оферти и ще ви отговорим с търговски условия. |

```check-config
{
  "locale": "bg_BG",
  "register": {
    "tone": "formal",
    "pronoun": "Вие"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "ти",
    "те",
    "аз",
    "ние"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
