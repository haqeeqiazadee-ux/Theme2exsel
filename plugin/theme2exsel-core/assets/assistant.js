/*!
 * theme2exsel Core: external shopping assistant (module "assistant").
 *
 * Built on, not beside, what the theme already has:
 *  - The panel, launcher, log and form are the theme's own helper (theme inc/assistant.php and the "automated helper"
 *    part of assets/js/theme.js). This script only takes over the form's submit and sends the question to this site's
 *    assistant routes (t2xc-assistant/v1); when the assistant cannot answer, the theme's local answer runs as before.
 *  - The quote list is the theme's (localStorage key from the config, items {ean,title,qty}, theme.js validItem/load).
 * Everything rendered goes in as text nodes or checked same-origin links; no HTML from the service is parsed.
 * Configuration: window.t2xc.assistant (printed by modules/assistant.php; the same for every visitor).
 */
(function (root) {
  'use strict';

  /* ---------- pure helpers (no DOM) ---------- */
  var ENT = { amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'" };
  /* The service HTML-escapes what it sends; one pass back to text. */
  function unescapeText(s) {
    return String(s == null ? '' : s).replace(/&(amp|lt|gt|quot|#39);/g, function (m, k) { return ENT[k]; });
  }

  function sameOrigin(url, origin) {
    try { var u = new URL(String(url), origin); return u.origin === origin && (u.protocol === 'https:' || u.protocol === 'http:'); } catch (e) { return false; }
  }

  function httpsUrl(url) {
    try { return new URL(String(url)).protocol === 'https:'; } catch (e) { return false; }
  }

  /* The ids a turn may point at: its numeric citations and its ranked results. */
  function productIds(body) {
    var out = [], seen = {};
    function add(v) { v = String(v); if (/^[1-9]\d{0,11}$/.test(v) && !seen[v]) { seen[v] = 1; out.push(v); } }
    ((body && body.citations) || []).forEach(add);
    (((body && body.result_set) || {}).items || []).forEach(function (i) { if (i) add(i.product_id); });
    return out;
  }

  /* The cards to show: the cited products, else (a search or photo answer) the top ranked results. */
  function cardIds(body, max) {
    var out = [], seen = {};
    function add(v) { v = String(v); if (/^[1-9]\d{0,11}$/.test(v) && !seen[v] && out.length < max) { seen[v] = 1; out.push(v); } }
    ((body && body.citations) || []).forEach(add);
    var kind = body && body.route ? body.route.kind : '';
    if (!out.length && kind !== 'policy' && kind !== 'tool') {
      (((body && body.result_set) || {}).items || []).slice().sort(function (a, b) { return (a.rank || 0) - (b.rank || 0); }).forEach(function (i) { if (i) add(i.product_id); });
    }
    return out;
  }

  /* The answer as text, product markers [123] and source markers [https://...]; an unknown marker stays text. */
  function segments(answer, citations, ids, origin) {
    var text = unescapeText(answer), out = [], last = 0, m, cites = {}, prods = {}, re = /\[(\d{1,12}|https?:\/\/[^\]\s]{1,300})\]/g;
    (citations || []).forEach(function (c) { cites[String(c)] = 1; });
    (ids || []).forEach(function (c) { prods[String(c)] = 1; });
    while ((m = re.exec(text))) {
      var v = m[1], seg = null;
      if (/^\d+$/.test(v)) { if (prods[v]) seg = { t: 'product', id: v }; }
      else if (cites[v] && sameOrigin(v, origin)) seg = { t: 'source', url: v };
      if (!seg) continue;
      if (m.index > last) out.push({ t: 'text', v: text.slice(last, m.index) });
      out.push(seg);
      last = m.index + m[0].length;
    }
    if (last < text.length) out.push({ t: 'text', v: text.slice(last) });
    return out;
  }

  /* The theme's quote-list rules (theme.js validItem and load): same shape, coalesced by EAN, 999 a line. */
  function validQuoteItem(x) {
    return !!x && typeof x === 'object' && /^\d{8,14}$/.test(String(x.ean)) && typeof x.title === 'string' && x.title.length <= 200 &&
      Number.isInteger(x.qty) && x.qty >= 1 && x.qty <= 999;
  }
  function mergeQuote(list, items) {
    var out = [], by = {};
    (Array.isArray(list) ? list : []).concat(Array.isArray(items) ? items : []).filter(validQuoteItem).forEach(function (x) {
      var k = String(x.ean);
      if (by[k]) { by[k].qty = Math.min(999, by[k].qty + x.qty); } else { by[k] = { ean: k, title: x.title, qty: Math.min(999, x.qty) }; out.push(by[k]); }
    });
    return out;
  }
  function quoteItems(items) {
    return (Array.isArray(items) ? items : []).map(function (i) {
      return { ean: String(i && i.ean), title: unescapeText(i && i.title).slice(0, 200), qty: i ? i.qty : 0 };
    }).filter(validQuoteItem);
  }

  /* What to do with an answer: ok, renew (new session or REST nonce, once), reseq (once), wait, show, fallback. */
  function errorPlan(status, code, retried) {
    if (status >= 200 && status < 300) return 'ok';
    if (status === 401 || code === 't2xc_csrf' || code === 't2xc_session_rotate' || code === 'rest_cookie_invalid_nonce') return retried ? 'fallback' : 'renew';
    if (code === 'stale_seq') return retried ? 'show' : 'reseq';
    if (status === 429 || code === 'session_busy') return 'wait';
    if (status === 400 || status === 403 || status === 409 || status === 413) return 'show';
    return 'fallback';
  }

  function fitImage(w, h, max) {
    w = Math.max(1, Math.floor(w) || 1); h = Math.max(1, Math.floor(h) || 1);
    var k = Math.min(1, max / Math.max(w, h));
    return { w: Math.max(1, Math.round(w * k)), h: Math.max(1, Math.round(h * k)) };
  }

  function cleanBarcodes(list) {
    var out = [], seen = {};
    (Array.isArray(list) ? list : []).forEach(function (v) { v = String(v).trim(); if (/^[0-9 -]{8,20}$/.test(v) && !seen[v] && out.length < 5) { seen[v] = 1; out.push(v); } });
    return out;
  }

  /* A ui_action in exactly the documented shape; anything else is not rendered. */
  function actionOk(a) {
    if (!a || typeof a !== 'object') return false;
    if (a.type === 'add_to_quote') { return Array.isArray(a.items) && a.items.length >= 1 && a.items.length <= 20 && quoteItems(a.items).length === a.items.length; }
    if (a.type === 'contact_form') { return a.reason === 'lead' || a.reason === 'handoff' || a.reason === 'quote'; }
    return false;
  }

  function clampQty(v, min, max) {
    var n = Math.floor(Number(v));
    if (!isFinite(n) || n < min) return min;
    return n > max ? max : n;
  }

  function trimEntries(entries, max) { return entries.length > max ? entries.slice(entries.length - max) : entries.slice(); }

  /* The base type of a recording's MIME type when the service accepts it, else ''. */
  function baseMime(m) {
    var b = String(m == null ? '' : m).split(';')[0].trim().toLowerCase();
    return ['audio/webm', 'audio/ogg', 'audio/mp4', 'audio/mpeg', 'audio/wav'].indexOf(b) >= 0 ? b : '';
  }

  /* A turn another tab of this browser announces: the question and the stored answer in the exact stored shape, or null. */
  function syncTurn(m) {
    if (!m || typeof m !== 'object' || m.t !== 'turn' || typeof m.q !== 'string' || !m.q || m.q.length > 600) return null;
    var a = m.a;
    if (!a || typeof a !== 'object' || typeof a.answer !== 'string' || a.answer.length > 4000) return null;
    function strings(v, max, len, re) {
      return (Array.isArray(v) ? v : []).filter(function (x) { return typeof x === 'string' && x.length <= len && (!re || re.test(x)); }).slice(0, max);
    }
    var cards = (Array.isArray(a.cards) ? a.cards : []).filter(function (c) { return c && typeof c === 'object' && typeof c.title === 'string' && typeof c.url === 'string'; }).slice(0, 5)
      .map(function (c) { return { id: Number(c.id) || 0, title: c.title.slice(0, 200), url: c.url.slice(0, 600), image: typeof c.image === 'string' ? c.image.slice(0, 600) : '' }; });
    return {
      q: m.q, seq: typeof m.seq === 'number' && isFinite(m.seq) && m.seq >= 0 ? Math.floor(m.seq) : null,
      a: { k: 'a', answer: a.answer, citations: strings(a.citations, 20, 400), ids: strings(a.ids, 40, 12, /^[1-9]\d{0,11}$/), cards: cards, query: typeof a.query === 'string' ? a.query.slice(0, 200) : '' }
    };
  }

  var PURE = {
    unescapeText: unescapeText, sameOrigin: sameOrigin, httpsUrl: httpsUrl, productIds: productIds, cardIds: cardIds, segments: segments,
    validQuoteItem: validQuoteItem, mergeQuote: mergeQuote, quoteItems: quoteItems, errorPlan: errorPlan, fitImage: fitImage,
    cleanBarcodes: cleanBarcodes, actionOk: actionOk, clampQty: clampQty, trimEntries: trimEntries, baseMime: baseMime, syncTurn: syncTurn
  };
  if (typeof module !== 'undefined' && module.exports) { module.exports = PURE; }
  if (!root || !root.document) return;

  /* ---------- the widget ---------- */
  var doc = root.document, CFG = (root.t2xc && root.t2xc.assistant) || {};
  if (!CFG.base || !root.fetch || !root.Promise || !root.JSON || !root.URL) return;
  var ORIGIN = root.location.origin, MAX_CARDS = 5, MAX_ENTRIES = 24, MAX_Q = 500;
  /* Keys and the broadcast channel are namespaced by site + signed-in identity (CFG.ctx): another store on the same
     origin, or this store before a sign-in / sign-out, never restores or receives this conversation. Leftovers of
     other contexts are cleared on load. */
  var CTX = /^[0-9a-f]{16}$/.test(String(CFG.ctx || '')) ? String(CFG.ctx) : 'none';
  var NS = 't2xc_as_' + CTX + '_';
  var K_CSRF = NS + 'csrf', K_LOG = NS + 'log', K_OPEN = NS + 'open', K_TAB = NS + 'tab', K_SA = NS + 'sa', K_QUOTE = String(CFG.quote_key || '');
  ['localStorage', 'sessionStorage'].forEach(function (area) {
    try {
      var st = root[area], drop = [];
      for (var i = 0; i < st.length; i++) { var k = st.key(i); if (k && k.indexOf('t2xc_as_') === 0 && k.indexOf(NS) !== 0) drop.push(k); }
      drop.forEach(function (k) { st.removeItem(k); });
    } catch (e) { /* storage unavailable: nothing stored to clear */ }
  });
  var T = CFG.text || {};
  var COPY = {};
  try { COPY = (JSON.parse((doc.getElementById('t2x-data') || {}).textContent || '{}') || {}).copy || {}; } catch (e) { COPY = {}; }
  if (COPY.you) T.you = COPY.you;

  function $(id) { return doc.getElementById(id); }
  function el(tag, cls, txt) { var n = doc.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  function rm(n) { if (n && n.parentNode) n.parentNode.removeChild(n); }
  function assign(a, b) { var o = {}, k; for (k in a) if (Object.prototype.hasOwnProperty.call(a, k)) o[k] = a[k]; for (k in b) if (Object.prototype.hasOwnProperty.call(b, k)) o[k] = b[k]; return o; }
  function sget(store, k) { try { return root[store].getItem(k); } catch (e) { return null; } }
  function sset(store, k, v) { try { if (v == null) root[store].removeItem(k); else root[store].setItem(k, v); return true; } catch (e) { return false; } }
  function rid() {
    var a = new Uint8Array(16), s = '', i;
    (root.crypto || root.msCrypto).getRandomValues(a);
    for (i = 0; i < a.length; i++) s += (a[i] < 16 ? '0' : '') + a[i].toString(16);
    return s;
  }

  /* The panel: the theme's own, else the same markup from our <template> on a page whose template has no helper slot. */
  var own = false;
  if (!$('assistant-slot')) {
    var tp = $('t2xc-as-panel');
    if (!tp || !tp.content) return;
    var slot = el('div'); slot.id = 'assistant-slot'; slot.setAttribute('data-page', 'page');
    slot.appendChild(tp.content.cloneNode(true)); doc.body.appendChild(slot); own = true;
  }
  var panel = $('as-panel'), launch = $('as-launch'), log = $('as-log'), form = $('as-form'), qi = $('as-q');
  if (!panel || !launch || !log || !form || !qi || !(root.crypto || root.msCrypto)) return;
  qi.maxLength = MAX_Q;

  var csrf = '', memOnly = false, nonce = null, busy = false, bypass = false, lastSeq = null, entries = [];
  var gen = 0, erasing = false, sent = 0;   /* the conversation on screen (a cleared one drops late answers); an erasure in flight */
  var tabId = sget('sessionStorage', K_TAB);
  if (!/^[0-9a-f]{32}$/.test(tabId || '')) { tabId = rid(); sset('sessionStorage', K_TAB, tabId); }
  var pageId = rid();   /* this page instance, for the tab channel: a duplicated tab inherits tabId with its sessionStorage */

  function storedSession() {
    try {
      var s = JSON.parse(sget('localStorage', K_CSRF) || 'null');
      return s && /^[0-9a-f]{64}$/.test(String(s.c)) && Number(s.e) > Date.now() ? s : null;
    } catch (e) { return null; }
  }
  function dropSession() { csrf = ''; sset('localStorage', K_CSRF, null); }

  /* A signed-in visitor's REST nonce (WordPress's own rest-nonce action), so the site sees who is asking; '' for a guest. */
  function getNonce(force) {
    if (nonce !== null && !force) return Promise.resolve(nonce);
    if (!CFG.nonce_url || !doc.body.classList.contains('logged-in')) { nonce = ''; return Promise.resolve(''); }
    var ctl = root.AbortController ? new root.AbortController() : null, tm = setTimeout(function () { if (ctl) ctl.abort(); }, 10000);
    return root.fetch(CFG.nonce_url, { credentials: 'same-origin', cache: 'no-store', signal: ctl ? ctl.signal : undefined })
      .then(function (r) { return r.ok ? r.text() : ''; })
      .then(function (t) { clearTimeout(tm); t = String(t).trim(); nonce = /^[a-f0-9]{10}$/.test(t) ? t : ''; return nonce; }, function () { clearTimeout(tm); nonce = ''; return ''; });
  }

  function call(path, body, withCsrf) {
    return getNonce(false).then(function (n) {
      var h = { 'Content-Type': 'application/json' }, ctl = root.AbortController ? new root.AbortController() : null;
      if (withCsrf) h['X-T2XC-CSRF'] = csrf;
      if (n) h['X-WP-Nonce'] = n;
      var tm = setTimeout(function () { if (ctl) ctl.abort(); }, 45000);
      return root.fetch(CFG.base + path, { method: 'POST', credentials: 'same-origin', cache: 'no-store', headers: h, body: JSON.stringify(body), signal: ctl ? ctl.signal : undefined })
        .then(function (r) { return r.text().then(function (t) { var j = null; try { j = JSON.parse(t); } catch (e) { j = null; } return { status: r.status, body: j && typeof j === 'object' ? j : {} }; }); })
        .then(function (x) { clearTimeout(tm); return x; }, function () { clearTimeout(tm); return { status: 0, body: {} }; });
    });
  }

  function newSession() {
    return call('/session', {}, false).then(function (x) {
      if (x.status !== 200 || !/^[0-9a-f]{64}$/.test(String(x.body.csrf || ''))) { dropSession(); return false; }
      csrf = x.body.csrf;
      memOnly = !sset('localStorage', K_CSRF, JSON.stringify({ c: csrf, e: Date.parse(x.body.expires_at) || (Date.now() + 1800000) }));
      return true;
    });
  }
  /* The stored token is the session of every tab of this browser (another tab may have renewed or erased it);
     the copy in memory is used only when the browser refuses storage. */
  function ensureSession() {
    var s = storedSession();
    if (s) { csrf = s.c; return Promise.resolve(true); }
    if (csrf && memOnly) return Promise.resolve(true);
    csrf = '';
    return newSession();
  }

  /* One call with the session's CSRF token. The site may ask once for a new session (ended, sign-in or cookie choice
     changed, stale REST nonce) or the service for the current sequence number; then the same call is sent again. */
  function api(path, body, retried) {
    return ensureSession().then(function (ok) {
      if (!ok) return { status: 0, body: {}, plan: 'fallback', code: '' };
      var used = csrf;
      return call(path, body, true).then(function (x) {
        var code = String(x.body.code || x.body.error || ''), plan = errorPlan(x.status, code, !!retried);
        if (plan === 'renew') {
          /* another tab renewed the session while this call was on its way: use that one, do not rotate it again */
          var s = storedSession();
          if (!s || s.c === used) dropSession();
          return getNonce(true).then(function () { return api(path, body, true); });
        }
        if (plan === 'reseq' && typeof x.body.current_seq === 'number') {
          lastSeq = x.body.current_seq;
          return api(path, assign(body, { last_seen_seq: lastSeq }), true);
        }
        x.plan = plan; x.code = code;
        return x;
      });
    });
  }
  /* This site's own refusals carry a sentence for the visitor (WP_Error message); the service's do not. */
  function message(x) { return x.body && typeof x.body.message === 'string' && x.body.code ? x.body.message.slice(0, 300) : ''; }

  /* ---------- rendering ---------- */
  function scrollLog() { log.scrollTop = log.scrollHeight; }
  function say(nodes) { var box = el('div', 'as__a t2xc-as'); nodes.forEach(function (n) { if (n) box.appendChild(n); }); log.appendChild(box); scrollLog(); return box; }
  function who() { return el('p', 'as__who', T.who); }
  function link(cls, txt, href) { var a = el('a', cls, txt); a.href = href; return a; }
  function button(cls, txt) { var b = el('button', cls, txt); b.type = 'button'; return b; }
  function personPara() {
    var mail = $('as-mail'), href = mail ? mail.getAttribute('href') : (CFG.enquiry || '');
    if (!href) return null;
    var p = el('p'); p.appendChild(link('as__person', COPY.more || T.person, href)); return p;
  }
  function note(txt) { return say([who(), el('p', '', txt), personPara()]); }

  function answerPara(body) {
    var p = el('p', 't2xc-ans');
    segments(body.answer, body.citations, productIds(body), ORIGIN).forEach(function (s) {
      if (s.t === 'text') { p.appendChild(doc.createTextNode(s.v)); return; }
      if (s.t === 'source') { p.appendChild(link('t2xc-src', T.source, s.url)); return; }
      var a = el('a', 't2xc-ref', T.view); a.hidden = true; a.setAttribute('data-pid', s.id); p.appendChild(a);
    });
    return p;
  }
  function fillRefs(box, cards) {
    var by = {};
    cards.forEach(function (c) { by[String(c.id)] = c; });
    [].forEach.call(box.querySelectorAll('a[data-pid]'), function (a) {
      var c = by[a.getAttribute('data-pid')];
      if (c && sameOrigin(c.url, ORIGIN)) { a.href = c.url; a.hidden = false; }
    });
  }
  function stockText(c) { return c.stock === 'ok' ? T.in_stock : (c.stock === 'low' ? T.low_stock : T.no_stock); }

  function cardNode(c, live) {
    if (!c || !sameOrigin(c.url, ORIGIN)) return null;
    var li = el('li'), a = link('t2xc-card', null, c.url), txt = el('span', 't2xc-card__t');
    if (c.image && httpsUrl(c.image)) { var im = el('img'); im.src = c.image; im.alt = ''; im.width = 56; im.height = 56; im.loading = 'lazy'; a.appendChild(im); }
    txt.appendChild(el('b', '', String(c.title || '').slice(0, 200)));
    txt.appendChild(el('small', '', live ? (c.price_label ? String(c.price_label).slice(0, 120) : T.enquiry) + ' · ' + stockText(c) + (c.moq > 1 ? ' · ' + T.min + ' ' + c.moq : '') : T.see_page));
    a.appendChild(txt); li.appendChild(a);
    if (live) {
      var acts = el('div', 't2xc-acts'), q = el('input'), moq = clampQty(c.moq, 1, 999), bq = button('btn btn--secondary', T.quote);
      q.type = 'number'; q.min = '1'; q.max = '999'; q.value = String(moq); q.setAttribute('aria-label', T.qty + ': ' + String(c.title || '').slice(0, 80)); q.inputMode = 'numeric';
      bq.addEventListener('click', function () {
        var n = clampQty(q.value, 1, 999);
        turn({ action: { tool: 'request_quote', product_id: String(c.id), qty: n } }, T.quote + ': ' + n + ' × ' + String(c.title || '').slice(0, 120), { tool: 'request_quote' });
      });
      acts.appendChild(q); acts.appendChild(bq);
      li.appendChild(acts);
    }
    return li;
  }
  function cardList(box, cards, query, live) {
    var ul = el('ul', 't2xc-cards');
    cards.forEach(function (c) { var li = cardNode(c, live); if (li) ul.appendChild(li); });
    if (ul.firstChild) box.appendChild(ul);
    if (query && CFG.search) { var p = el('p'); p.appendChild(link('', T.more, CFG.search + encodeURIComponent(query))); box.appendChild(p); }
    scrollLog();
  }

  /* ---------- actions the service proposes (ui_actions) ---------- */
  function applyQuote(box, items) {
    if (!K_QUOTE) { box.appendChild(el('p', '', T.quote_fail)); return; }
    var cur = [];
    try { cur = JSON.parse(sget('localStorage', K_QUOTE) || '[]'); } catch (e) { cur = []; }
    var next = mergeQuote(cur, items);
    if (!sset('localStorage', K_QUOTE, JSON.stringify(next))) { box.appendChild(el('p', '', T.quote_fail)); return; }
    var n = $('quote-count'), qo = $('quote-open');
    if (n) n.textContent = next.length ? '(' + next.length + ')' : '';
    box.appendChild(el('p', '', T.quote_done));
    if (qo) { var b = button('btn btn--secondary as__btn', T.quote_open); b.addEventListener('click', function () { qo.click(); }); box.appendChild(b); }
  }
  function quoteAction(box, a, clicked) {
    var items = quoteItems(a.items);
    if (clicked) { applyQuote(box, items); return; }
    var b = button('btn btn--secondary as__btn', T.quote + ' (' + items.length + ')');
    b.addEventListener('click', function () { b.disabled = true; applyQuote(box, items); });
    box.appendChild(b);
  }
  function renderAction(box, a, opts) {
    if (a.type === 'add_to_quote') quoteAction(box, a, opts.tool === 'request_quote');
    else if (a.type === 'contact_form' && CFG.enquiry && sameOrigin(CFG.enquiry, ORIGIN)) box.appendChild(link('btn btn--secondary as__btn', T.contact, CFG.enquiry));
  }

  /* ---------- the transcript of this tab (sessionStorage; the service keeps the conversation itself) ---------- */
  function persist() {
    entries = trimEntries(entries, MAX_ENTRIES);
    var data = { s: lastSeq, e: entries };
    while (data.e.length && !sset('sessionStorage', K_LOG, JSON.stringify(data))) data = { s: lastSeq, e: data.e.slice(1) };
  }
  function remember(entry) { entries = entries.concat([entry]); persist(); }
  function restore() {
    var data = null;
    try { data = JSON.parse(sget('sessionStorage', K_LOG) || 'null'); } catch (e) { data = null; }
    if (!data || !Array.isArray(data.e) || !storedSession()) { sset('sessionStorage', K_LOG, null); return; }
    lastSeq = typeof data.s === 'number' ? data.s : null;
    entries = data.e.filter(function (x) { return x && (x.k === 'q' || x.k === 'a'); });
    entries.forEach(showStored);
  }
  /* A stored question or answer, drawn without live facts or buttons (after navigation, or from another tab). */
  function showStored(x) {
    if (x.k === 'q') { log.appendChild(el('p', 'as__q', String(x.v || '').slice(0, 600))); return; }
    var body = { answer: x.answer, citations: x.citations, result_set: { items: (x.ids || []).map(function (id) { return { product_id: id }; }) } };
    var box = say([who(), answerPara(body)]), cards = Array.isArray(x.cards) ? x.cards : [];
    fillRefs(box, cards); cardList(box, cards, x.query || '', false);
  }

  /* Tabs of this browser share the session; each tells the others what it asked, so every open panel shows the same conversation. */
  var bc = null;
  try { bc = root.BroadcastChannel ? new root.BroadcastChannel('t2xc_as_' + CTX) : null; } catch (e) { bc = null; }
  function tell(msg) { if (bc) { try { bc.postMessage(assign(msg, { tab: pageId })); } catch (e) { /* a closed channel: nothing to tell */ } } }
  var saReset = null;   /* puts the search page's answer card back to its offer (set by the card, when there is one) */
  function forgetView() { gen++; lastSeq = null; entries = []; sset('sessionStorage', K_LOG, null); log.textContent = ''; if (saReset) saReset(); }
  if (bc) {
    bc.onmessage = function (ev) {
      var m = ev ? ev.data : null;
      if (!m || typeof m !== 'object' || m.tab === pageId) return;
      if (m.t === 'clear') { csrf = ''; forgetView(); return; }
      var x = syncTurn(m);
      if (!x) return;
      var q = { k: 'q', v: x.q };
      showStored(q); showStored(x.a);
      entries = entries.concat([q, x.a]);
      if (x.seq !== null && (lastSeq === null || x.seq > lastSeq)) lastSeq = x.seq;
      persist();
    };
  }

  function setBusy(on) {
    busy = on;
    if (on) log.setAttribute('aria-busy', 'true'); else log.removeAttribute('aria-busy');
    var b = form.querySelector('button[type="submit"]'); if (b) b.disabled = on;
  }

  function renderTurn(body, shown, opts, g) {
    var box = say([who(), answerPara(body)]), ids = cardIds(body, MAX_CARDS), kind = body.route ? body.route.kind : '';
    var query = kind === 'search' && body.result_set && typeof body.result_set.query === 'string' ? body.result_set.query.slice(0, 200) : '';
    var entry = { k: 'a', answer: String(body.answer || '').slice(0, 4000), citations: (body.citations || []).slice(0, 20), ids: productIds(body).slice(0, 40), cards: [], query: query };
    (Array.isArray(body.ui_actions) ? body.ui_actions : []).forEach(function (a) { if (actionOk(a)) renderAction(box, a, opts); });
    if (body.session_reset === true) dropSession();
    entries = entries.concat([{ k: 'q', v: shown }]);
    function finish(cards) {
      if (g !== gen) return;
      entry.cards = cards; fillRefs(box, cards); cardList(box, cards, query, true);
      var pp = personPara(); if (pp) box.appendChild(pp);
      if (opts.card) searchCard(opts.card, body, cards);
      remember(entry); scrollLog();
      tell({ t: 'turn', seq: lastSeq, q: shown, a: entry });
    }
    if (!ids.length) { finish([]); return Promise.resolve(); }
    return api('/cards', { ids: ids.map(Number) }).then(function (x) { finish(x.plan === 'ok' && Array.isArray(x.body.cards) ? x.body.cards.slice(0, MAX_CARDS) : []); });
  }

  /* One turn: a typed question, a photo, or a card button (a typed action; a message can never produce one). */
  function turn(extra, shown, opts, reserved) {
    if ((busy && !reserved) || erasing) return;
    var g = gen;   /* the conversation on screen now: an answer that arrives after it was cleared (here or in another tab) is dropped */
    sent++;
    setBusy(true);
    var qn = el('p', 'as__q', shown), wait = el('p', 'as__cite t2xc-wait', T.thinking);
    log.appendChild(qn); log.appendChild(wait); scrollLog();
    function done() { rm(wait); setBusy(false); scrollLog(); }
    api('/turn', assign({ message: '', event_id: rid(), tab_id: tabId }, extra)).then(function (x) {
      rm(wait);
      if (g !== gen) { rm(qn); return null; }
      if (x.plan === 'ok') {
        if (typeof x.body.seq === 'number') lastSeq = x.body.seq;
        return renderTurn(x.body, shown, opts, g);
      }
      if (opts.card) { rm(qn); rm(opts.cardRoot); return null; }   /* an unasked search answer that failed just goes away */
      if (x.plan === 'fallback' && opts.text && !own) {
        /* the theme's own helper answers from the page and the published terms */
        rm(qn); setBusy(false); bypass = true; qi.value = opts.text;
        form.dispatchEvent(new root.Event('submit', { bubbles: true, cancelable: true }));
        return null;
      }
      note(message(x) || (x.plan === 'wait' ? T.wait : T.down));
      return null;
    }).then(done, done);
  }
  function ask(q) { turn({ message: q }, T.you + ': ' + q, { text: q }); }

  /* ---------- wiring ---------- */
  function openPanel(focus) { panel.hidden = false; launch.setAttribute('aria-expanded', 'true'); if (focus) qi.focus(); }
  function closePanel() { panel.hidden = true; launch.setAttribute('aria-expanded', 'false'); launch.focus(); }
  if (own) {
    launch.hidden = false;
    launch.addEventListener('click', function () { if (panel.hidden) openPanel(true); else closePanel(); });
    var x = $('as-close'); if (x) x.addEventListener('click', closePanel);
    panel.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); closePanel(); } });
    [].forEach.call(panel.querySelectorAll('[data-intent]'), function (b) { b.addEventListener('click', function () { ask(b.textContent.replace(/\s+/g, ' ').trim().slice(0, 200)); }); });
  }

  /* The form's submit goes to the assistant; "bypass" lets one submit through to the theme's local helper. */
  panel.addEventListener('submit', function (e) {
    if (e.target !== form) return;
    if (bypass) { bypass = false; if (own) e.preventDefault(); return; }
    e.preventDefault(); e.stopPropagation();
    var q = qi.value.replace(/\s+/g, ' ').trim().slice(0, MAX_Q);
    if (!q || busy) return;
    qi.value = ''; ask(q);
  }, true);

  /* Photo or barcode search: decoded and downscaled here (a turn body is capped at 64 KB), sent as one turn. */
  function detect(img) {
    if (!root.BarcodeDetector) return Promise.resolve([]);
    try {
      return new root.BarcodeDetector({ formats: ['ean_13', 'ean_8', 'upc_a', 'upc_e'] }).detect(img)
        .then(function (r) { return cleanBarcodes(r.map(function (b) { return b.rawValue; })); }, function () { return []; });
    } catch (e) { return Promise.resolve([]); }
  }
  function encode(img) {
    var sizes = [512, 384, 256, 192], qs = [0.8, 0.6, 0.45], i, j;
    for (i = 0; i < sizes.length; i++) {
      var d = fitImage(img.naturalWidth, img.naturalHeight, sizes[i]), c = doc.createElement('canvas'), g;
      c.width = d.w; c.height = d.h; g = c.getContext('2d');
      if (!g) return '';
      g.fillStyle = '#fff'; g.fillRect(0, 0, d.w, d.h); g.drawImage(img, 0, 0, d.w, d.h);
      for (j = 0; j < qs.length; j++) {
        var data = c.toDataURL('image/jpeg', qs[j]);
        if (/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(data) && data.length <= 60000) return data;
      }
    }
    return '';
  }
  function photo(f) {
    if (busy || erasing) return;
    if (!/^image\/(jpeg|png|webp)$/.test(f.type) || f.size > 20 * 1024 * 1024) { note(T.photo_bad); return; }
    var url = root.URL.createObjectURL(f), img = new root.Image(), text = qi.value.replace(/\s+/g, ' ').trim().slice(0, MAX_Q);
    function bad() { root.URL.revokeObjectURL(url); if (!qi.value) qi.value = text; setBusy(false); note(T.photo_bad); }
    qi.value = '';
    setBusy(true);   /* the turn is reserved while the photo is decoded: no question can slip in between */
    img.onerror = bad;
    img.onload = function () {
      detect(img).then(function (codes) {
        var data = encode(img), image = {};
        if (codes.length) image.barcodes = codes;
        if (data) image.image_b64 = data;
        if (!image.barcodes && !image.image_b64) { bad(); return; }
        root.URL.revokeObjectURL(url);
        turn({ message: text, has_image: true, image: image }, T.you_photo + (text ? ': ' + text : ''), {}, true);
      });
    };
    img.src = url;
  }
  var row = form.querySelector('.as__row');
  if (row && row.lastElementChild && root.URL.createObjectURL && doc.createElement('canvas').getContext) {
    var file = el('input'), cam = button('btn btn--secondary t2xc-cam', T.photo);
    file.type = 'file'; file.accept = 'image/jpeg,image/png,image/webp'; file.hidden = true; file.tabIndex = -1; file.setAttribute('aria-hidden', 'true');
    cam.setAttribute('aria-label', T.photo_label); cam.title = T.photo_label;
    cam.addEventListener('click', function () { file.click(); });
    file.addEventListener('change', function () { var f = file.files && file.files[0]; file.value = ''; if (f) photo(f); });
    row.insertBefore(cam, row.lastElementChild); form.appendChild(file);
  }

  /* Dictation: a voice note of at most 30 seconds becomes text in the question box (the site's /media route forwards it
     to the service's speech to text). The visitor reads it and sends it; nothing is asked until they do.
     Shown only when the store switched voice on and this page may use the microphone. */
  var nav = root.navigator || {}, micAllowed = !doc.featurePolicy || !doc.featurePolicy.allowsFeature || doc.featurePolicy.allowsFeature('microphone');
  if (CFG.voice === true && micAllowed && row && row.lastElementChild && root.MediaRecorder && root.FileReader && nav.mediaDevices && nav.mediaDevices.getUserMedia) {
    var mic = button('btn btn--secondary t2xc-mic', T.mic), rec = null, recTimer = null, live = null, asking = false, recAbort = null;
    mic.setAttribute('aria-label', T.mic_label); mic.title = T.mic_label; mic.setAttribute('aria-pressed', 'false');
    var micIdle = function () { mic.textContent = T.mic; mic.setAttribute('aria-pressed', 'false'); rm(live); live = null; clearTimeout(recTimer); rec = null; };
    var sendNote = function (blob, mime) {
      if (!mime || blob.size < 200 || blob.size > 1000000) { setBusy(false); note(T.mic_fail); return; }
      var fr = new root.FileReader();
      fr.onerror = function () { setBusy(false); note(T.mic_fail); };
      fr.onload = function () {
        var data = String(fr.result || ''), at = data.indexOf(',');
        api('/media', { kind: 'audio', mime: mime, data_b64: at >= 0 ? data.slice(at + 1) : '' }).then(function (x) {
          var said = x.plan === 'ok' && typeof x.body.text === 'string' ? x.body.text.replace(/\s+/g, ' ').trim() : '';
          setBusy(false);
          if (!said) { note(message(x) || T.mic_fail); return; }
          qi.value = ((qi.value ? qi.value + ' ' : '') + said).slice(0, MAX_Q); qi.focus();
        });
      };
      fr.readAsDataURL(blob);
    };
    mic.addEventListener('click', function () {
      if (rec) { try { rec.stop(); } catch (e) { if (recAbort) recAbort(); } return; }   /* a Stop that fails ends like any failed recording */
      if (busy || asking || erasing) return;
      asking = true;   /* the browser may be showing its permission prompt: the form stays usable until the visitor answers it */
      var asked = sent;
      nav.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
        var types = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'], type = '', chunks = [], i, ended = false;
        function release() { stream.getTracks().forEach(function (t) { t.stop(); }); }
        /* every way a recording ends without a note: the microphone is released, the button and the form are free again */
        function abort() { if (ended) return; ended = true; release(); micIdle(); setBusy(false); note(T.mic_fail); }
        asking = false; recAbort = abort;
        if (busy || sent !== asked) { release(); return; }   /* a question was sent while the browser asked: the visitor has moved on */
        setBusy(true);   /* the turn is reserved while the note is recorded and turned into text */
        for (i = 0; i < types.length && !type; i++) { if (root.MediaRecorder.isTypeSupported && root.MediaRecorder.isTypeSupported(types[i])) type = types[i]; }
        try {
          rec = new root.MediaRecorder(stream, type ? { mimeType: type, audioBitsPerSecond: 32000 } : undefined);
          rec.ondataavailable = function (e) { if (e.data && e.data.size) chunks.push(e.data); };
          rec.onerror = abort;
          rec.onstop = function () {
            if (ended) return;
            ended = true;
            var mime = baseMime(rec ? rec.mimeType || type : type);
            release(); micIdle();
            sendNote(new root.Blob(chunks, { type: mime || 'application/octet-stream' }), mime);
          };
          rec.start();
        } catch (e) { abort(); return; }
        mic.textContent = T.mic_stop; mic.setAttribute('aria-pressed', 'true');
        live = el('p', 'as__cite t2xc-wait', T.mic_live); log.appendChild(live); scrollLog();
        recTimer = setTimeout(function () { if (rec) { try { rec.stop(); } catch (e) { abort(); } } }, 30000);
      }, function () { asking = false; note(T.mic_denied); });
    });
    row.insertBefore(mic, row.lastElementChild);
  }

  /* The search results page: the assistant's answer to the search, above the results. It asks once per search and tab,
     and only after the visitor has touched the page (a crawler or a prerender never triggers an answer). */
  function searchCard(target, body, cards) {
    var links = el('ul', 't2xc-sa__l'), more = button('btn btn--secondary', T.sa_more);
    target.textContent = '';
    /* a plain search has no written answer, only matches: the page already counts its own results, so no second count here */
    if (body.route && body.route.kind === 'search' && !(body.citations || []).length) target.appendChild(el('p', '', T.sa_matches));
    else { target.appendChild(answerPara(body)); fillRefs(target, cards); }
    cards.slice(0, 3).forEach(function (c) { if (c && sameOrigin(c.url, ORIGIN)) { var li = el('li'); li.appendChild(link('', String(c.title || '').slice(0, 200), c.url)); links.appendChild(li); } });
    if (links.firstChild) target.appendChild(links);
    more.addEventListener('click', function () { openPanel(true); });
    target.appendChild(more);
  }
  (function () {
    var slotEl = $('assistant-slot'), host = $('rows') || $('cv2-grid') || ($('results') ? $('results').firstChild : null), q = '';   /* above the theme's result rows, inside the results column */
    if (own || !slotEl || slotEl.getAttribute('data-page') !== 'search' || !host || !host.parentNode) return;
    try { q = String((JSON.parse(slotEl.getAttribute('data-ctx') || '{}') || {}).q || ''); } catch (e) { q = ''; }
    q = q.replace(/\s+/g, ' ').trim().slice(0, 200);
    if (!q) return;
    var card = el('section', 't2xc-sa'), inner = el('div', 't2xc-sa__b'), key = q.toLowerCase(), fired = false;
    function asked() { var a = []; try { a = JSON.parse(sget('sessionStorage', K_SA) || '[]'); } catch (e) { a = []; } return Array.isArray(a) ? a.filter(function (x) { return typeof x === 'string'; }) : []; }
    var evs = ['pointerdown', 'pointermove', 'keydown', 'scroll', 'touchstart'];
    card.setAttribute('aria-label', T.sa_label);
    card.appendChild(el('p', 'as__who', T.who)); card.appendChild(inner);
    function offer() { var b = button('btn btn--secondary', T.sa_ask); inner.textContent = ''; b.addEventListener('click', askNow); inner.appendChild(b); }
    function askNow() {
      if (busy) return;
      inner.textContent = ''; inner.appendChild(el('p', 'as__cite t2xc-wait', T.sa_wait));
      sset('sessionStorage', K_SA, JSON.stringify(asked().filter(function (x) { return x !== key; }).concat([key]).slice(-30)));
      turn({ message: q }, T.you + ': ' + q, { text: q, card: inner, cardRoot: card });
    }
    function fire() {
      if (fired) return;
      fired = true;
      evs.forEach(function (e) { root.removeEventListener(e, fire, true); });
      if (!busy) askNow();
    }
    offer();
    saReset = offer;   /* a cleared chat takes its answer off the page too */
    host.parentNode.insertBefore(card, host);
    if (asked().indexOf(key) >= 0) return;   /* this search was already answered in this tab: offer, do not ask again */
    evs.forEach(function (e) { root.addEventListener(e, fire, true); });
  })();

  /* The search bar: one more button that takes what is typed there to the assistant. */
  [].forEach.call(doc.querySelectorAll('form.hd__search'), function (f) {
    var inp = f.querySelector('input[type="search"]'), sub = f.querySelector('button[type="submit"]');
    if (!inp || !sub) return;
    var b = button('t2xc-ask', T.ask_ai);
    b.setAttribute('aria-label', T.ask_ai_label);
    b.addEventListener('click', function () {
      var q = inp.value.replace(/\s+/g, ' ').trim().slice(0, MAX_Q);
      openPanel(!q);
      if (q) ask(q);
    });
    f.insertBefore(b, sub);
  });

  /* What the panel says about itself, and erasure (/forget). */
  var disc = el('p', 'as__disc t2xc-disc', T.disclosure);
  log.parentNode.insertBefore(disc, log);
  var foot = panel.querySelector('.as__foot');
  if (foot) {
    var clear = button('t2xc-clear', T.clear);
    clear.addEventListener('click', function () {
      if (busy) return;
      function wipe() { dropSession(); forgetView(); sset('sessionStorage', K_SA, null); tell({ t: 'clear' }); }
      var s = storedSession();
      if (s) csrf = s.c;
      if (!csrf) { wipe(); return; }
      setBusy(true); erasing = true;
      function done() { erasing = false; setBusy(false); }
      /* Sent on this session only, never on a renewed one: a new session has a new id at the service, and erasing
         that would delete nothing while saying it had. */
      call('/forget', {}, true).then(function (x) {
        if (x.status >= 200 && x.status < 300 && x.body.forgotten === true) { wipe(); say([who(), el('p', '', T.cleared)]); }
        else if (x.status === 401) { wipe(); note(T.clear_ended); }
        else note(T.clear_fail);
      }).then(done, done);
    });
    foot.appendChild(clear);
  }

  /* Layout hooks for assets/assistant.css: the assistant is in this panel; a conversation is on. */
  function talkState() { if (log.firstChild) panel.classList.add('t2xc-talk'); else panel.classList.remove('t2xc-talk'); }
  panel.classList.add('t2xc-on');
  restore();
  talkState();
  if (root.MutationObserver) {
    new root.MutationObserver(function () { sset('sessionStorage', K_OPEN, panel.hidden ? null : '1'); }).observe(panel, { attributes: true, attributeFilter: ['hidden'] });
    new root.MutationObserver(talkState).observe(log, { childList: true });
  }
  if (sget('sessionStorage', K_OPEN) === '1' && panel.hidden && root.matchMedia && root.matchMedia('(min-width: 900px)').matches) openPanel(false);
})(typeof window !== 'undefined' ? window : null);
