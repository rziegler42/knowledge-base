# Correct what the card spec and the README say of shelves and setting aside

Status: Completed
Created: 2026-12-03
Candidate: none (a correction that follows from findings: three passages state what stopped being true on 2026-11-20)
Specs: docs/specs/card.md

## Goal

The card spec and the engine README say what is true now. Most books are on named shelves, though every card still says
`default`. And whether the books of the problem's own field are set aside depends on what the owner asked for, as step 5 of the skill
`pose-a-problem` says.

## Scope

- `docs/specs/card.md`:
  - "What a card holds", the bullet on a card's `shelf`, which says "the 20 books moved so far";
  - "Built in the engine", the paragraph on `problem-search`, which says "every shelf is `default`".
- `engine/README.md`, the paragraph on `problem-search`:
  - "every shelf is `default`", and "so the caller sets aside the books of the problem's own field" without a condition;
  - the paragraph on the skill `pose-a-problem`, which says the skill tells the agent to "set aside the books of the problem's own
    field" without a condition.

## Non-goals

- Any code, test, skill or roadmap. The roadmap line the README item mentions is the owner's.
- Making the cards again so that they carry the new shelf.

## Assumptions and constraints

- **Counted on 2026-12-03,** read only, at commit `dde1697` with Python 3.15.0, by a command outside the repository over the library's
  root files and cards:
  - of 2,065 active books, 1,921 are on 400 named shelves and 144 on `default`;
  - all 2,047 cards that could be read say `default`, including the cards of all 1,921 moved books.
  - That is the measurement the corrected text states, with its date. The script's hash is recorded in the Result.
- **What the code does,** read at `dde1697`: `card.py` takes the card's shelf from the root file when the card is made, and a card is
  never edited. `problem-search` sets nothing aside by field.
- **What step 5 of `pose-a-problem` says,** at `dde1697`: set the own field's books aside for a request of ideas from other fields; keep
  them as the answer for a question in a field the library is mainly about; keep both groups when it cannot tell.
- **The bullets are `[proposed]`.** Correcting a stated fact to match the code and the library is not a change of direction.

## Completion criteria

1. No passage of the four says "20 books moved so far" or "every shelf is `default`".
2. Each says why no card names a field: a card's shelf is the one at the time it was made, and every card says `default` today, with
   the counts and their date. A shelf is not a field.
3. Each passage on setting aside says that it depends on what the owner asked for, as step 5 of `pose-a-problem` does.

## Increments

### Increment A — The four passages

**Outcome:** criteria 1 to 3.
**Dependencies:** none.
**Affected areas:** `docs/specs/card.md`, `engine/README.md`.
**Steps:**
1. Edit the four passages.
2. Search the two files and the other specs for "every shelf is `default`", "moved so far" and an unconditioned "sets aside the books
   of the problem's own field". Correct a hit in these two files; record a hit elsewhere as deferred.
3. Get a review by the `reviewer` agent, and judge and record its findings.
4. On the owner's word, commit with the trailer `#A`.
**Verification:** step 2's search, as one `grep` over `docs/` and `engine/README.md`; and `wb run code-work check`. No engine file
changes, so the crawl approval is not touched.
**Evidence:** one local commit with the trailer
`Plan: 2026-12-03-correct-what-the-card-spec-and-the-readme-say-of-shelves-and-setting-aside#A`.

## Verification for the plan as a whole

A's recorded verification is the plan's.

## Risks and sensitive actions

None identified: the change is text only, in two documents.

## Review record

Empty until a review is asked for.

## Deferred work

- Making the cards again, so that each carries its book's shelf.

## Result

### Increment A

Approved on 2026-12-03 (digest c8339f3626fdb5402eee7d912d4efcb9), on the owner's word "Commit, approve, implement".

**The count,** made again before the edits by a script outside the repository (sha256
5ae7d5c8e3eda5a18b3ac7fa85f159338431afab305d58e5f16843c35d662777), at `a517664`, Python 3.15.0, read only: 2,065 active books, 144 on
`default`, 1,921 on 400 named shelves; 2,047 cards read, all `default`, the cards of the 1,921 moved books among them.

**Step 1.**
- `docs/specs/card.md`, "What a card holds": "the 20 books moved so far still have cards that say `default`" is replaced by the
  dated count.
- `card.md`, the `problem-search` paragraph: "(every shelf is `default`)" now says that a shelf is not a field, and that a card's shelf
  is the one its book had when the card was made, `default` on every card today.
- `engine/README.md`, the `problem-search` paragraph: the same parenthesis, and the caller now decides from what the owner asked for, as
  step 5 of `pose-a-problem` says.
- `engine/README.md`, the paragraph on the skill: "set aside the books of the problem's own field or keep them as the answer, as the owner
  asked".

**Step 2, the search** (`grep -rn -i` over `docs/`, `engine/README.md`, `README.md` and `package/` for the three phrases):
- No hit is left in the two files but the new, conditioned sentences.
- The hits in plans are records and stay as written. The skill's own step 5 is the source the text follows.
- One hit elsewhere: `docs/specs/shelf.md`, the move bullet, says the store rewrote the root files of "the 20 books moved so far" byte
  for byte but for the shelf. That was a check of the first 20 books, now stale in its "so far". It is outside this plan's two files and
  is left for later (an item on the owner's list).

**Step 3, the review.** The `reviewer` agent, 1 round of 3. Recommendation: no blocking findings. It found the changed sentences true of
`card.py`, `problem.py` and step 5 of the skill. Applied:
- F3: the new text gave two of step 5's three cases; each passage now also says that when the caller cannot tell it keeps both groups
  under two headings.
- F4: the `problem-search` paragraph of `card.md` said "today", which goes stale; it now says "as counted on 2026-12-03", and points to
  the bullet that holds the counts, as the README points to the spec.
Deferred, with an item on the owner's list:
- F1: the top-level `README.md` says without a condition that the caller sets aside the books of the problem's own field, and that the
  skill tells the agent to set aside its own field. The search of step 2 missed it: one phrase wraps across two lines and the other uses
  other words, so the Result's "one hit elsewhere" was incomplete.
- F2: the docstring of `engine/kb/problem.py` says the same; a change there voids the crawl approval, so it waits for other engine work.

**Verification:** the search of step 2 again over the two files, with no stale phrase left; `wb run code-work check`.
