// The keys of a pager: j and k scroll the page down and up, h and l scroll sideways, left and right, the box in
// view that scrolls sideways (code, a table, a scatter). Held down, they repeat. Typed in a field, with a modifier
// key, or while a diagram is enlarged over the page, they are not the page's. Keys typed in a mockup stay in its
// frame, which the page never sees.

// A step: a few lines of text, down the page and sideways alike.
var STEP = 60;
// The boxes of the drawings that scroll sideways when what they hold is wider than they are.
var SIDEWAYS = '.code, .table, .scatter';

// Of the boxes on screen that scroll sideways, the one whose middle is nearest the window's middle. A box that
// holds all it has is left out: there is nothing in it to scroll to.
function sidewaysInView() {
  var nearest = null, distance = Infinity;
  for (var box of $$(SIDEWAYS)) {
    var rect = box.getBoundingClientRect();
    if (box.scrollWidth <= box.clientWidth) continue;
    if (rect.bottom <= 0 || rect.top >= innerHeight || rect.right <= 0 || rect.left >= innerWidth) continue;
    var away = Math.hypot(rect.left + rect.width / 2 - innerWidth / 2, rect.top + rect.height / 2 - innerHeight / 2);
    if (away < distance) [nearest, distance] = [box, away];
  }
  return nearest;
}

// Scrolls the box in view that scrolls sideways `by` pixels, to the right; with none, nothing moves.
function scrollSideways(by) {
  var box = sidewaysInView();
  if (box) box.scrollBy({ left: by, behavior: 'instant' });
}

// What each key moves.
var MOVES = {
  j: function () { scrollBy({ top: STEP, behavior: 'instant' }); },
  k: function () { scrollBy({ top: -STEP, behavior: 'instant' }); },
  h: function () { scrollSideways(-STEP); },
  l: function () { scrollSideways(STEP); },
};

document.addEventListener('keydown', function (event) {
  if (!Object.hasOwn(MOVES, event.key) || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
  if (enlarged || event.target.isContentEditable || event.target.closest('input, textarea, select')) return;
  event.preventDefault();
  MOVES[event.key]();
});
