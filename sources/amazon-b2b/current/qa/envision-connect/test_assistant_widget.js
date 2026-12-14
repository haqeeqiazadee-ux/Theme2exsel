/**
 * Offline tests for envision-assistant-widget.js: its pure helpers, then the widget itself in a jsdom page with the
 * bridge's routes mocked (no network, no store). The page is the theme's helper markup (inc/assistant.php) with a stand-in
 * for the theme's own submit listener, so the hand-over to the theme's local helper is proved too.
 * Run: node qa/envision-connect/test_assistant_widget.js      (exit 0 = all pass)
 * jsdom: apps/crm_web/node_modules/jsdom, or set T2X_JSDOM to its folder. Missing jsdom is a failure, not a skip.
 */
'use strict';
const fs = require('fs');
const path = require('path');

const SRC = path.join(__dirname, '../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-assistant-widget.js');
const P = require(SRC);
const ORIGIN = 'https://envision-connect.com';
const BASE = '/wp-json/t2x-assistant/v1';
let runs = 0, fails = 0;
function check(name, ok) { runs++; if (!ok) { fails++; console.log('FAIL ' + name); } }
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/* ---------- pure helpers ---------- */
check('unescape: one pass', P.unescapeText('A &amp; B &lt;b&gt; &quot;q&quot; &#39;s&#39;') === 'A & B <b> "q" \'s\'');
check('unescape: a double escape stays text', P.unescapeText('&amp;lt;') === '&lt;');
check('unescape: null', P.unescapeText(null) === '');
check('sameOrigin: path and full', P.sameOrigin('/product/x/', ORIGIN) && P.sameOrigin(ORIGIN + '/a', ORIGIN));
check('sameOrigin: other host, scheme tricks', !P.sameOrigin('https://evil.example/a', ORIGIN) && !P.sameOrigin('javascript:alert(1)', ORIGIN) && !P.sameOrigin('//evil.example/a', ORIGIN) && !P.sameOrigin('https://envision-connect.com.evil.example/', ORIGIN));
check('httpsUrl', P.httpsUrl('https://cdn.example/i.jpg') && !P.httpsUrl('http://cdn.example/i.jpg') && !P.httpsUrl('data:image/png;base64,AA') && !P.httpsUrl('/i.jpg'));
const body1 = { answer: 'x', citations: ['71886', '71832', 'https://envision-connect.com/returns-policy/'], route: { kind: 'answer' }, result_set: { items: [{ product_id: '5', rank: 2 }, { product_id: '71886', rank: 1 }] } };
check('productIds: citations then results, distinct', eq(P.productIds(body1), ['71886', '71832', '5']));
check('cardIds: cited products only', eq(P.cardIds(body1, 5), ['71886', '71832']));
check('cardIds: a search shows the top results by rank', eq(P.cardIds({ citations: [], route: { kind: 'search' }, result_set: { items: [{ product_id: '9', rank: 3 }, { product_id: '8', rank: 1 }, { product_id: '7', rank: 2 }] } }, 2), ['8', '7']));
check('cardIds: a policy or tool answer shows none', eq(P.cardIds({ citations: ['https://envision-connect.com/x/'], route: { kind: 'policy' }, result_set: { items: [{ product_id: '9', rank: 1 }] } }, 5), []) && eq(P.cardIds({ route: { kind: 'tool' }, result_set: { items: [{ product_id: '9', rank: 1 }] } }, 5), []));
check('cardIds: junk ids dropped', eq(P.cardIds({ citations: ['0', '-1', '1e3', 'abc', '12'], route: { kind: 'answer' } }, 5), ['12']));
check('cardIds: empty body', eq(P.cardIds({}, 5), []) && eq(P.productIds(null), []));
const segs = P.segments('A &amp; B [71886] see [https://envision-connect.com/returns-policy/] and [99] [https://evil.example/x]', ['71886', 'https://envision-connect.com/returns-policy/', 'https://evil.example/x'], ['71886'], ORIGIN);
check('segments: product, same-origin source; unknown id and foreign source stay text', eq(segs, [{ t: 'text', v: 'A & B ' }, { t: 'product', id: '71886' }, { t: 'text', v: ' see ' }, { t: 'source', url: 'https://envision-connect.com/returns-policy/' }, { t: 'text', v: ' and [99] [https://evil.example/x]' }]));
check('segments: an uncited same-origin URL stays text', eq(P.segments('[https://envision-connect.com/a]', [], [], ORIGIN), [{ t: 'text', v: '[https://envision-connect.com/a]' }]));
check('segments: markup is only ever text', eq(P.segments('&lt;img src=x onerror=alert(1)&gt;', [], [], ORIGIN), [{ t: 'text', v: '<img src=x onerror=alert(1)>' }]));
check('quote item rule (the theme\'s)', P.validQuoteItem({ ean: '4012345678901', title: 'x', qty: 1 }) && !P.validQuoteItem({ ean: '123', title: 'x', qty: 1 }) && !P.validQuoteItem({ ean: '4012345678901', title: 'x', qty: 0 }) && !P.validQuoteItem({ ean: '4012345678901', title: 'x', qty: 1000 }) && !P.validQuoteItem({ ean: '4012345678901', title: 'x', qty: 1.5 }) && !P.validQuoteItem({ ean: '4012345678901', title: 'y'.repeat(201), qty: 1 }) && !P.validQuoteItem(null));
check('mergeQuote: coalesce by EAN, cap 999, drop invalid, inputs untouched', (() => {
  const cur = [{ ean: '4012345678901', title: 'A', qty: 998 }, { bad: 1 }], add = [{ ean: '4012345678901', title: 'A2', qty: 5 }, { ean: '12345678', title: 'B', qty: 2 }];
  const out = P.mergeQuote(cur, add);
  return eq(out, [{ ean: '4012345678901', title: 'A', qty: 999 }, { ean: '12345678', title: 'B', qty: 2 }]) && cur[0].qty === 998 && add[0].qty === 5;
})());
check('mergeQuote: a broken stored list is an empty one', eq(P.mergeQuote('nope', [{ ean: '12345678', title: 'B', qty: 2 }]), [{ ean: '12345678', title: 'B', qty: 2 }]));
check('quoteItems: titles unescaped, invalid lines dropped', eq(P.quoteItems([{ ean: '12345678', title: 'Toner &amp; drum', qty: 2 }, { ean: 'x', title: 'no', qty: 1 }]), [{ ean: '12345678', title: 'Toner & drum', qty: 2 }]));
check('errorPlan: ok', P.errorPlan(200, '', false) === 'ok' && P.errorPlan(202, '', false) === 'ok');
check('errorPlan: renew once, then fall back', ['renew', 'renew', 'renew', 'renew'].every((v, i) => P.errorPlan([401, 403, 409, 403][i], ['t2x_session', 't2x_csrf', 't2x_session_rotate', 'rest_cookie_invalid_nonce'][i], false) === v) && P.errorPlan(401, 't2x_session', true) === 'fallback' && P.errorPlan(403, 't2x_csrf', true) === 'fallback');
check('errorPlan: reseq once', P.errorPlan(409, 'stale_seq', false) === 'reseq' && P.errorPlan(409, 'stale_seq', true) === 'show');
check('errorPlan: wait', P.errorPlan(429, 'x', false) === 'wait' && P.errorPlan(409, 'session_busy', false) === 'wait');
check('errorPlan: show the refusal', P.errorPlan(403, 't2x_order_unverified', false) === 'show' && P.errorPlan(403, 'quote_only', false) === 'show' && P.errorPlan(409, 't2x_cart_price_changed', false) === 'show' && P.errorPlan(400, 't2x_bad_ids', false) === 'show' && P.errorPlan(413, '', false) === 'show');
check('errorPlan: anything else falls back', P.errorPlan(502, 't2x_upstream', false) === 'fallback' && P.errorPlan(0, '', false) === 'fallback' && P.errorPlan(500, '', false) === 'fallback' && P.errorPlan(404, 'rest_no_route', false) === 'fallback');
check('fitImage', eq(P.fitImage(4000, 3000, 512), { w: 512, h: 384 }) && eq(P.fitImage(300, 200, 512), { w: 300, h: 200 }) && eq(P.fitImage(0, 0, 512), { w: 1, h: 1 }) && eq(P.fitImage(10000, 1, 512), { w: 512, h: 1 }));
check('cleanBarcodes', eq(P.cleanBarcodes(['4012345678901', ' 4012345678901 ', 'abc', '123', '12345678', '1', '2', '3']), ['4012345678901', '12345678']) && eq(P.cleanBarcodes(null), []) && P.cleanBarcodes(['11111111', '22222222', '33333333', '44444444', '55555555', '66666666']).length === 5);
const TOKEN = 'v1.' + 'A'.repeat(40) + '.' + 'a'.repeat(64);
const CART = { type: 'confirm_cart', token: TOKEN, product_id: 71886, qty: 2, price_shown: '12.50', title: 'HP &amp; Co', checked_at: 'x' };
check('actionOk: confirm_cart', P.actionOk(CART, BASE) && !P.actionOk(Object.assign({}, CART, { token: 'v1.x.y' }), BASE) && !P.actionOk(Object.assign({}, CART, { qty: 0 }), BASE) && !P.actionOk(Object.assign({}, CART, { product_id: '71886' }), BASE) && !P.actionOk(Object.assign({}, CART, { price_shown: '12,50' }), BASE) && !P.actionOk(Object.assign({}, CART, { token: 'v1.' + 'A'.repeat(1100) + '.' + 'a'.repeat(64) }), BASE));
check('actionOk: add_to_quote', P.actionOk({ type: 'add_to_quote', items: [{ ean: '12345678', title: 'B', qty: 2 }] }, BASE) && !P.actionOk({ type: 'add_to_quote', items: [] }, BASE) && !P.actionOk({ type: 'add_to_quote', items: [{ ean: 'x', title: 'B', qty: 2 }] }, BASE));
check('actionOk: order_lookup only on the bridge routes', P.actionOk({ type: 'order_lookup', request_code: BASE + '/order/request-code', verify: BASE + '/order/verify' }, BASE) && !P.actionOk({ type: 'order_lookup', request_code: 'https://evil.example/x', verify: BASE + '/order/verify' }, BASE));
check('actionOk: contact_form, unknown, junk', P.actionOk({ type: 'contact_form', reason: 'lead' }, BASE) && !P.actionOk({ type: 'contact_form', reason: 'x' }, BASE) && !P.actionOk({ type: 'run_script' }, BASE) && !P.actionOk(null, BASE) && !P.actionOk('confirm_cart', BASE));
const DHL = 'https://www.dhl.com/gb-en/home/tracking.html?tracking-id=%s&submit=1';
check('trackingLink: DHL numbers only', P.trackingLink(DHL, { number: 'JD0146000012345678', carrier: 'DHL' }) === 'https://www.dhl.com/gb-en/home/tracking.html?tracking-id=JD0146000012345678&submit=1' && P.trackingLink(DHL, { number: 'JD0146000012345678', carrier: 'DHL Express' }) !== '' && P.trackingLink(DHL, { number: 'JD0146000012345678', carrier: 'DHLX' }) === '' && P.trackingLink(DHL, { number: 'JD01"><x', carrier: 'DHL' }) === '' && P.trackingLink(DHL, { number: 'JD0146000012345678', carrier: 'Royal Mail' }) === '' && P.trackingLink('', { number: 'JD0146000012345678', carrier: 'DHL' }) === '');
check('clampQty', P.clampQty('5', 1, 999) === 5 && P.clampQty('0', 1, 999) === 1 && P.clampQty('abc', 2, 999) === 2 && P.clampQty('5000', 1, 999) === 999 && P.clampQty('2.9', 1, 999) === 2);
check('trimEntries: newest kept, input untouched', (() => { const a = [1, 2, 3, 4]; return eq(P.trimEntries(a, 2), [3, 4]) && a.length === 4 && eq(P.trimEntries(a, 9), a); })());
check('baseMime: the service list, parameters dropped', P.baseMime('audio/webm;codecs=opus') === 'audio/webm' && P.baseMime(' Audio/OGG ; codecs=opus') === 'audio/ogg' && P.baseMime('audio/mp4') === 'audio/mp4' && P.baseMime('video/webm') === '' && P.baseMime('audio/x-evil') === '' && P.baseMime(null) === '' && P.baseMime('') === '');
check('ocrClean: one line, capped, empty when it reads nothing', P.ocrClean('  Model \n W2211X\t ') === 'Model W2211X' && P.ocrClean(' .. - ') === '' && P.ocrClean('ab') === '' && P.ocrClean(null) === '' && P.ocrClean('x'.repeat(3000)).length === 2000);
const SYNC = { t: 'turn', tab: 'other', seq: 7, q: 'You asked: toner', a: { k: 'a', answer: 'Yes [71886]', citations: ['71886', 5], ids: ['71886', 'abc', '0'], cards: [{ id: 71886, title: 'HP', url: ORIGIN + '/product/hp/', image: '', price_label: '12.50', purchasable: true, stock: 'ok', moq: 2 }, 'junk', { title: 5 }], query: 'q' } };
check('syncTurn: the stored shape only (no price, stock or buttons data)', eq(P.syncTurn(SYNC), { q: 'You asked: toner', seq: 7, a: { k: 'a', answer: 'Yes [71886]', citations: ['71886'], ids: ['71886'], cards: [{ id: 71886, title: 'HP', url: ORIGIN + '/product/hp/', image: '' }], query: 'q' } }));
check('syncTurn: junk is refused', P.syncTurn(null) === null && P.syncTurn({ t: 'clear' }) === null && P.syncTurn(Object.assign({}, SYNC, { q: '' })) === null && P.syncTurn(Object.assign({}, SYNC, { q: 'x'.repeat(601) })) === null && P.syncTurn(Object.assign({}, SYNC, { a: null })) === null && P.syncTurn(Object.assign({}, SYNC, { a: { answer: 5 } })) === null && P.syncTurn(Object.assign({}, SYNC, { a: { answer: 'x'.repeat(4001) } })) === null);
check('syncTurn: a bad sequence number is dropped, not trusted', P.syncTurn(Object.assign({}, SYNC, { seq: 'x' })).seq === null && P.syncTurn(Object.assign({}, SYNC, { seq: -1 })).seq === null);

/* ---------- the widget in a page ---------- */
function loadJsdom() {
  for (const t of [process.env.T2X_JSDOM, path.join(__dirname, '../../apps/crm_web/node_modules/jsdom'), 'jsdom'].filter(Boolean)) {
    try { return require(t); } catch (e) { /* next */ }
  }
  return null;
}
const jsdom = loadJsdom();
if (!jsdom) { console.log('FAIL jsdom not found: set T2X_JSDOM to a jsdom folder'); process.exit(2); }
const CODE = fs.readFileSync(SRC, 'utf8');
const CSRF = 'c'.repeat(64), CSRF2 = 'd'.repeat(64);
const PANEL = '<button type="button" class="as-launch" id="as-launch" aria-expanded="false" aria-controls="as-panel" hidden><span>Help</span></button>'
  + '<section class="as" id="as-panel" hidden><div class="as__head"><h2 id="as-h">Help</h2><button type="button" class="as__x" id="as-close">x</button></div>'
  + '<p class="as__disc">Automated helper.</p><div class="as__intents"><button type="button" class="as__chip" data-intent="delivery">Delivery</button></div>'
  + '<div class="as__log" id="as-log" role="log"></div>'
  + '<form class="as__form" id="as-form"><label for="as-q">Ask</label><div class="as__row"><input id="as-q" type="text" maxlength="200"><button type="submit" class="btn btn--primary">Ask</button></div></form>'
  + '<p class="as__foot"><a id="as-mail" href="mailto:trade@example.com">Ask a person instead</a></p></section>';
const CARDS = { cards: [
  { id: 71886, title: 'HP 207X <b>Cyan</b>', url: ORIGIN + '/product/hp-207x/', image: ORIGIN + '/i.jpg', price_label: '£12.50 excl. VAT', purchasable: true, stock: 'ok', moq: 2 },
  { id: 71832, title: 'Bad link', url: 'javascript:alert(1)', image: '', price_label: '', purchasable: false, stock: 'none', moq: 1 },
], missing: [] };
const TURN = { answer: 'Yes &amp; in stock [71886]. &lt;img src=x onerror=alert(1)&gt; [https://envision-connect.com/returns-policy/]', answer_escaped: true, citations: ['71886', '71832', 'https://envision-connect.com/returns-policy/'], route: { kind: 'answer', via: 'llm' }, result_set: { query: 'hp 207x', items: [{ product_id: '71886', rank: 1 }] }, seq: 4, ui_actions: [] };

/**
 * A page with the theme's helper (or, with slot:false, only our <template>), the widget loaded, and a mocked fetch.
 * routes: path -> fn(body, headers, n) returning {status, body}; calls are recorded in order.
 */
function boot(opts) {
  opts = opts || {};
  const html = '<!doctype html><html><body class="' + (opts.loggedIn ? 'logged-in' : '') + '">'
    + '<form class="hd__search" role="search"><input type="search" name="s" value=""><button type="submit">Go</button></form>'
    + '<span id="quote-count"></span><button type="button" id="quote-open">Quote list</button>'
    + (opts.search ? (opts.v2 ? '<main class="cv2"><section class="cv2-results" id="cv2-results"><div class="cv2-resbar"><h2 id="cv2-results-h">3 results</h2></div><div class="cv2-grid" id="cv2-grid"></div><button type="button" class="cv2-loadmore">More</button></section></main>' : '<main><h1>Results</h1><section class="results" id="results"><div id="rows"></div></section></main>') : '')
    + (opts.slot === false ? '<template id="t2xw-panel">' + PANEL + '</template>' : '<div id="assistant-slot" data-page="' + (opts.kind || (opts.search ? 'search' : 'home')) + '"' + (opts.search ? " data-ctx='" + JSON.stringify({ q: opts.search }).replace(/'/g, '&#39;') + "'" : '') + '>' + PANEL + '</div>')
    + '<script type="application/json" id="t2x-data">{"copy":{"you":"You asked","more":"Not what you needed? Ask a person"}}</script></body></html>';
  const dom = new jsdom.JSDOM(html, { url: ORIGIN + '/', runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: new jsdom.VirtualConsole() });
  const win = dom.window, calls = [], counts = {}, state = { local: [], quoteOpened: 0 };
  const routes = Object.assign({
    'nonce': () => ({ status: 200, text: 'abcdef0123' }),
    '/session': () => ({ status: 200, body: { csrf: CSRF, idle_seconds: 1800, expires_at: new Date(Date.now() + 86400000).toISOString(), consent: 'essential', trade: !!opts.trade } }),
    '/turn': () => ({ status: 200, body: TURN }),
    '/cards': () => ({ status: 200, body: CARDS }),
  }, opts.routes || {});
  win.fetch = (url, init) => {
    init = init || {};
    const u = new win.URL(url, ORIGIN), key = u.pathname.indexOf('admin-ajax.php') >= 0 ? 'nonce' : u.pathname.replace(BASE, '');
    const body = init.body ? JSON.parse(init.body) : null, headers = init.headers || {};
    counts[key] = (counts[key] || 0) + 1;
    calls.push({ key, method: init.method || 'GET', body, headers, credentials: init.credentials, origin: u.origin, signal: !!init.signal });
    const answer = (routes[key] || (() => ({ status: 404, body: { code: 'rest_no_route', message: 'x' } })))(body, headers, counts[key]);
    return win.Promise.resolve(answer).then((r) => ({ status: r.status, ok: r.status >= 200 && r.status < 300, text: () => win.Promise.resolve(r.text !== undefined ? r.text : JSON.stringify(r.body)) }));
  };
  if (opts.storage) opts.storage(win);
  /* the theme's own handlers (theme.js): open/close on the launcher, the form's submit to its local helper */
  if (opts.slot !== false) {
    const panel = win.document.getElementById('as-panel'), launch = win.document.getElementById('as-launch'), form = win.document.getElementById('as-form'), qi = win.document.getElementById('as-q');
    launch.hidden = false;
    launch.addEventListener('click', () => { panel.hidden = !panel.hidden; });
    form.addEventListener('submit', (e) => { e.preventDefault(); state.local.push(qi.value); qi.value = ''; });
  }
  win.document.getElementById('quote-open').addEventListener('click', () => { state.quoteOpened++; });
  win.T2X_WIDGET = { base: BASE, nonce_url: ORIGIN + '/wp-admin/admin-ajax.php?action=rest-nonce', enquiry: ORIGIN + '/trade-enquiry/', search: ORIGIN + '/?post_type=product&s=', currency: '£', dhl_link: DHL };
  if (opts.config) Object.assign(win.T2X_WIDGET, opts.config);
  win.eval(CODE);
  const $ = (id) => win.document.getElementById(id);
  return {
    win, calls, state, $,
    log: () => $('as-log'),
    of: (key) => calls.filter((c) => c.key === key),
    submit: (q) => { $('as-q').value = q; $('as-form').dispatchEvent(new win.Event('submit', { bubbles: true, cancelable: true })); },
    flush: async () => { for (let i = 0; i < 12; i++) await new Promise((r) => setTimeout(r, 0)); },
  };
}

(async () => {
  let nq = boot({ routes: { '/negotiate': () => ({status:200, body:{decision:'counter',amount:'98.50',quote:'q1.test',expires_at:123}}) } });
  let nb = nq.win.document.createElement('button'); nb.setAttribute('data-t2x-negotiate','product'); nb.setAttribute('data-product-id','11'); nb.setAttribute('data-qty','2'); nq.win.document.body.appendChild(nb); nb.click(); await nq.flush();
  check('R19 product click asks per unit without negotiation', !nq.$('as-panel').hidden && nq.of('/negotiate').length === 0 && nq.log().textContent.includes('price per unit'));
  let offerInput = nq.log().querySelector('input[type="number"]');
  let sendOffer = Array.from(nq.log().querySelectorAll('button')).find(b => b.textContent === 'Send offer');
  for (const value of ['', '0', '-1', '1.001']) {
    offerInput.value = value; sendOffer.click(); await nq.flush();
    check('R19 invalid offer sends no request ' + value, nq.of('/negotiate').length === 0);
  }
  offerInput.value = '50'; sendOffer.click(); await nq.flush();
  check('B027 B028 B030 submitted product offer posts intent', nq.of('/negotiate').length === 1 && nq.of('/negotiate')[0].body.product_id === 11 && nq.of('/negotiate')[0].body.offered_price === '50.00');
  check('B059 B062 one quote valid 24 hours every payment method', nq.log().textContent.includes('valid 24 hours') && nq.log().textContent.includes('same for every payment method') && !nq.log().textContent.includes('Bank transfer discount'));
  nq.win.close();
  let cq = boot({ routes: { '/negotiate': () => ({status:200,body:{decision:'counter',amount:'98.50',quote:'q1.test',expires_at:123}}), '/negotiate/accept': () => ({status:200,body:{decision:'accepted'}}) } });
  let cb = cq.win.document.createElement('button'); cb.setAttribute('data-t2x-negotiate','cart'); cq.win.document.body.appendChild(cb); cb.click(); await cq.flush();
  check('R19 cq cart click sends no negotiate request', cq.of('/negotiate').length === 0);
  let cqOffer = cq.log().querySelector('input[type="number"]'); cqOffer.value = '50.00';
  cqOffer.dispatchEvent(new cq.win.KeyboardEvent('keydown', {key:'Enter', bubbles:true, cancelable:true})); await cq.flush();
  check('B029 B031 cart intent stays in chat session', cq.of('/negotiate').length === 1 && cq.of('/negotiate')[0].body.cart === true && cq.of('/negotiate')[0].body.offered_price === '50.00' && cq.of('/negotiate')[0].headers['X-T2X-CSRF'] === CSRF);
  let accept = Array.from(cq.log().querySelectorAll('button')).find(b => b.textContent === 'Accept quote'); accept.click(); await cq.flush();
  check('B045 B046 accept sends only signed token', eq(cq.of('/negotiate/accept')[0].body,{token:'q1.test'}));
  check('B059 B062 correction disclosed before payment', cq.log().textContent.includes('same for every payment method'));
  cq.win.close();
  let refused = boot({ routes: { '/negotiate': () => ({status:200,body:{decision:'counter',amount:'98.50',quote:'q1.test',expires_at:123}}), '/negotiate/accept': () => ({status:200,body:{decision:'needs_approval'}}) } });
  let rb = refused.win.document.createElement('button'); rb.setAttribute('data-t2x-negotiate','cart'); refused.win.document.body.appendChild(rb); rb.click(); await refused.flush();
  check('R19 refused cart click sends no negotiate request', refused.of('/negotiate').length === 0);
  let refusedOffer = refused.log().querySelector('input[type="number"]'); refusedOffer.value = '50.00';
  refusedOffer.dispatchEvent(new refused.win.KeyboardEvent('keydown', {key:'Enter', bubbles:true, cancelable:true})); await refused.flush();
  Array.from(refused.log().querySelectorAll('button')).find(b => b.textContent === 'Accept quote').click(); await refused.flush();
  check('R15 needs approval acceptance never claims applied', refused.log().textContent.includes('Please ask a person') && !refused.log().textContent.includes('applied at checkout'));
  refused.win.close();
  /* 1. a guest's question: session, turn, cards; everything rendered as text or checked links */
  let t = boot();
  t.submit('  Do you have   HP 207X? ');
  await t.flush();
  check('guest: session, turn, cards, in that order; no nonce lookup', eq(t.calls.map((c) => c.key), ['/session', '/turn', '/cards']));
  check('guest: every call is a same-origin POST with the cookie', t.calls.every((c) => c.method === 'POST' && c.credentials === 'same-origin' && c.origin === ORIGIN));
  check('guest: session has no CSRF header, turn and cards carry it, none has a REST nonce', !('X-T2X-CSRF' in t.calls[0].headers) && t.calls[1].headers['X-T2X-CSRF'] === CSRF && t.calls[2].headers['X-T2X-CSRF'] === CSRF && t.calls.every((c) => !('X-WP-Nonce' in c.headers)));
  check('guest: turn body', t.calls[1].body.message === 'Do you have HP 207X?' && /^[0-9a-f]{32}$/.test(t.calls[1].body.event_id) && /^[0-9a-f]{32}$/.test(t.calls[1].body.tab_id) && eq(Object.keys(t.calls[1].body).sort(), ['event_id', 'message', 'tab_id']));
  check('guest: cards asked for the cited products as integers', eq(t.calls[2].body, { ids: [71886, 71832] }));
  check('guest: the question is shown', t.log().querySelector('.as__q').textContent === 'You asked: Do you have HP 207X?');
  const ans = t.log().querySelector('.t2xw-ans');
  check('answer: escaped text became text, never markup', ans.textContent.indexOf('Yes & in stock') === 0 && ans.textContent.indexOf('<img src=x onerror=alert(1)>') > 0 && t.log().querySelectorAll('img[src="x"]').length === 0 && t.log().querySelectorAll('script').length === 0);
  check('answer: product marker links to the product page, source to the cited page', ans.querySelector('a[data-pid="71886"]').href === ORIGIN + '/product/hp-207x/' && !ans.querySelector('a[data-pid="71886"]').hidden && ans.querySelector('a.t2xw-src').href === ORIGIN + '/returns-policy/');
  check('answer: labelled as AI', t.log().querySelector('.as__who').textContent.indexOf('AI assistant') === 0);
  const lis = t.log().querySelectorAll('.t2xw-cards li');
  check('cards: the card with a script URL is dropped', lis.length === 1 && lis[0].querySelector('a.t2xw-card').href === ORIGIN + '/product/hp-207x/');
  check('cards: title is text, price line as the page has it', lis[0].querySelector('b').textContent === 'HP 207X <b>Cyan</b>' && lis[0].querySelector('b').children.length === 0 && lis[0].querySelector('small').textContent.indexOf('£12.50 excl. VAT') === 0 && lis[0].querySelector('small').textContent.indexOf('Minimum order 2') > 0);
  check('cards: a guest gets the quote button, not the basket button', lis[0].querySelectorAll('.t2xw-acts button').length === 1 && lis[0].querySelector('.t2xw-acts input').value === '2');
  check('guest: a person is always one click away', t.log().querySelector('a.as__person').getAttribute('href') === 'mailto:trade@example.com');
  check('guest: the theme helper was not asked', t.state.local.length === 0);
  check('guest: the CSRF token is kept for the next page, the transcript for this tab', JSON.parse(t.win.localStorage.getItem('t2x_as_csrf')).c === CSRF && JSON.parse(t.win.sessionStorage.getItem('t2x_as_log')).e.length === 2 && JSON.parse(t.win.sessionStorage.getItem('t2x_as_log')).s === 4);
  t.submit('and delivery?');
  await t.flush();
  check('second question: same session, no new /session', t.of('/session').length === 1 && t.of('/turn').length === 2);
  check('panel: AI disclosure and a clear button are present', !!t.$('as-panel').querySelector('.t2xw-disc') && !!t.$('as-panel').querySelector('.t2xw-clear'));
  check('panel: marked as the assistant panel, and as in conversation once there is one (layout hooks)', t.$('as-panel').classList.contains('t2xw-on') && t.$('as-panel').classList.contains('t2xw-talk'));
  check('panel: a fresh panel is not in conversation', (() => { const f = boot(); return f.$('as-panel').classList.contains('t2xw-on') && !f.$('as-panel').classList.contains('t2xw-talk'); })());

  /* 2. the quote button: a typed action, then the theme's quote list */
  t.win.localStorage.setItem('ff_quote_list', JSON.stringify([{ ean: '4012345678901', title: 'Old line', qty: 1 }]));
  t = boot({ storage: (w) => w.localStorage.setItem('ff_quote_list', JSON.stringify([{ ean: '4012345678901', title: 'Old line', qty: 1 }])),
    routes: { '/turn': (b) => b.action ? { status: 200, body: { answer: 'Added.', citations: [], route: { kind: 'tool' }, seq: 5, ui_actions: [{ type: 'add_to_quote', items: [{ ean: '4012345678901', title: 'Toner &amp; drum', qty: 3 }, { ean: '12345678', title: 'New', qty: 1 }] }] } } : { status: 200, body: TURN } } });
  t.submit('toner');
  await t.flush();
  t.log().querySelector('.t2xw-acts input').value = '3';
  t.log().querySelector('.t2xw-acts button').click();
  await t.flush();
  check('quote: the click is a typed action with the product and quantity', eq(t.of('/turn')[1].body.action, { tool: 'request_quote', product_id: '71886', qty: 3 }) && t.of('/turn')[1].body.message === '');
  check('quote: written to the theme list, merged by EAN, titles as text', eq(JSON.parse(t.win.localStorage.getItem('ff_quote_list')), [{ ean: '4012345678901', title: 'Old line', qty: 4 }, { ean: '12345678', title: 'New', qty: 1 }]));
  check('quote: the header count follows, the list can be opened', t.$('quote-count').textContent === '(2)' && (() => { const b = [].filter.call(t.log().querySelectorAll('button'), (x) => x.textContent === 'Open your quote list')[0]; b.click(); return t.state.quoteOpened === 1; })());

  /* 3. an add_to_quote the visitor did not click for waits for a click */
  t = boot({ routes: { '/turn': () => ({ status: 200, body: { answer: 'Shall I add it?', citations: [], route: { kind: 'tool' }, seq: 1, ui_actions: [{ type: 'add_to_quote', items: [{ ean: '12345678', title: 'New', qty: 1 }] }, { type: 'confirm_cart', token: 'forged', product_id: 1, qty: 1, price_shown: '1', title: 'x' }, { type: 'run_script', code: 'x' }] } }) } });
  t.submit('add it');
  await t.flush();
  check('unclicked quote action: nothing written until the button is pressed', t.win.localStorage.getItem('ff_quote_list') === null);
  check('malformed and unknown actions are not rendered', [].filter.call(t.log().querySelectorAll('button'), (x) => x.textContent === 'Confirm').length === 0);
  [].filter.call(t.log().querySelectorAll('button'), (x) => x.textContent.indexOf('Add to quote list') === 0)[0].click();
  check('unclicked quote action: written on the click', eq(JSON.parse(t.win.localStorage.getItem('ff_quote_list')), [{ ean: '12345678', title: 'New', qty: 1 }]));

  /* 4. the bridge asks for a new session once; the same turn is sent again */
  t = boot({ routes: { '/session': (b, h, n) => ({ status: 200, body: { csrf: n === 1 ? CSRF : CSRF2, expires_at: new Date(Date.now() + 86400000).toISOString(), trade: false } }),
    '/turn': (b, h, n) => n === 1 ? { status: 403, body: { code: 't2x_csrf', message: 'Forbidden.', data: { status: 403 } } } : { status: 200, body: TURN } } });
  t.submit('hello');
  await t.flush();
  check('renew: session, turn (refused), session, turn', eq(t.calls.slice(0, 4).map((c) => c.key), ['/session', '/turn', '/session', '/turn']));
  check('renew: the retry carries the new token and the same event id', t.of('/turn')[1].headers['X-T2X-CSRF'] === CSRF2 && t.of('/turn')[1].body.event_id === t.of('/turn')[0].body.event_id);
  check('renew: answered', !!t.log().querySelector('.t2xw-ans'));
  t = boot({ routes: { '/turn': () => ({ status: 401, body: { code: 't2x_session', message: 'ended' } }) } });
  t.submit('hello');
  await t.flush();
  check('renew: only once, then the theme helper answers', t.of('/session').length === 2 && t.of('/turn').length === 2 && eq(t.state.local, ['hello']));

  /* 4b. two tabs share one session: a token another tab renewed is adopted, not rotated again */
  t = boot({ routes: { '/turn': (b, h) => h['X-T2X-CSRF'] === CSRF2 ? { status: 200, body: TURN } : { status: 403, body: { code: 't2x_csrf', message: 'Forbidden.' } } },
    storage: (w) => w.localStorage.setItem('t2x_as_csrf', JSON.stringify({ c: CSRF, e: Date.now() + 60000, t: false, l: false })) });
  t.win.fetch = ((orig) => (url, init) => { const r = orig(url, init); if (String(url).indexOf('/turn') > 0 && init.headers['X-T2X-CSRF'] === CSRF) t.win.localStorage.setItem('t2x_as_csrf', JSON.stringify({ c: CSRF2, e: Date.now() + 60000, t: false, l: false })); return r; })(t.win.fetch);
  t.submit('hello');
  await t.flush();
  check('two tabs: the token renewed by the other tab is used; no extra /session', t.of('/session').length === 0 && t.of('/turn').length === 2 && t.of('/turn')[1].headers['X-T2X-CSRF'] === CSRF2 && !!t.log().querySelector('.t2xw-ans'));
  t = boot({ storage: (w) => w.localStorage.setItem('t2x_as_csrf', JSON.stringify({ c: CSRF, e: Date.now() + 60000, t: false, l: false })) });
  t.submit('one');
  await t.flush();
  t.win.localStorage.removeItem('t2x_as_csrf');
  t.submit('two');
  await t.flush();
  check('two tabs: a session erased in another tab is not used again', t.of('/session').length === 1 && t.of('/turn')[1].headers['X-T2X-CSRF'] === CSRF);
  t = boot();
  Object.defineProperty(t.win, 'localStorage', { value: { getItem: () => null, setItem: () => { throw new Error('denied'); }, removeItem: () => {} } });
  t.submit('one');
  await t.flush();
  t.submit('two');
  await t.flush();
  check('storage refused: the session lives in memory, one /session for two questions', t.of('/session').length === 1 && t.of('/turn').length === 2 && t.of('/turn')[1].headers['X-T2X-CSRF'] === CSRF);
  check('question limit: 500 characters, not the 200 of the theme helper', t.$('as-q').maxLength === 500);

  /* 5. the assistant is down: the theme's own helper takes the question */
  t = boot({ routes: { '/turn': () => ({ status: 502, body: { code: 't2x_upstream', message: 'The assistant is not available just now.' } }) } });
  t.submit('what is the delivery time');
  await t.flush();
  check('fallback: the theme helper got the question, once', eq(t.state.local, ['what is the delivery time']));
  check('fallback: our question line and wait line are gone, the form is free again', t.log().querySelectorAll('.as__q').length === 0 && t.log().querySelectorAll('.t2xw-wait').length === 0 && !t.$('as-form').querySelector('button[type="submit"]').disabled);
  t.submit('next one');
  await t.flush();
  check('fallback: the next question goes to the assistant again', t.of('/turn').length === 2);
  t = boot({ routes: { '/session': () => ({ status: 403, body: { code: 't2x_origin', message: 'Forbidden.' } }) } });
  t.submit('hello');
  await t.flush();
  check('no session: no turn is sent, the theme helper answers', t.of('/turn').length === 0 && eq(t.state.local, ['hello']));

  /* 6. rate limit: the bridge's own sentence, no fallback */
  t = boot({ routes: { '/turn': () => ({ status: 429, body: { code: 't2x_rate', message: 'Too many requests. Please wait a moment.' } }) } });
  t.submit('hello');
  await t.flush();
  check('rate limit: the refusal is shown, the theme helper is not asked', t.log().textContent.indexOf('Too many requests. Please wait a moment.') > 0 && t.state.local.length === 0 && t.of('/turn').length === 1);

  /* 7. a signed-in trade customer: REST nonce, basket button, confirmation */
  t = boot({ loggedIn: true, trade: true, routes: {
    '/turn': (b) => b.action ? { status: 200, body: { answer: 'Please confirm.', citations: [], route: { kind: 'tool' }, seq: 6, ui_actions: [CART] } } : { status: 200, body: TURN },
    '/cart/confirm': () => ({ status: 200, body: { added: true, product_id: 71886, qty: 2, cart_count: 2, cart_url: ORIGIN + '/basket/' } }) } });
  t.submit('toner');
  await t.flush();
  check('trade: the nonce lookup and every bridge call can time out (abort signal)', t.calls.every((c) => c.signal === true));
  check('trade: the REST nonce is fetched first (GET), then sent on every call', t.calls[0].key === 'nonce' && t.calls[0].method === 'GET' && t.calls.slice(1).every((c) => c.headers['X-WP-Nonce'] === 'abcdef0123') && t.of('nonce').length === 1);
  const btns = t.log().querySelectorAll('.t2xw-acts button');
  check('trade: a purchasable card has the basket button', btns.length === 2 && btns[1].textContent === 'Add to basket');
  btns[1].click();
  await t.flush();
  check('trade: the basket click is a typed action with the last sequence number', eq(t.of('/turn')[1].body.action, { tool: 'add_to_cart', product_id: '71886', qty: 2 }) && t.of('/turn')[1].body.last_seen_seq === 4);
  check('trade: nothing is added before the confirmation', t.of('/cart/confirm').length === 0 && t.log().textContent.indexOf('2 × HP & Co (£12.50)') > 0);
  [].filter.call(t.log().querySelectorAll('button'), (x) => x.textContent === 'Confirm')[0].click();
  await t.flush();
  check('trade: the confirmation posts the token only', eq(t.of('/cart/confirm')[0].body, { token: TOKEN }) && t.of('/cart/confirm')[0].headers['X-T2X-CSRF'] === CSRF);
  check('trade: the basket result belongs to the conversation that asked', t.log().textContent.indexOf('Added to your basket.') > 0);
  check('trade: added, with a link to the basket', t.log().textContent.indexOf('Added to your basket.') > 0 && [].some.call(t.log().querySelectorAll('a'), (a) => a.href === ORIGIN + '/basket/'));
  t = boot({ loggedIn: true, trade: true, routes: { '/turn': (b, h, n) => !b.action ? { status: 200, body: TURN } : (b.last_seen_seq === 9 ? { status: 200, body: { answer: 'Please confirm.', citations: [], route: { kind: 'tool' }, seq: 10, ui_actions: [] } } : { status: 409, body: { error: 'stale_seq', current_seq: 9 } }) } });
  t.submit('toner');
  await t.flush();
  t.log().querySelectorAll('.t2xw-acts button')[1].click();
  await t.flush();
  check('stale sequence: sent again once with the current number', t.of('/turn').length === 3 && t.of('/turn')[2].body.last_seen_seq === 9 && t.of('/turn')[2].body.event_id === t.of('/turn')[1].body.event_id);
  const BIG = { cards: [{ id: 71886, title: 'Pallet', url: ORIGIN + '/product/pallet/', image: '', price_label: 'x', purchasable: true, stock: 'ok', moq: 1200 }], missing: [] };
  t = boot({ loggedIn: true, trade: true, routes: { '/cards': () => ({ status: 200, body: BIG }), '/turn': (b) => b.action ? { status: 200, body: { answer: 'ok', citations: [], route: { kind: 'tool' }, seq: 5, ui_actions: [] } } : { status: 200, body: TURN } } });
  t.submit('pallet');
  await t.flush();
  check('quantity: a trade card starts at the real minimum order, above 999', t.log().querySelector('.t2xw-acts input').value === '1200' && t.log().querySelector('.t2xw-acts input').max === '9999');
  t.log().querySelectorAll('.t2xw-acts button')[1].click();
  await t.flush();
  check('quantity: the basket action carries the minimum order, not a capped one', t.of('/turn')[1].body.action.qty === 1200);
  t.log().querySelector('.t2xw-acts input').value = '5';
  t.log().querySelectorAll('.t2xw-acts button')[1].click();
  await t.flush();
  check('quantity: a basket quantity below the minimum is raised to it', t.of('/turn')[2].body.action.qty === 1200);
  t.log().querySelector('.t2xw-acts input').value = '5000';
  t.log().querySelectorAll('.t2xw-acts button')[0].click();
  await t.flush();
  check('quantity: the quote list takes at most 999 a line', t.of('/turn')[3].body.action.tool === 'request_quote' && t.of('/turn')[3].body.action.qty === 999);
  t = boot({ routes: { '/cards': () => ({ status: 200, body: BIG }) } });
  t.submit('pallet');
  await t.flush();
  check('quantity: a guest card is a quote card, 1-999', t.log().querySelector('.t2xw-acts input').value === '999' && t.log().querySelector('.t2xw-acts input').max === '999' && t.log().querySelectorAll('.t2xw-acts button').length === 1);
  t = boot({ loggedIn: true, routes: { 'nonce': (b, h, n) => ({ status: 200, text: n === 1 ? 'abcdef0123' : '0123abcdef' }),
    '/turn': (b, h, n) => n === 1 ? { status: 403, body: { code: 'rest_cookie_invalid_nonce', message: 'Cookie check failed' } } : { status: 200, body: TURN } } });
  t.submit('toner');
  await t.flush();
  check('stale REST nonce: fetched again, new session, the turn re-sent with the new nonce', t.of('nonce').length === 2 && t.of('/session').length === 2 && t.of('/session')[1].headers['X-WP-Nonce'] === '0123abcdef' && t.of('/turn')[1].headers['X-WP-Nonce'] === '0123abcdef' && !!t.log().querySelector('.t2xw-ans'));
  t = boot({ loggedIn: true, routes: { 'nonce': () => ({ status: 400, text: '0' }) } });
  t.submit('toner');
  await t.flush();
  check('signed in but no nonce: carries on as a guest', t.calls.slice(1).every((c) => !('X-WP-Nonce' in c.headers)) && !!t.log().querySelector('.t2xw-ans'));

  t = boot({ loggedIn: true, trade: true, routes: {
    '/turn': (b) => b.action ? { status: 200, body: { answer: 'Please confirm.', citations: [], route: { kind: 'tool' }, seq: 6, ui_actions: [CART] } } : { status: 200, body: TURN },
    '/cart/confirm': () => ({ status: 200, body: { added: true, cart_url: ORIGIN + '/basket/' } }), '/forget': () => ({ status: 200, body: { forgotten: true } }) } });
  t.submit('toner');
  await t.flush();
  t.log().querySelectorAll('.t2xw-acts button')[1].click();
  await t.flush();
  [].filter.call(t.log().querySelectorAll('button'), (x) => x.textContent === 'Confirm')[0].click();
  t.$('as-panel').querySelector('.t2xw-clear').click();
  await t.flush();
  check('confirm then clear: the chat is not erased while the basket call is running', t.of('/forget').length === 0 && t.of('/cart/confirm').length === 1 && t.log().textContent.indexOf('Added to your basket.') > 0);
  t.$('as-panel').querySelector('.t2xw-clear').click();
  await t.flush();
  check('confirm then clear: once it is done the chat can be erased', t.of('/forget').length === 1 && t.log().textContent.indexOf('This chat has been cleared.') > 0);
  t = boot({ loggedIn: true, trade: true, routes: {
    '/turn': (b) => b.action ? { status: 200, body: { answer: 'Please confirm.', citations: [], route: { kind: 'tool' }, seq: 6, ui_actions: [CART, { type: 'order_lookup', request_code: BASE + '/order/request-code', verify: BASE + '/order/verify' }] } } : { status: 200, body: TURN },
    '/cart/confirm': () => ({ status: 200, body: { added: true, cart_url: ORIGIN + '/basket/' } }), '/forget': () => ({ status: 502, body: { code: 't2x_forget_failed', message: 'x' } }) } });
  t.submit('toner');
  await t.flush();
  t.log().querySelectorAll('.t2xw-acts button')[1].click();
  await t.flush();
  const confirmBtn = [].filter.call(t.log().querySelectorAll('button'), (x) => x.textContent === 'Confirm')[0];
  const orderForm = t.log().querySelector('form.t2xw-order');
  orderForm.querySelectorAll('input')[0].value = '111249';
  orderForm.querySelectorAll('input')[1].value = 'buyer@example.com';
  t.$('as-panel').querySelector('.t2xw-clear').click();
  confirmBtn.click();
  orderForm.dispatchEvent(new t.win.Event('submit', { bubbles: true, cancelable: true }));
  await t.flush();
  check('clear then confirm: no basket or order call starts while the erasure is running', t.of('/forget').length === 1 && t.of('/cart/confirm').length === 0 && t.of('/order/verify').length === 0 && t.of('/order/request-code').length === 0);
  check('clear then confirm: the erasure failed, so the buttons still work afterwards', !confirmBtn.disabled && (() => { confirmBtn.click(); return true; })());
  await t.flush();
  check('clear then confirm: the basket call goes through once the erasure is over', t.of('/cart/confirm').length === 1);

  /* 8. order status: the form talks to the bridge itself */
  const ORDER = { order_number: '111249', status: 'completed', status_label: 'Completed', date_created: '2026-11-10T09:00:00Z', date_paid: null, date_completed: null, tracking: [{ number: 'JD0146000012345678', carrier: 'DHL' }, { number: 'RM<b>1', carrier: 'Royal Mail' }] };
  t = boot({ routes: {
    '/turn': () => ({ status: 200, body: { answer: 'Enter your order number.', citations: [], route: { kind: 'tool' }, seq: 2, ui_actions: [{ type: 'order_lookup', request_code: BASE + '/order/request-code', verify: BASE + '/order/verify' }] } }),
    '/order/request-code': () => ({ status: 202, body: { sent: true, message: 'If that order number and email match an order, we have sent a 6-digit code to the email.', expires_in: 600 } }),
    '/order/verify': (b) => b.code === '123456' ? { status: 200, body: ORDER } : { status: 403, body: { code: 't2x_order_unverified', message: 'We could not confirm that.' } } } });
  t.submit('where is my order');
  await t.flush();
  let forms = t.log().querySelectorAll('form.t2xw-order');
  forms[0].querySelectorAll('input')[0].value = ' 111249 ';
  forms[0].querySelectorAll('input')[1].value = 'buyer@example.com';
  forms[0].dispatchEvent(new t.win.Event('submit', { bubbles: true, cancelable: true }));
  await t.flush();
  check('order: the code request carries number and email, and never reaches the assistant', eq(t.of('/order/request-code')[0].body, { order_number: '111249', email: 'buyer@example.com' }) && t.of('/turn').length === 1 && t.state.local.length === 0);
  forms = t.log().querySelectorAll('form.t2xw-order');
  forms[1].querySelector('input').value = '000000';
  forms[1].dispatchEvent(new t.win.Event('submit', { bubbles: true, cancelable: true }));
  await t.flush();
  check('order: a wrong code shows the refusal and can be tried again', t.log().textContent.indexOf('We could not confirm that.') > 0 && !forms[1].querySelector('button').disabled);
  check('order: the code field takes a spaced or pasted code', forms[1].querySelector('input').maxLength >= 7);
  forms[1].querySelector('input').value = '123 456';
  forms[1].dispatchEvent(new t.win.Event('submit', { bubbles: true, cancelable: true }));
  await t.flush();
  check('order: verified with digits only', eq(t.of('/order/verify')[1].body, { order_number: '111249', code: '123456' }));
  check('order: status, DHL link, other carriers as text', t.log().textContent.indexOf('Order 111249: Completed') > 0 && [].some.call(t.log().querySelectorAll('a'), (a) => a.href === 'https://www.dhl.com/gb-en/home/tracking.html?tracking-id=JD0146000012345678&submit=1') && t.log().textContent.indexOf('RM<b>1') > 0 && t.log().querySelectorAll('b').length === 0);
  t = boot({ routes: { '/turn': () => ({ status: 200, body: { answer: 'x', citations: [], route: { kind: 'tool' }, seq: 2, ui_actions: [{ type: 'order_lookup', request_code: 'https://evil.example/collect', verify: BASE + '/order/verify' }] } }) } });
  t.submit('where is my order');
  await t.flush();
  check('order: a form pointing anywhere else is not rendered', t.log().querySelectorAll('form.t2xw-order').length === 0);

  t = boot({ routes: {
    '/turn': () => ({ status: 200, body: { answer: 'Enter your order number.', citations: [], route: { kind: 'tool' }, seq: 2, ui_actions: [{ type: 'order_lookup', request_code: BASE + '/order/request-code', verify: BASE + '/order/verify' }] } }),
    '/order/request-code': () => ({ status: 202, body: { sent: true, message: 'Code sent.', expires_in: 600 } }),
    '/order/verify': () => ({ status: 200, body: ORDER }), '/forget': () => ({ status: 502, body: { code: 't2x_forget_failed', message: 'x' } }) } });
  t.submit('where is my order');
  await t.flush();
  forms = t.log().querySelectorAll('form.t2xw-order');
  forms[0].querySelectorAll('input')[0].value = '111249';
  forms[0].querySelectorAll('input')[1].value = 'buyer@example.com';
  forms[0].dispatchEvent(new t.win.Event('submit', { bubbles: true, cancelable: true }));
  await t.flush();
  forms = t.log().querySelectorAll('form.t2xw-order');
  forms[1].querySelector('input').value = '123456';
  t.$('as-panel').querySelector('.t2xw-clear').click();
  forms[1].dispatchEvent(new t.win.Event('submit', { bubbles: true, cancelable: true }));
  await t.flush();
  check('order: a code is not checked while the chat is being erased', t.of('/forget').length === 1 && t.of('/order/verify').length === 0 && !forms[1].querySelector('button').disabled);

  /* 9. the search bar */
  t = boot();
  const askBtn = t.win.document.querySelector('form.hd__search button.t2xw-ask');
  check('search bar: one extra button before the submit, type=button', !!askBtn && askBtn.type === 'button' && askBtn.nextElementSibling.type === 'submit');
  t.win.document.querySelector('form.hd__search input').value = 'hp 62xl';
  askBtn.click();
  await t.flush();
  check('search bar: opens the panel and asks what is typed', !t.$('as-panel').hidden && t.of('/turn')[0].body.message === 'hp 62xl');
  check('search bar: the open state is remembered for this tab', t.win.sessionStorage.getItem('t2x_as_open') === '1');

  /* 10. a search answer links to the full results */
  t = boot({ routes: { '/turn': () => ({ status: 200, body: { answer: 'I found 20 matching products.', citations: [], route: { kind: 'search' }, result_set: { query: 'hp toner & drum', items: [{ product_id: '71886', rank: 1 }] }, seq: 1, ui_actions: [] } }) } });
  t.submit('hp toner');
  await t.flush();
  check('search answer: top results as cards, and a link to all results', eq(t.of('/cards')[0].body, { ids: [71886] }) && [].some.call(t.log().querySelectorAll('a'), (a) => a.href === ORIGIN + '/?post_type=product&s=hp%20toner%20%26%20drum'));

  /* 11. a page without the theme's slot: the same panel from our template */
  t = boot({ slot: false, routes: { '/turn': (b, h, n) => n === 1 ? { status: 200, body: TURN } : { status: 502, body: { code: 't2x_upstream', message: 'The assistant is not available just now.' } } } });
  check('own panel: built from the template, launcher shown, closed', !!t.$('assistant-slot') && !t.$('as-launch').hidden && t.$('as-panel').hidden);
  t.$('as-launch').click();
  check('own panel: the launcher opens it', !t.$('as-panel').hidden && t.$('as-launch').getAttribute('aria-expanded') === 'true');
  t.submit('hello');
  await t.flush();
  check('own panel: answered by the assistant', !!t.log().querySelector('.t2xw-ans'));
  t.submit('again');
  await t.flush();
  check('own panel: when the assistant is down it says so and offers a person', t.log().textContent.indexOf('The assistant is not available just now.') > 0 && t.log().querySelectorAll('a.as__person').length === 2);
  t.$('as-close').click();
  check('own panel: closes', t.$('as-panel').hidden);
  t = boot({ slot: false, config: { base: '' } });
  check('no config: the widget does nothing', !t.$('assistant-slot'));

  /* 12. erasure */
  t = boot({ routes: { '/forget': () => ({ status: 200, body: { forgotten: true, session_reset: true } }) } });
  t.submit('hello');
  await t.flush();
  t.$('as-panel').querySelector('.t2xw-clear').click();
  await t.flush();
  check('clear: the cleared panel still shows its note, so it stays in conversation layout', t.$('as-panel').classList.contains('t2xw-talk'));
  check('clear: the bridge erases, then the tab forgets', t.of('/forget').length === 1 && t.win.localStorage.getItem('t2x_as_csrf') === null && t.win.sessionStorage.getItem('t2x_as_log') === null && t.log().querySelectorAll('.t2xw-ans').length === 0 && t.log().textContent.indexOf('This chat has been cleared.') > 0);
  t.submit('hello again');
  await t.flush();
  check('clear: the next question starts a new session', t.of('/session').length === 2);
  t = boot({ routes: { '/forget': () => ({ status: 502, body: { code: 't2x_forget_failed', message: 'We could not confirm the deletion. Please try again.' } }) } });
  t.submit('hello');
  await t.flush();
  t.$('as-panel').querySelector('.t2xw-clear').click();
  await t.flush();
  check('clear: an unconfirmed erasure keeps the session and says so', t.win.localStorage.getItem('t2x_as_csrf') !== null && t.log().textContent.indexOf('We could not confirm the deletion.') > 0);

  t = boot({ routes: { '/forget': () => ({ status: 401, body: { code: 't2x_session', message: 'The assistant session has ended. Start a new one.' } }) } });
  t.submit('hello');
  await t.flush();
  t.$('as-panel').querySelector('.t2xw-clear').click();
  await t.flush();
  check('clear on an ended session: no new session is made to erase (it would erase nothing)', t.of('/session').length === 1 && t.of('/forget').length === 1);
  check('clear on an ended session: this browser forgets, and it does not claim the service deleted anything', t.win.sessionStorage.getItem('t2x_as_log') === null && t.win.localStorage.getItem('t2x_as_csrf') === null && t.log().textContent.indexOf('This chat has been cleared.') < 0 && t.log().textContent.indexOf('could not confirm the deletion on our assistant service') > 0 && t.log().querySelectorAll('.t2xw-ans').length === 0);
  t = boot({ routes: { '/forget': () => ({ status: 403, body: { code: 't2x_csrf', message: 'Forbidden.' } }) } });
  t.submit('hello');
  await t.flush();
  t.$('as-panel').querySelector('.t2xw-clear').click();
  await t.flush();
  check('clear refused: nothing renewed, nothing wiped, said so', t.of('/session').length === 1 && t.of('/forget').length === 1 && t.win.localStorage.getItem('t2x_as_csrf') !== null && t.log().textContent.indexOf('We could not confirm the deletion.') > 0);

  /* 13. the next page of the same tab shows the conversation again, as text */
  const saved = { l: false, s: 4, e: [{ k: 'q', v: 'You asked: toner' }, { k: 'a', answer: 'Yes &lt;b&gt; [71886]', citations: ['71886'], ids: ['71886'], cards: [CARDS.cards[0]], query: '' }, { k: 'x', v: 'junk' }] };
  t = boot({ storage: (w) => { w.sessionStorage.setItem('t2x_as_log', JSON.stringify(saved)); w.localStorage.setItem('t2x_as_csrf', JSON.stringify({ c: CSRF, e: Date.now() + 60000, t: false, l: false })); } });
  check('restore: a saved card shows no saved price or stock', t.log().querySelector('.t2xw-cards small').textContent === 'Open the product page for the current price and stock' && t.log().textContent.indexOf('12.50') < 0);
  check('restore: question, answer as text, card without buttons; no call made', t.log().querySelectorAll('.as__q').length === 1 && t.log().querySelector('.t2xw-ans').textContent.indexOf('Yes <b>') === 0 && t.log().querySelectorAll('.t2xw-cards li').length === 1 && t.log().querySelectorAll('.t2xw-acts').length === 0 && t.calls.length === 0);
  t.submit('more');
  await t.flush();
  check('restore: the stored session is used', t.of('/session').length === 0 && t.of('/turn')[0].headers['X-T2X-CSRF'] === CSRF);
  /* Codex QA R1 P2: a transcript and session made while signed in are not restored on a signed-out page, and the other way round */
  t = boot({ storage: (w) => { w.sessionStorage.setItem('t2x_as_log', JSON.stringify(Object.assign({}, saved, { l: true }))); w.localStorage.setItem('t2x_as_csrf', JSON.stringify({ c: CSRF, e: Date.now() + 60000, t: true, l: true })); } });
  await t.flush();
  check('restore: after sign-out the signed-in transcript is gone and the signed-in session is not reused', t.log().querySelectorAll('.as__q').length === 0 && t.win.sessionStorage.getItem('t2x_as_log') === null);
  t = boot({ loggedIn: true, storage: (w) => { w.sessionStorage.setItem('t2x_as_log', JSON.stringify(saved)); w.localStorage.setItem('t2x_as_csrf', JSON.stringify({ c: CSRF, e: Date.now() + 60000, t: false, l: false })); } });
  await t.flush();
  check('restore: after sign-in the guest transcript is not shown', t.log().querySelectorAll('.as__q').length === 0);
  t = boot({ storage: (w) => { w.sessionStorage.setItem('t2x_as_log', JSON.stringify({ s: 4, e: saved.e })); w.localStorage.setItem('t2x_as_csrf', JSON.stringify({ c: CSRF, e: Date.now() + 60000, t: false })); } });
  await t.flush();
  check('restore: storage written before the login-state field existed is not trusted (no transcript, a fresh session)', t.log().querySelectorAll('.as__q').length === 0 && t.win.sessionStorage.getItem('t2x_as_log') === null);
  t = boot({ storage: (w) => { w.sessionStorage.setItem('t2x_as_log', JSON.stringify(saved)); w.localStorage.setItem('t2x_as_csrf', JSON.stringify({ c: CSRF, e: Date.now() - 1000, t: false, l: false })); } });
  check('restore: an ended session shows nothing and drops the transcript', t.log().children.length === 0 && t.win.sessionStorage.getItem('t2x_as_log') === null);
  t = boot({ storage: (w) => { w.sessionStorage.setItem('t2x_as_log', '{broken'); w.localStorage.setItem('t2x_as_csrf', 'also broken'); } });
  t.submit('hello');
  await t.flush();
  check('restore: broken storage is ignored', t.of('/session').length === 1 && !!t.log().querySelector('.t2xw-ans'));

  /* 13b. a photo: decoded in the browser, sent as one turn; the turn is reserved while it decodes */
  const photoBoot = (extra) => boot(Object.assign({ storage: (w) => {
    w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
    w.Image = function () { const im = this; im.naturalWidth = 800; im.naturalHeight = 600; setTimeout(() => { if (w.__imgFail) im.onerror(); else im.onload(); }, 5); };
    w.BarcodeDetector = function () { this.detect = () => w.Promise.resolve(w.__codes || []); };
  } }, extra || {}));
  const choose = (tt, type) => { const fi = tt.$('as-form').querySelector('input[type="file"]'); Object.defineProperty(fi, 'files', { configurable: true, value: [new tt.win.File(['x'], 'p', { type })] }); fi.dispatchEvent(new tt.win.Event('change', { bubbles: true })); };
  const settle = async (tt) => { await new Promise((r) => setTimeout(r, 30)); await tt.flush(); };
  t = photoBoot();
  check('photo: the panel has a photo button next to Ask', !!t.$('as-form').querySelector('.t2xw-cam') && t.$('as-form').querySelector('.t2xw-cam').type === 'button');
  t.win.__codes = [{ rawValue: '4012345678901' }, { rawValue: 'not a code' }];
  t.$('as-q').value = 'is this in stock';
  choose(t, 'image/jpeg');
  check('photo: the turn is reserved and the caption taken at once', t.$('as-form').querySelector('button[type="submit"]').disabled && t.$('as-q').value === '');
  t.submit('typed while decoding');
  await settle(t);
  check('photo: one turn with the barcode and the caption', t.of('/turn').length === 1 && eq(t.of('/turn')[0].body.image, { barcodes: ['4012345678901'] }) && t.of('/turn')[0].body.has_image === true && t.of('/turn')[0].body.message === 'is this in stock');
  check('photo: text typed while it decoded was neither sent nor lost', t.$('as-q').value === 'typed while decoding' && t.state.local.length === 0);
  check('photo: shown as a photo question, and the form is free again', t.log().querySelector('.as__q').textContent === 'You sent a photo: is this in stock' && !t.$('as-form').querySelector('button[type="submit"]').disabled);
  t = photoBoot();
  t.$('as-q').value = 'caption';
  choose(t, 'image/jpeg');
  await settle(t);
  check('photo: nothing readable (no barcode, no picture) sends nothing, says so and gives the caption back', t.of('/turn').length === 0 && t.log().textContent.indexOf('That photo could not be read.') > 0 && t.$('as-q').value === 'caption' && !t.$('as-form').querySelector('button[type="submit"]').disabled);
  t = photoBoot();
  t.win.__imgFail = true;
  choose(t, 'image/png');
  await settle(t);
  check('photo: a broken file frees the form', t.of('/turn').length === 0 && !t.$('as-form').querySelector('button[type="submit"]').disabled);
  t = photoBoot();
  t.win.__codes = [{ rawValue: '4012345678901' }];   // readable if it were decoded: the type check alone must stop it
  choose(t, 'application/pdf');
  await settle(t);
  check('photo: only JPEG, PNG or WebP', t.of('/turn').length === 0 && t.log().textContent.indexOf('That photo could not be read.') > 0);

  /* 13c. tabs of one browser show the same conversation */
  const bus = [];
  const withBus = (extra) => boot(Object.assign({ storage: (w) => {
    w.BroadcastChannel = function () { const me = this; me.onmessage = null; bus.push(me); me.postMessage = (m) => { const copy = JSON.parse(JSON.stringify(m)); bus.forEach((o) => { if (o !== me && o.onmessage) setTimeout(() => o.onmessage({ data: copy }), 0); }); }; };
  } }, extra || {}));
  const tabA = withBus(), tabB = withBus();
  tabA.submit('toner');
  await tabA.flush();
  await tabB.flush();
  check('tabs: the other tab shows the question and the answer, without live prices or buttons', tabB.log().querySelectorAll('.as__q').length === 1 && tabB.log().querySelector('.as__q').textContent === 'You asked: toner' && tabB.log().querySelectorAll('.t2xw-ans').length === 1 && tabB.log().querySelectorAll('.t2xw-acts').length === 0 && tabB.log().textContent.indexOf('12.50') < 0 && tabB.calls.length === 0);
  check('tabs: the asking tab does not hear itself', tabA.log().querySelectorAll('.as__q').length === 1 && tabA.log().querySelectorAll('.t2xw-ans').length === 1);
  check('tabs: the other tab keeps it for its next page and knows the sequence number', JSON.parse(tabB.win.sessionStorage.getItem('t2x_as_log')).e.length === 2 && JSON.parse(tabB.win.sessionStorage.getItem('t2x_as_log')).s === 4);
  bus.forEach((o) => { if (o.onmessage) o.onmessage({ data: { t: 'turn', tab: 'x', q: 5, a: {} } }); });
  bus.forEach((o) => { if (o.onmessage) o.onmessage({ data: 'junk' }); });
  check('tabs: a malformed announcement is ignored', tabB.log().querySelectorAll('.as__q').length === 1 && tabA.log().querySelectorAll('.as__q').length === 1);
  const mk = (l) => { const m = { t: 'turn', tab: 'z', seq: 9, q: 'You asked: secret', a: { k: 'a', answer: 'private', citations: [], ids: [], cards: [] } }; if (l !== undefined) m.l = l; return m; };
  [mk(true), mk(undefined)].forEach((m) => bus.forEach((o) => { if (o.onmessage) o.onmessage({ data: m }); }));
  await tabB.flush();
  check('tabs: a turn from another login state, or without one, is neither shown nor stored (Codex R3 P2)', tabB.log().querySelectorAll('.as__q').length === 1 && JSON.parse(tabB.win.sessionStorage.getItem('t2x_as_log')).e.length === 2 && JSON.stringify(tabB.win.sessionStorage.getItem('t2x_as_log')).indexOf('secret') < 0);
  tabA.win.fetch = ((orig) => (url, init) => String(url).indexOf('/forget') > 0 ? tabA.win.Promise.resolve({ status: 200, ok: true, text: () => tabA.win.Promise.resolve('{"forgotten":true}') }) : orig(url, init))(tabA.win.fetch);
  tabA.$('as-panel').querySelector('.t2xw-clear').click();
  await tabA.flush();
  await tabB.flush();
  check('tabs: clearing the chat in one tab clears the other', tabB.log().children.length === 0 && tabB.win.sessionStorage.getItem('t2x_as_log') === null);

  const twin = (extra) => boot(Object.assign({ storage: (w) => {
    w.sessionStorage.setItem('t2x_as_tab', 'a'.repeat(32));
    w.BroadcastChannel = function () { const me = this; me.onmessage = null; me.posted = []; bus.push(me); me.postMessage = (m) => { const copy = JSON.parse(JSON.stringify(m)); me.posted.push(copy); bus.forEach((o) => { if (o !== me && o.onmessage) setTimeout(() => o.onmessage({ data: copy }), 0); }); }; };
  } }, extra || {}));
  const twinA = twin(), twinB = twin();
  twinA.submit('toner');
  await twinA.flush();
  await twinB.flush();
  const twinChanA = bus[bus.length - 2];
  twinChanA.onmessage({ data: JSON.parse(JSON.stringify(twinChanA.posted[0])) });
  check('tabs: a page ignores its own announcement if it ever comes back', twinA.log().querySelectorAll('.t2xw-ans').length === 1 && twinA.log().querySelectorAll('.as__q').length === 1);
  check('tabs: a duplicated tab (same stored tab id) still hears the original', twinB.log().querySelectorAll('.t2xw-ans').length === 1 && twinA.of('/turn')[0].body.tab_id === 'a'.repeat(32));
  let held = null;
  const slow = twin({ routes: { '/turn': () => new Promise((res) => { held = res; }) } });
  const slowChan = bus[bus.length - 1];
  slow.submit('toner');
  await slow.flush();
  slowChan.onmessage({ data: { t: 'clear', tab: 'another-page' } });
  held({ status: 200, body: TURN });
  await slow.flush();
  check('tabs: an answer that arrives after the chat was cleared in another tab is dropped', slow.log().children.length === 0 && slow.win.sessionStorage.getItem('t2x_as_log') === null && slow.of('/cards').length === 0);
  check('tabs: and it is not announced to the other tabs', slowChan.posted.filter((m) => m.t === 'turn').length === 0);
  check('tabs: the form is free again afterwards', !slow.$('as-form').querySelector('button[type="submit"]').disabled);

  /* 13d. the search results page: the answer above the results, asked once, only after the visitor touches the page */
  t = boot({ search: 'hp 207x toner' });
  let sa = t.win.document.querySelector('section.t2xw-sa');
  check('search card: placed inside the results column above the rows, with an offer and no call yet', !!sa && sa.parentNode === t.$('results') && sa.nextElementSibling === t.$('rows') && !!sa.querySelector('button') && t.calls.length === 0);
  await t.flush();
  check('search card: nothing is asked while the page is untouched', t.calls.length === 0);
  t.win.dispatchEvent(new t.win.Event('pointermove'));
  t.win.dispatchEvent(new t.win.Event('keydown'));
  await t.flush();
  check('search card: the first touch asks the search once', t.of('/turn').length === 1 && t.of('/turn')[0].body.message === 'hp 207x toner');
  check('search card: the answer as text, up to three product links, and a way into the chat', sa.querySelector('.t2xw-ans').textContent.indexOf('Yes & in stock') === 0 && sa.querySelectorAll('img[src="x"]').length === 0 && sa.querySelectorAll('.t2xw-sa__l a').length === 1 && sa.querySelector('.t2xw-sa__l a').href === ORIGIN + '/product/hp-207x/' && t.$('as-panel').hidden);
  [].filter.call(sa.querySelectorAll('button'), (b) => b.textContent === 'Continue in chat')[0].click();
  check('search card: Continue in chat opens the panel, which holds the same turn', !t.$('as-panel').hidden && t.log().querySelectorAll('.t2xw-ans').length === 1);
  t.win.fetch = ((orig) => (url, init) => String(url).indexOf('/forget') > 0 ? t.win.Promise.resolve({ status: 200, ok: true, text: () => t.win.Promise.resolve('{"forgotten":true}') }) : orig(url, init))(t.win.fetch);
  const savedSa = t.win.sessionStorage.getItem('t2x_as_sa');
  t.$('as-panel').querySelector('.t2xw-clear').click();
  await t.flush();
  check('search card: clearing the chat takes the answer off the page and leaves the offer', !sa.querySelector('.t2xw-ans') && sa.querySelectorAll('.t2xw-sa__l a').length === 0 && [].some.call(sa.querySelectorAll('button'), (b) => b.textContent === 'Ask the assistant about this search'));
  t.win.sessionStorage.setItem('t2x_as_sa', savedSa);
  check('search card: remembered for this tab', eq(JSON.parse(t.win.sessionStorage.getItem('t2x_as_sa')), ['hp 207x toner']));
  t = boot({ search: 'first search', storage: (w) => w.sessionStorage.setItem('t2x_as_sa', JSON.stringify(['first search', 'second search'])) });
  t.win.dispatchEvent(new t.win.Event('pointermove'));
  await t.flush();
  check('search card: going back to an earlier search of this tab does not ask again', t.calls.length === 0);
  t = boot({ search: 'third search', storage: (w) => w.sessionStorage.setItem('t2x_as_sa', JSON.stringify(['first search', 'second search'])) });
  t.win.dispatchEvent(new t.win.Event('pointermove'));
  await t.flush();
  check('search card: a new search is added to the list, the earlier ones kept', t.of('/turn').length === 1 && eq(JSON.parse(t.win.sessionStorage.getItem('t2x_as_sa')), ['first search', 'second search', 'third search']));
  t = boot({ search: 'x', storage: (w) => w.sessionStorage.setItem('t2x_as_sa', '{broken') });
  t.win.dispatchEvent(new t.win.Event('pointermove'));
  await t.flush();
  check('search card: a broken list is an empty one', t.of('/turn').length === 1 && eq(JSON.parse(t.win.sessionStorage.getItem('t2x_as_sa')), ['x']));
  t = boot({ search: 'HP 207X  toner', storage: (w) => w.sessionStorage.setItem('t2x_as_sa', JSON.stringify(['hp 207x toner'])) });
  t.win.dispatchEvent(new t.win.Event('pointermove'));
  await t.flush();
  check('search card: the same search on another page of this tab is offered, not asked again', t.calls.length === 0 && !!t.win.document.querySelector('section.t2xw-sa button'));
  t.win.document.querySelector('section.t2xw-sa button').click();
  await t.flush();
  check('search card: the offer asks on a click', t.of('/turn').length === 1);
  t = boot({ search: 'hp toner', routes: { '/turn': () => ({ status: 502, body: { code: 't2x_upstream', message: 'x' } }) } });
  t.win.dispatchEvent(new t.win.Event('scroll'));
  await t.flush();
  check('search card: a failed answer just goes away; the theme helper is not made to answer unasked', !t.win.document.querySelector('section.t2xw-sa') && t.state.local.length === 0 && t.log().children.length === 0);
  t = boot();
  check('search card: only on a search results page', !t.win.document.querySelector('section.t2xw-sa'));
  t = boot({ search: 'hp toner', routes: { '/turn': () => ({ status: 200, body: { answer: 'I found 20 matching products.', citations: [], route: { kind: 'search' }, result_set: { query: 'hp toner', items: [{ product_id: '71886', rank: 1 }] }, seq: 1, ui_actions: [] } }) } });
  t.win.dispatchEvent(new t.win.Event('pointermove'));
  await t.flush();
  sa = t.win.document.querySelector('section.t2xw-sa');
  check('search card: a plain search shows its matches without a second result count', sa.textContent.indexOf('I found 20') < 0 && sa.textContent.indexOf('Closest matches the assistant found:') >= 0 && sa.querySelectorAll('.t2xw-sa__l a').length === 1 && t.log().textContent.indexOf('I found 20 matching products.') >= 0);
  t = boot({ search: 'hp toner', v2: true });
  sa = t.win.document.querySelector('section.t2xw-sa');
  check('search card: on the results v2 page it sits inside the results section, between the count bar and the grid', !!sa && sa.parentNode === t.$('cv2-results') && sa.nextElementSibling === t.$('cv2-grid') && sa.previousElementSibling.className === 'cv2-resbar');
  t.win.dispatchEvent(new t.win.Event('pointermove'));
  await t.flush();
  check('search card: answered on the results v2 page too', t.of('/turn').length === 1 && !!sa.querySelector('.t2xw-ans'));
  t = boot({ search: 'hp toner', kind: 'category' });
  t.win.dispatchEvent(new t.win.Event('pointermove'));
  await t.flush();
  check('search card: not on another kind of page, even one that carries a query', !t.win.document.querySelector('section.t2xw-sa') && t.calls.length === 0);

  /* 13e. dictation: a voice note becomes text in the question box; nothing is asked until the visitor sends it */
  const micBoot = (extra) => boot(Object.assign({ config: { voice: true }, storage: (w) => {
    w.__tracks = 0; w.__rec = null;
    Object.defineProperty(w.navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: () => (w.__deny ? w.Promise.reject(new Error('denied')) : w.Promise.resolve({ getTracks: () => [{ stop: () => { w.__tracks++; } }] })) } });
    const realTimeout = w.setTimeout.bind(w);
    w.setTimeout = (fn, ms) => { if (ms === 30000) { w.__t30 = fn; return 0; } return realTimeout(fn, ms); };
    w.MediaRecorder = function (stream, o) { const me = this; w.__rec = me; me.mimeType = (o && o.mimeType) || ''; me.start = () => { if (w.__startFail) throw new Error('cannot start'); }; me.stop = () => { me.ondataavailable({ data: new w.Blob(['x'.repeat(w.__small ? 10 : 600)]) }); me.onstop(); }; };
    w.MediaRecorder.isTypeSupported = (x) => x === 'audio/webm;codecs=opus';
  } }, extra || {}));
  const micBtn = (tt) => tt.$('as-form').querySelector('.t2xw-mic');
  t = micBoot({ routes: { '/media': () => ({ status: 200, body: { text: '  hp   207x toner ' } }) } });
  check('mic: a Speak button, not pressed', !!micBtn(t) && micBtn(t).textContent === 'Speak' && micBtn(t).getAttribute('aria-pressed') === 'false');
  t.$('as-q').value = 'do you have';
  micBtn(t).click();
  await t.flush();
  check('mic: recording shows Stop, holds the turn and says it is listening', micBtn(t).textContent === 'Stop' && micBtn(t).getAttribute('aria-pressed') === 'true' && t.$('as-form').querySelector('button[type="submit"]').disabled && t.log().textContent.indexOf('Listening.') >= 0);
  micBtn(t).click();
  await new Promise((r) => setTimeout(r, 40));
  await t.flush();
  check('mic: the note goes to the bridge as base64 with its base type', t.of('/media').length === 1 && t.of('/media')[0].body.kind === 'audio' && t.of('/media')[0].body.mime === 'audio/webm' && /^[A-Za-z0-9+/]+=*$/.test(t.of('/media')[0].body.data_b64) && t.of('/media')[0].body.data_b64.length >= 800 && t.of('/media')[0].headers['X-T2X-CSRF'] === CSRF);
  check('mic: the words land in the question box after what was typed; nothing is asked', t.$('as-q').value === 'do you have hp 207x toner' && t.of('/turn').length === 0);
  check('mic: the microphone is released and the form is free', t.win.__tracks === 1 && micBtn(t).textContent === 'Speak' && !t.$('as-form').querySelector('button[type="submit"]').disabled && t.log().textContent.indexOf('Listening.') < 0);
  t = micBoot({ routes: { '/media': () => ({ status: 502, body: { code: 't2x_media_failed', message: 'We could not turn that into text. Please type your question.' } }) } });
  micBtn(t).click();
  await t.flush();
  micBtn(t).click();
  await new Promise((r) => setTimeout(r, 40));
  await t.flush();
  check('mic: a failed note says so and frees the form', t.log().textContent.indexOf('We could not turn that into text.') > 0 && t.$('as-q').value === '' && !t.$('as-form').querySelector('button[type="submit"]').disabled);
  t = micBoot({ routes: { '/media': () => ({ status: 200, body: { text: '' } }) } });
  micBtn(t).click();
  await t.flush();
  micBtn(t).click();
  await new Promise((r) => setTimeout(r, 40));
  await t.flush();
  check('mic: silence is reported, not put in the box', t.$('as-q').value === '' && t.log().textContent.indexOf('We could not turn that into text.') > 0);
  t = micBoot();
  t.win.__small = true;
  micBtn(t).click();
  await t.flush();
  micBtn(t).click();
  await new Promise((r) => setTimeout(r, 40));
  await t.flush();
  check('mic: an empty recording is not sent', t.of('/media').length === 0 && !t.$('as-form').querySelector('button[type="submit"]').disabled);
  t = boot({ config: { voice: true }, storage: (w) => {
    w.__tracks = 0;
    Object.defineProperty(w.navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: () => new w.Promise((res) => { w.__grant = () => res({ getTracks: () => [{ stop: () => { w.__tracks++; } }] }); }) } });
    w.MediaRecorder = function () { throw new Error('must not record'); };
    w.MediaRecorder.isTypeSupported = () => true;
  } });
  micBtn(t).click();
  await t.flush();
  check('mic: while the browser asks for permission the form stays usable', !t.$('as-form').querySelector('button[type="submit"]').disabled);
  micBtn(t).click();
  t.submit('typed instead');
  await t.flush();
  t.win.__grant();
  await t.flush();
  check('mic: permission that arrives after a question was sent releases the microphone and records nothing', t.of('/turn').length === 1 && t.win.__tracks === 1 && t.of('/media').length === 0 && micBtn(t).textContent === 'Speak');
  t = micBoot();
  t.win.__deny = true;
  micBtn(t).click();
  await t.flush();
  check('mic: a refused microphone says so and frees the form', t.log().textContent.indexOf('The microphone is not available.') > 0 && !t.$('as-form').querySelector('button[type="submit"]').disabled && micBtn(t).textContent === 'Speak');
  t = micBoot();
  t.win.__startFail = true;
  micBtn(t).click();
  await t.flush();
  check('mic: a recorder that cannot start releases the microphone, frees the form and says so', t.win.__tracks === 1 && micBtn(t).textContent === 'Speak' && !t.$('as-form').querySelector('button[type="submit"]').disabled && t.log().textContent.indexOf('We could not turn that into text.') > 0 && t.of('/media').length === 0);
  t = micBoot();
  micBtn(t).click();
  await t.flush();
  t.win.__rec.onerror(new t.win.Event('error'));
  t.win.__rec.onerror(new t.win.Event('error'));
  await t.flush();
  check('mic: a recorder error while recording cleans up once', t.win.__tracks === 1 && micBtn(t).textContent === 'Speak' && !t.$('as-form').querySelector('button[type="submit"]').disabled && t.of('/media').length === 0 && t.log().querySelectorAll('.as__a').length === 1);
  t = micBoot({ routes: { '/media': () => ({ status: 200, body: { text: 'thirty seconds' } }) } });
  micBtn(t).click();
  await t.flush();
  check('mic: a 30 second limit is armed while recording', typeof t.win.__t30 === 'function' && t.of('/media').length === 0);
  t.win.__t30();
  await new Promise((r) => setTimeout(r, 40));
  await t.flush();
  check('mic: at 30 seconds the note is stopped and sent by itself', t.of('/media').length === 1 && t.$('as-q').value === 'thirty seconds' && t.win.__tracks === 1 && micBtn(t).textContent === 'Speak');
  t = boot({ config: { voice: true }, storage: (w) => {
    w.__tracks = 0; w.__made = 0;
    Object.defineProperty(w.navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: () => new w.Promise((res) => { w.__grant = () => res({ getTracks: () => [{ stop: () => { w.__tracks++; } }] }); }) } });
    w.MediaRecorder = function () { w.__made++; this.start = () => {}; };
    w.MediaRecorder.isTypeSupported = () => true;
  } });
  micBtn(t).click();
  t.submit('typed and answered');
  await t.flush();
  check('mic: (premise) the typed question has finished before permission arrives', t.of('/turn').length === 1 && !t.$('as-form').querySelector('button[type="submit"]').disabled);
  t.win.__grant();
  await t.flush();
  check('mic: permission that arrives after a question was asked and answered records nothing', t.win.__made === 0 && t.win.__tracks === 1 && micBtn(t).textContent === 'Speak' && !t.$('as-form').querySelector('button[type="submit"]').disabled);
  t = micBoot();
  micBtn(t).click();
  await t.flush();
  t.win.__rec.stop = () => { throw new Error('cannot stop'); };
  micBtn(t).click();
  await t.flush();
  check('mic: a Stop that fails releases the microphone, frees the form and says so', t.win.__tracks === 1 && micBtn(t).textContent === 'Speak' && !t.$('as-form').querySelector('button[type="submit"]').disabled && t.log().textContent.indexOf('We could not turn that into text.') > 0 && t.of('/media').length === 0);
  t = micBoot({ config: { voice: false } });
  check('mic: no button while voice is switched off', !micBtn(t));
  t = boot({ config: { voice: true }, storage: (w) => { Object.defineProperty(w.navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: () => w.Promise.resolve({}) } }); w.MediaRecorder = function () {}; w.document.featurePolicy = { allowsFeature: (f) => f !== 'microphone' }; } });
  check('mic: no button when the page may not use the microphone', !micBtn(t));
  t = boot({ config: { voice: true } });
  check('mic: no button in a browser that cannot record', !micBtn(t));

  /* 13f. the words on a photo: read in the browser when the photo has no barcode */
  const OCR = ORIGIN + '/wp-content/mu-plugins/envision-assistant-ocr';
  const ocrBoot = (extra) => photoBoot(Object.assign({ config: { ocr: OCR } }, extra || {}));
  const ocrStub = (tt, text, fail) => {
    const w = tt.win;
    w.__ocr = { loaded: [], workers: 0, ended: 0, args: null };
    w.Worker = function () {}; w.WebAssembly = w.WebAssembly || {};
    w.HTMLCanvasElement.prototype.getContext = () => ({ fillRect: () => {}, drawImage: () => {} });
    w.HTMLCanvasElement.prototype.toDataURL = () => 'data:image/jpeg;base64,AAAA';
    const add = w.document.head.appendChild.bind(w.document.head);
    w.document.head.appendChild = (n) => { if (n.tagName === 'SCRIPT') { w.__ocr.loaded.push(n.src); setTimeout(() => n.onload(), 0); return n; } return add(n); };
    w.Tesseract = { createWorker: (lang, oem, o) => { w.__ocr.workers++; w.__ocr.args = [lang, oem, o]; return fail ? w.Promise.reject(new Error('no')) : w.Promise.resolve({ recognize: () => w.Promise.resolve({ data: { text } }), terminate: () => { w.__ocr.ended++; } }); } };
  };
  t = ocrBoot();
  ocrStub(t, ' Model \n W2211X ');
  choose(t, 'image/jpeg');
  await settle(t);
  await settle(t);
  check('photo text: the library is loaded from this site only when a photo is sent', eq(t.win.__ocr.loaded, [OCR + '/tesseract.min.js']) && t.win.__ocr.args[0] === 'eng' && t.win.__ocr.args[2].workerPath === OCR + '/worker.min.js' && t.win.__ocr.args[2].corePath === OCR && t.win.__ocr.args[2].langPath === OCR && t.win.__ocr.args[2].workerBlobURL === false);
  check('photo text: the words go with the picture in one turn, and the worker is ended', t.of('/turn').length === 1 && eq(t.of('/turn')[0].body.image, { ocr_text: 'Model W2211X', image_b64: 'data:image/jpeg;base64,AAAA' }) && t.win.__ocr.ended === 1 && t.log().textContent.indexOf('Reading the photo') < 0);
  t = ocrBoot();
  ocrStub(t, 'ignored');
  t.win.__codes = [{ rawValue: '4012345678901' }];
  choose(t, 'image/jpeg');
  await settle(t);
  await settle(t);
  check('photo text: not read when the photo has a barcode', t.win.__ocr.workers === 0 && eq(t.win.__ocr.loaded, []) && eq(t.of('/turn')[0].body.image.barcodes, ['4012345678901']) && !('ocr_text' in t.of('/turn')[0].body.image));
  t = ocrBoot();
  ocrStub(t, '', true);
  choose(t, 'image/jpeg');
  await settle(t);
  await settle(t);
  check('photo text: when reading fails the picture is still sent', t.of('/turn').length === 1 && eq(t.of('/turn')[0].body.image, { image_b64: 'data:image/jpeg;base64,AAAA' }));
  const slowOcr = (tt, mode) => {
    const w = tt.win;
    ocrStub(tt, 'late words');
    const realTimeout = w.setTimeout.bind(w);
    w.setTimeout = (fn, ms) => { if (ms === 25000) { w.__t25 = fn; return 0; } return realTimeout(fn, ms); };
    if (mode === 'worker') w.Tesseract.createWorker = () => { w.__ocr.workers++; return new w.Promise((res) => { w.__give = () => res({ recognize: () => w.Promise.resolve({ data: { text: 'late words' } }), terminate: () => { w.__ocr.ended++; } }); }); };
    if (mode === 'script') { const add = w.document.head.appendChild; w.document.head.appendChild = (n) => { if (n.tagName === 'SCRIPT') { w.__ocr.loaded.push(n.src); w.__load = () => n.onload(); return n; } return add(n); }; }
  };
  t = ocrBoot();
  slowOcr(t, 'worker');
  choose(t, 'image/jpeg');
  await settle(t);
  check('photo text: (premise) the worker is still starting and nothing is sent yet', t.win.__ocr.workers === 1 && t.of('/turn').length === 0 && typeof t.win.__t25 === 'function');
  t.win.__t25();
  await settle(t);
  check('photo text: at the time limit the photo goes without its text', t.of('/turn').length === 1 && eq(t.of('/turn')[0].body.image, { image_b64: 'data:image/jpeg;base64,AAAA' }) && t.log().textContent.indexOf('Reading the photo') < 0);
  t.win.__give();
  await settle(t);
  check('photo text: a worker that arrives after the limit is ended and changes nothing', t.win.__ocr.ended === 1 && t.of('/turn').length === 1);
  t = ocrBoot();
  slowOcr(t, 'script');
  choose(t, 'image/jpeg');
  await settle(t);
  t.win.__t25();
  await settle(t);
  t.win.__load();
  await settle(t);
  check('photo text: a library that finishes loading after the limit starts no worker', t.win.__ocr.workers === 0 && t.of('/turn').length === 1);
  t = ocrBoot({ config: { ocr: 'https://evil.example/ocr' } });
  ocrStub(t, 'stolen');
  choose(t, 'image/jpeg');
  await settle(t);
  await settle(t);
  check('photo text: a library address on another site is never loaded', eq(t.win.__ocr.loaded, []) && t.win.__ocr.workers === 0 && t.of('/turn').length === 1);
  t = photoBoot();
  ocrStub(t, 'x');
  choose(t, 'image/jpeg');
  await settle(t);
  await settle(t);
  check('photo text: off when the library is not installed', eq(t.win.__ocr.loaded, []) && t.win.__ocr.workers === 0);

  /* 14. one turn at a time */
  t = boot();
  t.submit('one');
  t.submit('two');
  await t.flush();
  check('busy: a second submit while one is running is not sent and not lost', t.of('/turn').length === 1 && t.$('as-q').value === 'two');

  console.log(fails ? fails + ' of ' + runs + ' FAILED' : 'all ' + runs + ' passed');
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.log('FAIL crashed: ' + (e && e.stack || e)); process.exit(1); });
