// The owner's place on the page: it never moves on its own.
//
// At each frame, before the page is painted, what the owner saw at the last one is put back where it was: the
// first part of the page on screen below the last one that changed, or the first on screen if none is below.
// A section redrawn above, even partly on screen, beside another or under a heading on screen, then pushes
// nothing the owner reads. The browser's own way of doing this holds the first part on screen, even when
// it is the one that changed.

// The parts of the page that can be held, and those on screen at the last frame, each with where it was on
// the page and its height. A heading is held by its box, which holds its sections: its title sticks to the top
// of the window, where it does not move as the owner scrolls.
var PARTS = '.story, .heading, section', seen = [];

function onScreen() {
  return $$(PARTS).flatMap(function (part) {
    var box = part.getBoundingClientRect();
    if (box.bottom <= 0 || box.top >= innerHeight) return [];
    return [{ part: part, top: box.top + scrollY, height: box.height }];
  });
}

// Puts what the owner saw back where it was, and keeps where it is now for the next time. A frame that fits
// its drawing calls it too: it does so after the frames' callbacks, and the page would be painted moved once.
function keepPlace() {
  var changed = seen.findLastIndex(function (was) {
    return !was.part.isConnected || was.part.getBoundingClientRect().height !== was.height;
  });
  var held = seen.slice(changed + 1).find(function (was) { return was.part.isConnected; })
    || seen.find(function (was) { return was.part.isConnected; });
  if (held) {
    var moved = held.part.getBoundingClientRect().top + scrollY - held.top;
    if (Math.abs(moved) >= 1) scrollBy({ top: moved, behavior: 'instant' });
  }
  seen = onScreen();
}

function holdPlace() {
  keepPlace();
  requestAnimationFrame(holdPlace);
}

requestAnimationFrame(holdPlace);
