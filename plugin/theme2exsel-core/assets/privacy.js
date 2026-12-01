/**
 * theme2exsel Core: cookie consent bar and consent-gated script loader.
 *
 * The choice lives in a first-party cookie ("v1.<1 all | 0 essential>.<unix time>", the same format the PHP side reads),
 * so it works on cached pages. Scripts printed as type="text/plain" with data-t2xc-consent (marketing pixels, parked
 * third-party scripts) start only after "Accept all", in page order. Every choice fires the document event
 * "t2xc:consent" with detail.level ('all' or 'essential').
 *
 * Public API: t2xc.consent.level(), t2xc.consent.open(), t2xc.consent.onAll( fn ).
 */
(function (w, d) {
	'use strict';

	var T = w.t2xc = w.t2xc || {};
	var cfg = T.consentCfg || {};
	if (!cfg.cookie || !cfg.re) {
		return;
	}
	var RE = new RegExp('(?:^|; )' + cfg.cookie + '=' + cfg.re + '(?:;|$)');
	var MAX = cfg.maxAge || 15724800;
	var SEC = w.location.protocol === 'https:' ? ';Secure' : '';
	var root = null; /* the bar and button are printed after this script; found in boot() */
	var fab = null;
	var busy = false;
	var opener = null;

	function read() {
		var m = d.cookie.match(RE);
		return m ? (m[1] === '1' ? 'all' : 'essential') : '';
	}

	var level = read();
	T.consentLevel = level;

	function setCookie(name, value, age) {
		d.cookie = name + '=' + value + ';path=/;max-age=' + age + ';SameSite=Lax' + SEC;
	}

	/* Remove named cookies (a trailing * matches a prefix) on this host and each parent domain. */
	function wipe(names) {
		var h = w.location.hostname.split('.');
		var doms = ['', w.location.hostname];
		for (var i = 1; i < h.length - 1; i++) {
			doms.push('.' + h.slice(i).join('.'));
		}
		d.cookie.split('; ').forEach(function (pair) {
			var n = pair.split('=')[0];
			names.forEach(function (x) {
				if (n === x || (x.slice(-1) === '*' && n.indexOf(x.slice(0, -1)) === 0)) {
					doms.forEach(function (dm) {
						d.cookie = n + '=;path=/;max-age=0' + (dm ? ';domain=' + dm : '');
					});
				}
			});
		});
	}

	/* Denied cookies are cleaned on every load, not only when a choice changes. */
	function clean() {
		if (level !== 'all') {
			wipe(cfg.wipe || []);
		}
	}

	/*
	 * Start parked scripts in page order; an external one is awaited before the next starts, and its original type is kept.
	 * Each script runs at most once (a started script is no longer text/plain).
	 */
	function run() {
		if (busy || level !== 'all') {
			return;
		}
		var list = Array.prototype.slice.call(d.querySelectorAll('script[type="text/plain"][data-t2xc-consent]'));
		busy = true;
		(function next() {
			var s = list.shift();
			if (!s) {
				busy = false;
				return;
			}
			var n = d.createElement('script');
			var t = s.getAttribute('data-t2xc-type');
			for (var j = 0; j < s.attributes.length; j++) {
				var a = s.attributes[j];
				if (a.name !== 'type' && a.name !== 'data-t2xc-consent' && a.name !== 'data-t2xc-type') {
					n.setAttribute(a.name, a.value);
				}
			}
			if (t) {
				n.type = t;
			}
			if (s.src) {
				n.async = false;
				n.onload = n.onerror = next;
				s.parentNode.replaceChild(n, s);
			} else {
				n.text = s.text;
				s.parentNode.replaceChild(n, s);
				next();
			}
		})();
	}

	function apply() {
		var y = level === 'all' ? 'granted' : 'denied';
		w.dataLayer = w.dataLayer || [];
		(function () { w.dataLayer.push(arguments); })('consent', 'update', { ad_storage: y, ad_user_data: y, ad_personalization: y, analytics_storage: y });
		if (cfg.fb && w.fbq) {
			w.fbq('consent', level === 'all' ? 'grant' : 'revoke');
			if (level === 'all' && T.loadFbq) {
				T.loadFbq();
			}
		}
		if (cfg.fb && level) {
			setCookie('wc_facebook_signals_state', level === 'all' ? 'active' : 'held', MAX);
		}
		clean();
		run();
	}

	function emit() {
		try {
			d.dispatchEvent(new CustomEvent('t2xc:consent', { detail: { level: level } }));
		} catch (e) { /* very old browsers: no event, scripts still start through run() */ }
	}

	function hasLink() {
		return !!d.querySelector('a[href="#cookie-settings"], [data-t2xc-consent-open]');
	}

	/* The floating button shows only when a choice exists and the page has no "Cookie settings" link of its own. */
	function updateFab() {
		if (fab) {
			fab.hidden = !level || !root || !root.hidden || hasLink();
		}
	}

	function show(focus) {
		if (!root) {
			return;
		}
		root.hidden = false;
		updateFab();
		if (focus) {
			var b = root.querySelector('[data-t2xc-choice="' + (level || 'essential') + '"]') || root.querySelector('[data-t2xc-choice]');
			if (b) {
				b.focus();
			}
		}
	}

	function hide(restoreFocus) {
		if (!root) {
			return;
		}
		var inside = root.contains(d.activeElement);
		root.hidden = true;
		updateFab();
		if (restoreFocus && inside) {
			var target = opener && d.body.contains(opener) && opener.offsetParent !== null ? opener : (fab && !fab.hidden ? fab : null);
			if (target) {
				target.focus();
			}
		}
		opener = null;
	}

	function save(next) {
		var was = level;
		level = next === 'all' ? 'all' : 'essential';
		T.consentLevel = level;
		setCookie(cfg.cookie, 'v1.' + (level === 'all' ? 1 : 0) + '.' + Math.floor(Date.now() / 1000), MAX);
		emit();
		/* Started scripts cannot be stopped, so taking a permission back reloads the page: it comes back with them parked. */
		if (was === 'all' && level !== 'all') {
			apply();
			w.location.reload();
			return;
		}
		apply();
		hide(true);
	}

	/* A page restored from the back-forward cache, or a tab coming back, follows the latest choice made anywhere. */
	function sync() {
		var now = read();
		if (now === level) {
			return;
		}
		if (level === 'all' && now !== 'all') {
			w.location.reload();
			return;
		}
		level = now;
		T.consentLevel = level;
		apply();
		if (level) {
			emit();
			hide(false);
		}
	}

	function open(from) {
		opener = from || d.activeElement;
		show(true);
	}

	/* A "Cookie settings" link in the theme's footer legal list, unless the page already has one. */
	function addFooterLink() {
		if (!cfg.footerList || hasLink()) {
			return;
		}
		var list = null;
		try {
			list = d.querySelector(cfg.footerList);
		} catch (e) {
			list = null;
		}
		if (!list) {
			return;
		}
		var a = d.createElement('a');
		a.href = '#cookie-settings';
		a.textContent = (cfg.i18n && cfg.i18n.settings) || 'Cookie settings';
		if (list.tagName === 'UL' || list.tagName === 'OL') {
			var li = d.createElement('li');
			li.appendChild(a);
			list.appendChild(li);
		} else {
			list.appendChild(a);
		}
	}

	T.consent = {
		level: function () { return level; },
		open: function () { open(null); },
		/* Run fn once the visitor accepts all (now, if they already have). */
		onAll: function (fn) {
			if (typeof fn !== 'function') {
				return;
			}
			if (level === 'all') {
				fn();
				return;
			}
			d.addEventListener('t2xc:consent', function h(e) {
				if (e.detail && e.detail.level === 'all') {
					d.removeEventListener('t2xc:consent', h);
					fn();
				}
			});
		}
	};

	w.addEventListener('pageshow', function (e) { if (e.persisted) { sync(); } });
	d.addEventListener('visibilitychange', function () { if (!d.hidden) { sync(); } });
	d.addEventListener('click', function (e) {
		var a = e.target.closest ? e.target.closest('[data-t2xc-consent-open], a[href="#cookie-settings"]') : null;
		if (a) {
			e.preventDefault();
			open(a);
		}
	});

	/* Runs once the whole page is parsed: the bar, the button and late parked scripts (footer pixels) exist by then. */
	function boot() {
		root = d.getElementById('t2xc-consent');
		fab = d.getElementById('t2xc-consent-fab');
		if (root) {
			root.addEventListener('click', function (e) {
				var b = e.target.closest ? e.target.closest('[data-t2xc-choice]') : null;
				if (b) {
					save(b.getAttribute('data-t2xc-choice'));
				}
			});
			/* Escape closes the bar only when it was reopened (a choice already exists); a first visit still needs an answer. */
			root.addEventListener('keydown', function (e) {
				if ((e.key === 'Escape' || e.key === 'Esc') && level) {
					hide(true);
				}
			});
		}
		if (fab) {
			fab.addEventListener('click', function () { open(fab); });
		}
		addFooterLink();
		if (level) {
			apply();
			updateFab();
		} else {
			clean();
			show(false); /* non-blocking: the bar does not take focus on a first visit */
		}
	}

	if (d.readyState === 'loading') {
		d.addEventListener('DOMContentLoaded', boot);
	} else {
		boot();
	}
})(window, document);
