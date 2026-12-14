// Tool permission matrix (plan 12.1) enforced through yousell's EXISTING default-deny scope gate,
// packages/exsel-scope-manifest/src/scope-gate.ts scopeGate() (EXSEL-SM-v1), unedited. Only the
// three manifests below are new: one per caller.
//
//   caller 'guest'  a session whose assertion carries trade_customer_id = null
//   caller 'trade'  a signed-in trade customer's session
//   caller 'agent'  the graph itself (web_research only; a session can never name it)
//
// Two further rules sit beside the manifests (the scope gate has no notion of them):
//  - TRIGGERS: how a tool may be chosen. 'action' = a typed widget action (a visitor's click,
//    validated by a zod schema); 'rules' = the graph's deterministic routing rules; 'graph' = the
//    graph's own internal step. A model reply never selects a tool: no path parses model text into a
//    tool call. add_to_cart and request_quote need a product the visitor clicked, so 'action' only.
//  - NEVER: price, refund and order edits, payment data, the WordPress order routes and a direct
//    cart add are forbidden for every caller (plan 12.1 last row; card C1 "the model cannot call
//    the order routes" and "cart without click").
// The scope gate's own rate limiter is not used (rateLimits {}): rate limits are the Redis ones.
import { scopeGate } from '../../../../packages/exsel-scope-manifest/src/scope-gate';
import type { ForbiddenAction, ScopeManifest } from '../../../../packages/exsel-scope-manifest/src/types';

export const TOOL_NAMES = [
  'catalogue_search',
  'get_product',
  'policy_answer',
  'live_facts',
  'add_to_cart',
  'request_quote',
  'capture_lead',
  'order_status',
  'web_research',
  'handoff_human',
] as const;
export type ToolName = (typeof TOOL_NAMES)[number];
export type Caller = 'guest' | 'trade' | 'agent';
export type Trigger = 'action' | 'rules' | 'graph';

/** Tools that only read (they still pass after the review date; scopeGate isRead). */
export const READ_TOOLS: ReadonlySet<ToolName> = new Set(['catalogue_search', 'get_product', 'policy_answer', 'live_facts', 'order_status']);

export const TRIGGERS: Readonly<Record<ToolName, readonly Trigger[]>> = {
  catalogue_search: ['rules', 'graph'],
  get_product: ['graph'],
  policy_answer: ['rules', 'graph'],
  live_facts: ['action', 'rules'],
  add_to_cart: ['action'],
  request_quote: ['action', 'graph'],
  capture_lead: ['action', 'rules'],
  order_status: ['action', 'rules'],
  web_research: ['graph'],
  handoff_human: ['action', 'rules'],
};

export const NEVER: readonly ForbiddenAction[] = [
  { action: 'price_edit', reason: 'plan 12.1: price edits are never available' },
  { action: 'refund', reason: 'plan 12.1: refunds are never available' },
  { action: 'order_edit', reason: 'plan 12.1: order edits are never available' },
  { action: 'payment_data', reason: 'plan 12.1: payment data is never available' },
  { action: 'order_routes', reason: 'order lookup runs in the widget against WordPress; the model never calls it' },
  { action: 'cart_add_direct', reason: 'only the visitor click on a confirm_cart action adds to the cart' },
];

const SESSION_TOOLS: readonly ToolName[] = [
  'catalogue_search',
  'get_product',
  'policy_answer',
  'live_facts',
  'request_quote',
  'capture_lead',
  'order_status',
  'handoff_human',
];

function manifest(caller: Caller, tools: readonly ToolName[], reviewBy: string): ScopeManifest {
  return {
    daemonName: `envision-assistant:${caller}`,
    platform: 'envision-connect',
    tosNextReview: reviewBy,
    allowedActions: tools.map((action) => ({ action })),
    forbiddenActions: [
      ...NEVER,
      ...(caller === 'guest' ? [{ action: 'add_to_cart', reason: 'plan 12.1 / D6: the basket is for signed-in trade customers; guests get a quote' }] : []),
      ...(caller !== 'agent' ? [{ action: 'web_research', reason: 'plan 12.1: web research is agent only' }] : []),
    ],
    rateLimits: {},
    killSwitchFlag: 'ENVISION_KILL_SWITCH',
  };
}

export function toolManifests(reviewBy: string): Readonly<Record<Caller, ScopeManifest>> {
  return {
    guest: manifest('guest', SESSION_TOOLS, reviewBy),
    trade: manifest('trade', [...SESSION_TOOLS, 'add_to_cart'], reviewBy),
    agent: manifest('agent', ['web_research', 'catalogue_search', 'get_product'], reviewBy),
  };
}

export type ToolDecision = { readonly allowed: true } | { readonly allowed: false; readonly reason: string };

/** The one permission check every tool call goes through. */
export function authoriseTool(
  manifests: Readonly<Record<Caller, ScopeManifest>>,
  tool: string,
  caller: Caller,
  trigger: Trigger,
  now: number = Date.now(),
): ToolDecision {
  if (!(TOOL_NAMES as readonly string[]).includes(tool)) {
    const r = scopeGate({ manifest: manifests[caller], action: tool, now });
    return r.allowed ? { allowed: false, reason: 'unknown tool' } : { allowed: false, reason: r.reason ?? 'denied' };
  }
  const name = tool as ToolName;
  if (!TRIGGERS[name].includes(trigger)) return { allowed: false, reason: `trigger ${trigger} cannot select ${name}` };
  const r = scopeGate({ manifest: manifests[caller], action: name, now, isRead: READ_TOOLS.has(name) });
  return r.allowed ? { allowed: true } : { allowed: false, reason: r.reason ?? 'denied' };
}

export function callerOf(tradeCustomerId: string | null | undefined): Caller {
  return tradeCustomerId === null || tradeCustomerId === undefined || tradeCustomerId === '' ? 'guest' : 'trade';
}
