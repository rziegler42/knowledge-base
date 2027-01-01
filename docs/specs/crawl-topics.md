# Crawl topics added by agents, and weights that fall as a field fills

Status: Draft

## Scope

This spec covers how the topics of the unattended crawl change after the seed:

- how an agent in a project session adds a topic, within a bound the owner approves once;
- how a topic an agent adds is served first, and when it counts as served;
- how every topic's weight falls by itself as the library fills its field, down to a floor;
- how the owner sees and removes topics.

It changes direction from `population.md` ("The crawl plan"). That spec makes the owner's topics file the only source of topics,
approved with the plan. Here the owner's file is a **seed**, and agents may add to it without asking. The decisions marked
**[owner]** were made by the owner in the brainstorms of 2026-12-04 and 2026-12-05. The rest are **[builder]**: the agent's defaults,
stated aloud and not objected to, which the builder may change with a reason. The brainstorm of 2026-12-05 replaced the bound and the
fixed share ("The bound", "Serving a request").

## Non-goals

- **[owner]** Retiring a topic by an agent. Agents add topics. Only the owner removes one, seed or agent. Marking a request
  fulfilled ("The bound") is not retiring: the topic stays live until it expires.
- **[owner]** Setting a weight by an agent. Weights change only by the decay below.
- **[owner]** An approval by the owner for each topic an agent adds.
- New kinds of source: office files, text, Markdown and git repositories. The owner put them after this work.
- Shelves, scouts and per-shelf rules (`shelf.md`). A topic here is a line of search text, not a shelf.

## Assumptions and constraints

- **The approval covers the bytes of the topics file** (`population.md`; `kb/crawlapprove.py`, `digest_of`). A topic written into that
  file stops every run until the owner approves again. So agent topics are kept outside it. **[builder]**
- **A topic's share is its weight over the sum of the weights, and a section's weight is given to each of its topics**
  (`kb/crawltopics.py`, `shares`). As built, a section with more topics takes a larger share. The fixed share below is a
  change to that rule.
- **A kept book knows the topic that found it.** A queue row found from a topic carries the topic, and the book's `crawl_found` event
  records it. A row found by following citations carries no topic (`kb/discover.py`).
- **Most kept books have vectors** (`kb/vectors.py`): one for each of three neutral fields of the card (`neutral_problem`,
  `neutral_approach`, `neutral_provides`), not one for the book. They are built in the crawl's idle window, so they lag behind new
  cards. Closeness can be measured without a model call, but the measure must choose a field or a combination, and must say what it
  does with a book that has no vector yet.
- **As built, a refill does not run every day** (`kb/discover.py`, `fill`): it is skipped while the queue holds `queue_low` rows or
  more. When it runs it makes at most 50 topic queries (`MAX_PICKS`); at the plan of 2026-12-04, that is 16. On 2026-12-05 the queue
  held about 1,190 rows against a `queue_low` of 300, and the five agent topics added on 2026-12-04 had no queue row; at about 150
  fetches a day they would have waited until about 2026-12-11. That is why the queue becomes small ("Serving a request",
  `population.md`).
- **A refill is costly when it searches every topic.** The two refills of 2026-12-02 each took about 50 minutes from the start of the
  run to its first fetch, pacing the sources and asking the query model on `ned`, and kept 709 and 166 of the rows they found. A small
  queue refilled often must search only a few topics each time.
- **Card vectors lag new cards** (they are built in the idle window), so a topic is seen as loaded some time after its books arrive.
- **The crawl's scans hold some kept books** out of the index until the owner releases them (512 on 2026-12-05, 437 of them for
  embedded content); a held book is not available and does not load a topic.
- **Weights are whole numbers** (`kb/crawltopics.py`, `_checked`; `kb/crawlqueue.py`, `MAX_WEIGHT`), so that the order of the
  picks is the same on every machine.
- **A row found by following citations has no topic** (`kb/discover.py`), so up to `wander_share` of the kept books count for no topic.
- **Topic text leaves the machine.** It goes to the model that writes the queries on `ned` (`kb/crawlqueries.py`), and the queries go
  to OpenAlex, arXiv, Wikipedia and LangSearch. An agent topic's test questions are written by the query model on `ned` and embedded
  by the embedding model there; they are not sent to the sources.

## Behavior

### Who adds a topic, and how

- **[owner]** The one who adds a topic is an agent in a project session, through a `kb` command of the package (working name
  `crawl-topic add --topic TEXT --reason TEXT --project NAME`). It edits no file by hand.
- **[builder]** A day, for the topics (the decay's measure, the rate of the backlog), is the UTC date, as discovery counts its days.
  Expiry is counted to the second from the add or the renewal.
- **[builder]** The package's helper passes `add`, `renew`, `fulfill` and `list` to the engine, and refuses `remove`. Through the helper, `list`
  shows each topic's text and dates only, so that one project does not read another's reasons. Only the owner removes a
  topic, by running the engine directly (`python3 -m kb crawl-topic remove`).
- **[builder]** `crawl-topic books --topic TEXT [--since YYYY-MM-DD] [--limit N]` lists, read-only, the books one agent topic
  brought in (plan `2026-12-08-list-the-books-each-agent-topic-brought-in`). The topic is found by its key, so any spelling of it
  serves, and so do rows queued under an earlier spelling; a topic not in the store, or removed, is refused with one message, so that no project can test a
  guess against the topics the owner took out, and a seed topic is not in it. For each queue row of the topic whose book the crawl made for that row, newest first by the book's `added` (1 to 200, 50 by
  default; `--since` a UTC date): the book, the outcome (`kept` or `rejected`), the rejection reason, the book's state, when it was
  added, and, for an active book only, its title, kind and shelf, as `read` and `card --agent` show no book that is not active; a book
  that cannot be read shows only its outcome and `unreadable`; a book with no usable date, unreadable or not, is listed whatever `--since` says. A reason that holds a number with a fraction
  is the judge's (its score, the threshold and the best shelf, which are the owner's) and is shown as a fixed text that no shelf was close
  enough, except the reason of the floor on closeness to the topic, which begins `closeness to its topic` and is shown as the fixed text "the
  book was not close enough to its topic to keep it", with no number. A row rejected before any book was made is neither listed nor counted. Then counts of the topic's rows `queued`, `fetching`, `failed`,
  `blocked` and `already_held` (a rejected row whose book is one someone else brought in, perhaps the owner, which is never listed),
  and `left_out`, the books not shown, cut to keep the reply under 61,000 characters as printed. It shows no
  address (the address asked can hold a token), no project, reason or question of the topic, and no number with a fraction. Rows found
  by following citation links carry no topic and are not counted. It needs no approval, as `list`. A seed topic that the owner later gives the same key as an agent topic would have its
  rows listed under the agent topic, as the queue does not say which kind of topic a row came from.
- **[builder]** `crawl-topic books` also lists the topic's rows that are `queued`, `fetching`, `failed` or `blocked` (plan
  `2026-12-11-improve-the-keyword-search-results`, increment E), as `fetches`, the row updated last first, at most 50, with the rest counted in
  `fetches_left_out`. A fetch shows its status, the host the queue recorded for it (a plain host name, or none), its reason and how many tries were made.
  The reason is shown only when it is a listed one: a fixed text that the fetch step gives (the cause of a failed fetch, a status such as `HTTP 404`, a block by the owner or a
  public list (a list name that holds a number with a fraction is `another reason`), a stalled row, or a final failure that begins `failed <n> times`), or `another reason` for any other text, so that no text a host or a server chose can be shown
  (plan `2026-12-11-name-why-a-fetch-failed-in-the-crawl-topic-books-list`; the choice of `another reason`, and not no reason, is the builder's). The host must also not be an address,
  `localhost`, a local name (`.local`, `.internal`, `.localhost`) or carry a label that looks like a token (20 characters or more with a letter and a digit). The address itself is never shown. The agents' helper checks these fields one by one, as it does the books,
  and fails the whole reply on any other.
- **[builder]** `--reason` and `--project` are checked too: a length limit, cleaned, no line break or control character. Everything
  the store holds is printed as literal text.
- **[builder]** The command checks the text before storing it:
  - at most 300 characters, the limit of a seed topic (`crawltopics.MAX_TOPIC`);
  - cleaned like any other text;
  - refused if it holds an address, a path, an e-mail address or a line break;
  - refused if it is already a seed topic or a live agent topic, or is an agent topic the owner removed, compared without case and
    spacing. An expired agent topic may be added again.
- **[builder]** The skill that tells an agent how to add a topic says that a topic names a field or a problem in general words. It
  never names the project, a person or anything private, because the text is sent out as search words.
- **[builder]** Each agent topic records the text, the project, the reason, when it was added, and when it expires.

### The bound: a backlog of a few days

This section replaces the bound of 2026-12-04 (a limit of adds per period, and a fixed share of the queries for agent topics), as the
decision `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days` says.

- **[owner]** The bound guards against an agent adding so much that the crawl would take months to catch up. It is a limit on the
  wait, not a count per period: an agent may add many topics at once, as it does in a project's design phase, as long as the crawl
  can serve them all within a few days.
- **[owner]** The horizon is 3 days (`backlog_days`). **[builder]** An add, or a renewal that makes a topic outstanding again, is
  refused when the backlog with it would pass the horizon. The refusal gives the backlog in days, so that the agent can try later.
- **[owner]** (2026-12-27) **The backlog is counted per project**, as the decision
  `2026-12-27-the-backlog-bound-of-agent-topics-is-per-project` says: an add or such a renewal is refused when its own project's
  outstanding topics, with it, would pass the horizon, and other projects' topics do not count against it. The ceiling over all projects
  stays a key of the crawl plan (`max_outstanding`), with a default of 60. **[builder]** The rate stays the crawl's rate over all
  projects, below. At the defaults the floor of the rate gives 15 topics a project, the same as `max_per_project`, which is checked
  first, so a project meets `max_per_project`; the backlog refuses first only where `max_per_project` is set above it. The total wait
  can pass the horizon when several projects are busy; the ceiling bounds it.
- **[builder]** A project's **backlog** is the number of its outstanding agent topics divided by the rate at which agent topics finish (are loaded
  or unserved, below; a topic an agent marked fulfilled is not counted), in days. The rate is the topics finished per day over the last `rate_window_days` (14). Until topics have
  finished over at least a day, the rate is `start_rate` (5 a day), a guess: about 120 fetches a day are open to agent topics, and a
  topic is guessed to need about 10 fetches, rejections counted, which would be 12 a day. 5 is cautious. **[owner]** `start_rate` is
  also the rate's floor, as the owner chose on 2026-12-05: few topics finish in a quiet stretch because few were asked for, not because
  the crawl is slow, and a measured rate under it would refuse adds while the crawl is idle. So at least `start_rate` times
  `backlog_days` topics (15) may always be outstanding, within the backstop, and a measured rate only loosens the bound.
- **[builder]** A hard backstop holds whatever the rate says: at most `max_outstanding` (60) outstanding agent topics over all
  projects, and `max_per_project` (15) from one project, so that one project's burst cannot shut the others out. A refusal at the
  ceiling gives the wait over all projects in days; the others give the project's own.
- **[builder]** An **outstanding** topic is live (added, not expired, not removed) and neither loaded, unserved nor fulfilled. A removed
  or expired topic stops being outstanding at once.
- **[owner]** (2026-12-16) **The agent that asked for a topic may mark its request fulfilled**, so that the topic stops counting
  against the bound. Loaded needs every test question answered, which on that day no live topic was near, so topics held their places
  until they expired. **[builder]** `crawl-topic fulfill --topic TEXT --reason TEXT --project NAME`, the reason saying what answered it
  (plan `2026-12-16-let-an-agent-mark-its-crawl-topic-fulfilled`). The rules:
  - only a live outstanding topic, and only with the project it was last added under, compared as the bound groups projects (without
    case, spacing or punctuation); an unknown topic, a removed one and another project's are refused with one message, and the project
    is compared last, so that no refusal says whether a guess at it was right. The project is the agent's own claim, so this guards
    against a mistake and is not access control;
  - a renewal after a fulfillment does not clear the topic's tries, so fulfilling and renewing cannot move a topic up the line;
  - at most `max_outstanding` in any 24 hours, over all projects, so that add, fulfill, add cannot turn over any number of topics;
  - a fulfillment does not count in the rate above: that rate is how fast the crawl serves, and an agent's word must not widen the bound;
  - it is not an end of a topic for the shelves ("Books kept by their topic, and the shelves made for them"): no agent's word makes a
    shelf. The topic's books get theirs as if it were outstanding, at the latest when it expires.
- **[builder]** The check and the write are one operation under one lock, as today.
- **[builder]** An agent topic expires 30 days after it was added or renewed (`agent_topics_expiry_days`), as today. A renewal of a
  loaded, unserved or fulfilled topic makes it outstanding again, with its tries cleared, and is checked against the bound like an add. A
  renewal of an outstanding topic only moves its expiry. The rule of 2026-12-04 that a topic is renewed at most once a period goes
  with the period: a live topic may be renewed at any time. A renewal of an outstanding topic whose last renewal is less than a day
  old moves that renewal to the new time instead of recording another, unless it is the renewal that made the topic outstanding
  again (its tries would start again) or the new time lies past the life the earlier records give (the crawl would end it); so that renewals of an outstanding topic add at most about one
  record a day (the security review of 2026-12-05), and the crawl, which works a topic's life out from its records, keeps it as long
  as the store says. A renewal of a loaded, unserved or fulfilled topic is always recorded: it is a request again, and the bound and the daily
  cap on new-topic searches below limit how often it can happen, not how many records it leaves. An expired topic cannot be renewed; adding it again counts as an add. An expired topic stays on record.
- **[builder]** Every agent topic starts at the same fixed weight, set in the plan. Agents set no weight.
- **[builder]** The crawl reads the store strictly, as it reads the seed file. It applies the text checks again and drops, with a
  note in the log, any entry that fails them or that the backstop would refuse. The store is outside the digest, so anything that can
  write the index root could write it, and the command's checks alone would not hold. So the read side bounds every live topic, not
  only the outstanding ones:
  - it keeps at most `max_outstanding` outstanding topics, and `max_per_project` from one project, the oldest added first;
  - it keeps at most `max_live` (120) live agent topics in all: every outstanding topic it kept above first, then the finished
    (loaded or unserved) topics, the most recently finished first, so that a new request is never dropped for an old finished one, and
    after them the fulfilled ones, so that agents closing topics do not push out what the crawl finished;
  - it drops the rest, with a note in the log. A dropped finished topic only loses its searches on the seed side; at the start rate
    about 150 topics would be live after 30 days, so most finished topics are dropped this way in ordinary use, as intended;
  - the rate that the bound uses is never more than `max_outstanding` over `backlog_days` a day, so that finish times written by other
    means, or junk topics that finish fast, can loosen the bound only up to the backstop.
- **[builder]** The crawl writes to the store too (searches, states, test questions), by the same path as the command: under the
  store's lock, refusing a link, a file not owned by the user or one that others can write, as the reading does. Whichever opens a
  store of the 2026-12-04 shape first, the crawl or the command, upgrades it once under the lock, and its live topics become
  outstanding; an upgrade that fails leaves the store as it was, and the crawl reads the seed topics only, as for any store fault.
- **[builder]** **A topic is eligible from the first refill after it is added**, not from the next UTC day. The rule of 2026-12-04,
  that a day's topics are those live at its start so that every refill of a day makes the same picks, served refills that ran
  rarely; with small refills that run every few hours it would hold a new topic back for up to a day. Picks are no longer the same
  for every refill of a day: each topic, seed or agent, keeps a **cursor** of its searches (below), and the picks follow it. Removal
  and expiry also take effect at the next refill.
- **[builder]** The keys of the bound, of serving a request and of the decay are in the crawl plan. **[owner]** All of them stay under
  the plan's approval: none can be changed without approving the plan again. The approval summary says, in plain words, that agents
  may add topics within them without asking. The agent topics are not in the digest, so adding one does not stop the crawl.

### Serving a request

- **[owner]** A topic an agent adds is a researcher's request, and a request is a sign of need that matters more than the seed topics,
  filling shelves or exploring. Agent topics come first. **[owner]** The seed topics keep a small guaranteed share: `seed_share` (0.2)
  of each UTC day's topic searches and of each day's fetches. **[builder]** The search share is counted over the day, not for each
  refill, so that the refill for a new topic (below) may search agent topics only; the next refill of the day that searches seeds
  makes up what the day owes them. Exploring by citation (`wander_share`) takes its part from
  the seed side, not from the agents'.
- **[builder]** **When a refill runs.** A refill runs at a run that finds fewer than `queue_low` rows queued, and stops when `queue_high`
  rows are queued; both counts are of queued rows. The case of rows queued but not takeable now (sites at their limit of the day,
  stopped or waiting) has a refill of its own, when fewer than `queue_low` rows can be taken now: at most every `stalled_refill_gap_min` minutes
  and `stalled_refills_per_day` times a crawl day (`crawlrefill._stalled`, `crawlstate.claim_stalled_refill`). Each, the day's first and
  the later ones alike, serves the outstanding agent topics and counts its searches in the day's split (plan
  `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment B; before it the later ones searched the seed
  side only). So a queue held at sites that cannot be taken does not start a refill at every run. A stalled refill's rows are
  `queue_high`, whatever is queued; it is not stopped by the rows already queued, which are the ones that cannot be taken. It adds at
  most its rows, and `queue_high` more when it makes the agent search past them (below).
- **[builder]** A refill also runs, whatever the queue holds, at any run that finds an outstanding agent topic never searched. That
  refill makes one search for each such topic, and nothing else; its rows may take the queue past `queue_high`. Without it, a queue
  that holds many rows (1,189 on 2026-12-05, from before the change) would hold a new topic back until it drained. At most
  `max_outstanding` such searches are made a UTC day, counted in the queue (`new_topic_searches`), not in the cursor file; past the
  cap a new topic waits for the refill when the queue runs low, and the log says so. The backstop alone limits how many topics are
  outstanding at once, not how many are new: a topic renewed as soon as it loads, or a cursor file reset, would otherwise force a
  search at every run (the security review of 2026-12-05).
- **[builder]** At each refill, the topic searches go:
  1. to the outstanding agent topics, the topics searched least first, ties to the oldest added, so that a burst is served in turn
     (the owner's decision of 2026-12-05, after increment D of its plan);
  2. then, with at least what the day still owes the seed under `seed_share` (a floor reserved before the agents' searches, counted
     over the UTC day), and whatever room the agents leave, to the seed topics and the loaded, unserved or fulfilled agent topics, by their
     decayed weights, the topic with the fewest searches for its weight first (as the fetch order already works);
  3. and the refill stops when its rows are queued (`queue_high` in all, `population.md`; for a stalled refill, `queue_high` more),
     except that a refill that has made no counted search of an outstanding topic (its new-topic searches included), and whose next
     search is not the seed side's, makes one, which stores at most `queue_high` rows past its rows, and starts no search after it. A
     search that asks no source (a query skipped, or a later page no source takes) does not count for this, and the next slot is tried.
     Within a search, rows stop being stored at the refill's rows, as before. So the seed's turn and floor are as they were, and an
     outstanding topic is not left unsearched by a seed search that fills the refill (plan
     `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment B).

  The floor of `seed_share` is the seed side's: the seed topics and the agent topics that have finished. The seed topics have no
  floor of their own within it, so many finished agent topics take a larger part of it (the security review of 2026-12-05; the
  owner chose to say so rather than add a floor).
- **[builder]** **The cursor.** Every topic, seed or agent, has a cursor: its number of searches, the next of its queries to ask, and
  the next page of results. It is kept in a file of its own in the index root (`crawl/topic-cursor.sqlite`, mode 600, created when
  missing, with a strict check of its shape), not in `candidates.sqlite`, whose strict shape check would refuse a new table and stop
  every run (its one change of shape, format 2 and the column `title`, is a migration its writer makes; `population.md`). A cursor file that cannot be read is put aside, logged, and started again from the first query; nothing else stops.
  Only the newest file put aside is kept, so one put aside at every run does not leave a file a run.
  The file is outside the approval, so it holds no text but the key of a topic, and every value is range-checked when it is read (a
  query index under `queries_per_topic`, a page from 1 to `max_pages`, whole counts of searches and of searches in a row that queued
  nothing new); a row out of range is reset to the start, with a note in the log. The streak towards unserved is kept here; the day's
  count of seed searches, for the seed's floor, is a counter of the day in the queue, as the other day counters are.
  A search asks the next query, and after the last query the next page; the cursor moves on after each search. A page is asked only
  of a source that takes one (OpenAlex, arXiv and Wikipedia, each through its own documented offset; the increment that builds it
  checks each); the web search engines are asked only on a topic's first page, as built, and not at all for a later page, so that their
  daily number of queries is not spent on results already seen. After `max_pages` (5) pages of every query the cursor
  starts again at the first query and page, and what it finds again is skipped as already seen. So refills that run every few hours
  ask new queries and new pages, and do not ask the first query's first page again and again. The cursor replaced the day's quota
  for the order of picks (its code is removed); the decayed weights still set each topic's share.
- **[builder]** **What counts as a search** of a topic: a query that was asked of at least one source. A query skipped (no letter or
  digit), sources all off for the day, or a refill ended by `queued_total` or by a stop, count for nothing, and do not move a topic
  towards unserved. A search that counted, queued no row and held at least one new row at a stuck site ("A site that is stuck",
  `population.md`) counts as a search and leaves the topic's streak towards unserved as it was (plan
  `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment A).
- **[owner]** At fetching, a queue row of an outstanding agent topic is taken before a row of any other topic, within every cap as
  today (the day's fetches, the site's, the disk floors, the total of books), except that the seed rows keep `seed_share` of the day's
  fetches when there are any to take. **[builder]** The day of the fetch share is the plan's day (`timezone`), as for the fetch
  ceilings, and wandered rows and rows of finished agent topics count as seed rows. This replaces the choice of 2026-12-04 that every queue row keeps its topic's starting weight so
  that the fetch order is unchanged; among the rows of seed topics that rule still holds.
- **[owner]** A topic is **loaded** when its books are available to a researcher, anywhere in the library, whoever fetched them: a
  book the library already held counts. **[builder]** Available means a book that is active, at its current version, indexed and with
  a card, and not held by the crawl's scans. 512 kept books were held on 2026-12-05 and are not available until the owner releases
  them.
- **[owner]** Loaded is measured, not a fixed number of books, so that a narrow topic is served by one or two books and a broad one
  needs more. **[builder]** The measure:
  - when an agent topic is first searched, the query model on `ned` writes its **test questions**, `test_questions` (5) short
    questions that cover the topic's parts, cached like the queries (`kb/crawlqueries.py`). They pass the same checks as a query
    (`crawlqueries._plain`, which applies `agenttopics.check_topic`) when they are made and again when they are read back from the
    store. When no query model is configured, or its reply has no readable line, the topic's own text is its one test question; a
    reply with no readable line is remembered for the UTC day, so the model is asked for that topic's questions once a day, not at
    every run, and again the next day (the owner's word of 2026-12-22). With a query model, a topic not yet searched waits for its
    first search. When a call to the query model fails, the topic waits for its
    questions, neither measured nor decided, while the topics that have theirs go on; no other topic is asked at that run, a topic
    whose questions are cached has them, and each run starts asking at a place chosen by the run's time, so that a topic whose call
    always fails does not keep the others waiting (the owner's decisions of 2026-12-05);
  - at each run with an outstanding agent topic, whether or not a refill searched (the owner's decision of 2026-12-05), each test
    question of each outstanding topic is embedded with the model that made the card vectors
    (`vectors.sqlite`; a different or unknown model is refused, as `topicdecay` refuses it, and nothing changes) and compared with the
    vectors of the cards' `neutral_problem` and `neutral_provides` fields, the higher of the two; a question is **answered** when an
    available book's card is at closeness `loaded_closeness` or more; each stored question keeps its best closeness so far. An
    embedding model that is down holds every topic as it is at that run, as another model does; card vectors, a catalog or numpy
    that cannot be had measure no closeness, and the novelty and unserved rules still apply;
  - the topic is loaded when every test question is answered, or when its novelty (below) has fallen to `decay_floor` or under, which
    says that at most a quarter of its latest books add anything the library did not hold, so a question still unanswered is likely
    one the sources cannot answer. Novelty exists only once a topic has `decay_window` (10) measured books, so this second way applies
    only to a topic that has brought that many.
- **[owner]** `loaded_closeness` starts as a guess, to be set later from measurements. **[builder]** The guess is 0.70. On the
  library of 2026-12-04 the median closeness of two themes of different books was about 0.49 and the quartiles of the problem
  closeness of the weave's links were 0.63, 0.70 and 0.76 (`weave.md`), so 0.70 is about as close as a typical link. A short question
  against a card is not a theme against a theme, so the scale may differ. `crawl-status` shows each question's best closeness so that
  the owner can see where the line falls.
  **Measured 2026-12-14: the owner keeps 0.70.** 30 of the 60 test questions of 12 agent topics, all of one project, were judged
  from the card text shown (title, summary and three neutral fields) by another language model standing in for the research agent
  (its name and version not recorded), not by the owner, who accepted its judgements. 14 of the 30 had a shown card that answered
  in full. In the table, *counted* is the judged questions counted as answered at the mark, split into those with a shown card at the
  mark that answers in full, in part, or neither; *missed* is those with a card that answers in full but not counted; *topics* is
  the topics, of 12, whose 5 questions are all counted.

  | mark | two fields: counted, full, part, neither, missed, topics | with `neutral_approach` |
  |---|---|---|
  | 0.50 | 26, 14, 6, 6, 0, 7 | 28, 14, 7, 7, 0, 9 |
  | 0.52 | 25, 14, 6, 5, 0, 5 | 27, 14, 7, 6, 0, 7 |
  | 0.54 | 22, 14, 4, 4, 0, 2 | 25, 14, 6, 5, 0, 5 |
  | 0.56 | 22, 14, 4, 4, 0, 2 | 23, 14, 5, 4, 0, 4 |
  | 0.58 | 17, 13, 1, 3, 1, 0 | 21, 13, 4, 4, 1, 3 |
  | 0.60 | 16, 13, 1, 2, 1, 0 | 20, 13, 3, 4, 1, 1 |
  | 0.62 | 12, 10, 1, 1, 4, 0 | 16, 12, 2, 2, 2, 1 |
  | 0.64 | 8, 6, 1, 1, 8, 0 | 10, 8, 1, 1, 6, 0 |
  | 0.66 | 6, 6, 0, 0, 8, 0 | 9, 8, 1, 0, 6, 0 |
  | 0.68 | 4, 4, 0, 0, 10, 0 | 7, 7, 0, 0, 7, 0 |
  | 0.70 | 4, 4, 0, 0, 10, 0 | 7, 7, 0, 0, 7, 0 |
  | 0.72 | 3, 3, 0, 0, 11, 0 | 5, 5, 0, 0, 9, 0 |
  | 0.74 | 1, 1, 0, 0, 13, 0 | 3, 3, 0, 0, 11, 0 |
  | 0.76 | 1, 1, 0, 0, 13, 0 | 2, 2, 0, 0, 12, 0 |
  | 0.78 | 1, 1, 0, 0, 13, 0 | 2, 2, 0, 0, 12, 0 |
  | 0.80 | 0, 0, 0, 0, 14, 0 | 0, 0, 0, 0, 14, 0 |

  By the closeness rule no topic loads at any mark from 0.58 to 0.80 with the two fields, so a lower mark in that range loads no
  topic; loading by novelty is not counted. Adding `neutral_approach` to the fields compared showed no clear gain: near 80% of
  counted questions rightly counted, the two fields had 13 of 16 and the three 8 of 10, while at 0.70 the three counted 7, all
  rightly, against 4. Only the cards shown were judged, so the missed count is a least figure and the shares at low marks are
  understated. Evidence: `engine/tools/loaded_sample.py`, `sample` and `report`, Python 3.15.0, `qwen3-embedding:4b` vectors of
  3,155 books, at commit `b3378f9`.
- **[owner]** A topic the crawl cannot serve is kept, and its priority decays. **[builder]** A topic is **unserved** after
  `unserved_after` (3) searches in a row that queued nothing new for it (with the cursor, each a different query or page; a search
  that queued nothing and held a new row at a stuck site neither adds to the streak nor clears it), or after
  its queued rows were all taken and none was kept. An unserved topic stops being outstanding, is marked so for the owner and the agents, keeps getting searches among the seed
  topics, and its weight falls to the floor (`decay_floor`).
- **[builder]** A loaded topic stops being outstanding and is searched among the seed topics at its own weight, with the same decay,
  until it expires.
- **[builder]** A fulfilled topic ("The bound") is served as a loaded one is: among the seed topics at its own weight, until it expires.
- **[builder]** Loaded and unserved are kept in the store with the time they were reached, and the rate of the backlog is counted from
  them.

The keys and their defaults (all in the crawl plan, all under its approval):

| Key | Section | Default | Source |
|---|---|---|---|
| `queue_low`, `queue_high` | `[limits]` | 10, 30 | **[owner]** 5 and 30 proposed; **[builder]** 10, two runs of fetches |
| `stalled_refill_gap_min`, `stalled_refills_per_day` | `[limits]` | 60, 12 | **[builder]** how often a queue whose rows cannot be taken is refilled |
| `site_backlog` | `[limits]` | 40 | **[builder]** rows queued at one site past which a topic search, seed or agent, adds none there (`population.md`) |
| `seed_share` | `[agents]` | 0.2 | **[owner]** a small share; **[builder]** the value |
| `backlog_days` | `[agents]` | 3 | **[owner]** |
| `start_rate` | `[agents]` | 5 | **[builder]** a guess |
| `rate_window_days` | `[agents]` | 14 | **[builder]** |
| `max_outstanding`, `max_per_project` | `[agents]` | 60, 15 | **[owner]** the ceiling a key of the plan, 60 (2026-12-27); **[builder]** 15 |
| `max_live` | `[agents]` | 120 | **[builder]** the read side's bound on live agent topics, above the ceiling |
| `test_questions` | `[agents]` | 5 | **[builder]** |
| `loaded_closeness` | `[agents]` | 0.70 | **[owner]** a guess, measured later; **[builder]** the value |
| `unserved_after` | `[agents]` | 3 | **[builder]** |
| `max_pages` | `[limits]` | 5 | **[builder]** pages of each query before a topic's cursor starts again |
| `agent_topics_expiry_days`, `agent_topics_weight` | `[agents]` | 30, 5 | as today |
| `requests_per_day`, `request_lookups_per_day`, `requests_open` | `[agents]` | 10, 30, 30 | **[owner]** the bounds of requests for a work |

`agent_topics_per_period`, `agent_topics_period_days`, `agent_topics_share` and `discover_target` go. A plan that still names them is
refused with a message that names their successors, so that an old plan is not read as if they still held. A plan whose `queue_low`
is over its `queue_high`, or whose `max_live` is under its `max_outstanding`, is refused.

### Weights fall as a field fills

- **[owner]** Every topic's weight, seed or agent, falls by itself as its field fills, down to a floor. No topic reaches zero.
- **[builder]** The measure is **novelty**: of the last books kept from a topic (the window), the share that are not close in meaning
  to a book the library held before them. Closeness of two books is taken from the vectors of their three neutral fields, combined
  as the measurement of the first step chooses, and a book is close when it is over a threshold.
  - A topic's weight is its starting weight times a factor that follows novelty and never goes under the floor. The floor is a
    quarter of the starting weight (`decay_floor`, 0.25; a guess the owner approves with the plan).
  - **[owner]** The numbers, set by the owner after the measurement below (2026-12-04): the threshold is 0.85 (`decay_threshold`),
    the window is a topic's last 10 measured books (`decay_window`), and the factor is the share of the window at or under the
    threshold, never under the floor. All three are keys of the crawl plan, in its `[decay]` section, and the approval summary
    states them.
  - **[owner]** The decayed weights set only each topic's share of the day's queries. A queue row keeps its topic's starting weight,
    so the order in which queued rows are fetched is unchanged (the owner's choice, 2026-12-04, because the fetch order counts each
    weight a topic has had as a group of its own). Since 2026-12-05 this holds among the rows of seed topics and of agent topics that
    are no longer outstanding; the rows of an outstanding agent topic come first ("Serving a request").
  - Weights stay whole numbers. All weights are scaled by a fixed factor before the decay (for example 100, so that a seed weight of
    1 becomes 100 and its floor 25), and the decayed weight is rounded to a whole number of at least 1.
  - A kept book with no vector yet is left out of its topic's window until it has one.
  - A topic with fewer books in its window than the window size keeps its full weight. A topic that finds nothing is handled by
    the floor, for seeds, and by being marked unserved and then expiry, for agent topics ("Serving a request").
- **[builder]** The window, the threshold and the shape of the factor were measured on the books already kept, by topic, before any
  weight changed (the measured entry below), and the owner set them from it (above).
- **[builder]** The fallback if novelty proves too costly is a target count of kept books for each topic, with the weight falling as
  the count nears it. It is cheaper but cannot tell a full field from a large one.
- **[builder]** The factor is computed once a UTC day, before the day's queries, and recorded with each topic's novelty and number of
  books (`kb/topicdecay.py`). The weights of a day never change within the day; they set each topic's share of the searches, and the
  cursor sets the order of picks ("Serving a request"). The record is outside what the approval covers, so the weights are worked out
  from it with the approved plan's floor, and a record written by other means can move a weight only between its floor and its full
  weight, and, with a novelty at the floor over a full window, can mark an outstanding agent topic loaded (the security review of
  2026-12-05 rated this Low: the rate cap and the backstop still hold). The day keeps the
  starting weights, and the log says so once a day, when the measure cannot run or fails (no numpy, no file of vectors made by the
  configured embedding model, any other error), when the record cannot be written, and when it is lost after the day's measure; a
  record that cannot be read gives the starting weights until the owner removes it. No failure of the measure stops the refill.

### Books kept by their topic, and the shelves made for them

The decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically` changes what happens to a book that an agent topic brought in and that no shelf keeps (of the schema, or of the file of shelves the system made).

- **[agreed]** Such a book is kept when it is close enough to its own topic: its title and first 1,500 characters, embedded as the judge embeds them, against the topic's text and its test questions (`topic_keep_closeness`). It applies only to a row of an agent topic; a seed row is judged as before. **The rule is off until the owner sets the number**, from samples: `python3 -m kb topic-sample [--limit N]` lists books from the nearest to their topic to the farthest, each with its closeness, the judge's own verdict and a short extract, for the owner to say which are on topic (it reads only and sends texts to the embedding models on the owner's network). On the first sample (62 books of 6 topics, 7 of the 10 rejected books on topic) any value from about 0.40 to 0.59 gave the same result, and 0.5 is proposed. `loaded_closeness` (0.7) is not settled by that sample.
- **[agreed]** A book of an agent topic must also reach a **floor** of closeness to its own topic or one of its test questions, whichever way a shelf would keep it (the decision `2026-12-10-an-agent-topic-book-must-also-reach-a-floor-closeness-to-its-topic`, which supersedes, for such a row, the sentence of the decision of 2026-12-06 that lets a shelf alone pass a book). The floor is the plan key `topic_floor_closeness` under `[judge]`, **empty by default, which turns it off**, and the owner set it to **0.45** on 2026-12-10. A book that a shelf keeps, or that the keep rule would keep, and that is under it is weeded with the reason `closeness to its topic <n> is under the floor <f>` (numbers only; the agent is shown a fixed sentence); a book at or over it is judged as before, and a book that nothing keeps is weeded with the shelf's reason as it always was, unmeasured when the keep rule is off. **The floor only weeds and never keeps a book**, and it applies only to a row an agent topic brought in. The books already kept are not touched by the floor; the owner puts them away with `withdraw-kept` (below). Evidence: `python3 -m kb topic-sample --limit 200`, run on 2026-12-10 on the owner's library (12 agent topics, 228 books of which 200 were taken, embedding `qwen3-embedding:4b`, `main` at `5a30079`): under 0.45, 18 books, 9 kept and 9 rejected, every kept one off topic; from 0.45 to 0.50, 8 books, 6 kept, mostly off topic; from 0.50 to 0.55, 12 kept, mixed; from 0.55 up, 162 books, 160 kept, nearly all on topic. The figures are the owner's, from a library that is not in the repository.
- **[builder]** The floor is built in the judge (`crawljudge.judge_book`) and the loader (`topickeep.load`, `Keeper`). With the key set, a book a shelf keeps is measured too, so the judge embeds the topic's text and its questions once a run for each topic, and a failed embedding defers the book like any other failed embedding of the judge: it is never kept unmeasured. With the key empty, a book a shelf keeps is not measured and the calls are those of before. **Two limits the owner accepted:** when the store of agent topics cannot be read, the judge step says so once and passes no keeper, so the floor is off for that run; and `rejudge-rejected` moves weeded books by its own `--closeness` and does not apply the floor, so a book the floor weeded is not offered to it (its reason is not the shelf's). The summary the owner approves says whether the floor is on and at what number, and the engine's change voids the approval of the crawl until the owner approves it again.
- **[agreed]** The owner can put away a kept book of an agent topic that the floor did not weed because it was kept before the floor (the plan `2026-12-10-withdraw-kept-books-of-agent-topics-that-the-owner-names`). The command `withdraw-kept --below N --book ID ...` is the owner's alone and never picks a book: the owner names the books, and a named book is put away only when its closeness to its topic or a test question is under `N`. It lists first, and moves only on the digest of what was listed, in the owner's terminal. A put-away book stays on disk and leaves the search, the card queue and the placement steps; nothing puts it back yet.
- **[builder]** A move writes, for each book in this order, the event `crawl_withdrawn` (the closeness, the bound and a reason that begins as the floor's does, so `crawl-topic books` shows the fixed sentence), the queue row from `kept` to `rejected`, and last the state `removed`; a stop leaves an `active` book with the event, which the next listing names `finish` and a second run finishes, even if its closeness has since moved to the bound. A book qualifies only when the crawl filed it, it is `active`, of an agent topic, has a kept verdict and the terminal event `reshelved` (so that no crawl step acts on it between the writes), is not on `holding`, has no rejection in force and has a converted text that can be read. The move takes the run lock and refuses while a crawl run holds it. **Readers:** `crawl-topic books` reads the queue row, `topic-sample` leaves out a book with the event, and the crawl report lists it as withdrawn and not as moved; **an accepted limit:** the report still counts the book's judge line of the day it was kept, because the log is history.
- **[agreed]** The book goes to the `holding` shelf with the event `crawl_held_by_topic`, still gets its card (a topic is loaded by card vectors), and waits there. `python3 -m kb rejudge-rejected --closeness N [--digest D]` lists the weeded books of agent topics that are close enough now, and with the digest it moves exactly those to `holding`, once each, in the owner's terminal and only while no crawl run holds the run lock.
- **[agreed]** The system makes a shelf for the books on `holding` when 3 close books of one topic near no shelf, or the topic ends with books waiting, or a book has waited 30 days; a book whose topic has a made shelf goes to it, a book the judge kept by a made shelf (it too waits on `holding`, of any topic or none) goes to that shelf and never founds one, a book itself near a shelf goes to it, a topic makes one shelf a pass, and a group's mean never sends books to a shelf (the decision `2026-12-07-a-held-book-goes-to-a-shelf-by-its-own-closeness-and-a-topic-keeps-one-shelf`; `shelf.md`, "Emptying and removing a shelf").
- **[builder]** The shelf step (the log step `shelf`) does this, and names the shelf by the optional chat task `shelf-name` (page titles are cleaned and fenced as data and the reply is read strictly; the slug is the engine's), or from the topic's own text. Changing the `shelf-name` entry changes what runs, so it voids the approval of the crawl, as the other chat entries do.
- **[builder]** `crawl-status` shows the books waiting on `holding` (how many, since when the oldest has waited and for how many hours) and the shelf passes of the day (passes, shelves made, failed passes). The log has one line, step `shelf`, for each pass that found something due or has something to say (a failed naming, a refused plan): counts and fixed sentences, never a title, a topic or a name. Books that only wait for their cards are not something to say: a pass with nothing else writes no line, and a line written for another reason still counts them. `shelves_today` counts those lines.

### What the owner sees and does

- **[builder]** `crawl-status` lists the topics as one list, each marked `seed` or `agent`. It shows each topic's starting weight,
  current weight, novelty and books kept, and, for an agent topic, its project, reason, date added and expiry. **[builder]** It shows
  the backlog over all projects in days, the rate and whether the start rate is in use, and, for each project, its outstanding topics
  and its own backlog in days, which is what refuses its adds; and for each agent topic,
  whether it is outstanding, loaded, unserved or fulfilled (with the agent's reason) and since when, its place in the line the refill serves, its searches (from the
  cursor file, read only), and each test question with its best closeness so far. An unserved topic's weight is shown at the floor,
  as the refill gives it.
- **[builder]** Through the helper, `crawl-topic list` shows each topic's state too (outstanding, loaded, unserved or fulfilled), so that an agent
  sees a gap still open and does not add the same topic again; it still shows no project, reason or test question.
- **[owner]** The owner removes any topic. A seed is removed by editing the seed file, which needs a new approval as today. An agent
  topic is removed with a command (working name `crawl-topic remove`), which needs no new approval.

### Requests for a work

- **[owner]** An agent may ask for one specific work, named by its arXiv id, its DOI or its title (the decision
  `2026-12-17-agents-ask-for-a-specific-work-within-a-bound`). A request is not a topic: it starts no search for other works.
- **[owner]** An agent may also ask for a source by its address (the decision `2026-12-24-agents-may-ask-for-a-source-by-its-address`,
  which supersedes the 2026-12-17 decision's "never an address"; the design is `fetchers.md`).
- **[builder]** `crawl-work add --address <address>` asks for a source by its address. The add makes no request and resolves no name.
  - **The form:** the address is stored in the canonical form (`webaddr.canon_address`: http or https, no user name or password, the
    scheme's default port), of at most 1,000 characters once canonical. Two requests are for the same source when their canonical
    addresses are equal, and a GitHub repository root is compared in lower case, as its book is filed. A GitHub root written with `http`,
    the host `www.github.com`, a query, escapes or `//` is stored as the `https` root it spells, with no query.
  - **The owner's removal** refuses the removed address and every address of the same loose form: no scheme, the host in lower case with
    no leading `www.`, the path with each escaped character that is valid UTF-8 decoded wherever it stands in a run of escapes (a byte
    that is not part of valid UTF-8 stays escaped), in its NFKC form, case-folded and in its NFKC form again, with each `\` read as `/`, then with each escape of
    a character kept safe in a path decoded (`%2E` and `%2F` among them), the dot segments removed again as RFC 3986 reads them, then
    each run of `/` made one, in lower case, with no trailing `/`, and no query (the plans
    `2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address` and
    `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`). So another case of a non-ASCII letter, its decomposed form, a
    fullwidth dot or a backslash in place of a slash is the same address to the removal. The address is compared as the agent gave it,
    before it is routed, so a variant of a removed address that would now be stored as an arXiv paper or a DOI is refused too. A page in that class can no longer be asked for by
    any request; the owner can still file it with `kb capture`. The removal vetoes a name, not a page: another path or a redirector to
    the same content is not refused, and the blacklist is the veto on a site. A request stored as a paper, a DOI or a GitHub root does not keep
    the address it was given, so removing a request for an address of the same loose form, made before or after it, does not end it:
    it is the same work asked for by another name (accepted after the security review of the plan
    `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`).
  - **Admitted:** it is refused, without repeating it, when the owner's blacklist, a stored public list or a kept URLhaus URL blocks it;
    when its host is an IP address that is not public, any IPv6 address (the queue takes a site only by a name or an IPv4 address),
    `localhost`, a single label or a name ending in `.localhost`, `.local` or `.internal`; and when no fetcher takes it under the approved plan's sizes. That covers a host a fetcher holds, an arXiv address with
    PDFs off, and a repository root with repositories off, which would otherwise be taken as a page.
  - **Routed:** after it is admitted, an address the arXiv fetcher claims, its path read as it is compared (so `abs/2101%2E00001` is
    the paper `2101.00001`), is stored as a request by arXiv id, and a `doi.org` or `dx.doi.org` address as a request by DOI, the DOI
    read from the whole path decoded, under every check of a new DOI. A `doi.org` address that holds no DOI is refused, and so is one
    whose path, decoded, holds a `.` or `..` segment (an escaped one; the canonical form already reads a written one away).
  - It is listed in `crawl-work list` and `request-news` with `by: "address"`. How the crawl serves it is in `fetchers.md`, "Requests by
    address".
- **[builder]** Requests are kept in `crawl/agent-works.sqlite` in the index root, under the file and lock rules of the agent topic store
  and, like it, outside the approval's digest. `crawl-work add --arxiv|--doi|--title ... --reason ... --project ...` makes one, within an
  approved crawl plan (or `--address`, above); `crawl-work list [--project <name>]` shows all of them or one project's; `crawl-work remove --id <id>` is the owner's.
  A row that a later engine reads to another form than the one stored (its `check` gives another value or key, or a request by address
  would now be routed to another kind, as after a change of the canonical form, or a value changed by hand) is a drifted row: it is never
  served, listed for an agent or counted (so it holds no place in `requests_open` and does not stop a new request for the same work), a
  queue row linked to it is set apart from the fetch, and `crawl-status` shows how many there are and their ids (`works.skipped`). The owner can still
  remove one by its id; a removed drifted row is kept, and vetoes by its stored form, by the one it is read to now and by what each of
  them is routed to, and it is listed with the value it is read to now, never as stored. Any other fault of a row, a value that is not
  text among them, still refuses the whole store (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`).
- **[builder]** An arXiv id is stored without its version. A DOI is printable ASCII of at most 200 characters, stored in lower case. A new request for a DOI that holds `@` or `://` (an email address or an address) is refused when it is added; the rule is in the add only, so a request stored before it is still read. A
  title passes the text checks of a topic and is short enough to stand in a search address (1500 characters percent-encoded). Two requests
  are for the same work when they name it by the same kind and the value is equal, for a title without case, spacing or punctuation, and
  an arXiv id and the DOI arXiv gives that paper are one name. A work with a request open is not asked for again, and a work whose request
  the owner removed is not asked for again by the same name; by another name, the crawl ends the new request where it finds the removed
  one's row.
- **[builder]** A request is open until the crawl ends it, the owner links a book to it (below) or the owner removes it. It ends with the id of an available book or with one
  reason from a fixed list in `agentworks.py`, so that nothing a server said is shown to an agent.
- **[owner]** A paper the owner filed by hand for a request is linked to it by the owner (the plan `2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request`):
  `crawl-work link --id <request> --book <book>` ends the request `available` with that book at the time of the link, whether it was open
  or had ended with a reason; the earlier reason and its time are not kept, and nothing in the store tells the owner's link from the
  crawl's end with a book. It prints the request, what it asked, the book, its title and the time.
- **[builder]** The link is refused, with one reason of `agentworks.LINK_REFUSALS` and changing nothing, for no request of that id, a
  request the owner removed, one available already, an open request whose row in the crawl's queue is `queued`, `fetching` or `kept` (the
  crawl is serving it), an open request when the queue cannot be read, a book id that is not well formed, and a book that is not in the
  library or cannot be read, is not active, holds no filed file or has no card: a book must be what the crawl itself would end a request
  with. The queue is read before the link's write and outside it, so the owner links an open request while no crawl run is in progress; a
  request that ended is not served and has no such race. A wrong link is withdrawn only by removing the request, and then the work can never be asked for again by the same name. The
  package's helper refuses the link to agents.
- **[builder]** The bounds are plan keys in `[agents]`: `requests_open` (30) requests open at once, `request_lookups_per_day` (30) to be
  looked up in a day, and `requests_per_day` (10) requested works to be fetched in a day. How the crawl serves a request is in
  `population.md`, "Requests for a work".
- **[evidence]** **The first links by the owner** (plan `2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request`, Increment C).
  On 2026-12-28, at commit `71f355b` with Python 3.15.0, the owner ran `kb crawl-work link` for two requests of the project `sc2bot`, both
  asked for by title and ended "the file could not be used", with two PDFs the owner had filed by hand with `kb capture-file` on
  2026-12-27, whose books are titled by their file name: request `4cf6d875595b90b0` ("Rock, Paper, StarCraft: Strategy Selection in
  Real-Time Strategy Games", ended 2026-12-24) with book `01MAWK9JN5PGKGWCCZC9WPKNKN` at 16:05:45 UTC, and request `db8d0c6491b6fe8d`
  ("A particle model for state estimation in real-time strategy games", ended 2026-12-18) with book `01MAWK9JNPCC8PJ06S29J48GXP` at
  16:05:50 UTC. Both books had been read earlier that day as active, holding a filed file and with a card, and the link refuses a book
  that is not. `kb crawl-work list --project sc2bot` read at 16:06:09 showed both `available` with their books and no reason (the list
  has no delay);
  `kb request-news --project sc2bot`, without `--seen`, read at 16:06:09 (to 16:01:09) listed neither, and read at 16:11:13 (to
  16:06:13) listed both, `available` with their books. Conclusion: a link is seen at once in the list and in the news of the first reply
  that reads past it.

### What a project learns of its requests

- **[owner]** An agent working in a project learns, without having to think of looking, what became of the topics and papers its project
  asked for since the project last looked (the candidate `useful-sources#tell-when-it-arrives`; the plan
  `2026-12-21-tell-a-project-what-became-of-its-requests`).
- **[builder]** `request-news --project <name>` reads the two request stores without upgrading them, and the library read only, and
  writes nothing. `request-news --project <name> --seen <cursor>` records the project's look in `crawl/request-looks.sqlite` in the index
  root, under the file rules of the agent topic store and outside the approval's digest. Neither calls a model or the network.
- **[builder]** A reply covers the changes after the project's look and at or before `read_to`, the whole second five minutes before the
  clock, fixed before either store is read. The stores stamp an event in whole seconds before they commit it, so an event written while
  they are read comes in a later reply. A project with no look, or a look older than 180 days, sees the 30 days before `read_to`.
- **[builder]** What counts as a change:
  - for each of the project's own topics that is not removed, a finish (`loaded` or `unserved`) or an expiry in the window;
  - for each of its own paper requests that the owner has not removed, an end in the window: `available` with its book, or `ended`
    with its reason. A request the owner linked to a book is an end at the time of the link, so a project that saw it end with a reason
    sees it again, `available`, in a later reply (plan `2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request`).

  A fulfilled topic is the agent's own act and is not news, and neither is its expiry. Open requests and outstanding topics are counted
  and not listed. A project's own requests are found by its key, as `crawl-work list --project` finds them. The last page of a reply
  lists the live topics with no change, as many as fit the size budget, and counts the rest (`live_left_out`); they are live again in
  the next reply.
- **[builder]** Each topic in a reply carries the number of its kept, active books whose `added` time is in the window, read as
  `crawl-topic books` reads them. At most 30 topics are read in one reply, those of the latest change first, and the others are marked
  `not_read`. When the crawl queue is busy a topic is marked `busy` and the rest of the reply stands. When the queue cannot be
  read, or the topic is removed while the reply is read, its `books` is `"unavailable"` and the rest of the reply stands too
  (plan `2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval`); any other refusal fails the reply.
- **[builder]** A reply lists at most 50 changes and stays within 48,000 printed characters, which leaves room under the helper's reader
  for its framing and escaping. Changes are ordered by time, then by a key built from the stores' own fields: `topic:<state>:<topic
  key>`, `expiry:<topic key>` or `work:<request id>`. A reply that is cut says `more` and gives a cursor, the time and key of its last
  change. Marking that cursor seen keeps every change not yet listed in the next window, including the rest of the same second. A reply
  that is not cut gives `read_to` as its cursor.
- **[builder]** `--seen` refuses a cursor that is malformed, later than a reply could show, or not after the recorded look, so a reply
  that fails or is cut short loses nothing. Whichever session of a project marks a look first takes the news for that project.
- **[builder]** The store holds one row per project key and at most 1,000 rows. It takes at most 50 new project keys in 24 hours, and drops
  looks older than 180 days on a write. When it is full a new project's look is refused, so no caller can push out a real project's look.
- **[builder]** Known limits:
  - A topic loaded and then renewed in the window shows only as outstanding, since the topic store keeps a topic's latest state.
  - A book added before the look and released from holding after it is not counted.
  - Books are counted within each reply's own window. When news is paged, a later page starts from the cursor marked seen, so a topic
    listed on a later page, or live on the last, does not count the books added between the first page's start and that cursor.
  - A project's name is a claim. An agent that gives another project's name sees which topics are that project's, which `crawl-topic
    list` does not show. It can also mark that project's look, so that project misses a round of news, and every round if it keeps
    doing so. The owner accepted both in approving the plan.
  - Invented names can fill the store: 50 a day reach the 1,000 rows in 20 days, and are kept while they are marked. A new real project is
    then refused and sees the last 30 days each time, so it sees news again, not none. With more than 50 changes in those days, it
    sees only the first page each time, since it cannot mark a cursor to reach the next.
  - `request-news` writes no store, but reading the crawl queue, as `crawl-topic books` does, can make the queue's empty `-wal` and `-shm`
    files when they are absent.

### Measured: novelty by topic on the library, 2026-12-04

- **Provenance:**
  - Run: plan `2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound`, increment A, at commit `ee9f83f`.
  - Tools: Python 3.15.0 and numpy 2.5.4, in the engine's environment.
  - Scripts:
    - the measure, sha256 `f9aa49bf155c5685b9adda2d560928ce51c79fbf2736857d0bed77cc4ff786b2`, which reads the books' `book.json` and
      `events.jsonl` and `vectors.sqlite`;
    - the spot check, sha256 `0ff9dc48cd5976739956b3c43d07521895e3c09700dcd97ab3e3cd809a57da1e`, which reads the same files and
      `cards.sqlite` for titles.
  - Both open the databases read-only. Nothing was sent out and nothing was written.
  - Two runs of the measure gave the same output, sha256 `e53746791fe8c6a36e5ae2a5bd92cfe66f823bb26fc365975e19ad9b877d485e`, with
    its line of time left out.
- **The method:**
  - A book is a book whose state is `active`, as every reader of the engine takes it. The library held 2,072 active books, 1,386
    weeded and 1 duplicate, and none removed. Every book was at version `v1`, and the measure uses only each book's current version.
  - The order is the time of its first `filed` event. Five active books have none and fall back to the time the book was added.
  - Its topic is the one of its `crawl_found` event. A book with no topic still counts as an earlier book.
  - The closeness of two books is the highest, over the neutral fields both have, of the cosine of their vectors.
  - A book's score is its highest closeness to any book filed before it. One book shares no field with any earlier book; it is not
    measured and is left out.
- **Coverage:**
  - Of the 2,072 active books, 1,975 have a vector for at least one field and 97 have none. 76 of those 97 have a topic.
  - Only 1,158 of the 1,975 have all three fields. A measure that needs all three would leave out 44% of the active books, so the
    measure uses the fields both books have. Why a field is missing (an empty field of the card, or a vector not yet built) was not
    measured.
  - Of the measured books, 1,522 have a topic, across 98 topics. 453 have none: owner-loaded, or found by following citations.
  - Topic sizes: median 16, largest 35. 74 topics have at least 10 books, and 10 have at least 25.
- **The scores over all measured books:**
  - Quantiles at 10, 25, 50, 75, 90 and 99%: 0.595, 0.645, 0.709, 0.784, 0.855 and 0.940.
  - The share over 0.80 is 20.6%, over 0.85 is 10.8%, and over 0.90 is 3.9%.
  - On the problem field alone, the numbers are a little lower: 17.7%, 9.4% and 3.6%.
- **What a close pair is:** pairs were drawn with a fixed seed and read by title.
  - Over 0.90 (77 books), five pairs:
    - variational inference and Markov chain Monte Carlo;
    - two papers on game-playing agents for StarCraft and microRTS;
    - the same page on Landauer's principle, captured twice as two books;
    - MCMC and the Metropolis–Hastings algorithm;
    - expert iteration and MuZero.
  - Between 0.85 and 0.90 (137 books), eight pairs:
    - a book on game theory in management and Nash equilibrium;
    - evolutionary game theory, twice from two sites;
    - compiler design and compilers;
    - the same book on axiomatic set theory, twice;
    - IMPALA and asynchronous methods for deep reinforcement learning;
    - two papers on real-time strategy game agents;
    - semidefinite programming and convex optimization;
    - Crazy Stone's Monte Carlo tree search and a thesis on learning search decisions.
  - Over 0.85, then, a book is on the same subject as a book already held, or a closely related method, and sometimes the same work
    captured twice.
- **By topic**, for the 74 topics with at least 10 books, the share of the last 10 books over each threshold:

  | Threshold | Topics over 0.2 | Topics over 0.4 |
  |---|---|---|
  | 0.80 | 15 | 4 |
  | 0.85 | 2 | 1 |
  | 0.90 | 1 | 0 |

  - The one topic over 0.4 at 0.85 is Formal verification of hardware, the largest topic with 35 books. 0 of its first 10 books
    are over 0.85, 6 of its last 10, and 6 of its last 25.
  - The pooled trend over 0.85, by window of 10 books in filing order, is 0.04 for the first window (74 topics), 0.01 for the second
    (35 topics) and 0.20 for the third (1 topic). Too few topics have more than two windows to read a trend: the library is too young.
- **Cost:** 1.4 seconds and 0.45 GB peak resident for 1,975 books, all pairs at once. One n-by-n matrix of float64 is 31 MB at this
  size, and grows with the square of the books. The rest of the peak, by estimate and not measured, is mostly the vectors themselves,
  which grow with the books. Increment D
  can instead compare only each new book with the books before it.
- **Limits:**
  - The closeness of card texts says that two books are on the same subject, not that the second adds nothing.
  - There is no ground truth for "full".
  - The 97 books with no vector, and new books whose vectors are not built yet, are left out.
  - The two samples are small: 13 pairs in all.
- **What the owner sets from this** (the agent's suggestion, which the owner accepted on 2026-12-04):
  - the threshold: 0.85;
  - the window: the last 10 books of a topic;
  - the factor: one minus the share of the window over the threshold, never under the floor.

  At this setting, Formal verification of hardware would fall to 0.4 of its weight. Of the other 73 topics with at least 10 books,
  one would fall below 0.8, and the rest would stay at 0.8 or more.

## Acceptance criteria

1. An agent adds a topic through the helper, and the first refill after the add searches it ahead of every seed topic, unless the
   day's cap of new-topic searches is reached, when it waits for the refill when the queue runs low. Its queue
   rows are fetched before seed rows. No approval is asked, and `crawl-run` does not refuse. The helper refuses `remove`.
2. An add that would take its project's backlog past `backlog_days`, or the outstanding topics past `max_outstanding` over all
   projects or `max_per_project` from one project, is refused with the backlog in days. Other projects' topics do not count against a
   project's backlog. Nothing is stored.
3. With agent topics outstanding, the seed side (the seed topics and the finished agent topics) still gets at least `seed_share` of each UTC day's topic searches (a refill for a
   new topic may search agent topics only) and of each day's fetches when they have rows to take. With none outstanding, the seed gets every search, as before.
4. An agent topic whose test questions are each answered by an available book at `loaded_closeness` or more, or whose novelty has
   fallen to `decay_floor` or under over a full window, is loaded and no longer outstanding. A held book does not count.
5. An agent topic whose searches that queued nothing new reach `unserved_after` in a row, a search that queued nothing and held a new
   row at a stuck site neither counting nor breaking the run, is unserved, no longer outstanding, and still searched among the seed
   topics at a falling weight.
6. A plan that names `agent_topics_per_period`, `agent_topics_period_days`, `agent_topics_share` or `discover_target` is refused with
   the names of their successors, and so is a plan whose `queue_low` is over its `queue_high`.
7. A topic text that is too long, holds an address, path, e-mail or line break, or repeats a topic, is refused by the command. An
   entry written into the store by other means that fails the same checks, or that the backstop or `max_live` would refuse, is
   dropped by the crawl, with a note in the log. A new outstanding topic is never dropped for a finished one.
8. An expired agent topic gets no queries and is still listed.
9. A topic whose novelty falls has a lower weight the next day. No weight goes under its floor, and the weights do not change within a
   day.
10. `crawl-status` shows every topic with the fields above, and `crawl-topic remove` takes an agent topic out from the next refill.
11. A change to the seed file still needs the owner's approval, as `population.md` says.
12. Refills that run several times a day ask new queries and pages of a topic by its cursor, not the same first query again.
13. An agent marks a topic its project added as fulfilled: the topic is no longer outstanding, an add the bound refused is accepted,
    the backlog's rate is unchanged and no shelf is made because of it. A renewal makes it outstanding again, within the bound.

## Governing decisions and references

- Decisions: `2026-12-04-agents-add-crawl-topics-within-a-bound` (accepted 2026-12-04). It overrides part of `population.md`.
  `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days` (accepted 2026-12-05) supersedes its bound and its fixed share.
  `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically` (accepted 2026-12-06) overrides, for a book an agent topic brought in, the same judge for every book.
  `2026-12-17-agents-ask-for-a-specific-work-within-a-bound` (accepted 2026-12-17) lets an agent ask for one specific work.
  `2026-12-27-the-backlog-bound-of-agent-topics-is-per-project` (accepted 2026-12-27) counts the backlog per project and raises the
  defaults of the ceiling and of `max_live`.
- Roadmap: `library-growth#agent-topics`.
- Related specs: `population.md` (the crawl plan, the topics file, the approval), `shelf.md` (shelves and scouts; the holding shelf and the shelves the system makes),
  `knowledge-base.md` (the library's purpose).
- References: none.
