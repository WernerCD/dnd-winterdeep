/* Winterdeep campaign journal: the display. Data: window.WD (data.js, schema 2, built by tools/build_data.py).
 *   WD = { schema, asof, channels: [{id, label, desc, recap}], pages: {tab: [part]}, sessions: [{d, day, full, empty, sum, parts: [part]}] }
 *   part = { ch: channel id, title?, html }
 * This file only decides how the data looks. Any number of channels may add parts to a page or a session; when a
 * tab shows more than one channel, each part gets its channel's label and a filter row appears (kept in this browser).
 */
(function () {
  var D = window.WD, panel = document.getElementById('panel'), q = document.getElementById('q');
  var nohits = document.getElementById('nohits'), tabs = document.querySelectorAll('[data-tab]');
  if (!D || D.schema !== 2) { panel.innerHTML = '<p>The journal data didn’t load. Try reloading the page.</p>'; return; }
  var CH = {}; D.channels.forEach(function (c) { CH[c.id] = c; });
  var HKEY = 'wd.hideChannels', hide = {};
  try { (JSON.parse(localStorage.getItem(HKEY) || '[]') || []).forEach(function (id) { hide[id] = true; }); } catch (e) { /* storage blocked */ }
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var cur = 'overview';
  document.getElementById('asof').textContent = 'Campaign state as of ' + D.asof + '.';

  function label(id) { return CH[id] ? CH[id].label : id; }
  function partsHTML(parts, labelled) {   // labelled: show each part's channel (more than one channel on this tab)
    return (parts || []).map(function (p) {
      return '<section class="part" data-ch="' + esc(p.ch) + '"' + (hide[p.ch] && labelled ? ' hidden' : '') + '>' +
        (labelled ? '<p class="ch-label" title="' + esc((CH[p.ch] && CH[p.ch].desc) || '') + '"><span class="ch-dot" data-ch="' + esc(p.ch) + '"></span>' + esc(label(p.ch)) + '</p>' : '') +
        (p.title ? '<h3>' + esc(p.title) + '</h3>' : '') + p.html + '</section>';
    }).join('');
  }
  function channelsIn(parts) { var s = {}; (parts || []).forEach(function (p) { s[p.ch] = true; }); return Object.keys(s); }
  function page(name) { var ps = D.pages[name] || []; return partsHTML(ps, channelsIn(ps).length > 1); }

  // Sessions: two views. "Recaps" = every session, newest first, grouped by year; an open session gets section
  // jumps at the top and older/newer buttons at the bottom. "Story so far" = one line per session, oldest first,
  // for catching up before a game. The view is kept in this browser (wd.sessView).
  var VKEY = 'wd.sessView', sview = 'recaps';
  try { if (localStorage.getItem(VKEY) === 'story') sview = 'story'; } catch (e) { /* storage blocked */ }
  var plain = function (h) { return String(h).replace(/<\/?p>/g, ''); };
  function slug(t) { return t.toLowerCase().replace(/&amp;/g, 'and').replace(/<[^>]+>/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
  function sessBody(s, i, multi) {
    var body = partsHTML(s.parts, multi), jumps = [], seen = {};
    body = body.replace(/<h3>([\s\S]*?)<\/h3>/g, function (m, t) {   // give each section heading an id to jump to
      var id = 's-' + s.d + '-' + slug(t); while (seen[id]) id += '-2'; seen[id] = 1;
      jumps.push('<a href="#' + id + '" data-jump="' + id + '">' + t.replace(/<[^>]+>/g, '').replace(/(,| and | \/ ).*$/, '').replace(/ notes$/, '') + '</a>');
      return '<h3 id="' + id + '">' + t + '</h3>';
    });
    var older = D.sessions[i + 1], newer = D.sessions[i - 1];
    var step = function (o, cls, txt) { return o ? '<a class="step ' + cls + '" href="#s-' + o.d + '">' + txt.replace('%', o.day + ' ' + o.d) + '</a>' : '<span class="step ' + cls + '"></span>'; };
    return (jumps.length > 2 ? '<nav class="jumps" aria-label="In this session">' + jumps.join('') + '</nav>' : '') + body +
      '<nav class="steps" aria-label="Other sessions">' + step(older, 'prev', '← Older: %') + step(newer, 'next', 'Newer: % →') + '</nav>';
  }
  function sessionsHTML() {
    var multi = channelsIn([].concat.apply([], D.sessions.map(function (s) { return s.parts; }))).length > 1;
    var full = D.sessions.filter(function (s) { return s.full; }).length;
    var head = '<div class="sess-head"><p class="lede">' + D.sessions.length + ' sessions. The ' + full + ' latest have full write-ups from the recordings; older ones come from the players’ notes.</p>' +
      '<div class="seg" role="group" aria-label="Sessions view">' +
      '<button type="button" data-view="recaps" aria-pressed="' + (sview === 'recaps') + '">Recaps</button>' +
      '<button type="button" data-view="story" aria-pressed="' + (sview === 'story') + '">Story so far</button></div></div>';
    var years = {}, order = [];
    D.sessions.forEach(function (s, i) { var y = s.d.slice(0, 4); if (!years[y]) { years[y] = []; order.push(y); } years[y].push(i); });
    if (sview === 'story') {
      return head + '<p class="story-intro">One line per session, oldest first. Pick a date to read that session.</p>' +
        order.slice().reverse().map(function (y) {
          return '<h2 class="year">' + y + '</h2><ol class="story">' + years[y].slice().reverse().map(function (i) {
            var s = D.sessions[i];
            return '<li class="' + (s.empty ? 'empty' : '') + '"><a href="#s-' + s.d + '">' + s.day + ' ' + s.d + '</a>' + (s.full ? ' <span class="pill">Full recap</span>' : '') +
              '<span class="sum">' + plain(s.sum) + '</span></li>';
          }).join('') + '</ol>';
        }).join('');
    }
    return head + order.map(function (y) {
      return '<h2 class="year">' + y + ' <span>' + years[y].length + ' session' + (years[y].length === 1 ? '' : 's') + '</span></h2>' + years[y].map(function (i) {
        var s = D.sessions[i], chs = channelsIn(s.parts);
        return '<details class="sess' + (s.full ? ' full' : '') + (s.empty ? ' empty' : '') + '" id="s-' + s.d + '" data-chs="' + esc(chs.join(' ')) + '">' +
          '<summary><span class="date">' + s.day + ' ' + s.d + '</span>' + (s.full ? '<span class="pill">Full recap</span>' : '') +
          (chs.length > 1 ? '<span class="pill alt">' + chs.length + ' sources</span>' : '') +
          '<span class="sum">' + plain(s.sum) + '</span></summary><div class="body">' + sessBody(s, i, multi) + '</div></details>';
      }).join('');
    }).join('');
  }
  panel.addEventListener('click', function (e) {
    var v = e.target.closest('[data-view]');
    if (v) {
      sview = v.dataset.view; try { localStorage.setItem(VKEY, sview); } catch (err) { /* storage blocked */ }
      show('sessions', true); var nb = panel.querySelector('[data-view="' + sview + '"]'); if (nb) nb.focus(); return;
    }
    var j = e.target.closest('[data-jump]');
    if (j) { e.preventDefault(); var t = document.getElementById(j.dataset.jump); if (t) { t.scrollIntoView({ block: 'start' }); history.replaceState(null, '', '#' + j.dataset.jump); } }
  });
  // Opening a session by hand puts it in the address bar, so the link can be shared.
  panel.addEventListener('toggle', function (e) {
    var d = e.target; if (!d.matches || !d.matches('details.sess')) return;
    if (d.open && !q.value && location.hash.indexOf('#' + d.id) !== 0) history.replaceState(null, '', '#' + d.id);
    else if (!d.open && location.hash === '#' + d.id) history.replaceState(null, '', '#sessions');
    if (!q.value) d.dataset.keep = d.open ? '1' : '';
  }, true);
  var render = {
    sessions: sessionsHTML,
    places: function () {
      var map = (D.pages.map || []).map(function (p) { return p.html; }).join('');
      return (map ? '<figure class="map-fig"><div class="map-scroll">' + map + '</div>' +
        '<figcaption>A players’ sketch of the places in the notes, not the DM’s map and not to scale.</figcaption></figure>' : '') + page('places') +
        ((D.pages.maps || []).length ? '<h2 id="table-maps">Maps at the table</h2>' + page('maps') : '');
    }
  };
  ['overview', 'now', 'diary', 'legend', 'party', 'npcs', 'factions', 'items', 'lore', 'timeline'].forEach(function (t) { render[t] = function () { return page(t); }; });

  // Channel filter: one toggle per channel shown on this tab, only when there is more than one.
  var bar = document.createElement('div'); bar.className = 'ch-bar'; bar.setAttribute('role', 'group'); bar.setAttribute('aria-label', 'Show sources');
  panel.parentNode.insertBefore(bar, panel);
  function drawBar() {
    var present = {}; panel.querySelectorAll('.part[data-ch]').forEach(function (el) { present[el.dataset.ch] = true; });
    var ids = D.channels.map(function (c) { return c.id; }).filter(function (id) { return present[id]; });
    bar.hidden = ids.length < 2;
    bar.innerHTML = ids.length < 2 ? '' : '<span class="ch-lead">Show:</span>' + ids.map(function (id) {
      return '<button type="button" class="ch-btn" data-ch="' + esc(id) + '" aria-pressed="' + (!hide[id]) + '" title="' + esc(CH[id].desc || '') + '"><span class="ch-dot" data-ch="' + esc(id) + '"></span>' + esc(label(id)) + '</button>';
    }).join('');
  }
  bar.addEventListener('click', function (e) {
    var b = e.target.closest('.ch-btn'); if (!b) return;
    var id = b.dataset.ch; hide[id] = !hide[id];
    var shown = Array.prototype.filter.call(bar.querySelectorAll('.ch-btn'), function (x) { return !hide[x.dataset.ch]; });
    if (!shown.length) hide[id] = false;   // never hide everything
    try { localStorage.setItem(HKEY, JSON.stringify(Object.keys(hide).filter(function (k) { return hide[k]; }))); } catch (err) { /* storage blocked */ }
    panel.querySelectorAll('.part[data-ch]').forEach(function (el) { el.hidden = !!hide[el.dataset.ch] && !!el.querySelector('.ch-label'); });
    drawBar(); filter();
    var nb = bar.querySelector('[data-ch="' + id + '"]'); if (nb) nb.focus();
  });

  function show(tab, keepQuery) {
    if (!render[tab]) tab = 'overview';
    cur = tab;
    tabs.forEach(function (b) { b.setAttribute('aria-selected', b.dataset.tab === tab ? 'true' : 'false'); });
    panel.innerHTML = render[tab]();
    drawBar();
    if (!keepQuery) q.value = '';
    filter();
  }

  // Search: hide blocks (sessions, table rows, list items, paragraphs) that don't contain every word.
  // A session counts as a hit only on the sources being shown.
  function filter() {
    var words = q.value.toLowerCase().split(/\s+/).filter(Boolean), any = false;
    var units = panel.querySelectorAll('details.sess, .story > li, tbody tr, .prose > .part > ul > li, .prose > .part > ol > li, .prose > .part > p:not(.ch-label), .prose > .part > blockquote');
    units.forEach(function (el) {
      var text = el.tagName === 'DETAILS' ? Array.prototype.map.call(el.querySelectorAll('summary, .part:not([hidden])'), function (x) { return x.textContent; }).join(' ') : el.textContent;
      var hit = words.every(function (w) { return text.toLowerCase().indexOf(w) >= 0; });
      el.hidden = words.length > 0 && !hit;
      if (hit) any = true;
      if (words.length && hit && el.tagName === 'DETAILS') el.open = true;
    });
    if (!words.length) panel.querySelectorAll('details.sess').forEach(function (d) { d.open = d.dataset.keep === '1'; });
    nohits.hidden = !(words.length && !any);
  }
  q.addEventListener('input', filter);

  tabs.forEach(function (b) {
    b.addEventListener('click', function () { history.replaceState(null, '', '#' + b.dataset.tab); show(b.dataset.tab); });
  });

  // Citation links (#s-YYYY-MM-DD) open that session.
  function route() {
    var h = location.hash.slice(1);
    var m = /^(s-\d{4}-\d{2}-\d{2})(-[a-z0-9-]+)?$/.exec(h);   // a session, or a section inside one
    if (m) {
      sview = 'recaps';   // a session link always shows Recaps (the saved view is left alone)
      show('sessions');
      var el = document.getElementById(m[1]);
      if (el) {
        el.dataset.keep = '1'; el.open = true;
        var target = document.getElementById(h) || el;
        target.scrollIntoView({ block: 'start' });
        requestAnimationFrame(function () { target.scrollIntoView({ block: 'start' }); });   // again once the opened body has laid out
        var sm = el.querySelector('summary'); if (sm && !m[2]) sm.focus({ preventScroll: true });
      }
      return;
    }
    show(h || 'overview');
  }
  window.addEventListener('hashchange', route);
  route();
})();
