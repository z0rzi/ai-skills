// The pill that says which sections were redrawn while the owner reads.

// The sections redrawn since the owner last clicked the pill, which names them in the order of the page.
// A click takes the owner to the first of them, and the pill leaves.
var updated = [], pill = el('button', 'pill');
pill.hidden = true;
document.body.append(pill);

function updatedOnPage() {
  return $$('section').filter(function (section) { return updated.includes(section.number); });
}

// Adds the sections `redrawn` to those the pill names, and leaves out those no longer on the page.
function showUpdated(redrawn) {
  updated.push(...redrawn.filter(function (number) { return !updated.includes(number); }));
  var shown = updatedOnPage().map(function (section) { return section.number; });
  pill.textContent = '↻ ' + (shown.length > 1 ? 'sections ' : 'section ') + shown.join(', ') + ' updated';
  pill.hidden = !shown.length;
}

pill.addEventListener('click', function () {
  var first = updatedOnPage()[0];
  if (first) first.scrollIntoView({ block: 'start', behavior: 'instant' });
  updated = [];
  pill.hidden = true;
});
