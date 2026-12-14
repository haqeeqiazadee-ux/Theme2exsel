# es_ES theme2exsel machine-draft playbook

Review state: machine_draft. Native review is required before launch.
Register: formal (usted).
Price presentation: all_inclusive for default destination ES.
Typography: CLDR decimal ',' and grouping '.' with currency position after_space.

## Style rules
- Use formal 'usted' consistently for all interactions.
- Employ formal vocabulary and grammar throughout.
- Avoid colloquialisms, slang, and contractions.
- Maintain a professional and respectful tone.
- Use complete sentences and avoid overly concise phrasing.
- Adapt numerical formats to Spanish conventions (e.g., decimal comma).
- Translate units of measurement to metric system where appropriate.
- Ensure correct gender agreement in nouns and adjectives.
- Prioritize clarity and precision in technical terminology.
- Avoid Anglicisms and use native Spanish equivalents.

## 40 seed commerce strings

| English source | Machine draft |
|---|---|
| Skip to product | Saltar a producto |
| Find a product | Encontrar un producto |
| Delivery | Entrega |
| Returns | Devoluciones |
| Getting a price | Obtener un precio |
| Ordering as a business | Realizar un pedido como empresa |
| My quote list | Mi lista de presupuestos |
| Type what you are looking for: a product name, brand, part number or EAN. | Escriba lo que busca: un nombre de producto, marca, número de pieza o EAN. |
| Matching products loaded on this page: | Productos coincidentes cargados en esta página: |
| Your quote list holds | Su lista de presupuestos contiene |
| Your quote list is empty. Use Add to quote list on any product. | Su lista de presupuestos está vacía. Utilice Añadir a la lista de presupuestos en cualquier producto. |
| Open your quote list | Abrir su lista de presupuestos |
| Enter a VAT number valid for %s: 8 to 15 letters and digits. | Introduzca un número de IVA válido para %s: de 8 a 15 letras y dígitos. |
| Purchase order number | Número de pedido |
| Printed on our invoice so your accounts team can match it. | Impreso en nuestra factura para que su equipo de contabilidad pueda cotejarlo. |
| VAT number | Número de IVA |
| Enter a VAT number valid for %1$s, for example %2$s. | Introduzca un número de IVA válido para %1$s, por ejemplo %2$s. |
| Single units welcome; any quantity quoted. | Unidades sueltas bienvenidas; se cotiza cualquier cantidad. |
| This page carries no price: trade terms are quoted per customer. | Esta página no muestra precios: las condiciones comerciales se cotizan por cliente. |
| Trade terms are quoted per customer. | Las condiciones comerciales se cotizan por cliente. |
| Returns policy and Terms 12 | Política de devoluciones y Condiciones 12 |
| Store and prices | Tienda y precios |
| Show prices | Mostrar precios |
| An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Un pedido cancelado después del envío conlleva un cargo de reposición; el importe se indica en las condiciones. |
| Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery. | Una vez que haya revendido un artículo, no puede devolverlo, a menos que se encuentre defectuoso en los 7 días posteriores a la entrega. |
| Returns policy | Política de devoluciones |
| Account | Cuenta |
| excl. VAT | IVA excl. |
| Product %d | Producto %d |
| Quote request (%d items) | Solicitud de presupuesto (%d artículos) |
| Please quote trade pricing, availability and lead time. | Por favor, indíquenos los precios comerciales, la disponibilidad y el plazo de entrega. |
| Company: Contact name: Delivery postcode: VAT number: Needed by: | Empresa: Nombre de contacto: Código postal de entrega: Número de IVA: Necesario para: |
| Continue with your quote list | Continuar con su lista de presupuestos |
| Open your quote list (%d) | Abrir su lista de presupuestos (%d) |
| Added to your quote list | Añadido a su lista de presupuestos |
| Added %d to your quote list. | Se han añadido %d a su lista de presupuestos. |
| Your quote list already holds %d of this item; the maximum per line is 999. | Su lista de presupuestos ya contiene %d de este artículo; el máximo por línea es 999. |
| Start a quote list | Crear una lista de presupuestos |
| Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms. | El impuesto sobre las ventas se calcula al finalizar la compra. Añada a su cesta o cree una lista de presupuestos y le responderemos con las condiciones comerciales. |
| Total prices shown. Add to your basket, or build a quote list and we reply with trade terms. | Se muestran los precios totales. Añada a su cesta o cree una lista de presupuestos y le responderemos con las condiciones comerciales. |

```check-config
{
  "locale": "es_ES",
  "register": {
    "tone": "formal",
    "pronoun": "usted"
  },
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "forbidden_register_terms": [
    "tú",
    "te",
    "ti",
    "vosotros",
    "vosotras"
  ],
  "max_expansion": 2.0,
  "style_version": "1.2.0-dev-machine-draft"
}
```

## Seed self-check
Second model: translategemma:27b; result keys: passes, verdict.
