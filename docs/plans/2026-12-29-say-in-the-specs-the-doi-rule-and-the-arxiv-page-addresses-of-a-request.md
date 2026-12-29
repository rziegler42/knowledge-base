# Say in the specs the DOI rule and the arXiv page addresses of a request

Status: Completed
Created: 2026-12-29
Candidate: none (a correction that follows from a finding of the review of `2026-12-22-fix-small-faults-of-the-crawl-in-one-approval`, Increment D)
Specs: crawl-topics.md, population.md

## Goal

The specs say what the code of the requests for a work already does, in two places they leave out today:

- a new request for a DOI that holds `@` or `://` is refused when it is added;
- a request by arXiv id is also answered by a book filed under the paper's own page on arXiv.

When the plan is done, both are stated beside the rules they belong to, and no code changes.

## Scope

- `docs/specs/crawl-topics.md`: the `[builder]` line on how a request's value is stored (line 430: "An arXiv id is stored without its
  version. A DOI is printable ASCII ..."). Add the DOI rule.
  - The code: `agentworks.add`, the `_DOI_REFUSED` check, refuses a new DOI that holds `@` or `://` with the reason "not a DOI: a DOI holds
    no email address, no @ and no address with ://".
  - The rule is in the add path only, not in `check`, so a row stored before the rule is still read and the store stays readable.
- `docs/specs/population.md`: the `[builder]` line **Looking it up** (line 275). Add the arXiv page addresses.
  - The code: `crawlworks.book_of`, after the arXiv id and the addresses, asks `book_at_arxiv_page`. That finds a book filed under the
    paper's own `/abs/`, `/pdf/` or `/html/` page on an arXiv host, with any version or none (`webaddr.arxiv_paper`).
  - It counts the book only when the book is active and holds a filed file. A weeded page, or one a failed capture left behind, neither
    answers nor ends the request.

## Non-goals

- Any change to code, tests or the README.
- The third behaviour that the finding named: the ending of a removed request's queued row, and a log line for the rows ended. It is now
  in population.md, line 276, written by `2026-12-29-fix-five-small-crawl-faults-in-one-approval`, Increment B.
- The rows the requests step ends for a variant of a removed address, which no log line counts (an open question for the owner).
- Any other gap in these specs.

## Assumptions and constraints

- What the code does was read on 2026-12-29 at commit `f0d26dd`:
  - `engine/kb/agentworks.py`: `_DOI_REFUSED` at line 61, and its use in `add` at lines 376-377;
  - `engine/kb/crawlworks.py`: `book_of` and `book_at_arxiv_page`, lines 330-365;
  - `engine/kb/webaddr.py`: `_ARXIV_PAGE` at line 43, and `arxiv_paper`.
- The two lines are `[builder]` lines that describe what is built. Adding to them records what the code does and changes no direction.
- Nothing under `engine/kb/` changes, so the crawl's approval is kept.

## Completion criteria

1. crawl-topics.md says that a new request for a DOI holding `@` or `://` is refused when it is added, and that a request stored before
   the rule is still read.
2. population.md says that a request by arXiv id is also answered by an active book, holding a filed file, under the address of the
   paper's own `/abs/`, `/pdf/` or `/html/` page on arXiv, with any version or none; and that a weeded or empty one neither answers nor
   ends it.
3. `git diff --stat` for the commit lists only these two specs and this plan.

## Increments

### Increment A — The two spec sentences

**Outcome:** completion criteria 1 to 3 hold.
**Dependencies:** none.
**Affected areas:** `docs/specs/crawl-topics.md`, `docs/specs/population.md`.
**Steps:**
1. Read the code lines named under Assumptions again, at the commit the work starts from, and stop if they no longer do what this plan
   says.
2. Add the DOI rule to the crawl-topics.md line, after the sentence on how a DOI is stored.
3. Add the arXiv page addresses to the population.md line **Looking it up**, after the sentence on how the work is compared with the
   books.
4. Commit through the helper with this plan's paths.
**Verification:** read both sentences in the diff against the code lines named under Assumptions; `git diff --stat` shows only the
two specs and this plan. No test is run, because no code or test changes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-29-say-in-the-specs-the-doi-rule-and-the-arxiv-page-addresses-of-a-request#A`.

## Verification for the plan as a whole

The increment's verification is the plan's; nothing is rerun.

## Risks and sensitive actions

None identified. The change is two sentences in two specs, and nothing that the crawl's approval covers.

## Review record

Empty until a review is asked for.

## Deferred work

None.

## Result

### Increment A

- **Done:**
  - crawl-topics.md (line 430) says a new request for a DOI that holds `@` or `://` is refused when it is added, and that a request stored
    before the rule is still read.
  - population.md (**Looking it up**) says an arXiv paper is also found by an active book holding a filed file under the address of its
    own `/abs/`, `/pdf/` or `/html/` page, with any version or none. It says that a weeded or empty page found this way neither answers nor
    ends the request. It also says the paper's `https://arxiv.org/abs/<id>` address itself, with no version, is compared as any other
    address, so a book there that is not active ends the request with what became of it.
  - The colon before "an active book ends the request" became a full stop.
- **Verification:** the code lines named under Assumptions were read again at `c0667b4` and still do what the plan says. Both sentences
  were read in the diff against them. `git diff --stat` shows only the two specs; the plan itself was committed before the work, as
  `c0667b4`. No test was run.
- **Review:** one reviewer round, with the `reviewer` agent.
  - Applied, blocking: the first wording said no weeded page ends a request. The request's own lookup also compares the exact
    `https://arxiv.org/abs/<id>` address (`crawlworks`, where a request by arXiv id is looked up), and `is_empty` passes over only an
    active book with no file, so a weeded book at that address does end it. The sentence now limits the carve-out to the books the page
    lookup finds, and states that exception. Completion criterion 2 is met as read for the books that lookup finds; its words are part of
    the approved region and were not changed.
  - Noted: the page lookup runs for every arXiv id the lookup holds (a DOI of arXiv, and an arXiv id OpenAlex gives for a DOI or a
    title), not only for a request by arXiv id. The spec's wording ("An arXiv paper") already covers that; the plan's Goal is narrower.
  - Noted: line 430 of crawl-topics.md is long, as some lines near it are.
