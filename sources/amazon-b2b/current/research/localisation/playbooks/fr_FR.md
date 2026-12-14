# fr_FR theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (vous).
Price presentation: all_inclusive for default destination FR.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal 'vous' consistently throughout all communication.
- Employ complete sentences and avoid colloquialisms.
- Prioritize clarity and precision in technical descriptions.
- Adhere to French grammatical rules, including gender and number agreement.
- Use the Euro symbol (€) and format numbers with spaces as thousands separators (e.g., 1 000,00).
- Avoid Anglicisms where equivalent French terms exist.
- Maintain a professional and respectful tone.
- Use formal salutations and closings (e.g., 'Cordialement', 'Sincèrement').
- Translate units of measurement to metric system.
- Ensure dates and times are formatted according to French conventions (DD/MM/YYYY).

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Passer au produit |
| Find a product | Trouver un produit |
| Delivery | Livraison |
| Returns | Retours |
| Getting a price | Obtenir un prix |
| Ordering as a business | Commander en tant qu'entreprise |
| My quote list | Ma liste de devis |
| Type what you are looking for: a product name, brand, part number or EAN. | Tapez ce que vous recherchez : un nom de produit, une marque, un numéro de pièce ou un EAN. |
| Matching products loaded on this page: | Les produits correspondants chargés sur cette page : |
| Your quote list holds | Votre liste de devis contient |
| Your quote list is empty. Use Add to quote list on any product. | Votre liste de devis est vide. Utilisez Ajouter à la liste de devis sur n'importe quel produit. |
| Open your quote list | Ouvrir votre liste de devis |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Entrez un numéro de TVA valide pour %s : de 8 à 15 lettres et chiffres. |
| Purchase order number | Numéro de bon de commande |
| Printed on our invoice so your accounts team can match it. | Imprimé sur notre facture afin que votre service comptabilité puisse le faire correspondre. |
| VAT number | Numéro de TVA |
| Enter a VAT number valid for %1$s, for example %2$s. | Entrez un numéro de TVA valide pour %1$s, par exemple %2$s. |
| Single units welcome; any quantity quoted. | Les unités individuelles sont les bienvenues ; toute quantité est cotée. |
| This page carries no price: trade terms are quoted per customer. | Cette page n'affiche pas de prix : les conditions commerciales sont cotées par client. |
| Trade terms are quoted per customer. | Les conditions commerciales sont cotées par client. |
| Returns policy and Terms 12 | Politique de retour et conditions générales 12 |
| Store and prices | Magasin et prix |
| Show prices | Afficher les prix |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Une commande annulée après expédition entraîne des frais de remise en stock ; le montant est indiqué dans les conditions générales. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Une fois que vous avez revendu un article, vous ne pouvez pas le retourner, sauf s'il est défectueux dans les 7 jours suivant la livraison. |
| Returns policy | Politique de retour |
| Account | Compte |
| excl. VAT | TVA exclue |
| Product %d | Produit %d |
| Quote request (%d items) | Demande de devis (%d articles) |
| Please quote trade pricing, availability and lead time. | Veuillez indiquer les prix professionnels, la disponibilité et le délai de livraison. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Entreprise : Nom du contact : Code postal de livraison : Numéro de TVA : Besoin pour : |
| Continue with your quote list | Continuer avec votre liste de devis |
| Open your quote list (%d) | Ouvrir votre liste de devis (%d) |
| Added to your quote list | Ajouté à votre liste de devis |
| Added %d to your quote list. | Ajouté %d à votre liste de devis. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Votre liste de devis contient déjà %d de cet article ; le maximum par ligne est de 999. |
| Start a quote list | Créer une liste de devis |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | La taxe de vente est calculée au moment du paiement. Ajoutez au panier ou créez une liste de devis et nous vous répondrons avec les conditions commerciales. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Les prix totaux sont affichés. Ajoutez au panier ou créez une liste de devis et nous vous répondrons avec les conditions commerciales. |

```check-config
{
  "locale": "fr_FR",
  "register": {
    "tone": "formal",
    "pronoun": "vous"
  },
  "plural_forms": "nplurals=2; plural=(n > 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "tu",
    "t’",
    "te",
    "ton",
    "ta",
    "tes"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
