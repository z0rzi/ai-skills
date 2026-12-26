---
name: brainstorm
description: Bounce ideas with Claude on any topic or parked Ticket, with no plan and no action until you end it.
argument-hint: "[topic or T-<id>]"
disable-model-invocation: true
---

Call the Skill tool for "brainstorming". This skill sets what the brainstorm starts from
and, for a Ticket, where its wrap-up leads.

- **A Ticket ID** (`$ARGUMENTS`, as in `/brainstorm T-14` or `/brainstorm ivi8`): follow
  [With a Ticket](#with-a-ticket).
- **Anything else**: the topic is `$ARGUMENTS`.

## With a Ticket

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used
here (Ticket, Map, label, category, built Ticket) and the section each label requires. The
script is `~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below. When
the repo has no `docs/agents/ticket-tracker.md`, tell the user to run
`/setup-ticket-tracker`, and stop.

A **built Ticket** goes back to the user as `STANDARD.md` says under "Label", and stop.

**Before the first exchange**, read the Ticket in full, with whatever it names in `from`
and `blocked_by`. Its Landed and Dropped, with the settled part of its `## Open decisions`
when a grilling paused it, are where the conversation starts. The decisions its
`## Open decisions` lists as open, whatever their mark, are what is left to explore. Open
on that starting point in a few lines.

**At the wrap-up**, Landed and Dropped also keep what still holds of the Ticket's, a
paused grilling's settled part included, and Still open also lists each open decision of
the Ticket that the conversation did not reach, with the mark it had. The way out is
`/to-ticket`, which here rewrites T-<id> as in
[Parking into the Ticket](#parking-into-the-ticket).

### Parking into the Ticket

On the user's word to park (`/to-ticket`, "park it"), follow
[`to-ticket`'s A brainstorm's wrap-up](../to-ticket/SKILL.md#a-brainstorms-wrap-up): its
cut gives T-<id> its subject, and T-<id> is rewritten in place, in the shape of its step 3.
Where it differs from a new Ticket of that shape:

- the subject's Landed, Dropped and Reservation replace the body's, and the rest of the
  body stays;
- its `## Map`, when it has one, is removed: the brainstorm may have raised aspects it
  lacks, so the next grilling draws a new Map and looks for the holes again. Its lines
  `out of scope`, `not applicable` or `moved to T-<id>` are kept in the body as a plain
  list, each with its state;
- the new label's section replaces the previous one;
- its other fields stay as they were, `from` and `blocked_by` included, the priority
  changed only on the user's word.

Then commit it by `STANDARD.md`, "The commit rule". Done when the Ticket holds its
subject's Landed, Dropped and every Still open point with its mark, no line of
`tickets check` names it, and it is committed. When the cut found T-<id>'s subject alone,
end on the `Next:` line of `tickets table T-<id>`; otherwise `to-ticket` files the other
subjects and ends on its Report.
