---
name: full-review
description: Full-codebase health review (not branch-scoped) → structured markdown report with ranked refactor backlog. Optional area argument.
disable-model-invocation: true
---

# Full Review — whole-codebase health review

Runs an impartial review of the **entire codebase** as it is today, against the project's own
declared standards, and writes a structured report file with a ranked refactor backlog. Not to
be confused with `/code-review`, which reviews only the current unit of work.

Argument (optional): an area to scope the run to, e.g. `/full-review front` or
`/full-review src/map`. Arguments given: `$ARGUMENTS`

## 1. Dispatch the agent

Launch the `full-review` agent (Agent tool, `subagent_type: "full-review"`) with a prompt
containing:

- the project root and the branch/commit being reviewed (`git rev-parse --abbrev-ref HEAD`,
  `git rev-parse --short HEAD`);
- the area to scope to, if `$ARGUMENTS` is non-empty; otherwise "whole codebase";
- any context the user gave in this session that the agent cannot see in files (e.g. a
  migration in progress, an area known to be under rewrite) — short and factual.

The agent chooses the report's location and language to fit the project, reads the previous
report if one exists, and writes the file itself. Do **not** review in parallel; wait.

## 2. Relay

Report to the user: the path of the written report, the verdict, the health dashboard, and the
top three backlog items, as returned by the agent. Point out anything in the backlog that
conflicts with work in progress in this session.

## 3. Do not fix

This command produces a report, not changes. Do not apply any finding. A backlog item the
user wants acted on goes through step 4; in a repo with no Tracker it is a new unit of work:
dedicated branch, then the project's end-of-work checks when done.

The report file is left uncommitted; committing it is the user's decision.

## 4. Offer to file the items

End on a choice: offer the report's refactor backlog by
[`to-ticket`'s Items for several repos](../to-ticket/SKILL.md#items-for-several-repos), each
item's subject being what is wrong, the findings it resolves with their `file:line`, the
proposed fix and its cost.
