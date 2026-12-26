# ai-skills

The skills and agents I use with [Claude Code](https://code.claude.com) every day,
from a first idea to a reviewed, committed change. The workflow is a fork of
[Matt Pocock's skills](https://github.com/mattpocock/skills): his method, cut and
extended to how I work (see Credits).

Every skill is a folder of `skills/` with a `SKILL.md`; every agent is a file of
`agents/`.

## The workflow

```
 idea ──> /brainstorm ──> /to-ticket ──> /grill ──> /to-spec ──> /implement-spec
          talk it over    file it as     settle      write the    build each Task,
          freely          a Ticket       every       spec, cut    tested and
                                         decision    into Tasks   reviewed
```

One feature is one Ticket, however big: after a brainstorm, `/to-ticket` files one
Ticket per feature, and the Tasks cut from its spec do the cutting. A Ticket's label
names its next step: `needs-grilling` goes to `/grill`, `ready-to-spec` to `/to-spec`,
and `ready-to-implement`, which needs no spec, straight to `/implement`. A one-line
change skips the Ticket: `/implement-dirty`. `/what-now` says where things stand and
which skill to run next.

## Skill families

- **Brainstorm** (`brainstorming`, `brainstorm`, `brainstorm-ux`): think out loud with
  Claude, no plan and no action until you end it.
- **Grill** (`grilling`, `grill`, `grill-classic`, `sketching`): a relentless interview
  that settles every decision of a plan, with a page in the browser that draws what it has
  settled as a document: a story, then pseudo-code, tables, charts and mockups.
- **Quiz** (`quizzing`, `quiz`, `quiz-triage`): open decisions put to you one clickable
  question at a time.
- **Tickets** (`setup-ticket-tracker`, `to-ticket`, `triage`, `scan-tickets`, `what-now`,
  `close-ticket`): a markdown Tracker in the project's repo, with a script that checks it.
- **Build** (`to-spec`, `challenge-plan`, `implement`, `implement-spec`,
  `implement-tickets`, `implement-dirty`, `tdd`, `afk`): from a spec or a Ticket to tested,
  reviewed commits, alone while you are away.
- **Review** (`code-review`, `full-review`, `checklist`, `playwright`, `demo`,
  `humanizer`, `update-docs`, `retro`, `council`): check the work against its spec, the
  codebase, the browser and the docs.
- **Design** (`codebase-design`, `domain-modeling`, `prototype`, `diagnosing-bugs`): a
  shared vocabulary for modules, a glossary and decision records, throwaway prototypes,
  a debugging loop.
- **Git** (`commit`, `worktree`, `cleanup`): commits in the repo's own style, worktrees,
  cleanup once a feature is merged.
- **Explain** (`explain-me`, `eli5`): interactive HTML explainers, or plain words.
- **Meta** (`writing-for-agents`): how to write skills and agent instructions.

## Install

The skills call each other and their own scripts under `~/.claude/skills/<name>/`, so
link each skill folder there under its own name, and each agent file into
`~/.claude/agents`:

```sh
git clone https://github.com/z0rzi/ai-skills.git ~/ai-skills
mkdir -p ~/.claude/skills ~/.claude/agents
for s in ~/ai-skills/skills/*/; do ln -sfn "${s%/}" ~/.claude/skills/; done
for a in ~/ai-skills/agents/*.md; do ln -sfn "$a" ~/.claude/agents/; done
```

After a pull, run the two `for` lines again for the new skills, and drop the links of
the removed ones (only the dead links into the clone, not yours):

```sh
find ~/.claude/skills ~/.claude/agents -maxdepth 1 -xtype l -lname "$HOME/ai-skills/*" -delete
```

Then:

- **`worktree.sh` on your PATH**: the `worktree` skill and the skills that build in a
  worktree call it by name. Put the skill's folder on your PATH, or link the script into
  a folder that is: `ln -s ~/.claude/skills/worktree/worktree.sh ~/.local/bin/`.
- **What the scripts need**: `git`, `bash` and `python3` (standard library only);
  `node` for `explain-me`; the Brave browser for `sketching`'s drawings; the
  [Playwright MCP](https://github.com/microsoft/playwright-mcp) for `playwright` and
  `demo`.

### `/afk`

`/afk` writes `AFK-REPORT.md` while you are away. Its hook, `skills/afk/afk`, holds the
agent to it: no question to you and no early stop while the report says it runs. Add
it to the `hooks` of your `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "AskUserQuestion",
        "hooks": [{ "type": "command", "command": "~/.claude/skills/afk/afk" }]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [{ "type": "command", "command": "~/.claude/skills/afk/afk" }]
      }
    ],
    "Stop": [
      {
        "hooks": [{ "type": "command", "command": "~/.claude/skills/afk/afk" }]
      }
    ]
  }
}
```

`sketching` wires its own hook in its frontmatter: it needs nothing here.

## Tests

The skills with scripts carry their tests (Python `unittest`, standard library only):

```sh
(cd skills/afk && python3 -m unittest test_afk)
(cd skills/setup-ticket-tracker && python3 -m unittest test_tickets)
(cd skills/sketching && python3 -m unittest test_draw_sketches test_sketch)   # test_sketch needs Brave, ~6 min
```

## Credits

This workflow is a fork of [mattpocock/skills](https://github.com/mattpocock/skills)
by Matt Pocock, MIT. Adapted from his skills:

- `code-review`, `codebase-design`, `diagnosing-bugs`, `domain-modeling`, `grilling`,
  `implement`, `implement-spec`, `prototype`, `retro`, `tdd`, `to-spec`, `triage`,
  `writing-for-agents`
- `grill` (his `grill-with-docs`) and `to-ticket` (his `to-tickets`)
- and, derived from those, `grill-classic` and `implement-dirty`

Adapted from [blader/humanizer](https://github.com/blader/humanizer) by Siqi Chen,
MIT: `humanizer`.

Their licence notices are in [THIRD-PARTY-NOTICES](THIRD-PARTY-NOTICES). Everything else
is mine, under the [MIT License](LICENSE).
