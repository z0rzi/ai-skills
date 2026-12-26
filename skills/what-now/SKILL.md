---
name: what-now
description: "Say where things stand and the one skill to run next: the whole Worklist, the Tickets given, or what this conversation leads to."
argument-hint: "[T-<id> ...]"
---

# What now

Always use /eli5 when the user invokes this skill.

Tell the user where things stand, then end on **one** skill to run next. This skill is a
**reader**: the `tickets` script or the conversation gives the state, the other skills do
the work, and its own output is a reply. It writes no file. With Ticket IDs, the scan it
runs is the one writer: `scan-tickets` records the user's rulings in the Worklist and commits
them.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used
here (Ticket, Task, Work folder, Worklist, label, End gate, Close-out). The script is
`~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below. Before running
`tickets table`, read `tickets table --help`: the five parts of the table, the ladder, and
the ranking of the `Next:` line that ends it.

## What was asked

- **Ticket IDs** (`/what-now T-14 ivi8`): follow [Tickets](#tickets).
- **No argument, in an empty conversation** (`/what-now` is its first message): follow
  [The Worklist](#the-worklist).
- **No argument otherwise**: follow [The conversation](#the-conversation).

Each use ends the same way, on [the last line](#the-last-line).

## The Worklist

1. Run `tickets table` and show its output as printed. The table is the script's: every
   state in your reply is one the script printed, and a state it did not print is not known.
   On exit 2 there is no table: pass its message on and end on `/setup-ticket-tracker`,
   which gives the repo the Tracker the script looks for.
2. **Stale Tracker.** When Warnings counts untriaged Tickets, the Tracker is stale (the
   Tracker as a whole; the `stale` flag is about one Ticket, step 5): say so with the count
   ("3 Tickets are untriaged, the Tracker is stale").
3. **Unfinished.** Say what is under way, from the Work folders and Unfinished work parts:
   each Work folder with where its Tasks stand, each claimed Task, each uncommitted Worklist
   file (`uncommitted: <path>`: a Ticket filed by hand, or an edit no skill committed; the
   skill that next writes that file commits it, or the user does), each branch, merged
   (`/cleanup <branch>` removes it) or not, each extra worktree, a leftover `AFK-REPORT.md`
   (theirs to read; `/cleanup` deletes it with its branch). Merging or dropping a branch is
   the user's.
4. **Worth tackling next.** The Ticket or Work folder the script's `Next:` line names, with
   its title and what it needs per [the flags](#reading-a-row).
5. **Yours to decide.** Put each of these to the user as a decision, with its options and the
   one you would take:
   - each Ticket flagged `stale`: still wanted, to be re-triaged, or rejected;
   - the cap warning: which of the Tickets at `now` stay there and which go down to `next`.

   The ruling is the user's, and this reply only asks for it. When a later message gives a
   ruling, answer with the command that records it as that reply's last line:
   `/triage T-<id>` with the label or priority they chose.

Done when every row of Work folders, every line of Unfinished work and every line of Warnings
has been told to the user, and the reply ends on the last line.

## Tickets

1. Run `tickets table <IDs>`, only to check the IDs: the scan may rewrite these rows. On
   exit 2, its message names the ID it stopped on: one no Ticket has, one that two Tickets
   share, or one typed without its `T-` that fits two Tickets (`tivi8`). Pass the message on,
   since it says what the user has to do, drop that ID and run it again; with no ID left, or
   no Tracker, follow [The Worklist](#the-worklist).
2. Call the Skill tool with `scan-tickets`, once per Ticket, the ID as its argument. It
   reads the Worklist, puts the overlaps to the user and records their rulings in the files:
   the scan is its work from start to end, and its overlaps open your reply.
3. After the last scan, run `tickets table <IDs>` again, then `tickets table`. Every state
   in the rest of your reply comes from these two outputs. Show the first as printed: the
   rows of the Tickets given, rejected ones included, and the `Next:` line computed for
   them. From the second, take what bears on those Tickets: the row of each of their open
   blockers, the row of each Work folder one of them is in progress in, and Warnings. The
   rest of the Worklist, the second output's `Next:` line included, belongs to `/what-now`
   with no argument.
4. Say what each Ticket needs, one line each, per [the flags](#reading-a-row), a blocked
   Ticket from its blocker's row and a Ticket in progress from its Work folder's row. A
   rejected Ticket needs nothing: give its `## Rejected` line.
5. **Stale Tracker.** When Warnings counts untriaged Tickets, say so with the count, as in
   step 2 of [The Worklist](#the-worklist).
6. Name each overlap still waiting for the user's ruling, then end on the `Next:` line of
   the first output of step 3.

Done when every Ticket given has its scan, its row from after the scan and its one line, a
stale Tracker is said with its count, and the reply ends on the last line.

## The conversation

Answer from the conversation alone, `tickets table` not run: every state in the reply is
one the conversation holds. Three short parts:

- **What was done**: what it settled, built, filed or changed, in a line or two.
- **What is left**: what it opened and left unfinished (a Ticket filed and untriaged, work
  not committed, a question left open), or a line saying nothing is. A **running phase**,
  one of these started here and short of its own end, gives its list in its own terms:

  | Phase | What is left |
  | --- | --- |
  | a brainstorm (`brainstorming`) | the **Still open** list its wrap-up would hold now, each point marked as that skill marks it; the brainstorm itself goes on |
  | a quiz (`quizzing`) | the points not yet asked, and the parked ones |
  | a grilling (`grilling`) | its **frontier**, and the decisions still behind it |
  | `/to-spec` | that skill's numbered steps not yet done, by number |
  | a build (`/implement`, `/implement-spec`, `/implement-tickets`) | that skill's numbered steps not yet done, by number; for a Work folder, the Tasks it has not reported `done`; for a batch of Tickets, the Tickets it has not reported |

- **The natural next step**: for a phase, the step of the default path that follows it
  (brainstorm, `/to-ticket`, grilling, `/to-spec`, `/implement-spec`, End gates, the user's
  approval; a grilling that ends on `ready-to-implement`, or on agreed work that needs no
  spec, goes straight to `/implement`); for a Ticket filed here, the Next it was filed with;
  otherwise where the conversation leads.

The last line is the skill that next step calls for; while a running phase has something
left, that phase's own skill, with what is left as the reason. A build that reported and
awaits the user's approval has that left: its skill runs the Close-out on approval. A
brainstorm is the user's to end, and its wrap-up can be filed at any point, as one Ticket
per feature, each Still open point keeping its mark for the Ticket's next session: the last
line is `/to-ticket` (`/grill` in a repo with no Tracker), with carrying on named above it
as an option. Work from a Ticket passes its ID on: `/brainstorm T-<id>`. With no skill to
name: `/what-now`, for the Worklist in a new conversation. A running phase stays open: the
user's next message continues it, so a last line naming it says to carry on.

Done when the three parts are given, everything left is named, a running
phase's list in full, and the reply ends on the last line.

## Reading a row

The Next column follows the Ticket's state alone (`tickets table --help`, the ladder).
Weigh the Flags column yourself. The one file this skill opens is a Ticket whose row sends
here for its last section, and only that section:

| Row | What it needs |
| --- | --- |
| no flag | its Next column |
| `blocked by <IDs>` | its blockers first: read the first open blocker's row |
| `in progress in <slug>` | nothing of its own: the Work folder's row speaks for it |
| `stale` | a decision from the user, before anything is built on it |
| Next is "the user" | what its `## Waiting on` asks of the user: read it; it may be the decision to do a parked idea at all |
| Next is `tickets check` | a state off the ladder: run `tickets check` and give the user its lines for that file |

## The last line

Every reply ends on this line, and it is the only place a skill is recommended:

```
Next: /<skill> [argument]: <one line of reason>
```

One skill, the full command as the user would type it, and its reason. Other candidates
appear above it as states.

- **The Worklist** and **Tickets**: the line is the script's. `tickets table` computes it
  from the files by the ranking its help gives, and prints it last: copy it as printed.
- **The conversation**: the line is yours, as [The conversation](#the-conversation) says.
