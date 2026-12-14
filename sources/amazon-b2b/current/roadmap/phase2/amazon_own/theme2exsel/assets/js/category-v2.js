/* Department and brand pages v2: shelf arrows, live filters (the rail form fetches the filtered results
   from the same URL with t2x_partial=1 and swaps the grid), the results sort, "See more results", and the
   brand list toggle.
   Without JavaScript the rail is a plain GET form with an Apply button, so filtering still works. */
(function () {
	'use strict';

	document.querySelectorAll('.cv2-shelf__wrap').forEach(function (wrap) {
		var row = wrap.querySelector('.cv2-shelf__row');
		var prev = wrap.querySelector('.cv2-arrow--prev');
		var next = wrap.querySelector('.cv2-arrow--next');
		if (!row || !prev || !next) {
			return;
		}
		function update() {
			var max = row.scrollWidth - row.clientWidth - 2;
			prev.hidden = row.scrollLeft <= 2;
			next.hidden = row.scrollLeft >= max;
		}
		prev.addEventListener('click', function () { row.scrollBy({ left: -row.clientWidth, behavior: 'smooth' }); });
		next.addEventListener('click', function () { row.scrollBy({ left: row.clientWidth, behavior: 'smooth' }); });
		row.addEventListener('scroll', update, { passive: true });
		window.addEventListener('resize', update);
		update();
	});

	var more = document.querySelector('.cv2-brand-more');
	if (more) {
		more.addEventListener('click', function () {
			document.querySelectorAll('.cv2-more-brand').forEach(function (el) { el.hidden = false; });
			more.hidden = true;
		});
	}

	var form = document.getElementById('cv2-filters');
	var grid = document.getElementById('cv2-grid');
	var count = document.getElementById('cv2-results-h');
	var loadBtn = document.querySelector('.cv2-loadmore');
	var clear = form ? form.querySelector('.cv2-clear') : null;
	var main = document.querySelector('.cv2');
	if (!form || !grid || !count || !main) {
		return;
	}
	var base = main.getAttribute('data-cv2-base');
	var apply = form.querySelector('.cv2-apply');
	if (apply) {
		apply.hidden = true;
	}
	var seq = 0;
	var timer = null;
	var sort = document.getElementById('cv2-sort');   // outside the form (form="cv2-filters"), so FormData still includes it

	var fixed = new URLSearchParams(base.indexOf('?') < 0 ? '' : base.slice(base.indexOf('?') + 1));   // a search keeps s/post_type in the base

	function params() {
		var p = new URLSearchParams();
		new FormData(form).forEach(function (value, key) {
			if (String(value).trim() !== '' && !fixed.has(key)) {
				p.append(key, value);
			}
		});
		return p;
	}

	function fetchPage(page, append) {
		var p = params();
		var shown = p.toString();
		p.set('t2x_partial', '1');
		p.set('t2x_page', String(page));
		if (append) {
			p.set('t2x_shown', String(grid.children.length));
		}
		var mine = ++seq;
		main.classList.add('is-loading');
		return fetch(base + (base.indexOf('?') < 0 ? '?' : '&') + p.toString(), { credentials: 'same-origin', headers: { Accept: 'application/json' } })
			.then(function (r) { if (!r.ok) { throw new Error(String(r.status)); } return r.json(); })
			.then(function (data) {
				if (mine !== seq) {
					return;
				}
				if (append) {
					grid.insertAdjacentHTML('beforeend', data.html);
				} else {
					grid.innerHTML = data.html;
					window.history.replaceState(null, '', base + (shown ? (base.indexOf('?') < 0 ? '?' : '&') + shown : '') + '#cv2-results');
				}
				count.innerHTML = data.count;
				if (loadBtn) {
					loadBtn.hidden = !data.more;
					loadBtn.setAttribute('data-page', String(page));
				}
				if (clear) {
					clear.hidden = !shown;
				}
				if (loadBtn) {
					loadBtn.disabled = false;
				}
				if (!append) {
					var filtered = !!shown;
					main.classList.toggle('is-filtered', filtered);
					var top = document.querySelector(filtered ? '.cv2-ttl' : '#cv2-results');
					if (top && filtered && !document.documentElement.classList.contains('cv2-sheet-open')) {
						top.scrollIntoView({ behavior: 'smooth', block: 'start' });
					}
				}
			})
			.catch(function () {
				if (mine === seq) {
					form.submit();
				}
			})
			.finally(function () {
				if (mine === seq) {
					main.classList.remove('is-loading');
				}
			});
	}

	function changed(delay) {
		seq++;                                   // any answer still in flight belongs to the old selection
		if (loadBtn) {
			loadBtn.disabled = true;             // until page 1 of the new selection is on screen
		}
		clearTimeout(timer);
		timer = setTimeout(function () { fetchPage(1, false); }, delay);
	}
	form.addEventListener('change', function () { changed(150); });
	if (sort) {
		sort.addEventListener('change', function () { changed(0); });
	}
	form.addEventListener('input', function (e) {
		if (e.target && e.target.type === 'number') {
			changed(600);
		}
	});
	form.addEventListener('submit', function (e) {
		e.preventDefault();
		clearTimeout(timer);
		fetchPage(1, false);
	});
	if (clear) {
		clear.addEventListener('click', function (e) {
			e.preventDefault();
			form.querySelectorAll('input:not([disabled]):not([type="hidden"])').forEach(function (el) {
				if (el.type === 'checkbox' || el.type === 'radio') {
					el.checked = false;
				} else {
					el.value = '';
				}
			});
			if (sort) {
				sort.value = '';
			}
			clearTimeout(timer);
			fetchPage(1, false);
		});
	}
	if (loadBtn) {
		loadBtn.addEventListener('click', function () {
			if (loadBtn.disabled) {
				return;
			}
			loadBtn.disabled = true;
			fetchPage(parseInt(loadBtn.getAttribute('data-page') || '1', 10) + 1, true);
		});
	}

	// Mobile: a sticky "Filters" bar with the active-filter count, and the rail as a sheet (2026-12-02).
	// The form still filters live; the sheet only changes where it sits. Without JavaScript nothing here runs.
	var rail = main.querySelector('.cv2-rail');
	var holder = main.querySelector('.cv2-main');
	if (rail && holder && window.matchMedia) {
		var mq = window.matchMedia('(max-width: 767px)');
		var root = document.documentElement;
		var label = rail.getAttribute('aria-label') || 'Filters';
		var lastFocus = null;
		rail.id = rail.id || 'cv2-rail';
		main.classList.add('cv2-ready');

		var btn = holder.querySelector('.cv2-fbtn');
		var badge = btn ? btn.querySelector('.cv2-fcount') : null;
		if (!btn || !badge) {
			main.classList.remove('cv2-ready');       // no bar in the markup: leave the rail where it is
			return;
		}
		btn.setAttribute('role', 'button');
		btn.setAttribute('aria-haspopup', 'dialog');
		btn.setAttribute('aria-controls', rail.id);
		btn.setAttribute('aria-expanded', 'false');

		var head = document.createElement('div');
		head.className = 'cv2-sheet__head';
		var title = document.createElement('b');
		title.textContent = label;
		var x = document.createElement('button');
		x.type = 'button';
		x.className = 'cv2-sheet__x';
		x.setAttribute('aria-label', main.getAttribute('data-t2x-close') || 'Close');
		x.innerHTML = '<span aria-hidden="true">&times;</span>';
		head.appendChild(title);
		head.appendChild(x);
		rail.insertBefore(head, rail.firstChild);

		var foot = document.createElement('div');
		foot.className = 'cv2-sheet__foot';
		var show = document.createElement('button');
		show.type = 'button';
		show.className = 'btn btn--primary cv2-sheet__show';
		show.textContent = main.getAttribute('data-t2x-show') || 'Show results';
		foot.appendChild(show);
		rail.appendChild(foot);

		var active = function () {
			var n = 0;
			form.querySelectorAll('input:not([disabled]):not([type="hidden"])').forEach(function (el) {
				if ((el.type === 'checkbox' || el.type === 'radio') ? el.checked : String(el.value).trim() !== '') {
					n++;
				}
			});
			badge.textContent = String(n);
			badge.hidden = n === 0;
		};
		var isOpen = function () { return rail.classList.contains('is-open'); };
		var open = function () {
			if (isOpen() || !mq.matches) {
				return;
			}
			lastFocus = document.activeElement;
			rail.classList.add('is-open');
			rail.setAttribute('role', 'dialog');
			rail.setAttribute('aria-modal', 'true');
			root.classList.add('cv2-sheet-open');
			btn.setAttribute('aria-expanded', 'true');
			x.focus();
		};
		var close = function (toResults) {
			if (!isOpen()) {
				return;
			}
			rail.classList.remove('is-open');
			rail.removeAttribute('role');
			rail.removeAttribute('aria-modal');
			root.classList.remove('cv2-sheet-open');
			btn.setAttribute('aria-expanded', 'false');
			if (toResults) {
				var res = document.getElementById('cv2-results');
				if (res) {
					res.scrollIntoView({ block: 'start' });
				}
			}
			if (lastFocus && lastFocus.focus) {
				lastFocus.focus({ preventScroll: true });
			}
		};
		btn.addEventListener('click', function (e) { e.preventDefault(); open(); });
		btn.addEventListener('keydown', function (e) {      // a role="button" opens on Space as well as Enter
			if (e.key === ' ' || e.key === 'Spacebar') {
				e.preventDefault();
				open();
			}
		});
		x.addEventListener('click', function () { close(false); });
		show.addEventListener('click', function () { close(true); });
		document.addEventListener('keydown', function (e) {
			if (!isOpen()) {
				return;
			}
			if (e.key === 'Escape') {
				close(false);
				return;
			}
			if (e.key === 'Tab') {                    // keep the keyboard inside the open sheet
				var f = rail.querySelectorAll('a[href]:not([hidden]),button:not([disabled]):not([hidden]),input:not([disabled]):not([type="hidden"]),select');
				if (!f.length) {
					return;
				}
				var first = f[0];
				var last = f[f.length - 1];
				if (e.shiftKey && document.activeElement === first) {
					e.preventDefault();
					last.focus();
				} else if (!e.shiftKey && document.activeElement === last) {
					e.preventDefault();
					first.focus();
				}
			}
		});
		var onChange = function (e) { if (!e.matches) { close(false); } };
		if (mq.addEventListener) {
			mq.addEventListener('change', onChange);
		} else if (mq.addListener) {
			mq.addListener(onChange);
		}
		form.addEventListener('change', active);
		form.addEventListener('input', active);
		if (clear) {
			clear.addEventListener('click', function () { window.setTimeout(active, 0); });
		}
		active();
	}
}());
