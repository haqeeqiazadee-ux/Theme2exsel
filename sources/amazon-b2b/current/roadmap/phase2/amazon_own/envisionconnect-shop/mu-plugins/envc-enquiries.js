/* Envision Connect shop - trade enquiry flow (ported from envision-connect/mu-plugins/envision-enquiries.js, 2 Dec 2026).
   Globals are ENVC_SHOP_* so this file and the main store's script cannot overwrite each other.
   No cookie, no browser storage, no third-party request: everything here works on the page's own DOM and URL. */

/* "Talk to our sales team": links marked [data-envc-shop-person] (and theme2exsel's helper person links) open a choice of
   a WhatsApp chat or a call on the one sales number (founder ruling R23), with the written enquiry as the last option.
   The links keep their enquiry-page href, so a browser without <dialog> (or with this script blocked) still reaches a
   person. Numbers come from window.ENVC_SHOP_PERSON (envc-enquiries.php). Everything is built as DOM nodes with text. */
(function (root) {
  'use strict';
  var doc = root.document, P = root.ENVC_SHOP_PERSON;
  if (!P || !P.whatsapp || !doc || typeof root.HTMLDialogElement !== 'function') return;
  var NS = 'http://www.w3.org/2000/svg';
  var ICONS = {
    chat: 'M12 3C7 3 3 6.6 3 11c0 2.1.9 4 2.4 5.4L4.6 21l4.8-1.6c.8.2 1.7.4 2.6.4 5 0 9-3.6 9-8s-4-8.8-9-8.8z',
    phone: 'M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z'
  };
  var brand = String(P.brand || 'Envision Connect');
  function el(tag, cls, txt) { var n = doc.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  function icon(name) {
    var s = doc.createElementNS(NS, 'svg'), p = doc.createElementNS(NS, 'path');
    s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('class', 'envc-person__ico');
    p.setAttribute('d', ICONS[name]); s.appendChild(p); return s;
  }
  function option(cls, ico, title, sub, href, blank) {
    var a = el('a', 'envc-person__opt ' + cls); a.href = href;
    if (blank) { a.target = '_blank'; a.rel = 'noopener'; }
    var t = el('span', 'envc-person__txt'); t.appendChild(el('strong', '', title)); t.appendChild(el('small', '', sub));
    a.appendChild(icon(ico)); a.appendChild(t); return a;
  }
  function firstMessage() {
    var title = String(doc.title || '').split(/\s[|–-]\s/)[0].slice(0, 120);
    return 'Hello ' + brand + ', I have a question about ' + (title ? title + ' ' : 'this page ') + '(' + root.location.href.split('#')[0] + ')';
  }
  var dlg = null, waLink = null;
  function build() {
    dlg = el('dialog', 'envc-person');
    dlg.setAttribute('aria-labelledby', 'envc-shop-person-h');
    var x = el('button', 'envc-person__x'); x.type = 'button'; x.setAttribute('aria-label', 'Close'); x.textContent = '×';
    x.addEventListener('click', function () { dlg.close(); });
    dlg.appendChild(x);
    var h = el('h2', 'envc-person__h', 'Talk to our sales team'); h.id = 'envc-shop-person-h'; dlg.appendChild(h);
    dlg.appendChild(el('p', 'envc-person__lead', 'Real people at ' + brand + '. Choose how you want to reach us.'));
    var list = el('div', 'envc-person__opts');
    waLink = option('envc-person__opt--wa', 'chat', 'Chat on WhatsApp', 'Message our sales team · ' + (P.wa_shown || ''), P.whatsapp, true);
    list.appendChild(waLink);
    (P.phones || []).forEach(function (ph) {
      if (ph && /^\+\d{6,15}$/.test(String(ph.tel))) list.appendChild(option('envc-person__opt--call', 'phone', ph.label, ph.shown, 'tel:' + ph.tel, false));
    });
    dlg.appendChild(list);
    if (P.enquiry) {
      var alt = el('p', 'envc-person__alt', 'Prefer to write? ');
      var a = el('a', '', 'Send a trade enquiry'); a.href = P.enquiry; alt.appendChild(a); dlg.appendChild(alt);
    }
    dlg.addEventListener('click', function (e) {   // a click on the backdrop: outside the dialog's box
      if (e.target !== dlg) return;
      var r = dlg.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dlg.close();
    });
    doc.body.appendChild(dlg);
  }
  function open() {
    var panel = doc.getElementById('as-panel'), shut = doc.getElementById('as-close');
    if (panel && !panel.hidden && shut) shut.click();   // theme2exsel's helper panel closes so the choice stands alone
    if (!dlg) build();
    waLink.href = P.whatsapp + '?text=' + encodeURIComponent(firstMessage());
    if (!dlg.open) dlg.showModal();
  }
  root.ENVC_SHOP_OPEN_PERSON = open;
  doc.addEventListener('click', function (event) {
    var link = event.target && event.target.closest ? event.target.closest('#as-mail, a.as__person, [data-envc-shop-person]') : null;
    if (!link || event.defaultPrevented || event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    open();
  }, true);
}(window));

/* The product quantity box (theme2exsel's #bb-qty) travels to the enquiry form link. */
(function (root) {
  'use strict';
  var doc = root.document;
  if (!doc) return;
  doc.addEventListener('click', function (event) {
    if (event.defaultPrevented || event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var formLink = event.target && event.target.closest ? event.target.closest('a[href*="/trade-enquiry/"]') : null;
    var qty = doc.querySelector('#bb-qty');
    if (formLink && qty && /^\d{1,3}$/.test(qty.value) && Number(qty.value) > 0) {
      var withQty = new root.URL(formLink.href);
      withQty.searchParams.set('qty', qty.value);
      formLink.href = withQty.toString();
    }
  }, true);
}(window));

/* The postcode is required unless the delivery country is "Another country". */
(function (root) {
  'use strict';
  var doc = root.document;
  if (!doc) return;
  function run() {
    var c = doc.getElementById('envc-country'), p = doc.getElementById('envc-postcode');
    if (!c || !p) return;
    function sync() { p.required = c.value !== 'OTHER'; }
    c.addEventListener('change', sync); sync();
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', run); else run();
}(window));

/* Ad attribution travels with the visitor to the enquiry, without cookies or storage. On every page, links to
   /trade-enquiry/ on this site get the allow-listed utm_* / gclid / gbraid / wbraid / fbclid / msclkid parameters of the
   current URL (only those present, never twice, never on external links); on the form page they also go into hidden
   attr_<name> inputs, which envc-enquiry-record.php stores with the enquiry. Values: [A-Za-z0-9._~:+%-] only. */
(function (root) {
  'use strict';
  var KEYS = { utm_source: 100, utm_medium: 100, utm_campaign: 100, utm_term: 100, utm_content: 100, gclid: 255, gbraid: 255, wbraid: 255, fbclid: 255, msclkid: 255 };
  var FORM_PATH = /\/trade-enquiry\/?$/;
  function encode(value) {
    return encodeURIComponent(value).replace(/[!'()*]/g, function (c) { return '%' + c.charCodeAt(0).toString(16).toUpperCase(); });
  }
  function clean(value, max) {
    return String(value).replace(/[^A-Za-z0-9._~:+%-]/g, '').slice(0, max).replace(/%[0-9A-Fa-f]?$/, '');
  }
  function decode(value) { try { return decodeURIComponent(value); } catch (e) { return ''; } }
  function fromSearch(search) {
    var out = [], q;
    try { q = new root.URLSearchParams(String(search || '')); } catch (e) { return out; }
    Object.keys(KEYS).forEach(function (key) {
      var raw = q.get(key), value = raw ? clean(encode(raw), KEYS[key]) : '';
      if (value) out.push([key, value]);
    });
    return out;
  }
  function decorate(href, pairs, base) {
    if (!pairs.length || !href) return href;
    var u, origin;
    try { u = new root.URL(href, base); origin = new root.URL(base).origin; } catch (e) { return href; }
    if (u.origin !== origin || !/^https?:$/.test(u.protocol) || !FORM_PATH.test(u.pathname)) return href;
    var changed = false;
    pairs.forEach(function (p) {
      if (!u.searchParams.has(p[0])) { u.searchParams.append(p[0], decode(p[1])); changed = true; }
    });
    return changed ? u.toString() : href;
  }
  function decorateLinks(doc, pairs, base) {
    if (!pairs.length) return;
    Array.prototype.forEach.call(doc.querySelectorAll('a[href]'), function (a) {
      var href = a.getAttribute('href'), next = decorate(href, pairs, base);
      if (next !== href) a.setAttribute('href', next);
    });
  }
  function fillForms(doc, pairs) {
    Array.prototype.forEach.call(doc.querySelectorAll('form'), function (form) {
      var action = form.querySelector('input[name="action"]');
      if (!action || action.value !== 'envc_enquiry') return;
      pairs.forEach(function (p) {
        var name = 'attr_' + p[0];
        if (form.querySelector('input[name="' + name + '"]')) return;
        var input = doc.createElement('input');
        input.type = 'hidden'; input.name = name; input.value = p[1];
        form.appendChild(input);
      });
    });
  }
  root.ENVC_SHOP_ATTR = { keys: Object.keys(KEYS), fromSearch: fromSearch, decorate: decorate, decorateLinks: decorateLinks, fillForms: fillForms };
  var doc = root.document, loc = root.location;
  if (!doc || !loc || !doc.addEventListener) return;
  var pairs = fromSearch(loc.search);
  if (!pairs.length) return;
  function run() { fillForms(doc, pairs); decorateLinks(doc, pairs, loc.href); }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', run); else run();
  doc.addEventListener('click', function (event) {   // links built after load
    var link = event.target && event.target.closest ? event.target.closest('a[href]') : null;
    if (!link) return;
    var href = link.getAttribute('href'), next = decorate(href, pairs, loc.href);
    if (next !== href) link.setAttribute('href', next);
  }, true);
}(typeof window !== 'undefined' ? window : this));
