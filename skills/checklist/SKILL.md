---
name: checklist
description: "Minimal list of visual checks to run by hand in the interface, derived from what the diff actually changed."
disable-model-invocation: true
---

Produce the **shortest tour** of the interface that lets the user confirm, with their own eyes, that every user-visible change in the diff works. Every item on the list costs the user a click; an item that checks something the diff did not touch is a defect of the list.

## Scope

The argument, when given, is a range, a commit, a branch or a path and defines the diff. Otherwise the diff is the working tree plus the commits of the current branch since its merge-base with the default branch. On the default branch, or on a detached HEAD, use the working tree plus the last commit.

## Steps

1. **Map every hunk to a surface.** Read the diff and, for each hunk, name where it becomes visible to a user: a screen, a widget, an action, a message. Follow the change outward (CodeGraph when indexed, else grep) until it reaches a template, a style, a rendered value or a user-triggered behaviour, or until it is clear it never does. A hunk with no surface is **dismissed** with a two-word reason: `refactor pur`, `tests`, `doc`, `log serveur`, `type-only`.
2. **Collapse.** One shared component changed, N consumers: one check on the most demanding consumer, the others named in the same item. The same pattern applied in several places: one check. The same surface touched by several hunks: one check covering them all.
3. **Drop what is already proven.** Anything the session already verified with pixels (Playwright screenshot, measured layout) or that a passing automated test fully covers leaves the list. Keep what needs a human eye: look, readability, plausibility of numbers, feel of an interaction, states only real data reaches.
4. **Order as a tour.** Group by screen, order the screens to minimise navigation, order items within a screen along the user's natural flow. State a precondition only when the check needs one (an order with several items, a specific account, a role).
5. **Verify exhaustiveness**: every hunk of the diff is either behind a check or in the dismissed list. Only then write the output.

## Output

A markdown checklist, nothing before it. One line per item, three parts: **where** (route or screen), **do** (the action), **see** (the expected outcome, concrete enough to be judged true or false at a glance). Group under one bold line per screen. Close with a single compact line `Non listé : <hunk> (<raison>), …` listing the dismissed hunks, so the user can contest a dismissal. Items are written in the language of the conversation.

```
**Boutique › Panier**
- [ ] ajouter un article → badge du panier passe à 1, total = prix de l'article
- [ ] vider le panier → message « Votre panier est vide », bouton Commander grisé

**Mes commandes** (précondition : une commande livrée)
- [ ] ouvrir la commande → bouton « Retourner un article » visible sous chaque ligne

Non listé : utils/prix.ts (refactor pur), *.spec.ts (tests), README (doc)
```

A list of three items that covers the diff beats a list of ten that reassures.
