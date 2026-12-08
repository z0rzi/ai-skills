---
name: triage
description: "Triage one Ticket to the Tracker standard: check its claim against the code, investigate when nobody understands it, set its label, size and priority, and write the section its label requires."
argument-hint: "[T-<n>]"
disable-model-invocation: true
---

# Triage

Move one Ticket to the label that names its next step, with the section that label requires.
The output is **Ticket edits only**: settling open decisions and building the change are
other sessions' jobs.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used
here (Ticket, Tracker, Area, Work folder), the Ticket's fields, the sizes and what each
label means. The script is `~/.claude/skills/setup-ticket-tracker/tickets`, written
`tickets` below. When the repo has no `docs/agents/ticket-tracker.md`, tell the user to run
`/setup-ticket-tracker`, and stop.

**After every write to a Ticket, commit the files you wrote** by `STANDARD.md`, "The commit
rule". A write is done when no line of `tickets check` names one of them and they are
committed.

## What was asked

- **A Ticket ID** (`/triage T-14`): a **built Ticket** goes back to the user as
  `STANDARD.md` says under "Label". When its label is `needs-investigation`, follow
  [Investigation](#investigation). Otherwise follow [Triage a Ticket](#triage-a-ticket).
- **Nothing**: run `tickets table`, show the rows labelled `needs-triage` and
  `needs-investigation`, and let the user pick one. For the whole Tracker in one sitting,
  point to `/quiz-triage`.
- **A priority given outright**, with no label ("T-14 goes down to `next`"): set `priority`
  in the frontmatter, check and commit as above, and stop. The rest of the Ticket stays as
  it is.
- **A label given outright** ("move T-14 to `needs-human`"): trust the user and go straight
  to step 4. Ask only for what that step still lacks: the content of the label's section,
  a size, a priority. One limit holds even on the user's word: a Ticket of size L goes to
  [An L Ticket](#an-l-ticket).

## Which label

| Label | Give it when |
| --- | --- |
| `needs-triage` | it has not been looked at |
| `needs-investigation` | nobody knows yet what is wrong or where |
| `needs-human` | the next step is something only the user has or can do |
| `needs-grilling` | what is wrong or wanted is clear, how to do it is undecided |
| `ready-to-implement` | an agent can build it without asking, and its size is S or M |
| `rejected` | it will not be done |

What to write in the label's section, which replaces the previous label's section:

- `## Waiting on` (`needs-human`): each thing only the user can provide or do, specific
  enough to act on ("the log of a failed sync from the phone", in place of "more
  information").
- `## Open decisions` (`needs-grilling`): what is already settled, then one line per
  decision still open, so the session with the user starts where this one stopped, each
  ending on its mark (`STANDARD.md`, "Label").
- `## Brief` (`ready-to-implement`): the template in [AGENT-BRIEF.md](AGENT-BRIEF.md). It
  holds the acceptance criteria.
- `## Rejected` (`rejected`): one line of reason. Already done: say where it lives.
  Duplicate: name the Ticket it repeats. Works as intended: say what the code does and why.
  Declined: the user's reason.

A rejected Ticket stays in place, in its Area folder, with its reason. Take its ID out of
every `blocked_by` and every spec's `closes` that names it.

## Triage a Ticket

1. **Gather.** Read the Ticket and whatever it names in `from` and `blocked_by`. Read the
   code it is about, with the project's glossary and the ADRs of that area. Then two
   searches, each reported with where you looked:
   - **already done**: the behaviour asked for, searched by domain concept as well as by
     the Ticket's wording;
   - **already filed**: every other Ticket of the Tracker, rejected ones included, for the
     same request, a blocker or a contradiction.

   Done when both searches have an answer.

2. **Check the claim.** For a bug, reproduce it from the Ticket's steps. For anything else,
   check that what the Ticket says about the code is true today. Done when the claim has
   one of three results: confirmed (with the code path), refuted (what happened instead),
   undecidable (what is missing).

3. **Recommend, then wait.** Give the user, in a few lines: the result of step 2 and of the
   two searches, then the category, size, priority and label you recommend, each with its
   reason. Done when the user has given their word on all four.
   - **Size**: an L Ticket goes to [An L Ticket](#an-l-ticket) and is never
     `ready-to-implement`.
   - **Priority** is set at every triage, whatever the label: `now`, `next` or `later`.
     Before adding one at `now`, read the Warnings of `tickets table` and tell the user
     when the soft cap is reached.
   - **Category** `idea`: its priority defaults to `later`, and its label names what the
     decision to do it waits on, like any Ticket's. Once the user decides to do it, its
     category becomes `enhancement`.

4. **Write.** In the frontmatter: `triage`, `size`, `priority`, and `category` when it
   changed. In the body: what steps 1 and 2 found, where the Ticket lacked it. Then the
   label's section, last. Done when no line of `tickets check` names a file you wrote and
   the Ticket is committed.

## Investigation

A `needs-investigation` Ticket is one nobody understands yet. Here triage does the digging
itself and moves the label on what it finds, with no word needed from the user except to
reject. The Ticket leaves with a cause, or with everything that was tried.

1. **Reproduce.** Follow the Ticket's steps, or build the shortest ones that show the
   problem. Done when you hold the exact commands and their output, whether the problem
   showed or not.
2. **Check the claim against the code.** Trace the path the Ticket describes. Done when
   each thing the Ticket claims is marked true or false against the code.
3. **A hard bug**: it does not reproduce on demand, or the trace does not explain it. Call
   the Skill tool for `diagnosing-bugs` and run its loop. Done when it names a cause, or
   when each of its hypotheses is ruled out with the evidence. Stop at the cause: the fix
   belongs to whoever builds the Ticket.
4. **Write the findings into the Ticket**, dated, in the body under what was already there:
   how to reproduce it, the cause with its code path (by type and function name), what was
   ruled out, what is still unknown.
5. **Move the label**, on what the findings say. Whatever the label, set the size when it
   is now known and the priority:
   - the cause is known and the fix is one clear thing: `ready-to-implement`, with
     `## Brief`;
   - the cause is known and the fix is a choice between designs: `needs-grilling`;
   - the next step needs a device, an account or an answer only the user has:
     `needs-human`;
   - nothing is wrong, or it is already fixed: tell the user and reject it on their word;
   - still not understood: the label stays, and the findings say where the next dig starts.

   Done when no line of `tickets check` names a file you wrote and the Ticket is committed.

## An L Ticket

An L Ticket is not yet one coherent piece of work, so it cannot be ready. Two ways out:

- **Split it**, when the pieces can already be named and each is S or M. Propose the pieces
  to the user. On their word, the Ticket keeps its ID and is rewritten as the piece closest
  to its title; each other piece is filed with `tickets new` in the Area where its fix
  lands, with the original's category and origin, and names the original in `from`. Put
  the order between them in `blocked_by`. Check and commit the rewritten Ticket and the new
  pieces together, with the counter. Then triage each piece.
- **Send it to grilling**, when the pieces cannot be named yet: `needs-grilling`, size L
  kept, and `## Open decisions` listing what must be settled before it can be cut.

Done when the Ticket is S or M, or `needs-grilling`.
