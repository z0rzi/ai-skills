// How the kinds of drawing made here read their text, and mark what is undecided or new in it.

// What is in front of words that are undecided, or new in an existing app.
var MARKS = { '?': 'undecided', '+': 'new' };

function readMark(words) {
  var [, mark, rest] = words.trim().match(/^(?:([?+])(?:\s+|$))?(.*)/);
  return { mark: mark, words: rest };
}

// A value may be undecided too. `+` is part of it: "+ 5 %".
function readValue(words, mark) {
  var value = readMark(words);
  return value.mark === '?' ? value : { mark: mark, words: words.trim() };
}

function showMark(made, mark) {
  if (mark) made.classList.add(MARKS[mark]);
  if (mark === '?') made.append(el('b', '', '?'));
  return made;
}

// The lines of `text`, each with those indented under it. `kind` is the first word, `rest` the others.
function outline(text) {
  var open = [{ indent: -1, under: [] }];
  text.split('\n').filter(function (line) { return line.trim(); }).forEach(function (line) {
    var { mark, words } = readMark(line), [, kind, rest] = words.match(/^(\S*)\s*(.*)/);
    var made = { text: line.trim(), indent: line.search(/\S/), mark: mark, words: words, kind: kind, rest: rest, under: [] };
    while (open.at(-1).indent >= made.indent) open.pop();
    open.at(-1).under.push(made);
    open.push(made);
  });
  return open[0].under;
}

function linesUnder(line) {
  if (!line.under.length) throw new Error('nothing in: ' + line.words);
  return line.under;
}

function withoutLines(line) {
  if (line.under.length) throw new Error('"' + line.under[0].words + '" cannot be under "' + line.words + '"');
  return line;
}

// `to` is the screen that `made` leads to, if it does.
function linked(made, to) {
  if (to != null) made.dataset.to = to;
  return made;
}

function titled(tag, line) {
  return el(tag, line.kind, line.rest && '<h3>' + esc(line.rest) + '</h3>');
}
