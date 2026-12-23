---
name: cleanup
description: End-of-feature cleanup — remove a merged feature's worktree, branch, backups and leftover AFK-REPORT.md. Refuses while its Work folder is open or anything would be lost. Optional branch and `abandon "<reason>"` arguments.
argument-hint: '[branch] [abandon "<reason>"]'
---

# Cleanup — remove what a finished feature left behind

Run once the feature is integrated into the base branch, or to abandon it. Deletes **local**
artefacts only: the feature's worktree, its branch, its backup branches/tags and a leftover
`AFK-REPORT.md`. Never touches the remote.

Arguments: `$ARGUMENTS`. First the feature branch, optional: default, the branch checked out
in the current worktree. Then, optional, `abandon "<reason>"`: the work is dropped unmerged
([step 3](#3-abandon)).

Base branch: the default branch, as `tickets table` reads it
(`~/.claude/skills/setup-ticket-tracker/tickets table --help`, Unfinished work).

**Tracker**: the project has one when `docs/agents/ticket-tracker.md` exists. Then read
`~/.claude/skills/setup-ticket-tracker/STANDARD.md` for its layout, the commit rule and the
Close-out; the script is `~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets`
below. The feature's **Work folder** is `docs/work/<b>/`, a slug being its branch's name, as
the main repo sees it: `tickets table` run there lists it under Work folders.

## 1. Inventory

Run from the **main repo** (`git rev-parse --git-common-dir` → its parent), never from inside
the worktree being removed.

- **Feature branch** `<b>`. Refuse if it's the base branch or doesn't exist locally.
- **Worktree**: the `worktree.sh` listing entry whose branch is `<b>`, if any. When that
  entry is the main repo itself, there is no worktree to remove: the main repo is switched to
  the base branch in step 5.
- **Backups**: local branches and tags (other than `<b>`) whose name contains `<b>` (or its
  last path segment, e.g. `x` for `feat/x`) **and** one of `backup|bak|pre-squash|save`, e.g.
  `feat/x-backup`, `backup/feat/x`, `pre-squash/x`. For each, note whether it holds commits
  reachable from no other ref than itself (`git log <ref> --not --exclude=<ref> --all`, with
  the backup refs excluded) — flag them as **orphan commits**, they don't block.
- **AFK report**: an `AFK-REPORT.md` at the root of `<b>`'s worktree, or at the main repo's
  root when its first line names `<b>`. `/afk` writes it there and never commits it.
- **Work folder**: whether `docs/work/<b>/` exists, with a Tracker.
- **Built Ticket**: whether a built Ticket's build is on `<b>`, with a Tracker
  ([blocker 3](#2-blockers--refuse-if-any-holds)).
- **Remote**: whether `origin/<b>` exists (reported only).

## 2. Blockers — refuse if any holds

Report every failing check with the evidence, then stop. Never force, stash or discard to get
past one.

1. **Not completed** (not checked with `abandon`): `<b>` brings something the base branch
   doesn't have. Merged if either:
   - `git cherry <base> <b>` prints no `+` line (merged, rebased or cherry-picked), or
   - merging it would change nothing (squash-merged):
     `git merge-tree --write-tree <base> <b>` succeeds and prints the tree of
     `git rev-parse <base>^{tree}`.

   Otherwise it's a blocker. Show the offending commits (`git cherry -v <base> <b>`).
2. **Work folder still open** (not checked with `abandon`): `docs/work/<b>/` exists. The work
   was merged but never closed out. Name the two ways out: `/implement-spec <b>`, which takes
   the user's approval and runs the Close-out, or `/cleanup <b> abandon "<reason>"` to drop
   the work.
3. **A build awaiting approval**, with a Tracker: a built Ticket (`STANDARD.md`, "Label")
   whose build is on `<b>`. Run `tickets guard T-<id>` for each row of `tickets table` whose
   Next is `/implement T-<id>`. Two answers block:
   - a line `built, awaits your approval: ...` ending `on <b>`: deleting `<b>` would leave
     its build nowhere to report on. Name `/implement T-<id>`, which takes the user's
     approval or rejection of the build.
   - exit 2, as for an ID two Tickets share: the guard cannot say whether a build is on `<b>`.
     Pass its message on: the cleanup can run again once what it asks for is done.
4. **Uncommitted work in the worktree** (the main repo's, when it has `<b>` checked out):
   `git -C <wt> status --porcelain` non-empty, ignoring the symlinks listed in `LINK_NAMES` at
   the top of `~/.claude/skills/worktree/worktree.sh` and the AFK report. Untracked files count.
5. **Stashes on the branch**: any `git stash list` entry made on `<b>` (`WIP on <b>:` /
   `On <b>:`).
6. **Something else lost**: anything else you notice that deletion would destroy and that
   exists nowhere else (say what it is).

## 3. Abandon

Only with `abandon "<reason>"`, once no blocker holds. Everything here runs from the main repo
on the base branch (when it has `<b>` checked out, `git switch <base>` first), so the archive
outlives the branch.

1. **Work folder on `<b>` alone**: the Worklist repo is the project's repo, and
   `docs/work/<b>/` is missing from the main repo but in `<b>`'s tree
   (`git ls-tree -d <b> -- docs/work/<b>` prints it). Bring it over:
   `git checkout <b> -- docs/work/<b>`, then commit it by the commit rule, its subject saying
   it is brought over to be abandoned.
2. With a Tracker and `docs/work/<b>/`: run `tickets close <b> --abandon "<reason>"`. It
   archives the spec as abandoned, deletes the Tasks and the plan, and keeps the Tickets open.
   A refusal is reported as printed, and the cleanup stops there.
3. Commit what it changed, and only that, by the commit rule: one commit, whose subject names
   the Work folder as abandoned.

With no Work folder anywhere, say so: the abandon only deletes the branch.

## 4. Dry-run, then one confirmation

Show the full list: worktree path, branch, each backup (with its **orphan commits** flag), the
AFK report with its content in full, and the remote branch if present (kept). With `abandon`,
the commits that exist only on `<b>` (`git log --oneline <base>..<b>`): they are lost with it.
Ask for one confirmation. No worktree, branch, backup or report is deleted before it.

## 5. Delete

In this order, from the main repo:

1. The AFK report: `rm` it.
2. `worktree.sh rm <b> -k` (keeps the branch: its `-d` uses `git branch -d`, which rejects
   squash-merged branches). When the main repo has `<b>` checked out instead:
   `git switch <base>` there.
3. `git branch -D <b>` — safe, completion was checked in step 2, or the abandon confirmed.
4. Each backup: `git branch -D <ref>` / `git tag -d <ref>`.

Stop at the first failure and report it.

## 6. Report

One line per deleted item, and the abandon's commit with its subject. If `origin/<b>` exists,
tell the user and give the command (`git push origin --delete <b>`) — don't run it.

End on this line, as it is:

```
Next: /retro (optional)
```
