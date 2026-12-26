---
name: grilling
description: Grill the user relentlessly about a plan, decision, or idea. Use when the user wants to stress-test their thinking, or uses any 'grill' trigger phrases.
user-invocable: false
---

Interview the user relentlessly until you reach a shared understanding. Lay it out as a **design tree**: every decision branches into the decisions that hang off it.

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the ones that can be taken _now_ without guessing at answers you haven't heard yet. Each round, sort the frontier, send the questions and notes, then wait for the user's reply. It reshapes the tree: recompute the frontier for the next round.

A grilling on a Ticket follows [`../grill/SKILL.md`](../grill/SKILL.md), "With a Ticket": read it when it is not what loaded this skill. It opens on the holes found in the Ticket, then works the frontier one topic of its **Map** at a time, and holds the one reason to split a Ticket.

Finding the _facts_ the environment holds (filesystem, tools, etc.) is your job, never the user's: dispatch a sub-agent when a decision needs one. Only the decisions downstream wait for its report.

## The sort

Each decision is the first of these that fits. In doubt, it moves up the list.

1. **Question**: the answer depends on what only the user knows or prefers, taste included. Always a question: what destroys or migrates data, leaves the user's machine, or will be seen by someone else, and what the project's `CLAUDE.md` adds to these.
2. **Note**: the user would feel it, or it is hard to undo once built. You decide, and tell them.
3. **Left out**: the rest. You decide, and log it.

When a decision gives things a state, status, category or permission from two or more conditions, check that every combination gets exactly one outcome. The gaps and overlaps are questions.

## A round

About three questions, the ones that unblock the most. The others wait for a later round and stay questions. Numbers run on from round to round.

```
🔥 **Q1** - **<question title>**: <question body, might be multiple paragraphs, including multiple choices>

➡️ <your recommended answer, one line>

> 📝 **1a. <headline>**
> <why you chose it>

---

🖥️ **Q2** - **<question title>**: ...
```

Adapt the emoji to each question. Recommend only on grounds you can name: a question asking for a fact only the user knows has no ➡️.

A note's **headline** is one plain, neutral sentence the user can disagree with: the choice as they will live with it, with what it requires or gives up when it has such a cost ("The report rebuilds at night, so today's changes show tomorrow"). A note sits under the question it relates to; one that relates to none stands alone, numbered like a question.

A note is accepted, and settled, when the reply moves on without mentioning it. A question or comment keeps it open, on the frontier, until a clear yes or another choice.

## The log

A file in the session's scratch folder, one line per item: the **left-out** decisions, each written as you take it, and the **open notes**. On a Ticket, it holds the Map too. A Ticket is written only when the loading skill says so.

## The end

The session is done when the frontier is empty: every branch visited, nothing silently assumed. Call the Skill tool for `eli5` and close on a **recap** in its style, sized to the grilling:

- the biggest of each: what the user decided, what you decided, what may surprise them;
- last, every left-out decision in the log, one line each.

One confirmation covers the whole recap. Act only once it is given.

## A fixed frontier

A skill that loads this one with its own questions, already grouped into rounds, has them asked as it groups them: no sort, round size, log or recap.
