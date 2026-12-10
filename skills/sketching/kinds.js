// The kinds of drawing that are one part, from their text.

// The one part `text` is made of, with its lines under it.
function onePart(text, make) {
  var [line, other] = outline(text);
  if (other) throw new Error('"' + other.words + '" is not indented under "' + line.words + '"');
  return showMark(make(line), line.mark);
}

// A table may end with a script, for the rule being decided: the owner types in its cells.
function table(text, before, next) {
  return onePart(text, function (line) {
    var last = linesUnder(line).at(-1), script = last.kind === 'script' && !last.words.includes('|') ? last : null;
    // Its rows are the lines before it.
    if (script) line.under.pop();
    var part = tableOf(line, Boolean(script), next);
    if (script) followRule(part, script);
    return part;
  });
}

// In a table `typed` in, each cell is a field, named by its column and its row: "Total Durand", the row
// being the words of its first cell. Each row has its number from `next`.
function tableOf(line, typed, next) {
  var part = titled('div', line), made = el('table'), [titles, ...rows] = linesUnder(line).map(withoutLines);
  if (titles.text.startsWith('|')) throw new Error('a row of a table starts with "|": ' + titles.text);
  var columns = titles.text.split('|').map(readMark);
  made.append(rowOf('th', columns));
  rows.forEach(function (row) {
    var cells = row.words.split('|').map(function (words, i) {
      var column = (columns[i] || {}).mark;
      return readValue(words, column === '?' ? column : row.mark || column);
    });
    var nameOf = typed && function (i) { return [(columns[i] || {}).words, cells[0].words].join(' ').trim(); };
    var drawn = rowOf('td', cells, nameOf);
    drawn.firstChild.dataset.line = next();
    made.append(drawn);
  });
  part.append(made);
  return part;
}

// With `nameOf`, each cell is a field the owner types in, with the name it gives.
function rowOf(tag, cells, nameOf) {
  var row = el('tr');
  cells.forEach(function (cell, i) {
    var made = el(tag);
    if (nameOf) made.append(fieldOf(nameOf(i), cell.words));
    else made.innerHTML = esc(cell.words);
    row.append(showMark(made, cell.mark));
  });
  return row;
}

// A conversation in a terminal: what the user types starts with `>`, the rest is the agent's.
function terminal(text, before, next) {
  return onePart(text, function (line) {
    var part = titled('div', line), messages = linesUnder(line);
    var left = Math.min(...messages.map(function (message) { return message.indent; }));
    part.append(...messages.map(function (message) { return messageOf(message, left, next); }));
    return part;
  });
}

// A line of the conversation, with those indented under it, each numbered by `next`. `left` is where what
// it is in starts.
function messageOf(line, left, next) {
  // `+` is part of what is said: the agent may show a diff.
  var { mark, words } = readValue(line.text), made = el('div', /^>(\s|$)/.test(words) ? 'typed' : '', esc(words));
  made.style.marginLeft = line.indent - left + 'ch';
  made.dataset.line = next();
  made.append(...line.under.map(function (under) { return messageOf(under, line.indent, next); }));
  return showMark(made, mark);
}
