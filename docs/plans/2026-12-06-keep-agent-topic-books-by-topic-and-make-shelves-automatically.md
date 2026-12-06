# Keep the books of an agent topic by their topic, hold them, and make a shelf for them automatically

Status: Proposed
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

## Deferred work

- An undo of a shelf's making, with the books returned to `holding`.
- Placement and `place-propose` reading the shelves the system made.
- The shelf states, `shelf-approve`, visibility, counts per shelf and the tie margin, still not built.
- The cards of a moved book keep the shelf they had when they were made.
- Retiring a shelf that the system made and that has stayed at one book.
- Whether the topic test should reach seed topics, which the owner declined for now.

## Result

Empty until work starts.
