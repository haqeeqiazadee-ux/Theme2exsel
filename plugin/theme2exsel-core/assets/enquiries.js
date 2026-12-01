/**
 * theme2exsel Core - trade enquiries (front end).
 *
 * 1. "Ask a person": when the store has a WhatsApp number, the theme's person links open a choice of a WhatsApp chat,
 *    a call and the written enquiry. The links keep their own href, so a browser without <dialog> (or with this
 *    script blocked) still reaches a person.
 * 2. The theme's enquiry email links (quote list "Send", basket quote, product question) go to the enquiry page
 *    instead of the visitor's mail program, carrying the draft text.
 * 3. On the enquiry form, the theme's quote list (localStorage "ff_quote_list") fills the items box.
 *
 * Data: window.t2xc.enquiry (printed by modules/enquiries.php). Everything is built as DOM nodes with text; nothing
 * from the page is parsed as HTML.
 */
(function (root) {
  'use strict';
  var doc = root.document;
  var D = root.t2xc && root.t2xc.enquiry;
  if (!doc || !D) return;
  var T = D.i18n || {};

  function el(tag, cls, txt) {
    var n = doc.createElement(tag);
    if (cls) n.className = cls;
    if (txt != null) n.textContent = txt;
    return n;
  }
  function fmt(s) {
    var args = Array.prototype.slice.call(arguments, 1), i = 0;
    return String(s || '').replace(/%(\d+)\$s|%s/g, function (m, n) { return String(n ? args[n - 1] : args[i++]); });
  }
  function plain(event) {
    return !(event.defaultPrevented || event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey);
  }

  /* ---- 1. person dialog ---- */
  var dlg = null, waLink = null;
  function option(cls, title, sub, href, blank) {
    var a = el('a', 't2xc-person__opt ' + cls);
    a.href = href;
    if (blank) { a.target = '_blank'; a.rel = 'noopener'; }
    var t = el('span', 't2xc-person__txt');
    t.appendChild(el('strong', '', title));
    if (sub) t.appendChild(el('small', '', sub));
    a.appendChild(t);
    return a;
  }
  function firstMessage() {
    var title = String(doc.title || '').split(/\s[|–-]\s/)[0].slice(0, 120);
    return fmt(T.hello, D.store || '', title || T.thisPage || '', root.location.href.split('#')[0]);
  }
  function build() {
    dlg = el('dialog', 't2xc-person');
    dlg.setAttribute('aria-labelledby', 't2xc-person-h');
    var x = el('button', 't2xc-person__x', '×');
    x.type = 'button';
    x.setAttribute('aria-label', T.close || 'Close');
    x.addEventListener('click', function () { dlg.close(); });
    dlg.appendChild(x);
    var h = el('h2', 't2xc-person__h', T.title || '');
    h.id = 't2xc-person-h';
    dlg.appendChild(h);
    dlg.appendChild(el('p', 't2xc-person__lead', T.lead || ''));
    var list = el('div', 't2xc-person__opts');
    waLink = option('t2xc-person__opt--wa', T.wa || 'WhatsApp', T.waSub || '', D.wa, true);
    list.appendChild(waLink);
    if (D.tel && /^\+?\d{6,15}$/.test(String(D.tel))) {
      list.appendChild(option('t2xc-person__opt--call', T.call || '', D.telText || D.tel, 'tel:' + D.tel, false));
    }
    dlg.appendChild(list);
    if (D.page) {
      var alt = el('p', 't2xc-person__alt', (T.write || '') + ' ');
      var a = el('a', '', T.writeCta || '');
      a.href = D.page;
      alt.appendChild(a);
      dlg.appendChild(alt);
    }
    dlg.addEventListener('click', function (e) { // a click on the backdrop, outside the dialog's box
      if (e.target !== dlg) return;
      var r = dlg.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dlg.close();
    });
    doc.body.appendChild(dlg);
  }
  function openPerson() {
    var panel = doc.getElementById('as-panel'), shut = doc.getElementById('as-close');
    if (panel && !panel.hidden && shut) shut.click(); // the helper panel closes so the choice stands alone
    if (!dlg) build();
    waLink.href = D.wa + '?text=' + encodeURIComponent(firstMessage());
    if (!dlg.open) dlg.showModal();
  }
  if (D.wa && typeof root.HTMLDialogElement === 'function') {
    root.t2xc.openPerson = openPerson;
    doc.addEventListener('click', function (event) {
      var link = event.target && event.target.closest ? event.target.closest('#as-mail, a.as__person, [data-t2xc-person]') : null;
      if (!link || !plain(event)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      openPerson();
    }, true);
  }

  /* ---- 2. enquiry email links go to the enquiry page ---- */
  var mails = (D.mails || []).map(function (m) { return String(m).toLowerCase(); });
  if (D.page && mails.length) {
    doc.addEventListener('click', function (event) {
      if (!plain(event) || !event.target || !event.target.closest) return;
      var link = event.target.closest('a[href^="mailto:"]');
      if (!link) {
        // A product page link to the form carries the quantity typed in the buy box.
        var formLink = null;
        var pageAttr = String(D.page).replace(/["\\]/g, '');
        try { formLink = event.target.closest('a[href^="' + pageAttr + '"]'); } catch (e) { formLink = null; }
        var qty = doc.getElementById('bb-qty');
        if (formLink && qty && /^\d{1,3}$/.test(qty.value) && Number(qty.value) > 0) {
          var withQty = new URL(formLink.href);
          withQty.searchParams.set('qty', qty.value);
          formLink.href = withQty.toString();
        }
        return;
      }
      var href = link.getAttribute('href') || '';
      var to = decodeURIComponent(href.slice(7).split('?')[0] || '').toLowerCase();
      if (mails.indexOf(to) < 0) return; // another address: the mail program opens as usual
      var params = new URLSearchParams(href.split('?')[1] || '');
      var route = new URL(D.page, root.location.origin);
      var subject = params.get('subject') || '';
      if (link.id === 'qp-send' || link.id === 'quote-basket' || link.closest('#quote-basket-box')) {
        route.searchParams.set('intent', 'quote');
        route.searchParams.set('quote_list', '1'); // the form reads the list itself
      } else {
        route.searchParams.set('intent', /question/i.test(subject) ? 'question' : 'quote');
        var draft = params.get('body') || subject;
        if (draft) route.searchParams.set('message', draft.slice(0, 1800));
      }
      var match = doc.body.className.match(/(?:^|\s)postid-(\d+)(?:\s|$)/);
      if (match && doc.body.classList.contains('single-product')) route.searchParams.set('product_id', match[1]);
      event.preventDefault();
      event.stopImmediatePropagation();
      root.location.assign(route.toString());
    }, true);
  }

  /* ---- 3. quote list fills the items box ---- */
  function quoteList() {
    try {
      var v = JSON.parse(root.localStorage.getItem('ff_quote_list') || '[]');
      if (!Array.isArray(v)) return [];
      var out = [], by = {};
      v.forEach(function (x) {
        if (!x || typeof x !== 'object' || !/^\d{8,14}$/.test(String(x.ean)) || typeof x.title !== 'string' || x.title.length > 200 ||
          !Number.isInteger(x.qty) || x.qty < 1 || x.qty > 999) return;
        var k = String(x.ean);
        if (by[k]) { by[k].qty = Math.min(999, by[k].qty + x.qty); } else { by[k] = { ean: k, title: x.title, qty: x.qty }; out.push(by[k]); }
      });
      return out;
    } catch (e) { return []; }
  }
  function fill() {
    var form = doc.querySelector('form.t2xc-enquiry-form[data-intent="quote"]');
    var parts = form ? form.querySelector('textarea[name="parts"]') : null;
    if (!parts || parts.value.trim() !== '') return;
    var fromList = /[?&]quote_list=1(?:&|$)/.test(root.location.search);
    if (!fromList && form.getAttribute('data-product')) return; // a single-product quote keeps its own box empty
    var q = quoteList();
    if (!q.length) return;
    parts.value = q.map(function (x) { return x.qty + ' x ' + x.title + ' (EAN ' + x.ean + ')'; }).join('\n');
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', fill); else fill();
}(window));
