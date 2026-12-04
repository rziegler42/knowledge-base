# Describe fit together by halves in the README, the skill and the walk spec

Status: Completed
Created: 2026-12-04
Candidate: none (a correction of the documents that follows from the plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`)
Specs: docs/specs/theme-walk.md, docs/specs/weave.md

## Goal

The plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has` let a theme join the weave of *fit together* by
the half it has. Its code and `docs/specs/weave.md` describe the result, but three other documents do not:

- `engine/README.md` does not say that `show --kind fit-together` gives a theme its `halves` and `halves_note`. Its walk paragraph does
  not name `skipped_provider_only`.
- The skill `walk-from-themes` names the passed-over counts without `skipped_provider_only`. It does not name the notes
  `found_provider_only` and `from_provider_only`.
- `docs/specs/theme-walk.md` does not mention the count or the two notes.

When the plan is done, each of the three says what the engine does, in the engine's own names.

## Scope

- `engine/README.md`: the fit-together *Show* and *Repair* bullets, and the walk paragraph.
- `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`: the sentence on what the header says.
- `docs/specs/theme-walk.md`: the bullet "The kinds, and the direction of a step".

## Non-goals

- Any change to code or tests. The documents follow `engine/kb/weave.py` and `engine/kb/walk.py` as they are at `46c15d5`.
- Whether a fit-together walk should start only from themes whose needs matched (a separate question for the owner).
- Any other text of the skill.

## Assumptions and constraints

- What the documents say is taken from the code:
  - `walk.py`, `starting_themes` and the notes `found_provider_only` and `from_provider_only`;
  - `weave.py`, `show` with `halves` and `halves_note`, and the repair by halves.
- An edit to the skill changes the package. The owner approves and re-renders it in the project that installs it, in a terminal.

## Completion criteria

1. The three documents name `skipped_provider_only`, `found_provider_only` and `from_provider_only` where they list the walk's counts
   and notes. The README names `halves` and `halves_note` under *Show*, and the repair by halves under *Repair*.
2. Every statement matches the code, checked by the reviewer against `walk.py` and `weave.py`.
3. The skill's own tests pass.

## Increments

### Increment A — Bring the three documents up to date

**Outcome:** the README, the skill and the walk spec describe fit together by halves as the engine does it.
**Dependencies:** none.
**Affected areas:** `engine/README.md`; `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`; `docs/specs/theme-walk.md`.
**Steps:**
1. README:
   - *Show*: a theme of fit together has `halves` (`both`, `provider_only` or `needer_only`) and a `halves_note` that says which links
     it can have.
   - *Repair*: a theme is linked again by the halves it has now.
   - Walk paragraph: a result that only provides is counted as `skipped_provider_only`. The note `found_provider_only` then says to ask
     about what is needed, and `from_provider_only` says a `--from` REF only provides.
2. Skill: add `skipped_provider_only` to the list of counts in the header, and the two notes, in one or two sentences.
3. Walk spec: the same, in the bullet on the kinds.
**Verification:** `python -m unittest tests.test_package.WalkSkillTests` from `engine/`; `wb run code-work check`; `git diff --check`;
the text read back against the code.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-04-describe-fit-together-by-halves-in-the-readme-the-skill-and-the-walk-spec#A`.

## Verification for the plan as a whole

Increment A's recorded verification.

## Risks and sensitive actions

- **The package** (`package/kb`): the skill edit needs the owner's approval and re-render in the project that installs it.

## Review record

- **Increment A**, by the `reviewer` agent (model not reported): 1 round of 3, outcome "no blocking findings".
  - Applied: the skill and the README now say that a provider-only theme that waits to be linked again is counted as waiting, not
    as `skipped_provider_only` (checked against `walk.py`, where the check of waiting comes first).
  - Not acted on: a question whether a reader could take provider-only themes for left-out ones. The text does not say so, and the
    reviewer asked for no change.
  - Left for the owner: the approval and re-render of the `kb` package in the project that installs it, in a terminal.

## Deferred work

None.

## Result

- **Increment A, 2026-12-04, done.**
  - Changes:
    - `engine/README.md`: *Show* names `halves` and `halves_note`; *Repair* says how it takes themes by halves; the walk paragraph
      names `skipped_provider_only` with its exception for a theme that waits, and the notes `found_provider_only` and
      `from_provider_only`.
    - The skill `walk-from-themes`: the header paragraph names the same count, its exception and the two notes.
    - `docs/specs/theme-walk.md`: the bullet on the kinds names the same.
  - Verification run after the review fix: `python -m unittest tests.test_package.WalkSkillTests` from `engine/`: 34 tests OK;
    `wb run code-work check`: no problems; `git diff --check`: clean. The text was read back against `walk.py` and `weave.py` by the
    reviewer.
  - Not run: nothing wider, since no code changed.
  - The plan as a whole is complete with this increment.
