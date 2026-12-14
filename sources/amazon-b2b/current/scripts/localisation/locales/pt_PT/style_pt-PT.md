# pt_PT theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (você).
Price presentation: all_inclusive for default destination PT.
Typography: CLDR decimal ',' and grouping ' ' with currency position after_space.

## Style rules
- Use formal register with 'você' as the second-person pronoun.
- Employ complete sentences and avoid colloquialisms.
- Maintain a professional and respectful tone.
- Prioritize clarity and precision in technical descriptions.
- Adapt numerical formats to Portuguese conventions (e.g., decimal comma).
- Translate units of measurement accurately (metric system preferred).
- Ensure consistent terminology throughout the platform.
- Avoid overly creative or marketing-focused language; focus on factual information.
- Use correct Portuguese orthography and grammar, adhering to the Novo Acordo Ortográfico.
- Localize dates and times to pt_PT format (DD/MM/YYYY).

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Saltar para o produto |
| Find a product | Encontrar um produto |
| Delivery | Entrega |
| Returns | Devoluções |
| Getting a price | Obter um preço |
| Ordering as a business | Encomendar como empresa |
| My quote list | A minha lista de orçamentos |
| Type what you are looking for: a product name, brand, part number or EAN. | Digite o que procura: um nome de produto, marca, número de peça ou EAN. |
| Matching products loaded on this page: | Produtos correspondentes carregados nesta página: |
| Your quote list holds | A sua lista de orçamentos contém |
| Your quote list is empty. Use Add to quote list on any product. | A sua lista de orçamentos está vazia. Use Adicionar à lista de orçamentos em qualquer produto. |
| Open your quote list | Abrir a sua lista de orçamentos |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Insira um número de IVA válido para %s: 8 a 15 letras e dígitos. |
| Purchase order number | Número da ordem de compra |
| Printed on our invoice so your accounts team can match it. | Impresso na nossa fatura para que a sua equipa de contas possa corresponder. |
| VAT number | Número de IVA |
| Enter a VAT number valid for %1$s, for example %2$s. | Insira um número de IVA válido para %1$s, por exemplo %2$s. |
| Single units welcome; any quantity quoted. | Unidades individuais são bem-vindas; qualquer quantidade é cotada. |
| This page carries no price: trade terms are quoted per customer. | Esta página não apresenta preços: os termos comerciais são cotados por cliente. |
| Trade terms are quoted per customer. | Os termos comerciais são cotados por cliente. |
| Returns policy and Terms 12 | Política de devoluções e Termos 12 |
| Store and prices | Loja e preços |
| Show prices | Mostrar preços |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Uma encomenda cancelada após expedição acarreta uma taxa de reabastecimento; o montante está definido nos termos. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Uma vez que você tenha revendido um artigo, não o pode devolver, a menos que seja detetado com defeito nos 7 dias após a entrega. |
| Returns policy | Política de devoluções |
| Account | Conta |
| excl. VAT | sem IVA |
| Product %d | Produto %d |
| Quote request (%d items) | Pedido de orçamento (%d artigos) |
| Please quote trade pricing, availability and lead time. | Por favor, indique preços comerciais, disponibilidade e prazo de entrega. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Empresa: Nome do contacto: Código postal de entrega: Número de IVA: Necessário até: |
| Continue with your quote list | Continue com a sua lista de orçamentos |
| Open your quote list (%d) | Abrir a sua lista de orçamentos (%d) |
| Added to your quote list | Adicionado à sua lista de orçamentos |
| Added %d to your quote list. | Adicionado %d à sua lista de orçamentos. |
| Your quote list already holds %d of this item; the maximum per line is 999. | A sua lista de orçamentos já contém %d deste artigo; o máximo por linha é 999. |
| Start a quote list | Iniciar uma lista de orçamentos |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | Imposto sobre vendas calculado no checkout. Adicione ao seu cesto, ou crie uma lista de orçamentos e responderemos com termos comerciais. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Preços totais apresentados. Adicione ao seu cesto, ou crie uma lista de orçamentos e responderemos com termos comerciais. |

```check-config
{
  "locale": "pt_PT",
  "register": {
    "tone": "formal",
    "pronoun": "você"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "tu",
    "vocês"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
