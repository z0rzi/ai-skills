// A diagram or a map, clicked, is enlarged over the page: dragged to move it, zoomed with the wheel
// around the pointer, closed with Esc. Screens and drawings written by hand are not: clicks are theirs.

var ENLARGES = '.fig > div:has(> svg[id^=drawing]), .fig .map';
// What is drawn at its own size in a drawing, from which the enlarged copy takes its width.
var DRAWN = 'svg[id^=drawing], .ground';
// A small drawing fills the window up to this zoom at first.
var FIRST_ZOOM_MAX = 3;
var ZOOM_MIN = .2, ZOOM_MAX = 20;

// The drawing enlarged, with its copy and where that copy is: `x` and `y` in the window, and its zoom.
var enlarged = null;

// The copy of `drawing`, as wide as it is drawn at its own size.
function copyOf(drawing) {
  // An SVG has no offsetWidth.
  var copy = drawing.cloneNode(true), inner = $(DRAWN, drawing);
  var width = parseFloat(getComputedStyle(inner).maxWidth) || inner.getBoundingClientRect().width;
  // Around it, the dashed border of a drawing that is undecided.
  copy.style.boxSizing = 'content-box';
  copy.style.width = width + 'px';
  return copy;
}

function enlarge(drawing) {
  var cover = el('div', 'enlarged'), close = el('button', 'close', '×');
  var copy = copyOf(drawing), figure = drawing.closest('figure'), section = figure.closest('section');
  cover.append(copy, close);
  document.body.append(cover);
  var zoom = Math.min(innerWidth * .9 / copy.offsetWidth, innerHeight * .9 / copy.offsetHeight, FIRST_ZOOM_MAX);
  enlarged = {
    cover: cover, copy: copy, drawing: drawing, section: section,
    rank: $$('figure', section).indexOf(figure), zoom: zoom,
    x: (innerWidth - copy.offsetWidth * zoom) / 2, y: (innerHeight - copy.offsetHeight * zoom) / 2,
  };
  place();
  close.addEventListener('click', shrink);
  cover.addEventListener('wheel', zoomAt, { passive: false });
  cover.addEventListener('pointerdown', drag);
}

function place() {
  enlarged.copy.style.transform = `translate(${enlarged.x}px, ${enlarged.y}px) scale(${enlarged.zoom})`;
}

function shrink() {
  enlarged.cover.remove();
  enlarged = null;
}

// Zooms around the pointer: what is under it stays there. A wheel and a touchpad move by different steps.
function zoomAt(event) {
  event.preventDefault();
  var zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, enlarged.zoom * Math.exp(-event.deltaY / 500)));
  var by = zoom / enlarged.zoom;
  enlarged.x = event.clientX - (event.clientX - enlarged.x) * by;
  enlarged.y = event.clientY - (event.clientY - enlarged.y) * by;
  enlarged.zoom = zoom;
  place();
}

function drag(event) {
  if (event.button !== 0 || event.target.closest('.close')) return;
  var cover = enlarged.cover, last = event;
  cover.setPointerCapture(event.pointerId);
  cover.classList.add('dragged');
  function move(event) {
    enlarged.x += event.clientX - last.clientX;
    enlarged.y += event.clientY - last.clientY;
    last = event;
    place();
  }
  function end() {
    cover.classList.remove('dragged');
    cover.removeEventListener('pointermove', move);
  }
  cover.addEventListener('pointermove', move);
  cover.addEventListener('pointerup', end, { once: true });
  cover.addEventListener('pointercancel', end, { once: true });
}

// The drawing enlarged was drawn again: its copy takes the new one, where the old one was.
// It closes when the drawing has left the page.
function followEnlarged() {
  if (!enlarged || enlarged.drawing.isConnected) return;
  var figure = enlarged.section.isConnected && $$('figure', enlarged.section)[enlarged.rank];
  var drawing = figure && $(ENLARGES, figure);
  if (!drawing) {
    shrink();
    return;
  }
  var copy = copyOf(drawing);
  enlarged.copy.replaceWith(copy);
  Object.assign(enlarged, { copy: copy, drawing: drawing });
  place();
}

document.addEventListener('click', function (event) {
  var drawing = !enlarged && event.target.closest(ENLARGES);
  if (drawing) enlarge(drawing);
});

document.addEventListener('keydown', function (event) {
  if (enlarged && event.key === 'Escape') shrink();
});
