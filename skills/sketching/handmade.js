// Drawings written by hand in HTML, each in a frame: its styles and scripts reach nothing else.

// How long a script has to fail after the drawing is loaded, in its first frames for example.
var SETTLING_MS = 100;

// What the frame has before the drawing. Without the `base`, a link to `#` would open the whole page in it.
function frameHead() {
  return `<!DOCTYPE html><meta charset="utf-8"><base href="about:srcdoc">
    <style>${$('#base').textContent} html { overflow: hidden } body { display: flow-root; background: none }</style>
    <script>
      addEventListener('error', function (e) {
        frameElement.wrong.push(e.message || 'not loaded: ' + e.target.outerHTML);
      }, true);
      addEventListener('unhandledrejection', function (e) { frameElement.wrong.push(String(e.reason)); });
    <\/script>`;
}

// `checked` of the frame settles once it is on the page, on what is wrong with the drawing.
// Until then it takes as much room as the figure `before`: a page that gets shorter loses the owner's place.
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
