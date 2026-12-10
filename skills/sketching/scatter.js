// Scatter charts, drawn by the page in its own colours: points `<label>: <x> <y>`, in one or more series.

// The radius of a dot, and the height of the words around the plot, in pixels.
var DOT = 5, WORDS_HIGH = 16;

// A scatter: its title, its axes, `x-axis <name>` and `y-axis <name>`, then its points, or its series,
// `series <name>`, each with its points under it. It is drawn once it is on the page, as wide as its place.
function scatter(text) {
  return onePart(text, function (line) {
    var part = titled('div', line), chart = readScatter(linesUnder(line)), plot = el('div', 'plot');
    part.append(plot);
    if (chart.series[0].name !== null) {
      part.append(el('div', 'legend', chart.series.map(function (series, i) {
        return '<span><i class="sw ' + seriesColour(i) + '"></i>' + esc(series.name) + '</span>';
      }).join('')));
    }
    new ResizeObserver(function () { plotScatter(plot, chart); }).observe(plot);
    return part;
  });
}

function seriesColour(i) {
  return 'b' + (i % 6 + 1);
}

// The axes and the series of a scatter, from its lines. Points written with no series are one series with no name.
function readScatter(lines) {
  var axes = {}, series = [], loose = [];
  lines.forEach(function (line) {
    var [, kind, name] = line.text.match(/^(x-axis|y-axis|series)(?:\s+(.*))?$/) || [];
    if (!kind) return loose.push(pointOf(line));
    if (!name) throw new Error('"' + kind + '" has no name: "' + kind + ' <name>"');
    if (kind === 'series') return series.push({ name: name, points: linesUnder(line).map(pointOf) });
    withoutLines(line);
    if (Object.hasOwn(axes, kind)) throw new Error('two lines "' + kind + '"');
    axes[kind] = name;
  });
  if (!axes['x-axis'] || !axes['y-axis']) throw new Error('a scatter names its axes: "x-axis <name>" and "y-axis <name>"');
  if (series.length && loose.length) throw new Error('"' + loose[0].text + '" is in no series: once there are series, each point is in one');
  if (!series.length && !loose.length) throw new Error('a scatter has points: "<label>: <x> <y>"');
  return { x: axes['x-axis'], y: axes['y-axis'], series: series.length ? series : [{ name: null, points: loose }] };
}

// A point, from its line `<label>: <x> <y>`. Its label is as written, a mark in front of it included.
function pointOf(line) {
  withoutLines(line);
  var [, label, x, y] = line.text.match(/^(.*\S)\s*:\s+(\S+)\s+(\S+)$/) || [], number = /^-?(\d+\.?\d*|\.\d+)$/;
  if (!label || !number.test(x) || !number.test(y)) {
    throw new Error('"' + line.text + '" is not a point "<label>: <x> <y>", x and y two numbers, such as "Durand: 120 2.5"');
  }
  return { text: line.text, label: label, x: Number(x), y: Number(y) };
}

// An axis for `values`, with about `count` numbers along it: round numbers, every `step`. It goes a little
// past the values, so that no dot sits on its edge.
function axisOf(values, count) {
  var low = Math.min(...values), high = Math.max(...values), pad = (high - low) / 20 || Math.abs(low) / 2 || 1;
  low -= pad;
  high += pad;
  var raw = (high - low) / count, power = 10 ** Math.floor(Math.log10(raw)), step = power * [1, 2, 5, 10].find(function (nice) {
    return raw / power <= nice;
  });
  var decimals = Math.max(0, -Math.floor(Math.log10(step) + 1e-9)), ticks = [];
  for (var i = Math.ceil(low / step); i * step <= high; i++) ticks.push(Number((i * step).toFixed(decimals)));
  return { low: low, high: high, ticks: ticks, decimals: decimals };
}

function svgText(words, attrs, parent) {
  var made = svg('text', attrs, parent);
  made.textContent = words;
  return made;
}

// Draws `chart` in `plot`, at the size it has on the page.
function plotScatter(plot, chart) {
  var width = plot.clientWidth, height = plot.clientHeight;
  if (!width || !height) return;
  var drawing = svg('svg', { width: width, height: height, viewBox: [0, 0, width, height].join(' ') });
  plot.replaceChildren(drawing);
  var points = chart.series.flatMap(function (series) { return series.points; });
  // The plot is the box the dots are in, between the numbers along the axes and their names.
  var top = WORDS_HIGH * 1.5, bottom = height - WORDS_HIGH * 2.5;
  var yAxis = axisOf(points.map(function (p) { return p.y; }), Math.max(2, Math.round((bottom - top) / 50)));
  var grid = svg('g', { class: 'grid' }, drawing), alongY = svg('g', { class: 'ticks y' }, drawing);
  var yTicks = yAxis.ticks.map(function (tick) {
    return svgText(tick.toFixed(yAxis.decimals), { 'text-anchor': 'end', 'dominant-baseline': 'central' }, alongY);
  });
  var left = Math.max(...yTicks.map(function (tick) { return tick.getComputedTextLength(); })) + 10, right = width - WORDS_HIGH;
  var xAxis = axisOf(points.map(function (p) { return p.x; }), Math.max(2, Math.round((right - left) / 90)));
  var atX = function (value) { return left + (value - xAxis.low) / (xAxis.high - xAxis.low) * (right - left); };
  var atY = function (value) { return bottom - (value - yAxis.low) / (yAxis.high - yAxis.low) * (bottom - top); };
  yAxis.ticks.forEach(function (tick, i) {
    yTicks[i].setAttribute('x', left - 6);
    yTicks[i].setAttribute('y', atY(tick));
    svg('line', { x1: left, x2: right, y1: atY(tick), y2: atY(tick) }, grid);
  });
  var alongX = svg('g', { class: 'ticks x' }, drawing);
  xAxis.ticks.forEach(function (tick) {
    svgText(tick.toFixed(xAxis.decimals), { x: atX(tick), y: bottom + 6, 'text-anchor': 'middle', 'dominant-baseline': 'hanging' }, alongX);
    svg('line', { x1: atX(tick), x2: atX(tick), y1: top, y2: bottom }, grid);
  });
  svg('path', { class: 'axes', d: 'M' + left + ' ' + top + 'V' + bottom + 'H' + right }, drawing);
  svgText(chart.y, { class: 'name', x: 0, y: WORDS_HIGH * .75, 'dominant-baseline': 'central' }, drawing);
  svgText(chart.x, { class: 'name', x: (left + right) / 2, y: height - WORDS_HIGH * .5, 'text-anchor': 'middle', 'dominant-baseline': 'central' }, drawing);
  var dots = [], groups = chart.series.map(function (series, i) {
    var group = svg('g', { class: 'series ' + seriesColour(i) }, drawing);
    return series.points.map(function (point) {
      var made = svg('g', { class: 'point' }, group), at = [atX(point.x), atY(point.y)];
      svg('circle', { cx: at[0], cy: at[1], r: DOT }, made);
      dots.push(boxOf(at[0] - DOT, at[1] - DOT, 2 * DOT, 2 * DOT));
      return { made: made, at: at, label: point.label };
    });
  });
  // Each label goes where it covers the least of the dots, of the words around the plot and of the labels before it.
  var placed = $$('text', drawing).map(function (words) {
    var box = words.getBBox();
    return boxOf(box.x, box.y, box.width, box.height);
  });
  groups.flat().forEach(function (point) {
    // Drawn at 0 0 first, for its size, and how far from its corner its text starts.
    var label = svgText(point.label, { 'dominant-baseline': 'central' }, point.made), size = label.getBBox();
    var box = placeLabel(point.at, size.width, size.height, dots.concat(placed), width, height);
    label.setAttribute('x', box.left - size.x);
    label.setAttribute('y', box.top - size.y);
    placed.push(box);
    // A label away from its dot, among others, has a line to it.
    var [x, y] = point.at, near = [Math.min(Math.max(x, box.left), box.right), Math.min(Math.max(y, box.top), box.bottom)];
    if (Math.hypot(near[0] - x, near[1] - y) > DOT + 4) {
      point.made.prepend(svg('line', { x1: x, y1: y, x2: near[0], y2: near[1] }));
    }
  });
}

function boxOf(left, top, wide, high) {
  return { left: left, right: left + wide, top: top, bottom: top + high };
}

// Where a label `wide` and `high` goes around the dot at `at`: beside it, above, below or on a corner, close
// to it or, among dots close together, further away. The first that covers the least of `taken` and stays in
// the drawing, `width` by `height`.
function placeLabel(at, wide, high, taken, width, height) {
  var [x, y] = at, places = [DOT + 3, DOT + 3 + high, DOT + 3 + 2 * high].flatMap(function (gap) {
    var corner = gap * .7;
    return [
      [x + gap, y - high / 2], [x - gap - wide, y - high / 2], [x - wide / 2, y - gap - high], [x - wide / 2, y + gap],
      [x + corner, y - corner - high], [x + corner, y + corner], [x - corner - wide, y - corner - high], [x - corner - wide, y + corner],
    ];
  }).map(function ([left, top]) { return boxOf(left, top, wide, high); });
  var cost = function (box) {
    // Out of the drawing is worse than over something.
    var outside = Math.max(0, -box.left) + Math.max(0, box.right - width) + Math.max(0, -box.top) + Math.max(0, box.bottom - height);
    return taken.reduce(function (sum, other) { return sum + overlap(box, other); }, outside * high * 10);
  };
  return places.reduce(function (best, box) { return cost(box) < cost(best) ? box : best; });
}

function overlap(a, b) {
  return Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
}
