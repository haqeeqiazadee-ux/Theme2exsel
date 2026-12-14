/*!
 * theme2exsel - one first-party script, deferred. No third-party code, no network except
 * same-origin requests: the next /page/N/ of a listing, the WooCommerce Store API basket
 * count, and (only when an endpoint is configured) the automated helper's endpoint.
 *
 * Parts: modal + inert helper, quote list (localStorage "ff_quote_list", items {ean,title,qty},
 * qty 1-999 per line, coalesced by EAN on read), site chrome, sort, refinements and facets,
 * SEO-safe infinite scroll, search refine, product gallery + lightbox, documents, spec filter,
 * product Q&A, home hero slider, product rail, quote card, automated helper.
 *
 * License: GPL-2.0-or-later.
 */
(function () {
  'use strict';

  var D = {};
  try { D = JSON.parse((document.getElementById('t2x-data') || {}).textContent || '{}') || {}; } catch (e) { D = {}; }
  var I = D.i18n || {};
  var EMAIL = D.email || '';

  function $(id) { return document.getElementById(id); }
  function all(sel, root) { return [].slice.call((root || document).querySelectorAll(sel)); }
  /* printf-lite: %s / %d in order, or %1$s / %2$d by position */
  function fmt(s) {
    var args = [].slice.call(arguments, 1), k = 0;
    return String(s || '').replace(/%(?:(\d)\$)?[sd]/g, function (m, n) { var v = n ? args[+n - 1] : args[k++]; return v == null ? '' : String(v); });
  }
  function t(key, fallback) { return I[key] || fallback; }

  /* ---- modal: focus trap + return (WCAG 2.4.3 / 2.1.2); the page behind is inert ---- */
  var BG = ['header.hd', '.subnav', '#main', 'footer.ft', '.sticky', '#assistant-slot'];
  function setInert(on) {
    BG.forEach(function (sel) {
      var n = document.querySelector(sel); if (!n) return;
      if (on) { n.setAttribute('inert', ''); n.setAttribute('aria-hidden', 'true'); } else { n.removeAttribute('inert'); n.removeAttribute('aria-hidden'); }
    });
  }
  function modal(el) {
    var last = null, sel = 'button,[href],input,select,textarea,[tabindex]:not([tabindex="-1"])';
    function items() { return all(sel, el).filter(function (x) { return !x.disabled && x.offsetParent !== null; }); }
    function open(focusEl, returnTo) {
      if (el.hidden) last = returnTo || document.activeElement;
      el.hidden = false; el.setAttribute('open', ''); document.body.style.overflow = 'hidden'; setInert(true);
      var f = focusEl || items()[0]; if (f) f.focus();
    }
    function close() {
      el.hidden = true; el.removeAttribute('open'); document.body.style.overflow = ''; setInert(false);
      if (last && last.focus) last.focus(); last = null;
    }
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !el.hidden) { e.preventDefault(); close(); } });
    el.addEventListener('keydown', function (e) {
      if (e.key !== 'Tab') return;
      var f = items(); if (!f.length) return;
      var i = f.indexOf(document.activeElement);
      if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); } else if (!e.shiftKey && (i === f.length - 1 || i < 0)) { e.preventDefault(); f[0].focus(); }
    });
    el.addEventListener('click', function (e) { if (e.target === el) close(); });
    return { open: open, close: close };
  }

  /* ---- quote list ---- */
  var KEY = 'ff_quote_list';
  function validItem(x) {
    return x && typeof x === 'object' && /^\d{8,14}$/.test(String(x.ean)) && typeof x.title === 'string' && x.title.length <= 200 &&
      Number.isInteger(x.qty) && x.qty >= 1 && x.qty <= 999;
  }
  function load() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || '[]'); if (!Array.isArray(v)) return [];
      var out = [], by = {};
      v.filter(validItem).forEach(function (x) {
        var k = String(x.ean);
        if (by[k]) { by[k].qty = Math.min(999, by[k].qty + x.qty); } else { by[k] = { ean: k, title: x.title, qty: Math.min(999, x.qty) }; out.push(by[k]); }
      });
      return out;
    } catch (e) { return []; }
  }
  function save(q) { localStorage.setItem(KEY, JSON.stringify(q)); }
  function badge() { var n = load().length, el = $('quote-count'); if (el) el.textContent = n ? '(' + n + ')' : ''; }

  var tt = null;
  function toast(msg, ok) {
    var pdp = [$('bb-toast'), $('sticky-toast')].filter(Boolean);
    if (pdp.length) {
      pdp.forEach(function (x) { x.textContent = msg; x.style.color = ok ? '' : 'var(--red)'; });
      clearTimeout(tt); tt = setTimeout(function () { pdp.forEach(function (x) { x.textContent = ''; }); }, 5000);
      return;
    }
    var el = $('toast'); if (!el) return;
    el.textContent = msg; el.className = 'toast is-on' + (ok ? '' : ' is-err');
    clearTimeout(tt); tt = setTimeout(function () { el.className = 'toast'; el.textContent = ''; }, 5000);
  }

  var qp = $('quote-panel'), QP = qp ? modal(qp) : null;
  function qpStatus(m) { var el = $('qp-status'); if (el) el.textContent = m; }
  function mailBody(q) {
    return q.map(function (x) { return x.qty + ' x ' + x.title + ' (EAN ' + x.ean + ')'; }).join('\r\n') +
      '\r\n\r\n' + t('bodyTail', 'Please quote trade pricing, availability and lead time.') +
      '\r\n\r\n' + t('bodyFields', 'Company:\nContact name:\nDelivery postcode:\nVAT number:\nNeeded by:').replace(/\r?\n/g, '\r\n');
  }
  function renderPanel() {
    var q = load(), ul = $('qp-list'), em = $('qp-empty'), send = $('qp-send'); if (!ul) return;
    ul.innerHTML = '';
    q.forEach(function (x, i) {
      var li = document.createElement('li'), sp = document.createElement('span'), rm = document.createElement('button'), qty = document.createElement('input');
      sp.textContent = x.title + ' (EAN ' + x.ean + ')';
      rm.type = 'button'; rm.className = 'qp__rm'; rm.textContent = t('remove', 'Remove'); rm.setAttribute('aria-label', t('remove', 'Remove') + ' ' + x.title);
      rm.addEventListener('click', function () {
        q.splice(i, 1); var saved = true; try { save(q); } catch (e) { saved = false; }
        badge(); renderPanel();
        var nx = ul.querySelectorAll('.qp__rm'); (nx[Math.min(i, nx.length - 1)] || $('qp-close')).focus();
        qpStatus(saved ? fmt(t('removed', 'Removed %s.'), x.title) + ' ' + fmt(t('left', '%d items left.'), q.length) : t('blocked', 'Could not save in this browser (storage blocked).'));
      });
      qty.type = 'number'; qty.min = '1'; qty.max = '999'; qty.step = '1'; qty.value = x.qty; qty.className = 'qp__qty';
      qty.setAttribute('aria-label', fmt(t('qtyFor', 'Quantity for %s'), x.title));
      qty.addEventListener('change', function () {
        var n = Number(qty.value);
        if (!/^\d+$/.test(String(qty.value).trim()) || !(n >= 1 && n <= 999)) { qty.value = x.qty; qpStatus(t('qtyRule', 'Quantity must be a whole number from 1 to 999.')); return; }
        q[i].qty = n; var saved = true; try { save(q); } catch (e) { saved = false; }
        badge(); qpStatus(saved ? fmt(t('qtySet', 'Quantity for %1$s set to %2$d.'), x.title, n) : t('blocked', 'Could not save in this browser (storage blocked).'));
        renderPanel(); var f = ul.querySelectorAll('.qp__qty'); if (f[i]) f[i].focus();
      });
      li.appendChild(qty); li.appendChild(sp); li.appendChild(rm); ul.appendChild(li);
    });
    if (em) em.hidden = q.length > 0;
    if (send) {
      send.hidden = q.length === 0;
      /* RFC 6068: the body is ONE value, percent-encoded once (titles cannot inject &bcc=) */
      if (EMAIL) send.href = 'mailto:' + EMAIL + '?subject=' + encodeURIComponent(fmt(t('subject', 'Quote request (%d items)'), q.length)) + '&body=' + encodeURIComponent(mailBody(q));
    }
  }
  var qo = $('quote-open');
  if (qo && QP) {
    qo.addEventListener('click', function () { renderPanel(); QP.open($('qp-close'), this); });
    var qc = $('qp-close'); if (qc) qc.addEventListener('click', QP.close);
  }
  function qtyFrom(b) {
    var ref = b.getAttribute('data-qty-from'); if (!ref) return null;
    return /^[.#]/.test(ref) ? document.querySelector(ref) : $(ref);
  }
  function addQuote(b) {
    var inp = qtyFrom(b), raw = inp ? inp.value : '1', qty = Number(raw);
    if (!/^\d+$/.test(String(raw).trim()) || !(qty >= 1 && qty <= 999)) {
      if (inp && inp.setCustomValidity) { inp.setCustomValidity(t('qtyRule', 'Enter a whole number from 1 to 999')); inp.reportValidity(); inp.focus(); }
      toast(t('qtyRule', 'Quantity must be a whole number from 1 to 999.'), false); return;
    }
    if (inp && inp.setCustomValidity) inp.setCustomValidity('');
    var q = load(), ean = b.getAttribute('data-ean'), hit = q.filter(function (x) { return x.ean === ean; })[0];
    if (hit && hit.qty + qty > 999) { toast(fmt(t('maxLine', 'Your quote list already holds %d of this item; the maximum per line is 999.'), hit.qty), false); return; }
    var row = b.closest && b.closest('.row'), h = row && row.querySelector('.row__ttl');
    var title = (b.getAttribute('data-title') || (h ? h.textContent : '') || 'Item').trim().slice(0, 200);
    if (hit) hit.qty += qty; else q.push({ ean: ean, title: title, qty: qty });
    try { save(q); } catch (e) { toast(t('blocked', 'Could not save in this browser (storage blocked).'), false); return; }
    badge(); toast(fmt(t('addedQty', 'Added %d to your quote list.'), qty), true);
  }
  document.addEventListener('click', function (e) { var b = e.target.closest && e.target.closest('.js-quote'); if (b) { e.preventDefault(); addQuote(b); } });
  badge();

  /* ---- site chrome: footer quote links open the panel; basket count from the Store API ---- */
  all('[data-quote-open]').forEach(function (a) {
    if (a.hidden && qo) a.hidden = false;
    a.addEventListener('click', function (e) { if (qo) { e.preventDefault(); qo.click(); } });
  });
  (function () {
    var el = document.querySelector('[data-cart-count]'); if (!el || !D.store || !window.fetch) return;
    try { if (new URL(D.store, location.href).origin !== location.origin) return; } catch (e) { return; }
    function paint(n) { el.textContent = n > 0 ? '(' + n + ')' : ''; }
    var headers = { Accept: 'application/json' };
    if (D.storeNonce) headers['X-WP-Nonce'] = D.storeNonce;
    function refresh() {
      fetch(D.store, { credentials: 'same-origin', headers: headers })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (c) { if (c && typeof c.items_count === 'number') paint(c.items_count); })
        .catch(function () {});
    }
    refresh();
    if (window.jQuery) window.jQuery(document.body).on('updated_cart_totals updated_checkout removed_from_cart added_to_cart updated_wc_div', refresh);
  })();

  /* ---- sort: a real URL, submitted on change ---- */
  var so = $('sort'); if (so && so.form) so.addEventListener('change', function () { so.form.submit(); });

  /* ---- refinements: the panel toggle (phones/tablets) and facets over the loaded rows ---- */
  var rt = $('ref-toggle'), ref = $('ref');
  if (rt && ref) rt.addEventListener('click', function () { var o = ref.hasAttribute('open'); if (o) ref.removeAttribute('open'); else ref.setAttribute('open', ''); rt.setAttribute('aria-expanded', String(!o)); });
  function applyFacets() {
    var bs = all('[data-facet="brand"]:checked').map(function (i) { return i.value; }), ins = document.querySelector('[data-facet="instock"]:checked');
    var rows = all('#rows .row'), shown = 0;
    rows.forEach(function (r) {
      var ok = true;
      if (bs.length && bs.indexOf(r.getAttribute('data-brand') || '') < 0) ok = false;
      if (ins && r.getAttribute('data-stock') !== 'in') ok = false;
      r.hidden = !ok; if (ok) shown++;
    });
    var s = $('scroll-status'); if (s && (bs.length || ins)) s.textContent = fmt(t('filtered', '%1$d of %2$d loaded results match your filters.'), shown, rows.length);
  }
  document.addEventListener('change', function (e) { if (e.target && e.target.getAttribute && e.target.getAttribute('data-facet')) applyFacets(); });

  /* ---- unlimited scrolling over the REAL /page/N/ URLs: fetch the next page, lift its rows,
     append them; the address bar follows the page in view; the pager stays in the HTML ---- */
  (function () {
    var sc = $('scroll'), list = $('rows');
    if (!sc || !list || !('IntersectionObserver' in window) || !window.fetch || !window.DOMParser) return;
    var more = $('scroll-more'), st = $('scroll-status'), sen = $('scroll-sentinel'), pager = $('pager');
    var busy = false, page = +sc.getAttribute('data-page') || 1, of = +sc.getAttribute('data-of') || 1, next = sc.getAttribute('data-url') || '', marks = [];
    if (pager) pager.setAttribute('hidden', '');
    function sameOrigin(u) { try { return new URL(u, location.href).origin === location.origin; } catch (e) { return false; } }
    function finish() {
      if (more) more.setAttribute('hidden', ''); if (sen && sen.parentNode) sen.parentNode.removeChild(sen);
      var p = document.createElement('p'); p.className = 'scroll__end'; p.textContent = t('end', 'You have reached the end of the list.'); sc.appendChild(p);
    }
    function loadNext() {
      if (busy || !next || !sameOrigin(next)) return;
      busy = true; if (st) st.textContent = fmt(t('loading', 'Loading page %1$d of %2$d...'), page + 1, of);
      var url = next;
      fetch(url, { credentials: 'same-origin', headers: { Accept: 'text/html' } })
        .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.text(); })
        .then(function (html) {
          var doc = new DOMParser().parseFromString(html, 'text/html'), first = null;
          all('#rows > .row', doc).forEach(function (r) { var n = document.importNode(r, true); if (!first) first = n; list.appendChild(n); });
          page += 1;
          if (first) marks.push({ el: first, url: url, page: page });
          var c = $('strip-count'), nc = doc.getElementById('strip-count');
          if (c && nc) {
            var b0 = c.querySelector('b'), nb = nc.querySelector('b');
            if (b0 && nb) { var a = b0.textContent.split(/–|-/)[0], z = nb.textContent.split(/–|-/).pop(); b0.textContent = a + '–' + z; }
          }
          var nsc = doc.getElementById('scroll'); next = nsc ? (nsc.getAttribute('data-url') || '') : '';
          if (st) st.textContent = fmt(t('showing', 'Showing page %1$d of %2$d.'), page, of);
          if (!next) finish(); else if (more) { more.href = next; more.setAttribute('rel', 'next'); }
          applyFacets(); recycle(); busy = false;
        })
        .catch(function () { if (st) st.textContent = t('loadFail', 'Could not load the next page. Use the button or the page links below.'); if (pager) pager.removeAttribute('hidden'); busy = false; next = ''; });
    }
    if (more) more.addEventListener('click', function (e) { if (!next) return; e.preventDefault(); loadNext(); });
    if (sen) new IntersectionObserver(function (en) { if (en[0].isIntersecting) loadNext(); }, { rootMargin: '150% 0px' }).observe(sen);
    var io = new IntersectionObserver(function (en) {
      en.forEach(function (x) {
        if (!x.isIntersecting || x.boundingClientRect.top > window.innerHeight * 0.5) return;
        var m = marks.filter(function (k) { return k.el === x.target; })[0];
        if (m && location.href !== new URL(m.url, location.href).href && window.history && history.replaceState) history.replaceState({ page: m.page }, '', m.url);
      });
    }, { rootMargin: '0px 0px -50% 0px' });
    new MutationObserver(function () { marks.forEach(function (m) { io.observe(m.el); }); }).observe(list, { childList: true });
    /* rows far behind the reader skip rendering but stay in the DOM and the accessibility
       tree: content-visibility:auto (never hidden) paints them again as they scroll back in */
    var CAP = 6 * (D.perPage || 48);
    function recycle() {
      var rows = list.children; if (rows.length <= CAP) return;
      for (var i = 0; i < rows.length - CAP; i++) { rows[i].style.contentVisibility = 'auto'; rows[i].style.containIntrinsicSize = 'auto 228px'; }
    }
  })();

  /* ---- search refine: extra words narrow the loaded rows; submit searches the catalogue ---- */
  (function () {
    var inp = $('refine-q'), st = $('refine-status'); if (!inp) return;
    var base = (inp.getAttribute('data-q') || '').toLowerCase().trim();
    inp.addEventListener('input', function () {
      var words = inp.value.toLowerCase().trim(); if (base && words.indexOf(base) === 0) words = words.slice(base.length);
      var toks = words.split(/\s+/).filter(Boolean), rows = all('#rows .row'), n = 0;
      rows.forEach(function (r) {
        var txt = r.textContent.toLowerCase(), ok = toks.every(function (w) { return txt.indexOf(w) > -1; });
        if (ok || !toks.length) { r.removeAttribute('data-refine-out'); n++; } else r.setAttribute('data-refine-out', '');
      });
      if (st) st.textContent = toks.length ? fmt(t('refineMatch', '%1$d of %2$d loaded results contain those words.'), n, rows.length) : '';
    });
  })();

  /* ---- product gallery + lightbox on the full-size assets ---- */
  (function () {
    var thumbs = all('.gal__thumb'), main = $('gal-main'), count = $('gal-count'), cur = 0; if (!main) return;
    function show(i) {
      var b = thumbs[i]; if (!b) return; cur = i;
      var ss = b.getAttribute('data-srcset'); if (ss) main.setAttribute('srcset', ss); else main.removeAttribute('srcset');
      main.src = b.getAttribute('data-src'); main.width = +b.getAttribute('data-w') || main.width; main.height = +b.getAttribute('data-h') || main.height;
      main.alt = b.getAttribute('data-alt') || main.alt;
      if (count) count.textContent = (i + 1) + ' / ' + thumbs.length;
      thumbs.forEach(function (x, k) { var on = k === i; x.classList.toggle('is-on', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    }
    thumbs.forEach(function (b, i) { b.addEventListener('click', function () { show(i); }); });
    var lbx = $('lbx'), li = $('lbx-img'), lc = $('lbx-count'), zoom = $('gal-zoom'); if (!lbx || !li || !thumbs.length) return;
    var LB = modal(lbx);
    function showFull(i) {
      if (!thumbs[i]) return; cur = i; li.src = thumbs[i].getAttribute('data-full') || thumbs[i].getAttribute('data-src');
      li.alt = thumbs[i].getAttribute('data-alt') || ''; if (lc) lc.textContent = (i + 1) + ' / ' + thumbs.length; show(i);
    }
    function openLb(trigger) { showFull(cur); LB.open($('lbx-close'), trigger || zoom); }
    var stage = $('gal-stage'); if (stage) stage.addEventListener('click', function (e) { if (e.target !== zoom) openLb(zoom); });
    if (zoom) zoom.addEventListener('click', function () { openLb(this); });
    $('lbx-close').addEventListener('click', LB.close);
    $('lbx-prev').addEventListener('click', function () { showFull((cur - 1 + thumbs.length) % thumbs.length); });
    $('lbx-next').addEventListener('click', function () { showFull((cur + 1) % thumbs.length); });
    lbx.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') showFull((cur - 1 + thumbs.length) % thumbs.length);
      if (e.key === 'ArrowRight') showFull((cur + 1) % thumbs.length);
    });
  })();

  /* ---- documents: the PDF is fetched only when its row is opened ---- */
  all('details.doc').forEach(function (dt) {
    dt.addEventListener('toggle', function () {
      if (!dt.open) return; var f = dt.querySelector('iframe.doc__view');
      if (f && !f.getAttribute('src') && f.getAttribute('data-src')) f.setAttribute('src', f.getAttribute('data-src'));
    });
  });

  /* ---- spec filter ---- */
  (function () {
    var sq = $('spec-q'); if (!sq) return;
    sq.addEventListener('input', function () {
      var q = sq.value.trim().toLowerCase(), shown = 0, total = 0;
      all('.spec details').forEach(function (d) {
        var hit = 0;
        all('tbody tr', d).forEach(function (tr) { total++; var m = !q || tr.textContent.toLowerCase().indexOf(q) > -1; tr.hidden = !m; if (m) { hit++; shown++; } });
        d.hidden = !!(q && !hit); if (q && hit) d.open = true;
      });
      var c = $('spec-count'); if (c) c.textContent = q ? fmt(t('specMatch', '%1$d of %2$d rows match'), shown, total) : '';
    });
  })();

  /* ---- shared tokeniser (the PDP buyer Q&A's stop list and singular fallback) ---- */
  var STOP = {};
  ('the a an is are it this that does do can i you of for to and or with in on my have has what which how many much there any get need would will ' +
    'should could when where who its they them their me about please tell if be take takes use uses using fit fits come comes got give ' +
    'support supports supported compatible work works capable').split(' ').forEach(function (w) { STOP[w] = 1; });
  function toks(s) { return (s || '').toLowerCase().split(/[^a-z0-9]+/).filter(function (w) { return w.length > 1 && !STOP[w]; }); }
  function sing(w) { return (w.length > 3 && w.slice(-1) === 's') ? w.slice(0, -1) : null; }
  function inStr(h, w) { var s = sing(w); return h.indexOf(w) > -1 || (s && h.indexOf(s) > -1); }
  function inWords(ws, w) { var s = sing(w); return ws.some(function (h) { return h.indexOf(w) === 0 || (s && h.indexOf(s) === 0); }); }
  function scoreFacts(index, tk) {
    return index.map(function (e) {
      var nm = (e.q || '').toLowerCase(), val = (e.a || '').toLowerCase(), sc = 0, m = 0, named = 0;
      tk.forEach(function (w) { var a = inStr(nm, w), b = inStr(val, w); if (a) { sc += 3; named++; } if (b) sc += 1; if (a || b) m++; });
      return { e: e, sc: sc, ok: (m / tk.length) >= 0.6 && (named > 0 || m >= 2 || (tk.length === 1 && sc > 0)) };
    });
  }

  /* ---- product Q&A: answer from the page's own facts, then hand off to a person ---- */
  (function () {
    var qq = $('qa-q'), qr = $('qa-results'), qs = $('qa-status'), qsend = $('qa-send'); if (!qq || !qr) return;
    var QA = null, subj = qq.getAttribute('data-subject') || '', refLine = qq.getAttribute('data-ref') || '';
    function index() {
      if (QA) return QA; QA = [];
      all('.spec details').forEach(function (d) {
        var sum = d.querySelector('summary'), g = sum && sum.firstChild ? sum.firstChild.textContent.trim() : '';
        all('tbody tr', d).forEach(function (tr) { var th = tr.querySelector('th'), td = tr.querySelector('td'); if (th && td) QA.push({ q: th.textContent.trim(), a: td.textContent.trim(), s: g, h: 'specs' }); });
      });
      all('.faq dt').forEach(function (dt) {
        var dd = dt.nextElementSibling; if (!dd) return; var src = dd.querySelector('.faq__src'), txt = dd.textContent;
        if (src) txt = txt.replace(src.textContent, '');
        QA.push({ q: dt.textContent.trim(), a: txt.trim(), s: src ? src.textContent : '', h: 'faq' });
      });
      all('#about li').forEach(function (li) { QA.push({ q: li.textContent.trim(), a: '', s: '', h: 'about' }); });
      all('#box li').forEach(function (li) { QA.push({ q: 'In the box', a: li.textContent.trim(), s: '', h: 'box' }); });
      return QA;
    }
    qq.addEventListener('input', function () {
      var q = qq.value.trim(), tk = toks(q);
      if (qsend && EMAIL) qsend.href = 'mailto:' + EMAIL + '?subject=' + encodeURIComponent(subj) + (q ? '&body=' + encodeURIComponent(q + '\r\n\r\n' + refLine) : '');
      if (!tk.length) { qr.innerHTML = ''; if (qs) qs.textContent = ''; return; }
      var scored = scoreFacts(index(), tk);
      var hits = scored.filter(function (x) { return x.ok; }).sort(function (a, b) { return b.sc - a.sc; }).slice(0, 6), answered = hits.length > 0;
      if (!answered) hits = scored.filter(function (x) { return x.sc > 0; }).sort(function (a, b) { return b.sc - a.sc; }).slice(0, 3);
      qr.innerHTML = '';
      hits.forEach(function (h) {
        var li = document.createElement('li'), b = document.createElement('b'), d = document.createElement('span'), a = document.createElement('a');
        b.textContent = h.e.q; d.textContent = h.e.a; a.textContent = h.e.s || h.e.h; a.href = '#' + h.e.h; a.className = 'qa__src';
        if (!answered) li.className = 'is-near';
        li.appendChild(b); li.appendChild(d); li.appendChild(a); qr.appendChild(li);
      });
      if (qs) qs.textContent = answered ? fmt(t('qaAnswered', '%d answers on this page'), hits.length) : (hits.length ? t('qaNear', 'Nothing on this page answers that.') : t('qaNone', 'Nothing on this page answers that.'));
    });
  })();

  /* ---- copy a reference (the contact-page hand-off): Clipboard API, else select the text ---- */
  all('[data-copy]').forEach(function (b) {
    var src = $(b.getAttribute('data-copy')), st = $('qa-copy-status'); if (!src) return; b.hidden = false;
    function say(m) { if (st) st.textContent = ' ' + m; }
    function pick() { var r = document.createRange(), s = window.getSelection(); r.selectNodeContents(src); s.removeAllRanges(); s.addRange(r); }
    function manual() { pick(); var ok = false; try { ok = document.execCommand('copy'); } catch (e) { ok = false; } say(ok ? t('copied', 'Reference copied.') : t('copyManual', 'Reference selected - press Ctrl+C to copy it.')); }
    b.addEventListener('click', function () {
      /* select first, so the reference is ready to copy even if the Clipboard API never answers */
      var txt = src.textContent.trim();
      if (navigator.clipboard && window.isSecureContext) {
        pick(); say(t('copyManual', 'Reference selected - press Ctrl+C to copy it.'));
        navigator.clipboard.writeText(txt).then(function () { say(t('copied', 'Reference copied.')); }, function () {});
      } else manual();
    });
  });

  /* ---- home hero strip: autoplay only without reduced motion; pause, dots, arrows ---- */
  (function () {
    var hx = $('featured'); if (!hx) return;
    var vp = $('hx-track'); if (!vp) return;
    var tiles = [].slice.call(vp.children), n = vp.querySelectorAll('.hx__tile:not([data-clone])').length;
    var ctl = all('[data-hx-ctl]', hx); if (n < 2 || !ctl.length) return;
    var pb = $('hx-pause'), dots = all('.hx__dot', hx), timer = null, hover = false, away = false, DELAY = 7000,
      reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches), playing = !reduce, raf = 0, seq = 0;
    ctl.forEach(function (c) { c.hidden = false; }); hx.classList.add('is-js');
    function x(i) { return tiles[i].offsetLeft - tiles[0].offsetLeft; }
    function max() { return vp.scrollWidth - vp.clientWidth; }
    function cur() { var s = vp.scrollLeft, b = 0, d = 1e9; tiles.forEach(function (tl, i) { var q = Math.abs(x(i) - s); if (q < d) { d = q; b = i; } }); return b; }
    function vis() { var w = x(1) || 1; return Math.max(1, Math.round((vp.clientWidth + (w - tiles[0].offsetWidth)) / w)); }
    function go(i, smooth) {
      var tg = Math.min(x(Math.max(0, Math.min(i, tiles.length - 1))), max()), my = ++seq;
      vp.scrollTo({ left: tg, behavior: (smooth && !reduce) ? 'smooth' : 'auto' });
      if (smooth) setTimeout(function () { if (my === seq && Math.abs(vp.scrollLeft - tg) > 2) vp.scrollTo({ left: tg, behavior: 'auto' }); }, 900);
    }
    function paint() {
      var c = cur(), v = vis();
      dots.forEach(function (d, k) {
        var on = false; for (var j = c; j < c + v && j < tiles.length; j++) { if (j % n === k) on = true; }
        d.classList.toggle('is-vis', on); if (k === c % n) d.setAttribute('aria-current', 'true'); else d.removeAttribute('aria-current');
      });
    }
    function next() { var c = cur(); if (vp.scrollLeft >= max() - 2) go(0, true); else go(c + 1, true); }
    function prev() { var c = cur(); if (c <= 0) go(tiles.length - 1, true); else go(c - 1, true); }
    function sync() {
      clearInterval(timer); timer = null; var run = playing && !hover && !away;
      if (run) timer = setInterval(next, DELAY);
      vp.setAttribute('aria-live', run ? 'off' : 'polite');
      if (pb) { pb.setAttribute('aria-label', playing ? t('pause', 'Pause slideshow') : t('play', 'Play slideshow')); pb.classList.toggle('is-paused', !playing); }
    }
    function stop() { if (playing) { playing = false; sync(); } }
    if (pb) pb.addEventListener('click', function () { playing = !playing; sync(); });
    var pv = hx.querySelector('.hx__prev'), nx = hx.querySelector('.hx__next');
    if (pv) pv.addEventListener('click', function () { stop(); prev(); });
    if (nx) nx.addEventListener('click', function () { stop(); next(); });
    dots.forEach(function (d, k) { d.addEventListener('click', function () { stop(); go(k, true); }); });
    vp.addEventListener('scroll', function () { if (raf) return; raf = requestAnimationFrame(function () { raf = 0; paint(); }); }, { passive: true });
    ['pointerdown', 'wheel', 'touchstart'].forEach(function (ev) { vp.addEventListener(ev, function () { seq++; stop(); }, { passive: true }); });
    hx.addEventListener('mouseenter', function () { hover = true; sync(); });
    hx.addEventListener('mouseleave', function () { hover = false; sync(); });
    hx.addEventListener('focusin', function (e) { if (e.target !== pb) stop(); });
    hx.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return; e.preventDefault(); stop();
      if (e.key === 'ArrowRight') next(); else prev();
    });
    document.addEventListener('visibilitychange', function () { away = document.hidden; sync(); });
    window.addEventListener('resize', paint);
    paint(); sync();
  })();

  /* ---- product rail chevrons ---- */
  (function () {
    var r = $('rl-track'); if (!r) return;
    var p = document.querySelector('.rl__prev'), nx = document.querySelector('.rl__next'); if (!p || !nx) return;
    function st() { var m = r.scrollWidth - r.clientWidth; p.disabled = r.scrollLeft <= 2; nx.disabled = r.scrollLeft >= m - 2; }
    p.hidden = false; nx.hidden = false;
    p.addEventListener('click', function () { r.scrollBy({ left: -r.clientWidth * 0.9, behavior: 'smooth' }); });
    nx.addEventListener('click', function () { r.scrollBy({ left: r.clientWidth * 0.9, behavior: 'smooth' }); });
    r.addEventListener('scroll', st, { passive: true }); window.addEventListener('resize', st); st();
  })();

  /* ---- home quote card: the visitor's own quote list, this browser only ---- */
  (function () {
    var c = $('quote-card'); if (!c) return;
    var v = load(); if (!v.length) return;
    var h = c.querySelector('[data-qc-h]'), q = c.querySelector('.cd__quad'), m = c.querySelector('.cd__more'); if (!h || !q || !m) return;
    h.textContent = t('continueQL', 'Continue with your quote list');
    var ul = document.createElement('ul'); ul.className = 'cd__qlist';
    v.slice(0, 4).forEach(function (i) { var li = document.createElement('li'), s = document.createElement('small'); li.textContent = i.title.slice(0, 200); s.textContent = fmt(t('qty', 'Qty %d'), i.qty); li.appendChild(s); ul.appendChild(li); });
    q.parentNode.replaceChild(ul, q);
    var b = document.createElement('button'); b.type = 'button'; b.className = 'btn btn--primary cd__qbtn'; b.textContent = fmt(t('openQL', 'Open your quote list (%d)'), v.length);
    b.addEventListener('click', function () { if (qo) qo.click(); });
    m.parentNode.replaceChild(b, m);
  })();

  /* ---- automated helper: answers ONLY from this page and the published terms --------------
     Future endpoint (inactive while the panel's data-assistant-endpoint is empty). When set to
     a same-origin URL, free-text questions are sent as
       POST <endpoint>  Content-Type: application/json  credentials: same-origin
       {"page": kind, "question": "<= 200 chars", "context": {url, title, kind, q, name, quote_eans[]}}
     and the text/plain response is streamed into the reply as plain text (textContent, never
     HTML), aria-busy on the log until done. Non-2xx, an empty body, a network error or 20 s
     without completion falls back to the local answer. The server owns the facts, the
     automated-answer label, rate limits, logging and human escalation; it must not state a
     price, stock count, delivery date or compatibility the page does not carry. */
  (function () {
    var slot = $('assistant-slot'), panel = $('as-panel'), launch = $('as-launch'); if (!slot || !panel || !launch) return;
    var log = $('as-log'), form = $('as-form'), qi = $('as-q'), mail = $('as-mail'), C = D.copy || {}, INT = D.intents || [];
    var KIND = slot.getAttribute('data-page') || '', CTX = {}, mode = '';
    try { CTX = JSON.parse(slot.getAttribute('data-ctx') || '{}') || {}; } catch (e) { CTX = {}; }
    var EP = (panel.getAttribute('data-assistant-endpoint') || '').trim();
    if (EP) { try { if (new URL(EP, location.href).origin !== location.origin) EP = ''; } catch (e) { EP = ''; } }
    function el(tag, cls, txt) { var n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
    function para(child) { if (!child) return null; var p = el('p'); p.appendChild(child); return p; }
    function mailto(s, b) { return 'mailto:' + EMAIL + '?subject=' + encodeURIComponent(s) + '&body=' + encodeURIComponent(b); }
    /* the human route: the prefilled email, else the contact page; '' when neither exists */
    function personHref(q) { return EMAIL ? mailto(C.mail_subject || 'Question from the website', (q ? q + '\r\n\r\n' : '') + 'Page: ' + location.href) : (D.contact || ''); }
    function personLink(q, label) { var h = personHref(q); if (!h) return null; var a = el('a', 'as__person', label || C.more); a.href = h; return a; }
    function scrollLog() { log.scrollTop = log.scrollHeight; }
    function say(nodes) { var box = el('div', 'as__a'); nodes.forEach(function (n) { if (n) box.appendChild(n); }); log.appendChild(box); scrollLog(); return box; }
    function who(k) { return el('p', 'as__who', C[k]); }
    function open(intent) { if (panel.hidden) { panel.hidden = false; launch.setAttribute('aria-expanded', 'true'); } if (intent) run(intent); qi.focus(); }
    function close() { panel.hidden = true; launch.setAttribute('aria-expanded', 'false'); launch.focus(); }
    launch.hidden = false;
    launch.addEventListener('click', function () { if (panel.hidden) open(); else close(); });
    $('as-close').addEventListener('click', close);
    panel.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); close(); } });
    all('[data-intent]', panel).forEach(function (b) { b.addEventListener('click', function () { run(b.getAttribute('data-intent')); }); });
    all('[data-as-open]').forEach(function (b) { b.hidden = false; b.addEventListener('click', function (e) { e.preventDefault(); open(b.getAttribute('data-as-open')); }); });
    function quote() {
      var n = load().length, ps = [who('from_page'), el('p', '', n ? (C.quote_holds + ' ' + n + '.') : C.quote_empty), el('p', '', C.quote_saved)];
      if (qo) { var b = el('button', 'btn btn--secondary as__btn', C.quote_open); b.type = 'button'; b.addEventListener('click', function () { qo.click(); }); ps.push(b); }
      say(ps);
    }
    var QA = null;
    function qaIndex() {
      if (QA) return QA; QA = []; var seen = {};
      function add(q, a, s) { a = (a || '').trim(); if (q && a && !seen[a]) { seen[a] = 1; QA.push({ q: q.trim(), a: a, s: (s || '').replace(/^Source:\s*/, '').trim() }); } }
      all('.faq dt').forEach(function (dt) { var dd = dt.nextElementSibling; if (!dd) return; var s = dd.querySelector('.faq__src'), a = dd.textContent; if (s) a = a.replace(s.textContent, ''); add(dt.textContent, a, s ? s.textContent : ''); });
      all('.trade > div').forEach(function (d) { var h = d.querySelector('h3'), p = d.querySelector('p'), s = d.querySelector('small'); if (h && p) add(h.textContent, p.textContent, s ? s.textContent : ''); });
      all('.ft__term').forEach(function (d) { var h = d.querySelector('h3'), p = d.querySelector('p'), s = d.querySelector('a'); if (h && p) add(h.textContent, p.textContent, s ? s.textContent : ''); });
      all('template[data-terms]', panel).forEach(function (tp) {
        all('.as__term', tp.content).forEach(function (d) { var b = d.querySelector('[data-label]'), p = d.querySelector('[data-text]'), c = d.querySelector('.as__cite'); if (b && p) add(b.textContent.replace(/\.$/, ''), p.textContent, c ? c.textContent : ''); });
      });
      return QA;
    }
    function qaSearch(tk) { return scoreFacts(qaIndex(), tk).filter(function (x) { return x.ok; }).sort(function (a, b) { return b.sc - a.sc; }).slice(0, 3); }
    function finderIndex() {
      var out = [], seen = {};
      function add(n, h, m, k) { n = (n || '').replace(/\s+/g, ' ').trim(); if (!n || !h || seen[h]) return; seen[h] = 1; out.push({ n: n, h: h, w: toks(n + ' ' + (m || '')), nw: toks(n), k: k }); }
      all('#rows .row').forEach(function (r) { var a = r.querySelector('.row__ttl a'); if (!a) return; add(a.textContent, a.getAttribute('href'), all('.row__facts b', r).map(function (b) { return b.textContent; }).join(' '), 'p'); });
      all('.tree a').forEach(function (a) { var s = a.querySelector('small'), n = a.textContent; if (s) n = n.replace(s.textContent, ''); add(n, a.getAttribute('href'), '', 'd'); });
      all('a[data-dept]').forEach(function (a) { add(a.getAttribute('data-dept'), a.getAttribute('href'), '', 'd'); });
      all('.ft__stock-list a span:first-child').forEach(function (sp) { add(sp.textContent, sp.parentNode.getAttribute('href'), '', 'd'); });
      return out;
    }
    function findRows(tk) {
      if (!tk.length) return [];
      return finderIndex().filter(function (x) { return tk.every(function (w) { return inWords(x.w, w); }); })
        .map(function (x) { var sc = 0; tk.forEach(function (w) { if (inWords(x.nw, w)) sc++; }); return { x: x, sc: sc }; })
        .sort(function (a, b) { return b.sc - a.sc; }).slice(0, 6).map(function (r) { return r.x; });
    }
    function searchLink(q) { var a = el('a', '', C.find_search); a.href = (D.search || '/?post_type=product') + '&s=' + encodeURIComponent(q); return a; }
    function showRows(q, rows) {
      var ul = el('ul', 'as__list');
      rows.forEach(function (x) { var li = el('li'), a = el('a', '', x.n); a.href = x.h; li.appendChild(a); ul.appendChild(li); });
      say([who('from_page'), el('p', '', rows[0].k === 'd' ? C.find_depts : C.find_hits), ul, para(personLink(q))]);
    }
    function none(q) { say([who('from_page'), el('p', '', C.find_none), para(searchLink(q)), para(personLink(q, C.ask_person))]); }
    function find(q, tk) { var r = findRows(tk); if (r.length) showRows(q, r); else none(q); }
    function unsure(q) { say([who('from_page'), el('p', '', C.unsure), para(personLink(q, C.email_q)), toks(q).length ? para(searchLink(q)) : null]); }
    function terms(id, q) { var tp = $('as-t-' + id); if (!tp) { unsure(q); return; } var box = say([]); box.appendChild(tp.content.cloneNode(true)); var pl = para(personLink(q)); if (pl) box.appendChild(pl); scrollLog(); }
    function run(id) {
      var it = INT.filter(function (x) { return x.id === id; })[0]; if (!it) return; mode = '';
      log.appendChild(el('p', 'as__q', it.label));
      if (id === 'find') { mode = 'find'; say([who('from_page'), el('p', '', C.find_prompt)]); qi.focus(); return; }
      if (id === 'quote') { quote(); return; }
      terms(id, '');
    }
    function local(q) {
      var tk = toks(q);
      if (mode === 'find') { mode = ''; find(q, tk); return; }
      var best = null, bs = 0;
      if (/\b(quote list|my list|basket|cart)\b/i.test(q)) { best = INT.filter(function (x) { return x.id === 'quote'; })[0]; bs = 1; }
      else INT.forEach(function (it) { var s = 0; tk.forEach(function (w) { if (it.kw.indexOf(w) > -1 || (sing(w) && it.kw.indexOf(sing(w)) > -1)) s++; }); if (s > bs) { bs = s; best = it; } });
      if (best && best.id === 'find') { var rest = tk.filter(function (w) { return best.kw.indexOf(w) < 0; }); find(q, rest.length ? rest : tk); return; }
      if (best) { if (best.id === 'quote') quote(); else terms(best.id, q); return; }
      var hits = tk.length ? qaSearch(tk) : [];
      if (hits.length) {
        var nodes = [who('from_page')];
        hits.forEach(function (h) { var p = el('p'); p.appendChild(el('b', '', h.e.q + ' ')); p.appendChild(document.createTextNode(h.e.a)); nodes.push(p); if (h.e.s) nodes.push(el('p', 'as__cite', 'Source: ' + h.e.s)); });
        nodes.push(para(personLink(q))); say(nodes); return;
      }
      var r = findRows(tk); if (r.length) { showRows(q, r); return; }
      unsure(q);
    }
    function ctxOut() { return { url: location.href, title: document.title, kind: KIND, q: CTX.q || '', name: CTX.name || '', quote_eans: load().map(function (x) { return String(x.ean); }) }; }
    function remote(q) {
      var p = el('p'), box = say([who('from_server'), p]), ctl = window.AbortController ? new AbortController() : null,
        tm = setTimeout(function () { if (ctl) ctl.abort(); }, 20000);
      log.setAttribute('aria-busy', 'true');
      fetch(EP, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, signal: ctl ? ctl.signal : undefined, body: JSON.stringify({ page: KIND, question: q, context: ctxOut() }) })
        .then(function (r) {
          if (!r.ok || !r.body) throw new Error('status ' + r.status);
          var rd = r.body.getReader(), dec = new TextDecoder();
          function pump() { return rd.read().then(function (x) { if (x.done) { p.textContent += dec.decode(); return; } p.textContent += dec.decode(x.value, { stream: true }); scrollLog(); return pump(); }); }
          return pump();
        })
        .then(function () { if (!p.textContent.trim()) throw new Error('empty'); var pl = para(personLink(q)); if (pl) box.appendChild(pl); })
        .catch(function () { if (box.parentNode) box.parentNode.removeChild(box); local(q); })
        .then(function () { clearTimeout(tm); log.removeAttribute('aria-busy'); scrollLog(); });
    }
    form.addEventListener('submit', function (e) {
      e.preventDefault(); var q = qi.value.replace(/\s+/g, ' ').trim().slice(0, 200); if (!q) return;
      qi.value = ''; log.appendChild(el('p', 'as__q', C.you + ': ' + q)); if (mail) { var ph = personHref(q); if (ph) mail.href = ph; }
      if (EP && window.fetch && window.TextDecoder && window.ReadableStream) remote(q); else local(q);
    });
  })();
})();
