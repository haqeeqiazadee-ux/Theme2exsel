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
					if (top && filtered) {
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
}());
