# Useful sources

Status: Active
Updated: 2026-12-21

## Purpose

Help an agent that already knows its problem find a source that fits it, read the parts that matter, and get what the library lacks.
The roadmap covers what stands between such an agent and a source that changes what it does: how a gap is shown, how the agent learns
that what it asked for has come, how it reads past the card, and how the effect is recorded.

The finish line is that an agent with a known problem finds a fitting source, or is told that the library lacks one and can request it;
that it reads the parts that matter; and that a record from real projects shows how often a source changed a decision, a design or a
test. The owner can then call the roadmap finished, or pause it, without that deciding anything about the other roadmaps.

It is a roadmap of its own and stands beside `novel-finds.md`, whose finish line counts leads the agent could not name unaided. A
source counts here even if the agent knew the idea. It is not part of `library-growth.md`, which covers what comes into the library
and who points the crawl. The decision of 2026-11-11 keeps its purpose, finding ideas that are not obvious across fields; this roadmap
serves its point 5, that the library also answers what an agent asks.

## Current state

From three trials on two of the owner's projects, a cribbage program and a game bot, on 2026-12-19 and 2026-12-20. They were made to
count new ideas (`novel-finds.md` has the counts), so what follows is what their reports say besides, and not a measurement of this
finish line.

- The most useful thing in the trial on building placement was a paper read in full. The project's notes held only its conclusion. The
  paper also says that layout matters only when the two armies are nearly matched, and that changed the design of a test.
- A word search for a method the library lacks returned books that share a word with it. The search does say that a match is partial
  and which words are missing, but not that the library seems to lack the method. A match of all the words can also be a page where they
  stand far apart.
- An agent can list its project's topics and paper requests and see their state. Nothing tells it of a change, so it has to look.
- Nothing records, in one form across projects, which source was used and what it changed. The game bot's project keeps a log of its
  own in prose.

## Candidates

### record-what-changed: Record which source was used and what it changed

- ID: record-what-changed
- Outcome: an agent notes which source it used and what it changed (a decision, a design, a test, or nothing), and the records of the
  projects can be counted together.
- Dependencies: none. The other candidates are easier to judge once it exists.
- Boundary: in, the record, where it is kept and a report of the counts. Out, the library judging whether a source was useful, using
  the records to order results, and keeping a project's private text in the library.
- Trigger: the owner asks for a plan.

### say-what-is-missing: Say when the library seems to lack what was asked for

- ID: say-what-is-missing
- Outcome: a search for something the library does not hold says so plainly and names how to request it, so that books that only share
  a word are not taken for an answer.
- Dependencies: none.
- Boundary: in, how a search tells a likely gap from a match, and the pointer to a request. Out, making the request without the agent,
  changing the bounds on requests, and hiding the weak results.
- Trigger: the owner asks for a plan.

### tell-when-it-arrives: Tell a project what became of its requests

- ID: tell-when-it-arrives
- Outcome: an agent working in a project learns, without having to think of looking, that a topic or paper the project asked for has
  arrived, or that its request ended and why, such as no open copy.
- Dependencies: none.
- Boundary: in, showing the changes since the project last looked. Out, messages outside an agent's session, finding more copies, and
  getting past a paywall or a site's refusal.
- Trigger: the owner asks for a plan.

### read-what-matters: Read past the card to the method, its conditions and its limits

- ID: read-what-matters
- Outcome: an agent goes from a search result to the parts of the source that state the method, when it holds and where it fails, and
  does not rest a decision on the card or the conclusion alone.
- Dependencies: none.
- Boundary: in, how the agent is guided to those parts and how it says which it read. Out, a change to what a card holds, and summaries
  that stand in for reading the source.
- Trigger: the owner asks for a plan.

### library-in-design-work: Ask the library while brainstorming, planning and deciding

- ID: library-in-design-work
- Outcome: an agent that brainstorms a design, drafts a plan, writes a decision record or proposes a roadmap candidate asks the library
  at the points where a source could change the work: what exists and what was tried, the method and the verification of an increment,
  the alternatives of a decision, and whether a candidate's outcome is already reached somewhere. The skills of that work allow it, and
  what a source changed is recorded as for any other use.
- Dependencies: record-what-changed, so that a change made in design work is counted with the rest.
- Boundary: in, where each of those skills turns to the library, soft counts per task in the skills' text (the owner chose these over a
  hard ceiling, since requests to the crawl are already bounded and searches only read), general words in every question, and citing
  a book by its source. Out, a hard ceiling on searches or reads, new bounds on requests to the crawl, a library step in drafting a
  spec, and a library the design work cannot do without.
- Trigger: the owner asks for a plan.

## Deferred work

- Nothing yet.

## Decisions

- [The library equips a research agent to find non-obvious ideas across fields](../decisions/2026-11-11-the-library-equips-a-research-agent-to-extrapolate.md)
- [Agents add crawl topics within a bound](../decisions/2026-12-04-agents-add-crawl-topics-within-a-bound.md)
