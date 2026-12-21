# The problem search gives no gap signal for now

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-21

## Context

The candidate `useful-sources#say-what-is-missing` asks that an agent be told when the library seems to lack what it asked for. The plan
`2026-12-21-say-when-the-library-seems-to-lack-what-was-asked` measured whether the best score of the problem search separates problems
that a book of the library answers from problems that none does, and left the owner to choose a threshold from the scores, or to set
none.

What constrains the choice:

- A threshold is a closeness on one embedding set-up and means nothing on another (the plan, Assumptions).
- A likely gap that is wrong either way does harm: an agent told the library lacks a subject it holds stops looking, and an agent told
  nothing when the library lacks a subject trusts weak books.
- The corpus may not be changed after the measured report is read (the plan, Assumptions).

## Decision

No threshold is set. The reply of `problem-search` gets no gap signal, the skill `pose-a-problem` is not changed, and Increments C and D
of the plan are not carried out. The owner chose this on 2026-12-21, after reading the full table of scores, taking the recommendation
to set none.

## Alternatives considered

- **A threshold that misfires, such as 0.55 on the problem search.** Rejected: on this corpus it marks a problem the library answers
  (muffins with no eggs, 0.538) as a likely gap, and gives no signal for five of the eleven new controls and for both old ones.
- **A second trial on a corpus without the two answered controls.** Not chosen now: it needs a new plan, since this plan forbids changing
  the corpus after the run, and the overlap that remains without those two (0.045 in the problem search) shows the scores do not separate
  cleanly even then.

## Consequences

- An agent is not told that the library seems to lack a subject. It still sees the scores and the books, and judges them, as now.
- No engine change, so the crawl approval, which hashes the engine code, is not voided.
- A gap signal needs new evidence: a larger corpus whose controls are all vetted, or a signal other than the best score. Either is a new
  plan, and this record is superseded by the record that sets a threshold.

## Evidence

The gap trial of 2026-12-21, recorded in `docs/specs/testing.md` under Evaluation: `trial-problems` at commit `64c0709`, embedding model
`qwen3-embedding:4b` (dimension 2560) with a query prefix, 3,872 cards searched, corpus sha256
`75099243889d1dd4dc62c83eb61e06cc18d776ae2ea8848e9275ab0ce7d0fd0c`, report sha256
`fc46dbc2c20c5e320b5c57d291889410a0703464e06cbca6b633dea4afd05e36`. Conclusion: the highest control is above the lowest problem with an
answer, by 0.167 in the problem search and 0.253 in the card search; without the two old controls, which books of the library answer, by
0.045 and 0.132. No threshold separates them on this corpus.
