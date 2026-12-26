---
name: to-ticket
description: File what this conversation raised (a bug, a wish, an idea) as Tickets, when the user says to note something as a ticket.
argument-hint: "[subject]"
---

# To ticket

Turn the conversation into Tickets: one per **subject**, a bug seen, a change wanted, an
idea. The output is **Worklist edits only**: each Ticket filed, written and committed.
Deciding how to do it and building it are other sessions' jobs.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used
here (Ticket, Area, Map, label, priority, category), the Ticket's fields and the section
each label requires. The script is `~/.claude/skills/setup-ticket-tracker/tickets`,
written `tickets` below. When the repo has no `docs/agents/ticket-tracker.md`, tell the
user to run `/setup-ticket-tracker`, and stop.

## The subjects

The argument (`$ARGUMENTS`), when given, is the subject. Otherwise the subjects are what
the conversation raised and left undone: "note that as a ticket" points to the one just
discussed, `/to-ticket` at the end of a conversation takes each of them. Two points that
one change settles are one subject. Name the subjects to the user, one line each, then
take them one at a time through the steps below, so that each scan sees the Tickets filed
before it. Ask only when no subject is clear, save after a brainstorm, whose cut waits
for the user's word ([A brainstorm's wrap-up](#a-brainstorms-wrap-up)).

## A brainstorm's wrap-up

`/to-ticket` after a brainstorm's wrap-up (Landed, Dropped, Still open) files the
brainstorm. One feature is one Ticket, however wide: one `/grill T-<id>` settles it, and its
spec's Tasks do the cutting.

1. **The cut**, in place of the plain list of [The subjects](#the-subjects). Its default is
   one subject, the feature whole. Two points belong to two subjects only when they are
   unrelated: each is fine to ship if the other never happens, like a bug met on the way.
   Propose the cut, one line per subject: its title, the wrap-up's points it takes, and
   *set aside* when the user wants it kept for some day rather than done. Every Landed and
   Still open point goes to exactly one subject, every Dropped idea to the subjects it
   bears on, and a point that bears on no work is named as kept in the wrap-up's file only.
   Done when every point of the wrap-up is placed and the user has given their word on the
   cut.
2. **Name the wrap-up's file**, `docs/brainstorms/<today>-<slug>.md`, the slug two to four
   words naming the brainstorm. It holds a title, then Landed, Dropped, Still open with
   each mark, and the Reservation, as the wrap-up gave them. The first Ticket filed writes
   it and commits it with itself (step 7). When no Ticket is filed, every subject ruled the
   same as an existing one, it is not written.
3. **File the subjects** through [the steps](#steps-per-subject), in the cut's order, each
   with this shape:
   - `from`: the wrap-up's file (step 4);
   - category `idea` while whether to do it at all is still open, `enhancement` once the
     user wants it done (step 1);
   - in the body, its Landed points, and the Dropped ideas and Reservation that bear on
     it, each dropped idea with its reason (step 4);
   - its label (step 5): a subject set aside is a parked idea (`STANDARD.md`, "Priority
     and category"), its Still open points listed in its body with their marks; any other
     subject with a Still open point is `needs-grilling`, its `## Open decisions` holding
     each one on a line ending on its mark as the wrap-up gave it (`STANDARD.md`,
     "Label"); a subject with none open takes the label its settled next step gives;
   - no `## Map`, whatever its label: the grilling draws it.

   Done when each point the cut placed is in its subject's Ticket, each Still open point
   with its mark, or in the existing Ticket the scan ruled the same.

A brainstorm started from a Ticket (`/brainstorm T-<id>`) is cut the same way, and T-<id>
takes the subject closest to its title. T-<id> is rewritten first, by
[`brainstorm`'s Parking into the Ticket](../brainstorm/SKILL.md#parking-into-the-ticket),
then the other subjects go through steps 2 and 3. When the cut finds T-<id>'s subject alone,
nothing else is written or filed.

## Items for several repos

A skill that ends on a list of items to file (`full-review`'s backlog, `retro`'s
candidates) offers them by this section, each item filed in the repo where its fix lands:

1. **Sort** the items by that repo: `git -C <folder of the file it changes> rev-parse
   --show-toplevel`, links resolved. A skill under `~/.claude/skills/` lands in the repo
   that holds it; a fix spanning two repos goes with its main change, naming the other. A
   repo has a Tracker when it holds `docs/agents/ticket-tracker.md`.
2. **A repo with a Tracker**: number its items and ask the user which to file. For each one
   they pick, call the Skill tool for `to-ticket` from that repo's root, the item as its
   subject in the words the calling skill gives.
3. **A repo with no Tracker**: list its items under the repo's path, as filed nowhere.

Done when each picked item is filed or reported by `to-ticket`, and each item of a repo
with no Tracker is listed.

## Steps, per subject

1. **Pitch.** Write what [`scan-tickets`](../scan-tickets/SKILL.md) needs as a subject:
   a title saying the problem or the wish in the user's words, what it changes, the
   files, functions or screens it touches, as far as the conversation and the code show
   them, and the evidence (for a bug, what was seen, quoted), which an existing Ticket
   ruled the same gains. Settle with it the fields `tickets new --help` asks for: the
   Area where its fix lands, among `areas` of the project part; the category; the origin,
   `owner` when the user raised the subject, `agent` when you did. Done when the pitch
   names what it touches and the three fields are chosen.

2. **Scan.** Call the Skill tool for `scan-tickets` with the pitch in full. It takes the
   user's ruling on each overlap and records the rulings that land in existing files.
   - **Ruled same** as an open Ticket: nothing is filed, and that Ticket holds the new
     evidence. Go to the next subject.
   - **Same as a `rejected` Ticket**: nothing is filed either. When the user wants it
     reopened, that is `/triage <id>` on the rejected Ticket.
   - **A ruling that names the new Ticket** (an existing Ticket folds into it, an order
     between the two, a collision, a fold into work under way) waits until the Ticket has
     its ID: step 6 writes it.

   Done when the scan has recorded its rulings, or was clean.

3. **File** it: `tickets new --area <area> --category <category> --origin <origin>
   "<title>"`. Exit 2: pass its message on, and stop.

4. **Write the body**, under the title, in the conversation's terms, for a reader who
   comes back to it cold, weeks later:
   - a bug: what was done, what was seen (the error, the output, quoted), what was
     expected, and the steps that show it when the conversation found them;
   - a wish or an idea: what is wanted, and the reason the conversation gave;
   - what the conversation already found: the code path, a cause, what was ruled out;
   - what is only supposed, said as such. A claim that nobody checked against the code
     stays a claim.

   Set `from` when the subject came out of a Ticket, a spec or a brainstorm's wrap-up file,
   the file's path written from the project's root. Done when the body says
   what was seen or wanted without the conversation beside it.

5. **Set the label.** A Ticket stays at `needs-triage` unless the conversation settled
   its next step: what to build and the criteria that show it done, the decisions still
   open on how, what only the user can provide, or that nobody knows yet where it goes
   wrong. A settled next step gets its label now, by `triage`'s
   [Which label](../triage/SKILL.md#which-label), with the section that label requires,
   and the Ticket skips a triage it does not need. With that label, recommend by `triage`'s
   rules ([Triage a Ticket](../triage/SKILL.md#triage-a-ticket), step 3), each with its
   reason:
   - for a Ticket ready to be built, **spec or no spec**: `ready-to-spec` or
     `ready-to-implement`;
   - its `priority`.

   Write them once the user gives their word. Done when the label, its section, and for a
   settled label the priority the user gave are in the file.

6. **Write the rulings** from step 2 that name this Ticket, as `scan-tickets` step 4
   records each: an existing Ticket folded into this one is rejected in place, naming
   this ID, and this Ticket gains what moved; an order is a `blocked_by` entry in
   whichever of the two waits; a collision is a dated note in this Ticket's body, above
   its last section, and above its `## Map`, when it has them; a fold into work under way
   puts this ID in that Work folder's `closes`. Done when each such ruling is in its file.

7. **Commit** the Ticket's file alone, or with the brainstorm's wrap-up file it wrote and
   any other file step 6 wrote, by `STANDARD.md`, "The commit rule": one commit per
   Ticket. Done when no line of `tickets check` names a file you wrote and the Ticket is
   committed.

## Report

One line per subject:

- filed: `<ID> <title> → <label>`, then its next step, the Next column of its row in
  `tickets table <ID>`;
- not filed: `<title> → same as <ID>`, with what that Ticket gained, or the `rejected`
  Ticket it repeats;
- stopped: `<title>`, with the message `tickets new` printed.
