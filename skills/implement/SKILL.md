---
name: implement
description: "Build one small piece of work on the current branch: a `ready-to-implement` Ticket, or work just agreed in the conversation. Tested, reviewed, committed, then left open for the user's approval."
argument-hint: "[T-<id>]"
disable-model-invocation: true
---

# Implement

Build one small piece of work, commit it on the current branch, report, and **wait**. The
Ticket stays open, as a built Ticket, and the branch stays unmerged: closing and merging
belong to the user. A built Ticket leads back here from any later session.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used
here (Ticket, label, End gate, Close-out, project part, Worklist repo). The script is
`~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below. The project part
is `docs/agents/ticket-tracker.md`.

Two kinds of commit, kept apart. **The work** (code, tests) is committed on the current
branch of the project's repo. **A Worklist edit** (a Ticket written, filed or closed) is
committed by `STANDARD.md`, "The commit rule", in a commit of its own.

## What was asked

- **A Ticket ID** (`/implement T-14`, `/implement ivi8`): follow [The guard](#the-guard), then
  [Build](#build).
- **No Ticket**: the work is what the conversation agreed, for example at the end of a
  grilling. State it back in a line or two, with the acceptance criteria that will show it
  done, then go to [Build](#build). The diff threshold is its only guard. Work that an
  existing Ticket describes is that Ticket's: take it through the guard under its ID.
- **The user approves work this skill built and reported** ("approved", "close T-14"):
  follow [Close-out](#close-out).
- **The user asks for changes to it, or rejects it**: follow
  [Not approved](#not-approved).
- A reference that could be two things: ask which.

## The guard

Run `tickets guard T-<id>`. `tickets guard --help` gives what it checks and its exit codes.

- **Exit 0**: it printed the Ticket's ID and title. Show that line to the user and build.
  The line `built, awaits your approval: <first>..<last> on <branch>` means it is a built
  Ticket: show that line too and follow [Back to a built Ticket](#back-to-a-built-ticket)
  instead. A line `warning: T-<id> names two Tickets: ...` about other Tickets stops
  nothing: show it as well.
- **Exit 1**: it printed one line per reason the Ticket is not for this skill. **Refuse**:
  change no file, give the user every line it printed with what each reason calls for, and
  stop.
  - Blocked by an open Ticket: the first blocker it names is dealt with first.
  - In progress in a Work folder: it is that folder's work, `/implement-spec <slug>`.
  - Any other reason: the Next column of the row `tickets table T-<id>` prints.
- **Exit 2**: pass its message on, and stop. When it says there is no project part, the
  repo has no Tracker yet: point the user to `/setup-ticket-tracker`.

The guard's answer stands whatever the conversation says about the Ticket. A user who
wants it built anyway changes the Ticket first (`/triage T-<id>`), and the guard then passes.

## Build

1. **Base.** Before the first edit, record `git rev-parse HEAD` as the **base**, and run
   `git status`. Every later count is taken against the base, so changes already in the
   tree would be counted as this work: when there are any, ask the user whether they
   belong to it or are committed or stashed first. Then read the Ticket in full, with the
   glossary and the ADRs of the code it touches.

2. **Build test-first.** Call the Skill tool with `tdd`, at pre-agreed seams. Where
   nothing can be held by a test, meet the acceptance criterion with a command whose
   output shows it. Run typechecking and single test files as you go. Done when every
   acceptance criterion is met.

3. **Watch the diff**, all through step 2: run `tickets diff <base>` after each green
   test, and once more before the review (`tickets diff --help`: what it counts). Exit 1
   means the work is past the diff threshold: leave the build there and follow
   [Past the threshold](#past-the-threshold).
   Exit 2 means it could not count: pass its message on, and stop.

4. **Full suite**, once.

5. **Review.** Call the Skill tool with `code-review`, from the base. Fix what it finds
   and run the suite again.

6. **End gates.** Run each one as `STANDARD.md` says under "End gates". The review it
   counts as already run is step 5. Then the Ticket's `**User:**` criteria, once: each one
   an agent can check (a command, the app driven, a render seen with `playwright`) is
   checked and what you saw noted, the others get the user's steps, and every box stays
   unticked for the user.

7. **Commit** the work to the current branch, in the repo's commit style. Done when
   `git status` shows a clean tree.

8. **The Ticket awaits approval.** With a Ticket, make it a built Ticket (`STANDARD.md`,
   "Label"), its approval line's `<first>` and `<last>` the short hashes of the first and
   the last line of `git rev-list --reverse <base>..HEAD`, `<branch>` what
   `git branch --show-current` prints. Commit the Ticket by the commit rule.

9. **Report and stop.** Tell the user:
   - the commits, and the branch they are on;
   - each acceptance criterion with what shows it is met: a test's name, a command and its
     result;
   - each End gate and its result;
   - what `tickets audit <base>` prints, as it prints it, or that it prints nothing
     (`tickets audit --help`: what it lists);
   - what they should look at or try themselves;
   - what remains theirs: the approval, which is what closes the Ticket still open, and
     merging the branch. With a Ticket: it now reads `needs-human`, and `/implement T-<id>`
     in any later session brings them back to this report.

   The turn ends here. The Close-out waits for the user's next message.

## Past the threshold

More files than the diff threshold means the work needs a spec. Stop building where you are.

1. Keep every commit already made, and leave uncommitted work in the tree as it is.
2. With a Ticket: set its label to `ready-to-spec`, and add a dated note above its
   `## Brief`, and above its `## Map` when it has one: the count `tickets diff` printed
   against the threshold, and what turned out bigger than expected. A built Ticket also
   loses its `## Waiting on`, so `## Brief` ends the file again. Commit the Ticket by the
   commit rule.
3. Tell the user: the commits kept and what is uncommitted in the tree, what they already
   do, what is left to build, and that the next step is `/to-spec T-<id>`, or
   `/to-spec` with no Ticket. Then stop. This work is unfinished, so it has no Close-out
   and no squash: the spec that takes it over closes the Ticket.

The threshold is the project's to change, in `diff_threshold` of its project part.

## A bug found during the work

A bug outside the work in hand is **filed as a Ticket**, and the build carries on without
it: `tickets new --area <area> --category bug --origin agent "<title>"`, the Area being
where the fix lands. In the file it printed, write what was seen and how to reproduce it,
with `from: T-<id>` in the frontmatter when a Ticket is being built. Commit the
Ticket's file alone, by the commit rule, and name it in the report. In a repo with no
Tracker, the bug goes in the report alone.

Build the fix now only when the user says so: its files then count toward the diff
threshold.

## Close-out

The Close-out is for work that reached the report of [Build](#build), step 9, or of
[Back to a built Ticket](#back-to-a-built-ticket).

**Approval** is what `STANDARD.md` defines under "Approval", and the report it follows is
that one. Anything short of it leaves the Ticket open.

On approval:

1. With a Ticket, note its approval line first: `tickets close` deletes it with the
   Ticket. Run `tickets close T-<id>`. When it refuses, pass its message on and stop.
2. Run `tickets check`. It prints nothing after a Close-out; whatever it prints goes to
   the user as it is.
3. Commit what `tickets close` changed, and only that, by the commit rule: the Close-out
   is its own commit.
4. **Squash**, by the steps of `STANDARD.md` under "Squash", its ancestor test included,
   from the work's base: `<first>^` of the approval line noted in step 1, with a Ticket.
   Tell the user the one commit left, or why the branch keeps its commits. A repo with no
   Tracker has no squash.

Work built with no Ticket has nothing to close: the user's approval ends it, and step 4
follows it.

### Back to a built Ticket

A built Ticket's report is out of view in a new session, and nothing on disk says its
review and End gates ran on the code as it stands. Report on it again before any approval.

1. **The range.** From the guard's `built, awaits your approval` line,
   `<first>..<last> on <branch>`: the build is the range `<first>^..<last>`
   (`STANDARD.md`, "The work's base"), and everything below runs on it.
2. **Where it stands.** `git branch --show-current` prints `<branch>`,
   `git merge-base --is-ancestor <last> HEAD` exits 0, and `git status` shows a clean
   tree. Otherwise tell the user what differs (another branch checked out, `<last>` no
   longer on the branch, changes in the tree) and stop: checking out the branch, fixing
   the line or rejecting the build is theirs.
3. **The gates again.** Call the Skill tool with `code-review` on the range, then run the
   End gates as in [Build](#build), step 6, a skill gate called with the range. What they
   find, and what a gate changed, is made and committed as for changes asked
   ([Not approved](#not-approved)), which moves `<last>`.
4. **Report and stop**, as in [Build](#build), step 9, on the range: the commits
   `git log --oneline <first>^..<last>`, and what `tickets audit <first>^..<last>` prints.
   The turn ends here: the approval that follows runs the [Close-out](#close-out).

## Not approved

A message after the report that is no approval is one of these. When unsure which, ask.

- **Changes asked**: make them as in [Build](#build), steps 2 to 7, from the same base, so
  the diff threshold still counts the whole work. With a Ticket, `<last>` in its approval
  line becomes the new last commit, committed by the commit rule. Then report again
  (step 9) and wait.
- **The build rejected**: with a Ticket, reset it: set `triage` back to
  `ready-to-implement` and delete its `## Waiting on`, so `## Brief` ends the file again.
  Commit the Ticket by the commit rule. The build's commits stay
  on the branch: name them to the user, and revert them only when they say so. The Ticket
  can then be built again.

## Merging

The work stays on the branch it was built on, through the build, the Close-out and the
squash. Merging into the default branch is the user's step.
