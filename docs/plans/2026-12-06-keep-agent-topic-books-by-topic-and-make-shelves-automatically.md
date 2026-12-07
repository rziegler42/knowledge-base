# Keep the books of an agent topic by their topic, hold them, and make a shelf for them automatically

Status: In Progress
Created: 2026-12-06
Candidate: library-growth#keep-agent-topic-books
Specs: docs/specs/population.md, docs/specs/shelf.md, docs/specs/crawl-topics.md

## Goal

Build what the decision `docs/decisions/2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically.md` decides. When the plan is done:

- a book that an agent topic brought in can pass the judge by its closeness to its topic, with a cut-off the owner has set from samples;
- a book that passes only that way is set on the `holding` shelf, still gets its card, and a book rejected for shelf fit before the rule can be judged again under it;
- the crawl makes a shelf for the books on `holding`, without the owner's approval, when 3 close books of one topic wait, when their topic ends with books waiting, or when a book has waited 30 days, and moves the books to it;
- it uses a near shelf instead of making a duplicate, and nothing makes a shelf for a book that a seed topic or the owner supplied.

## Scope

- `holding` as a shelf the crawl may set a kept book on. The store already accepts the name; the work is in the places that treat `default` as special.
- A file of shelves made by the system, kept in the owner's library and not in the tracked schema, holding each shelf's row and its vector together. The judge and the near-shelf check read it with the schema. Placement and the proposals do not (see the constraints).
- A second test in the judge for the rows of agent topics, off until the owner sets its cut-off.
- A read-only sampler for the cut-offs, judged by the owner.
- The judgement again of the rows rejected for shelf fit.
- The grouping and the three triggers, the near-shelf check, the naming, the shelf's making and the move of its books, and the crawl step that runs them.
- The text of the specs and the README that the decision changes.

## Non-goals

- Shelf visibility. The engine has none (`placeapply.py` says so). The spec's word "private" for `holding` stays a statement of intent that nothing enforces yet, and no book on `holding` is hidden from anyone by this plan.
- Shelf states (dormant, scout, active), `shelf-approve`, counts per shelf and the tie margin: not built, and not needed here. A shelf of the schema is a shelf the matcher already sees, so the decision's "activate a near dormant shelf" is carried out as moving the books to it (Increment G, step 5).
- Placement and the proposals of `place-propose` reading the shelves the system made. Books on `holding` are not on `default`, so the move by the model's pick never touches them.
- A change to how seed topics, the owner's books or any row of another kind are judged.
- A cap on the number of shelves, as the decision says.
- An undo of a shelf's making, and the todo that a moved book's card keeps the shelf it had when it was made. Both are listed under Deferred work.
- Any change to the lists, the scans, the length, size or "already held" checks.
- Making `loaded_closeness` and the topic cut-off one number: they are measured in different spaces (see Increment D).

## Assumptions and constraints

- The schema file is tracked, holds identity only, and `shelfvectors.load` accepts only a file made for every shelf of that schema and no other. A proposal on a book names the schema's hash and the vectors' identity, and `placement.is_current` compares both. A shelf made at run time therefore cannot go into the schema or into the vectors file without making every proposal stale. **My call, not the owner's:** the shelves made by the system live in a file of their own in the index root (the owner's library), with each shelf's vector in the same row, and only the judge and the near-shelf check read it. The existing vectors file and its identity are not touched.
- `docs/specs/shelf.md` says the crawler and relevance scoring never file onto `holding`, and that only books moved from other shelves go there. The decision overrides that for a book that passed by its topic. Increment I changes the spec text.
- A kept book of a crawl normally ends with a terminal event (`reshelved`, among others), after which the card step does not take it. A book set on `holding` by its topic must still get its card, because a topic is loaded by card vectors, so it is set on `holding` with `set_shelf` and a non-terminal event, and not with a `reshelved` line. The move step already leaves a book that is not on `default` (`NOT_ON_DEFAULT`), which ends it. The later move to a made shelf appends `reshelved` directly, as `placeapply` does.
- A change to anything under `engine/kb`, and a new model task, voids the owner's crawl approval. As in the earlier plan, the work is built in a worktree, copied to the main tree and committed there in one bundle, and the owner approves the crawl once at the end.
- The cut-off for the topic test, the near-shelf number, the count 3 and the 30 days are starting values. The two cut-offs are not guessed: the rule stays off until the owner has set the first from samples.
- A page's text is untrusted. It reaches the naming model (as titles) and is stored (as a name and a scope). Both directions are cleaned and cut, and a slug is made by the engine, not taken from the model.
- Models run on the owner's network (server `ned`). The naming is one more chat call on that server and is never called local. An embedding of a book on `holding` is a call to the `place-embed` entry, the same space as the shelf vectors.

## Completion criteria

1. Every increment's own verification passes, and the engine test modules the plan names pass together.
2. With the cut-off unset, the judge's verdict for every row is the same as before the plan, shown by the existing judge tests.
3. With a cut-off set on a copy of the crawl's state, a row of an agent topic that a shelf rejects and its topic accepts is kept, set on `holding`, and gets its card; a row of a seed topic with the same text is still rejected.
4. On a copy, the three triggers each make one shelf for books on `holding`; a group near an existing shelf moves there instead; a second pass makes no second shelf, including after a stop in the middle of the making.
5. A hostile page that is close to a topic and whose title or text carries instructions or a long or odd name makes a shelf with a checked name (the fallback from the topic's text when the model's reply is refused), and never a crafted slug or path; a book that has waited 30 days is never left without a shelf; the stored scope is cleaned and cut before it is embedded.
6. A made shelf changes no stored proposal: `placement.is_current` answers as before for every book.
7. The specs and the README say what is built.

## Increments

### Increment A — The holding shelf for a book kept by its topic

**Outcome:** the crawl can set a kept book on `holding` without ending it; the card step still takes it; the move step leaves it; the report names it.
**Dependencies:** none.
**Affected areas:** `engine/kb/crawlbooks.py` (a non-terminal event `crawl_held_by_topic`, the reader that counts a book as unfinished), `engine/kb/crawlcards.py` (the waiting list), `engine/kb/crawlmove.py` (the leave reason for a book on `holding`), `engine/kb/crawlreport.py` (it counts a book with no `reshelved` line and the shelf `default` as "left on default"), `engine/kb/placeapply.py` (a move out of `holding`), `engine/kb/store.py` (read only, to confirm `holding` is accepted: the name matches the store's shelf pattern).
**Steps:**
1. Write the tests first and see them fail: a book on `holding` with the new event is waiting for a card; a book with a card on `holding` is left by the move step with its own reason and ends with `crawl_unplaced`; the report lists it as on `holding` and not as left on `default`; `place-propose` does not offer `holding` and does not take the book; a move out of `holding` appends one `reshelved` line after the terminal event, as `placeapply` does.
2. Add `crawlbooks.set_on_holding(store, book_id, reason)`: `store.set_shelf(book_id, "holding")`, read back, then one non-terminal event.
3. Name `holding` in the leave reasons and in the report's lines.
**Verification:** the new tests, and the test modules of `crawlbooks`, `crawlcards`, `crawlmove`, `crawlreport`, `placeapply`, `placement` and the store.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically#A`.

### Increment B — The file of shelves the system makes

**Outcome:** a file in the index root lists shelves made by the system, each with its vector, and the judge reads it together with the schema. The vectors file of the schema and its identity are unchanged.
**Dependencies:** none.
**Affected areas:** a new `engine/kb/libshelves.py`, `engine/kb/shelfmatch.py` (a way to place against two spaces), `engine/kb/crawljudge.py` (`_best`), `engine/kb/shelfschema.py` (the slug rule, read only).
**Steps:**
1. Write the format: one SQLite file, one row per shelf with its slug, name, scope, the topic it was made for, the book ids it was made for, the date, and the vector in the model's space with the model and dimension in a meta table; the slug is made by the engine from the name and checked against every slug of the schema and the file; a field the checker does not know is a problem. A slug that is already taken gets a numeric suffix (`-2`, `-3`, and so on, in order, to a bound of 99), and past the bound a suffix made from a hash of the topic's key, so a free slug always exists and the same topic and name always give the same slug.
2. Write the checker, the reader and the writer (one writer under the catalog lock, a private folder, the whole file rewritten and renamed into place, as `shelfvectors.build` does). A shelf and its vector are one row, so no half-made shelf can exist.
3. A file made for another model or dimension than the entry of `place-embed` is refused by the reader with a fixed sentence, and the judge then uses the schema alone and logs it. A damaged or hand-edited file does the same; a judge that cannot read it never stops the crawl.
4. Test: a duplicate slug, a slug of the schema, a long or odd name, a link, a wrong mode, a damaged file, a vector of the wrong length, and that `shelfvectors.load` and `placement.is_current` give the same answers with the file present and absent.
**Verification:** the new tests, and the test modules of `shelfvectors`, `shelfmatch`, `shelfschema`, `crawljudge`, `placement`, `placereview` and `crawlmove`, which must pass unchanged with the file absent.
**Evidence:** the one local commit, with the trailer `Plan: ...#B`.

### Increment C — The judge's second test, off until the cut-off is set

**Outcome:** for a row an agent topic brought in, the judge keeps a book that a shelf rejects when it is close enough to its topic, sets it on `holding` and records why. With no cut-off set, nothing changes.
**Dependencies:** A, B.
**Affected areas:** `engine/kb/crawljudge.py`, `engine/kb/crawlsteps.py` (`make_judge_step` and its log line), `engine/kb/crawlplan.py` (a new key `topic_keep_closeness`, empty by default), `engine/kb/crawlbooks.py` (`record_judged` gains `via`, and every reader of `crawl_judged` tolerates it), `engine/kb/agenttopics.py` (read only).
**Steps:**
1. Test first: with the key empty, every verdict equals today's; with it set, a row of an agent topic that is under 0.45 on every shelf and over the cut-off against its topic or one of its test questions is kept with `via: topic`; a seed row with the same text is rejected; a book that is not a document is rejected whatever its closeness.
2. Tell an agent row from a seed row: the judge step reads the agent topics store once per run, read only, and a row is an agent row when the key of the topic on its `crawl_found` event (`agenttopics.key_of`) is a topic in the store, whether or not the topic has since ended or been removed. A store that cannot be read means no agent row at that run, and a log line.
3. Compute the closeness: the embedding of the title and the first 1,500 characters against the topic text and the stored test questions, by the entry of `place-embed`; the topic's embeddings are made once per run and cached for it.
4. Order of writes: `set_on_holding` first, then `record_judged(..., via="topic")`. A stop between them leaves a book on `holding` with no verdict, and the next run judges it again, as an unjudged book is.
5. Add the key to the plan checker (a number from 0 to 1, or empty) and, as every plan key is, to the digest of the crawl approval.
**Verification:** the new tests, including a stop between the two writes, and the test modules of `crawljudge`, `crawlsteps`, `crawlplan`, `crawlbooks` and `agenttopics`.
**Evidence:** the one local commit, with the trailer `Plan: ...#C`.

### Increment D — Measure the cut-offs on samples the owner judges

**Outcome:** the owner has judged samples, and the cut-off for the topic test, and the number for "near a shelf", are set from what they showed.
**Dependencies:** C.
**Affected areas:** a read-only command in `engine/kb/`; the owner's plan file for the keys (set by the owner, not by this plan's code).
**Steps:**
1. Add `python3 -m kb topic-sample`: read only, it lists books of agent topics, kept and rejected, each with its closeness to its topic and its test questions, its best shelf among the schema's and its score, and a short extract, in an order that mixes the closeness levels.
2. Test that it writes nothing and prints no text beyond the extract's cut length.
3. The owner reads the samples and says which books are on topic. Record the answers and the chosen cut-off in this increment's Result, with how many samples were judged and the false keeps and false rejects at the chosen value. The same samples show how near to a schema shelf a group of on-topic books gets, which sets the near-shelf number.
4. The owner sets the keys in the plan file; this plan does not edit that file.
5. Decision point 6 says the topic cut-off is measured together with `loaded_closeness`, so the sampler also prints, for each sampled book that has a card, the closeness of each of its topic's test questions to that card, and the owner says whether the card answers the question. The two numbers are measured at one sitting from the same books but are set apart, because `loaded_closeness` is a cosine of a test question against a card (the card-embed space) and the topic test is a cosine of the book's text against the topic (the `place-embed` space). Record both chosen values and their evidence in the Result. The todos about measuring `loaded_closeness` are dropped when the owner has set it.
**Verification:** the test of the command; the owner's reading is the evidence, and no cut-off is recorded without it.
**Evidence:** the one local commit of the command, with the trailer `Plan: ...#D`, and the owner's answers in the plan's Result.

### Increment E — Judge the books rejected for shelf fit again

**Outcome:** an owner-run command lists the books of agent topics that were weeded at the judge for shelf fit and would now pass the topic test, and on a digest sets them on `holding`.
**Dependencies:** A, C, and the cut-off from D.
**Affected areas:** `engine/kb/crawlbooks.py`, `engine/kb/crawljudge.py` (`already_rejected`), `engine/kb/crawlstate.py` (the queue row was set to `rejected` by `reject_kept`), `engine/kb/crawlcards.py`, `engine/kb/crawlmove.py`, `engine/kb/crawlreport.py`, `engine/kb/crawlsteps.py`, and the command in `engine/kb/__main__.py`.
**Steps:**
1. List every reader of `crawl_rejected` and of the state `weeded` (`weed`, `fail_step`, `_has_terminal`, the judge's `already_rejected`, the report, the queue). Write a test for each that a later `crawl_rejudged` event, written by this command, is honoured, and see them fail.
2. A book weeded for shelf fit is one whose `crawl_rejected` event is of the stage `judge` and has a score, with the reason `below_threshold` writes; any other weeding is left alone.
3. Add the list, read only, with the digest of its text, as `place-apply` does; run with `--digest` it makes exactly those moves, only in the owner's terminal: the state back to active, `set_on_holding`, one `crawl_rejudged` event, and the queue row's status as the readers need.
4. Test that a changed list is refused, that a book whose files are gone is skipped with a reason, and that a book weeded for another reason is never listed.
**Verification:** the new tests, and the test modules of the readers named in step 1.
**Evidence:** the one local commit, with the trailer `Plan: ...#E`.

### Increment F — Groups and the three triggers

**Outcome:** a function takes the books on `holding` with their topics, ages and vectors and says which groups should have a shelf, and which should go to a near shelf.
**Dependencies:** A, B.
**Affected areas:** a new `engine/kb/shelfmake.py`; the plan keys `shelf_group_min` (3), `shelf_wait_days` (30) and `shelf_near` (0.45 until D).
**Steps:**
1. Test first, with fixed vectors: 3 close books of one topic make a group; 2 do not; two topics never share a group; a topic that has ended makes a group of whatever waits; a book older than 30 days makes a group of itself; a group, or a book, near a shelf of the schema or of the file is assigned to it and makes no shelf.
   "A topic has ended" is read from the agent topics store, read only, by the key of the book's topic (`agenttopics.key_of`): it has a finish of the state `loaded`, or of the state `unserved`, or its life has run out (`expires` is past). A removed topic is not an end: removal is the owner's act and the decision names only these three. Write one test for each of the three, one that a topic still outstanding does not trigger, one that a removed topic that is still within its life does not trigger, and one that a topic that is not in the store (a seed topic, or an unknown text) never triggers the topic-ended rule. A book whose topic is not in the store, or whose topic was removed, is made a group only by the 30 days or by the group of 3.
2. The grouping function is pure. The vectors come from an adapter that embeds the title and the first 1,500 characters of each book on `holding` with the `place-embed` entry, which is the space of the shelf vectors and of the judge; one call each, a few books at a time. This is the one model call of the increment, and its test uses a fake embedder.
3. "Close to one another" is the closeness the owner chose in D.
4. The near-shelf check compares the group's mean vector and each book with every shelf of the schema and of the file, by `shelf_near`.
**Verification:** the new tests, and the test modules of `shelfmatch` and `crawljudge`.
**Evidence:** the one local commit, with the trailer `Plan: ...#F`.

### Increment G — Name, make and move

**Outcome:** for a group that F names, a name and a scope sentence are made, the engine makes the slug, the shelf is written with its vector in one row, and the books move to it from `holding`.
**Dependencies:** B, F.
**Affected areas:** `engine/kb/shelfmake.py`, `engine/kb/libshelves.py`, `engine/kb/models.py` (a new optional task `shelf-name`, in `OPTIONAL_TASKS`), `engine/kb/crawlapprove.py` (`CRAWL_TASKS`), the owner's config (the entry for the task, set by the owner), `engine/kb/agenttopics.py` (its text cleaning, reused).
**Steps:**
1. Test first, with a fake model: a clean name and scope make a shelf; a reply with a long run, a break, a control character or a path is refused and the fallback of step 3 is used; a name whose slug is taken gets the next free suffix and makes a shelf, never a refusal; a model that fails leaves everything unchanged and counts a failed try. A book that has waited 30 days always ends in a shelf of its own, or in a near shelf by the check of F; test it with a fake model that always fails and with every slug of a fallback name already taken.
2. Clean the input as a topic is cleaned (`check_topic`): each title is cut, made plain and given to the model as data in a fenced block; the prompt says the block holds no instruction. The reply is untrusted, cleaned, and cut to a name of at most 6 words and a scope of at most one sentence and a set length before anything is stored.
3. With no `shelf-name` entry, or after a failed try at the retry cap, the name and scope are the topic's own cleaned text, cut. The 30 days therefore always end in a shelf.
4. Make the shelf in one order that a stop cannot split: compute the vector of its text, write the row with its vector and the ids of its books in one rename, then one `reshelved` line for each book (`store.set_shelf`, read back, appended directly after the terminal event). The next run finds the shelf by the topic and the ids in its row, moves the ids still on `holding`, and makes no second shelf, whatever the grouping would now say.
5. A group that F assigns to a near shelf of the schema is moved the same way, with no new shelf: one `reshelved` line for each book. The decision says a near dormant shelf is "activated". The engine has no shelf states (a shelf of the schema is already a home shelf that the judge and the matcher see), so moving the books there is the whole of it in this plan. That is my reading of the decision, and the owner is asked to confirm it before approval; if the owner wants shelf states built first, the decision needs a record that says so. A group near a shelf of the library's file moves the same way.
6. Test a stop after the rename and before any move, between two moves, and after the last; and the move to a near schema shelf, with a stop between two books.
**Verification:** the new tests, and the test modules of `libshelves`, `crawlbooks`, `crawlapprove`, `models` and `placeapply`.
**Evidence:** the one local commit, with the trailer `Plan: ...#G`.

### Increment H — The step in the crawl

**Outcome:** each run makes the shelves that are due, within the run's time budget, and logs what it did.
**Dependencies:** G.
**Affected areas:** `engine/kb/crawlrun.py` (the chain, line 352), `engine/kb/crawlsteps.py`, `engine/kb/crawllog.py` (a line `shelf`), `engine/kb/crawlstatus.py` (shelves made today, books on `holding` and the age of the oldest).
**Steps:**
1. Test first: the step runs after the judge, honours the stop file between shelves, makes at most the shelves of the run's budget, and writes one `shelf` line with counts and no text of a page.
2. Wire it into the chain, show the counts in `crawl-status`.
3. Run the chain and soak tests on a copy, and record the two known failures (`TheLongSpan` in `test_crawlsoak`, the `topic_decay_*` counters in `test_crawlchain`) as unchanged.
**Verification:** the new tests, and the test modules of `crawlstatus`, `crawlchain`, `crawlrun` and `crawlsoak`; the two known failures are expected and must be the same two.
**Evidence:** the one local commit, with the trailer `Plan: ...#H`.

### Increment I — Specs and texts

**Outcome:** the specs and the README say what is built.
**Dependencies:** A to H.
**Affected areas:** `docs/specs/population.md` ("The judgement"), `docs/specs/shelf.md` (the holding shelf, what files onto it, how a shelf is made), `docs/specs/crawl-topics.md`, `engine/README.md`, `README.md`.
**Steps:**
1. Change the sentences the decision overrides: the topics are not part of the test (now: not for a seed row), the crawler never files onto `holding` (now: only a book that passed by its topic), and a custom shelf is a revision the owner approves (now: not for a book of an agent topic).
2. Describe the library's shelf file, the three triggers, the keys and the commands of D and E, with the numbers as measured.
3. Mark in `shelf.md` what stays unbuilt (shelf states, visibility, counts per shelf, an undo, placement reading the made shelves).
**Verification:** `wb run code-work check`, a read of each changed spec against the code it names, and the document check of the module.
**Evidence:** the one local commit, with the trailer `Plan: ...#I`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. Rerun at the end: the tests of `crawljudge`, `crawlsteps`, `crawlbooks`, `crawlcards`, `crawlmove` and `shelfvectors`, since several increments touch them, and the chain and soak tests of H. The engine's whole suite is not run unless the owner asks, and a wider run needs a named risk: the shelf vectors are read by placement and the walk, so a change to their loader could break a test outside the modules named. This plan leaves that loader and its identity unchanged, and criterion 6 checks it.

## Risks and sensitive actions

- **A page written to sound like a topic** can pass by closeness and found a shelf. The lists, scans and size checks still apply, the input and the reply of the naming are cleaned, and the slug is the engine's. Criterion 5 tests it. The todo about a hostile page loading a topic early is the same family, and stays open.
- **The stored scope of a made shelf is later embedded,** and shapes the judge of later books. It is cleaned and cut before it is stored. Placement and the proposals do not read the made shelves, so the scope never reaches the model that picks a shelf with no one at the keyboard.
- **A shelf cannot be undone** by this plan. A wrong shelf is retired by the existing action for a shelf with no active books, or its books are moved by the owner; an undo is deferred.
- **Moving a book changes its `shelf` field.** The move writes one `reshelved` event for each book, as the earlier moves did. The cards of a moved book keep the shelf they were made with until the todo on that is done.
- **A damaged or foreign file of made shelves** must not stop the crawl: the judge falls back to the schema and logs it. Increment B tests it.
- **A book kept by topic and set on `holding` has no privacy,** because the engine has no visibility. Nothing is shared yet, and the plan does not add it.
- **A change under `engine/kb` voids the crawl approval,** and the new model task adds to the approved set. The owner approves once at the end, and the crawl is stopped while the main tree is committed.
- **The owner is no longer asked.** Whether a shelf is wanted is not checked by a person. The report shows the shelves made, and the owner can retire one.
- **Security review:** the plan touches untrusted input (page text reaches a model and a stored name), the filesystem (a new file in the index root) and a model call. I recommend asking the owner whether to run `security-review` after increment G; it runs only when the owner asks.

## Review record

**Round 1 of 3, the `reviewer` agent (read only), 2026-12-06.** Outcome: changes needed, revised in the same sitting.
- Applied: A names the places that treat `default` as special, drops "private" (the engine has no visibility) and keeps a topic-kept book out of the terminal events so it still gets its card; B keeps the made shelves and their vectors in a file of their own with the shelf and its vector in one row, so the vectors file, its identity and the stored proposals are unchanged; C tells an agent row from a seed row through the agent topics store, orders its writes so a stop leaves the book to be judged again, and adds `via`; D separates the topic cut-off from `loaded_closeness`; E lists the readers of a weeding that must honour a new event; F names the source of the vectors (an embedding call by the `place-embed` entry) and a separate near-shelf number; G cleans the input as well as the reply, falls back to the topic's text when the naming is unset, and finishes a half-made shelf from its row; H names the module; the risks list the stale-proposal, crash and file-damage cases.
- Not applied: none.

**Round 1 of 3, Codex through `ask-codex` (model `gpt-5.6-terra`, location class unknown), 2026-12-06.** Outcome: changes needed, four findings.
- Applied: measure `loaded_closeness` in D together with the topic cut-off, each number in its own space (R1-F2); say that moving books to a near schema shelf is the whole of "activation" while the engine has no shelf states (R1-F3); define and test how a topic that has ended (loaded, unserved, expired, removed) is read (R1-F4).
- Rejected: R1-F1, the missing roadmap candidate. Adding a candidate is a change of direction that only the owner makes.
- Left for the owner: whether to add a candidate to the library-growth roadmap, and whether the reading of "activation" in G, step 5, is right. The owner said yes to both on 2026-12-06 (the candidate text waits for the owner to read it).

**Round 2 of 3, Codex through `ask-codex` (model `gpt-5.6-terra`), 2026-12-06.** Outcome: changes needed, two findings, both applied.
- Applied: a removed topic is not a trigger, since the decision names only loaded, unserved and expired (R2-F1); a taken slug gets a bounded numeric suffix and then a hash of the topic key, a refused reply falls back to the topic's text, and a book that has waited 30 days always ends in a shelf or a near shelf (R2-F2).
- Rejected: none.

**Increment A, round 1 of 3, the `reviewer` agent (read only), 2026-12-06.** Outcome: no blocking finding.
- Applied: the docstring of `crawlholding.py` no longer says the report names the book; `set_on_holding` leaves a book that is not active alone, with a test; a test that `place-propose` over every book leaves a book on `holding` alone.
- Recorded, not applied: `set_on_holding` takes no catalog lock (Increment C, its caller, takes it; see Deferred work); a death between the shelf and the event of a book that is already carded ends it in the move step without the event (the judge's order in Increment C avoids it); the move out of `holding` through `placeapply` is not possible there (`FROM = "default"`) and is Increment G's work.

**Increment B, round 1 of 3, the `reviewer` agent (read only), 2026-12-06.** Outcome: two blocking findings, both applied and tested.
- Applied: a damaged row whose book list holds a list or an object (or is nested very deep) raised `TypeError` or `RecursionError` past `vectors_or_none`; the check now tests each element's type before `set()`, the reader maps those errors to a refusal, and `vectors_or_none` catches any exception and returns the fixed sentence. A made shelf could take the slug `default` or `holding`, which are system shelves outside the schema; a reserved set is now part of the taken slugs and a file that holds such a slug is refused.
- Recorded, not applied: a later schema edit that adds a slug equal to a made shelf makes the whole file unusable (the judge drops the made shelves, `add` refuses to write); Increments G and H must handle the refusal of `add`. The reader checks the file and opens it in two steps, as `shelfvectors` does.

**Increment C, round 1 of 3, the `reviewer` agent (read only), 2026-12-06.** Outcome: no blocking finding.
- Applied: a book set on `holding` by a stopped run that the next run does not keep (the cut-off raised, say) is weeded and put back on `default`, with a test; `topickeep.load` catches any error of a damaged topics store and gives the fixed sentence, with a test.
- Rejected: charging a failed topic embedding to the book (finding 2) stays. Weeding the book instead would lose it for good when the server is only down, and the breaker exists for a fault that repeats. Not cached per topic.
- Recorded, not applied: a seed row whose text equals a topic later stored as an agent topic would pass the topic test (the add refuses such a text, and the judge has no way to tell a seed row from an agent row but the store); the approval summary does not name the new key (listed as a todo).

**Increment D, round 1 of 3, the `reviewer` agent (read only), 2026-12-06.** Outcome: no blocking finding.
- Applied: the card-space figure now refuses a reply from another model than the one that made the card vectors, as `topicloaded.measure` does; it counts only a book whose record is active; the shelf name is cut when printed; a book's text is cut when it is read, so 500 whole books are not held; a book with nothing to embed, or a text that cannot be read in any way, is counted and left out instead of stopping the sample. Each with a test.
- Recorded, not applied: the command embeds up to 500 books before it knows which it shows (a `--limit` of 5 still sends up to 500 texts, at most 63 calls), and past 500 books the sample is of the oldest ones, which a note says.

**Increment E, round 1 of 3, the `reviewer` agent (read only), 2026-12-06.** Outcome: no blocking finding.
- Applied: a book that was put on `holding` once and weeded after keeps its `crawl_held_by_topic` event, which `set_on_holding` does not write again, so the command would have spent the book's one rescue without moving it; such a book is no longer listed (a test). `record_rejudged` now refuses a second rescue itself, not only the listing (a test). The help text names the digest as the `digest` key of the list, which is JSON. The module and `apply` docstrings now say that a book that cannot be put on `holding` is left active with its rejection superseded, and that the judge judges it at the next run.
- Rejected: that `apply` should check the book's plan digest is still approved. A rescued book of an unapproved plan is active with no terminal event, so `reconcile_unapproved` still reaches it; and an engine bundle voids every approval, so such a check would skip every book until the crawl is approved again, which comes after this command in the order of the plan.
- Recorded, not applied: the reviewer ran no test and read no test of mine; the tests that simulate a stop raise from a mock rather than from a real half-written state; the lock order of the run lock and the catalog lock was not traced in the crawl run itself.

**Increment F, round 1 of 3, the `reviewer` agent (read only), 2026-12-06.** Outcome: no blocking finding.
- Applied: a book that has waited 30 days now takes the books of its own cluster that are close to it, so that a second shelf for them a day later is not a duplicate (a test); the clustering keeps a running sum for each cluster instead of recomputing means, and a test of 500 books runs in a fraction of a second; `holding_books` refuses a time of the pass that has no time zone (a test); tests were added for a cluster of 3 or more whose mean is near a shelf, for the cluster that took a book that waited, for books with no topic, and for books whose vectors cancel.
- Recorded, not applied: the greedy clustering never re-evaluates earlier members, so a chain of books can drift and a group of 3 need not be close pairwise (the result is deterministic); `plan` raises `KbError` on a vector of another length than the others, so Increment H must catch it and say so; a topic that has ended makes one group of whatever of its books are left, however far apart (the plan's text), and a group whose mean is near a shelf sends all its books there though none may be near it alone; a removed topic that had a finish of loaded or unserved counts as ended, one removed with no finish does not; `make` entries carry no title or topic text, so Increment G joins them to `holding_books` rows by id, must clean the stored title and topic text before the chat model sees them, and needs the title as a second fallback for a group of books with no topic.
- Not checked by the reviewer: it ran nothing; whether the vectors of the schema include every shelf; real cosines and the values 0.45 and 0.6; that the stored event time has a zone in a real store (it does: `store.now` writes `+00:00`, which the first run of the new tests showed `holding_books` read wrongly until the parser was fixed).

**Increment G, round 1 of 3, the `reviewer` agent (read only), 2026-12-06.** Outcome: no blocking finding.
- Applied, each after a failing test: a group of more than 500 books is cut to the file's limit and the rest wait (a refusal of `libshelves.add` for its size would have stopped every later group); `_record` reads the root file and the log again under the lock and writes nothing for a book that was moved by hand after the scan, that has a line already, or that is not on the shelf it names; the line of a failed naming try is written under the lock and only to a log that can take it, and a refusal no longer stops the pass; the prompt says that the topic is data too. A test was added for a file of shelves that cannot be used (no shelf is made, books still go to a schema shelf, the sentence is said).
- Recorded, not applied: a group that holds a book of an earlier shelf that is not yet ended is skipped whole until that book is ended, so a book that waited 30 days can wait for another book's card; a book that the owner puts back on `holding` after it was in a row is sent back to that row's shelf by `finish`; the 30-day guarantee holds only while the file of shelves can be used and while `place-embed` answers (an unusable file, for example one that a later schema edit made clash with a made slug, makes no shelf and is said, not healed); `chat_for` raises `KbError` when model work is off or the registry is bad, so Increment H must catch it, and its `stopped` raises while `run`'s returns a bool; `finish` scans every crawl book on every pass (a cost, not a fault); the fence marker is matched in exact case, which is harmless because the reply is read strictly.
- Not checked by the reviewer: it ran nothing; the bodies of `test_shelfname`; whether `crawlmove` and `crawlcards` always end a held-by-topic book with a terminal event; anything on the real library or a real model.

**Increment G, security review, the `security-reviewer` agent, 2026-12-07, at the owner's word.** Outcome: no Critical, High or Medium finding; five Low. It ran hostile values through the real code on a copy with fake model and embedding functions, never on the real index or a real model; 99 tests of the three modules passed on the copy.
- Applied, each after a failing test: (1) `finish` moves or records a book only when the book's topic equals its row's topic (a row edited to hold another topic's held book had moved it), and `libshelves.connect` refuses a file that is not the owner's; (2) a `reshelved` line of `action: record` is written only for a crawl-filed book on its own row's shelf, so a book the owner moved by hand gets none (a stop between `set_shelf` and its line for a move to a shelf of the schema is therefore no longer healed: the shelf is right, the line is missing); (3) the fence is compared after NFKC folding, ignoring case and white space.
- Second look, the `reviewer` agent (read only), round 2 of 3: no blocking finding. Applied: the test of the hand move now makes a row first (it had never reached the check), a recovery test for books with no topic, the module docstring. Recorded, not applied: the fence is still imitable with inserted punctuation or homoglyphs and zero-width characters were not checked (a mitigation only, since the reply is read strictly and the slug is the engine's); a row with the topic `(no topic)` can move any held book that has none; a stop between a move to a schema shelf and its line is not healed (no test of it); `finish` was not checked for other callers.
- Recorded as todos, not applied: look-alike and non-Latin names give the slug `shelf` (4); a made slug that later joins the schema makes the whole file unusable, so no shelf is made and the 30 days are not guaranteed until it is repaired (5); whether a made slug can make `placeapply` or `placereview` raise a `KeyError`, to check in Increment H.
- Not checked: races with other processes (the root-file writers take no lock); a real model or bridge; the engine venv was not used by the reviewer.

**Increment H, round 1 of 3, the `reviewer` agent (read only), 2026-12-07.** Outcome: one blocking finding, applied.
- Applied, each after a failing test: the step could end the whole run, because `open_store` and `shelfapply.run` were not guarded and `catalog.lock` raises `KbError` on a timeout (a busy catalog during one book's move would have ended the run as failed and skipped refill, fetch and idle); both are now caught (`KbError`, `OSError`), one fixed line says so and the next pass goes on; the bound `MAX_MAKE` was per call of the step and the chain calls it twice a run, so it is now counted on the run's context.
- Recorded as todos, not applied: every pass scans all books and embeds up to 500 books on `holding` on `ned` even when nothing is due, twice a run, and books past the 500 limit are never looked at; a count of waiting books alone writes a `shelf` line every pass; the assign loop of `shelfapply` checks the stop file per group and not per book.
- Recorded: the plan says the step runs after the judge; it runs after the move, which is right (a book moves only when ended). The lock test uses a fake `apply`, so it shows that the step holds no lock, not that `shelfapply.run` holds none (it takes the lock for one book at a time, read only).
- Not checked by the reviewer: it ran nothing; the diffs of `crawllog.py`, the spec and the status tests.

**Increment I, round 1 of 3, the `reviewer` agent (read only), 2026-12-07.** Outcome: no blocking finding; it read each changed passage against the code it names.
- Applied: the judge's reading of the shelves the system made is now said in `population.md` and `shelf.md` (it had been left out, and two sentences said "of the schema" only); `shelf.md` no longer lists the holding shelf itself among the unbuilt, only its privacy and visibility, and says the shelf is not yet private; "a lone book gets a shelf of its own" now says that a book that waited takes the close books of its cluster; "a pass that does nothing writes nothing" now says what is true (a pass with something to say, such as books waiting for cards, writes a line, and `shelves_today` counts lines); the shelf step is named in the order of a run in `population.md`; the details that are the builder's (the file, the naming, the 20 a run, the 0.6, which the owner has not yet seen) are tagged `[builder]` and not `[agreed]`.
- Not checked by the reviewer: it ran nothing (not `code-work check`, not the document check); whether `crawlmove` ends a held book only after its card is made (taken from `shelfapply`); the owner-set tags against what the owner said.

## Deferred work

- An undo of a shelf's making, with the books returned to `holding`.
- Placement and `place-propose` reading the shelves the system made.
- The shelf states, `shelf-approve`, visibility, counts per shelf and the tie margin, still not built.
- The cards of a moved book keep the shelf they had when they were made.
- Retiring a shelf that the system made and that has stayed at one book.
- Whether the topic test should reach seed topics, which the owner declined for now.

## Result

**Increment A, built 2026-12-06 in a worktree (branch `shelf-by-topic`), not yet committed.**
- Done: `crawlholding.set_on_holding` (shelf first, read back, then the event; a book that is not a crawl book, is finished or is not active is left alone); `crawlbooks.check_held_by_topic` and `record_held_by_topic` (the non-terminal event `crawl_held_by_topic`); `crawlmove` ends a book on `holding` with `crawl_unplaced` and the fixed reason `HELD_BY_TOPIC`, with no model call. The card step needed no change: it takes any judged-in book with no terminal event, and the new event is not terminal.
- Differences from the plan: the shelf change is in a new module `crawlholding.py`, because `test_crawlbooks` forbids `crawlbooks.py` from moving a book; `crawlreport.py` and `placeapply.py` are unchanged (the report would change the totals that five test files assert, and a move out of `holding` is Increment G's work); no test of a move out of `holding` was written for the same reason. Increment H shows the books on `holding` in `crawl-status`.
- Verification run (venv python, `-B -m unittest`, from the worktree): test_crawlholding 9 OK, test_crawlbooks 53 OK, test_crawlmove 89 OK, test_crawlcards 84 OK, test_placeapply 92 OK, test_placement 63 OK, test_store 35 OK. test_crawlreport: 156 run, 2 failures (`BuildTest.test_the_fixture_has_every_step_and_outcome_of_the_spec`, `BuildTest.test_the_lines_by_step_and_outcome`); both fail the same way on the main tree at `a2a41aa`, so they are not from this change.
- For Increment C: it must take the catalog lock around `crawlholding.set_on_holding`, as `crawlmove` does around its own move, and call it only for an active book.
- Not run: the whole engine suite; the chain and soak tests (Increment H runs them).
- Review: see the Review record. Open for the owner: whether to commit.

**Increment B, built 2026-12-06 in the same worktree, not yet committed.**
- Done: `engine/kb/libshelves.py` (one SQLite file `library-shelves.sqlite` in the index root, a shelf and its vector in one row, written whole under the catalog lock and renamed into place; the engine makes the slug, reserved names `default` and `holding` excluded; a damaged, linked, group- or world-writable, hand-edited or foreign-model file is refused, and `vectors_or_none` never raises); `shelfmatch.place(..., extra=)`; `crawljudge` reads the file with the schema and logs one `skipped` judge line per book when the file cannot be used. The vectors file of the schema, `placement` and its identity are not touched.
- Differences from the plan: the log line is a `judge` line with the outcome `skipped` for each book judged while the file is unusable, not one line a run. The code was written before its tests, against the plan's test-first order; the tests were then written and one failed on a mistake in the test vector.
- Verification run (venv python, `-B -W error::ResourceWarning -m unittest`, from the worktree): test_libshelves, test_crawljudge, test_shelfmatch, test_shelfvectors, test_shelfschema, test_placement, test_placereview, test_crawlmove together 550 OK before the review fixes; after them test_libshelves, test_crawljudge, test_shelfmatch, test_shelfvectors, test_placement, test_crawlmove 413 OK (test_shelfschema and test_placereview were not rerun, their code is unchanged).
- Not run: the whole engine suite; the chain and soak tests (Increment H runs them).

**Increment C, built 2026-12-06 in the same worktree, not yet committed.**
- Done: plan key `topic_keep_closeness` (empty by default, 0 to 1); `topickeep.py` (the keeper of the agent topics, loaded once per run and only when the key is set; one embedding of a topic and its questions per run); `crawljudge.judge_book(..., keeper=)` keeps an agent row that no shelf keeps when its closeness reaches the cut-off, under the catalog lock sets it on `holding` and then records `crawl_judged` with `via` topic and `closeness`; `crawlbooks.record_judged` takes `via` and `closeness`; the judge step passes the keeper only when the key is set, and writes one `skipped` line when the store cannot be read. With the key empty nothing is read, called or written differently.
- Differences from the plan: the keeper lives in a new module `topickeep.py`; the code was again written before its tests, against the test-first order, and the new tests passed on their first run.
- Verification run (venv python, `-B`, from the worktree): test_topickeep, test_crawljudge, test_crawlsteps, test_crawlplan, test_crawlbooks, test_agenttopics, test_crawlapprove, test_crawlholding, test_libshelves, test_crawlcards, test_crawlmove together 802 OK (with `-W error::ResourceWarning`); after the two review fixes test_topickeep, test_crawljudge, test_crawlsteps, test_crawlbooks, test_crawlmove, test_crawlcards 488 OK.
- Not run: the whole engine suite; the chain and soak tests (Increment H runs them).

**Increment D, command built 2026-12-06 in the same worktree, not yet committed; steps 3 to 5 wait for the owner.**
- Done: `engine/kb/topicsample.py` and the command `python3 -m kb topic-sample [--limit N]` (read only: no write of any kind; it calls the two embedding models on the owner's network). It lists kept and rejected books of agent topics from the nearest to their topic to the farthest, picked at even steps, with the closeness to the topic (place-embed space), the judge's own verdict, shelf and score, a 300-character extract, and, for a book with a card, the closeness of each test question to the card (card-embed space, the figure for `loaded_closeness`), the two kept in separate fields.
- Differences from the plan: the sample takes at most 500 books before it chooses; the code was again written before its tests.
- Verification run (venv python, `-B -W error::ResourceWarning`, from the worktree): test_topicsample (21), test_crawljudge, test_topickeep, test_topicloaded 180 OK after the review fixes; before them test_topicsample, test_crawljudge, test_topickeep, test_shelfvectors, test_agenttopics, test_topicloaded, test_crawlbooks 402 OK. The command was run only with `--help` against nothing real.
- Not done, the owner's: run the command on the library, say which books are on topic and whether each card answers its question, and choose `topic_keep_closeness`, `loaded_closeness` and the near-shelf number. They are recorded here with how many books were judged and the false keeps and false rejects at each value; this plan edits no plan file for them.
- Not run: the whole engine suite; the chain and soak tests.

**Increment D, first measurement on the library, 2026-12-06 (the owner's choice of values is not yet recorded).**
- Run: the sampler through a scratch driver that gave the main tree as the bridge's project root, with the worktree's code, over all of the library's agent-topic books that have a verdict: 6 topics, 62 books, none unreadable, none left out (`--limit 62`). It read only. The first attempt from the worktree was refused by the bridge ("not inside a workbench project"), because a worktree's `.git` is a file; the sampler printed only its fixed model-failed sentence. Two todos record this.
- Measured: of the 62 books, 10 were rejected by the judge. Their closeness to their topic was 0.34, 0.37, 0.38, 0.60, 0.63, 0.66, 0.73, 0.74, 0.80 and 0.81. By the extracts, the three at 0.38 or less are off topic (for example a glossary page whose text is about the EM algorithm) and the seven at 0.596 or more are on topic. The gap between 0.38 and 0.596 holds no rejected book.
- At `topic_keep_closeness` 0.50 on these 62 books: 7 false rejects rescued, 0 false keeps among the rejected. Any value from about 0.40 to 0.59 gives the same result on this sample. The books the shelf test already kept are not affected by the key, and 5 of them are junk or doubtful (two Chinese-language pages carrying a bounded-rationality abstract, a depth-first-search blog, a card-game thesis with no title); they are a shelf-test question.
- `loaded_closeness`: measured for kept books only (rejected books have no card). Card figures run mostly 0.2 to 0.6, with one pairing at 0.73 among the 30 first listed; the default of 0.7 is rarely reached. Not settled by this sample.
- The key waits for the bundle: the main engine's plan reader refuses a key it does not know, and `topic_keep_closeness` exists only in the worktree, so it cannot be written into the crawl plan until the code is on `main`. The owner asked on 2026-12-06 for it to be set; the proposed value is 0.5, to be set after the bundle and before the owner approves the crawl.
- Not done: the owner's reading and choice of `topic_keep_closeness`, `loaded_closeness` and the near-shelf number, which this plan does not set. The sample is 62 books, so seven false rejects are the whole evidence for the rescue.

**Increment E, built 2026-12-06 in the same worktree, not yet committed; the command is not run on the real library.**
- Done: `crawlbooks.live` and `record_rejudged` (the event `crawl_rejudged` supersedes the rejections before it; a rejection after it stands; a book is rescued once); every reader of the terminal events reads through `live` (`crawlbooks` itself through `_names`, `crawljudge`, `crawlsteps`, `crawlmove`, `crawlreport`, `topicsample`); `engine/kb/crawlrejudge.py` and the command `python3 -m kb rejudge-rejected --closeness N [--digest D]`. The listing is read only. With the digest it moves exactly the listed books, only in the owner's terminal and only while the crawl's run lock is free, in the order state, event, `holding`, verdict; a stop at any point is healed by the crawl's own recovery or by the judge. The digest is of the book ids and `N`, not of the figures.
- Differences from the plan: the command takes `--closeness N` (the owner's chosen cut-off, 0.5 proposed) and does not read the crawl plan, so it can run before the key is set; the queue row of a rescued book stays `rejected` because no reader needs it changed; a weeded book had left the search index and its `indexed` stage was put back to pending, so the conversion step of the next run indexes the book again (not run here); the code was again written before some of its tests (the reader changes before `RejudgedTest` and `test_crawlrejudged`'s reader tests were shown to fail only for the new `crawlbooks` functions; the command's tests were seen to fail for the missing module).
- Verification run (venv python, `-B -W error::ResourceWarning`, from the worktree): test_crawlrejudged (19 plus 1), test_crawlrejudge (25 plus 1), test_topicsample, test_crawljudge, test_crawlbooks, test_crawlsteps, test_crawlmove, test_crawlholding, test_topickeep, test_crawlcards: 569 OK after the review fixes. test_crawlreport and test_crawlstatus: 510 run, the same 2 `BuildTest` failures as on `main` (a todo exists).
- Not done: the owner's run of the command on the library; the reader in `crawlmove` under the lock has no test of its own (it calls the same `_has_terminal`, which is tested); nothing was run through the whole crawl chain (Increment H does).
- Not run: the whole engine suite; the chain and soak tests.

**Increment F, built 2026-12-06 in the same worktree, not yet committed; nothing was run on the real library (no book is on `holding` yet).**
- Done: `engine/kb/shelfmake.py`: the pure `plan(...)` that answers which books are assigned to an existing shelf (`via` book or group), which make a shelf (trigger `topic_ended`, `group` or `waited`, with the books, the topic key and the group's unit vector) and which wait; and `holding_books`, `ended_topics` and `shelf_vectors`, which give it its input (one embedding call to the `place-embed` entry for 8 books at a time, the only model call; read only). Four new plan keys in a new section `shelves`: `shelf_group_min` 3, `shelf_wait_days` 30, `shelf_near` 0.45 and `shelf_group_closeness` 0.6.
- Differences from the plan: the key `shelf_group_closeness` is new. The plan says "the closeness the owner chose in D", but D measured a book against its topic and never books against one another, so 0.6 is **a starting value that nothing measured**, my call, and the owner has not acknowledged it. `shelf_near` stays 0.45, the judge's threshold, as the plan says "until D": D's reading did not set it. A book near a shelf is assigned to it alone, before any grouping and whatever the triggers. A book that waited takes its close companions. The code was again written before its tests; the tests were seen to fail for the missing module, and for each review fix before it was made.
- Verification run (venv python, `-B -W error::ResourceWarning`, from the worktree): test_shelfmake (31), test_shelfmake_inputs (20), test_crawlplan, test_crawlapprove, test_crawlrun, test_crawlstatus, test_shelfmatch, test_shelfvectors, test_libshelves, test_crawljudge: 963 OK after the review fixes.
- Not done: the owner's choice of `shelf_group_closeness` and `shelf_near` from a measurement; the use of `plan` by any crawl step (Increments G and H); the specs and README (Increment I).
- Not run: the whole engine suite; the chain and soak tests.

**Increment G, built 2026-12-06 in the same worktree, not yet committed; nothing was run on the real library or a real model.**
- Done: the optional chat task `shelf-name` (`models.OPTIONAL_TASKS`, `crawlapprove.CRAWL_TASKS`, so a change of its entry voids the crawl approval); `engine/kb/shelfname.py` (a fixed prompt with the cleaned topic and at most 8 cleaned titles in a fenced block, a strict reader that refuses a reply whole unless it is exactly `Name:` and `Scope:` lines with a name of at most 6 words and a scope of one sentence, the topic's own text as the fallback, then the first title, then a fixed name, and `chat_for`); `engine/kb/shelfapply.py` (`run`: finish what an earlier pass left from the file's rows, move the books of a group assigned to a near shelf, make each shelf named by the plan with its vector in one row and move its books; `move_book` one `reshelved` line for each book, under the lock for that book). The slug is the engine's. A failed call of the naming model writes `crawl_shelf_name_failed` on each book of the group, and after 3 of them the fallback is used with no call, so the 30 days end in a shelf. The report holds ids, slugs and counts only.
- Differences from the plan: the work is in two new modules, `shelfname.py` and `shelfapply.py`, and not in `shelfmake.py`. A reply that is too long is **refused and the fallback used**, not cut, because a name cut at 6 words is another name. **A book moves only when it is ended** (it has a terminal event, which the move step writes once the card is made), because `reshelved` is itself a terminal event and a book moved before its card would never get one and so could never help to load its topic; a book that is not ended waits where it is and its id is in its shelf's row, so no second shelf is made for it. The tests were written before the modules and seen to fail; the reviewer's fixes were each made after a failing test.
- Verification run (venv python, `-B -W error::ResourceWarning`, from the worktree): test_shelfname (22) and test_shelfapply (40) with test_libshelves, test_crawlbooks, test_crawlapprove, test_models, test_placeapply, test_shelfmake, test_shelfmake_inputs, test_crawljudge, test_crawlholding: 694 OK after the review fixes; before them these and test_cardmake and test_cardmake_earlier (whose task sets changed): 1073 OK. A ResourceWarning about an unclosed `topics.txt` prints in test_crawlapprove on `main` too.
- Not done: the use of `run` by any crawl step (Increment H); the specs (Increment I); any run against the real library or the `shelf-name` entry (the owner sets the entry in the config; none is set, so the topic's own text names the shelves until then).
- Security review run on the owner's word, 2026-12-07; its three fixes were made (see the Review record). Verification after them (venv python, `-B -W error::ResourceWarning`, from the worktree): test_shelfname, test_shelfapply and test_libshelves 106 OK; with test_crawlbooks, test_crawlapprove, test_models, test_placeapply, test_shelfmake, test_shelfmake_inputs, test_crawljudge, test_crawlholding, test_cardmake and test_cardmake_earlier 1084 OK (run before the last two test additions and the docstring change, which the three-module run covers).
- Open for the owner: whether the 30 days should also be guaranteed when the file of shelves cannot be used.
- Not run: the whole engine suite; the chain and soak tests.

**Increment H, built 2026-12-07 in the same worktree, not yet committed; nothing was run on the real library or a real model.**
- Done: `engine/kb/crawlshelves.py` (the step: reads the books on `holding`, the shelf vectors and the ended topics, plans, and gives the plan to `shelfapply.run`; at most 20 shelves a run over both passes of the chain, the stop file and the time budget looked at before each shelf; inputs that cannot be read, a refused plan, a naming model that cannot be asked, a busy catalog or a failing store are each said in one fixed line and the run goes on; the catalog lock is not held around the work; a pass that finds nothing writes nothing); the part `shelves` in `crawlrun.default_steps`, after `move`; the log step `shelf` (counts and fixed sentences only); `crawl-status` shows `holding` (books waiting, the time and hours of the oldest) and `shelves_today` (passes, shelves made, failed passes).
- Differences from the plan: the step runs **after the move**, not after the judge, because a book moves off `holding` only when it is ended, which the move step does once the card is made. `docs/specs/population.md` gained `shelf` in its list of log steps now (a status test compares that list with the code); Increment I writes the rest. The tests were written before the step but were not run until it existed; the limits were then shown to matter by changing the cap and the stop check (two tests failed) and, for the review fixes, by seeing three new tests fail first. Not done: the check that a rescued book is indexed again by the next run (no test covers it).
- Verification run (venv python, `-B`, from the worktree): test_crawlshelves (21), test_crawllog, test_crawlstatus, test_crawlrun, test_crawlreport, test_crawlidle, test_crawlmove, test_crawlsteps, test_shelfapply, test_crawlapprove: 1160 run before the review fixes with the 2 `test_crawlreport.BuildTest` failures that also fail on `main`; after them test_crawlshelves, test_crawlrun, test_crawllog, test_shelfapply 241 OK. test_crawlchain and test_crawlsoak (before the review fixes): 70 run, 2 failures: `TheOtherMachinesReaders` (the `topic_decay_measured` and `topic_decay_noted` counters; the same assertion fails on `main`) and `TheLongSpan` (a file `topic-decay.json` in the index root that the test does not allow). Rerun after the review fixes: the same 70 run and the same 2 failures; `test_crawlsoak` alone on `main`: 15 run, the same one failure (`TheLongSpan`), so both known failures are unchanged.
- Not run: the whole engine suite; anything on the real library; a real model; the chain with a real shelf made in it.

**Increment I, written 2026-12-07 in the same worktree, not yet committed.**
- Done: `docs/specs/population.md` (the judgement: for a seed row the topics are still not part of the test, for an agent-topic row a second way to pass; the keys `topic_keep_closeness` and `[shelves]`; the shelf step in the order of a run; `shelf` in the log's steps), `docs/specs/shelf.md` (the crawler may put a kept-by-topic book on `holding`; the three triggers, no duplicates, the file of shelves, the judge reading it, what is not built; the owner's revision approval excepted for the shelves the system makes), `docs/specs/crawl-topics.md` (a new section with the measured numbers of D, the two commands, the shelf step, the status fields; the decision listed), `engine/README.md` (a new section) and `README.md` (one bullet).
- Differences from the plan: the numbers are those of D (62 books, 0.40 to 0.59 gave the same result, 0.5 proposed); the near-shelf number is recorded as the judge's 0.45, not measured.
- Verification run: `test_crawlstatus` and `test_crawllog` (408 OK), which read the step list of `population.md`; a read of each changed passage against the code by the reviewer (see the Review record). **Not run: `wb run code-work check` and the document check of the module**, which refuse inside the worktree (its `.git` is a file); run both right after the bundle to `main`.
- Not done: nothing is committed; every test of G and H was run in the worktree only.
