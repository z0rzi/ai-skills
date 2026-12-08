---
name: update-docs
description: End-of-feature documentation check — fix only the docs the work made wrong or incomplete, by rewriting them to describe the current state. Optional scope argument (path or commit range).
---

# Update-Docs — bring the documentation back in line with reality

Run this at the end of a unit of work, alongside the other end-of-feature gates. Its job is
**not** to announce what was built. Its job is to leave the documentation describing the stack
**as it is now**, so that a reader who has never seen this feature is never misled.

Argument (optional): a scope — a path (`/update-docs front`) or a commit range
(`/update-docs master..HEAD`). Arguments given: `$ARGUMENTS`

## 1. Delimit the work being checked

Establish exactly what changed, and nothing more:

- the diff of the unit of work (`git diff --stat` against the given range; run as an End gate,
  against the work's base it is called with, a commit or a range, as
  `~/.claude/skills/setup-ticket-tracker/STANDARD.md` defines it under "The work's base";
  otherwise against the base branch's merge-base), plus the untracked files;
- from it, the list of touched components/modules, and the **facts** the change altered:
  renamed or deleted symbols, changed signatures and types, new or removed config/env vars,
  changed commands, routes, data shapes, units, defaults, file layout, dependencies, workflow
  steps.

A fact is anything a doc could have stated. Internal refactors that change no stated fact
produce no doc change — that is the normal outcome.

## 2. Inventory the documentation surface

List the places documentation actually lives in this project before reading any of it:
`README*`, `docs/`, `CLAUDE.md` / `AGENTS.md` and what they point to, per-component READMEs,
ADRs, API/schema specs (OpenAPI, GraphQL, JSON Schema), `.env.example` and commented config
samples, setup/ops runbooks, and any doc comments that serve as the public contract of a
touched module. Respect any project instruction about where docs live or how to read them.

Then narrow: for each fact from step 1, search the docs for the terms involved (old and new
names, synonyms, in every language the docs use). Only the hits are candidates. Do not read
the whole corpus; do not touch a doc no fact reaches.

## 3. Decide, doc by doc — the only two reasons to edit

For each candidate passage, exactly one verdict:

- **Contradicted** — the passage is now false, stale, or points at something that no longer
  exists. → Rewrite it.
- **Incomplete in a misleading way** — the change introduced a genuinely new, user- or
  developer-facing element whose absence makes the doc wrong by omission: a new concept of the
  domain, a new component or boundary, a new entry point/command/config knob, a new rule
  someone must follow. → Add it, minimally, where it belongs.
- **Unaffected** — the doc still describes reality correctly, even though it does not mention
  the feature. → Leave it **exactly** as it is. This is the majority verdict, and it is a
  success, not an omission.

Tie-breaker: if you cannot name the sentence that is now false, or the reader-question the doc
can no longer answer, there is nothing to edit.

## 4. How to write the edits

- **Describe the present state, never the change.** "Les prix sont affichés TTC."
  Never "auparavant HT, désormais TTC", never "ajout de", "nouveau", "depuis la v2",
  no dates, no feature names, no credit, no history.
- **Replace, don't accumulate.** Rewrite the stale sentence in place; delete what it
  superseded. Never leave the old claim standing next to the new one, and never append a
  section that restates a corrected passage. A doc should come out of this command the same
  size or smaller unless a genuinely new element had to be introduced.
- **Stay in the doc's voice.** Its language, heading structure, terminology, level of detail
  and formatting conventions — you are editing someone else's document, not rewriting it.
- **Use the project's vocabulary**, as its glossary/lexicon defines it.
- **Shortest correct form.** Prefer editing one sentence to rewriting a paragraph, one
  paragraph to restructuring a page. If a passage is wrong because the structure it documents
  no longer exists, say so in the report rather than silently inventing a new structure.
- **Fix what you can verify.** Every statement you write must be checkable against the code
  you just read. No speculation about intent, roadmap or future work.
- **Touch the source, not a link.** If a doc path is a symlink or a generated file, edit its
  real target or its generator; never patch generated output, and never run in-place rewrites
  (`sed -i`) through a path that may be a link.
- **Changelogs are the one additive exception**, and only if the project actually keeps one
  per change (check the history of the file, not its mere existence): there, follow its
  established entry convention.

## 5. Commit

When you edited anything, commit those edits as a commit of their own, so that this check can
run as an End gate and leaves none of its edits uncommitted. Commit the files you edited, in
the repo that holds each one (a separate `docs/` repo has its own), in that repo's commit
style (`git log --oneline`), naming the paths on `git add` and on `git commit` so nothing
else goes in. A file the work itself changed and has not committed yet stays out: your edit
goes in with the build's own commit. Done when `git status` lists none of the files you
edited, those left to the build aside. No edit, no commit.

## 6. Report

Close with a short, factual summary:

- **Commit** — the hash and subject of each commit, or "no edit".
- **Edited** — one line per file: the passage and the fact that made it wrong.
- **Checked, left alone** — the candidate docs the facts reached and why they still hold.
- **Flagged, not fixed** — documentation that is wrong for reasons outside this unit of work,
  or that needs a decision you should not take alone (a page describing a structure that is
  gone, two docs contradicting each other, a doc whose owner is elsewhere). Describe, propose,
  do not act.

## Never

- Add a "what's new", "recent changes", "migration" or release-notes section to a doc that has
  none.
- Document a feature that changes nothing a reader needs to know.
- Mention the feature by name, or narrate the before/after.
- Expand scope into unrelated doc cleanup, reformatting, typo sweeps or restructuring.
- Create a new doc file, unless the change introduced a component/module whose siblings each
  have one — then follow that pattern exactly.

Answer in the language of the conversation.
