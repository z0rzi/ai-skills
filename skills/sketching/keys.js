// The keys of a pager: j and k scroll the page down and up, h and l scroll sideways, left and right, the box in
// view that scrolls sideways (code, a table, a scatter). A tap glides one step; held down, a key scrolls on at a
// steady speed until it is let go, whatever the keyboard's own repeat, and the page then eases to a stop. Typed
// in a field, with a modifier key, or while a diagram is enlarged over the page, they are not the page's. Keys
// typed in a mockup stay in its frame, which the page never sees.

// A step: a few lines of text, down the page and sideways alike.
var STEP = 60;
// How long a tap lasts at most, in milliseconds: held longer, a key scrolls on past its step.
var TAP = 120;
// How fast a key held down scrolls, in pixels a second.
var SPEED = 1000;
// How quickly a scroller catches up with where it is heading: the time, in milliseconds, it takes to cover
// about two thirds of the way left. A step is covered in about 130 milliseconds.
var CATCH_UP = 30;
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

// What each key moves, and which way: the window down, or the box in view to the right, for a positive way.
var MOVES = {
  j: { scroller: function () { return window; }, way: 1 },
  k: { scroller: function () { return window; }, way: -1 },
  h: { scroller: sidewaysInView, way: -1 },
  l: { scroller: sidewaysInView, way: 1 },
};

// How far each scroller, the window or a box, still has to go, in pixels. A press adds to it, wherever the
// scroller is: presses that come while it moves take it on from where it was heading, rather than starting over.
var ahead = new Map();
// The keys held down, by where they are on the keyboard, each with its scroller, its way and when it was pressed.
// Of the keys held on a scroller, only the last one pressed moves it.
var held = new Map();
// Whether the frames move the scrollers, and the time of the last one that did.
var gliding = false, lastFrame = null;

// Moves `scroller` `by` pixels, down or to the right, and gives how far it went: less at the end of what it holds.
// Each move is the owner's own scroll: the place kept on a redraw (place.js) moves the page on top of it.
function scrolled(scroller, by) {
  if (scroller === window) {
    var before = scrollY;
    scrollBy({ top: by, behavior: 'instant' });
    return scrollY - before;
  }
  var left = scroller.scrollLeft;
  scroller.scrollBy({ left: by, behavior: 'instant' });
  return scroller.scrollLeft - left;
}

// Whether a key held down moves `scroller`.
function holding(scroller) {
  return [...held.values()].some(function (key) { return key.scroller === scroller; });
}

// At each frame: the keys held past a tap take their scrollers further, then each scroller covers part of the
// way it has left, at least a pixel, so that it moves at every frame until it gets there.
function glide(now) {
  // A frame late after a long wait moves no further than one a tenth of a second after the last.
  var elapsed = lastFrame === null ? 1000 / 60 : Math.min(now - lastFrame, 100);
  lastFrame = now;
  // A diagram enlarged over the page, or a box gone with a redraw, takes the keys held from what they moved.
  for (var [code, key] of held) {
    if (enlarged || (key.scroller !== window && !key.scroller.isConnected)) held.delete(code);
  }
  for (var key of held.values()) {
    var pushed = Math.min(elapsed, now - key.since - TAP);
    if (pushed > 0) ahead.set(key.scroller, (ahead.get(key.scroller) || 0) + key.way * SPEED * pushed / 1000);
  }
  var part = 1 - Math.exp(-elapsed / CATCH_UP);
  for (var [scroller, toGo] of ahead) {
    var whole = Math.trunc(toGo);
    var move = Math.sign(whole) * Math.min(Math.abs(whole), Math.max(1, Math.round(Math.abs(toGo) * part)));
    var moved = move && scrolled(scroller, move);
    // Nothing moved: the scroller is at the end of what it holds.
    toGo = move && !moved ? 0 : toGo - moved;
    if (Math.abs(toGo) >= 1 || (toGo && holding(scroller))) ahead.set(scroller, toGo);
    else ahead.delete(scroller);
  }
  if (ahead.size || held.size) requestAnimationFrame(glide);
  else [gliding, lastFrame] = [false, null];
}

// Takes `scroller` a step further `way`, and holds it going that way while the key at `code` is down.
function press(code, scroller, way) {
  for (var [other, key] of held) if (key.scroller === scroller) held.delete(other);
  held.set(code, { scroller: scroller, way: way, since: performance.now() });
  ahead.set(scroller, (ahead.get(scroller) || 0) + way * STEP);
  if (gliding) return;
  gliding = true;
  requestAnimationFrame(glide);
}

document.addEventListener('keydown', function (event) {
  if (!Object.hasOwn(MOVES, event.key) || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
  if (enlarged || event.target.isContentEditable || event.target.closest('input, textarea, select')) return;
  event.preventDefault();
  // The keyboard's own repeat of a key held down: the key, held, already moves its scroller.
  if (event.repeat) return;
  var move = MOVES[event.key], scroller = move.scroller();
  if (scroller) press(event.code, scroller, move.way);
});

// A key let go, even with a modifier pressed meanwhile, stops moving its scroller. So do they all when the window
// loses the keyboard, which then never tells it they are let go: to another window, or to a mockup's frame.
document.addEventListener('keyup', function (event) { held.delete(event.code); });
addEventListener('blur', function () { held.clear(); });
// A field the owner moves into: the keys held go on writing there, and no longer move the page.
document.addEventListener('focusin', function () { held.clear(); });
