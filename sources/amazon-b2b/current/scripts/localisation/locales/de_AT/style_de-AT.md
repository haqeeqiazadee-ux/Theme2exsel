# de_AT theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (Sie).
Price presentation: all_inclusive for default destination AT.
Typography: CLDR decimal ',' and grouping '.' with currency position before_space.

## Style rules
- Use formal address 'Sie' consistently.
- Employ complete sentences and avoid colloquialisms.
- Adhere to German grammar and punctuation rules (e.g., capitalization of nouns).
- Use precise and technical terminology relevant to B2B contexts.
- Avoid contractions and abbreviations unless standard in the industry.
- Maintain a neutral and objective tone.
- Use the Euro (€) symbol and format numbers according to Austrian conventions (e.g., decimal comma).
- Ensure all units of measurement are appropriate for the Austrian market.
- Prioritize clarity and conciseness in product descriptions and instructions.
- Avoid overly promotional language or superlatives.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Zum Produkt überspringen |
| Find a product | Ein Produkt finden |
| Delivery | Lieferung |
| Returns | Rücksendungen |
| Getting a price | Preis anfordern |
| Ordering as a business | Als Unternehmen bestellen |
| My quote list | Meine Angebotsliste |
| Type what you are looking for: a product name, brand, part number or EAN. | Geben Sie ein, wonach Sie suchen: einen Produktnamen, eine Marke, eine Teilenummer oder eine EAN. |
| Matching products loaded on this page: | Passende Produkte auf dieser Seite geladen: |
| Your quote list holds | Ihre Angebotsliste enthält |
| Your quote list is empty. Use Add to quote list on any product. | Ihre Angebotsliste ist leer. Verwenden Sie "Zum Angebotsliste hinzufügen" bei jedem Produkt. |
| Open your quote list | Ihre Angebotsliste öffnen |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Geben Sie eine gültige Umsatzsteuer-Identifikationsnummer für %s ein: 8 bis 15 Buchstaben und Ziffern. |
| Purchase order number | Bestellnummer |
| Printed on our invoice so your accounts team can match it. | Auf unserer Rechnung gedruckt, damit Ihr Buchhaltungsteam sie zuordnen kann. |
| VAT number | Umsatzsteuer-Identifikationsnummer |
| Enter a VAT number valid for %1$s, for example %2$s. | Geben Sie eine gültige Umsatzsteuer-Identifikationsnummer für %1$s ein, zum Beispiel %2$s. |
| Single units welcome; any quantity quoted. | Einzelstücke sind willkommen; jede Menge wird angegeben. |
| This page carries no price: trade terms are quoted per customer. | Diese Seite enthält keine Preise: Handelsbedingungen werden pro Kunde angegeben. |
| Trade terms are quoted per customer. | Handelsbedingungen werden pro Kunde angegeben. |
| Returns policy and Terms 12 | Rückgabe- und Geschäftsbedingungen 12 |
| Store and prices | Shop und Preise |
| Show prices | Preise anzeigen |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Eine Bestellung, die nach Versand storniert wird, ist mit einer Wiederbeschaffungsgebühr verbunden; der Betrag ist in den Bedingungen festgelegt. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Sobald Sie einen Artikel weiterverkauft haben, können Sie ihn nicht zurückgeben, es sei denn, er wird innerhalb von 7 Tagen nach Lieferung als defekt befunden. |
| Returns policy | Rückgabebedingungen |
| Account | Konto |
| excl. VAT | zzgl. MwSt. |
| Product %d | Produkt %d |
| Quote request (%d items) | Anfrage für ein Angebot (%d Artikel) |
| Please quote trade pricing, availability and lead time. | Bitte teilen Sie uns den Handelspreis, die Verfügbarkeit und die Lieferzeit mit. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Firma: Ansprechpartner: Liefer-Postleitzahl: Umsatzsteuer-Identifikationsnummer: Benötigt bis: |
| Continue with your quote list | Fahren Sie mit Ihrer Angebotsliste fort |
| Open your quote list (%d) | Öffnen Sie Ihre Angebotsliste (%d) |
| Added to your quote list | Zur Angebotsliste hinzugefügt |
| Added %d to your quote list. | %d zu Ihrer Angebotsliste hinzugefügt. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Ihre Angebotsliste enthält bereits %d dieses Artikels; das Maximum pro Zeile beträgt 999. |
| Start a quote list | Starten Sie eine Angebotsliste |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Die Umsatzsteuer wird beim Bezahlen berechnet. Fügen Sie den Artikel Ihrem Warenkorb hinzu oder erstellen Sie eine Angebotsliste, und wir antworten mit den Handelspreisen. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Gesamtpreise werden angezeigt. Fügen Sie den Artikel Ihrem Warenkorb hinzu oder erstellen Sie eine Angebotsliste, und wir antworten mit den Handelspreisen. |

```check-config
{
  "locale": "de_AT",
  "register": {
    "tone": "formal",
    "pronoun": "Sie"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "du",
    "dir",
    "dein"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
