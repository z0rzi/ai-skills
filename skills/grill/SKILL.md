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
  conversation, or else on the plan or design under discussion, filed `needs-grilling` with
  its undecided points as `## Open decisions`.
  Then follow [With a Ticket](#with-a-ticket) on the `needs-grilling` Ticket it filed, or
  on the one its scan ruled the same; with several, on the one the user picks, the others
  waiting for their own `/grill T-<id>`. When none is `needs-grilling`, give the user the
  rows of `tickets table <the IDs>`, and stop.
- **No Ticket ID, in a repo with no Tracker**: the plan, design or brainstorm wrap-up under
  discussion, its Landed decided and its Still open opening the frontier. The end is
  [With no Tracker](#with-no-tracker).

## With a Ticket

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used
here (Ticket, Map, label, priority, category, built Ticket) and the section each label
requires. The script is `~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets`
below. When the repo has no `docs/agents/ticket-tracker.md`, tell the user to run
`/setup-ticket-tracker`, and stop.

A **built Ticket** goes back to the user as `STANDARD.md` says under "Label", and stop.

**Before anything is shown**, read the Ticket in full, with whatever it names in `from` and
`blocked_by`. What it lists as settled (its body, the Landed and Dropped a brainstorm
gave it, the settled part of its `## Open decisions`) is decided, and its lines marked
`(agent's call)` start the log. When the conversation holds a wrap-up of
`/brainstorm T-<id>` on this Ticket, that wrap-up stands in for the Ticket's Landed, Dropped
and open decisions.

Then draw [the Map](#the-map), have the user rule on [the holes](#the-holes), and go
[one topic at a time](#one-topic-at-a-time). The tree holds the decisions the Ticket's
`## Open decisions` lists as open, whatever their mark, what the Map's open lines leave
undecided, and whatever those answers unblock.

**A Ticket that already has a `## Map`** is a grilling resumed: take that Map as it is, look
for no hole, and open on one line saying how many topics are left, followed in the same
message by the first open one. When a brainstorm's wrap-up stands in for the Ticket's
decisions, the grilling is a new one: draw a new Map, starting from the lines of that
`## Map`, and look for the holes.

### The Map

The Map lists the aspects of the feature, so that none is skipped. It is your own checklist,
kept in the grilling's log and shown when the user asks for it; what reaches them of it is
the holes, then one topic at a time.

Draw it from the Ticket and the code, after reading these reminders, leaving out each one
that does not apply: data and its life; existing data to migrate; errors; the interfaces
touched; existing behaviour that changes; tests; docs; what is out of scope.

Number the lines, each ending on its state (`STANDARD.md`, "Label"): what the Ticket settled
is `decided` already. A line is one **topic**, which three or four points settle: one that
packs several is several lines. It leaves `open` once nothing about it is left to decide, and
while it is `open`, what it lacks is on the frontier.

### The holes

A **hole** is an aspect the Ticket does not mention: a screen it forgets, a document the
feature makes false, a deployment still pending. Finding them is your job, once, at the
start; the user rules on each.

1. **Ask a blind agent**, unless the Map has four lines or fewer: a fresh `general-purpose`
   agent, given the Ticket's text, cut as for `challenge-plan`'s
   [design critic](../challenge-plan/SKILL.md#design-critic-first-message-blind-must-contain)
   and with every path taken out, a wrap-up's Landed and Dropped in place of the Ticket's
   when it stands in for them. One ask: *"List the aspects you would expect to be settled
   before this is built. Answer from this text alone, without opening any file."* Wait for
   its list.
2. **Compare** the list with the Map and the code, and the Map with the Ticket. What the
   Ticket or the code settles is dropped, or marked on the Map with its reason. Each hole left
   gets an `open` line of its own. Done when every item of the list and every line of the Map
   is settled, a hole, or an aspect the Ticket already leaves open.
3. **Open the grilling on the holes**, about three a round, before any other question. Each is
   a question in a sentence or two: the fact you found, then in or out. **In** leaves its line
   `open`, or makes it a point of the topic it belongs to; **out** makes it `out of scope`.
   With no hole, one line says so, above the first topic.

```
📄 **Q1** - **The weekly PDF**: it prints the same totals as this screen, and the Ticket does not mention it. In or out?

➡️ In: the two would show different totals.
```

### One topic at a time

A round takes its questions from the frontier of one topic. Take the topics in the order
their answers unblock each other; when one waits on a decision of another, settle that
decision first. What a reply reopens, and the notes of a topic with no question, go in the
next round whatever its topic.

**A topic opens** on the three or four points it will settle, in a line or two above its first
questions: "**The import**: which file it reads, who may run it, what happens to rows already
there." The user adds a topic or a point at any time; you add one as a note.

### A question that cannot be answered yet

A Ticket is split for one reason: the question on the table cannot be answered until a part
is built and seen, by the user, a client or production. It is met on that question, when the
user says they cannot know yet, or when you hold the fact that shows it. Do not look for a
reason to split: stay on the questions. The size of the build is none: one Ticket, however
big.

Try the cheaper ways out first: a prototype that would answer, or an order of the Tasks that
builds the part before what hangs on the answer. When one would do, a note proposes it and
the Ticket stays whole. Otherwise the split is a note, which the user's silence accepts like
any other:

```
> 📝 **4a. Modules 2 to 9 go to a second Ticket, blocked by this one**
> The question: how is module 9 ported?
> Must exist first: the ORM, and module 1 running on it.
> Why no prototype: the ORM has to carry real data.
> Why not the order of the Tasks: eight modules hang on the answer.
```

Once it is accepted, the question and what hangs on it leave the frontier, and their lines
of the Map are marked in the log as moved. **The carved-off Ticket** is filed when this one
is written, at a pause or at the end:

1. `tickets new`, in the Area where its fix lands, with this Ticket's category and origin.
2. In its frontmatter: `triage: needs-grilling`, `blocked_by` this Ticket, and this Ticket's
   priority.
3. In its body: what must be built and seen first, and the lines of the Map that moved, as a
   plain list. Its own `## Map` waits for its own grilling. Last, `## Open decisions`,
   holding the question with its mark.
4. On this Ticket's Map, the lines that moved stay, each `moved to T-<id>`.

Check and commit the two Tickets together.

Two unrelated things in one Ticket, each fine to ship if the other never happens, are not
this case: tell the user, and separate them on their word, as `triage` does.

### Writing the Ticket

The grilling ends in one of two ways, and each rewrites the Ticket by
[`triage`'s Write step](../triage/SKILL.md#triage-a-ticket) (step 4), the body gaining
what the grilling settled where the Ticket lacked it. The Map is written under
`## Map`, in place of the one there, above the section the label requires: above
`## Open decisions` at a pause, above `## Brief` at the end. Then commit the files you wrote
by `STANDARD.md`, "The commit rule".

### Grilled

The frontier is empty, no line of the Map is `open`, and the user has confirmed the shared
understanding.

1. **Spec or no spec, and the priority.** Recommend both, each with its reason, and the
   category when the grilling settled whether to do it. No spec when one Task holds the
   work, within the project's `diff_threshold`; a spec when it takes several. The priority
   and the category go by `triage`'s rules
   ([Triage a Ticket](../triage/SKILL.md#triage-a-ticket), step 3). Done when the user has
   given their word on each.
2. **Write.** Done when no line of `tickets check` names a file you wrote and they are
   committed.
   - **To be built**: label `ready-to-spec` for a spec, `ready-to-implement` for none. Its
     `## Brief` per [`../triage/AGENT-BRIEF.md`](../triage/AGENT-BRIEF.md), its acceptance
     criteria the ones the grilling agreed.
   - **Not to be done**, or **waiting on something only the user has**: the label
     `triage`'s [Which label](../triage/SKILL.md#which-label) gives it, with its section.
3. **End on the next command**, alone on the last line: `/to-spec T-<id>` for
   `ready-to-spec`, `/implement T-<id>` for `ready-to-implement`, and for any other label
   the `Next:` line of `tickets table T-<id>`.

### Paused

The user stops between two sittings, with decisions still on the frontier.

1. **Write** on their word to stop: the label stays `needs-grilling`, and its
   `## Open decisions` holds what is settled, the Ticket's and this sitting's, the log's
   left-out decisions among it, each marked `(agent's call)`. Then one line per decision
   still open: the remaining frontier, the log's open notes included, and the branches
   already seen behind it, each ending on its mark (`STANDARD.md`, "Label"). A point this
   sitting did not reach keeps the mark it had. A hole the user has not ruled
   on is a decision still open. Done when no line of `tickets check` names the Ticket and it
   is committed.
2. **End on the next command**: the `Next:` line of `tickets table T-<id>`.

## With no Tracker

Once the user confirms the shared understanding, propose one next step, so that agreed work
does not stay in the conversation only:

- **One Task, no spec needed**: `/implement`, which builds what the conversation agreed.
- **Several Tasks**: `/to-spec`.
- **Work the user keeps for later**: `/setup-ticket-tracker`, which gives the repo a Tracker
  to file it in.

A grilling the user stops before the frontier is empty ends on the recap, with the
frontier left, and on `/setup-ticket-tracker`: once the repo has a Tracker, `/to-ticket`
files the grilling as a Ticket that `/grill T-<id>` resumes.
