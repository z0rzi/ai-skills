---
name: grill
description: A relentless interview on one Ticket, filed first when there is none, which also creates docs (ADR's and glossary) as we go, and rewrites the Ticket once grilled.
argument-hint: "[T-<id>]"
disable-model-invocation: true
---

Call the Skill tool three times, for "grilling", "domain-modeling" and "sketching". When
`sketching` is missing, the grilling goes on in text. This skill sets where the design tree
starts and what follows once the user confirms the shared understanding.

## Where the tree starts

In a repo with a Tracker, a grilling is on one Ticket, which keeps what it settles and
what the user approved on the page.

- **A Ticket ID** (`$ARGUMENTS`, as in `/grill T-14` or `/grill ivi8`): follow
  [With a Ticket](#with-a-ticket).
- **No Ticket ID, in a repo with a Tracker** (`docs/agents/ticket-tracker.md`): file the
  Ticket first. Call the Skill tool for `to-ticket`, on the brainstorm wrap-up in the
  conversation, which it cuts into Tickets, or else on the plan or design under
  discussion, filed `needs-grilling` with its undecided points as `## Open decisions`.
  Then follow [With a Ticket](#with-a-ticket) on the `needs-grilling` Ticket it filed, or
  on the one its scan ruled the same; with several, on the one the user picks, the others
  waiting for their own `/grill T-<id>`. When none is `needs-grilling`, give the user the
  rows of `tickets table <the IDs>`, and stop.
- **No Ticket ID, in a repo with no Tracker**: the plan, design or brainstorm wrap-up under
  discussion, its Landed decided and its Still open opening the frontier. The end is
  [With no Tracker](#with-no-tracker).

## With a Ticket

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used
here (Ticket, label, size, priority, category, built Ticket) and the section each label
requires. The script is `~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets`
below. When the repo has no `docs/agents/ticket-tracker.md`, tell the user to run
`/setup-ticket-tracker`, and stop.

A **built Ticket** goes back to the user as `STANDARD.md` says under "Label", and stop.

**Before the first round**, read the Ticket in full, with whatever it names in `from` and
`blocked_by`. What it lists as settled (its body, the Landed and Dropped a brainstorm
gave it, the settled part of its `## Open decisions`) is decided, and its lines marked
`(agent's call)` start the log. The frontier opens on the decisions its
`## Open decisions` lists as open, whatever their mark, and on whatever those answers
unblock. A Ticket with no `## Open decisions` opens it on what its body leaves undecided.
When the conversation holds a wrap-up of `/brainstorm T-<id>` on this Ticket, that wrap-up
stands in for the Ticket's Landed, Dropped and open decisions.

The grilling ends in one of two ways, and each rewrites the Ticket by
[`triage`'s Write step](../triage/SKILL.md#triage-a-ticket) (step 4), the body gaining
what the grilling settled where the Ticket lacked it. Then commit the files you wrote by
`STANDARD.md`, "The commit rule".

### Grilled

The frontier is empty and the user has confirmed the shared understanding.

1. **Size and priority.** Recommend both, with the category when the grilling settled
   whether to do it, each with its reason, by `triage`'s rules for them
   ([Triage a Ticket](../triage/SKILL.md#triage-a-ticket), step 3). Done when the user has
   given their word on each.
2. **Write**, by the size. Done when no line of `tickets check` names a file you wrote and
   they are committed.
   - **S or M**: label `ready-to-implement`, its `## Brief` per
     [`../triage/AGENT-BRIEF.md`](../triage/AGENT-BRIEF.md), its acceptance criteria the
     ones the grilling agreed.
   - **L**: split it as `triage`'s [An L Ticket](../triage/SKILL.md#an-l-ticket) does, on
     the user's word on the pieces, then write each piece as an S or M one above, from
     what the grilling settled, its size and priority on the user's word as in step 1.
     An L Ticket whose pieces cannot be named yet is not grilled: the cut is still on the
     frontier.
   - **Not to be done**, or **waiting on something only the user has**: the label
     `triage`'s [Which label](../triage/SKILL.md#which-label) gives it, with its section.
3. **End on the next command**, alone on the last line: `/implement T-<id>` for S,
   `/to-spec T-<id>` for M, after a split the `Next:` line of
   `tickets table <the pieces' IDs>`, and for any other label the `Next:` line of
   `tickets table T-<id>`.

### Paused

The user stops between two sittings, with decisions still on the frontier.

1. **Write** on their word to stop: the label stays `needs-grilling`, and its
   `## Open decisions` holds what is settled, the Ticket's and this sitting's, the log's
   left-out decisions among it, each marked `(agent's call)`. Then one line per decision
   still open: the remaining frontier, the log's open notes included, and the branches
   already seen behind it, each ending on its mark (`STANDARD.md`, "Label"). A point this
   sitting did not reach keeps the mark it had. Done when no line of `tickets check` names
   the Ticket and it is committed.
2. **End on the next command**: the `Next:` line of `tickets table T-<id>`.

## With no Tracker

Once the user confirms the shared understanding, propose one next step, by the size of
what was agreed, so that agreed work does not stay in the conversation only:

- **S**, one Task with no spec needed: `/implement`, which builds what the conversation
  agreed.
- **M**, a spec and its Tasks: `/to-spec`.
- **L**, too big to spec yet, or work the user keeps for later: `/setup-ticket-tracker`,
  which gives the repo a Tracker to file it in.

A grilling the user stops before the frontier is empty ends on the recap, with the
frontier left, and on `/setup-ticket-tracker`: once the repo has a Tracker, `/to-ticket`
files the grilling as a Ticket that `/grill T-<id>` resumes.
