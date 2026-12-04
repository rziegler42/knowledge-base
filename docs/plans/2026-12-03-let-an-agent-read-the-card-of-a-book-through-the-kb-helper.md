# Let an agent read the card of a book through the kb helper

Status: Completed
Created: 2026-12-03
Candidate: none (small: offers an existing read-only engine command to the agents the package already serves, after two outside uses found most walk leads were noise that an agent could only judge by reading passages)
Specs: docs/specs/card.md

## Goal

An agent in another project can read the card of a book it was given (by `search`, `problem-search` or `theme-walk`) with
`wb run kb card <book> [--version v<N>]`, and the skills that hand an agent books or leads tell it to read the card first, to drop a weak
lead cheaply, and to read a passage before relying on a book it keeps. The card holds the book's summary, key ideas, problem, approach,
needs, provides and where it would not work, which is what an agent needs to judge a lead and what a passage alone does not give. A card
of the current form marks its items stated (with a quote from the book) or inferred; a card of the earlier form says its items are not
marked (`grounding: not checked`), and a field can be empty. The card an agent gets keeps the rules `read` and `search` keep today: no book that is not active, and of
the source no address that a citation does not show.

## Scope

- The engine's `card-show` (`engine/kb/__main__.py`): an option `--agent` that refuses a book that is not active, as `read` does, and
  keeps of the card's source only what a citation shows (the final address when there is one, else the address asked; the address asked
  is left out when a final one exists).
- The helper `package/kb/helper/kb`: a fifth argument `card`, which takes a book identifier and an optional `--version`, and starts
  `card-show --agent` with a fixed argument list, under the same settings, environment, time limit, cleaning, cut and framing as `read`.
- The declaration `package/kb/module.json`: `card` added to the arguments of the command `kb`, and its description.
- The skills `walk-from-themes` (steps 3 and 6) and `pose-a-problem` (step 6): read the card of a lead's or a book's book, of the version
  the lead or the result gave, before searching for a passage; drop on the card's evidence; still read a passage before relying on one that
  is kept; go on to a passage when a book has no card. `find-a-passage` gets one line naming `card`.
- The tests in `engine/tests/test_cardmake.py` and `engine/tests/test_package.py`.
- The documents that list what the helper offers: `README.md` (the line on the package), `engine/README.md` (the `card-show` paragraph
  and the lists of the helper's arguments), `docs/specs/card.md` (how an agent reaches a card) and the helper's docstring and usage line.

## Non-goals

- Offering `theme-search`, `card-search` or `--generation` of `card-show` through the helper.
- The card's `shelf` of a moved book, which can be the old shelf (an item on the owner's list); the skills tell the agent not to rely on
  the shelf.
- Leaving out of the agent's card the record of how it was made (task, model and prompt-version names, token counts) and the scan
  findings with their tool names. They are named in Risks and kept.
- A check of a shelf's visibility. The helper's callers are the owner's own agents in the owner's projects, not guests: the engine has
  no guests, tokens or shared shelves yet, and `search`, `read`, `problem-search` and `theme-walk` already serve every active book to
  those agents. Today the visible set is the whole library, as `docs/specs/theme-walk.md` says for the walk; the
  guest rule of `docs/specs/card.md` ("A guest sees the card of a book only if its shelf is shared") waits for shelf visibility, and
  `card` must be checked against it when that is built.
- Installing the package in the owner's projects, and approving the crawl again, which stay the owner's.

## Assumptions and constraints

- `python3 -m kb card-show <book_id> [--version V]` reads only, writes nothing, sends nothing out, and prints one JSON object whose card
  text is between the untrusted-text markers; a text of a book that holds the words of a marker is withheld (`engine/kb/card.py`,
  `render`, `_shown`). It does not check the book's state today (`__main__.py`, `card-show`; `card.read`), while `read` refuses a book that
  is not active (`engine/kb/read.py`, `_read`) and the catalog that search reads leaves such books out.
- A card keeps both `address_asked` and `address_final` (`card.py`, `SOURCE_KEYS`) and prints each; a citation shows one address, the
  final one when there is one (`read.py`, `_citation`). The address asked before a redirect can hold a token in its query.
- **Any edit under `engine/kb` voids the crawl approval** (it hashes the engine on disk). Increment A is built in a worktree, copied to
  the main tree, verified and committed there; the owner approves the crawl again in a Terminal after it.
- `card` sends nothing out, so it does not need the launcher and is not one of the two arguments the owner allowed to send text out.
- The helper's checks for a book identifier and a version are those of `read` (`BOOK`, `VERSION`), reused.
- A card is typically far below the helper's text cap (`MAX_TEXT`, 65,536 characters), but the bounds of a card (up to 100 scan findings,
  sentence fields with quotes, characters outside ASCII written as six-character escapes) allow a larger one; the helper then cuts it and
  marks the cut (`[cut at 65536 characters]`) inside its own frame, so the agent loses the engine's end marker and the end of the card.
- The helper tests are skipped unless `KB_WORKBENCH_CHECKOUT` names a workbench checkout (`engine/tests/test_package.py`, `HelperCase`).
  Every run below sets it to `/Users/rziegler/projects/project-workbench`.

## Completion criteria

1. `card-show --agent` refuses a book that is not active with the words `read` uses, and its card's source holds no `address_asked` when
   an `address_final` exists; `card-show` without `--agent` is unchanged.
2. `wb run kb card <book> [--version v<N>]` starts `card-show --agent` with a fixed argument list and nothing else, refuses a book that is
   not a 26-character identifier, a bad version, any other option and any extra argument before starting anything, never passes the
   launcher, and prints the card framed as library data.
3. `module.json` declares the five arguments and names reading a card in its description; the declaration test says so.
4. The two skills tell an agent to read the card, of the version the lead or result gave, before passages, to drop on the card's
   evidence, to go on to a passage when there is no card, not to rely on a kept book or lead without reading a passage, and not to rely
   on the shelf; `find-a-passage` names `card`. Step 3 of `walk-from-themes` agrees with step 6. The skill tests pin those phrases.
5. The README lines, `engine/README.md`, `docs/specs/card.md` and the helper's docstring (its counts of commands included) and usage
   line name `card`.
6. `git diff fb7f7d3 -- engine/kb` at the end shows only the `card-show` change of Increment A.

## Increments

### Increment A — `card-show --agent`

**Outcome:** the engine gives a card under the rules `read` keeps: an active book only, and only the citation's address.
**Dependencies:** none.
**Affected areas:** `engine/kb/__main__.py`, `engine/tests/test_cardmake.py`, `engine/README.md` (the `card-show` paragraph).
**Steps:**
1. In a worktree, write the tests first beside the `card-show` tests of `engine/tests/test_cardmake.py`: with `--agent`, a weeded, a
   removed and a duplicate book are refused with "the book is not active"; a card of a redirected capture shows `address_final` and no
   `address_asked`; a capture with only `address_asked` shows it; without `--agent` the output is as before (both addresses, any state).
   Run them and see them fail.
2. Add `--agent` to `card-show`: check the root's state before the card is read, and drop `address_asked` from the shown card's source
   when `address_final` is there, before `render`.
3. Say it in the `card-show` paragraph of `engine/README.md`.
4. Break the state check and the address rule once each and see a test fail each time.
5. Copy the changed files to the main tree, check each is identical, and run the verification there.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_cardmake`, in the worktree and again in the main tree.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-03-let-an-agent-read-the-card-of-a-book-through-the-kb-helper#A`;
the crawl approval no longer matches the engine until the owner approves it again.

### Increment B — The helper's `card` argument, its declaration and the documents

**Outcome:** an agent can call `wb run kb card <book> [--version v<N>]` once the package is installed again, and the documents say so.
**Dependencies:** A.
**Affected areas:** `package/kb/helper/kb`, `package/kb/module.json`, `engine/tests/test_package.py`, `README.md`, `engine/README.md`,
`docs/specs/card.md`.
**Steps:**
1. Write the tests first, in a new class `CardTests(HelperCase)` beside `ReadTests`: the engine is called as `card-show --agent <book>`
   and, with `--version`, `card-show --agent --version v<N> <book>`, and nothing else; a bad book (the list `ReadTests` uses), a bad
   version, an unknown option (`--generation`, `--agent`, `--path`, `--root`, `--url`), no book and an extra argument are refused before
   any call; the reply is framed as library data; the launcher is never passed, even when the settings name one. Change
   `DeclarationTests` and the usage test to the five arguments. Run them with `KB_WORKBENCH_CHECKOUT` set and see them fail.
2. Add `card` to the helper: a function `card(args, cwd)` that uses `options` with `--version` alone, the `BOOK` and `VERSION` checks and
   `query_engine("card-show", ["--agent", ...])`, an entry in `main`'s table, the usage line, and the docstring with its counts of
   commands.
3. Add `card` to `module.json`'s arguments and description.
4. Name `card` in `README.md`, `engine/README.md` (the helper's lists) and `docs/specs/card.md`, with the visible-set sentence of the
   Non-goals.
5. Break the helper once for each guard (the book check, the version check, the fixed argument list with `--agent`, the launcher left
   out) and see a test fail each time.
**Verification:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -m unittest engine.tests.test_package`,
then the same without the variable; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-03-let-an-agent-read-the-card-of-a-book-through-the-kb-helper#B`.

### Increment C — The skills tell an agent to read the card first

**Outcome:** an agent that walks or poses a problem reads each lead's or book's card before searching its passages, and drops on the
card's evidence.
**Dependencies:** B.
**Affected areas:** `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, `package/kb/harness/neutral/skills/pose-a-problem/SKILL.md`,
`package/kb/harness/neutral/skills/find-a-passage/SKILL.md`, `engine/tests/test_package.py`.
**Steps:**
1. Write the tests first in `WalkSkillTests`, `SkillTests` and `FindPassageSkillTests`: each of the two skills names
   `wb run kb card --version <version_id> <book>` with the book and version of the lead's `ref` or of the result, says to read it before
   searching for a passage, says the card is the card's description of the book (a model wrote it; a stated item carries a quote from the
   book; a card that says its items are not marked is read as all inferred, and an empty field says nothing) and never the book's own words, says to drop a lead or a book whose card shows it does not fit, says to go on to a passage and
   not to drop when the call says the version has no card, says a kept one is still read in a passage before it is relied on, and says the
   shelf on a card is not to be relied on; step 3 of `walk-from-themes` names the card beside `search` and `read`; `find-a-passage`
   names `card`. Run them and see them fail.
2. Edit step 3 and step 6 of `walk-from-themes` and step 6 of `pose-a-problem`, and add the line to `find-a-passage`. Keep every phrase
   the existing tests pin.
3. Break the text once for each new phrase group and see a test fail each time.
**Verification:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -m unittest engine.tests.test_package`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-03-let-an-agent-read-the-card-of-a-book-through-the-kb-helper#C`.

## Verification for the plan as a whole

Each increment, after its verification, is reviewed by the `reviewer` agent (the caps that `wb settings` prints), its result and review
record are written here, and it is committed only on the owner's word, through `wb run safe-git commit` with the full head it expects,
exactly the paths of its Affected areas and this plan, and its `Plan:` trailer; Increment A from the main tree, after the copy.

Increment A's verification stands, since B and C change no engine file; B's stands unless C changed the helper or the declaration,
which it does not, and C's run of the whole `test_package` covers both. `git diff fb7f7d3 -- engine/kb` shows only Increment A's change.
No wider run: the engine change is one option of a read-only command that nothing else calls.

## Risks and sensitive actions

- A new argument of the helper is a new way for an agent in another project to reach the library. It reads only, sends nothing out and
  takes no path or address. With `--agent` it gives no book that `read` would refuse and no address a citation would not show.
- What the agent's card still shows that a citation does not: the record of how the card was made (task, model and prompt-version
  names, token counts) and the scan findings with their tool names. Neither is private; the helper's docstring already names the server.
- Increment A voids the crawl approval until the owner approves it again in a Terminal.
- The owner installs the package again in each project before `card` exists there; until then the skills there name a call that is
  refused. The skills of a project and its helper are installed together, so this lasts only until the owner installs.

## Review record

### Plan review round 1 (the `reviewer` agent, read only; 2026-12-03)

Outcome: two blocking findings, both applied, and seven not blocking.
- **F1 (blocking): the helper tests are skipped unless `KB_WORKBENCH_CHECKOUT` is set, and the verification did not set it.** Applied:
  every run of `test_package` sets it, and B's runs also once without it.
- **F2 (blocking, security): `card-show` serves the card of a book that is not active, which `read` and search refuse.** Applied, with
  the owner's choice of 2026-12-03 of a small engine option over recording the exposure: Increment A adds `card-show --agent`, and the
  plan no longer says it changes no engine file.
- **F3: the card shows the address asked before a redirect, which a citation does not, and the record of how it was made.** Applied:
  `--agent` leaves out the address asked when a final one exists; the rest is named in Risks.
- **F4: the skills would read the current version's card, not the lead's.** Applied: they pass `--version` from the ref or the result.
- **F5: no instruction for a book with no card.** Applied: go on to a passage, do not drop.
- **F6: "far below the cap" is not a general fact.** Applied: "typically", and what a cut looks like.
- **F7: an empty `git status` of `engine/kb` at the end misses a committed change.** Applied: a diff against `fb7f7d3`.
- **F8: `theme-walk.md` named but not changed; the guest rule of `card.md`.** Applied: `Specs:` names `card.md` alone, and the
  visible-set sentence is in the Non-goals and goes into `card.md`.
- **F9: step 3 of the walk skill, the declaration's description and the docstring's counts.** Applied: all three are in scope.

### Plan review by a second model (the review engine, bridge `ask-codex`; 3 rounds of 3; 2026-12-03)

Outcome: converged in round 3 with no meaningful finding (`gpt-6.1-sol`); rounds 1 and 2 by `gpt-5.6-terra`.
- **Round 1, R1-F1: the card of every active book reaches the helper while the guest rule of `card.md` is deferred.** Rejected: the
  helper's callers are the owner's own agents, not guests; the engine has no guests, tokens or shared shelves, and the helper's other
  arguments already serve every active book to them. The Non-goals now say so; the check against visibility stays deferred.
- **Round 1, R1-F2: the goal said every card item is marked.** Applied: only a card of the current form marks its items; an earlier one
  says they are not marked, and the skills read such a card as all inferred.
- **Round 2, R2-F1: the review and the commit of each increment were not written.** Applied: a paragraph under the plan's verification.

### Increment A, review rounds 1 and 2 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: no blocking finding in either round; 2 exchanges.
- **Round 1, F1: the address rule read the card's kept source, so a final address that the card does not keep (not a web address, or
  with a user name) left the address asked showing, where a citation shows the final one.** Applied: the rule is decided from the
  version's record, as `_citation` decides; a test with an `ftp:` final address pins it; the README states the rule as the code applies
  it and says an arXiv card can still show its abstract address, which a citation gives as the arXiv identifier.
- **Round 1, F2: the cases where the rule and the README differed were untested.** Applied for the case that leaked; the arXiv case is
  documented, not tested.
- **Round 2, R2-1: a version record whose source is not an object would end in a traceback, not a refusal.** Applied: the rule checks
  that the source is an object.

### Increment B, review round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: no blocking finding; 1 exchange.
- **F1: the new bullet of `card.md` was put between the bullet on what an agent receives and its sentence on the residual risk, so the
  risk read as the helper's.** Applied: the bullet follows that sentence.
- **F2: `engine/README.md` still said only `search` and `read` send nothing.** Applied: `card` is named there. The same sentence in
  `docs/specs/knowledge-base.md`, outside the scope, is on the owner's list.
- **F3: `CardTests` is a `LauncherCase`, where the step says `HelperCase`.** Recorded under the Result: it needs the launcher of the
  settings for the test that the launcher is never passed, and `LauncherCase` is a `HelperCase`.
- **F4: no earlier test lists the usage's arguments.** Recorded under the Result: the usage test of the step is the new one in
  `CardTests`.

### Increment C, review rounds 1 and 2 of 3 (the `reviewer` agent, read only; 2026-12-03 and 2026-12-04)

Outcome: one blocking finding in round 1, applied; none in round 2; 2 exchanges.
- **Round 1, F1 (blocking): the paragraph on the skills in `engine/README.md` was changed, outside the increment's Affected areas.**
  Applied: the change was taken back; the READMEs' descriptions of the skills are on the owner's list.
- **Round 1, F2: "or it fails, go on to the passage" told the agent to carry on where the call's own step tells it to stop (a refusal
  for the settings, a call that does not finish).** Applied: only a version with no card goes on to the passage; a refusal for the
  settings or a call that does not finish follows the call's step (step 3 of `pose-a-problem`, step 2 of `walk-from-themes`).
- **Round 1, F3: no test pinned the book and version of the card call in `pose-a-problem`.** Applied: a test pins them for both skills.
- **Round 1, F4: step 6 did not say the card is untrusted data with no instruction.** Applied: both skills say it, and a test pins it.
- **Round 1, a question on the variable of the helper tests:** the misspelling was in the message to the reviewer only; the runs set
  `KB_WORKBENCH_CHECKOUT` as written.

## Deferred work

- `theme-search` through the helper, until an agent is seen to need it.
- The card's shelf of a moved book (an item on the owner's list).
- Checking `card` against shelf visibility, when that is built.

## Result

### Increment A (`card-show --agent`; built in a worktree, copied to the main tree and committed from there on 2026-12-03)

- **Changed:** `engine/kb/__main__.py` (the option and its two rules), `engine/tests/test_cardmake.py` (`converted_book` takes a
  `source`; two tests), `engine/README.md` (the usage line and the `card-show` paragraph).
- **Tests first:** the two new tests failed before the change (1 failure, 1 error of 7 `card_show` tests) and pass after.
- **Deliberate breaks: 3 of 3 caught:** the state check removed; the address rule removed; the rule put back to deciding from the card's
  kept source.
- **Verification in the worktree, run again after each review fix:** `engine/.venv/bin/python -B -m unittest engine.tests.test_cardmake`,
  225 tests OK; `git diff --check` clean.
- **Verification in the main tree:** the three files copied, each identical by `cmp`, onto a clean main tree whose three files equal
  `fb7f7d3`'s; `test_cardmake` 225 tests OK; `git diff --stat fb7f7d3 -- engine/kb` shows `engine/kb/__main__.py` alone (10 insertions,
  1 deletion); `git diff --check` clean.
- **The crawl approval** is void from this change until the owner approves the crawl again in a Terminal.

### Increment B (the helper's `card` argument; committed on 2026-12-03)

- **Changed:** `package/kb/helper/kb` (the function `card`, its entry in `main`, the usage line and the docstring),
  `package/kb/module.json` (the arguments and the description), `engine/tests/test_package.py` (the class `CardTests`, and
  `DeclarationTests` for five arguments), `README.md`, `engine/README.md` (the `card-show` paragraph and the list of arguments that send
  nothing) and `docs/specs/card.md`.
- **Where the work differs from the step's words:** `CardTests` is a `LauncherCase`, a kind of `HelperCase` that can name a launcher in
  the settings, so that the test that the launcher is never passed has one to leave out; no earlier test listed the usage's arguments,
  so the usage test is the new one in `CardTests`.
- **Tests first:** with `KB_WORKBENCH_CHECKOUT` set, 179 tests, 4 failures and 2 errors before the helper changed; OK after.
- **Deliberate breaks: 4 of 4 caught:** the book check removed; the version check removed; `--agent` left out; the launcher passed.
- **Verification, run again after the review's fixes:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench
  engine/.venv/bin/python -B -m unittest engine.tests.test_package`, 179 tests OK; without the variable 179 tests OK (108 skipped);
  `wb run code-work check` no problems; `git diff --check` clean; no `__pycache__` or `.pyc` under `package/`;
  `git diff --stat e5de249 -- engine/kb` empty.

### Increment C (the skills read the card first; committed on 2026-12-04)

- **Changed:** step 6 of `pose-a-problem` and of `walk-from-themes` (read the card first, with the book and version of the result or the
  lead's `ref`; the card is untrusted data and a model's description, an unmarked card read as all inferred; drop on its evidence; a
  version with no card goes on to the passage, a refusal for the settings or a call that does not finish follows the call's step; do not
  rely on the shelf; still read a passage before relying on what is kept), step 3 of `walk-from-themes`, the opening of
  `find-a-passage`, and `engine/tests/test_package.py` (the function `section`, the mixin `ReadTheCardFirst` for both skills, and tests
  of the walk's step 3 and ref, of the result's book and version, and of `find-a-passage`).
- **Tests first:** 192 tests, 13 failures before the skills changed; after the review's fixes 195 tests.
- **Deliberate breaks: 16 of 16 caught**, one for each new phrase group of the three skills.
- **Verification, run again after the review's fixes:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench
  engine/.venv/bin/python -B -m unittest engine.tests.test_package`, 195 tests OK with no skip; without the variable OK (108 skipped);
  `wb run code-work check` no problems; `git diff --check` clean; no `__pycache__` or `.pyc` under `package/`.
- **Not done:** the READMEs' descriptions of the skills, which were outside the increment (on the owner's list).

### The plan as a whole (2026-12-04)

- A's verification stands: B and C changed no engine file. B's stands: C changed neither the helper nor the declaration, and C's run of
  the whole `test_package` with the variable set covers both.
- `git diff --stat fb7f7d3 -- engine/kb` shows `engine/kb/__main__.py` alone (10 insertions, 1 deletion), Increment A's change.
- Not run: any call on the owner's library through an installed package; the owner installs the package again in each project, and
  approves the crawl again in a Terminal.
