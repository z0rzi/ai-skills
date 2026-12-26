---
name: sketching
description: Draw what a grilling is deciding, on a page in the user's browser. Loaded by `/grill` only.
user-invocable: false
hooks:
  Stop:
    - hooks:
        - type: command
          command: ~/.claude/skills/sketching/draw-sketches
---

A page in the user's browser holds the **Big picture**: the model of what is being built that
you and the user are settling, with what is still open, written as a document read from the top.
The questions live in the terminal; the page draws what they decide, so that a glance says "yes,
that's what I had in mind" or "no, wait". The user turns to it when a question still reads
"wait, what?" after several readings, and at the recap. Every grilling has one. A **drawer**, a
fork of you, draws it in the background.

- The **story**, at the top: one line per decision, worded as a note's headline, naming the
  section its decision shows in. A decision with nothing to draw has a line and no section.
- Below it, numbered **sections**, one per subject of what is being built (the estimate, the
  display, the history source), every decision taken about it drawn inside, in the form that
  suits it: pseudo-code with ❓ holes where it is open, a table of realistic data, a chart, a
  terminal, a mockup made for this grilling.
- A question being asked is drawn in its subject's section: as a ❓ hole, or as one panel per
  option when the options differ by a whole shape. Its Q number shows by the section's title and
  on its decision's story line.
- 🤖 marks every line the AI decided; the user's own decisions carry no mark. A section drawn
  since the last round says "changed", or "new".
- Lines are numbered `<section>.<line>`, so the user answers "3.2 no" in the terminal.

Drawings go on the page through one command: `~/.claude/skills/sketching/sketch`, written
`sketch` below. It checks each drawing before the page changes, so a drawing it accepts is done.
The page is in the folder `sketches/` of the session's scratch folder. The drawer draws; you run
`sketch round`, `sketch remove` and `sketch delete`, whose `--help` says how.

## A round

The user reads the questions while the drawer draws, in the same turn.

1. **Clear the last round** when the user's reply arrives, even when no round follows:
   `sketch round`, unless a drawer is running. A reply that answers nothing, such as a
   request to see a question drawn, leaves the round as it is: when it starts a drawer, your
   message is the one line `👀 **Big picture**: ...`.
2. **Send the round** as a message with no tool call: text before one reaches the user only as a
   summary. A round that [starts a drawer](#the-drawer) ends on a line that says what it will
   redraw, with this name in any language: `👀 **Big picture**: ...`. This is the round's only
   line about drawings, and the Stop hook looks for exactly that.
3. **Start the drawer** when the Stop hook asks for it, then end the turn on one line: the Big
   picture is being redrawn.

## The drawer

**Starting the drawer** is one call of the Agent tool, `subagent_type: "fork"`, with the prompt
"You are the drawer of the page in <folder>: read `~/.claude/skills/sketching/DRAWER.md` and
follow it."

- **The first round of questions always starts one**, which draws what the Ticket, the brainstorm
  or the user's request already settled, the open decisions as holes. On a Ticket, that is
  the first round on a topic: the in-or-out questions the grilling opens on go out before it,
  with no 👀 line, no drawer, and no page to clear after them.
- **After that, a round starts one when one of its questions has something a drawing can show**:
  a rule, a calculation, a screen, a flow between parts, for each such question to take its place
  in its subject's section; **or when the last answers changed the Big picture** or asked to see
  something drawn. Each drawer reads the whole conversation again.
- **One runs at a time**, and each is a new fork: an older one knows nothing said since it
  started. When a drawer is due while one is running, it waits for that one's report, even if the
  Stop hook asks for it, and starts after a `sketch round`.

**Its report** lists the choices it had to make up. Put each through the grilling's sort as soon
as the report lands: a question or a note goes on the frontier, for the next round, and the rest
is written in the log; the next drawer shows the notes and the logged ones as 🤖 lines. Then
start the next drawer if one is waiting. The round the user is answering stays as it is, so a
report that lands on its own gets one line from you: the Big picture is up to date, or still
being redrawn.

## The recap

**The recap goes out as soon as the frontier is empty**, even while a drawer is running. Send it as
a round is sent, ending on the `👀 **Big picture**` line when the last answers changed the Big
picture, that line naming the sections still to redraw. The page shows each section the drawer
has started on as "being redrawn", so the user does not take it as final.

**A report that lands after the recap** is sorted as usual. When the sort turns a choice the
drawer made up into a question or a note, the recap no longer stands: unlike a round, it does not
stay as it is. Ask that question or note in a round at once, and give the recap again once it is
answered. A choice the sort writes in the log goes to the user in one line, as a left-out decision
added to the recap.

**The recap in the terminal stays complete**, as `grilling` writes it, every left-out decision
of the log included, though the page shows them as 🤖 lines: the recap is what stays in the
conversation and in your context. One yes covers the recap and the page, so ask for both. A "no"
to a line of the page puts that decision back on the frontier, as a "no" to a line of the recap
does.

## Back to text

The grilling goes on in text, with no 👀, when:

- the user says "no drawings": for the rest of this grilling, recap included. Stop the running
  drawer, and `sketch remove` everything on the page, the story and each section;
- the page cannot be used: `sketch` does not run, fails twice in a row for a reason other than the
  drawing, or says the page could not be opened. Tell the user in one line.

## When the page is deleted

The page goes as soon as one of these happens, in this conversation:

- the Ticket or the spec is written, a paused grilling's Ticket included;
- `/implement` starts.

What the user approved by eye has to be in words in that Ticket, spec or build: nothing else
keeps it. So, in this order:

1. **Stop the running drawer** with TaskStop, since its next drawing would open a new page.
2. **Copy the Big picture** from the drawer's files in the page's folder, `story.txt` and
   `<N> <title>.txt` for section N, into what is written, under `### Big picture`: the Ticket's
   `## Brief`, or the spec. A paused grilling's Ticket takes it as `## Big picture`, just above
   its `## Open decisions`. Copy the story as a list, its Q numbers left out and each of its
   headings in bold: a line that starts with `## ` would end the Ticket's last section. Copy each
   section's `code` drawings as they are, in a fenced block under the first story line that names
   it, or under its own title when no line names it. Describe each mockup in words: what is
   decided on it, and what is open. When `/implement` starts with nothing written, the same goes
   in your message before it.
3. **Delete the page**: `sketch delete`, then the page's folder.
