---
name: commit
description: Commit the current changes in the repo's own commit style, when the user asks to commit.
---

Commit exactly like this repo already commits: one short subject line, plus a body only when
there is a **why** the diff can't show. Most commits have no body.

The subject is a **label**, not a sentence. Write it like a dev scribbling in a terminal:
telegraphic, abbreviated, no grammar ceremony.

## Steps

1. `git status` — see what's staged, modified, untracked. If there's unfamiliar in-progress
   work you didn't just produce, stop and ask before touching it.
2. `git log -10 --pretty=format:'%s%n%b'` — read the last 10 commits to learn THIS repo's
   real convention: prefix style (`type(scope) subject`, `type(scope): subject`, no prefix at
   all...), language (French/English/other), typical length, abbreviations it already uses,
   and the tone of any bodies. Do not assume Conventional Commits — match what's actually
   there, even if it's inconsistent commit to commit.
3. `git diff` (staged and unstaged) — understand what actually changed, to name the right
   thing in the subject.
4. Stage the relevant files by name (never `git add -A` / `git add .` blindly). Run `git status`
   again after staging and check for anything suspicious — secrets, unrelated files — before
   committing.
5. Write the subject, in the style/language found in step 2.
6. Count the characters of the full subject (prefix included). Target **<= 75**, hard ceiling
   **100**. Over 75 → cut words, don't rephrase into something longer. Keep cutting in this
   order: articles (`le/la/les/un/des/the/a`) → linking verbs (`est`, `permet de`, `is`) →
   prose connectors (`et`/`ainsi que` → `+`, `vers`/`pour` → `->`) → long nouns → scope words
   the prefix already carries.
7. Decide on a body (see Body below), and run the delete test on it.
8. Commit via a HEREDOC so formatting can't get mangled (drop the blank line and body when
   there is none):
   ```
   git commit -m "$(cat <<'EOF'
   <subject>

   <body>
   EOF
   )"
   ```
9. `git status` to confirm the commit landed and nothing unexpected remains staged.

## Subject style

Terse and ungrammatical is CORRECT here, not sloppy:

- **No articles.** `widget Ventes mois`, not `le widget des Ventes par mois`.
- **No sentence capitalization**, no trailing period (unless the repo's own history has them).
  Proper nouns and UI labels keep their own casing.
- **Arrows and symbols welcome**: `->` for a transformation/move, `+` for "and", `/` for
  alternatives. `brouillon -> publié`, `Mo -> Go`.
- **Keyboard characters only** (subject and body). Letters (accented ones included:
  `é à ç ô`), digits, and the punctuation printed on a keyboard:
  `- _ + = / \ ( ) [ ] { } . , ; : ! ? ' " * % & # @ < > |`.
  No uncommon unicode: write `...` not `…`, `x` not `×`, `->` not `→`, `-` not `—`, `'` not `’`.
- **Abbreviate freely**, especially with the domain's own shorthand (`cmd`, `fact`, `conf`,
  `migr`, `refacto`, `maj`, `suppr`, `MAJ`).
- **Drop the mechanism**, keep the outcome. `widget X créé visu Y` beats `l'ajout du widget X
  embarque et connecte la visu Y`.
- **No explanatory clause.** No `pour que...`, `afin de...`, `so that...`, no participial tail
  (`en s'appuyant sur...`). If the why needs a clause, it goes in the body.
- Name things, don't narrate them: nouns + a bare verb, not a subject-verb-object sentence.

Example — same change, before/after:

```
KO feat(dashboard): l'ajout du widget Ventes par mois embarque et connecte les Retours par mois
OK feat(dashboard): widget Ventes mois créé visu Retours par mois
```

## Body

The diff already says _what_ changed. The body carries only the **why** a reader in six
months can't recover from the code, and it earns its place with one of:

- the problem or constraint that forced the change (the symptom, an upstream limitation,
  the user's requirement);
- an alternative that was tried or considered, and why it lost;
- a cost or downside the change accepts;
- a breaking change or a manual step (migration, re-login, reboot).

Take the why from the session: what the user said, the ticket or spec, what was tried and
failed. When the diff is the only source, write no body: a why inferred from code is a guess.

Shape: one paragraph of 1-3 short, plain sentences, wrapped at 72 columns, in the subject's
language and terseness. A second paragraph only for a separate point. A list only when the
content is truly parallel items.

**Delete test**, sentence by sentence: delete it if the subject or the diff already says
it, if it describes the change rather than the reason, or if it judges the change rather
than stating a fact. What survives is the body; if nothing survives, there is no body.

```
KO
noctalia: screen-off plugin, screens off after 10 min even with caffeine

This commit adds a screen-off plugin to Noctalia. It enhances power
management by ensuring screens turn off after 10 minutes, even when
caffeine is enabled, providing a more robust experience.

OK
noctalia: screen-off plugin, screens off after 10 min even with caffeine

Caffeine blocks idle for the whole session, so the screens stayed lit
all night during long builds. The plugin cuts the outputs only; the
session stays awake.
```

## Rules

- No footer, no `Closes #x` unless the repo's own last-10 convention actually uses trailers —
  then match it. No "Generated with Claude Code" / AI attribution.
- Step 2 is not optional — never invent a prefix style the repo doesn't actually use.
- Step 6 is not optional — an uncounted subject drifts long every time.
- Step 6 also checks the characters: anything outside the keyboard set above gets replaced
  before committing.
- Never `--no-verify`, never amend, never force anything.
- Never push, never open a PR/MR — this skill only commits locally.
- If the diff spans clearly unrelated concerns, say so and ask before bundling them into one
  commit instead of silently picking one.
