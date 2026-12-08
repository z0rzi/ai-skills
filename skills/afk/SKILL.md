---
name: afk
description: The user is going away. Take your time. Be thorough and crafty. Report when you're done
argument-hint: "[shutdown]"
disable-model-invocation: true
---

# AFK

The user is **away** from this message on, and back only at the very end. If they invoked this
skill, it means that they want you to keep going in total autonomy, and to carry on your current
job to completion.

When you're in AFK mode:
- Be autonomous
   You are on your own, and the user trusts you to be autonomous. Don't be
   shy to run commands and build things. (except if it goes against your rules
   of course).
   Never wait for the user to give you an authorization.
   If you really need something from the user:
      - Try to do / check it yourself
      - Try to get around it (be crafty)
      - If there's really no way to get around it, log it under "Left for you" in the report, and carry on with everything else 😞
   
- Be thorough
   You have time, so no hurry, run all the tests you need to run, do checks,
   run end gates, run subagents, etc...
   To make sure that, when the user comes back, everything is ready for them.
   Go the extra mile.

- Everything you do should be easily undo-able
   So for example, don't squash commits, don't permanently delete files, etc...

Stay mindful of your context window though, use subagents.

## The report

First thing, create `AFK-REPORT.md` at the project's root (in a git repo, the folder
`git rev-parse --show-toplevel` prints), replacing any earlier one, and exclude it from git:
add its name to the file `git rev-parse --git-path info/exclude` prints, when it isn't there
yet. Done when `git status` doesn't list it. Never commit it.

```markdown
# AFK report: <branch>, <date>

**Status:** running
Away rules: ~/.claude/skills/afk/SKILL.md

## Decisions taken for you
- <what you decided, why, and how to undo it>

## Left for you
- <what only the user can do or decide: a check, an approval, an action outside the repo>
```

- Log each decision you take in the user's place (a question you would have asked them, a
  choice they would have made) under "Decisions taken for you" right away, so it is there
  even if the session dies.
- Log each thing only the user can do under "Left for you" as soon as you meet it.
- When you're all done, set the status line to `**Status:** done`.

The away rules are this file: after a compaction, read it again before you next log.

The `afk` hook (`~/.claude/skills/afk/afk`, wired in `settings.json`) reads that status line
at the root of the session's git repo (outside a git repo it does nothing), so keep its form
exactly: `**Status:** running`, those words alone on the line, until you're done. While it
says running, the hook refuses `AskUserQuestion` and keeps the turn from ending; when the
user writes again, it sets the status to `interrupted`.

## End report

When you're all done and the status says `done`, always write a report as your last answer,
using the /eli5 skill, to explain what happened when the user was away. Point to `AFK-REPORT.md`.
