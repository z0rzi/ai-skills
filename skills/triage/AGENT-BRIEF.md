# The `## Brief` section

The last section of a `ready-to-implement` or `ready-to-spec` Ticket. The agent that builds
the Ticket, or writes its spec, works to the Brief: the rest of the Ticket is context, the
Brief is the contract.

## Template

```markdown
## Brief

**Summary:** one line: what has to happen.

**Current behaviour:** what happens now. For a bug, the broken behaviour and how to
reproduce it.

**Desired behaviour:** what happens once the work is done, edge cases and error cases
included.

**Key interfaces:**
- `TypeName`: what changes and why
- `functionName()`: what it returns now, what it should return

**Acceptance criteria:**
- [ ] One checkable behaviour
- [ ] Another one

**Out of scope:**
- The neighbouring thing that stays as it is
```

**Acceptance criteria are required**: `tickets check` refuses a Brief without one
`- [ ]` line. `Key interfaces` and `Out of scope` are dropped when they would be empty.

## Rules

A Brief may wait for weeks while the code moves under it, so write it to last.

- **Behaviour, not procedure.** Say what the system does afterwards; the agent reads the
  code fresh and chooses how. "With no argument, `/triage` lists the Tickets that need
  attention", not "add a branch in the main handler".
- **Names, not places.** Name the types, functions and config shapes involved. File paths
  and line numbers go stale: leave them out.
- **Criteria an agent can check alone.** Each one is a behaviour with a visible result ("a
  description over 1024 characters is cut at the last word boundary"), never a wish ("the
  truncation works"). Together they cover the whole desired behaviour: when all are ticked,
  the work is done.
- **A check only the user can do** (on a device, by eye) is still a criterion: write it as
  `- [ ] **User:** ...`.

## Example

```markdown
## Brief

**Summary:** a description cut at the length limit ends in the middle of a word.

**Current behaviour:** a skill description over 1024 characters is cut at exactly 1024,
whatever is there ("Use when the user wants to confi").

**Desired behaviour:** the cut falls on the last word boundary before the limit, and "..."
is appended.

**Key interfaces:**
- The `description` field of `SkillMetadata`: same type; the code that fills it respects
  word boundaries

**Acceptance criteria:**
- [ ] A description under 1024 characters is unchanged
- [ ] A longer one is cut at the last word boundary before the limit and ends with "..."
- [ ] The result, "..." included, is at most 1024 characters

**Out of scope:**
- The limit itself
```
