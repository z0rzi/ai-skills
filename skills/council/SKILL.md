---
name: council
description: Get independent opinions on a question from several subagents, each in a different seat, and bring back one synthesis.
argument-hint: "[count] [question]"
disable-model-invocation: true
---

Put one question to a **council**: several subagents, each in a different **seat**, all given
the same neutral pitch. Their value is independence: where they agree with the conversation,
that agreement means something, because they never saw it. Arguments: `$ARGUMENTS`

## Steps

1. **Frame.** The question is the argument, or else what is under discussion. A leading number
   is the count of seats; without one, 5. Decide the grounding: **blind** (no tools, pure
   thinking) by default; **grounded** (read-only access to named paths) when the answer turns on
   what the code or files actually do. Done when you can state the question in one sentence.

2. **Write the pitch.** One brief, the same for every seat: the situation, the goal or the
   pains, the constraints that are facts, and the open questions. Keep it blind to the
   conversation: describe things in plain terms instead of the labels the conversation coined,
   and leave out every decision already taken, every option the user leans toward, and your own
   view. Done when a reader of the pitch could not guess what the user prefers.

3. **Pick the seats.** As many as the count, chosen so they would genuinely disagree on *this*
   question: each seat is a stance (what it values, what it fears), written in two sentences.
   One seat always attacks the framing (which pains are real, which are self-inflicted, whether
   this is the right question) and still says what it would build. Done when no two seats would
   give the same answer.

4. **Dispatch.** One `general-purpose` subagent per seat, all in one message. Each prompt is
   the pitch, then `Your seat:` and the stance, then the ask: a concrete, opinionated answer
   rather than a survey of options; what it would deliberately leave out; the one risk in its
   own answer; under 450 words. Blind seats are told to use no tools and just think; grounded
   seats get the paths and stay read-only.

5. **Synthesize.** Read every answer against the conversation, then report:

   - **Seats**: one line each.
   - **Pitch**: quoted in full, so the user can judge how blind it was.
   - **Where they agree**: each shared point, and how it compares with the conversation
     (independent confirmation, or a challenge to it). A table when there are several.
   - **Worth taking**: ideas the conversation does not have yet, each with its seat.
   - **Where I would not follow**: each disagreement, labelled *they knew less* (name the
     context the pitch did not give them) or *they may be right* (the conversation is the one to
     reconsider).
   - **Where they moved me**: the positions you held that changed, and why. "None" when none
     did.

   Synthesis, not transcripts: quote a seat only for a line worth keeping as written. Done when
   every answer's main claim sits under one of the headings.

## Ending

The synthesis is the end of the council. Start no work from it: the conversation goes back to
the mode it was in (a brainstorm continues as a brainstorm). Close on one question about the
finding that matters most.
