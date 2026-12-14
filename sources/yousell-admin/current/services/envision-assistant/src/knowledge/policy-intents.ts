// Policy-intent keywords for the route node (Codex R1 finding 10).
//
// PORTED (data, not logic) from the theme's own assistant intents: Amazon-B2B
// roadmap/phase2/amazon_own/theme2exsel/inc/assistant.php theme2exsel_assist_intent_keywords_en()
// (commit 14cb31b7; identical to the live snapshot at
// C:/q/t2x-env/sources/hostinger_envision/wp-content/themes/theme2exsel/inc/assistant.php).
// No TypeScript intent list exists in yousell. The theme intents 'delivery', 'returns', 'warranty'
// and 'business' are the policy ones; 'find', 'price' and 'quote' are product / quote-list intents
// and are not ported.
//
// Removed from the theme lists, because as a bare token they name products this store sells and a
// short product search must not turn into a policy answer: 'direct' (direct-attach cables),
// 'exchange' (Microsoft Exchange licences), 'repair' (repair kits), 'credit' (credit-card readers),
// 'register' (cash registers), 'manufacturer', 'wrong'. Added: 'policy', 'policies', 'vat',
// 'conditions', the policy words the router prompt already classifies as policy.
//
// Matching is on whole lower-case word tokens, never substrings.

const THEME_POLICY_INTENTS: Readonly<Record<string, readonly string[]>> = {
  delivery: ['delivery', 'deliver', 'delivered', 'dispatch', 'dispatched', 'ship', 'shipping', 'shipped', 'carriage', 'courier', 'postage', 'dropship', 'dropshipping', 'direct'],
  returns: ['return', 'returns', 'returned', 'refund', 'faulty', 'fault', 'damaged', 'damage', 'broken', 'wrong', 'exchange', 'resold', 'defective'],
  warranty: ['warranty', 'guarantee', 'guaranteed', 'repair', 'manufacturer'],
  business: ['account', 'business', 'trade', 'credit', 'register', 'registration', 'company', 'invoice', 'terms', 'cancel', 'cancellation', 'restocking', 'order', 'ordering'],
};

const AMBIGUOUS_PRODUCT_WORDS: ReadonlySet<string> = new Set(['direct', 'exchange', 'repair', 'credit', 'register', 'manufacturer', 'wrong']);
const EXTRA_POLICY_WORDS: readonly string[] = ['policy', 'policies', 'vat', 'conditions'];
const SHORT_AMBIGUOUS_POLICY: ReadonlyMap<string, string> = new Map([
  ['repair', 'warranty'],
  ['credit', 'business'],
  ['exchange', 'returns'],
  ['wrong item', 'returns'],
  ['return label', 'returns'],
  ['i got the wrong item', 'returns'],
]);

export const POLICY_INTENT_WORDS: ReadonlyMap<string, string> = (() => {
  const m = new Map<string, string>();
  for (const [intent, words] of Object.entries(THEME_POLICY_INTENTS)) {
    for (const w of words) if (!AMBIGUOUS_PRODUCT_WORDS.has(w)) m.set(w, intent);
  }
  for (const w of EXTRA_POLICY_WORDS) m.set(w, 'policy');
  return m;
})();

/** The policy intent a message names (first matching word), or null. */
export function policyIntent(message: string): string | null {
  const phrase = message.toLowerCase().trim().replace(/[^a-z0-9]+/g, ' ').trim();
  const ambiguous = SHORT_AMBIGUOUS_POLICY.get(phrase);
  if (ambiguous) return ambiguous;
  return POLICY_INTENT_WORDS.get(phrase) ?? null;
}
