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

A page in the user's browser draws what the grilling is agreeing on:

- A **Sketch** is a small drawing that comes with one question or note and shows what its answer
  would change, so the user sees the repercussions before they answer. You draw it.
- The **Big picture** is the drawing of everything settled so far, with what is undecided marked
  "?", so the user says "yes, that's it" or "no, not that part" at a glance. Every grilling has
  one. A **drawer**, a fork of you, draws it in the background.

Drawings go on the page through one command:
`~/.claude/skills/sketching/sketch`, written `sketch` below. It checks each drawing before the
page changes, so a drawing it accepts is done. The page is in the folder `sketches/` of the
session's scratch folder.
Before the first round, run `sketch --help`, the reference for the kinds of drawing, and the
`--help` of each of its commands.

## What gets a Sketch

A question or note whose answer changes what happens **over time**, **on a screen** or
**between several parts**. The others, such as a name to choose, stay in text.

"Q4: show me" always gets one, and Q4 stays open.

## What it shows

**The thing in use**, with realistic data, in the language of the grilling. For "the report
rebuilds at night", that is the client who opens the report at 14:05 and finds the old price.

Take the first form that can show it:

1. what the user will have in front of them: a screen, a terminal, a table or chart of real amounts,
   a map. When the answer is a way to calculate, a rule they can try;
2. what happens to someone, hour by hour or step by step: a timeline, a sequence;
3. for a thing with no visible surface, a diagram of its structure: states, a flow, a mind map.

**Emojis** tell the user what each box is before they read it: 👤 the client, 📧 the reminder,
🌙 the night rebuild, 💶 an amount, ⚠️ what goes wrong. Give one to the people, things and events
of every drawing, the Big picture's too, right after any `?` or `+`: `wait[? 📧 Remind]`.

The options of a question are drawn side by side. From three on, each has its steps run from top
to bottom: in a row of wide drawings, the text is too small to read.

## A round

The user reads the questions while you draw, in the same turn.

1. **Clear the last round** when the user's reply arrives, even when no round follows:
   `sketch remove` the Sketches whose question or note it settles, then `sketch round` unless a
   drawer is running.
2. **Send the round** as a message with no tool call: text before one reaches the user only as a
   summary. 👀 open the line of each question or note with a Sketch coming
   (`👀 🔥 **Q4** - ...`, `> 👀 📝 **4a. ...**`). A round that [starts a drawer](#the-big-picture)
   ends on a line that says so, with this name in any language: `👀 **Big picture**: ...`. The Stop
   hook looks for exactly that.
3. **Start the drawer, then draw the Sketches**, each when the Stop hook asks for it, right after
   that message. Draw the Sketches yourself, one `sketch draw` per Bash call, each call after the
   last one has ended. All of them are on the page within one minute: a drawing that is slow to
   write, or still broken after one fix, gives way to a simpler one.
4. **End the turn** on one line: the Sketches are there, or which announced one is not.

The user may answer while you draw. Skip the Sketches their answer makes useless, and remove those
already on the page.

## The Big picture

**Starting the drawer** is one call of the Agent tool, `subagent_type: "fork"`, with the prompt
"You are the drawer of the page in <folder>: read `~/.claude/skills/sketching/DRAWER.md` and
follow it."

- **The first round always starts one**, which draws what the Ticket, the brainstorm or the user's
  request already settled.
- **After that, a round starts one when the last answers changed the Big picture**, and none when
  it still shows what is agreed: each drawer reads the whole conversation again.
- **One runs at a time**, and each is a new fork: an older one knows nothing said since it
  started. When answers that change the Big picture arrive while one is running, the next waits
  for its report, even if the Stop hook asks for it, and starts after a `sketch round`.

**Its report** lists the choices it had to make up. Put each through the grilling's sort as soon
as the report lands: a question or a note goes on the frontier, for the next round, and the rest
is written in the log. Then start the next drawer if one is waiting. The round the user is
answering stays as it is, so a report that lands on its own gets one line from you: the Big
picture is up to date, or still being redrawn.

**The recap waits for the last drawing.** When the frontier is empty while a drawer is running, or
the last answers changed the Big picture, start the drawer that is due, then end the turn on one
line: the recap comes after the drawing. The report wakes you. Sort it, and recap once the
frontier is empty again and no drawer is due. The yes to the recap covers the Big picture too, so
ask for both. A "no" to the Big picture puts that decision back on the frontier, and the Big
picture is redrawn with the new answer before a new recap.

## Back to text

The grilling goes on in text, with no 👀, when:

- the user says "no drawings": for the rest of this grilling, recap included. Stop the running
  drawer, and `sketch remove` everything on the page, the parts of the Big picture too;
- the page cannot be used: `sketch` does not run, fails twice in a row for a reason other than the
  drawing, or says the page could not be opened. Tell the user in one line.

## When the page is deleted

Stop the running drawer with TaskStop, since its next drawing would open a new page. Then run
`sketch delete`, and delete the page's folder, as soon as one of these happens, in this
conversation:

- the Ticket or the spec is written, a paused grilling's Ticket included;
- `/implement` starts.

What the user approved by eye has to be in words in that Ticket, spec or build: nothing else
keeps it.
