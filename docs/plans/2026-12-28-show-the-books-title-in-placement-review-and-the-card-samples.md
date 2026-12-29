# Show the book's title in placement review and the card samples

Status: Completed
Created: 2026-12-28
Candidate: none (a follow-up of the plan `2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex`, which left these readers out)
Specs: card.md

## Goal

A card made while its book had no title keeps an empty title, and a card is never edited. The plan
`2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex` made the catalog, the theme vectors and `card-show` show the book's
title now for such a card, through `card.with_book_title`. `place-review`, `place-apply` and `card-sample` still show the card's own,
empty title. When this plan is done, those three show the book's title too, as the others do.

## Scope

- `place-review`: the book's title in the book-by-book review (`_show`) and in the list that `--accept-picks` shows and hashes.
- `place-apply`: the title of each item of its preview.
- `card-sample`: the `title` of each item it writes to `items.json` (and so to `calibration.json`).
- `docs/specs/card.md`: the sentence that names these readers as still showing the card's own title.

## Non-goals

- The text that `place-propose` sends the model, and the hash of that text that each proposal keeps (`text_sha256`). Both keep the
  card's own title, so no proposal turns stale and no model is called again (the owner's choice, 2026-12-28).
- Any other field shown in these readers (the address, the summary, a shelf, a reason).
- Changing a card file, making a card again, or changing a proposal, a confirmation or a sample already written.
- Other readers of a card's title (the theme extraction and reflag prompts, which run only when themes are extracted again).

## Assumptions and constraints

- `card.with_book_title(store, made, root)` gives a copy with the book's title, cleaned as `card.mechanical` cleans a title (at most
  500 characters), for a card with an empty title; and `made` itself for a card with a title, a root that is not a mapping or a book with
  no title. Each reader then cleans the title as it does today (`placereview.safe`, 300 characters; `placeapply._clean`).
- `card-sample` checks an item's title is text of at most 500 characters (`cardsample.py`, the item check); the copy meets it.
- A book whose root file cannot be read is never shown with a card's title today, and this plan does not change that: `place-review`
  counts its proposal as stale (`placement.select` reads the root), `place-apply` leaves it out, and `card-sample` reads each book's root
  before it draws a card, outside any handler, so a root it cannot read stops the sample with an error. The shown title comes from a root these commands have read. In `place-review`, which reads the root again
  to show it, a read that fails there (the file changed in between) gives the card's own title rather than an error.
- The digest of `place-review --accept-picks` and of `place-apply` covers every shown field, the title included. A book whose title is
  filled in between the owner's preview and the apply therefore changes the digest, and the apply refuses until the owner previews again.
  That is the digest's purpose; nothing is changed about it.
- The plan changes `engine/kb/`, so the crawl approval is void from the commit until the owner runs `crawl-approve`. The work is built in
  a worktree and copied to main in one sitting while no crawl run is in progress.

## Completion criteria

1. For a card made with no title whose book now has one, `place-review` (book by book and `--accept-picks`), `place-apply` and
   `card-sample` show the book's title; for a card with a title they show the card's own.
2. The text `place-propose` sends and its `text_sha256` are unchanged for such a card, and a proposal made before the change stays current.
3. No card file changes.
4. `card.md` names the readers that show the book's title and no longer lists these three as showing the card's own.

## Increments

### Increment A — The book's title in place-review and place-apply

**Outcome:** `place-review` and `place-apply` show the book's title for a card made with none; the text sent to the model is unchanged.
**Dependencies:** none.
**Affected areas:** `engine/kb/placereview.py`, `engine/kb/placeapply.py`, `engine/tests/test_placereview.py`,
`engine/tests/test_placeapply.py`, `docs/specs/card.md`.
**Steps:**
1. Write the tests first and see them fail: for a book whose card was made with an empty title and whose root now has a title, the
   book-by-book review prints the book's title, the `--accept-picks` list holds it (and its digest differs from the one with the card's
   title), and the `place-apply` preview item holds it; a card with a title shows its own though the book was renamed; in `place-review`,
   a root read that fails only when the title is taken (the read patched to raise there) shows the card's own title; the proposal of that book stays current (`placement.is_current` with the item built today),
   and the card file is unchanged.
2. In `placereview._show` and the list of `--accept-picks`, read the book's root (`store.read_book`, a `KbError` giving none) and take
   `card.with_book_title(store, made, root)` before the title is cleaned and shown; in `placeapply._item`, use the root it is given.
3. In `card.md`, say that `place-review` and `place-apply` show the book's title, and that `place-propose` sends the model the card's own.
**Verification:** `test_placereview`, `test_placeapply`, `test_placement` and `test_card`, run with the engine's Python and
`KB_CONFIG_DIR` set to an empty folder; deliberate breaks of each call site, each caught.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-show-the-books-title-in-placement-review-and-the-card-samples#A`.

### Increment B — The book's title in the card samples

**Outcome:** each item that `card-sample` writes carries the book's title for a card made with none.
**Dependencies:** none.
**Affected areas:** `engine/kb/cardsample.py`, `engine/tests/test_cardsample.py`, `docs/specs/card.md`.
**Steps:**
1. Write the tests first and see them fail: a sample drawn from a card made with an empty title, whose book now has a title, lists that
   title for each of its items in `items.json` and `calibration.json`, and the files pass the sample's own item check; a card with a title
   lists its own; the card file is unchanged.
2. In `cardsample._cards`, keep the root that it already reads for each book and put the copy from `card.with_book_title` into the
   groups it returns in place of the card, so the `title` written is the shown one; the key and the text of each item are unchanged.
3. In `card.md`, add the card samples to the readers that show the book's title, and remove the sentence that says they show the card's own.
**Verification:** `test_cardsample`, `test_loadedsample` and `test_card`, run as in A; deliberate breaks, each caught.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-show-the-books-title-in-placement-review-and-the-card-samples#B`.

## Verification for the plan as a whole

A and B change separate modules and tests; each one's recorded verification stands. Both edit `card.md`, so B rereads the sentence A
wrote. After the copy to main, the tests of both increments are run once more there. No wider run: the change is to what three commands
show, and the text sent to the model is tested as unchanged.

## Risks and sensitive actions

- The crawl approval is void from the commit until the owner runs `crawl-approve` (the engine's code is fingerprinted).
- A preview the owner read before a title was filled in no longer matches its digest; the apply refuses and the owner previews again.

## Review record

- Reviewer: the review engine's peer review, bridge `ask-codex`, model `gpt-6.1-terra` (profile `standard`). Rounds: 2 of 3; converged
  in round 2 (no meaningful changes).
- Applied, R1-F1 (major): the plan said each reader shows the card's own title when the book's root cannot be read, but none of the three
  lists such a book. The assumptions now state what each does, and the test of a failing read is limited to `place-review`'s second read.
- Applied, R2-F1 (minor): `card-sample` stops with an error on a root it cannot read rather than leaving the book out; the plan says so.
- Rejected: none. Left for the owner: the approval.

## Deferred work

None yet.

## Result

- Approved by the owner on 2026-12-28 (`wb approve-plan`, level `ask`; region `90ebf1ee…08c1`). Built in a worktree from `9ddaea5`.

### Increment A

- Built: `placereview._shown_title` (reads the root again; a `KbError` gives the card itself) used in the book-by-book review and in the
  list of `--accept-picks`; `placeapply._item` takes `card.with_book_title` with the root `_judge` read; the `card.md` bullet names both and
  says `place-propose` still sends the card's own title. An existing test's stand-in for the `card` module gained `with_book_title`.
- Verification: the new tests first: 3 failed for the missing behaviour; the titled-card and failing-reread tests passed before the change,
  as behaviour that must hold. `test_placereview`, `test_placeapply`, `test_placement` and `test_card`: 349 tests, OK. 7 deliberate breaks
  (each call site removed, a failing reread raising, the book's title shown over a card's own in each module, the text sent to the model
  taking the book's title): all 7 caught. After the review, `test_placereview` again: 86 tests, OK.
- Review: the `reviewer` agent, 1 round, no blocking finding. Applied: the test now checks the proposal with `placement.is_current`, as
  step 1 says, and that the card's title is still empty. Not changed: the card file is checked through `card.read` (which checks the
  card against its hashes) rather than byte for byte; the failing-reread test finds its target by the helper's name, and fails loudly if
  that name changes.

### Increment B

- Built: `cardsample._cards` keeps the root it reads for each book and puts the copy from `card.with_book_title` into the groups, so each
  item's `title` in `items.json` and `calibration.json` is the shown one; the key and the text of each item are unchanged. The `card.md`
  bullet adds `card-sample` and drops the sentence that the samples show the card's own title.
- Verification: the new test seen failing first (an empty title in both files). `test_cardsample`, `test_loadedsample` and `test_card`:
  214 tests, OK. 3 deliberate breaks: the card's own title used, and the book's title shown over a card's own, both caught; updating the
  card read into memory in place was missed, as it must be: `card.read` gives a new mapping each time, nothing in `cardsample` writes a
  card, and the test rereads the card file and finds its title still empty. After the review, `test_cardsample` again: 91 tests, OK, and
  the two breaks caught again.
- Review: the `reviewer` agent, 1 round, no blocking finding. Applied: the test did not show the title in `calibration.json` (the subset
  could miss the untitled book); the calibration subset is now the whole sample and each file must hold both books with their titles.

### The plan as a whole

- A and B change separate modules and tests; each one's recorded verification stands. B reread and changed the `card.md` sentence A wrote.
  The tests of both increments are run once more in main after the copy.
- The crawl approval is void from the copy to main until the owner runs `crawl-approve`.
