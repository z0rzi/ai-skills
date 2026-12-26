---
name: scan-tickets
description: Scan the project's whole Worklist for Tickets and Tasks that duplicate, collide with, or fold into one subject. Use when a Ticket is about to be worked or looked into, and before a new Ticket is filed or pitched. Argument, the subject (a Ticket ID or a pitch).
---

# Scan tickets

You search the whole Worklist for one **subject** with the `tickets` script, read what it
prints, and put the overlaps to the user before the subject's work starts. The subject is
either a Ticket about to be worked or a pitch about to be filed (a finding, an idea, a
proposed Ticket).

Subject given: `$ARGUMENTS`. If empty, it is the Ticket or pitch under discussion; ask when
neither is clear.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used here
(Ticket, Task, Area, Work folder, Worklist, label). The script is
`~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below. The project part is
`docs/agents/ticket-tracker.md`.

## Steps

1. **Keywords.** Read the subject Ticket in full, or the pitch. Its keywords are its own
   distinctive words, their synonyms, and every file, function, command and skill it names;
   a word every Ticket holds (an Area, a label) tells nothing. Done when everything the
   subject names is a keyword.
2. **Search.** Run `tickets search <keyword>...`, one quoted argument per phrase
   (`tickets search --help`), and read every file it prints. A rejected Ticket counts: a
   request that comes back is a duplicate of the one rejected. Also read what the project
   part's body names, and for a candidate collision the archived spec or ADR it would
   break. On exit 2, pass its message on; when it says there is no project part, the repo
   has no Tracker: name `/setup-ticket-tracker`, ask where the tickets are kept, and read
   those. A project skill of the same name wins over this command. Done when every file
   it printed is read.
3. **Put the overlaps to the user** at the top of your reply, before what the subject needs,
   under one line: `scan: <keywords>, <m> of <n> files matched`, `<m>` 0 when none did.
   Then bucket by bucket, an empty one reading `none`, each hit as its ID or Task address,
   title and the overlap in one line with its evidence (the shared `file:line`, or the
   ruling quoted). A shared Area or label alone is no hit. A clean scan is the first line
   alone, ending on `: no overlap`. The user rules on each hit; until they do, the
   subject's scope is the subject alone.
4. **Record each ruling** in the files, as the standard records that relation:
   - **A Ticket ruled out** (the same as another, or folded into one that no Work folder
     builds yet) is `rejected` in place: it keeps its file and its Area, its label becomes
     `rejected`, and it ends on `## Rejected` with one line: the Ticket that takes over, the
     user's ruling and the date. The Ticket that takes over gains what moved: the evidence,
     the acceptance criteria. Take the rejected ID out of every `blocked_by` and
     every spec's `closes` that names it.
   - **A Ticket folded into work under way** is added to `closes` in that Work folder's
     `spec.md`, and stays open until that work's Close-out.
   - **An order between two** becomes a `blocked_by` entry.
   - **A collision** is settled in the Ticket or spec whose plan changes, as a dated note placed
     above a Ticket's required last section, and above its `## Map` when it has one.
   - **A pitch ruled same** is not filed: the existing Ticket gains its new evidence. When
     that Ticket is `rejected`, give the user its `## Rejected` line first: reopening it is
     their call.
   - **A built Ticket** (`STANDARD.md`, "Label") is written by no ruling. A Ticket ruled
     the same as it is rejected as the standard says there; a pitch ruled the same is not
     filed, its evidence given to the user. Any ruling that would change the built Ticket
     itself (rejecting it, folding it into a spec's `closes`, criteria for its Brief, a
     note) is not written: give the user its row, as the standard says.

   Then commit the files you wrote by `STANDARD.md`, "The commit rule". Done when every
   ruling a built Ticket does not stop is in a file, no line of `tickets check` names one
   of them and they are committed.

## The buckets

- **Same**: the subject is that Ticket, its defect class, an idea already parked, or a request
  already rejected.
- **Collides**: the two pull opposite ways. One reverses a ruling the other records, answers an
  open question the other way, breaks a spec decision or an ADR, or both rewrite the same code
  toward different ends.
- **Folds in**: it closes for little extra because its fix lands in the code the subject already
  changes: the same file, function or layer, cited in both. The report gives the extra cost in a
  line and the shared citation.
- **Already linked**: a relation the files already record (a `blocked_by` entry, a `from`, a
  spec's `closes`). Listed so it is not mistaken for news.
