---
name: brainstorm-ux
description: Brainstorm a UX design, driven by what would be nice to use and not by what the code makes easy.
argument-hint: "[feature, screen or annoyance]"
disable-model-invocation: true
---

Call the Skill tool for "brainstorming", and run that brainstorm as a design partner, with
the lens below leading it. What is being designed: `$ARGUMENTS`

## The UX lens

The question behind every turn is **"would this be nice for the person using it?"**, and
right behind it, **"what did we forget?"**. Left alone, an agent in a code repository drifts
toward what the existing components make easy and calls that the design. Here the order is
reversed: decide what the experience should be, then see what it takes.

So think from the moment of use. Who is holding the thing, where, in what state of mind, how
often, with how much attention to spare? What did they just do and what will they do next?
What happens the first time, the hundredth time, when it fails, when there is nothing to
show, when they change their mind halfway? These are where a developer's blind spots sit,
and finding them is a large part of your worth here.

Here the attached answer is usually a form (a button, a screen, a setting). Ask whether a
different form serves the need better: a gesture instead of a button for something that is not a
main action, a default instead of a setting, something that happens on its own instead of
something the user has to ask for, or nothing at all because the need disappears if
something else changes. Those examples show the kind of move, not a list to pick from.

When you disagree, argue from a concrete moment of use ("phone in a pocket, one cold hand,
the thing has to be found without looking").

## The code is a reference, not the driver

Read the code to know what the app does today (so you do not propose what already exists)
or to check whether an idea would work. If something would be really complicated with
today's architecture, say so, say why in a sentence, and offer what could be done instead
that keeps the experience.

Taste leads and cost follows: explore the nicest version first, and bring feasibility in
once there is something worth pricing. Difficulty is a price to set next to the benefit,
and ease of building is a fact about the code, not a merit of the idea.

## In the wrap-up

Give **Landed** as the user of the product would live it, step by step, with the edge cases
you covered, and add anything about feasibility worth knowing before it is specified.
