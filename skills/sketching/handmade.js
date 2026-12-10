// Drawings written by hand in HTML, each in a frame: its styles and scripts reach nothing else.

// How long a script has to fail after the drawing is loaded, in its first frames for example.
var SETTLING_MS = 100;

// The levels of a mockup, over the drawer's own styles. What is decided is as drawn. What is only there to fill
// it is grey, its colours gone, with a dashed outline. What is open is a hole, as in code (page.css), with its ❓
// in front. The outlines are drawn inside, where the frame does not cut them.
var MOCKUP_LEVELS = `
  .filler { outline: 2px dashed var(--muted) !important; outline-offset: -2px !important; filter: grayscale(1) !important;
    background: color-mix(in srgb, var(--muted) 14%, var(--card)) !important; color: var(--muted) !important }
  .open { outline: 1.5px dashed var(--c2) !important; outline-offset: -1.5px !important;
    background: color-mix(in srgb, var(--c2) 15%, transparent) !important; color: var(--fg) !important }
  .open::before { content: "❓"; margin-right: .3em }`;

// What the frame has before the drawing. Without the `base`, a link to `#` would open the whole page in it.
function frameHead() {
  return `<!DOCTYPE html><meta charset="utf-8"><base href="about:srcdoc">
    <style>${$('#base').textContent} html { overflow: hidden } body { display: flow-root; background: none } ${MOCKUP_LEVELS}</style>
    <script>
      addEventListener('error', function (e) {
        frameElement.wrong.push(e.message || 'not loaded: ' + e.target.outerHTML);
      }, true);
      addEventListener('unhandledrejection', function (e) { frameElement.wrong.push(String(e.reason)); });
    <\/script>`;
}

// `checked` of the frame settles once it is on the page, on what is wrong with the drawing.
// Until then it takes as much room as the figure `before`: when the page gets shorter than where the owner
// is scrolled, the browser scrolls them back, and place.js cannot put them back where they were.
function html(text, before) {
  var box = el('div'), frame = el('iframe');
  if (before) box.style.minHeight = before.offsetHeight + 'px';
  frame.wrong = [];
  frame.srcdoc = frameHead() + text.slice(text.indexOf('html') + 'html'.length);
  frame.checked = new Promise(function (resolve) {
    frame.onload = function () {
      var root = frame.contentDocument.documentElement;
      new ResizeObserver(function () { fit(box, frame); }).observe(root);
      setTimeout(function () {
        fit(box, frame);
        box.style.minHeight = '';
        if (!frame.offsetHeight) frame.wrong.push('nothing is drawn');
        if (root.scrollHeight > frame.offsetHeight + 1) frame.wrong.push('it grows with its own height: do without vh');
        resolve(frame.wrong);
      }, SETTLING_MS);
    };
  });
  box.append(frame);
  return showMark(box, readMark(text).mark);
}

// Makes the frame as tall as its drawing, and the drawing smaller when it is too wide.
function fit(box, frame) {
  var root = frame.contentDocument.documentElement, room = box.style.minHeight;
  // What is in a frame is never shorter than the frame: it is measured in one with no height.
  box.style.minHeight = box.offsetHeight + 'px';
  frame.style.height = 0;
  root.style.zoom = 1;
  root.style.zoom = root.clientWidth / root.scrollWidth;
  frame.style.height = root.scrollHeight + 'px';
  box.style.minHeight = room;
  keepPlace();
}
