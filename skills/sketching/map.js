// Schematic maps, from the text of a drawing: points, zones and lines on a plain background.

// The drawing, and the room around what is on it, for the names.
var WIDTH = 600, HEIGHT = 400, MARGIN = 60;

// The path of each kind of thing, and where its name is, from its places in the drawing.
// They are drawn in this order: a point is over a line, and both are over a zone.
var SHAPES = {
  // Two places are the opposite corners of a rectangle.
  zone: function (places) {
    var [a, b] = places, corners = places.length > 2 ? places : [a, [b[0], a[1]], b, [a[0], b[1]]];
    var { left, right, top } = edges(corners);
    return { path: 'M' + corners.join('L') + 'z', label: [(left + right) / 2, top] };
  },
  line: function (places) {
    var i = Math.floor(places.length / 2), [a, b] = [places[i - 1], places[i]];
    return { path: 'M' + places.join('L'), label: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] };
  },
  point: function ([[x, y]]) {
    return { path: 'M' + (x - 5) + ' ' + y + 'a5 5 0 1 0 10 0a5 5 0 1 0 -10 0z', label: [x, y] };
  },
};

function map(text) {
  return onePart(text, function (line) {
    var part = titled('div', line), ground = el('div', 'ground'), things = readThings(linesUnder(line));
    var drawing = svg('svg', { viewBox: [0, 0, WIDTH, HEIGHT].join(' ') }, ground);
    var at = placer(things.flatMap(function (thing) { return thing.places; }));
    Object.keys(SHAPES).forEach(function (kind) {
      things.filter(function (thing) { return thing.kind === kind; }).forEach(function (thing) {
        var { path, label } = SHAPES[kind](thing.places.map(at));
        svg('path', { d: path, class: [kind, MARKS[thing.mark]].join(' ') }, drawing);
        if (!thing.name && thing.mark !== '?') return;
        var name = el('span', kind, esc(thing.name));
        // Moved left by as much of its own width, a name never leaves the drawing.
        name.style.left = label[0] / WIDTH * 100 + '%';
        name.style.translate = '-' + name.style.left;
        name.style.top = label[1] / HEIGHT * 100 + '%';
        ground.append(showMark(name, thing.mark));
      });
    });
    part.append(ground);
    return part;
  });
}

// What is on a map, from its lines. A place is `<x> <y>`, or the name of a point.
function readThings(lines) {
  var points = {};
  var things = lines.map(withoutLines).map(function (line) {
    var [, kind, name, places] = line.words.match(/^(point|zone|line)\b\s*(.*?)\s*:\s+(.*)$/) || [];
    if (!kind) throw new Error('"' + line.words + '" is not "point <name>: <place>", nor a zone or a line');
    places = places.split(',').map(function (place) { return place.trim(); });
    if ((kind === 'point') !== (places.length === 1)) {
      throw new Error('a point has one place, a zone or a line several: "' + line.words + '"');
    }
    if (kind === 'point' && name) {
      if (Object.hasOwn(points, name)) throw new Error('two points ' + name);
      points[name] = places[0];
    }
    return { kind: kind, name: name, mark: line.mark, places: places };
  });
  things.forEach(function (thing) {
    thing.places = thing.places.map(function (place) {
      var found = (Object.hasOwn(points, place) ? points[place] : place).split(/\s+/).map(Number);
      if (found.length !== 2 || found.some(isNaN)) throw new Error('no point ' + place + ', and it is not "<x> <y>"');
      return found;
    });
  });
  return things;
}

function edges(places) {
  var xs = places.map(function (p) { return p[0]; }), ys = places.map(function (p) { return p[1]; });
  return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
}

// What turns a place of the map into its place in the drawing, which `places` fill. North is up.
function placer(places) {
  var { left, right, top, bottom } = edges(places);
  var unit = Math.max((right - left) / (WIDTH - 2 * MARGIN), (bottom - top) / (HEIGHT - 2 * MARGIN)) || 1;
  return function ([x, y]) {
    return [WIDTH / 2 + (x - (left + right) / 2) / unit, HEIGHT / 2 - (y - (top + bottom) / 2) / unit];
  };
}
