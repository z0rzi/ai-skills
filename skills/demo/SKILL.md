---
name: demo
description: Guided browser demo of a branch's changes. The agent drives the app through Playwright, comments each step in an on-page overlay, and waits for the user's "Continuer" click before each next step.
argument-hint: '[branch | commit range | what to show]'
disable-model-invocation: true
---

# Demo: walk the user through a change, in their browser

You drive the app; the user watches their own browser and sets the pace with the overlay's **Continuer ▶** button. Every
**beat** runs the same way: announce, wait, act, prove, wait.

Browser setup, Brave extension mode and token discipline: the `playwright` skill. Its prerequisites apply here.

## 1. Script the chapters

Scope: the argument, else the current branch since its merge-base with the main branch. Read the diff and cut it into
**chapters**:

- one chapter per user-visible change, ordered along the path a user takes through the app;
- a closing chapter for what the screen cannot show (server rules, error paths, tooling), each item with why it is not
  shown.

Done when every changed behaviour in the diff sits in exactly one chapter.

For each chapter, write its **script**: the page, the actions, the before/after claim, and the **observable** that
proves the after (a rendered element, a request payload, a database row).

## 2. Set the stage

- App URL from the project's instructions; confirm the server serves this checkout (source paths in the console log,
  process cwd).
- Every chapter's data exists: query the database or API, pick concrete records, name them in the panels.
- Log in the way the project's instructions say.

Stack down or data missing: tell the user and stop there.

## 3. Install the overlay

Copy [`overlay.js`](overlay.js) to `<project root>/.playwright-mcp/demo-overlay.js` (the Playwright MCP reads files only
under the project root), then call `browser_run_code_unsafe({ filename: '.playwright-mcp/demo-overlay.js' })`. It
installs `window.__demo` and reinstalls it on every page load. When the MCP refuses the file, pass the inner `install`
function to `browser_evaluate` instead, and repeat after each full reload.

The API, called through `browser_evaluate`:

- `__demo.show({ step, title, html, hl })`: one panel.
  - `step`: the chip, e.g. `Chapitre 2/4 · Filtre des commandes`.
  - `html`: `<p>`, `<div class="av">` before (red), `<div class="ap">` after (green), `<div class="warn">` finding
    (amber), `<code>`.
  - `hl`: `[{ sel, label?, kind?, below? }]`. `sel` is a CSS selector or `text:<visible text>`. `kind: 'focus'` (default)
    frames the element in orange; `kind: 'gone'` draws a hatched red box marking something removed, over the element or
    `below` px under it.
- `__demo.wait()`: resolves `'continue'`, `'stop'`, or `'timeout'` after 100 s. Return it from the evaluate:
  `() => { __demo.show({ ... }); return __demo.wait(); }`.
- `__demo.focus(sel)`: scrolls the element to the centre, whichever container scrolls (apps often scroll an inner
  container, where `window.scrollBy` moves nothing).
- `__demo.hide()`, `__demo.remove()`.

## 4. Play the beats

Open with an intro panel listing the chapters; wait. Then, for each chapter:

1. **Announce**: focus the area, show the before/after claim and the action you are about to take, frame its targets;
   wait.
2. **Act**: Playwright clicks and types. The panel lets clicks through; only its buttons catch the mouse.
3. **Prove**: read the script's observable (snapshot, network request, database row), beyond the pixels.
4. **Show**: the result and where you read the proof; wait.

`timeout`: call `__demo.wait()` again on the same panel, as many times as it takes. `stop`: go to step 5.

A **finding** is anything that contradicts a chapter's claim, or a bug met on the way: show it in a `warn` panel with
its evidence, then wait. Check the main branch before calling it a regression; say "préexistant" when it predates the
change.

Draw everything through the overlay layer and leave the app's DOM as the app built it: nodes inserted into an app's
components break their rendering (charts threw errors the first time).

Panels speak the user's language, ~80 words at most, naming the file or function when it explains the change.
Screenshot only to check that the overlay lands where intended (the first panel, a `gone` box): the user already sees
the real browser.

The demo acts on the dev stack only. When showing something would destroy state (deleting an image, data, a user), list
it in the closing chapter instead.

## 5. Close

Final panel: what the screen could not show, the findings, what is left to do; wait. Then report in chat: chapters
played, findings with their evidence, and the state the demo left behind (runs, records, files created) so the user
can clean it up.
