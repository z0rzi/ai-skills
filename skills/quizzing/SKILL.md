---
name: quizzing
description: Put open decisions to the user as a quiz, one per round, each with a short recap and a clickable question. Use when three or more decisions are waiting on the user, instead of listing them as questions in a message.
user-invocable: false
---

Turn every open decision into a choice the user makes in seconds: a recap that puts the
point back in their head, then one clickable question. One decision per round.

The **points** are the open decisions of this conversation: what you need from the user
before going on, questions raised and left unanswered, a Still open list. A topic the user
names narrows them to that topic. A skill that loads this one may name other points, a
longer recap, a different last option, and where each answer is written down.

## Steps

1. **Collect.** List every point. Only **decisions** qualify: scope, behaviour on an edge
   case, a trade-off, what done looks like. A fact about the environment (code, files, tool
   output) is yours to look up, now, before the first round. Merge points that are one
   decision asked twice. Order them: first the ones other points depend on, then by what a
   wrong guess would cost. Done when every point is a decision only the user can take; say
   in one line how many there are. With no point, say so and stop.

2. **Rounds.** One point per round, or several when their questions only make sense
   together. A round is one message holding the recap, immediately followed by one
   `AskUserQuestion` call. The next round waits for the answer.

   - **Recap**: one to three lines. What the point is about, what was said or found on it,
     and what depends on the answer. End on `I recommend … because …` when you have grounds.
   - **Question**: one short line.
   - **Options**: the recommended one first, marked `(Recommended)`. Each description says
     what choosing it leads to. Use `preview` when the choice is between two renderings or
     two snippets. The last option is always **Needs discussion**: it parks the point.

3. **Follow up.** An answer that opens a new decision (free text, an "it depends") gets its
   own question in the same round, same rules. Done when the round's point has an answer or
   is parked.

4. **Record.** Write each answer where the loading skill says, right after its round. With
   no such instruction, nothing is written.

If the user stops ("stop", "enough"), the answers given stand and the remaining points stay
open.

## Output

One line per decision: `<point> → <decision>`. Then **Still open**: the parked points and
the ones not reached. Start no work from the answers; the user says what comes next.
