// Draws the page's content, read from the script beside it, and follows it as it changes.
// `problems` settles once it is there, on what is wrong with its drawings: one message each.

var problems, content, drawn = 0, sections = {};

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

// What draws each kind, from its text and the figure it takes the place of. The other kinds are Mermaid's.
var KINDS = { screen: screens, popup: screens, table: table, map: map, terminal: terminal, html: html };

async function drawIn(box, text, before) {
  var { mark, words } = readMark(text), kind = words.split(' ', 1)[0];
  if (Object.hasOwn(KINDS, kind)) {
    box.append(KINDS[kind](text, before));
    return;
  }
  // Mermaid does not know the mark in front of its text.
  text = text.slice(text.indexOf(words));
  // Drawn by hand, the boxes of a mind map are pale, with words made for a dark box.
  if (mermaid.detectType(text) === 'mindmap') text += '\n%%{init: {"look": "classic"}}%%';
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
  var box = label.closest('.node, .rough-node, .timeline-node');
  // A class or a table has a label for each of its lines, after its name.
  if (box && $('text, foreignObject', box) !== label) box = null;
  if (!box && label.matches('rect:is(.actor, .note) + text')) box = label.parentElement;
  (box || label).classList.add(MARKS['?']);
}

// The figures of a place, to put over those `before`: each over the one with its caption, or at its rank.
// What is wrong with them is added to `wrong`.
async function figures(place, before, wrong) {
  var made = [];
  for (var i = 0; i < place.drawings.length; i++) {
    var drawing = place.drawings[i], figure = el('figure', 'fig'), box = el('div'), last = before[i];
    if (drawing.caption) {
      figure.appendChild(el('figcaption', '', esc(drawing.caption)));
      figure.caption = drawing.caption;
      last = before.find(function (f) { return f.caption === drawing.caption; }) || last;
    }
    figure.appendChild(box);
    figure.name = 'drawing ' + (i + 1) + (drawing.caption ? ' (' + drawing.caption + ')' : '');
    made.push(figure);
    try {
      await drawIn(box, drawing.text, last);
    } catch (e) {
      wrong.push(figure.name + ': ' + e.message);
    }
  }
  return made;
}

// The section of a place. One that has not changed is left alone, with what the owner did in it.
async function sectionOf(place, colours, wrong) {
  var key = place.kind + ' ' + place.name, section = sections[key];
  if (!section) {
    section = sections[key] = el('section', place.kind, '<h2>' + esc(place.name) + '</h2>');
    section.appendChild(el('div', 'drawings'));
  }
  var from = JSON.stringify([place.drawings, colours]);
  if (section.from !== from) {
    var box = section.lastChild;
    box.replaceChildren(...await figures(place, $$('figure', box), wrong));
    section.from = from;
  }
  section.classList.toggle('changed', place.changed);
  return section;
}

async function draw() {
  var colours = themeColours(), wrong = [], shown = [], main = $('main');
  mermaid.initialize({
    startOnLoad: false,
    suppressErrorRendering: true,
    theme: 'base',
    themeVariables: colours,
    look: 'handDrawn',
    handDrawnSeed: 1,
  });
  for (var place of content) shown.push(await sectionOf(place, colours, wrong));
  // A section that stays is never taken off the page: the browser would lose the owner's place.
  $$('section').forEach(function (s) { if (!shown.includes(s)) s.remove(); });
  shown.forEach(function (s, i) { if (main.children[i] !== s) main.insertBefore(s, main.children[i]); });
  followEnlarged();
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
