---
name: implement-spec
description: "Build every Task of a Work folder with one command: one fresh subagent per Task in blocking order, each tested, deciding on its own and stopping only for what only the user has, then one review of the whole and the End gates, the user checks shown last. Leaves the work open for the user's approval."
argument-hint: "[Work folder slug]"
disable-model-invocation: true
---

You are the **orchestrator**. You implement nothing yourself: each Task goes to an **implementer** subagent with a fresh context, one at a time, and you verify what comes back. The user gave one command and expects the run to go to its end without them: ask for forgiveness, not permission. A wrong guess costs a correction after the report, which the user prefers to a run waiting on them. The run ends on a report, with the Work folder whole and the branch unmerged: closing and merging belong to the user.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used here (Task, Work folder, Ticket, End gate, Close-out, project part, Worklist repo) and the Task's format. The script is `~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below. The project part is `docs/agents/ticket-tracker.md`.

## What was asked

- **Build a Work folder** (`/implement-spec last-camera`, or no argument): follow [The guard](#the-guard), then the [Steps](#steps).
- **The user approves work this skill reported** earlier in this conversation: follow [Close-out](#close-out).

## The guard

Find the Work folder: the slug given as argument, or the folder a given path lies in; else the folder under `docs/work/` named like the current branch; else the only folder there holding a Task that is not `done`. With several candidates, ask the user which.

**Refuse** in each case below: change no file, tell the user what is missing and the skill that provides it, and stop.

| What is missing | Provided by |
| --- | --- |
| the project part | `/setup-ticket-tracker` |
| the Work folder, or its `spec.md` | `/to-spec` |
| any Task file (`NN-<slug>.md`) in the folder | `/to-spec <slug>` |
| an acceptance criterion in one of its Tasks | the user editing that Task |

For the last row, run `tickets check`. Every line it prints that names a file of this Work folder is a reason to refuse, the Task with `no acceptance criterion` first among them: give the user those lines as printed. Lines about other files were there before: pass them on and continue.

The guard's answer stands whatever the conversation says about the work. Scope comes from the Task files alone.

## Vocabulary

- **Frontier**: every Task that is not `done` whose blockers (`blocked_by`) are all `done`.
- **Before-gate**: something only the user has, that a Task cannot be built without: an account, a credential, a device, access to a service. A decision is never a before-gate: the run takes it ([Decisions](#decisions)). A Task only the user can carry out is all gate.
- **User check**: a check only the user can do, a line of the plan's `## User checks` (`STANDARD.md`, "Work folder"). It never stops the run: the report shows the list once, at its end ([step 6](#6-report-and-stop)).
- **Question**: an implementer handing back early, in the cases its brief allows.
- **Held**: a Task waiting on a before-gate, or on an action that is the user's ([Standing rules](#standing-rules)). Its dependents wait; everything else carries on.
- **Failed**: a Task that did not pass verification within the retry bound. Its dependents wait until the user decides.

## Status

A Task's `status` is yours alone to write, and it is what a later run resumes from.

| `status` | Means | Set |
| --- | --- | --- |
| `open` | not started | by `/to-spec` |
| `claimed` | being worked: dispatched, held, or failed | just before the first dispatch |
| `done` | finished, as `STANDARD.md` defines it under "Task": verified, every criterion ticked | after verification |

Every edit you make to a file of the Work folder (a status, a ticked criterion, an answer, a new Task) is committed by `STANDARD.md`, "The commit rule". The project's tree is clean and the Work folder committed before each dispatch, and `tickets close` will later find every file committed as it stands.

A Task that is held or failed says so in its own file, under a `## Run notes` heading placed last: one dated line naming what it waits for from the user, or why it failed. The line is removed when the Task moves on. A later run reads the state from there. A decision the run took for a Task is a dated line there too, and it stays.

A `done` Task keeps its file. Every file of the Work folder stays until the Close-out.

## Steps

### 1. Read the whole graph

Read the spec, `plan.md`, every Task, and the domain docs the repo points to. For each Task know its blockers, its acceptance criteria and its status.

Resume from the statuses: a `done` Task stays done. A `claimed` Task was under way when the last run stopped, and its `## Run notes` say where:

- a failure: it is still failed, and the user decides;
- a wait on the user: it is still held. Ask again for exactly that, and carry on with the other Tasks; once it is given, carry on from the step that wrote the note;
- no note: it was mid-build. Find what `git log` shows already built for it, and dispatch it first when its turn comes.

An `open` Task with a note is held on a before-gate.

Work on **the work's branch**. On the default branch, switch to the branch named like the Work folder's slug, creating it when it does not exist. On the branch named like the slug, stay. On any other branch, ask the user whether that branch is the work's before committing anything.

Then make the tree clean. A file of this Work folder that `tickets table` lists as `uncommitted` is committed by the commit rule, as it stands. Any other uncommitted change, in the project's repo or under `docs/`: ask the user whether it is committed or stashed first.

Record as the **base** the work's base, as `STANDARD.md` defines it for a Work folder ("The work's base"), so that a resumed run reviews the whole work.

Find the command that runs the project's full test suite and any other check the repo requires before a commit (formatter, typecheck, lint). Run them once now and record the result as the **baseline**, so a failure that predates this run is told apart from one a Task caused.

Done when you can state the frontier, the baseline and the base, `git status` is clean and `tickets table` lists no `uncommitted` file of this Work folder.

### 2. Scan for before-gates

Judge every Task that is not `done` for before-gates from what it says. When there are any, tell the user, in one message, what each needs and that the run builds everything else meanwhile; say too that the user checks come once, at the end. Carry on without waiting for a reply. Never forecast a pause the run will not make: decisions and user checks are not pauses.

Done when every Task has been judged, and the user has the list when there is one.

### 3. Work the frontier

Repeat until every Task is `done`, or every Task left is held or failed or behind one that is.

Take the lowest-numbered frontier Task that is not held or failed.

1. **Before-gate.** If the Task cannot be built without something only the user has, ask for exactly that, mark the Task held (it stays `open`), and take the next frontier Task. If only part of it needs that thing, build the rest first, and hold the Task on what is left. If the Task is one only the user can carry out, prepare everything they need (the exact commands, a short checklist of what to look for), hand it over, and mark it held.
2. **Claim.** Set the Task's `status` to `claimed`.
3. **Dispatch** one implementer, in a fresh context, with the brief in [IMPLEMENTER.md](IMPLEMENTER.md): pass that file's path plus the pointers it asks for, and nothing the implementer can read for itself. For a Task resumed as `claimed`, add a pointer to the commits already made for it. Wait for it.
4. **Question.** If it hands back a question that is a decision, take it yourself ([Decisions](#decisions)). If it needs something only the user has, or an action that is theirs, put it to the user as the implementer worded it and mark the Task held: the run carries on with the others. If the Task cannot be built as the spec says, it is failed ([Standing rules](#standing-rules)). Otherwise, write the answer into the Task file, so it outlives this session, then resume the same implementer with it; if it can no longer be reached, dispatch a fresh one pointed at the Task and the work already in the tree.
5. **Verify**, yourself, without taking the implementer's report on trust:
   - the work is committed and the tree is clean;
   - the full test suite and the repo's checks pass, or fail only as the baseline did. This is the Task's one full run: the implementer ran only the tests it touched;
   - every acceptance criterion is met by something you can point to: a test, a command's output, a file.

   On a miss, send the same implementer back with the specific gap. After two such rounds the Task is failed: record why in its run notes, leave it `claimed`, tell the user, and move on to Tasks that do not depend on it.
6. **Bugs.** Each bug the implementer reported outside its Task goes through [A bug found during the work](#a-bug-found-during-the-work).
7. **Mark done.** Tick the criteria you verified and set `status` to `done`: its dependents proceed. Done when every criterion is ticked and the run notes hold no wait and no failure.

When the user answers on a held Task, it rejoins the frontier at that point.

When the loop ends with Tasks held or failed, go to step 6: the review and the End gates belong to the run that finishes them.

### 4. Review the whole

Once every Task is `done`, call the Skill tool with `code-review` over everything from the base to the branch tip, against the spec. It is the work's only review: no Task is reviewed on its own.

Fix only the **blocking** findings: a bug, a spec requirement not met, a breach of a rule the repo documents. Send them to one implementer, in one round, then run the suite and checks once. Every other finding (a smell, a judgement call, a hardening the spec does not ask for) is left as it is and listed in the report: the user decides. When nothing is blocking, dispatch no one.

Done when the blocking findings are fixed and every other one is listed for the report.

### 5. End gates

Run each End gate as `STANDARD.md` says under "End gates". The review it counts as already run is step 4, and a gate that fails is fixed through an implementer. A gate that rewrites files in place and leaves them uncommitted (`humanizer`) has its edits committed by you, as one commit in the repo's commit style, before the next gate runs.

Done when every gate an agent can run has passed, on a clean tree.

### 6. Report and stop

Tell the user:

- the branch and its base;
- each Task and how it ended: `done`, held and precisely what it needs from them, failed and why;
- each End gate and its result, and the review findings left standing;
- each decision the run took for the user: the Task, the answer, why, and how to undo it;
- what `tickets audit <base>` prints, as it prints it, or that it prints nothing (`tickets audit --help`: what it lists);
- each Ticket filed for a bug found on the way;
- anything you could not verify, named as unverified;
- what remains theirs: the approval, which is what runs the Close-out, then merging and pushing the branch;
- last, the plan's `## User checks`, as written, ticking nothing in it.

The turn ends here, with every Task file, the plan, the spec and the Tickets in `closes` in place. The Close-out waits for the user's next message.

## A bug found during the work

A bug outside the Task in hand, found by you or reported by an implementer, is **filed as a Ticket**, and the work carries on without it:

1. `tickets new --area <area> --category bug --origin agent "<title>"`, the Area being where the fix lands.
2. In the file it printed, add `from: <slug>` to the frontmatter and write what was seen and how to reproduce it.
3. Commit the Ticket with the counter by the commit rule.

It becomes a Task of this Work folder only when the user says to handle it now: write it as the next-numbered Task file, `status: open`, with its acceptance criteria and blockers, and it joins the frontier. If a Ticket was already filed for it, add its ID to the spec's `closes`.

## Close-out

The Close-out is for work that reached the report of step 6 with every Task `done` and the End gates passed.

**Approval** is what `STANDARD.md` defines under "Approval", and the report it follows is that one. Anything short of it leaves the Work folder as it is.

A request to close made where that report is out of view (a new session, a Work folder found with every Task `done`) starts at step 4: nothing on disk says the review and the End gates ran. The approval is the message that follows the new report.

On approval:

1. Be on the work's branch with a clean tree.
2. Run `tickets close <slug>`. When it refuses, pass its message on and stop.
3. Each line it prints starting with `left` names a file of the folder that is not the script's to delete. Ask the user where each goes, move or delete it as they say, and remove the emptied folder.
4. Run `tickets check`. The Close-out leaves nothing for it to report: whatever it prints goes to the user as it is.
5. Commit what steps 2 and 3 changed, and only that, by the commit rule: the Close-out is one commit.
6. **Squash** the work's branch, by the steps of `STANDARD.md` under "Squash", its ancestor test included, from the work's base (step 1 of the run records it). Tell the user the one commit left, or why the branch keeps its commits.

## Merging

The work stays on its branch, through the build, the Close-out and the squash. Merging into the default branch and pushing are the user's steps; what the merge lands, in one repo and in separate repos, is in `STANDARD.md`, "Close-out".

## Standing rules

- **One implementer at a time.** Tasks run in sequence on the one branch.
- **Only what is the user's stops a Task.** That is something only they have (a before-gate), and anything outward-facing or hard to undo: a push, a merge into the default branch, a publish, a secret set on a service, a deletion outside the repo. Everything else the run decides.
- **Answers live in the Task.** Whatever the user tells you about a Task, and every decision taken for them, is written into its file before work resumes.
- **A change of plan is made, then told.** A Task that needs splitting, or a new Task the spec calls for: write it into the Work folder and name it in the report. A Task that contradicts the spec: the spec wins; when the Task cannot be built as the spec says, it is failed, with why.

## Decisions

Anything the spec, the domain docs and the Tasks leave open, yours or an implementer's, you decide without the user: take the most **conservative, reversible** answer, the one that changes least and that the user undoes most cheaply. It keeps the spec as written, adds where it could replace, and stays inside the repo and the work's branch. Write it into the Task's run notes as a dated line saying the agent decided it, and list it in the report with how to undo it.
