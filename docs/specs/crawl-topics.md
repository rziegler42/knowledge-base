# Crawl topics added by agents, and weights that fall as a field fills

Status: Draft

## Scope

This spec covers how the topics of the unattended crawl change after the seed:

- how an agent in a project session adds a topic, within a bound the owner approves once;
- how every topic's weight falls by itself as the library fills its field, down to a floor;
- how the owner sees and removes topics.

It changes direction from `population.md` ("The crawl plan"). That spec makes the owner's topics file the only source of topics,
approved with the plan. Here the owner's file is a **seed**, and agents may add to it without asking. The decisions marked
**[owner]** were made by the owner in the brainstorm of 2026-12-04. The rest are **[builder]**: the agent's defaults, stated aloud and
not objected to, which the builder may change with a reason.

## Non-goals

- **[owner]** Retiring a topic by an agent. Agents add topics. Only the owner removes one, seed or agent.
- **[owner]** Setting a weight by an agent. Weights change only by the decay below.
- **[owner]** An approval by the owner for each topic an agent adds.
- New kinds of source: office files, text, Markdown and git repositories. The owner put them after this work.
- Shelves, scouts and per-shelf rules (`shelf.md`). A topic here is a line of search text, not a shelf.

## Assumptions and constraints

- **The approval covers the bytes of the topics file** (`population.md`; `kb/crawlapprove.py`, `digest_of`). A topic written into that
  file stops every run until the owner approves again. So agent topics are kept outside it. **[builder]**
- **A topic's share is its weight over the sum of the weights, and a section's weight is given to each of its topics**
  (`kb/crawltopics.py`, `shares` and `quota`). As built, a section with more topics takes a larger share. The fixed share below is a
  change to that rule.
- **A kept book knows the topic that found it.** A queue row found from a topic carries the topic, and the book's `crawl_found` event
  records it. A row found by following citations carries no topic (`kb/discover.py`).
- **Most kept books have vectors** (`kb/vectors.py`): one for each of three neutral fields of the card (`neutral_problem`,
  `neutral_approach`, `neutral_provides`), not one for the book. They are built in the crawl's idle window, so they lag behind new
  cards. Closeness can be measured without a model call, but the measure must choose a field or a combination, and must say what it
  does with a book that has no vector yet.
- **A refill does not run every day** (`kb/discover.py`, `fill`): it is skipped while the queue holds `queue_low` rows or more. When it
  runs it makes at most 50 topic queries (`MAX_PICKS`); at the plan of 2026-12-04, that is 16. So a topic is eligible from the next
  day, but is picked only on some days.
- **Weights are whole numbers** (`kb/crawltopics.py`, `_checked` and `quota`; `kb/crawlqueue.py`, `MAX_WEIGHT`), so that the day's
  quota is the same on every machine.
- **A row found by following citations has no topic** (`kb/discover.py`), so up to `wander_share` of the kept books count for no topic.
- **Topic text leaves the machine.** It goes to the model that writes the queries on `ned` (`kb/crawlqueries.py`), and the queries go
  to OpenAlex, arXiv, Wikipedia and LangSearch.

## Behavior

### Who adds a topic, and how

- **[owner]** The one who adds a topic is an agent in a project session, through a `kb` command of the package (working name
  `crawl-topic add --topic TEXT --reason TEXT --project NAME`). It edits no file by hand.
- **[builder]** A day, for the topics (the next day's list, the period of the limit, expiry), is the UTC date, as discovery counts
  its days.
- **[builder]** The package's helper passes `add`, `renew` and `list` to the engine, and refuses `remove`. Through the helper, `list`
  shows each topic's text and dates only, so that one project does not read another's reasons. Only the owner removes a
  topic, by running the engine directly (`python3 -m kb crawl-topic remove`).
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

### The bound

- **[owner]** One global limit on how many topics agents add per period, for the whole library, not one per project. The guess is
  5 topics in any 7 days; the owner sets the numbers in the crawl plan. **[builder]** An add over the limit is refused with the date
  when the next add is allowed.
- **[builder]** Agent topics share a fixed part of the topic queries, set in the crawl plan. The guess is 0.2. The seed topics share
  the rest.
  - Within each part, a topic's share is its weight over the sum of the weights of that part.
  - When there are no agent topics, the seed topics get every query, as today.
  - The share is what keeps agent topics from crowding out the seed, however many there are.
- **[builder]** The limit is counted over a rolling period: the adds and renewals in the last days of the period before now, from a
  history that removal does not erase, so a removal frees no slot. The check and the write are one operation under one lock.
- **[builder]** An agent topic expires 30 days after it was added (a guess, set in the plan). An agent may renew a live topic at most
  once a period, which sets its expiry to the time of the renewal plus the expiry, and a renewal counts against the global limit
  like an add. An expired topic cannot be renewed; adding it again counts as an add. An expired topic stops getting queries and stays on record.
- **[builder]** Every agent topic starts at the same fixed weight, set in the plan. Agents set no weight.
- **[builder]** The crawl reads the store strictly, as it reads the seed file. It applies the text checks again and drops, with a
  note in the log, any entry that fails them or goes over the limit. The store is outside the digest, so anything that can write
  the index root could write it, and the command's checks alone would not hold.
- **[builder]** The topics of a day are those live at the start of its UTC day. A topic added, renewed or removed during a day
  counts from the next day, and one that expires during a day keeps its place until the day ends, so every refill of a day makes the
  same picks.
- **[builder]** The bound's keys (the limit, the period, the share, the expiry, the agent topics' starting weight) and the decay's
  keys (the window, the threshold, the floor) are in the crawl plan. The owner approves
  them with the plan, once. The approval summary says, in plain words, that agents may add topics within them without asking. The
  agent topics are not in the digest, so adding one does not stop the crawl.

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
    weight a topic has had as a group of its own).
  - Weights stay whole numbers. All weights are scaled by a fixed factor before the decay (for example 100, so that a seed weight of
    1 becomes 100 and its floor 25), and the decayed weight is rounded to a whole number of at least 1.
  - A kept book with no vector yet is left out of its topic's window until it has one.
  - A topic with fewer books in its window than the window size keeps its full weight. A topic that finds nothing is handled by
    expiry, for agent topics, and by the floor, for seeds.
- **[builder]** The window, the threshold and the shape of the factor were measured on the books already kept, by topic, before any
  weight changed (the measured entry below), and the owner set them from it (above).
- **[builder]** The fallback if novelty proves too costly is a target count of kept books for each topic, with the weight falling as
  the count nears it. It is cheaper but cannot tell a full field from a large one.
- **[builder]** The factor is computed once a UTC day, before the day's queries, and recorded with each topic's novelty and number of
  books (`kb/topicdecay.py`). The weights of a day never change within the day, so the day's quota stays reproducible
  (`crawltopics.day_quota`). The record is outside what the approval covers, so the weights are worked out from it with the approved
  plan's floor, and a record written by other means can move a weight only between its floor and its full weight. The day keeps the
  starting weights, and the log says so once a day, when the measure cannot run or fails (no numpy, no file of vectors made by the
  configured embedding model, any other error), when the record cannot be written, and when it is lost after the day's measure; a
  record that cannot be read gives the starting weights until the owner removes it. No failure of the measure stops the refill.

### What the owner sees and does

- **[builder]** `crawl-status` lists the topics as one list, each marked `seed` or `agent`. It shows each topic's starting weight,
  current weight, novelty and books kept, and, for an agent topic, its project, reason, date added and expiry. It also says how much
  of the limit is used in the current period.
- **[owner]** The owner removes any topic. A seed is removed by editing the seed file, which needs a new approval as today. An agent
  topic is removed with a command (working name `crawl-topic remove`), which needs no new approval.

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

1. An agent adds a topic through the helper, and the next day's quota includes it in the list it draws from. It is picked on the
   days the quota gives it. No approval is asked, and `crawl-run` does not refuse. The helper refuses `remove`.
2. An add beyond the global limit in its period is refused with the date of the next allowed add. Nothing is stored.
3. With agent topics present, their combined share of a day's topic queries equals the plan's share within rounding over the days,
   whatever their number. With none, the seed gets every query.
4. A topic text that is too long, holds an address, path, e-mail or line break, or repeats a topic, is refused by the command. An
   entry written into the store by other means that fails the same checks, or goes over the limit, is dropped by the crawl.
5. An expired agent topic gets no queries and is still listed.
6. A topic whose novelty falls has a lower weight the next day. No weight goes under its floor, and the weights do not change within a
   day.
7. `crawl-status` shows every topic with the fields above, and `crawl-topic remove` takes an agent topic out from the next day.
8. A change to the seed file still needs the owner's approval, as `population.md` says.

## Governing decisions and references

- Decisions: `2026-12-04-agents-add-crawl-topics-within-a-bound` (accepted 2026-12-04). It overrides part of `population.md`.
- Roadmap: `library-growth#agent-topics`.
- Related specs: `population.md` (the crawl plan, the topics file, the approval), `shelf.md` (shelves and scouts, not changed here),
  `knowledge-base.md` (the library's purpose).
- References: none.
