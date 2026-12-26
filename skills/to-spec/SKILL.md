---
name: to-spec
description: "Turn the current conversation into a spec, then cut it into Tasks and a plan, all in a new Work folder: no interview, just synthesis of what you've already discussed."
argument-hint: "[T-<id> ... | <slug>]"
disable-model-invocation: true
---

Synthesise the current conversation and your understanding of the codebase into one piece of work: its spec, `docs/work/<slug>/spec.md`, then the **Tasks** cut from it and a `plan.md` beside it. The conversation is the source: write what was decided, and leave the interviewing to `/grill`. Once the seams are agreed (step 2), the run asks nothing more: the spec and its Tasks are one piece of writing.

The output is **one Work folder**. The work is described once, in its spec: this skill files no Ticket and sets no label, so the Tracker stays as it is. A Ticket is in progress from the moment the spec names it in `closes`.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used here (Ticket, Tracker, Work folder, Task), the spec's frontmatter and the Task's format. The script is `~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below. When the repo has no `docs/agents/ticket-tracker.md`, tell the user to run `/setup-ticket-tracker`, and stop.

**A slug given** (`/to-spec last-camera`; `T-14` and `ivi8` are Ticket IDs) names a Work folder holding a spec and no Task: a run cut short before its Tasks. Do step 1, read that spec in full and each Ticket its `closes` names, then go on from step 6. A slug that names no such folder (none, no spec, Tasks already): say what the folder holds, and stop.

## Process

1. Explore the repo to understand the current state of the codebase, if you haven't already. Use the project's domain glossary vocabulary throughout the spec and the Tasks, and respect any ADRs in the area you're touching.

2. Sketch out the seams at which you're going to test the feature. Existing seams should be preferred to new ones. Use the highest seam possible. If new seams are needed, propose them at the highest point you can. The fewer seams across the codebase, the better - the ideal number is one.

   Check with the user that these seams match their expectations.

3. Settle the two things the Work folder needs:

   - **`closes`**: the open Tickets this work comes from and will close: the IDs given as arguments, plus those the conversation names as its source. Work with no Ticket behind it gets `closes: []`. Read each Ticket named. Warn the user in one line about one that is not `ready-to-spec`, naming its label and the next step that label gives (`ready-to-implement` needs no spec: `/implement <id>`), and continue. A `rejected` Ticket is closed already: leave it out of `closes` and say so.
   - **The slug**: two to four lowercase words joined by hyphens, naming the work (`last-camera`). It is also the name of the work's branch and the start of each Task's address, so it carries no date. When `docs/work/<slug>/` already exists, that work is under way: take another slug. When the conversation is about that same work, revise the body of its `spec.md` instead, keep its `date`, and add to its `closes`.

4. Write `docs/work/<slug>/spec.md`: the frontmatter below, with today's date in a new Work folder, then the [spec template](#the-spec-template).

   ```markdown
   ---
   date: 2026-11-20
   closes: [T-14, T-ivi8]
   ---
   # <Title of the work>
   ```

5. Commit the spec by `STANDARD.md`, "The commit rule". The spec is written when no line of `tickets check` names it and it is committed. Go straight on to step 6.

6. **Cut the Tasks** and write them with the plan, by [Cutting the Tasks](#cutting-the-tasks). Done when every Task has its blocking edges and every user check found is a line of the plan's `## User checks`. A folder that already held Tasks (step 3 revised its spec) gets none: name each Task the revision makes wrong, for the user to settle, and go to step 8.

7. Commit the Tasks and the plan by the commit rule, in a commit of their own. They are written when no line of `tickets check` names one of them and they are committed. Every Ticket and the spec's `closes` stay as they were.

8. **Summary and stop**, in one message:
   - the path of the spec;
   - the tests it proposes: the seams and what each is tested for;
   - the Tasks in blocking order and the user checks, as the plan lists them.

   Name `/challenge-plan <slug>` as an optional review of the spec and its Tasks. End on the next step, in a fresh session: `/clear`, then `/implement-spec <slug>`.

## Cutting the Tasks

Break the work into **tracer bullet** Tasks, each declaring the Tasks that **block** it: the other Tasks that must complete before it can start. A Task with no blockers can start immediately. Look for a prefactor that makes the work easier first: "Make the change easy, then make the easy change."

In every file, avoid specific file paths or code snippets: they go stale fast. Exception: a snippet from a prototype that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), trimmed to its decision-rich parts and noted as from a prototype.

<tracer-bullet-rules>

- Each Task cuts a narrow but COMPLETE path through every layer (schema, API, UI, tests): vertical, where a horizontal cut would hold one layer only
- A completed Task is demoable or verifiable on its own
- Each Task is sized to fit in a single fresh context window
- Any prefactoring should be done first

</tracer-bullet-rules>

**Wide refactors are the exception to cutting vertically.** A **wide refactor** is one mechanical change (rename a column, retype a shared symbol) whose **blast radius** fans across the whole codebase, so a single edit breaks thousands of call sites at once and no vertical cut can land green. Don't force it into a tracer bullet; sequence it as **expand–contract**. First expand: add the new form beside the old so nothing breaks. Then migrate the call sites over in batches sized by blast radius (per package, per directory), each batch its own Task blocked by the expand, keeping CI green batch to batch because the old form still exists. Finally contract: delete the old form once no caller remains, in a Task blocked by every migrate batch. When even the batches can't stay green alone, keep the sequence but let them share an integration branch that all block a final integrate-and-verify Task; green is promised only there.

### User checks

A **user check** is something an agent cannot verify by itself: a behaviour seen on a real device, a step needing the user's account or hardware, a judgement by eye or ear. Collect every one the spec names (its Testing Decisions, its user stories) and every one the project part lists in its body (`docs/agents/ticket-tracker.md`, for example device checks).

Write them as one list, the plan's `## User checks` (`STANDARD.md`, "Work folder"), each with what the user needs at hand for it. A Task holds only criteria an agent can check: what a user check needs built is a criterion of the Task that builds it, the check itself stays in the list. With no user check, the section says so in one line.

### The Task files

One file per Task, `docs/work/<slug>/<NN>-<task-slug>.md`, with the template below: one Task per file, never a single combined file.

- **Numbered in dependency order**, two digits from `01`, blockers first: every number in a Task's `blocked_by` is lower than its own.
- `status: open` on every new Task.
- `blocked_by` lists Task numbers of this folder (`[01, 03]`), empty (`[]`) when the Task can start immediately.
- At least one acceptance criterion per Task, each one a `- [ ]` line an agent or the user can check as true or false.
- **What disappears is a criterion.** When the spec lists names that disappear, each Task that removes some of them for good carries a literal search command for the names it removes, over the project's source folders (a second exception to avoiding paths), met when it prints nothing. The last Task touching any of the names carries it for the whole list, in place of its own names. A spec with no such list adds no such criterion. For example:

  ```markdown
  - [ ] `grep -rnwE "<name>|<name>" <source folder> <source folder>` prints nothing
  ```

<task-template>

---
status: open
blocked_by: []
---
# <NN>: <Task title>

**What to build:** the end-to-end behaviour this Task makes work, from the user's perspective, not a layer-by-layer implementation list.

- [ ] Acceptance criterion 1
- [ ] Acceptance criterion 2

</task-template>

### The plan

`docs/work/<slug>/plan.md`, the map of the breakdown for whoever runs it:

- the Tasks in order, one line each: number, title, what blocks it;
- `## User checks`, the list above;
- the reasons behind the cut that the Task files do not carry: a prefactor and what it makes easy, an expand-contract sequence, a Task kept apart for its risk.

## The spec template

<spec-template>

## Problem Statement

The problem that the user is facing, from the user's perspective.

## Solution

The solution to the problem, from the user's perspective.

## User Stories

A LONG, numbered list of user stories. Each user story should be in the format of:

1. As an <actor>, I want a <feature>, so that <benefit>

<user-story-example>
1. As a mobile bank customer, I want to see balance on my accounts, so that I can make better informed decisions about my spending
</user-story-example>

This list of user stories should be extremely extensive and cover all aspects of the feature.

## Implementation Decisions

A list of implementation decisions that were made. This can include:

- The modules that will be built/modified
- The interfaces of those modules that will be modified
- Technical clarifications from the developer
- Architectural decisions
- Schema changes
- API contracts
- Specific interactions

Do NOT include specific file paths or code snippets. They may end up being outdated very quickly.

Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it within the relevant decision and note briefly that it came from a prototype. Trim to the decision-rich parts, not a working demo, just the important bits.

## Testing Decisions

A list of testing decisions that were made. Include:

- A description of what makes a good test (only test external behavior, not implementation details)
- Which modules will be tested
- Prior art for the tests (i.e. similar types of tests in the codebase)
- The checks only the user can do (on a device, with an account, by eye), each tied to the behaviour it confirms: the cut lists them in the plan for the user

## Out of Scope

A description of the things that are out of scope for this spec.

## Further Notes

Any further notes about the feature.

</spec-template>
