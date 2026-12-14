/* Header search: instant product suggestions from the store's search index (MiniSearch, MIT).
   The index (no prices) loads on first focus. Same normalisation and trade synonyms as the server engine
   (inc/search-ai.php): units joined to numbers, prefixes, typo tolerance, part numbers and EANs.
   Enter (or "See all results") runs the full server search. */
(function () {
	'use strict';
	var cfg = window.T2X_SEARCH;
	if (!cfg || !window.MiniSearch) {
		return;
	}
	var forms = document.querySelectorAll('form.hd__search');
	if (!forms.length) {
		return;
	}
	var engine = null;
	var loading = null;
	var syn = Object.create(null);
	var phrases = Object.create(null);
	var STOP = new Set(['and', 'the', 'for', 'with', 'of', 'a', 'an', 'to', 'in']);
	var LIG = { 'æ': 'ae', 'œ': 'oe', 'ø': 'o', 'ß': 'ss', 'ð': 'd', 'þ': 'th', 'ł': 'l', 'đ': 'd' };
	var decoder = document.createElement('textarea');
	var depts = {};

	function decode(s) {
		if (s.indexOf('&') < 0) {
			return s;
		}
		decoder.innerHTML = s;
		return decoder.value;
	}

	function deaccent(s) {
		s = s.replace(/[æœøßðþłđ]/g, function (ch) { return LIG[ch]; });
		return s.normalize ? s.normalize('NFD').replace(/[̀-ͯ]/g, '') : s;
	}
	function tokens(s) {
		s = deaccent(decode(String(s || '')).toLowerCase());
		s = s.replace(/&/g, ' and ').replace(/\+/g, 'plus ');
		s = s.replace(/(\d)[.,](\d)/g, '$1d$2');
		s = s.replace(/[^a-z0-9]+/g, ' ');
		s = s.replace(/\b(\d+)\s+(tb|gb|mb|kb|w|kw|v|mah|mm|cm|m|hz|khz|mhz|ghz|port|ports|p|k|in|inch|x)\b/g, '$1$2');
		s = s.replace(/\bports\b/g, 'port').replace(/(\d)ports\b/g, '$1port');
		s = ' ' + s.replace(/\s+/g, ' ').trim() + ' ';
		Object.keys(phrases).forEach(function (p) {
			s = s.split(' ' + p + ' ').join(' ' + phrases[p] + ' ');
		});
		return s.trim().split(' ').filter(function (t) { return t && !STOP.has(t); });
	}
	function code(s) {
		return deaccent(String(s || '').toLowerCase()).replace(/[^a-z0-9]/g, '');
	}

	function load() {
		if (loading) {
			return loading;
		}
		loading = fetch(cfg.index, { credentials: 'omit' })
			.then(function (r) { if (!r.ok) { throw new Error(String(r.status)); } return r.json(); })
			.then(function (data) {
				(data.syn || []).forEach(function (group) {
					group.forEach(function (w) { syn[w] = group; });
				});
				phrases = Object.assign(Object.create(null), data.phr || {});
				depts = Object.assign(Object.create(null), data.dept || {});
				engine = new window.MiniSearch({
					idField: 'id',
					fields: ['t', 'b', 's', 'c', 'x'],
					storeFields: ['t', 'b', 's', 'c', 'u', 'm', 'k', 'g', 'x'],
					tokenize: function (text, field) {
						return field === 'x' ? String(text).split(' ') : tokens(text);
					},
					processTerm: function (term) { return term; },
					searchOptions: { boost: { x: 4, s: 3, b: 2.5, t: 2, c: 1 } }
				});
				engine.addAll((data.docs || []).map(function (d) {
					d.x = [code(d.s)].concat(String(d.s || '').split(' ').map(code)).concat([code(d.t)]).filter(Boolean).join(' ');
					return d;
				}));
				return engine;
			})
			.catch(function () { loading = null; return null; });
		return loading;
	}

	function query(q) {
		var toks = tokens(q);
		if (!toks.length) {
			return [];
		}
		var parts = toks.map(function (t) {
			var alts = syn[t] ? syn[t].slice() : [t];
			if (!syn[t] && t.length >= 4) {
				Object.keys(syn).forEach(function (w) {   // a half-typed word ("headph") also brings its synonyms
					if (w.indexOf(t) === 0) {
						syn[w].forEach(function (s) { if (alts.indexOf(s) < 0) { alts.push(s); } });
					}
				});
			}
			var digit = /\d/.test(t);
			return {
				combineWith: 'OR',
				queries: alts.map(function (a) {
					return { queries: [a], prefix: a.length >= 3 || (digit && a.length >= 2), fuzzy: (!digit && a.length >= 4) ? (a.length >= 8 ? 2 : 1) : false };
				})
			};
		});
		var c = code(q);
		var tree = { combineWith: 'AND', queries: parts };
		var res = engine.search(tree).filter(function (r) { return numbersFit(toks, r); });
		if (c.length >= 4) {
			var codeHits = engine.search(c, { fields: ['x'], prefix: true, fuzzy: false, boost: { x: 10 } }).filter(function (r) {
				return String(r.x || '').split(' ').some(function (k) { return codeFits(c, k); });
			});
			var seen = {};
			res = codeHits.concat(res).filter(function (r) { if (seen[r.id]) { return false; } seen[r.id] = 1; return true; });
		}
		return res;
	}

	/* Same rule as the server: a typed number matches the same number, never a longer one ("32" is not "320gb"). */
	function numberFits(t, words) {
		return words.some(function (w) {
			return w === t || (w.indexOf(t) === 0 && !/\d/.test(w.charAt(t.length)));
		});
	}
	function numbersFit(toks, r) {
		var nums = toks.filter(function (t) { return /\d/.test(t); });
		if (!nums.length) {
			return true;
		}
		var words = tokens([r.t, r.b, r.s, r.c].join(' ')).concat(String(r.x || '').split(' '));
		return nums.every(function (t) { return numberFits(t, words); });
	}
	function codeFits(c, k) {
		if (k === c) {
			return true;
		}
		if (k.indexOf(c) !== 0) {
			return false;
		}
		return !(/\d$/.test(c) && /\d/.test(k.charAt(c.length)) && c.length < 8);
	}

	function esc(s) {
		return String(s || '').replace(/[&<>"']/g, function (ch) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]; });
	}

	forms.forEach(function (form, fi) {
		var input = form.querySelector('input[type="search"]');
		if (!input) {
			return;
		}
		var listId = 't2x-sug-' + fi;
		var box = document.createElement('div');
		box.className = 't2x-sug';
		box.id = listId;
		box.setAttribute('role', 'listbox');
		box.hidden = true;
		form.appendChild(box);
		input.setAttribute('role', 'combobox');
		input.setAttribute('aria-autocomplete', 'list');
		input.setAttribute('aria-controls', listId);
		input.setAttribute('aria-expanded', 'false');
		input.setAttribute('autocomplete', 'off');
		var active = -1;
		var timer = null;

		function close() {
			box.hidden = true;
			input.setAttribute('aria-expanded', 'false');
			input.removeAttribute('aria-activedescendant');
			active = -1;
		}
		function items() {
			return box.querySelectorAll('.t2x-sug__item');
		}
		function setActive(i) {
			var list = items();
			if (!list.length) {
				return;
			}
			active = (i + list.length) % list.length;
			list.forEach(function (el, k) { el.classList.toggle('is-active', k === active); el.setAttribute('aria-selected', k === active ? 'true' : 'false'); });
			input.setAttribute('aria-activedescendant', list[active].id);
			list[active].scrollIntoView({ block: 'nearest' });
		}
		function allUrl(q) {
			var p = new URLSearchParams(new FormData(form));
			p.set('s', q);
			return form.getAttribute('action') + (form.getAttribute('action').indexOf('?') < 0 ? '?' : '&') + p.toString();
		}
		var sel = form.querySelector('select[name="product_cat"]');
		function render(q) {
			var dept = sel && sel.value ? depts[sel.value] : 0;
			var res = query(q).filter(function (r) { return !dept || (r.g || []).indexOf(dept) >= 0; }).slice(0, 8);
			var html = '';
			if (!res.length) {
				html = '<p class="t2x-sug__none">' + esc(cfg.l10n.none) + '</p>';
			} else {
				html = '<p class="t2x-sug__h">' + esc(cfg.l10n.products) + '</p>';
				res.forEach(function (r, i) {
					html += '<a class="t2x-sug__item" role="option" id="' + listId + '-' + i + '" href="' + esc(r.u) + '">'
						+ (r.m ? '<img src="' + esc(r.m) + '" alt="" loading="lazy" width="44" height="44">' : '<span class="t2x-sug__noimg"></span>')
						+ '<span class="t2x-sug__txt"><b>' + esc(r.t) + '</b><small>' + esc([r.b, r.c].filter(Boolean).join(' · '))
						+ (r.k ? ' · <em>' + esc(cfg.l10n.instock) + '</em>' : '') + '</small></span></a>';
				});
			}
			html += '<a class="t2x-sug__item t2x-sug__all" role="option" id="' + listId + '-all" href="' + esc(allUrl(q)) + '">' + esc(cfg.l10n.all) + ' <b>&ldquo;' + esc(q) + '&rdquo;</b></a>';
			box.innerHTML = html;
			box.hidden = false;
			input.setAttribute('aria-expanded', 'true');
			input.removeAttribute('aria-activedescendant');
			active = -1;
		}
		function update() {
			var q = input.value.trim();
			if (q.length < 2) {
				close();
				return;
			}
			load().then(function (e) {
				if (e && input.value.trim() === q && document.activeElement && form.contains(document.activeElement)) {
					render(q);
				}
			});
		}
		input.addEventListener('focus', function () { load(); if (input.value.trim().length >= 2) { update(); } });
		input.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(update, 90); });
		input.addEventListener('keydown', function (e) {
			if (box.hidden) {
				return;
			}
			if (e.key === 'ArrowDown') {
				e.preventDefault();
				setActive(active + 1);
			} else if (e.key === 'ArrowUp') {
				e.preventDefault();
				setActive(active - 1);
			} else if (e.key === 'Enter' && active >= 0) {
				e.preventDefault();
				window.location.href = items()[active].href;
			} else if (e.key === 'Escape') {
				close();
			}
		});
		document.addEventListener('click', function (e) {
			if (!form.contains(e.target)) {
				close();
			}
		});
		form.addEventListener('focusout', function () {
			setTimeout(function () {
				if (!form.contains(document.activeElement)) {
					close();
				}
			}, 0);
		});
		if (sel) {
			sel.addEventListener('change', function () {
				if (input.value.trim().length >= 2) {
					update();
				}
			});
		}
	});
}());
