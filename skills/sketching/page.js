// Draws the page's content, read from the script beside it, and follows it as it changes.
// `problems` settles once it is there, on what is wrong with its drawings: one message each.

var problems, content, drawn = 0, sections = {}, headingBoxes = {}, story = el('div', 'story');
// Whether the page was drawn once: the sections drawn from then on are redrawn.
var drawnOnce = false;

// Mermaid's `base` theme works shades out of real colours, so it cannot take CSS variables.
function themeColours() {
  var colours = {
    darkMode: matchMedia('(prefers-color-scheme: dark)').matches,
    background: cssVar('--card'), textColor: cssVar('--fg'), lineColor: cssVar('--muted'),
    primaryColor: cssVar('--code-bg'), primaryTextColor: cssVar('--fg'), primaryBorderColor: color(1),
    edgeLabelBackground: cssVar('--card'),
  };
  // Timelines and mind maps: their coloured boxes, and the middle of the mind map.
  colours.git0 = cssVar('--fg');
  colours.gitBranchLabel0 = cssVar('--bg');
  for (var i = 0; i < 12; i++) {
    colours['cScale' + i] = color(i % 6 + 1);
    colours['cScaleLabel' + i] = cssVar('--bg');
    colours['pie' + (i + 1)] = color(i % 6 + 1);
  }
  colours.pieSectionTextColor = cssVar('--bg');
  colours.pieOpacity = 1;
  // A chart takes those it is not given from Mermaid's light theme.
  colours.xyChart = { backgroundColor: 'transparent', plotColorPalette: [1, 2, 3, 4, 5, 6].map(color).join() };
  ['title', 'dataLabel', 'legendText'].forEach(function (part) { colours.xyChart[part + 'Color'] = cssVar('--fg'); });
  ['Title', 'Label', 'Tick', 'Line'].forEach(function (part) {
    colours.xyChart['xAxis' + part + 'Color'] = colours.xyChart['yAxis' + part + 'Color'] = cssVar('--fg');
  });
  return colours;
}

function load() {
  return new Promise(function (resolve, reject) {
    var script = el('script');
    // A new address each time: the browser may keep what it read at the last one.
    script.src = 'sketch.js?' + Date.now();
    script.onload = function () { script.remove(); resolve(); };
    script.onerror = reject;
    document.head.appendChild(script);
  });
}

// What draws each kind, from its text, the figure it takes the place of, and what gives the number of each
// of its lines. The other kinds are Mermaid's.
var KINDS = { code: code, table: table, scatter: scatter, terminal: terminal, html: html };

async function drawIn(box, text, before, next) {
  var { mark, words } = readMark(text), kind = words.split(' ', 1)[0];
  if (Object.hasOwn(KINDS, kind)) {
    box.append(KINDS[kind](text, before, next));
    return;
  }
  // Mermaid does not know the mark in front of its text.
  text = text.slice(text.indexOf(words));
  try {
    mermaid.detectType(text);
  } catch (e) {
    throw new Error('no kind of drawing "' + kind + '": sketch --help lists them');
  }
  box.innerHTML = (await mermaid.render('drawing' + drawn++, text)).svg;
  var labels = $$('text, foreignObject', box);
  if (!labels.length) throw new Error('nothing is drawn');
  labels.forEach(function (label) {
    // Mermaid puts some labels in brackets.
    if (readMark(label.textContent.replace(/^\[/, '')).mark === '?') showUndecided(label);
  });
  showMark(box, mark);
}

// Marks what has this label in a Mermaid diagram: its box, or the label alone when it has none.
function showUndecided(label) {
  var box = label.closest('.node, .timeline-node');
  // A class or a table has a label for each of its lines, after its name.
  if (box && $('text, foreignObject', box) !== label) box = null;
  if (!box && label.matches('rect:is(.actor, .note) + text')) box = label.parentElement;
  (box || label).classList.add(MARKS['?']);
}

// The figures of a section, to put over those `before`: each over the one with its caption, or at its rank.
// What is wrong with them is added to `wrong`.
async function figures(section, before, wrong) {
  // The lines of a section are numbered across its drawings: 4.1, 4.2...
  var made = [], lines = 0, next = function () { return section.number + '.' + ++lines; };
  for (var i = 0; i < section.drawings.length; i++) {
    var drawing = section.drawings[i], figure = el('figure', 'fig'), box = el('div'), last = before[i];
    if (drawing.role) showRole(figure, drawing.role);
    if (drawing.caption) {
      figure.appendChild(el('figcaption', '', esc(drawing.caption)));
      figure.caption = drawing.caption;
      last = before.find(function (f) { return f.caption === drawing.caption; }) || last;
    }
    figure.appendChild(box);
    figure.name = 'drawing ' + (i + 1) + (drawing.caption ? ' (' + drawing.caption + ')' : '');
    made.push(figure);
    try {
      await drawIn(box, drawing.text, last, next);
    } catch (e) {
      wrong.push(figure.name + ': ' + e.message);
    }
  }
  return made;
}

// What a drawing is, `role`: what exists today, an option ("A"), or what the AI proposes ("proposal", or
// "proposal B" for an option it recommends). Its badge says so, and its class gives its border.
function showRole(figure, role) {
  var kind = role === 'today' ? 'today' : role.startsWith('proposal') ? 'proposal' : 'option';
  figure.classList.add(kind);
  figure.appendChild(el('b', 'role', esc(role.replace(' ', ' · '))));
}

// The marks of a section, on it and on its line of the story, in words: the questions of the round it serves,
// and whether it was drawn since the round started, "new" when its number was not on the page then. A page
// that has had no round yet says neither.
function marksOf(section) {
  var asking = section ? section.asking : [], since = '';
  if (section && section.changed && content.round) since = content.round.includes(section.number) ? 'changed' : 'new';
  return {
    questions: asking.length ? ' <span class="questions">' + asking.map(esc).join(' ') + '</span>' : '',
    since: since && ' <span class="since">' + since + '</span>',
  };
}

function numbered(number, words) {
  return '<b class="number">' + number + '</b> ' + esc(words);
}

// The title of a heading, in the story and over its sections. Lines and sections under no heading have none.
function titleOf(heading) {
  return heading === null ? '' : '<h2>' + esc(heading) + '</h2>';
}

// The story, from its headings with their lines, each line tied to the section of its number when there is one,
// with the marks of that section: lines of one number share them. A line with no number shows its words alone.
// Drawn again only when it changes.
function storyOf(told, byNumber) {
  var html = told.map(function (heading) {
    return titleOf(heading.heading) + heading.lines.map(function (line) {
      var section = byNumber[line.number], marks = marksOf(section);
      var words = line.number === null ? esc(line.text) : numbered(line.number, line.text);
      if (section) words = '<a href="#section-' + line.number + '">' + words + '</a>';
      return '<div class="line">' + words + marks.questions + marks.since + '</div>';
    }).join('');
  }).join('');
  if (story.from !== html) story.innerHTML = story.from = html;
  return story;
}

// The headings below the story, each with the numbers of its sections: those of its lines, but for a number
// a line under a heading above already has. The sections with no line go with those under no heading, at the
// end if no section is under none.
function headingsOf(content) {
  var headings = [], told = [];
  for (var heading of content.story || []) {
    var numbers = [];
    for (var line of heading.lines) {
      if (line.number === null || told.includes(line.number)) continue;
      told.push(line.number);
      numbers.push(line.number);
    }
    headings.push({ heading: heading.heading, numbers: numbers });
  }
  var untold = content.sections.map(function (s) { return s.number; }).filter(function (n) { return !told.includes(n); });
  if (untold.length) {
    var none = headings.find(function (heading) { return heading.heading === null && heading.numbers.length; });
    if (!none) headings.push(none = { heading: null, numbers: [] });
    none.numbers.push(...untold);
  }
  return headings.map(function (heading) {
    var under = content.sections.filter(function (s) { return heading.numbers.includes(s.number); });
    return { heading: heading.heading, sections: under.sort(function (a, b) { return a.number - b.number; }) };
  }).filter(function (heading) { return heading.sections.length; });
}

// The box of a heading, which its sections go in, side by side.
function headingOf(heading) {
  var key = JSON.stringify(heading), made = headingBoxes[key];
  if (!made) {
    made = headingBoxes[key] = el('div', 'heading', titleOf(heading));
    made.appendChild(el('div', 'sections'));
    // The titles of its sections stick under its own, as tall as it is.
    var h2 = $('h2', made);
    if (h2) new ResizeObserver(function () { made.style.setProperty('--heading', h2.getBoundingClientRect().height + 'px'); }).observe(h2);
  }
  return made;
}

// The section of its number. Its drawings, when they have not changed, are left alone, with what the owner did in them.
// Its number is added to `redrawn` when its title or drawings are new.
async function sectionOf(section, colours, wrong, redrawn) {
  var made = sections[section.number], drawnFrom = JSON.stringify([section.title, section.drawings]);
  if (!made) {
    made = sections[section.number] = el('section', '', '<div class="title"></div>');
    made.id = 'section-' + section.number;
    made.number = section.number;
    made.drawings = el('div', 'drawings');
    // Over the last drawings of a section being redrawn.
    made.drawings.appendChild(el('div', 'being-redrawn', 'being redrawn'));
    made.appendChild(made.drawings);
  }
  if (made.drawnFrom !== drawnFrom) redrawn.push(section.number);
  made.drawnFrom = drawnFrom;
  var marks = marksOf(section), title = '<h3>' + numbered(section.number, section.title) + marks.questions + '</h3>' + marks.since;
  if (made.titled !== title) $('.title', made).innerHTML = made.titled = title;
  var from = JSON.stringify([section.drawings, colours]);
  if (made.from !== from) {
    var box = made.drawings;
    box.replaceChildren(box.firstChild, ...await figures(section, $$('figure', box), wrong));
    made.from = from;
  }
  made.className = section.redrawing ? 'redrawing' : '';
  return made;
}

// Puts `children` in `box` in this order, and takes the others off. One that stays is never taken off:
// the browser would lose the owner's place.
function arrange(box, children) {
  [...box.children].forEach(function (child) { if (!children.includes(child)) child.remove(); });
  children.forEach(function (child, i) { if (box.children[i] !== child) box.insertBefore(child, box.children[i]); });
}

async function draw() {
  var colours = themeColours(), wrong = [], shown = [], byNumber = {}, redrawn = [];
  mermaid.initialize({
    startOnLoad: false,
    suppressErrorRendering: true,
    theme: 'base',
    themeVariables: colours,
  });
  content.sections.forEach(function (section) { byNumber[section.number] = section; });
  if (content.story) shown.push(storyOf(content.story, byNumber));
  for (var heading of headingsOf(content)) {
    var made = headingOf(heading.heading), under = [];
    for (var section of heading.sections) under.push(await sectionOf(section, colours, wrong, redrawn));
    arrange(made.lastChild, under);
    shown.push(made);
  }
  arrange($('main'), shown);
  followEnlarged();
  if (drawnOnce) showUpdated(redrawn);
  drawnOnce = true;
  // A frame loads once it is on the page.
  for (var frame of $$('iframe')) {
    for (var message of await frame.checked) wrong.push(frame.closest('figure').name + ': ' + message);
  }
  return wrong;
}

async function follow() {
  try {
    await load();
  } catch (e) {
    // The page was deleted. It does not know the language of the grilling, so it says so in both.
    $('main').innerHTML = '<p>The grilling is over.</p><p lang="fr">Le grilling est terminé.</p>';
    return;
  }
  var wrong = await draw();
  setTimeout(follow, 1000);
  return wrong;
}

problems = follow();
