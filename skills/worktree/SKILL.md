---
name: worktree
description: >
  Create, list or remove git worktrees with the user's `worktree.sh` script. Use when the user
  asks for a worktree, wants to work on a branch in a separate checkout or in parallel, or wants
  a worktree cleaned up.
---

`worktree.sh` (in this skill's folder, and on the user's PATH through a link) wraps `git worktree`
and adds symlinks and safety checks. Run every worktree operation through it, in place of raw
`git worktree add/remove`. The user's fish commands `worktree` / `wt` are the same script plus an
automatic `cd`; the Bash tool runs bash, so call `worktree.sh`.

## Commands

- `worktree.sh`: lists worktrees as `branch  path`.
- `worktree.sh add <branch> [path]`: a missing branch is created from `master`, or `main` if there
  is no `master`. Default path: next to the main repo, named `<repo>-<branch>` with every
  character outside `[A-Za-z0-9._-]` turned into `-` (`~/code/app` + `feat/perf` ->
  `~/code/app-feat-perf`). Pass a path only when the user gives one.
- `worktree.sh rm <branch|path> -k|-d|-D`: removes the worktree, then keeps the branch (`-k`),
  deletes it if merged (`-d`), or deletes it even if unmerged (`-D`). Always pass one of the
  three; without one the script asks on the terminal.

## Working in a new worktree

- The worktree sits outside the session's working directory, so a bare `cd` won't carry over
  between Bash calls: use absolute paths, `git -C <path>`, or `cd <path> && ...` in each command.
- Untracked files like `node_modules` and `.env` are symlinks into the main checkout. The list is
  `LINK_NAMES` at the top of the script (`node_modules`, `.env`), unless the repo root has
  a `.worktree-config` whose `[link]` section replaces it; that file's `[run]` commands run in the
  new worktree right after `add` (format: `worktree.sh help`). If a `[run]` command fails, `add`
  exits non-zero but the worktree stays: report the failing command to the user. Treat them as
  shared: a write there lands in the main repo too, so check with the user before anything that
  rewrites them (dependency installs that change `node_modules`, edits to `.env`).

## Removing

- Pass `-k` unless the user asked for the branch to go, then `-d`. If `-d` fails with "not fully
  merged" (the worktree is already removed at that point), report it and wait for the user's ok
  before `git branch -D <branch>`.
- "has uncommitted changes": show the user the listed files and let them choose (commit, stash,
  discard). The script never forces.
- "refusing to remove the current worktree": run it from the main repo,
  `cd <main repo> && worktree.sh rm <branch> -k`.
