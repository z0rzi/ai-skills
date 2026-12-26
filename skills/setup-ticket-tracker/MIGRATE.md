# Migrate an existing tracker

The project already keeps tickets, in a shape of its own. **Discover** that shape, map it to
the standard, settle with the user what the mapping leaves open, and bring it over as one
**proposal**: every change listed, shown to the user once, applied and committed only after
they say yes. Until that yes, only read.

The Worklist repo is the one step 1 of [SKILL.md](SKILL.md) found, or, with no `docs/` yet,
the one its shape question chooses. The migrated files go under `docs/`, whatever repo the old
tracker was in.

## 1. Discover

Read the old tracker whole and write down an inventory. Tally with a throwaway script
whenever there are more files than you would read one by one: the inventory counts, it does
not sample.

- **Where**: every folder and file that holds a ticket, starting from the signs of step 2 of
  SKILL.md, and how many tickets each holds.
- **The unit**: what one ticket is here: a file, a folder of files, a section of a longer
  file, a line of a list.
- **Fields**: every key the tickets carry, in whatever language, and every distinct value of
  each key, with its count. Look in the frontmatter, the headings, the file and folder
  names, the checkboxes and the tags.
- **States**: how this tracker says a ticket is waiting, being worked on, done or given up.
- **Identity**: whether tickets have numbers, dates or only names, and how one refers to
  another.
- **Grouping**: the folders or values the tickets are sorted by.
- **Work under way**: specs, plans and task lists, and the tickets each belongs to.
- **Around it**: the document that describes the tracker; every mention of its paths and
  words in `CLAUDE.md`, `AGENTS.md`, the README and `docs/`; the tests, hooks, scripts and
  saved views that enforce or read its format.

The step is done when every ticket is counted, every key has its full list of values, and
each of the eight lines above has an answer, "none" included.

## 2. Map it to the standard

Read "Ticket", "Work folder" and "Task" in [STANDARD.md](STANDARD.md), then write one rule
per kind of thing the inventory holds. A rule covers every file of its kind: the proposal
states rules, and lists single files only where a rule does not decide.

- **Each ticket** becomes `docs/tickets/<area>/T-<id>-<slug>.md`. It keeps its number, or the ID
  it already has in the standard's form, when no other ticket has it; otherwise it takes a
  number above every one in the inventory, in an order the rule states, oldest first when a
  date is known.
- **Areas**: propose them from the grouping found, or from the product's parts when the old
  tracker has none, and say which Area each group goes to.
- **Each key and each value** goes to a field of the standard with one of its allowed values,
  or to a named place in the Ticket's body, or is dropped, and the rule says which. A value
  the standard has no word for keeps its meaning in the body, in the old tracker's own
  words.
- **The label** follows what the standard requires of it. A ticket that already ends with
  what the two ready labels require is `ready-to-implement` when one Task holds the work,
  `ready-to-spec` when it takes several: an old size or estimate helps to tell, and has no
  field of its own. A big ticket stays one Ticket. A ticket whose next step the old tracker
  does not settle is `needs-triage`: `/quiz-triage` sorts those afterwards. A ticket the old
  tracker holds as an idea set aside for later is settled: it becomes a parked idea, as the
  standard defines it under "Priority and category".
- **Tickets the old tracker holds as done** are left out, since the standard deletes a done
  Ticket and history keeps it. Tickets it holds as given up become `rejected`, with the
  reason found, or "no reason recorded".
- **References** between tickets become plain IDs. A reference to a ticket that is left out
  is removed.
- **Work under way** becomes a Work folder, `docs/work/<slug>/`, with its spec, its plan and
  its Tasks, and `closes` naming the Tickets it belongs to. A spec whose work is finished
  goes to `docs/specs-archives/YYYY-MM-DD-<slug>.md`.
- **The counter an earlier standard left**
  ([the last section](#what-an-earlier-standard-left)) is deleted.
- **The project part** is the one in step 4 of SKILL.md, with the Areas. Questions 2 to 5 of
  step 3 of SKILL.md (End gates, the pre-commit check, squash on close, the shape) wait for
  the grilling below, each with the answer you recommend from what the old tracker enforced,
  the shape with the one SKILL.md proposes.
  What the old tracker's document says of this project alone (a device check, a review
  habit) moves into `## Project extras`; the standard replaces the rest, so that document
  is deleted.
- **Mentions** of the old paths and words: each is repointed to the project part or reworded
  to the standard's words.
- **What enforced the old format**: `tickets check` replaces tests and hook lines, so
  propose deleting them. Name the saved views and scripts that read the old format, and
  propose leaving them to the user.

Then foresee what `tickets check` will say: run the rules dry on the inventory, against
everything STANDARD.md requires of what they write (each file's path and name, its fields and
their allowed values, the label's required last section, the IDs in `blocked_by` and `closes`
that must be open Tickets, each Task's acceptance criterion, the project part). A
transfer script runs dry by writing to a scratch folder outside the repos, which you then read
and delete; a ticket written freely is judged as you read it. Each file a rule would leave out
of conformance is a question, with the fix you recommend.

Where a rule needs a choice only the user can make (a key of theirs the standard has no
place for, tickets that fit no Area), write the question with the answer you recommend.
Write down your judgement calls too: what you drop, and the kinds the Labels round of
step 3 names.

The step is done when every key, every value, every state and every line of "Around it" has
its rule or its question, every file foreseen out of conformance has its question, and every
judgement call is written down.

## 3. Grill what is open

First, before any round, settle what is pending: `git status --short`, and
`git -C docs status --short` when the Worklist repo is separate and already exists. The
migration commit holds the migration alone, so when other changes are pending, ask the user
to commit or stash them themselves, wait, and look again until nothing is pending.

Then call the Skill tool for `grilling`. Its frontier is the questions and the judgement
calls of step 2; a judgement call is put as whether to keep it. They go one group a round, in
this order, a later group waiting even where it hangs off nothing before it, since each
group's answers can change the next one's questions:

1. **Areas**: the Areas, the group each one takes, the tickets that fit no Area.
2. **Keys and values**: the place of each key or value the standard has no word for, and
   what is dropped.
3. **Labels**: the tickets sent to `needs-triage`, the ones left out as done, a `rejected`
   with no recorded reason, a Work folder with no Task left to do.
4. **End gates, the pre-commit check, squash on close and the shape**: questions 2 to 5 of
   step 3 of SKILL.md, offered as it words them.

A group with nothing open is skipped. A question of none of the four (an old test or hook to
delete, a mention to reword, a file foreseen out of conformance) goes in the last round, and
one that an answer opens or reopens in the next round, whatever its group. Each answer amends
the rules of step 2. Before the last round, run the dry run of step 2 again on the amended
rules: each file it now foresees out of conformance is a question of that round. The shared
understanding that grilling waits for is the single yes of step 4 below. The step is done
when nothing is pending and the frontier is empty.

## 4. Show it and ask once

In one message, give the user:

1. the inventory in short: where the tickets are, how many, the keys and values found;
2. the rules of step 2 as the grilling amended them, each with how many files it touches,
   the files no rule decides, and the answers on End gates, the pre-commit check, squash
   on close and the shape;
3. where it lands: the Worklist repo, and what changes outside it, including, with no
   `docs/` yet, what the shape answer creates or edits as step 1 of SKILL.md says;
4. one question: apply all of it and commit it as one commit?

An amendment from the user changes the proposal: run the dry run of step 2 again on the
amended rules, then show the amended parts, with a question for each file it foresees out of
conformance, and ask again. The step is done on an unqualified yes. Anything else, including
silence on part of it, leaves every file untouched.

## 5. Apply and commit

After the yes, nothing more is asked: this step applies, counts, checks and commits. Where it
meets something the proposal did not settle, it **stops**: it commits nothing, tells the user
what it met, and skips the report of step 6.

1. The check of step 3 still shows nothing pending. Otherwise stop, before writing anything.
2. With no `docs/` yet, apply the shape answer first, as step 1 of SKILL.md says. Then move
   the tickets by the rules, as shown and no further, the way the inventory calls for:
   - **tickets that all have one form**: a throwaway transfer script, written outside the
     repos, run once and deleted;
   - **tickets written freely**, where each one has to be read to be mapped: sub-agents, each
     given a batch of files, the rules word for word and the path of STANDARD.md. They write
     the Tickets and leave the commit to you;
   - both, when the tracker is a mix: the script first, sub-agents for what it could not
     place.
3. Make the other changes of the proposal: the project part, the Area folders with a
   `.gitkeep` in each one left empty, the pre-commit check when accepted (step
   4 of SKILL.md), the mentions, the deletions.
4. Count: every ticket of the inventory is at its new path, or is one the proposal left out.
5. Run `tickets check`. A line that a rule the user saw settles is fixed by that rule. Any
   other line was not foreseen: stop, naming the line and the rule that missed it, and tell
   the user the migration's changes are in the tree, uncommitted, theirs to fix or discard.
6. Commit the migration as one commit in the Worklist repo, the way the standard's
   ["The commit rule"](STANDARD.md#the-commit-rule) commits there. When the Worklist repo is
   the project's repo, the commit holds everything the migration touched, the old tracker's
   files and the mentions included: the one exception to that rule's "Worklist files only",
   so that one `git revert` restores the old tracker whole. When it is separate, the commit
   holds what is under `docs/`, and what the migration changed in the project's repo stays
   uncommitted, for the user.

The step is done when the count of item 4 holds, `tickets check` prints nothing and exits 0,
and `git -C docs status --short` shows nothing of the migration left to commit; or when it
stopped.

## 6. Report

Tell the user:

- the commit and the repo it is in, and that `git revert` of it restores what that repo held
  of the old tracker;
- what is left uncommitted in the project's repo, when the Worklist repo is separate;
- the Tickets now at `needs-triage`, and that `/quiz-triage` is next for them;
- that End gates, `squash_on_close` and the numbers are edited by hand in the project
  part's frontmatter;
- that new Tickets are filed with `tickets new`, giving the script's full path.

## What an earlier standard left

**The `size` field** in the Tickets' frontmatter. While one Ticket holds it, `tickets check`
exits 2 naming `tickets upgrade`, and so does every other command. Tell the user to run
`tickets upgrade` (`tickets upgrade --help`: what it changes), giving the script's full path,
or offer to run it. Exit 1 names Tickets to repair before running it again. Once it exits 0,
show the counts each run printed and commit the Tickets changed as one commit, by the
standard's ["The commit rule"](STANDARD.md#the-commit-rule).
Declined: stop, since nothing else runs in that Tracker.

**`docs/tickets/.next-id`**, the counter Ticket IDs came from before `tickets new` drew them:
delete it, nothing reads it. A migration deletes it with the rest of its proposal. In a
project already set up, offer to delete it, and on a yes commit that deletion alone, by the
commit rule.

With neither, there is nothing to do.
