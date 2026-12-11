// Pseudo-code, coloured by a tokenizer that knows no language in particular.

// The keywords of common languages, in any case: pseudo-code writes "If" as well as "if".
var KEYWORDS = new Set((
  'if else elif then end for foreach each while do loop in of return def fn func function let const var ' +
  'class new import from export and or not is match case when switch default break continue yield async ' +
  'await try catch except finally raise throw with as unless true false null nil none this self'
).split(' '));

// The words of a line, in order: spaces, a comment to the end of the line (`#` or `//` on their own),
// a string, a number, a word, or any other character.
var TOKEN = new RegExp([
  /(\s+)/.source,
  /((?<!\S)(?:#|\/\/)(?!\S).*)/.source,
  // A quote in a word is an apostrophe: "don't".
  /("(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`|(?<![\p{L}\p{N}_])'(?:\\.|[^'\\])*')/.source,
  /(\d[\d_]*(?:\.\d+)?)/.source,
  /([\p{L}_][\p{L}\p{N}_]*)/.source,
  /(.)/.source,
].join('|'), 'guy');

// What the owner reads in the line `code`, numbered `number`: its words coloured, and its holes, `[❓ <options>]`.
// A comment goes on past a hole, to the end of the line.
function codeOf(code, number) {
  var made = document.createDocumentFragment(), comment = false;
  holesIn(code, number).forEach(function (part) {
    if (part.hole !== undefined) {
      made.append(el('span', 'hole', esc('❓ ' + part.hole)));
      return;
    }
    for (var [token, , isComment, string, number, word] of part.text.matchAll(TOKEN)) {
      comment = comment || Boolean(isComment);
      var kind = comment ? 'comment' : string ? 'string' : number ? 'numeral' : word && KEYWORDS.has(word.toLowerCase()) ? 'keyword' : '';
      made.append(kind ? el('span', kind, esc(token)) : token);
    }
  });
  return made;
}

// The line `code`, numbered `number`, cut into its text and its holes. A hole may hold brackets of its own.
function holesIn(code, number) {
  var parts = [], at = 0, start;
  while ((start = code.indexOf('[❓', at)) >= 0) {
    var depth = 0, end = start;
    for (; end < code.length; end++) {
      if (code[end] === '[') depth++;
      else if (code[end] === ']' && !--depth) break;
    }
    if (end === code.length) throw new Error('line ' + number + ': the hole "' + code.slice(start) + '" is not closed: "]" is missing');
    parts.push({ text: code.slice(at, start) }, { hole: code.slice(start + 2, end).replace(/^\uFE0F/, '').trim() });
    at = end + 1;
  }
  parts.push({ text: code.slice(at) });
  return parts;
}

// What a line of code shows, from what is written: 🤖 in front of a line the AI decided, and `- ` or `+ `
// in front of a line removed or added, after the line's indentation, which the code keeps.
function readLine(written) {
  var indent = written.match(/^\s*/)[0], rest = written.slice(indent.length), line = { robot: false, sign: '' }, found;
  while ((found = !line.robot && /^🤖\uFE0F?(?: |$)/u.exec(rest)) || (found = !line.sign && /^([+-])(?: |$)/.exec(rest))) {
    if (found[1]) line.sign = found[1];
    else line.robot = true;
    rest = rest.slice(found[0].length);
  }
  line.code = indent + rest;
  return line;
}

// A code drawing: its first line is `code` and its title, its lines are under it. It is not read by `outline`,
// which keeps no blank line and no indentation as written: code keeps both.
function code(text, before, next) {
  var [first, ...lines] = text.split('\n'), { mark, words } = readMark(first), title = words.replace(/^\S*\s*/, '');
  var top = first.search(/\S/);
  while (lines.length && !lines[0].trim()) lines.shift();
  while (lines.length && !lines.at(-1).trim()) lines.pop();
  if (!lines.length) throw new Error('nothing in: ' + words);
  lines.forEach(function (line) {
    if (line.trim() && line.search(/\S/) <= top) throw new Error('"' + line.trim() + '" is not indented under "' + words + '"');
  });
  lines = lines.map(readLine);
  // Where the code starts: the least indented line.
  var left = Math.min(...lines.filter(function (line) { return line.code.trim(); }).map(function (line) { return line.code.search(/\S/); }));
  var part = el('div', 'pseudocode', title && '<h3>' + esc(title) + '</h3>'), box = el('div', 'code');
  // The 🤖 and sign columns, only in a drawing that has a line using them.
  var anyRobot = lines.some(function (line) { return line.robot; }), anySign = lines.some(function (line) { return line.sign; });
  lines.forEach(function (line) {
    var row = el('span', ['cl', { '-': 'removed', '+': 'added' }[line.sign]].filter(Boolean).join(' ')), src = el('span', 'src');
    if (line.robot || line.sign || line.code.trim()) {
      row.dataset.line = next();
      src.append(codeOf(line.code.slice(left), row.dataset.line));
    } else src.textContent = ' ';
    // An empty column holds a space, which gives it the line's height: it hides the code scrolled under it.
    if (anyRobot) row.append(el('span', 'robot', line.robot ? '🤖' : ' '));
    if (anySign) row.append(el('span', 'sign', line.sign || ' '));
    row.append(src);
    box.append(row);
  });
  // The number column is as wide as the drawing's longest number.
  box.style.setProperty('--digits', Math.max(...[...box.children].map(function (row) { return (row.dataset.line || '').length; })));
  part.append(box);
  return showMark(part, mark);
}
