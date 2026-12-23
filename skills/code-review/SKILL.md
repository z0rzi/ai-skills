---
name: code-review
description: Review the changes since a commit, branch or merge-base against the repo's coding standards and against the spec, Task or Ticket they came from, when the user wants a branch, a PR or work in progress reviewed.
---

Two-axis review of the diff between `HEAD` and a fixed point the user supplies:

- **Standards**: does the code conform to this repo's documented coding standards?
- **Spec**: does the code faithfully implement the originating spec, Task or Ticket?

Both axes run as **parallel sub-agents** so they don't pollute each other's context, then this skill aggregates their findings.

The spec is found through the Tracker standard, `~/.claude/skills/setup-ticket-tracker/STANDARD.md`: read its Layout for where a Work folder, a Task and a Ticket live.

## Process

### 1. Pin the fixed point

Whatever the user said is the fixed point (a commit SHA, branch name, tag, `main`, `HEAD~5`, etc.). If they didn't specify one, ask for it.

A fixed point given as a range, `<a>..<b>` (a built Ticket's build, from `implement`), is reviewed alone, whatever follows it: the diff command is `git diff <a> <b>`, the commits `git log <a>..<b> --oneline`. Otherwise, capture the diff command once, by what `git status --porcelain` prints:

- **Nothing** (everything is committed): `git diff <fixed-point>...HEAD` (three-dot, so the comparison is against the merge-base).
- **Anything** (uncommitted or untracked changes, as when a skill calls this one before it commits): the review is of the fixed point against the working tree. The diff command is `git diff $(git merge-base <fixed-point> HEAD)`, which covers the commits and the uncommitted changes to tracked files, plus the untracked files (the `??` lines), which the sub-agents read in full.

Also note the list of commits via `git log <fixed-point>..HEAD --oneline`; it may be empty when the work is uncommitted.

Before going further, confirm the fixed point resolves (`git rev-parse <fixed-point>`) and the diff is non-empty. The diff is empty only when the commits and the working tree both are: no output from the diff command and no untracked file. A bad ref or empty diff should fail here, not inside two parallel sub-agents.

### 2. Identify the spec source

Take the first of these that exists:

1. **What the caller named**: a path, a Task address (`<slug>/03`) or a Ticket ID (`T-14`, `T-ivi8`), passed as an argument, or the Ticket or Task the skill that called this one is building.
2. **The Work folder of the current branch.** A Work folder's slug is the name of its work's branch, so the spec is `docs/work/<branch>/spec.md`, with `<branch>` from `git branch --show-current`. A review of one Task's commits reads that Task's file beside the spec.
3. **A Ticket built with no Work folder**: a Ticket ID in the commit messages (`git log <fixed-point>..HEAD`) names `docs/tickets/<area>/T-<id>-<slug>.md`, and its `## Brief` is the spec.
4. **Nothing found**: ask the user where the spec is. If they say there isn't one, the **Spec** sub-agent is skipped and the report says "no spec available".

### 3. Identify the standards sources

Search the repo for every file that documents how code should be written. When `CODING_STANDARDS.md` or `CONTRIBUTING.md` exists, it must be on the list.

On top of whatever the repo documents, the Standards axis always carries the **smell baseline** below: a fixed set of Fowler code smells (_Refactoring_, ch.3) that applies even when a repo documents nothing. Two rules bind it:

- **The repo overrides.** A documented repo standard always wins; where it endorses something the baseline would flag, suppress the smell.
- **Always a judgement call.** Each smell is a labelled heuristic ("possible Feature Envy"), never a hard violation. Like any standard here, skip anything tooling already enforces.

Each smell reads *what it is* → *how to fix*; match it against the diff:

- **Mysterious Name**: a function, variable, or type whose name doesn't reveal what it does or holds. → rename it; if no honest name comes, the design's murky.
- **Duplicated Code**: the same logic shape appears in more than one hunk or file in the change. → extract the shared shape, call it from both.
- **Feature Envy**: a method that reaches into another object's data more than its own. → move the method onto the data it envies.
- **Data Clumps**: the same few fields or params keep travelling together (a type wanting to be born). → bundle them into one type, pass that.
- **Primitive Obsession**: a primitive or string standing in for a domain concept that deserves its own type. → give the concept its own small type.
- **Repeated Switches**: the same `switch`/`if`-cascade on the same type recurs across the change. → replace with polymorphism, or one map both sites share.
- **Shotgun Surgery**: one logical change forces scattered edits across many files in the diff. → gather what changes together into one module.
- **Divergent Change**: one file or module is edited for several unrelated reasons. → split so each module changes for one reason.
- **Speculative Generality**: abstraction, parameters, or hooks added for needs the spec doesn't have. → delete it; inline back until a real need shows.
- **Message Chains**: long `a.b().c().d()` navigation the caller shouldn't depend on. → hide the walk behind one method on the first object.
- **Middle Man**: a class or function that mostly just delegates onward. → cut it, call the real target direct.
- **Refused Bequest**: a subclass or implementer that ignores or overrides most of what it inherits. → drop the inheritance, use composition.

### 4. Spawn both sub-agents in parallel

Issue both sub-agent calls together, in the foreground, and aggregate the reports they return.

**Standards sub-agent prompt** should include:

- The diff command pinned in step 1, the untracked files when it listed any, and the commit list.
- The list of standards-source files you found in step 3, **plus the smell baseline from step 3** pasted in full (the sub-agent has no other access to it).
- The brief: "Report, per file/hunk where relevant, (a) every place the diff violates a documented standard: cite the standard (file + the rule); and (b) any baseline smell you spot: name it and quote the hunk. Distinguish hard violations from judgement calls: documented-standard breaches can be hard, but baseline smells are always judgement calls, and a documented repo standard overrides the baseline. Skip anything tooling enforces. Under 400 words."

**Spec sub-agent prompt** should include:

- The diff command pinned in step 1, the untracked files when it listed any, and the commit list.
- The path of the spec, and of the Task or Ticket under review when there is one.
- The brief: "Report: (a) requirements the spec asked for that are missing or partial; (b) behaviour in the diff that wasn't asked for (scope creep); (c) requirements that look implemented but where the implementation looks wrong. Quote the spec line for each finding. Under 400 words."

If the spec is missing, skip the Spec sub-agent and note this in the final report.

### 5. Aggregate

Present the two reports under `## Standards` and `## Spec` headings, verbatim or lightly cleaned. Do **not** merge or rerank findings, because the two axes are deliberately separate (see _Why two axes_).

End with a one-line summary: total findings per axis, and the worst issue _within each axis_ (if any). Don't pick a single winner across axes: that's the reranking the separation exists to prevent.

## Why two axes

A change can pass one axis and fail the other:

- Code that follows every standard but implements the wrong thing → **Standards pass, Spec fail.**
- Code that does exactly what the spec asked but breaks the project's conventions → **Spec pass, Standards fail.**

Reporting them separately stops one axis from masking the other.
