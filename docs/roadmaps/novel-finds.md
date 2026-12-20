# Novel finds

Status: Active
Updated: 2026-12-20

## Purpose

Get a research agent that works on a real project to leads it could not name unaided, and that hold up when it reads the source. The
roadmap covers what stands between the agent's problem and such a lead: what the agent already knows, where a search starts, how a
theme describes what can carry over to another field, how leads are combined and judged, and what comes in from other fields.

The finish line is that a research agent working on a real project gets leads it could not name unaided, and some of them hold up
when it reads the source, and a trial, starting with a cribbage program, shows how often that happens. The owner can then call the
roadmap finished, or pause it, without that deciding anything about cards, shelves or keyword search.

It is a roadmap of its own and not part of `theme-weave.md`, whose finish line is that the themes offered at a wide setting can be
asked for and compared with an ordinary search, and which leaves out what comes into the library and any judgment of whether a find
is new.

## Current state

The figures here are from the owner's library, which is not in this repository, and from agent sessions on one of the owner's other
projects, a cribbage program.

- That agent reported on 2026-12-07 that the library helped partly: it had named most of the ideas itself before it looked for them.
  On 2026-12-11 a deep search for combinations of ideas found almost nothing new from other fields, and the combinations proposed
  were the agent's own.
- In the trial of the walk from themes, the leads the owner would follow numbered 3 of 10 for the walk's main lane, 5 of 10 for the
  next places of an ordinary search, and none for the walk's exploration lane or for random themes (`docs/specs/theme-walk.md`). The
  sample was small.
- Links of the weaves already cross fields. On 2026-12-13, over the 2,818 of 3,164 books whose shelf gives them a field, about 59%
  of the links of same mechanism joined two fields, against 74% for pairs taken at random. Computer science was 46% of those books.
- Three trials on 2026-12-19 and 2026-12-20, on the cribbage program and on two problems of a game bot, had the agent write down what
  it knew before it searched. Of 94, 80 and 85 leads, 3, 0 and 0 were marked new to the agent, and none held up when the source was
  read. Of the 84 leads that came from theme walks, 54 were off target.
- Those trials do not show how often an agent new to the library finds something new. Both projects had used the library extensively,
  so some of what it had taught them was already in their notes: 30 of the 58 ideas listed beforehand in one of the game bot's trials
  came from the project's own files, and 13 of 59 in the other. The agent that wrote each list also marked the leads. The next trial
  needs a project that has not used the library.
- Outside such trials, nothing measures whether the library helps an agent find something new to it.

That the way from a problem to a lead limits this more than the building of links does is an inference from these figures, not a
measured result.

## Candidates

### beat-what-the-agent-knows: Treat what the agent already knows as the thing to beat

- ID: beat-what-the-agent-knows
- Outcome: before it searches, the agent lists the ideas it can name unaided, leads close to them are pushed down, and the agent
  records each lead it was offered as known, useful or off-target. The records give a measure of what the library adds.
- Dependencies: none.
- Boundary: in, the agent's list, its use in ordering leads, the record of each lead and a report of the records. Out, the library
  judging by itself what is novel, and dropping a lead or a link. If the records are to order later results, that needs the owner's
  word, and may need a new decision record.
- Trigger: the owner asks for a plan.

### walk-from-project-needs: Start walks from the project's needs, not its topic

- ID: walk-from-project-needs
- Outcome: a walk can start from the problems, needs and limits of the agent's own project, matched against those parts of the
  themes and not against their summaries.
- Dependencies: none.
- Boundary: in, how a project's needs are put to the walk and which parts of a theme they are matched against. Out, keeping a
  project's text in the library.
- Trigger: the owner asks for a plan.

### transferable-themes: Make themes describe what can carry over

- ID: transferable-themes
- Outcome: a theme says in words of no field what is unknown or scarce in its problem, what feedback there is, what is assumed, and
  what kind of input its method takes and what kind of output it gives. A weave of "lifts a limitation" links a theme to one whose
  method removes a limit the first one states.
- Dependencies: none. It means extracting again from much of the library.
- Boundary: in, the added description, its extraction and check, and the new weave. Out, a change to what a card holds for a book.
- Trigger: the owner asks for a plan.

### compose-and-judge: Compose leads and judge them when they are asked for

- ID: compose-and-judge
- Outcome: the agent gets bundles, one theme for each need of its problem, taken from different fields, judges whether the parts
  fit, and its verdicts are stored.
- Dependencies: walk-from-project-needs and transferable-themes help.
- Boundary: in, the bundling and the store of verdicts. Out, the check of one fit-together step, which is
  `theme-weave#fit-together-check`, and judging every stored link ahead of time.
- Trigger: the owner asks for a plan.

### field-aware-walk: Let the walk see fields

- ID: field-aware-walk
- Outcome: distant fields have places of their own in what a walk returns, and its exploration leads are chosen by how far their
  field is, not by how close they came to the threshold of the main lane.
- Dependencies: transferable-themes helps, since a lead from a far field need not fit.
- Boundary: in, the use of a book's shelf to tell its field in the walk. Out, removing links or leads for being far or weak. The weave
  spec's statement that distance in field is a wording distance is the owner's, and changing it needs the owner's word.
- Trigger: the owner asks for a plan.

### analogous-intake: Bring in analogous fields, not more of the same

- ID: analogous-intake
- Outcome: when an agent reports a gap, the gap is also asked for in words of no field, with other fields to look in, and fields that
  the library barely holds have a few anchor books each.
- Dependencies: none.
- Boundary: in, the way an agent asks for a gap, and anchor books in thin fields. Out, new kinds of source, and pruning the topics
  or books the library has. A change to how the books of an agent topic come in may need a new decision record.
- Trigger: the owner asks for a plan.

## Deferred work

- The weaves of *builds on*, *disagrees* and *incompatible* (`docs/specs/weave.md`): not among the items the owner chose for this
  roadmap.

## Decisions

- [The library equips a research agent to find non-obvious ideas across fields](../decisions/2026-11-11-the-library-equips-a-research-agent-to-extrapolate.md)
- [The knowledge base is a standalone package](../decisions/2026-11-04-knowledge-base-is-a-standalone-package.md)
- [Agents add crawl topics within a bound](../decisions/2026-12-04-agents-add-crawl-topics-within-a-bound.md)
