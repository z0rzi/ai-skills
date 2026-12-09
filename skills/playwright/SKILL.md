---
name: playwright
description: Check in a real browser, through the Playwright MCP, that a website renders and logs no console errors, after a front-end change or when asked whether the UI looks right.
---

Verify a real render in the browser — don't claim a visual change works without seeing it.

## Prerequisites (one-time setup)

- **A Chromium-based browser must be running** (Chrome, Chromium, Brave, Edge...), with the
  **Playwright Extension** installed (`mmlmfjhmonkocbjadbfplnigmagldckm`, from the Chrome Web Store).
- **`$BROWSER`** holds that browser's executable, a single one: an absolute path, or a command
  on `PATH`. The config takes its absolute path, which `command -v "$BROWSER"` prints.
- **The user data dir** holds the browser's profiles. Open `chrome://version` in the browser:
  *Profile Path* is the profile (e.g. `.../Default`), and its parent is the user data dir.
- The `playwright` MCP server in `~/.claude.json`:
  ```
  args: ["-y", "@playwright/mcp@latest", "--extension",
         "--executable-path", "<absolute path of $BROWSER>"]
  env:  PLAYWRIGHT_MCP_EXTENSION_TOKEN   = <token from the extension>
        PWTEST_EXTENSION_USER_DATA_DIR   = <user data dir>
  ```
- **Why these two extras** (default extension mode assumes Chrome at its usual place): the relay
  *spawns a browser* to open the extension's `connect.html`. `--executable-path` makes it launch
  `$BROWSER` instead of looking for `chrome`; `PWTEST_EXTENSION_USER_DATA_DIR` points it at the
  browser's real logged-in profile. The token in the URL auto-approves the connection (no prompt).
- On the first browser call a `connect.html` tab briefly opens in the browser as the extension
  links to the relay; it then drives your live tab (so behind-login pages are already authenticated).
- Changing any of this requires **restarting Claude Code** — the server reads env/args at spawn.

## The render-check loop

1. **Make sure the dev server is up.** `curl -so /dev/null -w '%{http_code}' <url>` before the first
   browser call, and before dispatching a subagent to drive the browser. Down → ask the user to start it.
2. **Navigate** — `browser_navigate` to the URL. In extension mode this uses the real browser tab,
   so anything behind login is already authenticated — no re-login.
3. **Read structure cheaply first** — `browser_snapshot` returns the accessibility tree (token-cheap).
   Check the expected elements/text/roles are present before spending image tokens.
4. **Check for errors** — `browser_console_messages` (JS errors, warnings) and, when a resource
   might be failing, `browser_network_requests` (404s / failed calls).
5. **See the pixels only when needed** — `browser_take_screenshot`, then Read the PNG and judge the
   actual render (layout, overflow, colors, spacing). Prefer step 3 when structure is enough;
   screenshot when the change is visual. The MCP only writes inside the repo: save under
   `.playwright-mcp/` (git-ignored), never the scratchpad.
6. **Exercise interaction if the change involves it** — `browser_click` / `browser_type` /
   `browser_press_key`, then re-snapshot. Use `browser_evaluate` to run arbitrary JS in the page
   (read computed styles, trigger state, assert values).
7. **Resize to test responsive** — `browser_resize` (or restart the server with `--device`/`--mobile`).

## Token discipline

Accessibility snapshot ≫ screenshot for "is it there / is it correct". A screenshot is ~1–1.5k
image tokens and a big snapshot can be large too — take the smallest artifact that answers the
question. Don't screenshot every step; screenshot the moment you need to judge appearance.

## Breakage: "Invalid token provided." in the connect.html tab

Symptom: the first `browser_*` call hangs (~120 s timeout) and the browser opens a `connect.html` tab
reading **Invalid token provided.** Yet `claude mcp list` reports *Connected* — the MCP server is
up; it's the *relay to the extension* that never gets established.

Cause: the token in `~/.claude.json` no longer matches the one the extension keeps in its
`localStorage`. The extension regenerates it via the ↻ button in its popup, or gets a fresh one
if the profile's site data is cleared. The server puts `?token=…` in the connect URL,
`connect.html` compares it against its local token and refuses when they differ.

Recover the extension's real token without going through the UI:

```
cd "<Profile Path from chrome://version>/Local Storage/leveldb"
strings -a *.ldb *.log | grep -A1 '^auth-token$'      # next line = the token
```

(sanity-check that it sits next to `mmlmfjhmonkocbjadbfplnigmagldckm`; if there are several hits,
the most recent one — in the `.log` — wins over the `.ldb` files)

Put that value in `mcpServers.playwright.env.PLAYWRIGHT_MCP_EXTENSION_TOKEN` in `~/.claude.json`,
then **restart Claude Code** — env is read when the server is spawned. Each open Claude session
spawns its own server, so every session needs the restart.

Related variant: `The client uses an unsupported protocol version.` — that one is a version skew,
update the extension (Chrome Web Store) and/or `@playwright/mcp`.

## Fallback: isolated / headless mode (no browser open, or reproducible CI-style checks)

Extension mode needs the browser open and reuses your live session. When you instead want a
clean, reproducible, headless run, swap the server invocation to a launch mode. Where Playwright
can't run a browser it downloads itself (NixOS, for one), point it at a Chromium-based browser
installed on the system, `$BROWSER` or `chromium`, by its absolute path:

```
npx -y @playwright/mcp@latest --browser chromium \
  --executable-path <absolute path of the browser> --headless --isolated
```

Seed auth for behind-login pages with `--storage-state ./auth.json` (a saved cookies/localStorage
snapshot), or drop `--isolated` to keep a persistent profile that stays logged in across runs.
