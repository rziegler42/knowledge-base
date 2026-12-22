# Bring library.md and the engine README in line with the code

Status: Completed
Created: 2026-12-22
Candidate: none (corrections of two documents to what the code does, found by the reviews of earlier plans)
Specs: library.md

## Goal

Reviews of the plans of December found places where `docs/specs/library.md` and `engine/README.md` say something the code no
longer does, each left because it was outside the plan under review. When this plan is done, each place listed under Scope says what
the code does, and nothing in `engine/kb` has changed, so the crawl approval still covers the code.

## Scope

**`docs/specs/library.md`** (Increment A):

1. The first constraint, after "and `problem-search --names` also to the chat model of the `problem-names` task, on the same server",
   adds "; the helper does not give that option as of this writing", as `knowledge-base.md` already says. The bullet keeps every
   phrase `test_package.py` checks in it, and gains no "exception".
2. The bullet "The two backup commands, and proposals, are explicit exceptions to the rule that agent-safe means reads only." becomes
   "The two backup commands, and proposals, are not reads: an agent runs them as it runs the other commands the module declares, at
   the level the owner sets for each (the first constraint)." The rest of the bullet (a backup command changes the library's state, a
   proposal records a suggestion, neither applies a change to content) is unchanged. The rule that agent-safe means reads only was
   replaced on 2026-12-21 by the first constraint's rule.
3. The row "Used note" of the table of actions keeps its design and adds "(as built: an agent through the `kb` helper, the project its
   own claim, because tokens are not built; `reading.md`)".
4. The "Retention" bullet keeps its agreed rule and adds a sentence of what is built: "As built for used notes
   (`engine/kb/usednotes.py`): they are kept in the index root of this machine, 180 days and at most 100,000 notes; `used report` and
   `used clear` are the owner's, and the helper refuses them."

**`engine/README.md`** (Increment B):

5. The `card-show` bullet adds what `--agent` prints, as `engine/kb/__main__.py` does since commit 4f7dd47: the text of the card
   first, then its facts, and of how the card was made only `support_check` (the items put to the support check and how many it found
   supported, or `not checked`); the records of the model calls (`made`) are left out.
6. "The citation line" bullet states the ways a card's citation differs from a read's as `read.py` and `catalog.citation_of` give them:
   for an arXiv paper a card gives the identifier only, where a read adds the PDF address, or the abstract address when there is none;
   a card keeps only a web address with no user name (a read says `non-web address` for another); a card does not fall back, as a read
   does, to the address an earlier catalog recorded for a book loaded from it (`origin.url`); and a card keeps an address to 300
   characters, a read to 500.
7. The agent topic commands: *renew* says "A loaded, unserved or fulfilled topic becomes outstanding again", and *list* gives the
   `state` of a live topic as `outstanding`, `loaded`, `unserved` or `fulfilled`, as `agenttopics._listed` gives it.

## Non-goals

- Any file under `engine/kb`, docstrings included: the docstring of `catalog.citation_of` and the docstrings that list the finished
  topic states wait for the next engine change (see "Deferred work").
- A change of direction in either document: the design of tokens, the table's levels and the agreed retention stay as they are.
- `docs/specs/weave.md` and the default shelf, which needs the owner's decision on the field distance first.

## Assumptions and constraints

- Each statement was read in the code on 2026-12-22 at commit 5abfd9e: `docs/specs/knowledge-base.md` (the helper and `--names`),
  `package/kb/helper/kb` (the used commands), `engine/kb/usednotes.py`, `engine/kb/__main__.py` and `card.support_check`,
  `engine/kb/read.py` and `catalog.citation_of`, `engine/kb/agenttopics.py`. A statement that the code turns out not to bear is left
  and recorded in the Result.
- The tests are run from the root of the tree with the pinned environment, as `engine/README.md` documents:
  `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -W error::ResourceWarning -m unittest engine.tests.<module>`, written
  `PY` below.

## Completion criteria

1. Each of items 1 to 7 is in the document, read in the diff against the code it names.
2. `test_package` passes, with the constraint and README checks it holds.
3. No file under `engine/kb` changed, and `crawl-status` says the approval covers the code.

## Increments

### Increment A — library.md

**Outcome:** scope items 1 to 4.
**Dependencies:** none.
**Affected areas:** `docs/specs/library.md`.
**Steps:**
1. Make the four edits as worded under Scope.
**Verification:** from the root of the tree, `PY engine.tests.test_package`; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-22-bring-library-md-and-the-engine-readme-in-line-with-the-code#A`.

### Increment B — The engine README

**Outcome:** scope items 5 to 7.
**Dependencies:** none.
**Affected areas:** `engine/README.md`.
**Steps:**
1. Make the three edits as described under Scope, in the README's own wording around them.
**Verification:** from the root of the tree, `PY engine.tests.test_package`; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-22-bring-library-md-and-the-engine-readme-in-line-with-the-code#B`.

## Verification for the plan as a whole

Each increment's verification stands; the two touch different files. After B, `git diff --stat` of the two commits shows only the two
documents, and `crawl-status` says the approval covers the code.

## Risks and sensitive actions

None identified: two documents change, no code and no setting.

## Review record

- Reviewer: the `reviewer` agent (read and search only), round 1 of 3, exchange 1 of 6, over Increments A and B together; no
  blocking finding in either.
- Applied: none; each edit matches the approved wording, and the reviewer read each against the code it names (`knowledge-base.md`,
  the helper, `usednotes.py`, `__main__.py`, `card.support_check`, `read.py`, `catalog.citation_of`, `agenttopics.py`) and found it
  borne out, and the first constraint still holds what `test_package` requires.
- Not applied, as each would go past the wording the owner approved; left for the owner:
  - A1: the first constraint allows reads and the owner-run commands the module declares, and the backup commands are agent-safe at
    `none` and not yet declared by the module, so the reference "(the first constraint)" of the reworded bullet covers them only
    loosely. Both are proposed design, not built.
  - A2: as built, notes past 180 days are deleted at the next stored add, and at 100,000 notes an add is refused rather than the
    oldest dropped.
  - B1: *list* says "for a live topic", but an expired or removed topic that was loaded, unserved or fulfilled still shows that
    state (the sentence predates the plan).
  - B2: a fifth difference of a card's citation: when the final address is dropped (a user name, or not a web address) and the
    address asked is clean, the card cites the address asked where a read says `non-web address`.
  - B3: a read also falls back to the abstract address when the PDF address cannot be shown, not only when there is none.
  - B4: in the `--agent` JSON, `untrusted`, `book_id` and `version_id` come before the text.
  - B5: the nearby sentences on renewing a finished topic use "finished" for loaded or unserved only, though the code bounds and
    records the renewal of a fulfilled topic alike.
- Security, outside this plan (engine code): in the case of B2, a card search result carries the address asked, cut of its query and
  fragment only, while `card-show --agent` withholds that address because an address asked before a redirect can hold a token. Read
  in `card.py` and `catalog.citation_of` and confirmed by reading; no stored version in that state was looked for.

## Deferred work

- The docstring of `catalog.citation_of` (the arXiv address and `origin.url`) and the docstrings that list `loaded` and `unserved` as
  the only finished topic states: engine files, whose change voids the crawl approval, so they go with the next engine change.

## Result

- Increment A, commit f2cf4cb: scope items 1 to 4 in `docs/specs/library.md`, as worded, two lines reflowed. Verification:
  `engine.tests.test_package`, Ran 310 tests, OK (skipped=181); `wb run code-work check`, no problems.
- Increment B, commit 1a5d8c4: scope items 5 to 7 in `engine/README.md`. Verification: the same two checks, the same results.
- The plan as a whole: `git diff --stat 5abfd9e HEAD` shows the two documents only (21 insertions, 14 deletions); `crawl-status`
  says the approval covers the code (`"covered": true`). Every statement of the Scope was borne out by the code; none was left.
- Review: see the review record; the findings not applied and the security observation are left for the owner.
