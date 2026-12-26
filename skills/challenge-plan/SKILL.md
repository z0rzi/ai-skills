---
name: challenge-plan
description: Stress-test a Work folder's spec and its Tasks before coding — three independent agents fact-check its premises, attack its design and look for contradictions inside it. Optional slug argument.
argument-hint: "[Work folder slug or path]"
disable-model-invocation: true
---

# Challenge Plan — adversarial pre-implementation review

Run this on a design spec or implementation plan **before any code is written**. A flaw found
now costs a paragraph; found after implementation it costs a branch.

Three agents with no session context review the document in parallel, each with one job:

- **Fact-checker** — are the premises true? Verifies every factual claim against primary
  sources (installed library source, versioned docs, the code itself).
- **Design critic** — is the solution right? Assumes the facts hold and attacks the design:
  failure scenarios, wrong layer, missed alternatives, over-engineering, untestable claims.
  Before it sees a Work folder's spec, it lists from the Ticket alone the aspects it expects,
  so that one nobody raised gets named.
- **Consistency checker** — can every line hold at once? Sets the document's own lines
  against each other, and against what the code must do to meet them all.

Keeping them separate matters: a reviewer given several of these jobs drifts into approving
the design because the facts check out, or into dismissing the facts because the design looks
sound, and reads past two lines that cannot both hold.

Read first: `~/.claude/skills/setup-ticket-tracker/STANDARD.md`. It defines the words used
here (Work folder, Ticket) and the commit rule. The script is
`~/.claude/skills/setup-ticket-tracker/tickets`, written `tickets` below.

Argument (optional): a Work folder slug. Arguments given: `$ARGUMENTS`
The document is `docs/work/<slug>/spec.md`: the slug given, else the folder named like the
current branch. The plan and the Tasks `/to-spec` cut beside it are part of the document.
With no such spec, as in a repo with no Tracker, the argument may be the path of a spec or
plan, else use the one most recently written or discussed in this conversation; if that is
ambiguous, ask.

## 1. Prepare — you, before dispatching

Read the document in full. Then write down, for your own dispatch prompts:

1. **The claims list.** Every factual assertion the design depends on, numbered and stated
   as a checkable proposition: how a library behaves, what an API returns, what the
   existing code does, which call sites exist, what a config value causes. Include
   assertions made in *earlier conversation* that the document silently relies on. Mark
   the **keystone** claims — the ones whose falsity collapses the diagnosis or the design.
2. **Your own doubts**, phrased as **open questions, never as conclusions**. If you already
   suspect a flaw ("fixes only arrive after 10 m of movement — does the 60 s timeout cry wolf
   for a stationary user?"), hand it over as a question to investigate. Naming a suspicion
   is not pre-judging; telling the agent what to conclude is.
3. **The sources of authority** for this project: where installed dependency source lives,
   the exact pinned versions, the project's versioned docs, its instruction files
   (`CLAUDE.md` / `AGENTS.md`) and any architectural rules the design must satisfy, and
   the closest existing precedents in the codebase the design claims to follow.

Do **not** summarise the design for the agents or tell them what you think of it. Give them
the document path and let them read it; a design critic that starts blind (step 2) gets it in
its second message.

## 2. Dispatch the three agents in parallel

One message, three Agent calls, `subagent_type: "general-purpose"`, on the **most capable
model available**. All are **read-only**: they change nothing and commit nothing.

The design critic starts **blind** when the document is a Work folder's spec whose `closes`
names a Ticket: its Agent call holds the first message below. When its list comes back, send
the second message to that same agent at once, whether or not the other two have reported:
SendMessage with the name or ID its Agent call returned, so that it keeps its list in context.
With an empty `closes`, or a document that is no Work folder's spec, there is no first message:
its Agent call holds the full prompt.

Wait for the three reports (the critic's list is not one); do not review in parallel yourself.

### Fact-checker prompt must contain

- The document path, with the instruction to read it fully first.
- The stance, verbatim in spirit: *"Your job is not to agree. These claims were asserted by
  a previous investigation and have not been independently verified. Finding one false
  assumption is worth more than confirming nine true ones."*
- The numbered claims list, keystones marked.
- The sources of authority **in order of precedence**: installed source (read the native /
  implementation code, not just type declarations or JS wrappers) → repo patches and
  overrides → docs for the **exact pinned version** → the project's own code. Name the
  paths.
- For each claim: **TRUE / FALSE / UNVERIFIABLE**, the `file:line` or doc URL that settles
  it, and a confidence out of 10.
- Explicit asks, beyond the list:
  - under what conditions does each keystone claim **fail** — not only whether it usually
    holds (an API that "resolves" may also reject in cases the design never handles);
  - is there a **better platform or library primitive** the design overlooked — an event
    instead of a poll, a built-in instead of a hand-rolled mechanism? Say so loudly;
  - check patches, overrides and comments that contradict what the design assumes, and flag
    stale comments that would mislead a future implementer;
  - is there **any other cause** of the original problem the document missed entirely?
- The honesty rule: *"If something cannot be verified without running the software, say
  UNVERIFIABLE and name the exact log line, command or repro step that would settle it.
  Do not reason your way to a comfortable answer."*
- Deliverable: the numbered verdict list; a section **"assumptions that would change the
  design if wrong"**; overlooked primitives; things only a runtime check can settle.

### Design critic, first message (blind) must contain

- The text of each Ticket in `closes`, pasted in: its file without the sections `## Map`,
  `## Brief` and `## Open decisions`, each cut whole, up to the next `## ` heading. A `## ` line
  inside a code fence is text, not a heading.
- One ask: *"List the aspects a spec of this should cover. Answer from this text alone, without
  opening any file."*

The message is blind only if nothing in it leads to the document: before sending, take out every
path to the Work folder, its spec, its plan or its Tasks, those in the Ticket's text included.

### Design critic, full prompt must contain

This is the second message when the critic started blind, else its only one.

- The document path, plus the code it touches, the precedent code it claims to follow, and
  the project's architectural rules — as paths to read, not summaries.
- The original problem in one paragraph, including any reproduction steps.
- The stance: *"I am not looking for approval. Assume the factual claims are true (a
  separate review is verifying them) and attack the design on its merits."*
- Your open questions from step 1, each as something to challenge.
- Always-ask questions, adapted to the document:
  - **Normal-use failure.** Walk the design through ordinary, everyday use — not just the
    bug scenario. Does it misfire, cry wolf, or degrade the common path to fix the rare one?
  - **Can the fix cause the bug?** Trace feedback loops: does a detection or recovery
    mechanism interfere with the very thing it protects?
  - **Right layer.** Is this fixing the root cause, or layering an inference on top of the
    thing that actually needs to change?
  - **Is each piece necessary?** Argue that part of the design is the whole fix and the rest
    is speculative complexity — then argue the opposite — then commit to a position.
  - **Existing patterns.** Does it genuinely follow the precedent it cites, or invent a new
    shape while claiming the old one? Does it duplicate a type or unit that already exists?
  - **Testability.** Would the proposed tests actually have caught the original bug, or do
    they encode the same false assumption one layer up? Can the proposed seams really be
    faked?
  - **Verification.** Would each proposed verification step **fail in the broken case**? A
    check that passes whether or not the bug is fixed is not a check.
  - **Error paths and trigger gaps.** What happens when each call fails? Are there user
    actions or system events that never reach the proposed triggers?
  - **Out of scope.** Is each scoped-out item genuinely separable, or does the design
    interact with it?
  - **Over-engineered** for this project, and **treated as settled** but deserving a decision.
- When it started blind, one more ask: *"Name each aspect of your list the spec is silent
  about. An aspect it rules out of scope is not one."*
- Deliverable: when it started blind, the **missing aspects**, each with what the spec would have
  to decide about it, or a plain statement that there is none; flaws **ranked by severity**,
  each with a concrete failure scenario and a recommended alternative; what the design gets
  right and must keep; and a verdict — **implement as written / implement after specific
  changes / rethink** — stated directly.

### Consistency checker prompt must contain

- The document path, the plan and the Tasks beside it included, with the instruction to read
  it all first; plus the code it touches, as paths to read.
- The one job: *"Find where this document contradicts itself. Whether its claims about the
  existing code and libraries are true is left to a separate fact-checker, and whether the
  design is good to a separate design critic. Take both as given."*
- **First, the list.** Every line of these four kinds, quoted with its line number,
  wherever it sits (prose, user stories, Tasks, out of scope):
  - what **stays**, "as before" and "as precise as" included;
  - what **goes**;
  - who **alone** reads, imports or owns what, and what a module must not import;
  - what is **declared once**, and where.
- **Then the check**, line by line down the list:
  - against every other line: does one remove, move or forbid what another keeps or needs?
  - against the code: what must the code do to meet this line (what it imports, what it
    reads, what a type derives from), and does another line forbid that? Two lines that
    never name the same thing often collide only here.
- Deliverable: the list; then each contradiction as **the two lines quoted**, with their line
  numbers and why both cannot hold, naming the code step that makes them collide when there
  is one. When every line can hold at once, say so.

## 3. Verify before you believe

Agents are wrong sometimes, including confidently. Before relaying:

- **Independently re-check every finding that would change the design** — rerun the probe,
  read the cited line, execute the pure function. Two independent reviewers agreeing is
  strong evidence; one reviewer's unverified keystone claim is not.
- **Re-read both lines of each contradiction** in the document, in their context, and look for
  one implementation that meets both and every other line. Finding one clears the
  contradiction: report it as a wording to make plain.
- **Search the document for each missing aspect**, under other words too, its plan and Tasks
  included. Drop the ones it covers or rules out of scope.
- **Reconcile the three reports.** The fact-checker often settles a question the design critic
  left open (or refutes a premise the critic assumed), or which of two contradictory lines can
  hold. Say where they converge and where they conflict.
- Note which conclusions rest on UNVERIFIABLE claims and what runtime check would settle them.

## 4. Report to the user

Lead with the verdict and the findings that change the design, most severe first. For each,
state your position — agree, or disagree with the reason (context the agent lacked) — and
**own the flaws plainly**: if the document was wrong, say what was wrong and why, without
hedging or self-flagellation. Give each contradiction that stood as its two lines quoted, why
both cannot hold, and the one you propose to keep. List every missing aspect that stood, each on
its own line with what you propose, for the user to rule on: cover it in the spec, or put it out
of scope. When the critic started blind and none stood, say so. Then list what survives intact, the
overlooked primitives, and the runtime checks still owed.

End with a concrete proposal for the revised design, and ask for confirmation on any choice
that changes user-visible behaviour or scope.

## 5. Rewrite and commit — once the user agrees

**The document stays as it is until the user has agreed** to the revisions. Once they have,
rewrite it so it describes the corrected design — including the rejected alternatives and
why — rather than appending a changelog to the flawed version. Settle each
contradiction here: every line of the document you rewrite agrees on that point. Write in the
user's ruling on each missing aspect, those put out of scope included.

For a Work folder's spec, commit it by `STANDARD.md`, "The commit rule". Done when every
contradiction is settled in it, every missing aspect is ruled on, no line of `tickets check`
names it, and it is committed.
Then name the next step: `/to-spec <slug>` when the folder has no Tasks yet. With Tasks,
name each one the revision makes wrong, for the user to settle; once none is left, end on the
build, in a fresh session: `/clear`, then `/implement-spec <slug>`. Any other
document is rewritten the same way, and its commit is left to the user.
