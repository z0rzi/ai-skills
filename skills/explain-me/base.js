/* explain-me base helpers, inlined by `assemble` into every explainer's <head>,
   so they exist before the fragment's own scripts run. All globals.

   DOM
     $(sel, root) / $$(sel, root)   querySelector / querySelectorAll (as an array)
     el(tag, cls, html)             new element; html is set as innerHTML
     svg(tag, attrs, parent)        new SVG element with attributes, appended to parent if given
     esc(s)                         HTML-escape a string
     fmt(n, digits)                 number formatted for <html lang> (1 234,5 in fr)

   Colours and theme
     cssVar('--c3')                 current value of a CSS variable
     color(i)                       palette colour i (1 … 6), current theme
     tint(c, alpha)                 c with transparency, for chart fills
     onTheme(fn)                    run fn now and again whenever light/dark switches;
                                    draw anything that reads colours inside it
     themedChart(canvas, build)     Chart.js chart from build() → config; rebuilt on theme
                                    switch, so build() reads colours and the figure's current
                                    state. Returns a handle: h.chart is the live chart,
                                    h.refresh() rebuilds it from build().
     plotLayout(extra)              Plotly layout with transparent background and theme
                                    colours, merged with extra; call inside onTheme

   Controls (each calls its callback once at start)
     range(input, fn, {out, fmt})   slider: fn(number) on every move; writes fmt(v) into out
     choice(container, fn)          buttons with data-v inside container: one is .on,
                                    fn(value) on click; starts on the .on one or the first
     stepper(container, n, render, {ms, labels, loop})
                                    prev / play-pause / next / scrub controls for steps
                                    0 … n-1, put at the top of container; render(i) draws
                                    step i; labels[i] (html) shown under the controls.
                                    Returns {go(i), play(), pause(), get i}
     tip(target, content)           hover tooltip; content is html or fn(event, target) → html
     tipShow(event, html) / tipHide()   same tooltip driven by hand (D3/SVG handlers)

   Code
     annotatedCode(container, code, notes, {start})
                                    real code as numbered lines; notes = [{lines: [3, 5], html}]
                                    put a numbered marker on the first line of each note and a
                                    note list below; hovering either side highlights both.
                                    lines are numbers in the snippet's own numbering (start,
                                    default 1); a pair [a, b] means a … b. */

function $(sel, root) { return (root || document).querySelector(sel); }
function $$(sel, root) { return Array.from((root || document).querySelectorAll(sel)); }
function el(tag, cls, html) {
  var e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html != null) e.innerHTML = html;
  return e;
}
function svg(tag, attrs, parent) {
  var e = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (var k in attrs || {}) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function fmt(n, digits) {
  var d = digits == null ? 0 : digits;
  return Number(n).toLocaleString(document.documentElement.lang || undefined,
    { minimumFractionDigits: d, maximumFractionDigits: d });
}

function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
function color(i) { return cssVar('--c' + i); }
function tint(c, alpha) {
  var a = alpha == null ? .2 : alpha, m = /^#([0-9a-f]{6})$/i.exec(c);
  if (!m) return 'color-mix(in srgb, ' + c + ' ' + Math.round(a * 100) + '%, transparent)';
  var n = parseInt(m[1], 16);
  return 'rgba(' + (n >> 16) + ',' + ((n >> 8) & 255) + ',' + (n & 255) + ',' + a + ')';
}

var _themeFns = [];
var _darkMq = window.matchMedia('(prefers-color-scheme: dark)');
_darkMq.addEventListener('change', function () {
  _chartDefaults();
  _themeFns.forEach(function (fn) { fn(); });
});
function onTheme(fn) { _themeFns.push(fn); fn(); }

function _chartDefaults() {
  if (!window.Chart) return;
  Chart.defaults.color = cssVar('--muted');
  Chart.defaults.borderColor = cssVar('--line');
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
}
function themedChart(canvas, build) {
  var h = { chart: null };
  h.refresh = function () {
    _chartDefaults();
    if (h.chart) h.chart.destroy();
    h.chart = new Chart(canvas, build());
  };
  _themeFns.push(h.refresh);
  h.refresh();
  return h;
}
function plotLayout(extra) {
  var base = {
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    font: { color: cssVar('--fg'), family: getComputedStyle(document.body).fontFamily },
    xaxis: { gridcolor: cssVar('--line'), zerolinecolor: cssVar('--line') },
    yaxis: { gridcolor: cssVar('--line'), zerolinecolor: cssVar('--line') },
    margin: { l: 50, r: 20, t: 20, b: 40 },
  };
  for (var k in extra || {}) {
    base[k] = (base[k] && typeof base[k] === 'object' && typeof extra[k] === 'object')
      ? Object.assign({}, base[k], extra[k]) : extra[k];
  }
  return base;
}

function range(input, fn, opts) {
  opts = opts || {};
  var f = opts.fmt || function (v) { return fmt(v, (String(input.step).split('.')[1] || '').length); };
  function upd() {
    var v = parseFloat(input.value);
    if (opts.out) opts.out.textContent = f(v);
    fn(v);
  }
  input.addEventListener('input', upd);
  upd();
}
function choice(container, fn) {
  var btns = $$('[data-v]', container);
  function pick(b) {
    btns.forEach(function (x) { x.classList.toggle('on', x === b); });
    fn(b.dataset.v);
  }
  btns.forEach(function (b) { b.addEventListener('click', function () { pick(b); }); });
  pick(btns.find(function (b) { return b.classList.contains('on'); }) || btns[0]);
}

function stepper(container, n, render, opts) {
  opts = opts || {};
  var ms = opts.ms || 1200, i = 0, timer = null;
  var fr = (document.documentElement.lang || '').slice(0, 2) === 'fr';
  var bar = el('div', 'stepper');
  var prev = el('button', '', '◀'), play = el('button', '', '▶'), next = el('button', '', '▶|');
  prev.title = fr ? 'Précédent' : 'Previous';
  next.title = fr ? 'Suivant' : 'Next';
  var scrub = el('input'); scrub.type = 'range'; scrub.min = 0; scrub.max = n - 1; scrub.step = 1;
  var count = el('span', 'count'), label = el('span', 'label');
  [prev, play, next, scrub, count].forEach(function (x) { bar.appendChild(x); });
  container.prepend(bar);
  if (opts.labels) bar.after(label);

  function go(k) {
    i = Math.max(0, Math.min(n - 1, k));
    scrub.value = i;
    count.textContent = (i + 1) + ' / ' + n;
    if (opts.labels) label.innerHTML = opts.labels[i];
    prev.disabled = i === 0;
    next.disabled = i === n - 1 && !opts.loop;
    render(i);
  }
  function pause() { clearInterval(timer); timer = null; play.textContent = '▶'; }
  function start() {
    if (i === n - 1) go(0);
    play.textContent = '❚❚';
    timer = setInterval(function () {
      if (i < n - 1) go(i + 1);
      else if (opts.loop) go(0);
      else pause();
    }, ms);
  }
  prev.onclick = function () { pause(); go(i - 1); };
  next.onclick = function () { pause(); go(i === n - 1 && opts.loop ? 0 : i + 1); };
  play.onclick = function () { timer ? pause() : start(); };
  scrub.oninput = function () { pause(); go(parseInt(scrub.value, 10)); };
  go(0);
  return { go: go, play: start, pause: pause, get i() { return i; } };
}

var _tip = null;
function tipShow(ev, html) {
  if (!_tip) { _tip = el('div', 'tip'); document.body.appendChild(_tip); }
  _tip.innerHTML = html;
  _tip.classList.add('on');
  var x = ev.clientX + 14, y = ev.clientY + 14, r = _tip.getBoundingClientRect();
  if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14;
  if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - 14;
  _tip.style.left = x + 'px';
  _tip.style.top = y + 'px';
}
function tipHide() { if (_tip) _tip.classList.remove('on'); }
function tip(target, content) {
  target.addEventListener('mousemove', function (ev) {
    tipShow(ev, typeof content === 'function' ? content(ev, target) : content);
  });
  target.addEventListener('mouseleave', tipHide);
}

function annotatedCode(container, code, notes, opts) {
  var start = (opts && opts.start) || 1;
  var src = code.replace(/^\n/, '').replace(/\s+$/, '').split('\n');
  var box = el('div', 'code'), list = el('div', 'notes'), rows = [], items = [];
  function span(nt) { var l = nt.lines; return [l[0], l.length > 1 ? l[1] : l[0]]; }
  src.forEach(function (line, k) {
    var num = start + k, row = el('span', 'cl', '<span class="gut">' + num + '</span>' + esc(line));
    notes.forEach(function (nt, j) {
      var s = span(nt);
      if (num === s[0]) row.insertAdjacentHTML('beforeend', '<span class="mk">' + (j + 1) + '</span>');
      if (num >= s[0] && num <= s[1]) { row.classList.add('has'); row.dataset.n = (row.dataset.n || '') + ' ' + j; }
    });
    rows.push(row);
    box.appendChild(row);
  });
  function hl(j) {
    rows.forEach(function (r, k) {
      var s = j == null ? null : span(notes[j]);
      r.classList.toggle('hl', s != null && start + k >= s[0] && start + k <= s[1]);
    });
    items.forEach(function (it, k) { it.classList.toggle('hl', k === j); });
  }
  notes.forEach(function (nt, j) {
    var it = el('div', 'nt', '<span class="mk">' + (j + 1) + '</span><div>' + nt.html + '</div>');
    it.addEventListener('mouseenter', function () { hl(j); });
    it.addEventListener('mouseleave', function () { hl(null); });
    items.push(it);
    list.appendChild(it);
  });
  rows.forEach(function (r) {
    if (!r.dataset.n) return;
    var j = parseInt(r.dataset.n.trim().split(' ')[0], 10);
    r.addEventListener('mouseenter', function () { hl(j); });
    r.addEventListener('mouseleave', function () { hl(null); });
  });
  container.appendChild(box);
  if (notes.length) container.appendChild(list);
}
