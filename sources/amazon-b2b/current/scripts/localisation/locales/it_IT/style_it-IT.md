# it_IT theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (Lei).
Price presentation: all_inclusive for default destination IT.
Typography: CLDR decimal ',' and grouping '.' with currency position after_space.

## Style rules
- Use formal language and address the customer with 'Lei'.
- Employ the polite form of verbs consistently.
- Avoid contractions and slang.
- Use complete sentences and avoid overly casual phrasing.
- Maintain a professional and respectful tone.
- Translate product descriptions with technical accuracy.
- Ensure correct use of prepositions and articles.
- Adapt measurements and units to the Italian standard (e.g., decimal separators).
- Pay attention to gender agreement in nouns and adjectives.
- Use correct capitalization and punctuation according to Italian grammar rules.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Vai al prodotto |
| Find a product | Trova un prodotto |
| Delivery | Consegna |
| Returns | Resi |
| Getting a price | Richiedere un prezzo |
| Ordering as a business | Ordinare come azienda |
| My quote list | La Sua lista di preventivi |
| Type what you are looking for: a product name, brand, part number or EAN. | Digiti quello che sta cercando: un nome prodotto, marca, codice articolo o EAN. |
| Matching products loaded on this page: | Prodotti corrispondenti caricati in questa pagina: |
| Your quote list holds | La Sua lista di preventivi contiene |
| Your quote list is empty. Use Add to quote list on any product. | La Sua lista di preventivi è vuota. Utilizzi Aggiungi alla lista di preventivi su qualsiasi prodotto. |
| Open your quote list | Apra la Sua lista di preventivi |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Inserisca un numero IVA valido per %s: da 8 a 15 lettere e numeri. |
| Purchase order number | Numero di ordine d'acquisto |
| Printed on our invoice so your accounts team can match it. | Stampato sulla nostra fattura in modo che il Suo team contabile possa abbinarlo. |
| VAT number | Numero IVA |
| Enter a VAT number valid for %1$s, for example %2$s. | Inserisca un numero IVA valido per %1$s, ad esempio %2$s. |
| Single units welcome; any quantity quoted. | Anche le singole unità sono benvenute; qualsiasi quantità è quotata. |
| This page carries no price: trade terms are quoted per customer. | Questa pagina non riporta prezzi: i termini commerciali sono quotati per cliente. |
| Trade terms are quoted per customer. | I termini commerciali sono quotati per cliente. |
| Returns policy and Terms 12 | Politica di reso e Termini 12 |
| Store and prices | Negozio e prezzi |
| Show prices | Mostra prezzi |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Un ordine annullato dopo la spedizione comporta una tariffa di ripristino; l'importo è indicato nei termini. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Una volta che Lei ha rivenduto un articolo, non può restituirlo, a meno che non venga riscontrato difettoso entro 7 giorni dalla consegna. |
| Returns policy | Politica di reso |
| Account | Account |
| excl. VAT | IVA esclusa |
| Product %d | Prodotto %d |
| Quote request (%d items) | Richiesta di preventivo (%d articoli) |
| Please quote trade pricing, availability and lead time. | La preghiamo di fornire i prezzi commerciali, la disponibilità e i tempi di consegna. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Azienda: Nome del contatto: CAP di consegna: Partita IVA: Entro: |
| Continue with your quote list | Continui con la Sua lista di preventivi |
| Open your quote list (%d) | Apra la Sua lista di preventivi (%d) |
| Added to your quote list | Aggiunto alla Sua lista di preventivi |
| Added %d to your quote list. | Ha aggiunto %d alla Sua lista di preventivi. |
| Your quote list already holds %d of this item; the maximum per line is 999. | La Sua lista di preventivi contiene già %d di questo articolo; il massimo per riga è 999. |
| Start a quote list | Avvii una lista di preventivi |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | L'imposta sulle vendite viene calcolata al momento del pagamento. Aggiunga al carrello oppure crei una lista di preventivi e Le forniremo i termini commerciali. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Prezzi totali visualizzati. Aggiunga al carrello oppure crei una lista di preventivi e Le forniremo i termini commerciali. |

```check-config
{
  "locale": "it_IT",
  "register": {
    "tone": "formal",
    "pronoun": "Lei"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "tu",
    "ti",
    "te"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
