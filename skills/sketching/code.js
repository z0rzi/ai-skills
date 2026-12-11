// Pseudo-code, coloured by a tokenizer that knows no language in particular.

// The keywords of common languages and of pseudo-code in French, in any case: pseudo-code writes "If" as well as
// "if". `tant que` is a keyword of two words, read whole by TOKEN; `lorsqu` is `lorsque` before an apostrophe.
var KEYWORDS = new Set((
  'if else elif then end for foreach each while do loop in of return def fn func function let const var ' +
  'class new import from export and or not is match case when switch default break continue yield async ' +
  'await try catch except finally raise throw with as unless true false null nil none this self ' +
  'si sinon alors pour chaque dans quand lorsque lorsqu retourner retourne renvoyer renvoie et ou non vrai faux nul'
).split(' '));

// The keywords of SQL not in KEYWORDS, in capitals only: `Insert` in a sentence is a word of prose.
var SQL = new Set((
  'SELECT INSERT INTO VALUES UPDATE SET DELETE WHERE LIKE BETWEEN EXISTS JOIN LEFT RIGHT INNER OUTER ON ' +
  'GROUP BY ORDER HAVING LIMIT OFFSET DISTINCT UNION ALL ASC DESC CREATE ALTER DROP TABLE INDEX VIEW UNIQUE ' +
  'PRIMARY FOREIGN KEY REFERENCES CASCADE CONSTRAINT RETURNING CONFLICT NOTHING MERGE TRUNCATE BEGIN COMMIT ROLLBACK'
).split(' '));

// The verbs pseudo-code is written with, in French and English: what is done to the data. A fixed list of the
// common ones, in the forms they are written in, in small letters: `Insert` starts a sentence of prose. A French
// verb of the first group is given by its stem: `supprim` is `supprimer` and `supprimé`, `supprimée`, `supprimés`,
// `supprimées`.
var ACTIONS = new Set([
  ...(
    'supprim cré envoy purg enregistr ajout modifi calcul recalcul vérifi valid charg sauvegard archiv notifi ' +
    'relanc lanc annul bloqu débloqu stock insér récupér import export migr déplac copi remplac publi nettoy ' +
    'marqu génér filtr tri fusionn renomm appel rejet accept incrément déclench planifi'
  ).split(' ').flatMap(function (stem) { return ['er', 'é', 'ée', 'és', 'ées'].map(function (end) { return stem + end; }); }),
  ...(
    'écrire écrit écrite écrits écrites écrivent supprime suppriment crée créent ajoute ajoutent envoie envoient ' +
    'enregistre enregistrent relance relancent insère modifie notifie annule récupère calcule déclenche ' +
    'vérifie lance bloque stocke trie'
  ).split(' '),
  ...(
    'insert delete remove create write send purge update save store load fetch add push emit notify log print ' +
    'compute calculate validate check retry cancel reset clear flush append copy move rename schedule trigger ' +
    'publish import export upsert merge replace sort filter archive lock unlock enqueue'
  ).split(' ').flatMap(englishForms),
  ...'sent wrote written emitted emitting logged logging'.split(' '),
]);

// The forms an English verb is written in: `copy`, `copies`, `copied`, `copying`. An irregular verb gets a form
// no one writes, `sended`, which does no harm; its own forms are listed apart.
function englishForms(verb) {
  var stem = verb.replace(/e$/, ''), y = /[^aeiou]y$/.test(verb), root = verb.slice(0, -1);
  return [verb, y ? root + 'ies' : /(s|sh|ch|x)$/.test(verb) ? verb + 'es' : verb + 's', y ? root + 'ied' : stem + 'ed', stem + 'ing'];
}

// A letter, of any alphabet and accented or not, or a digit or `_`: what a word is made of.
var LETTER = /[\p{L}\p{M}\p{N}_]/.source;
// A word: `durées`, and `mise-à-jour` or `et/ou`, whose `-` and `/` join letters and are no operators.
var WORD = '[\\p{L}_]' + LETTER + '*(?:[-/]\\p{L}' + LETTER + '*)*';

// The words of a line, in order: spaces, a comment to the end of the line (`#` or `//` on their own),
// a string, a number, `tant que`, a word, an operator or an arrow, or any other character. `!` is one only in
// `!=`: alone, it ends a sentence as often.
var TOKEN = new RegExp([
  /(\s+)/.source,
  /((?<!\S)(?:#|\/\/)(?!\S).*)/.source,
  // A quote in a word is an apostrophe: "don't".
  /("(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`|(?<![\p{L}\p{M}\p{N}_])'(?:\\.|[^'\\])*')/.source,
  /(\d[\d_]*(?:\.\d+)?)/.source,
  // `tant qu'il` as well.
  '((?<!' + LETTER + ")[Tt]ant\\s+qu(?:e(?!" + LETTER + ")|(?=['’])))",
  '(' + WORD + ')',
  /(!=+|[-+*\/%=<>→←↔⇒⇐⇔≠≤≥≈×÷])/.source,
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
    var before = '';
    for (var match of part.text.matchAll(TOKEN)) {
      var [token, , isComment, string, numeral, tantQue, word, operator] = match;
      comment = comment || Boolean(isComment);
      var kind = comment ? 'comment' : string ? 'string' : numeral ? 'numeral' : tantQue ? 'keyword'
        : operator ? 'operator' : word ? kindOfWord(word, before, part.text[match.index + token.length]) : '';
      made.append(kind ? el('span', kind, esc(token)) : token);
      before = token;
    }
  });
  return made;
}

// What the word `word` is, in code, from itself and the words written right before and after it: a function
// called, `name(`, a property, `.name`, a keyword, a verb of pseudo-code, or a plain word ('').
// A name after a dot is never a keyword: `order.end`. A keyword before a bracket is one: `if(`.
// A word whose accents are written apart from their letters, `e` and U+0301, is read as one written whole, `é`.
function kindOfWord(word, before, after) {
  word = word.normalize('NFC');
  var lower = word.toLowerCase();
  if (before === '.') return after === '(' ? 'call' : 'property';
  if (KEYWORDS.has(lower) || SQL.has(word)) return 'keyword';
  if (after === '(') return 'call';
  return ACTIONS.has(word) ? 'action' : '';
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
