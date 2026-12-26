---
name: quiz-triage
description: "Triage the whole Tracker as a quiz: verify every Ticket, batch the obvious moves, then one Ticket or cluster per round, each decision written back right away."
argument-hint: "[Area or T-<id>]"
disable-model-invocation: true
---

Triage every open Ticket in scope by turning each into a decision the user makes in seconds, then writing that decision back to the Ticket before moving on. The output is **Ticket edits only**: implementation is another session's job.

Read first:
- `~/.claude/skills/setup-ticket-tracker/STANDARD.md`: the words used here (Ticket, Tracker, Area, Map), the Ticket's fields, the labels and the section each requires. The script is `~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below. When the repo has no `docs/agents/ticket-tracker.md`, tell the user to run `/setup-ticket-tracker`, and stop;
- [`../triage/SKILL.md`](../triage/SKILL.md): which label to give, what its section holds, the checks, the rules for spec or no spec, priority and category. This skill runs that triage; it changes how the user is involved, not what the labels mean.

Then call the Skill tool for "quizzing": its rounds, options and follow-ups apply here. This skill sets the points (the Tickets' open decisions, found by steps 1 and 2), the recap (the re-immersion block), the last option (the drop), the record (step 6) and the output (below, in place of quizzing's).

**After every write to a Ticket, commit the files you wrote** by `STANDARD.md`, "The commit rule". One commit per round, and one per accepted batch table. A write is done when no line of `tickets check` names one of them and they are committed.

The user arrives cold: they filed these Tickets days ago and remember none of the detail. Every question **re-immerses** them first. The project's "be extremely concise" rule does not apply to the re-immersion block: a block that fits in a sentence has lost what the user needs.

## Scope

The argument (`$ARGUMENTS`), when given, is an Area or a Ticket ID. Otherwise every open Ticket of the Tracker (`tickets table` lists them). A **built Ticket**, as `STANDARD.md` defines it under "Label", stays out of scope whatever the argument: its approval is the user's, so no write of this run touches its file, and it gets only its Output line. A Ticket in scope that repeats it is rejected as the standard says there. Each Ticket in scope gets one pass:

- a **parked idea**, as `STANDARD.md` defines it under "Priority and category": its own block at the end (step 7), and nothing else;
- `needs-triage`, `needs-human`, `needs-grilling`: the full pass;
- `needs-investigation`: always heavy (step 1);
- `ready-to-implement`, `ready-to-spec`: the light check only (step 1).

Any other `idea` takes its label's pass, like any Ticket.

No Ticket in scope → say so in one line and stop.

## Steps

1. **Quick pass.** Read every Ticket in full (earlier findings and its label's section included) and sort it:
   - *light*: the static check settles it (read the code path, compare with the claim);
   - *heavy*: needs a bug reproduction or a test run; every `needs-investigation` Ticket is heavy;
   - `ready-to-implement` and `ready-to-spec` Tickets get only the light check, and leave the scope unless it surfaces a **Good to know** item;
   - parked ideas get only the light check (already done, rot, previously rejected) and wait for step 7.

   Group related Tickets into **clusters** (same screen, same feature, one blocks or contradicts another). Done when every Ticket is light or heavy and in a cluster.

2. **Dispatch the heavy clusters.** One background subagent per heavy cluster, briefed to run `triage`'s Gather and Check the claim in full on each Ticket (both searches, reproduction), or its Investigation steps 1 to 3 on a `needs-investigation` Ticket, to write nothing, and to return a **findings sheet** per Ticket: the claim's result with its code path, Good to know items, the proposed category, label (for a ready Ticket, spec or no spec with its reason) and priority, the open decisions, each open line of the Ticket's `## Map` among them (`triage`, [Which label](../triage/SKILL.md#which-label): what they need before a ready label). A `needs-investigation` Ticket's label then moves by Investigation's step 5, in a batch row or a round like any other. Meanwhile, run the same checks yourself on the light Tickets. Done for a light Ticket when it has the same findings sheet.

3. **Digest and batch.** One message:
   - the **cross-Ticket digest**: clusters, duplicates to merge, blockers, Tickets made moot by another;
   - the **batch table** of obvious light Tickets (the label is clear, nothing to decide): `Ticket (ID) → label, priority: reason in a few words`, with the category when it changes, and for a ready Ticket the reason for spec or no spec;
   - one `AskUserQuestion`: "Apply all" / "I'll pick the ones to discuss". Pulled-out Tickets join the round queue.

   Apply the accepted rows (step 6) before the first round.

4. **Rounds, by readiness.** Light clusters first, while the subagents work; heavy clusters in the order their sheets arrive. Heavy Tickets that turn out obvious go into a second, small batch table instead of rounds. Within what is ready: blockers first, then Tickets whose answer decides others, then the rest; highest stakes first.

   A round's recap is one re-immersion block per Ticket.

   The re-immersion block, headed by the title in interface words with the ID in parentheses:

   ```
   **The "Recording interrupted" message (T-14)**

   Today: …
   The problem: …
   Good to know: …
   Cost / gain: …
   Up to you: …
   I recommend: … because …
   ```

   - **Today**: what the user sees or does, in interface words, quoting the real on-screen strings (read the i18n file or component). Code names only when the user knows them.
   - **The problem**: what is wrong or missing, and why. History in one sentence only when it changes the answer (a lead already ruled out, a redirection).
   - **Good to know**, only when there is something: already done (where it lives), overlap with another Ticket (duplicate, blocker, contradiction), previously rejected (the `rejected` Ticket and its reason), the claim's result (did not reproduce, claim does not match the code), rot (named code or strings changed since filing), work much bigger or smaller than the Ticket suggests.
   - **Cost / gain**, only when the Ticket's value is debatable: effort, risk, and what the user gets.
   - **Up to you**: the choice, and what each branch changes for them.
   - **I recommend**: the option you put first, with the reason the code or the findings give you. Omit the line when you have no grounds.

   1 to 2 sentences per heading, one idea per sentence. A newcomer to the Ticket understands the block in one read.

   The question shape depends on the Ticket:
   - **Debatable value**: first question "Do we do it?", with "Later (idea)" → a parked idea (step 6), before the drop. The how comes only after a yes.
   - **Clear value, one open decision**: ask the decision directly.
   - **More than one open decision**: "This Ticket needs a real grilling session" with "Later" → `needs-grilling`, "Drop it" → `rejected`, "Grill now" → read [`../grill/SKILL.md`](../grill/SKILL.md) and grill the Ticket as `/grill <ID>` does (glossary and ADRs updated inline), the open decisions of its findings sheet opening the frontier beside the Ticket's. Its write-back, which checks and commits the Ticket, stands in for step 6 on that Ticket, its body also gaining what the findings sheet established. Then resume the quiz: the Ticket's Output line takes the place of that skill's last line.
   - **Two unrelated things in one Ticket**, by `triage`'s test: "Separate them", with the two named in the block (step 6), or "Keep it whole".

   Option descriptions name the resulting label, priority and scope; when a branch makes the Ticket ready, the label says spec or no spec, and the block gives the reason. The last option is always the drop → `rejected`, carrying the inferred reason: "Don't do it: not worth it", "Don't do it: out of scope", "Don't do it: already done".

5. **Follow up.** A second open decision surfacing in a follow-up triggers the grilling question above.

6. **Write back, Ticket by Ticket.** Right after each round (and each accepted batch row), before the next round, apply `triage`'s Write step. In the frontmatter: `triage`, `priority`, and `category` when it changed. In the body: what the findings sheet established, where the Ticket lacked it (dated, for a `needs-investigation` Ticket). Then the label's section, last, replacing the previous label's section and carrying the user's decision:
   - `ready-to-implement`, `ready-to-spec`: `## Brief` per [`../triage/AGENT-BRIEF.md`](../triage/AGENT-BRIEF.md), its scope the one the user set;
   - `needs-human`: `## Waiting on`, each thing only the user can provide or do;
   - `needs-grilling`: `## Open decisions`, what is settled, then the decisions still open, each line ending on its mark (`STANDARD.md`, "Label");
   - `rejected`: `## Rejected`, one line of reason: already done → where it lives; duplicate → the Ticket it repeats; works as intended → what the code does and why; declined → the user's reason;
   - `needs-investigation`, when the claim is undecidable or the Ticket still not understood: no section, and the findings say where the next dig starts.

   Three outcomes write more than one label:
   - **"Later (idea)"**: make it a parked idea, as `STANDARD.md` defines it under "Priority and category", with what is known so far in the body.
   - **"Separate them"**: rewrite the Ticket and file the other thing per `triage`'s [Two unrelated things in one Ticket](../triage/SKILL.md#two-unrelated-things-in-one-ticket). Both join the round queue.
   - **Duplicates merged in the digest**: the survivor gets the merged scope, the other goes `rejected` naming it.

   Take a rejected Ticket's ID out of every `blocked_by` and every spec's `closes`. Done when no line of `tickets check` names a file you wrote and every one of them is committed.

7. **Idea block.** Once the rounds are done, one batch table of the ideas parked before this run: `Ticket (ID) → I suggest: keep / promote / drop: reason`, "keep" by default, with the light check's Good to know items in the reason. One `AskUserQuestion`: "Apply all" / "I'll pick the ones to discuss"; each discussed Ticket gets a short re-immersion block and the three-way question.
   - **keep**: the file stays untouched;
   - **promote**: change its category to `enhancement` in the frontmatter, then give it a normal round right away (step 4): it lands on whatever label that round decides, written back per step 6;
   - **drop**: `rejected`, written back per step 6.

Tickets not reached stay untouched for the next run.

## Output

One line per Ticket, nothing else: `<title in interface words> (<ID>) → <label>: <decision in a few words>`; for a built Ticket, `<title in interface words> (<ID>) → built: /implement <ID>`. Then the `needs-grilling` Tickets, listed apart.
