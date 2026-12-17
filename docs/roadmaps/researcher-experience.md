# Researcher experience

Status: Archived
Updated: 2026-12-17

## Purpose

Remove the places where a research agent working on a real project has what it needs within reach of the library and still does not
get it, or gets it in a form that misleads it. The roadmap is made from how agents on two of the owner's projects, a cribbage program
and a game bot, used the library.

The finish line is that such an agent obtains a paper it can name, is told when a passage is missing what its argument rests on, and
knows how to ask a theme walk, shown by each of the three in real use on one of those projects. A fourth, finding a method it cannot name,
was dropped on 2026-12-17 (see `names-for-a-need`). The
owner can then call the roadmap finished, or pause it, without that deciding anything about the other roadmaps.

It is a roadmap of its own and not part of `novel-finds.md`, whose finish line is measured by a trial of how often a lead is new to
the agent and holds up. Two of the candidates here would help an agent that wants nothing new.

## Current state

From the research sessions of 2026-12-14 to 2026-12-16 on the game bot, whose agent logged each use, and from the crawl topics of both
projects. It is mostly one agent over three days; the cribbage agent kept no such log.

- A problem search for a described need returned unrelated books, and a word search for the name of the method that answers it
  returned the right chapter at once. The agent's skill now tells it to guess such names, which helped, but it has to know them.
- An agent can ask the crawl for a topic and not for a work. Some named works came through a topic, and others that the agent could
  cite exactly did not.
- The most useful passage of those sessions turned on a formula that conversion had garbled, with nothing to say so. The agent read
  the prose around it and implemented the wrong rule.
- One problem asked of a theme walk as a situation gave nothing, and asked as a mechanism gave a lead from another field that found a
  real fault in the bot. The walk's skill does not mention the difference.

## Candidates

### names-for-a-need: Problem search suggests what other fields call the problem

- ID: names-for-a-need
- Outcome: a problem search also returns books found under the names that fields use for the need, proposed by the library, and says
  which name found which book.
- Dependencies: none.
- Boundary: in, proposing the names, searching them and showing them apart from the results by meaning. Out, changing how books are
  ranked by meaning, and judging whether a result answers the problem.
- Trigger: the owner asks for a plan.
- Dropped: on 2026-12-17, at the owner's word. Reason: the plan `2026-12-16-suggest-what-other-fields-call-a-problem` was built and
  tried, and the trial found none of the 5 books with a known answer, by name or by meaning, with `gemma4:12b` as the model, so it
  stopped before it reached any project. Step 4b of the skill `pose-a-problem` already has the agent think of the names itself and
  search them, and the skill is installed in both projects. The candidate stays in the file.

### ask-for-a-paper: Let an agent ask for one specific work

- ID: ask-for-a-paper
- Outcome: an agent that can name a work, by its title, DOI or arXiv id, asks the crawl for that work and can see whether it came and,
  if not, why.
- Dependencies: none.
- Boundary: in, the request, its bound, finding an open copy and reporting the outcome. Out, getting past a paywall or a site's
  refusal. What an agent may ask of the crawl is set by an accepted decision, so this may need a new decision record.
- Trigger: the owner asks for a plan.

### mark-garbled-equations: Say when a passage's equations did not survive conversion

- ID: mark-garbled-equations
- Outcome: a passage whose formulas were probably lost or garbled in conversion says so where an agent reads it.
- Dependencies: none.
- Boundary: in, detecting it and marking the passage. Out, recovering the formulas, and a new converter.
- Trigger: the owner asks for a plan.

### phrase-a-walk: Tell agents how to phrase a theme walk

- ID: phrase-a-walk
- Outcome: the skill for walking from themes tells an agent to write its question as what happens mechanically, not as the situation
  it is in or the decision it wants, with an example of each.
- Dependencies: none. It reaches a project when the owner approves the package and upgrades that project.
- Boundary: in, the wording of the skill. Out, the walk's lanes, thresholds and ranking.
- Trigger: the owner asks for a plan.

## Deferred work

None.

## Decisions

- [The library equips a research agent to find non-obvious ideas across fields](../decisions/2026-11-11-the-library-equips-a-research-agent-to-extrapolate.md)
- [Agents add crawl topics within a bound](../decisions/2026-12-04-agents-add-crawl-topics-within-a-bound.md)
