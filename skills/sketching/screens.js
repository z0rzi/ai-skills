// Rough screens to click through, made of ready parts, from the text of a drawing.

// What leads to a screen ends with `-> <its name>`.
function readLink(words) {
  var [, shown, to] = words.match(/^(.*?)(?:\s*-+>\s*(.*))?$/);
  return { words: shown, to: to };
}

function buttonOf(words) {
  var link = readLink(words);
  return linked(el('button', '', esc(link.words)), link.to);
}

// Each part, from its line.
var PARTS = {
  text: function (line) {
    return el('p', '', esc(withoutLines(line).rest));
  },
  button: function (line) {
    return buttonOf(withoutLines(line).rest);
  },
  sidebar: function (line) {
    return listOf('nav', line, function (entry) {
      return showMark(buttonOf(entry.kind === 'button' ? entry.rest : entry.words), entry.mark);
    });
  },
  form: function (line) {
    return listOf('div', line, function (field) {
      if (field.kind === 'button') return showMark(buttonOf(field.rest), field.mark);
      var [, name, words] = field.words.match(/^([^:]*):?(.*)/), value = readValue(words, field.mark);
      var label = el('label', '', esc(name)), input = el('input');
      input.name = name.trim();
      input.defaultValue = value.words;
      label.append(input);
      return showMark(label, value.mark);
    });
  },
  table: function (line) {
    return tableOf(line, readLink);
  },
};

function listOf(tag, line, make) {
  var part = titled(tag, line);
  linesUnder(line).forEach(function (under) { part.append(make(withoutLines(under))); });
  return part;
}

// A screen or a popup.
function screenOf(line) {
  var made = el('div', line.kind), body = el('div', 'body'), main = el('div'), scripts = [];
  if (!['screen', 'popup'].includes(line.kind)) throw new Error('neither a screen nor a popup: ' + line.words);
  made.dataset.name = line.rest;
  linesUnder(line).forEach(function (part) {
    if (part.kind === 'script') {
      scripts.push(part);
      return;
    }
    if (!Object.hasOwn(PARTS, part.kind)) {
      var parts = [...Object.keys(PARTS), 'script'].join(', ');
      throw new Error('"' + part.words + '" cannot be under "' + line.words + '", only: ' + parts);
    }
    (part.kind === 'sidebar' ? body : main).append(showMark(PARTS[part.kind](part), part.mark));
  });
  body.append(main);
  made.append(showMark(body, line.mark));
  scripts.forEach(function (script) { followRule(made, script); });
  return made;
}

// Shows the screen `name` of `box`, or the popup of that name over the screen already there.
function go(box, name) {
  var to = $$('[data-name]', box).find(function (s) { return s.dataset.name === name; });
  var leaving = to.matches('.popup') ? '.popup' : '[data-name]';
  $$(leaving, box).forEach(function (s) { s.classList.toggle('on', s === to); });
  $$('.names button', box).forEach(function (b) { b.classList.toggle('on', b.dataset.to === name); });
}

// The screens of `text`. The one shown is the one the owner is on in the figure `before`, or the first.
function screens(text, before) {
  var box = el('div'), tabs = el('div', 'names'), all = el('div', 'screens');
  all.append(...outline(text).map(screenOf));
  var names = $$('[data-name]', all).map(function (s) { return s.dataset.name; });
  names.forEach(function (name, i) {
    if (names.indexOf(name) < i) throw new Error('two screens ' + name);
    tabs.append(linked(el('button', 'chip', esc(name)), name));
  });
  $$('[data-to]', all).forEach(function (from) {
    var to = from.dataset.to;
    if (!names.includes(to)) throw new Error('no screen ' + to + ' for "-> ' + to + '"');
  });
  box.append(tabs, all);
  box.addEventListener('click', function (event) {
    var clicked = event.target.closest('[data-to]');
    if (clicked) go(box, clicked.dataset.to);
  });
  go(box, names[0]);
  ['.screen.on', '.popup.on'].forEach(function (shown) {
    var last = before && $(shown, before);
    if (last && names.includes(last.dataset.name)) go(box, last.dataset.name);
  });
  return box;
}
