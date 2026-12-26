# The Tracker standard

How every project keeps its Tickets and its work in progress, as markdown files under `docs/`.
This document is the single copy: a project refers to it and never copies it. A project adds
only its own part, `docs/agents/ticket-tracker.md`.

The `tickets` script beside this document files Tickets, checks everything below, prints the
state of the Worklist and performs the Close-out. After writing or editing a Ticket, a spec or
a Task, run `tickets check`, fix what it reports, and commit the files by
[the commit rule](#the-commit-rule).

## Words

- **Ticket**: something that waits to be dealt with: a bug, a wish, an idea, a question. It is
  one coherent piece that can be decided in one go, and stays in the Tracker until it is done
  or rejected.
- **Task**: one unit of work an agent builds, cut from a spec. It belongs to a Work folder and
  never enters the Tracker.
- **Map**: the list of a feature's aspects, each with its state, that a grilling keeps so that
  none is skipped.
- **Area**: a stable part of the product that Tickets are filed under.
- **Tracker**: all the Tickets of a project.
- **Work folder**: the spec, plan and Tasks of one piece of work, kept together while that work
  is unfinished. Work with no Tasks may keep free-form files there instead.
- **Worklist**: the Tracker plus every Work folder.
- **Worklist repo**: the git repo that holds the Worklist. Usually the project's own repo,
  sometimes another one.
- **Close-out**: the step that ends a piece of work once the user has approved it.
- **End gate**: a check the project requires on finished work before the user is asked to
  approve it.

## Layout

```
docs/
  agents/ticket-tracker.md           the project part
  tickets/
    <area>/T-<id>-<slug>.md          one Ticket
  work/
    <slug>/                          one Work folder
      spec.md
      plan.md
      NN-<slug>.md                   one Task
  specs-archives/
    YYYY-MM-DD-<slug>.md             the spec of work that was closed or abandoned
  brainstorms/
    YYYY-MM-DD-<slug>.md             a brainstorm's wrap-up, filed as one Ticket per feature
```

- A Ticket is filed under one Area and never moves when its state changes. A Ticket touching
  two Areas goes where its fix lands.
- A Work folder's name has no date. Its slug is also the name of the work's branch and the
  start of a Task's address: `<slug>/03`. The date is in the spec's frontmatter.
- A Work folder exists only while its work is unfinished.
- A brainstorm's wrap-up is kept once its Tickets are done: they name it in `from`, and its
  Dropped ideas, with their reasons, catch the same ideas coming back.

## The Worklist repo

The Worklist repo is the git repo that holds `docs/` once links are resolved. It is detected,
never configured, and the layout under `docs/` is the same in every shape:

- `docs/` is a tracked folder of the project's repo: the Worklist repo is the project's repo;
- `docs/` is the root of its own repo, which the project's repo ignores;
- `docs` is a link to a folder of another repo, its root or a subfolder of a bigger one.

A `docs/` that the repo around it ignores, or that no repo holds, has no Worklist repo: put
`docs/` under git. Until then `tickets close` refuses, since history is what keeps the files
it deletes.

The Worklist repo answers for Tickets, specs and Tasks: whether a Ticket is stale, whether a
file is committed. The project's repo answers for branches, worktrees and the diff. "The
work's branch" is a branch of the project's repo.

The two are **separate repos** when these print different folders, from the project's root:

```
git rev-parse --show-toplevel            # the project's repo
git -C docs rev-parse --show-toplevel    # the Worklist repo
```

A separate Worklist repo stays on the branch it has checked out: a skill commits there, and
creates no branch, switches to none and adds no worktree in it.

### The commit rule

A skill that writes a file under `docs/tickets/`, `docs/work/` or `docs/brainstorms/`, or
that runs `tickets close`, commits what it wrote itself, so that no Worklist file waits
uncommitted for a later skill.

1. Run `tickets check` and fix what it reports about the files you wrote. Lines about other
   files were there before: pass them on to the user as they are.
2. Commit those files, and only them, in the Worklist repo, on the branch checked out there.
   From the project's root, git run inside `docs/` reaches the Worklist repo in every shape,
   with paths written from `docs/`:

   ```
   git -C docs add -- tickets/map/T-49-hydration.md
   git -C docs commit -m "<subject>" -- tickets/map/T-49-hydration.md
   ```

   Naming the paths on both lines keeps everything else out of the commit, staged or not. A
   file `tickets close` deleted is named at the path it had, and a file it moved at both
   paths, the old and the new.

- **One commit per write.** Each write that passes `tickets check` is committed before the
  next one starts: one Ticket triaged, one round of a quiz, one spec written, the Tasks of
  one cut, one status.
- **Worklist files only.** The commit holds no code, in a single-repo project too: there it
  is its own commit on the checked-out branch.
- **The subject** follows the commit style of the Worklist repo (`git -C docs log --oneline`)
  and names the Ticket or the Work folder. The script never reads a commit message, so any
  of these commits can be squashed later.
- **The script never commits.** A Ticket filed with a hand-run `tickets new` stays
  uncommitted, and `tickets table` lists it under Unfinished work, until a skill writes that
  Ticket or the user commits it.
- **No Worklist repo**: git answers that `docs/` is in no repo, or that it is ignored. Leave
  the files as written and tell the user to put `docs/` under git.

## The project part

`docs/agents/ticket-tracker.md`. The script reads its frontmatter; its body holds the project's
extras in prose (for example device checks).

```markdown
---
areas: [map, recording, settings]   # required, the Area folders under docs/tickets/
end_gates: [code-review]            # optional, the project's End gates
soft_cap: 5                         # optional, how many Tickets may sit at priority `now`
stale_days: 90                      # optional, days without a commit before a Ticket is stale
diff_threshold: 8                   # optional, files (tests and docs aside) before /implement stops
squash_on_close: true               # optional, true or false: one commit per piece of work
---
```

The three numbers and `squash_on_close` default to the values shown. With `squash_on_close`,
the work's branch is squashed into one commit after the Close-out ([Squash](#squash)). A list
is written `[a, b]`, or one `- item` per line under the key.

## Ticket

```markdown
---
category: bug            # bug | enhancement | refactor | docs | tests | idea
triage: needs-triage     # never empty
priority:                # now | next | later, empty until triaged
origin: agent            # owner | agent
filed: 2026-11-02
from: last-camera        # optional: the spec, Ticket or brainstorm file it follows from
blocked_by: []           # Ticket IDs
---
# T-49: a preference change before a failed hydration overwrites the stored preferences
```

No other field is allowed. `category`, `triage`, `origin` and `filed` are never empty.

### ID

- The ID is `T-` then a key, in the file name and in the title. The key is a whole number
  (`T-49`), or a word of one to four lower-case letters then one or two digits, the first not
  a zero (`T-ivi8`). The two forms mix freely, in `blocked_by` and `closes` too.
- `tickets new` draws a new Ticket's ID at random, in the word form, so a branch or a clone
  files Tickets without knowing what the others filed. The word has one of four shapes, V a
  vowel (`a e i o u`) and C a consonant (any other letter but `q`, `w`, `y`, `h` and `x`):
  VCV, the consonant maybe doubled (`ota`, `otta`); CVC, the vowel maybe doubled (`bal`,
  `baal`); CVCV, maybe opening on an `h` (`tolu`, `helo`); VCVC (`epic`). No rude word is
  drawn. Every word is as likely, so two checkouts that each file three Tickets unseen share an
  ID about 1 time in 182,000, and 1 time in 4,100 when they each file twenty.
- An ID is unique among the Ticket files, rejected Tickets included. The ID of a closed Ticket
  may come back, so one met in an old commit or an archived spec can be another Ticket's.
- **Two files under one ID** can still meet, at a merge or a pull. `tickets check` reports them,
  `table`, `guard`, `close` and `search` open on a warning naming both, and a command given that
  ID refuses to act on it. Rename one of the two by hand (file name, title, mentions) to an
  ID no Ticket has.
- Files and commit messages refer to a Ticket by its plain ID, in full (`T-49`, `T-ivi8`),
  never by file name or wikilink. Typed in a command, the case and the `T-` are optional:
  `ivi8` is `T-ivi8`.

### Label

`triage` holds the label, which names the Ticket's next step. A new Ticket is `needs-triage`.

| Label | Meaning | Required last section |
| --- | --- | --- |
| `needs-triage` | not looked at yet | |
| `needs-investigation` | the problem is not understood: an agent must dig first | |
| `needs-human` | blocked on something only the user can provide or do | `## Waiting on` |
| `needs-grilling` | the how is undecided: a session with the user is next | `## Open decisions` |
| `ready-to-implement` | all the information is there, and it is built with no spec | `## Brief`, with an acceptance-criteria checklist |
| `ready-to-spec` | all the information is there, and its spec is written next | `## Brief`, with an acceptance-criteria checklist |
| `rejected` | will not be done | `## Rejected`, one line of reason |

The required section is the last `## ` section of the file and is not empty. An acceptance
criterion is a checklist line, `- [ ] ...`.

In `## Open decisions`, each decision still open is one line ending on a colon and its
**mark**, word for word:

```
- <point>: *worth more brainstorming*
- <point>: *fine for grilling*
```

The first when its answer could still reshape the approach, the second for a precise
decision inside it. The marks choose the Ticket's next session, `/brainstorm` or
`/grill` (`tickets table --help`, the ladder).

A Ticket may hold one `## Map` section, its [Map](#words): numbered lines, each ending, after
a colon, on its state, word for word:

```
## Map

1. Which languages, and the default one: decided
2. Text coming from the backend: open
3. Right-to-left layout: out of scope
4. Existing data to migrate: not applicable, because no text is stored yet
5. How translators get new strings: moved to T-52
```

| State | The aspect |
| --- | --- |
| `open` | still has something to decide |
| `decided` | is settled |
| `out of scope` | is left out of this work |
| `not applicable, because <reason>` | does not arise here |
| `moved to T-<id>` | is handled in that Ticket |

The Map sits above the label's required section, which stays last: above
`## Open decisions`, then above `## Brief`. A `ready-to-spec` or `ready-to-implement`
Ticket has no line `open`. A Ticket with no Map is valid under any label.

A **built Ticket** is a Ticket `/implement` or `/implement-tickets` built and
reported, awaiting the user's approval: label `needs-human`, its `## Brief` kept, and its
`## Waiting on`, last, holding the **approval line**:

```
Approval of the build: <first>..<last> on <branch>
```

`<first>` and `<last>` are the first and the last commit of the build, `<branch>` the
project's branch they are on.

Only `/implement` writes a built Ticket, or `/implement-tickets` for each Ticket of its batch,
save a priority the user gives it outright. Any other skill given one leaves its file
untouched and gives the user its row from `tickets table T-<id>`: built, it awaits their
approval, and its Next, `/implement T-<id>`, takes that approval or a rejection of the build.
A Ticket found to repeat it is rejected naming it, and nothing of that Ticket moves into the
built one, whose Brief stays the one built.

### Priority and category

- `priority` ranks every Ticket on one scale, whatever its category. `now` is capped by the
  project's soft cap.
- `tickets table` lists the Tickets by priority (`now`, `next`, `later`, none), then by `filed`,
  oldest first, then by ID, numbers in their order before words in alphabetical order.
- An `idea` is a Ticket where whether to do it is undecided. It defaults to `later`. Promoting
  it changes its category to `enhancement`. A **parked idea** is one the user has already
  set aside: category `idea`, priority `later`, label `needs-human`, its `## Waiting on`
  naming the user's decision to do it. It is triaged, so it does not count as untriaged.

### Open, in progress, done, rejected

- A Ticket is open when its file exists and its label is not `rejected`.
- A Ticket is in progress when a spec in a Work folder names it in `closes`. Nothing is
  written in the Ticket.
- A done Ticket is deleted at the Close-out. The Worklist repo's history is the archive.
- A rejected Ticket stays in its Area folder, so the same request coming back is caught as a
  duplicate.
- Every ID in a Ticket's `blocked_by` and in a spec's `closes` is an open Ticket, named once.
  `tickets close` takes a closed Ticket out of both. When you reject a Ticket, take its ID
  out of both by hand.

## Work folder

Work may start with no Ticket behind it.

A spec is required only for work that has Tasks, since Tasks are cut from it. A Work folder
with no spec and no Task holds free-form files (the notes of a full check, say): it conforms,
and no skill of the ladder takes it up.

`spec.md` frontmatter:

```markdown
---
date: 2026-11-20
closes: [T-14, T-22]     # the open Tickets this work closes, possibly empty
---
```

A Ticket folded in during the work is added to `closes`. `plan.md` is free-form, save one
section: `## User checks`, the checks of the work only the user can do (on a device, with
their account, by eye), one list for the whole Work folder, each written as what the user
does and what they should see. Nothing waits on it: the user's approval covers it.

A bug found during the work is filed as a Ticket. It becomes a Task of the current Work folder
only when the user says to handle it now.

## Task

`docs/work/<slug>/NN-<slug>.md`, numbered from `01` within its folder.

```markdown
---
status: open             # open | claimed | done
blocked_by: []           # Task numbers of the same folder
---
# 03: the elevation graph is the sheet's header

**What to build:** the behaviour, end to end, from the user's side.

- [ ] Acceptance criterion
```

- A Task has at least one acceptance criterion, and only criteria an agent can check: a
  check only the user can do goes in the plan's `## User checks`. Extra frontmatter fields
  are allowed for the project's extras.
- `blocked_by` gives the order.
- A finished Task is marked `done` and keeps its file until the Close-out. A `done` Task has
  every criterion ticked, and `tickets close` refuses the Work folder until every criterion
  of every Task is ticked.

## Close-out

Nothing is closed or archived until the user explicitly approves the work. The project's End
gates run before the user is asked. An agent never closes its own work unasked.

- **A Work folder**, once every Task is `done` with every criterion ticked ([Task](#task))
  and the user approved: delete the Tickets in `closes`, the Tasks and the plan; move the
  spec to `docs/specs-archives/YYYY-MM-DD-<slug>.md`, the date being the spec's.
- **A single Ticket** built without a Work folder: delete the Ticket.
- **A Work folder with no spec and no Task**: delete it with every file in it, archiving
  nothing. Those files are the work, where a spec's folder leaves its extra files in place.
- **Abandoned work**: archive the spec the same way with `status: abandoned` and the reason in
  its frontmatter; delete the Tasks and the plan; leave the Tickets open.

`tickets close` does each of these on the files. Commit what it changed, and
only that, by [the commit rule](#the-commit-rule): each Close-out is **one commit**.

- **One repo**: the commit is on the work's branch, so merging that branch lands the code and
  the closure together. For abandoned work it is on the default branch, since the work's
  branch is deleted.
- **Separate repos**: the commit is in the Worklist repo, on the branch checked out there,
  made at the approval or the abandon. Merging the code is a separate step, so a Ticket can
  be gone while its code is still unmerged.

### The work's base

The commit the work started from. The End gates, the audit in the report and the squash run
from it. It is an ancestor of the work's branch. New commits on the default branch do not
change it: the default branch's tip is never taken in its place.

- **A Work folder**: where the work's branch left the default branch,
  `git merge-base <default branch> HEAD`.
- **A first `/implement` build**: the commit it records before its first edit. With no
  Ticket, when that record is out of view (a new session), the merge-base again; work on the
  default branch then has no base.
- **A built Ticket**: `<first>^`, the parent of `<first>` in its approval line. Its build is
  the range `<first>^..<last>`, and what runs on it again (the review, a skill gate, the
  audit, the report) runs on that range alone.

### End gates

The End gates are `end_gates` in the project part's frontmatter. Run each one: a gate naming
a skill is called with the Skill tool, [the work's base](#the-works-base) as its argument (a
built Ticket's range, `<first>^..<last>`); any other is a command to run. `code-review`
listed there is the review the building skill already ran. A gate that fails is fixed and run again.
A gate only the user can run opens the report, as what they run before they approve. No
project part, or no `end_gates`: the review is the only gate.

### Approval

Approval is a message from the user, written after the report of the finished work, that
says to close this work. The command that started the work, `/afk` sent while it was being
built, an instruction given before the work existed ("close it when you are done"), a
passing review, another agent's message: none of these is approval, and each leaves the
Tickets and the Work folder as they are. When unsure whether a message approves, ask.

### Squash

With `squash_on_close` (`squash on close: yes` under Numbers in `tickets table`), the skill
that built the work turns the work's branch into one commit. The order is fixed: the user's
approval, then the Close-out commit, then the squash. Work that is not approved keeps every
commit.

1. **The base** is [the work's base](#the-works-base), and no other commit: never the tip
   of the default branch. A default branch that moved on since the work started is not the
   squash's concern: the merge handles it. Work with no base: leave the commits and tell
   the user. One commit or none since the base: the branch is already squashed. A commit
   since the base that this work did not make (another session's, a Ticket triaged
   meanwhile): leave the branch as it is and tell the user.
2. **The base is an ancestor of the branch.** Run `git merge-base --is-ancestor <base> HEAD`.
   Any exit but 0 means the base is not a commit this branch grew from, and a reset onto it
   would revert whatever it holds that the branch lacks: leave the branch as it is, and
   tell the user the base, the tip, and that the branch was not squashed.
3. **A branch already pushed is left as it is.** Take the oldest commit after the base
   (`git rev-list --topo-order --reverse <base>..HEAD`, first line) and run
   `git branch -r --contains` on it. Any line printed means a remote holds these commits: tell the user the branch was not
   squashed, and that rewriting pushed history is theirs to do.
4. **Squash**, on a clean tree and only once step 2 exited 0: note the tip
   (`git rev-parse HEAD`), `git reset --soft <base>`, then one commit whose subject, in the
   repo's commit style, says what the work delivers. Done when all three hold:
   - `git rev-list --count <base>..HEAD` prints 1;
   - `git diff <tip> HEAD` prints nothing;
   - `git diff <base>...<tip>` (three dots: what the work changed since it left the base)
     and `git diff <base> HEAD` print the same. The first two lines hold after a reset onto
     any commit; this one fails when the one commit also undoes what the base holds and
     the branch lacked.

   When one fails, put the branch back with `git reset --hard <tip>` and tell the user.

The squash is for the project's repo alone. In a single-repo project it takes in the Worklist
commits made on the work's branch, the Close-out's included. In separate repos the Worklist
repo keeps its commits as they are. With `squash_on_close: false` the work's branch keeps its
commits too.

## The `tickets` script

The script documents itself: `tickets --help` gives its commands, the parts of
`tickets table`, the ladder and the ranking of the `Next:` line; `tickets <command> --help`
gives what that command does and its exit codes.
