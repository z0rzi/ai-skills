// The keys of a pager: j and k scroll the page down and up, h and l scroll sideways, left and right, the box in
// view that scrolls sideways (code, a table, a scatter). A tap glides one step; held down, a key scrolls on at a
// steady speed until it is let go, whatever the keyboard's own repeat, and the page then eases to a stop. g and G
// go to the start and the end of the page, n and N to the next and the previous stop, a heading or the title of a
// section, in one longer glide. Typed in a field, with a modifier key but the Shift of G and N, or while a diagram
// is enlarged over the page, they are not the page's. Keys typed in a mockup stay in its frame, which the page
// never sees.

// A step: a few lines of text, down the page and sideways alike.
var STEP = 60;
// How long a tap lasts at most, in milliseconds: held longer, a key scrolls on past its step.
var TAP = 120;
// How fast a key held down scrolls, in pixels a second.
var SPEED = 1000;
// How quickly a scroller catches up with where it is heading: the time, in milliseconds, it takes to cover
// about two thirds of the way left. A step is covered in about 130 milliseconds.
var CATCH_UP = 30;
// How long a jump to a place on the page lasts, in milliseconds, for its distance in pixels. A longer one lasts
// longer, though not in proportion: about 400 for a window's height, and 900 for ten.
function jumpTime(distance) { return 200 + 8 * Math.sqrt(distance); }
// Two places on the page nearer than this, in pixels, are the same stop: the browser rounds where it scrolls.
var SAME_STOP = 4;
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

function startOfPage() { return 0; }

// How far down the page can be scrolled.
function endOfPage() {
  return document.documentElement.scrollHeight - document.documentElement.clientHeight;
}

// Where n and N stop, down the page: each heading at the top of the window, and each section where its link takes
// the owner, under its stuck heading. A heading and its first section are there at once, as are sections side by
// side. The last ones may be too near the end of the page to get there: they stop at its end. Each stop is a
// function that gives where it is now: a redraw moves it.
function stops() {
  return $$('.heading:has(> h2), section').map(function (part) {
    return function () {
      // Gone with a redraw: the page stays where it is.
      if (!part.isConnected) return scrollY;
      var margin = parseFloat(getComputedStyle(part).scrollMarginTop);
      return Math.min(part.getBoundingClientRect().top + scrollY - margin, endOfPage());
    };
  });
}

// What gives the place each key that jumps takes the page to, from `here`, or undefined when it has nowhere to go.
var JUMPS = {
  g: function () { return startOfPage; },
  G: function () { return endOfPage; },
  n: function (here) { return stops().find(function (stop) { return stop() >= here + SAME_STOP; }); },
  N: function (here) { return stops().findLast(function (stop) { return stop() <= here - SAME_STOP; }); },
};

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
// The jump of the page under way, or null: `place` gives where it takes the page, `lasts` is how long it lasts and
// `gone` how long it has gone on, in milliseconds.
var jumping = null;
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

// Whether a key held down, or a jump, moves `scroller`.
function holding(scroller) {
  return (jumping && scroller === window) || [...held.values()].some(function (key) { return key.scroller === scroller; });
}

// Takes the jump under way `elapsed` milliseconds on, slower and slower: what is left of its way is the square of
// what is left of its time. The way left is measured again at each frame, for the page may change meanwhile.
function jumpOn(elapsed) {
  var timeLeft = jumping.lasts - jumping.gone;
  jumping.gone = Math.min(jumping.gone + elapsed, jumping.lasts);
  var stillLeft = ((jumping.lasts - jumping.gone) / timeLeft) ** 2;
  var lag = ahead.get(window) || 0;
  ahead.set(window, lag + (jumping.place() - scrollY - lag) * (1 - stillLeft));
  if (jumping.gone === jumping.lasts) jumping = null;
}

// At each frame: the keys held past a tap and the jump under way take their scrollers further, then each scroller
// covers part of the way it has left, at least a pixel, so that it moves at every frame until it gets there.
function glide(now) {
  // A frame late after a long wait moves no further than one a tenth of a second after the last.
  var elapsed = lastFrame === null ? 1000 / 60 : Math.min(now - lastFrame, 100);
  lastFrame = now;
  // A diagram enlarged over the page, or a box gone with a redraw, takes the keys held from what they moved. The
  // diagram ends the jump under way too.
  for (var [code, key] of held) {
    if (enlarged || (key.scroller !== window && !key.scroller.isConnected)) held.delete(code);
  }
  for (var key of held.values()) {
    var pushed = Math.min(elapsed, now - key.since - TAP);
    if (pushed > 0) ahead.set(key.scroller, (ahead.get(key.scroller) || 0) + key.way * SPEED * pushed / 1000);
  }
  if (enlarged) jumping = null;
  if (jumping) jumpOn(elapsed);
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
  if (ahead.size || held.size || jumping) requestAnimationFrame(glide);
  else [gliding, lastFrame] = [false, null];
}

function startGliding() {
  if (gliding) return;
  gliding = true;
  requestAnimationFrame(glide);
}

// Has the keys held on `scroller` no longer move it: another one is pressed.
function release(scroller) {
  for (var [code, key] of held) if (key.scroller === scroller) held.delete(code);
}

// Takes `scroller` a step further `way`, and holds it going that way while the key at `code` is down.
function press(code, scroller, way) {
  release(scroller);
  if (scroller === window) jumping = null;
  held.set(code, { scroller: scroller, way: way, since: performance.now() });
  ahead.set(scroller, (ahead.get(scroller) || 0) + way * STEP);
  startGliding();
}

// Takes the page where `to`, one of JUMPS, says from where it is heading.
function jump(to) {
  var destination = jumping ? jumping.place() : scrollY + (ahead.get(window) || 0);
  var place = to(Math.max(0, Math.min(destination, endOfPage())));
  if (!place) return;
  release(window);
  jumping = { place: place, lasts: jumpTime(Math.abs(place() - scrollY)), gone: 0 };
  startGliding();
}

document.addEventListener('keydown', function (event) {
  var jumps = Object.hasOwn(JUMPS, event.key);
  if (!jumps && !Object.hasOwn(MOVES, event.key)) return;
  if (event.ctrlKey || event.altKey || event.metaKey || (event.shiftKey && !'GN'.includes(event.key))) return;
  if (enlarged || event.target.isContentEditable || event.target.closest('input, textarea, select')) return;
  event.preventDefault();
  // The keyboard's own repeat of a key held down: the key, held, already moves its scroller.
  if (event.repeat) return;
  if (jumps) {
    jump(JUMPS[event.key]);
    return;
  }
  var move = MOVES[event.key], scroller = move.scroller();
  if (scroller) press(event.code, scroller, move.way);
});

// A key let go, even with a modifier pressed meanwhile, stops moving its scroller. So do they all when the window
// loses the keyboard, which then never tells it they are let go: to another window, or to a mockup's frame.
document.addEventListener('keyup', function (event) { held.delete(event.code); });
addEventListener('blur', function () { held.clear(); });
// A field the owner moves into: the keys held go on writing there, and no longer move the page.
document.addEventListener('focusin', function () { held.clear(); });
