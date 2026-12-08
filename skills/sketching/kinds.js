// The kinds of drawing that are one part, from their text.

// The one part `text` is made of, with its lines under it.
function onePart(text, make) {
  var [line, other] = outline(text);
  if (other) throw new Error('"' + other.words + '" is not indented under "' + line.words + '"');
  return showMark(make(line), line.mark);
}

function table(text) {
  return onePart(text, function (line) {
    return tableOf(line, function (words) { return { words: words }; });
  });
}

// `readRow` gives the words of a row, and the screen it leads to if it does.
function tableOf(line, readRow) {
  var part = titled('div', line), made = el('table'), [titles, ...rows] = linesUnder(line).map(withoutLines);
  if (titles.text.startsWith('|')) throw new Error('a row of a table starts with "|": ' + titles.text);
  var columns = titles.text.split('|').map(readMark);
  made.append(rowOf('th', columns));
  rows.forEach(function (row) {
    var read = readRow(row.words), cells = read.words.split('|').map(function (words, i) {
      var column = (columns[i] || {}).mark;
      return readValue(words, column === '?' ? column : row.mark || column);
    });
    made.append(linked(rowOf('td', cells), read.to));
  });
  part.append(made);
  return part;
}

function rowOf(tag, cells) {
  var row = el('tr');
  cells.forEach(function (cell) { row.append(showMark(el(tag, '', esc(cell.words)), cell.mark)); });
  return row;
}

// A conversation in a terminal: what the user types starts with `>`, the rest is the agent's.
function terminal(text) {
  return onePart(text, function (line) {
    var part = titled('div', line), messages = linesUnder(line);
    var left = Math.min(...messages.map(function (message) { return message.indent; }));
    part.append(...messages.map(function (message) { return messageOf(message, left); }));
    return part;
  });
}

// A line of the conversation, with those indented under it. `left` is where what it is in starts.
function messageOf(line, left) {
  // `+` is part of what is said: the agent may show a diff.
  var { mark, words } = readValue(line.text), made = el('div', /^>(\s|$)/.test(words) ? 'typed' : '', esc(words));
  made.style.marginLeft = line.indent - left + 'ch';
  made.append(...line.under.map(function (under) { return messageOf(under, line.indent); }));
  return showMark(made, mark);
}
