---
name: close-ticket
description: End-of-feature: validate checks > rm ticket > squash [ > merge > branch cleanup ]
argument-hint: '[should-merge]'
disable-model-invocation: true
---

This skill is made to accelerate the end-of-feature procedure.

If this skill is invoked outside of a feature branch, or that the feature is not finished, stop now and warn the user.

## What you should do now

By invoking this skill, the user validates that their checks have been done.

It is now your job to:
1. Close the ticket
2. Squash the branch, by the steps of `~/.claude/skills/setup-ticket-tracker/STANDARD.md` under "Squash", its ancestor test included: the base is the work's base as that file defines it, never the tip of master/main. When those steps leave the branch unsquashed, stop there and tell the user why: no merge.

Arguments: `$ARGUMENTS`.
This represents whether the user wants you to merge and cleanup the branch. (if empty, default is 'no')

If the arguments indicate that you should do it:
3. merge to master/main
4. Run `/cleanup`
