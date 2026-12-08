---
name: implement-dirty
description: "Build one small piece of work right here, right now."
argument-hint: "[small task]"
disable-model-invocation: true
---

Your job is to do things the easy way, rather than the thorough way. If the user invoked this skill, it's because they know for a fact that this task is small, and they want you to execute it, without overthinking it.

A few rules to follow:
- Don't create a new branch or worktree
- Don't check git (working in a dirty environment is ok)
- Don't run code reviews or "usual" end gates

- Do run the test suites, only once you're all done.
