(function () {
  'use strict';
  var root = document.documentElement;
  var site = document.body.dataset.siteurl;

  /* Theme switch. Bandcamp players take their colours from the URL. */
  function tintBandcamp() {
    var dark = root.classList.contains('dark');
    document.querySelectorAll('[data-bandcamp] iframe').forEach(function (frame) {
      var src = frame.src
        .replace(/bgcol=\w+/, 'bgcol=' + (dark ? '352536' : 'dce1e1'))
        .replace(/linkcol=\w+/, 'linkcol=' + (dark ? 'b896ac' : '5c6e73'));
      if (src !== frame.src) frame.src = src;
    });
  }
  tintBandcamp();
  document.querySelector('.theme-switch').addEventListener('click', function () {
    var dark = root.classList.toggle('dark');
    try { localStorage.setItem('color-theme', dark ? 'dark' : 'light'); } catch (e) {}
    tintBandcamp();
  });

  /* Players: a direct audio file, or a Mixcloud widget loaded on demand */
  function clock(seconds) {
    var m = Math.floor(seconds / 60), s = Math.floor(seconds % 60);
    return (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
  }
  var playing = null;
  document.querySelectorAll('.player').forEach(function (box) {
    var button = box.querySelector('.play');
    var time = box.querySelector('.player__time');
    var bar = box.querySelector('.player__bar');
    var audio = null;
    button.addEventListener('click', function () {
      if (box.dataset.frame) {
        var frame = document.createElement('iframe');
        frame.src = box.dataset.frame + '&autoplay=1' + (root.classList.contains('dark') ? '' : '&light=1');
        frame.allow = 'autoplay; encrypted-media';
        frame.title = button.getAttribute('aria-label');
        box.replaceChildren(frame);
        box.classList.add('player--frame');
        frame.focus();
        return;
      }
      if (!audio) {
        audio = new Audio(box.dataset.audio);
        audio.addEventListener('timeupdate', function () {
          time.textContent = clock(audio.currentTime);
          if (audio.duration) bar.firstElementChild.style.width = audio.currentTime / audio.duration * 100 + '%';
        });
        audio.addEventListener('error', function () {
          time.textContent = 'Запись недоступна';
          button.disabled = true;
          button.setAttribute('aria-pressed', 'false');
        });
        ['play', 'pause'].forEach(function (name) {
          audio.addEventListener(name, function () { button.setAttribute('aria-pressed', String(name === 'play')); });
        });
      }
      if (audio.paused) {
        if (playing && playing !== audio) playing.pause();
        playing = audio;
        audio.play().catch(function () {});
      } else {
        audio.pause();
      }
    });
    bar.addEventListener('click', function (event) {
      if (!audio || !audio.duration) return;
      var rect = bar.getBoundingClientRect();
      audio.currentTime = (event.clientX - rect.left) / rect.width * audio.duration;
    });
  });

  /* Category pages: filters over a JSON list of the whole category */
  var form = document.querySelector('[data-filters]');
  if (form) {
    var PER_PAGE = 12;
    var listing = document.querySelector('[data-listing]');
    var pagination = document.querySelector('[data-pagination]');
    var original = listing.innerHTML;
    var arrow = '<svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M4 14L14 4M7 4H14V11"/></svg>';
    var rows = null;
    var pager = document.createElement('nav');
    pager.className = 'pagination';
    pager.setAttribute('aria-label', 'Страницы');
    pager.hidden = true;
    listing.after(pager);
    var query = new URLSearchParams(location.search);
    var state = { kind: query.get('kind') || '', year: query.get('year') || '', sort: query.get('sort') || '', page: +query.get('page') || 1 };

    var esc = function (value) {
      var node = document.createElement('i');
      node.textContent = value == null ? '' : value;
      return node.innerHTML.replace(/"/g, '&quot;');
    };
    var card = function (row) {
      var media = row.n ? '<span class="artwork artwork--' + row.n % 3 + '"><b>' + esc(row.n) + '</b><i>ARRHYTHMIA<br>PODCAST</i></span>'
        : row.i ? '<img src="' + esc(site + row.i) + '" alt="" loading="lazy">'
        : '<span class="artwork"><i>ARRHYTHMIA<br>SOUND</i></span>';
      var listen = row.a === 'Слушать выпуск';
      return '<article class="card"><a href="' + esc(site + '/' + row.u) + '"><span class="card__media">' + media +
        '</span><span class="card__meta">' + esc(row.m) + '</span><h3>' + esc(row.t) + '</h3><p>' + esc(row.x) +
        '</p><span class="card__action">' + (listen ? '<span class="play play--small"></span>' + esc(row.a)
          : esc(row.a) + '<span class="round">' + arrow + '</span>') + '</span></a></article>';
    };
    var show = function (scroll) {
      var active = state.kind || state.year || state.sort;
      form.querySelectorAll('[data-kind]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.kind === state.kind)); });
      form.elements.year.value = state.year;
      form.elements.sort.value = state.sort;
      var params = new URLSearchParams();
      ['kind', 'year', 'sort'].forEach(function (k) { if (state[k]) params.set(k, state[k]); });
      if (active && state.page > 1) params.set('page', state.page);
      history.replaceState(null, '', location.pathname + (params.toString() ? '?' + params : ''));
      if (pagination) pagination.hidden = !!active;
      pager.hidden = !active;
      if (!active) { listing.innerHTML = original; return; }
      var found = rows.filter(function (r) {
        return (!state.kind || r.k.indexOf(state.kind) >= 0) && (!state.year || String(r.y) === state.year);
      });
      if (state.sort === 'old') found.reverse();
      var pages = Math.ceil(found.length / PER_PAGE);
      state.page = Math.min(state.page, pages || 1);
      listing.innerHTML = found.length
        ? '<div class="cards" style="margin-top:64px">' + found.slice((state.page - 1) * PER_PAGE, state.page * PER_PAGE).map(card).join('') + '</div>'
        : '<p class="empty">Ничего не нашлось. Попробуйте другой год или тип.</p>';
      pager.innerHTML = '';
      for (var n = 1; pages > 1 && n <= pages; n++) {
        var b = document.createElement('button');
        b.type = 'button';
        b.textContent = n;
        if (n === state.page) b.setAttribute('aria-current', 'page');
        pager.append(b);
      }
      if (scroll) form.scrollIntoView({ block: 'start' });
    };
    var update = function (scroll) {
      if (rows) return show(scroll);
      fetch(form.dataset.filters).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      }).then(function (data) { rows = data; show(scroll); }).catch(function () { form.hidden = true; });
    };
    form.hidden = false;
    form.addEventListener('submit', function (e) { e.preventDefault(); });
    form.addEventListener('click', function (e) {
      var b = e.target.closest('[data-kind]');
      if (b) { state.kind = b.dataset.kind; state.page = 1; update(); }
    });
    form.addEventListener('change', function (e) { state[e.target.name] = e.target.value; state.page = 1; update(); });
    pager.addEventListener('click', function (e) {
      if (e.target.closest('button')) { state.page = +e.target.textContent; update(true); }
    });
    if (state.kind || state.year || state.sort) update();
  }

  /* Archive: one year at a time; without JS all years are listed */
  var years = document.querySelector('[data-years]');
  if (years) {
    var sections = Array.prototype.slice.call(document.querySelectorAll('.year'));
    var openYear = function (scroll) {
      var current = sections.find(function (s) { return '#' + s.id === location.hash; }) || sections[0];
      sections.forEach(function (s) { s.hidden = s !== current; });
      years.querySelectorAll('a').forEach(function (a) {
        if (a.hash === '#' + current.id) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
      });
      if (scroll) years.scrollIntoView({ block: 'start' });
    };
    openYear(false);
    addEventListener('hashchange', function () { openYear(true); });
    var sort = document.querySelector('[data-archive-sort]');
    sort.parentElement.hidden = false;
    sort.addEventListener('change', function () {
      document.querySelectorAll('.year .rows').forEach(function (list) {
        Array.prototype.slice.call(list.children).reverse().forEach(function (item) { list.append(item); });
      });
    });
  }
})();
