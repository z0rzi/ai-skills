---
name: setup-ticket-tracker
description: "Give this project its markdown Tracker, to the Tracker standard, or bring the tracker it already has to that standard."
disable-model-invocation: true
---

# Setup ticket tracker

Gives a project its Tracker, to the standard in [STANDARD.md](STANDARD.md). Read the standard
first: this skill uses its words (Ticket, Area, End gate, project part, Worklist repo) and
writes its layout.

The standard and the `tickets` script stay in this folder, the single copy for every project.
On every machine that is `~/.claude/skills/setup-ticket-tracker/`: use that path, `~`
included, in whatever you write into the project, and call the script as
`~/.claude/skills/setup-ticket-tracker/tickets`.

A Tracker is markdown files under `docs/`. When the user wants GitHub, GitLab or any other
tracker, say that only markdown Trackers are supported, and stop.

Repos, links and ignore rules are the user's: this skill creates one only on the user's
answer to a question below, and changes none that exists.

## 1. Find the Worklist repo

Look, from the project's root:

```sh
git rev-parse --show-toplevel            # the project's repo
ls -ld docs                              # a folder, a link, or nothing
git -C docs rev-parse --show-toplevel    # the repo holding docs/, links resolved
git -C docs rev-parse --show-prefix      # prints nothing: docs/ is the root of that repo
git -C docs check-ignore -q .; echo $?   # 0: that repo ignores docs/, so it does not hold it
```

Take the first line that fits:

| What the commands show | What to do |
| --- | --- |
| the first one fails | The script finds the project through git. Offer to run `git init` here. Declined: stop. |
| no `docs` | The shape is still to choose: write nothing, and leave **the shape question** below for later. |
| `docs` exists, and the third command fails or the last prints 0 | `docs/` is under no git repo. Say so, and offer to run `git -C docs init`, naming the folder it would turn into a repo (`realpath docs`). Declined: stop, with nothing written. |
| the third prints the project's repo | The Worklist repo is the project's repo, and stays so: moving a `docs/` tracked there into a repo of its own is the user's work. |
| the third prints another repo | A separate Worklist repo. Note whether `docs/` is its root or a **subfolder** of it. |

**The shape question**, asked once, the first answer proposed, with the other questions of
the case step 2 finds: question 5 of step 3, which a migration asks too.

1. *In this project's repo*: `docs/` is a folder tracked with the code, and the Tickets follow
   the code's branches.
2. *In a repo of its own*: `docs/` is its own git repo, which this project ignores, so there
   is one Worklist whatever branch the code is on.

When the project already ignores `docs` (`git check-ignore -q docs` exits 0), say so in the
question: answer 1 then includes taking that rule out, and answer 2 leaves `.gitignore` as
it is.

The answer is applied when the setup writes, before any other file, and for a migration only
after its yes. On 1, `docs/` comes with the first file written there. On 2, create `docs/`,
run `git -C docs init`, and add the line `docs` to the `.gitignore` at the project's root.

A `docs` that links to a folder kept elsewhere is a shape the user builds: when they ask for
it, they make the link and invoke the skill again.

When the Worklist repo found is separate, your next message to the user opens by naming it:
"The Worklist is versioned in `<its root>`, not in this project's repo."

The step is done when you can name the Worklist repo: the project's repo, or the separate
repo the third command prints. With no `docs`, it is done with the shape question left for
later.

## 2. Find the case

Look before asking anything else:

- **Existing tracker**: the project already keeps tickets somewhere. Signs: any of
  `docs/agents/ticket-tracker.md`, `docs/tickets/`, `docs/work/`; a place that `CLAUDE.md`,
  `AGENTS.md` or the README names for tickets, issues, bugs or plans; or a folder holding
  markdown files that this command lists:

  ```sh
  find -L . -maxdepth 4 -type d \( -iname '*issue*' -o -iname '*ticket*' -o -iname '*plan*' \
    -o -iname '*bug*' -o -iname backlog -o -iname todo \) \
    -not -path '*/.git/*' -not -path '*/node_modules/*'
  ```

  When the project part is among the signs, run `tickets check`. When it stops because the
  Tracker still holds the `size` field, `tickets upgrade` comes first, by
  ["What an earlier standard left"](MIGRATE.md#what-an-earlier-standard-left); then run
  `tickets check` again. When it prints nothing, the project is already set up: say so,
  follow only that same section, and stop.
  Otherwise leave every file as it is and follow [MIGRATE.md](MIGRATE.md) instead of steps
  3 to 5.
- **Fresh project**: none of those. Go on to step 3.

The step is done when the three paths, the three documents and the `find` have each been
looked at.

## 3. Ask (fresh project)

Call the Skill tool for `grilling`. Its frontier is the questions below: none changes how
another is asked, so they make one round. The step is done when each question asked has its
answer: with no follow-up left, those answers are the confirmation grilling waits for.

1. **Areas** (required, at least one). Propose a short list read from the project itself: its
   README, its top-level folders, the parts of the product a user would name. An Area is a
   folder name and an unquoted item of a list: lowercase letters, digits and hyphens only.
   In a project too young to show its parts, propose one Area named after the product.
2. **End gates** (optional). Ask which checks, if any, finished work must pass before the
   user is asked to approve it. Offer the commands the project already documents (a test, a
   lint or a build command) and these skills: `code-review`, which reviews the work against
   the repo's standards and its spec; `update-docs`, which brings the docs in line with what
   the work changed; `humanizer`, which rewrites the prose the work adds or changes. Which
   ones count is the user's call. "None" is a complete answer.
3. **Pre-commit check** (optional). Ask whether a commit in the Worklist repo should be
   refused while `tickets check` reports a violation in the files as they are on disk, staged
   or not. "No" is a complete answer. Skip the question when `docs/` is a subfolder of a
   separate Worklist repo: that repo's hooks belong to everything else it holds.
4. **Squash on close** (propose yes). Ask whether a work's branch becomes one commit once the
   work is approved and closed, as the standard's "Squash" describes.
5. **The shape**, only when step 1 left it to choose: the shape question of step 1, as worded
   there.

## 4. Write

**The shape** first, when step 1 left it to choose: apply the answer as step 1 says.

**The project part**, `docs/agents/ticket-tracker.md`:

```markdown
---
areas: [<area>, <area>]
end_gates: [<gate>, <gate>]
squash_on_close: <true|false>
---
# Ticket tracker

This project keeps its Tickets and its work in progress to the Tracker standard:
`~/.claude/skills/setup-ticket-tracker/STANDARD.md`. Read it before touching `docs/tickets/`
or `docs/work/`. The `tickets` script is beside it: `tickets --help` gives its commands.

## Project extras

None yet.
```

- Leave the `end_gates` line out when the user declined End gates. Quote a gate that holds a
  comma or a `#`: `end_gates: ["nix flake check", "npm test"]`.
- `squash_on_close` holds the answer to question 4: `true` or `false`.
- Leave the three numbers (`soft_cap`, `stale_days`, `diff_threshold`) out: the standard's
  defaults apply until the user changes one.

**The Area folders**: `docs/tickets/<area>/.gitkeep`, one empty file per Area, so git keeps a
folder that has no Ticket yet.

**The pre-commit check**, only when the user accepted it. It goes in the Worklist repo: work
from that repo's root, which is `docs/` when the Worklist repo is separate. Find the place
its pre-commit commands are written, in this order, and add the lines below to the first one
that exists:

1. a hook manager's own file: `.husky/pre-commit` takes the lines as they are; for lefthook
   or pre-commit, add one local command running
   `sh -c '"$HOME/.claude/skills/setup-ticket-tracker/tickets" check'` to its config;
2. the `pre-commit` file in the folder `git config core.hooksPath` names;
3. `.git/hooks/pre-commit`;
4. none of them: create `.githooks/pre-commit` starting with `#!/bin/sh`, make it
   executable, and run `git config core.hooksPath .githooks`.

Put the lines before any line that ends the hook early with success. Cases 3 and 4 hold for
this clone only: say so in the report.

```sh
# Tracker standard: refuse the commit while the Worklist does not conform.
tickets="$HOME/.claude/skills/setup-ticket-tracker/tickets"
if [ -x "$tickets" ]; then
  "$tickets" check || exit 1
else
  echo "pre-commit: $tickets not found, Worklist not checked" >&2
fi
```

## 5. Verify, commit and report

Run `tickets check` from the project's root. Fix what it reports until it prints nothing and
exits 0, and, when the pre-commit check was added, until running the hook file by hand from
the Worklist repo's root exits 0 too.

Then commit what this setup wrote under `docs/`, by the standard's
["The commit rule"](STANDARD.md#the-commit-rule), as one commit:

```sh
git -C docs add -- agents/ticket-tracker.md tickets
git -C docs commit -m "<subject>" -- agents/ticket-tracker.md tickets
```

Name a hook file written under `docs/` on both lines too. A Worklist repo with no commit yet
has no style to follow: write a plain subject. What this setup wrote outside `docs/` (the
ignore rule, a hook file of the project's repo) stays uncommitted, for the user.

Setup is done when `tickets check` exits 0 and `git -C docs status --short -- agents tickets`
prints nothing.

Then tell the user:

- the Worklist repo and the commit made there;
- each thing written outside `docs/`, left for them to commit;
- what they declined, and that End gates, `squash_on_close` and the numbers are edited by
  hand in the project part's frontmatter;
- that the first Ticket is filed with `tickets new`, giving the script's full path.
