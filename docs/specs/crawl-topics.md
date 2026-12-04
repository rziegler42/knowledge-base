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
- **[builder]** The topics of a day are fixed at its first refill. A topic added later that day is eligible from the next day, so a
  second refill on the same day makes the same picks.
- **[builder]** The bound's keys (the limit, the period, the share, the expiry, the agent topics' starting weight) and the decay's
  keys (the window, the threshold, the floor) are in the crawl plan. The owner approves
  them with the plan, once. The approval summary says, in plain words, that agents may add topics within them without asking. The
  agent topics are not in the digest, so adding one does not stop the crawl.

### Weights fall as a field fills

- **[owner]** Every topic's weight, seed or agent, falls by itself as its field fills, down to a floor. No topic reaches zero.
- **[builder]** The measure is **novelty**: of the last books kept from a topic (the window), the share that are not close in meaning
  to a book the library held before them. Closeness of two books is taken from the vectors of their three neutral fields, combined
  as the measurement of the first step chooses, and a book is close when it is over a threshold.
  - A topic's weight is its starting weight times a factor that follows novelty and never goes under the floor. The guess for the
    floor is a quarter of the starting weight.
  - Weights stay whole numbers. All weights are scaled by a fixed factor before the decay (for example 100, so that a seed weight of
    1 becomes 100 and its floor 25), and the decayed weight is rounded to a whole number of at least 1.
  - A kept book with no vector yet is left out of its topic's window until it has one.
  - A topic with fewer books in its window than the window size keeps its full weight. A topic that finds nothing is handled by
    expiry, for agent topics, and by the floor, for seeds.
- **[builder]** The window, the threshold and the shape of the factor are guesses until they are measured on the library. The first
  step of the work measures them on the books already kept, by topic, before any weight changes.
- **[builder]** The fallback if novelty proves too costly is a target count of kept books for each topic, with the weight falling as
  the count nears it. It is cheaper but cannot tell a full field from a large one.
- **[builder]** The factor is computed once a day, before the day's queries, and recorded. The weights of a day never change within
  the day, so the day's quota stays reproducible (`crawltopics.quota`).

### What the owner sees and does

- **[builder]** `crawl-status` lists the topics as one list, each marked `seed` or `agent`. It shows each topic's starting weight,
  current weight, novelty and books kept, and, for an agent topic, its project, reason, date added and expiry. It also says how much
  of the limit is used in the current period.
- **[owner]** The owner removes any topic. A seed is removed by editing the seed file, which needs a new approval as today. An agent
  topic is removed with a command (working name `crawl-topic remove`), which needs no new approval.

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
