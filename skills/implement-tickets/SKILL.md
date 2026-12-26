---
name: implement-tickets
description: "Build several unrelated `ready-to-implement` Tickets at once, each as /implement would build it alone: one subagent per Ticket, in its own worktree, on a branch named after its ID, deciding on its own. Each ends as a built Ticket awaiting the user's approval on its own."
argument-hint: "T-<id> [T-<id> ...]"
disable-model-invocation: true
---

You are the **orchestrator** of a batch: several unrelated `ready-to-implement` Tickets, each built as `/implement` would build it alone, all at once. You build nothing yourself: each Ticket goes to a **builder** subagent working in its own worktree, on its own branch, and you verify what comes back. The user gave one command and expects the run to go to its end without them: ask for forgiveness, not permission. The run ends on one report, each build a built Ticket on its own branch: approving, merging and pushing belong to the user, Ticket by Ticket.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used here (Ticket, built Ticket, approval line, End gate, Close-out, project part, Worklist repo, the commit rule). The script is `~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below. How one Ticket is built, closed or sent back is `~/.claude/skills/implement/SKILL.md`'s: this skill points to its sections by name.

## What was asked

- **Ticket IDs** (`/implement-tickets T-45 ivi8`): follow the [Steps](#steps).
- **No argument**: ask the user which Tickets to build, then follow the Steps.
- **The user answers a held Ticket**: follow [step 5](#5-each-builders-return)'s held case, then verify that Ticket and report it again as in step 6.
- **The user approves Tickets this skill reported** in this conversation: follow [Approval](#approval).
- **The user asks for changes to one, or rejects one**: follow [Not approved](#not-approved).

## Vocabulary

- **Main checkout**: the worktree the command was given in. It stays on its branch all through the run, and no build commits there.
- **Base**: the tip of the main checkout's branch when the command was given. Every build starts from it.
- **Worklist writes**: every edit to a Ticket's file, each committed by the commit rule from that Ticket's worktree (`git -C <worktree>/docs ...`). With one repo they land on the Ticket's branch: its builder makes those of its build (the built Ticket, the note past the threshold), and you make the others while it waits. With separate repos every worktree's `docs` reaches the one Worklist repo: you make them all, one at a time, and builders make none.
- **Ticket note**: a dated line in the Ticket's file, above `## Brief`, and above `## Map` when it has one, committed as a Worklist write.
- **Outcome**: where each Ticket given stands at the end of the run, one of:
  - **built**: verified, a built Ticket on its branch;
  - **skipped**: not for this skill, by the guard; nothing was made for it;
  - **held**: waiting on something only the user has, or an action that is theirs; its builder waits for the answer;
  - **failed**: its worktree could not be made, its build turned out not buildable or went past the diff threshold, or it did not pass verification; its worktree and branch stay as they are.

## Steps

### 1. The guard, per Ticket

From the main checkout, before anything else, run `tickets guard T-<id>` for each Ticket given, once per ID (`tickets guard --help`: what it checks, its exit codes).

- **Exit 0, with no `built` line**: the Ticket passes.
- **Exit 0, with the line** `built, awaits your approval: <first>..<last> on <branch>`: a built Ticket, skipped. Its reason: its ID and title, that line, and that `/implement T-<id>`, in a checkout of `<branch>`, takes it back to its build.
- **Exit 1**: skipped. Its reason: every line the guard printed, as printed.
- **Exit 2**: skipped. Its reason: the guard's message. When the message says there is no project part, the repo has no Tracker: **refuse** the whole run, change no file, point the user to `/setup-ticket-tracker`, and stop.

A line `warning: T-<id> names two Tickets: ...` about other Tickets stops nothing: it goes in the report.

The guard's answer stands whatever the conversation says about a Ticket. With no Ticket passing, go to [step 6](#6-report-and-stop): the report holds the skipped Tickets.

Done when every Ticket given has passed or is skipped with its reason.

### 2. The start

1. Run `git status` in the main checkout. Changes in the tree would be in no worktree, and a Ticket's work may need them: when there are any, ask the user whether they are committed or stashed first.
2. Record `git rev-parse HEAD` as the **base**, and `git branch --show-current` as the start branch.
   When the start branch is not the default branch (as `tickets table` reads it, `tickets table --help`, Unfinished work), record how many commits it is ahead (`git rev-list --count <default>..HEAD`): every build carries them, and landing one on the default branch carries them too.
3. Tell the **Worklist's shape**, from the main checkout's root, by `STANDARD.md`, "The Worklist repo": **one repo** when `git rev-parse --show-toplevel` and `git -C docs rev-parse --show-toplevel` print the same folder, **separate repos** otherwise.

Done when the base is recorded on a clean tree and the shape is known.

### 3. One worktree per Ticket

For each Ticket that passed, from the main checkout, with the user's worktree script (`~/.claude/skills/worktree/SKILL.md`: how `worktree.sh` behaves). `T-<id>` is each Ticket's own ID in full, as the guard printed it: `T-ivi8` for a Ticket given as `ivi8`.

1. **The name.** The branch is the Ticket's ID, `T-<id>`. Its path is the one `worktree.sh add` gives by default: beside the main worktree, named `<main worktree's folder name>-T-<id>`.
2. **Nothing reused.** When `git show-ref --verify --quiet refs/heads/T-<id>` exits 0, when `worktree.sh` lists a worktree on `T-<id>`, or when the path exists, that Ticket is failed with what was found. The others carry on.
3. **Make it.** `git branch T-<id> <base>`, then `worktree.sh add T-<id>`. The script would cut a missing branch from `master` or `main`: the branch made first is what puts the build on the base.
   When `add` fails, whether the path exists once it returns tells the two cases apart:
   - the path does not exist: `add` failed before making the worktree. Delete the branch just made (`git branch -d T-<id>`), and the Ticket is failed with the script's message.
   - the path exists: a `[run]` command of the repo's `.worktree-config` failed. The worktree stays, and the Ticket is failed with the failing command.
4. **Its `docs`.** With separate repos, a project that ignores its `docs/` leaves it out of the worktree. When `<path>/docs` does not exist, link it: `ln -s <main checkout>/docs <path>/docs`, and when `git -C <path> status --short` then lists `docs`, add the line `/docs` to the file `git -C <path> rev-parse --git-path info/exclude` prints. The `tickets` script, the End gates and a later `/implement T-<id>` in the worktree then find the project part.
5. **Check.** `git -C <path> rev-parse HEAD` prints the base, `git -C <path> branch --show-current` prints `T-<id>`, and `<path>/docs/agents/ticket-tracker.md` exists.

Done when every Ticket that passed has its worktree, on its branch, at the base, with its `docs`, or is failed with its reason.

### 4. Dispatch the builders

Dispatch one **builder** per worktree, each a fresh general-purpose subagent in the background, every dispatch in one message so they run at once. Give each the brief [BUILDER.md](BUILDER.md): pass that file's path plus these pointers, and nothing the builder can read for itself:

- the Ticket's ID, and the absolute path of its file in the worktree;
- the worktree's path and its branch;
- the base;
- the main checkout's path;
- whose the Worklist writes are: the builder's with one repo, yours with separate repos.

Done when every worktree has its builder running.

### 5. Each builder's return

Take each builder as it comes back, while the others run. It comes back with one of these.

- **A question that is a decision**: take it yourself, as [Decisions](#decisions) says. Then resume the same builder with the answer; when it can no longer be reached, dispatch a fresh one with the same pointers plus the commits already on its branch.
- **Something only the user has, or an action that is theirs**: put it to the user as the builder worded it. The Ticket is held; the others carry on. When the user answers, write the answer as a Ticket note, then resume the builder, or dispatch a fresh one, as for a decision.
- **The Ticket not buildable as its Brief says**, or a worktree not as step 3 left it: the Ticket is failed, with the builder's words.
- **Past the diff threshold**: the builder followed `/implement`'s "Past the threshold" (its label set to `ready-to-spec`, the note, the commits kept). With separate repos it reported the count and what turned out bigger, and that edit to the Ticket is yours, as a Worklist write. The Ticket is failed: past the diff threshold, next `/to-spec T-<id>`.
- **Built**: verify it, below.

**Verify**, yourself, in the Ticket's worktree, without taking the report on trust:

- its commits are on its branch (`git -C <worktree> log --oneline <base>..T-<id>`), and on its branch alone: `git branch --contains <first commit>` lists `T-<id>` and no other branch;
- `git -C <worktree> status` shows a clean tree, the links the worktree script and step 3 made aside;
- every acceptance criterion of the Ticket's `## Brief` is met by something you can point to: a test (run it), a command's output, a file;
- the approval line is right. With separate repos, write the built Ticket first, as `/implement`'s Build, step 8, says, with the values the builder reported and `T-<id>` as `<branch>`, and commit it as a Worklist write. Then `tickets guard T-<id>`, run in the worktree, exits 0 with the line `built, awaits your approval: <first>..<last> on T-<id>`: `<first>` the first line of `git -C <worktree> rev-list --reverse <base>..T-<id>`, `<last>` the build's last commit of work.

On a miss, send the same builder back with the specific gap. After two such rounds the Ticket is failed, with why.

Once it passes, the Ticket is built: run `tickets audit <base>` in its worktree and keep what it prints for the report.

**Bugs.** Each bug a builder reported is filed by you, in the main checkout: `tickets new --area <area> --category bug --origin agent "<title>"`, the Area the builder named; in the file it printed, `from: T-<id>` in the frontmatter and what was seen with how to reproduce it; then the Ticket's file alone, committed by the commit rule. One bug at a time, each committed before the next `tickets new`.

Done when every Ticket has its outcome and no builder is still running, save those of held Tickets.

### 6. Report and stop

One report, in this order:

1. The start branch and the base. When the start branch is not the default branch, say so first, with the count of commits it is ahead: each branch lands on the start branch, or on the default branch once the start branch has landed there.
2. One row per Ticket given, in the order given:

   | Ticket | Outcome | Branch | Worktree | Reason |
   | --- | --- | --- | --- | --- |

   Branch and worktree for every Ticket that has them, failed ones included. The reason for each one not built: a skipped Ticket's lines from the guard, as printed; a failed one's why; a held one's exact need.
3. For each built Ticket, under its ID and title, what `/implement`'s Build, step 9, reports: its commits and its branch; each acceptance criterion with what shows it is met; each End gate and its result, the `**User:**` criteria as that step leaves them; what `tickets audit <base>` printed in its worktree, as printed, or that it printed nothing; what the user should look at or try.
4. Each Ticket filed for a bug, with its ID and title.
5. Each decision the run took: the Ticket, the answer, why, and how to undo it.
6. Anything you could not verify, named as unverified, and each `warning:` line the guard printed, once.
7. What stays the user's: each approval, Ticket by Ticket (in this conversation, a message naming the Tickets approved; in a later session, `/implement T-<id>` in that Ticket's worktree); merging and pushing each branch; removing each worktree, `/cleanup` once its branch is merged. With one repo, each built Ticket reads `needs-human` on its own branch and `ready-to-implement` on the start branch until its branch is merged.

The turn ends here. A Close-out waits for the user's next message.

## Approval

**Approval** is what `STANDARD.md` defines under "Approval", and the report it follows is this skill's. It names the Tickets it approves; when it could mean several built Tickets, ask which.

For each built Ticket it approves, run `/implement`'s Close-out, steps 1 to 4, in that Ticket's worktree: every command as `cd <worktree> && ...` or `git -C <worktree> ...`, the squash from `<first>^` of its approval line. The other Tickets stay as they are.

A later session reaches the same Close-out through `/implement T-<id>` in that Ticket's worktree.

## Not approved

For the Ticket the message names, follow `/implement`'s "Not approved":

- **Changes asked**: send them to a builder in that Ticket's worktree (the same one resumed, else a fresh one with [BUILDER.md](BUILDER.md), its pointers and the changes asked), from the same base. Verify the build again ([step 5](#5-each-builders-return)), and report that Ticket again as in step 6.
- **The build rejected**: reset the Ticket as that section says, as a Worklist write.

The other Tickets stay as they are.

## Standing rules

- **The main checkout stays where it was.** It keeps its branch, and no build's commit lands on it: with one repo, the only commits it gets are the Tickets filed for bugs.
- **One builder per worktree, one Worklist write at a time.** Each one is committed by the commit rule before the next one starts.
- **Only what is the user's stops a Ticket.** That is something only they have (an account, a credential, a device, access to a service), and anything outward-facing or hard to undo: a push, a merge, a publish, a secret set on a service, a deletion of what is not the run's, a rewrite of the links a worktree shares with the main checkout. It holds that Ticket alone.
- **Merging, pushing and removing the worktrees stay the user's.**

## Decisions

Anything the Ticket, the domain docs and `/implement` leave open, yours or a builder's, you decide without the user: take the most **conservative, reversible** answer, the one that changes least and that the user undoes most cheaply. It keeps the Ticket's Brief as written, adds where it could replace, and stays inside the repo and the Ticket's branch. Write it as a Ticket note saying the agent decided it, and list it in the report with how to undo it.
