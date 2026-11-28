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

  function sessionsHTML() {
    var multi = channelsIn([].concat.apply([], D.sessions.map(function (s) { return s.parts; }))).length > 1;
    return '<p class="lede">' + D.sessions.length + ' sessions, newest first. The ' + D.sessions.filter(function (s) { return s.full; }).length + ' latest have full write-ups from the recordings; older ones come from the players’ notes.</p>' +
      D.sessions.map(function (s) {
        var chs = channelsIn(s.parts);
        return '<details class="sess' + (s.full ? ' full' : '') + (s.empty ? ' empty' : '') + '" id="s-' + s.d + '" data-chs="' + esc(chs.join(' ')) + '">' +
          '<summary><span class="date">' + s.day + ' ' + s.d + '</span>' + (s.full ? '<span class="pill">Full recap</span>' : '') +
          (chs.length > 1 ? '<span class="pill alt">' + chs.length + ' sources</span>' : '') +
          '<span class="sum">' + s.sum.replace(/<\/?p>/g, '') + '</span></summary><div class="body">' + partsHTML(s.parts, multi) + '</div></details>';
      }).join('');
  }
  var render = {
    sessions: sessionsHTML,
    places: function () {
      var map = (D.pages.map || []).map(function (p) { return p.html; }).join('');
      return (map ? '<figure class="map-fig"><div class="map-scroll">' + map + '</div>' +
        '<figcaption>A players’ sketch of the places in the notes, not the DM’s map and not to scale.</figcaption></figure>' : '') + page('places');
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
    var units = panel.querySelectorAll('details.sess, tbody tr, .prose > .part > ul > li, .prose > .part > ol > li, .prose > .part > p:not(.ch-label), .prose > .part > blockquote');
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
    if (/^s-\d{4}-\d{2}-\d{2}$/.test(h)) {
      show('sessions');
      var el = document.getElementById(h);
      if (el) { el.open = true; el.dataset.keep = '1'; el.scrollIntoView({ block: 'start' }); }
      return;
    }
    show(h || 'overview');
  }
  window.addEventListener('hashchange', route);
  route();
})();
