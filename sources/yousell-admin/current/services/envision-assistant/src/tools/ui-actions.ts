// ui_actions returned with a turn (card C1; passed through unchanged by the WP /turn route, card C2
// section 5). The widget renders each one; the service never performs them:
//   confirm_cart   a button; the visitor's click posts the token to WP /cart/confirm (trade only)
//   add_to_quote   the widget writes the theme's quote list (localStorage "ff_quote_list",
//                  items {ean, title, qty}: roadmap/phase2/amazon_own/theme2exsel/assets/js/theme.js:62
//                  validItem: ean 8-14 digits, title <= 200 chars, qty 1-999). No server write.
//   order_lookup   a form in the widget; it calls WP /order/request-code and /order/verify itself.
//                  The model never sees the order number, the email or the code.
//   contact_form   a link to the store's existing enquiry form (envision-enquiries.php). P4 stub:
//                  no CRM write here.
// Every string a widget may render is HTML-escaped here (output escaping, plan 12.1).
// The zod schemas are the single place the action shapes are defined; the graph builds actions only
// through the make* functions below, never from model text.
import { z } from 'zod';

const ENTITIES: Readonly<Record<string, string>> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

/** NEW (yousell's escapeHtml in email.ts / email-orders.ts is module-private): attribute-safe escape. */
export function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ENTITIES[c]);
}

/** Text-node escape for the answer: no tag or entity can form; quotes stay readable. */
export function escapeText(s: string): string {
  return s.replace(/[&<>]/g, (c) => ENTITIES[c]);
}

export const ConfirmCart = z
  .object({
    type: z.literal('confirm_cart'),
    token: z.string().regex(/^v1\.[A-Za-z0-9_-]+\.[0-9a-f]{64}$/).max(1024),
    product_id: z.number().int().positive(),
    qty: z.number().int().min(1).max(9999),
    price_shown: z.string().regex(/^\d+(\.\d+)?$/),
    title: z.string().max(400),
    checked_at: z.string(),
  })
  .strict();

export const QuoteItem = z
  .object({ ean: z.string().regex(/^\d{8,14}$/), title: z.string().min(1).max(200), qty: z.number().int().min(1).max(999) })
  .strict();
export const AddToQuote = z.object({ type: z.literal('add_to_quote'), items: z.array(QuoteItem).min(1).max(20) }).strict();

export const OrderLookup = z
  .object({
    type: z.literal('order_lookup'),
    /** WP routes the widget calls directly (never the service, never the model). */
    request_code: z.literal('/wp-json/t2x-assistant/v1/order/request-code'),
    verify: z.literal('/wp-json/t2x-assistant/v1/order/verify'),
  })
  .strict();

export const ContactForm = z
  .object({ type: z.literal('contact_form'), reason: z.enum(['lead', 'handoff', 'quote']), form: z.literal('envision_enquiry'), stub: z.literal(true) })
  .strict();

export const UiAction = z.discriminatedUnion('type', [ConfirmCart, AddToQuote, OrderLookup, ContactForm]);
export type UiAction = z.infer<typeof UiAction>;

export function makeConfirmCart(a: { token: string; product_id: number; qty: number; price_shown: string; title: string; checked_at: string }): UiAction {
  return ConfirmCart.parse({ type: 'confirm_cart', ...a, title: escapeHtml(a.title.slice(0, 200)) });
}

export function makeAddToQuote(items: ReadonlyArray<{ ean: string; title: string; qty: number }>): UiAction {
  return AddToQuote.parse({
    type: 'add_to_quote',
    items: items.map((i) => ({ ean: i.ean, title: escapeHtml(i.title).slice(0, 200), qty: Math.min(999, Math.max(1, Math.floor(i.qty))) })),
  });
}

export function makeOrderLookup(): UiAction {
  return OrderLookup.parse({ type: 'order_lookup', request_code: '/wp-json/t2x-assistant/v1/order/request-code', verify: '/wp-json/t2x-assistant/v1/order/verify' });
}

export function makeContactForm(reason: 'lead' | 'handoff' | 'quote'): UiAction {
  return ContactForm.parse({ type: 'contact_form', reason, form: 'envision_enquiry', stub: true });
}

/**
 * The quote-list EAN for a product, by the theme's own rule (inc/catalogue-data.php
 * theme2exsel_product_gtin: the raw _global_unique_id when it is 8-14 digits), so a line the
 * assistant adds coalesces with one the product page added. Fallback: the GTIN-14 without the
 * padding zeros it gained (never shorter than 8 digits).
 */
export function quoteEan(globalUniqueId: string | undefined, gtin14: string | undefined): string | null {
  const raw = (globalUniqueId ?? '').trim();
  const digits = raw.replace(/\D/g, '');
  if (digits.length >= 8 && digits.length <= 14 && digits.length === raw.length) return digits;
  if (gtin14 && /^\d{14}$/.test(gtin14)) {
    const stripped = gtin14.replace(/^0+/, '');
    // EAN-8 stays 8 digits; UPC-12 / EAN-13 come back as 13 digits.
    return stripped.length <= 8 ? gtin14.slice(-8) : stripped.padStart(13, '0');
  }
  return null;
}
