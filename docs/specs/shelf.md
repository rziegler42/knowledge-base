# Shelf

Status: Draft

This specifies the shelf, a place in a fixed schema of topics that groups books, carries the rules under which books are filed
automatically, and decides who may see what. It belongs to the design in `knowledge-base.md` and builds on the book in `book.md`.
**Nothing here is final.** The spec stays `Draft` until the owner approves it, and any statement can be reopened. Each statement
carries one of three marks:

- **[agreed]** The owner said it. It is the working position and it can still change.
- **[proposed]** The assistant's suggestion. The owner has not decided it.
- **[idea]** Exploratory. It is recorded so it is not lost, and it is not a requirement.

Much of this spec was split out of `knowledge-base.md`, and those statements keep their marks. The rest was added in the
conversation that followed.

## Scope

A shelf is a place in a fixed schema, a tracked list of shelves built from OpenAlex and the Library of Congress classification (decision
`2026-11-14-the-shelf-schema-is-our-own-list-from-openalex-and-lcc`). It has a scope statement, and, once activated, a set of rules and a state, which
are kept in the library. This spec covers the schema and how a shelf is activated and defined, the limits it can carry, its states (dormant, scout,
active; an active shelf is new, seeding, steady or paused), how it is seeded and kept growing, how the crawler behaves, how books are placed and
placed again, its safeguards, and whether it is shared or private. It does not cover what a book is
(`book.md`), the themes inside books (`theme.md`), the card, the weave, or the library as a whole; they have their own specs.

## Non-goals

- **[agreed]** Roles and fine-grained access control. A shelf is shared or private and nothing finer.
- **[agreed]** Any limit on the size of a shelf, its number of books, or the number of shelves in a library, unless the owner sets
  one for a shelf.
- **[agreed]** Judging licenses. The tooling records the terms a source states and does not decide what is allowed.

## Assumptions and constraints

- A book sits on one home shelf (`knowledge-base.md`, `book.md`). The shelf is metadata of the book, so moving a book to another
  shelf moves no bytes.
- Everything fetched from outside is untrusted data. The crawler is a fixed fetcher with rules and not an agent, so untrusted
  text cannot add a new source domain, and what it can influence (work cited by held books, alternate copies) is bounded by the
  shelf's allowed sources and relevance rules.
- The owner's wishes about rights: the tooling does not know the law where the owner lives, does not want to restrict, and
  assumes permission to use content unless a source specifically says otherwise.
- Every pipeline stage runs on whatever models the owner lists, local or cloud, and the owner has on/off switches for model work, globally and per machine
  (`knowledge-base.md`, Models).

## Behavior

### Creating and defining a shelf

- **[agreed]** The owner can create shelves remotely, without a terminal, and the actions that need the owner use the workbench's
  permission levels (`block`, `ask`, `delegated`, `none`), set per action by the owner. See "Permission levels" below.
- **[agreed]** Activating a shelf has two parts: an agent may propose it, and approving the proposal is the governed action. A shelf that
  is in the schema and has no rules file is dormant; approving rules for it makes it a scout or an active shelf. A shelf outside the schema is a
  schema revision (see "The schema and the standard classifications").
- **[proposed]** A shelf's identity is its entry in the schema: a stable slug, a name and a one-sentence scope statement, which placement
  matches against. Its rules, state and priority are in the library. No charter or required question list.
- **[agreed]** Filing is mostly automated. The owner, with the help of an AI, defines a shelf together with its limits, such as
  license, size and fetch speed. Once the owner approves those rules, candidates that meet them are filed without per-book approval.
- **[proposed]** A shelf has two scopes, which need not match. The scope sentence in the schema is for placement: a book is matched against it. The
  *fetch scope* in the rules is for the crawler: what it looks for and what relevance is scored against. It starts as the schema's sentence and may be
  narrower or wider; the library report shows where they differ. Placement uses the first and filing uses the second.
- **[proposed]** The limits a shelf can carry: the fetch scope, allowed sources and file types, an optional license rule (none
  by default), a size limit per item, optional limits on total size and book count (none by default), fetch speed per site, a daily
  budget for fetches and model calls, and a relevance threshold. An AI proposes the rules and defaults, the owner reviews them, and
  the approval action approves the exact rules, bound to a digest of them. A change to a rule needs a new approval, and an agent
  cannot change a rule.
- **[proposed]** Each shelf has its own daily cap on fetches and model calls. Separately, the library's total capacity is divided
  between shelves by their weights (see "Priority between shelves"), so there is no separate library-wide cap unless the owner
  sets one.
- **[agreed]** The owner may edit a shelf's rules file by hand or change it through the AI and commands. Either way the change
  alters the file's digest, so it takes effect only after it is approved again.
- **[proposed]** Until then the shelf keeps working under the last approved rules: the host keeps each approved version of the rules as a snapshot
  bound to its digest, and the crawler reads the snapshot and never the file that was edited. If the host cannot find the approved snapshot, the shelf pauses.
- **[proposed]** The rules are a small plain-text file per shelf, kept in the library and not in the repository. The proposal shows
  the owner a plain-English summary: what will be fetched and from where, how fast, what it will not do, the daily budget, and
  whether the shelf is shared. A changed proposal shows what changed.
- **[proposed]** A proposal for a new shelf states its visibility explicitly in the plain-English summary. The default stays
  shared.
- **[agreed]** The owner does not want to limit the size of a shelf, the number of books on it, or the number of shelves in a
  library. There is no such limit unless the owner sets one for a shelf.
- **[proposed]** The schema's levels (domain, field, subfield, topic) are the sections, so no grouping of hundreds of shelves needs to be designed
  apart from the schema.

### Permission levels

The levels work as the workbench defines them (`command-permissions.md` in the workbench): `block` means the owner at a terminal,
`ask` means the agent runs the action and the owner confirms a prompt on their channel, including a remote one, with the command
carrying the digest of its preview, `delegated` means a gate the action declares has passed, and `none` means nothing is needed.
The owner sets a level per action in their personal settings, and the workbench default for an owner-run action is `block`.

- **[agreed]** These shelf actions are governed, each with its own key. The key names are provisional. Every one defaults to
  `block`, as the workbench does, and the owner opts in per action with `ask`.
  - `shelf-approve`: approve a shelf's rules, which also activates the shelf, as a scout or an active shelf, and starts seeding. It is the
    action that matters most. A change of scope, priority or any other rule goes through it too.
  - `shelf-visibility`: change a shelf from shared to private or the reverse.
  - `reshelve-approve`: approve a reshelving list, which shows any change of visibility. Emptying a shelf, and placing books again after a
    schema revision or a change of the matcher, are reshelving lists.
  - `shelf-resume`: resume a paused shelf.
  - `shelf-reseed`: run seeding again.
  - `book-weed`: remove books, one or a whole shelf's worth, which deletes data.
  - `shelf-retire`: return a shelf that has no active books to dormant. A shelf is never deleted from the schema.
  - `schema-adopt`: take a new version of the schema file into use in the library. A revision of the schema is first made as a change to
    the tracked file through the project's plan and decision process, which is where the owner approves its content; this action is the library's
    own step. Its preview prints the digest of the new file and the reshelving list it causes, the command carries that digest, and a file that
    differs from the previewed one is refused. Like the others it ships at `block`, offers all four levels, and is logged.
- **[proposed]** These are agent-safe and need no level: *propose a shelf* or a rule change (it writes only a pending proposal, which
  has no effect), *preview a proposal* (prints the summary and its digest), and every read.
- **[proposed]** Each governed action has a preview that prints the digest, as the workbench requires of a command that offers
  `ask`. A pause by the circuit breaker needs no level, because
  stopping is always safe.
- **[agreed]** Every governed action offers all four levels, `block`, `ask`, `delegated` and `none`, and ships at `block`. The
  owner chooses per action. Today the workbench offers `delegated` only for plan approval, where the gate is a converged, sealed
  review, so `delegated` for a shelf action needs a gate that the action declares, and that gate is an open question
  (`library.md`). Until it is defined, `delegated` reads as `block`, as the workbench reads it for an action without a gate.
- **[idea]** A later gate for shelf rules might be a review of the proposal by a second model plus a check that the rules stay
  inside bounds the owner set, but this needs a change in the workbench.
- **[agreed]** The host decides. A governed action runs as the host's own helper, which computes the digest of the exact rules
  itself. The host also has a ceiling in the owner-only config, such as "approval only at a terminal on the host", and the stricter
  of the client's level and the host's ceiling wins. The client's `ask` prompt is only the confirmation channel. As in the
  workbench, anything with a shell as the owner on a trusted machine is treated as the owner.
- **[agreed]** The host cannot verify a client's `ask` prompt, so what it accepts as proof of approval is the client's workbench
  level for that action within the host's ceiling, plus the digest it computes itself. There is no separate approval credential. A
  stricter option for chosen actions may be added later without redoing this design.
- **[agreed]** Credentials stay out of this. A machine token, a project token and a guest token are not created or shown through an
  `ask` prompt, and an agent never holds a machine token or the power to enrol a machine or create a guest token. An agent reads
  through a project token. Creating tokens stays `block`.
- **[proposed]** At `ask` the confirmation proves the owner saw the command and a digest, not that they read every rule. The
  summary is therefore short, and the digest is bound to the exact rules file, so rules changed after the preview do not match.
  The workbench accepts that a script an agent writes could get around an `ask` prompt, and shelf approval inherits that limit.
- **[proposed]** The default host ceiling is "governed actions only at a terminal on the host", so a level of `ask`, `delegated` or
  `none` takes effect only after the owner loosens the ceiling, for example to allow approval with `ask` from enrolled machines.
- **[proposed]** The host helper, not the proposer, renders the plain-English summary of the rules, deterministically from the rules
  file. Any text of untrusted origin in it (a scope statement written by an AI, a wanted-topic description) is shown as quoted
  data.

### Relevance

- **[agreed]** The relevance threshold errs loose. Noise is bad, but losing something that could lead to a novel concept is worse, in
  line with the guiding principle in `knowledge-base.md`.
- **[proposed]** Relevance is scored in two steps. A cheap embedding similarity to the scope statement is a first filter, set low.
  Candidates that pass get a short local-model judgment with a one-line reason.
- **[agreed]** Approving a shelf's rules starts seeding at once, with no preview before it goes live. **[proposed]** The threshold
  is therefore tuned from what the first batch actually filed: the shelf's status shows sample accepts and rejects near the
  threshold, and the owner moves the threshold, which is a rules change that goes through approval. Because relevance errs loose,
  the first batch may hold some noise, and weeding it is the owner's governed action. A shelf's scope can be widened later, and widening runs seeding again.
- **[proposed]** A candidate rejected near the threshold is not discarded without a trace. It goes on the seen list with its score
  and reason, so the owner or an agent can pull it back. Clear rejects are recorded with a reason too, so they are not fetched again.
- **[proposed]** A source whose topic is adjacent to the scope but outside it can be filed on the shelf nearest to it, flagged
  with the near-scope flag, and not rejected. The shelf's own rules still apply.
- **[agreed]** The near-scope flag is a label. It is returned in results so an agent can weigh it, and it does not demote the book
  in ranking, because losing a lead is worse than noise.

### The schema and the standard classifications

This section replaces the earlier position that shelves are owner-defined, flat and not a classification, and that a classification is only an optional
label (a "bucket"). The decision `2026-11-14-the-shelf-schema-is-our-own-list-from-openalex-and-lcc` (accepted) sets the position below; where this
spec and that record differ, the record wins.

- **[agreed]** A shelf is a place in a fixed schema kept as a file in this project. The shelving exists to focus the fetch engine on a topic
  and to know how many books the library holds on it. A model places each new book on the best-fitting shelf, and a book is not reshelved as the
  library grows.
- **[agreed]** The schema is the project's own combination of OpenAlex and the Library of Congress Classification, and not either alone.
  Finer shelves are OpenAlex's topics, as children under its subfields. The owner would rather have too many shelves than too few.
- **[agreed]** Each shelf has a flag that says whether it is a slim *scout*, holding a small number of anchor books that the weave can reach, or an
  *active* shelf that the engine fills, and a priority of importance. Scouts are placed at the subfield level only; a drill-down to the topics under a
  subfield starts on evidence. A research agent proposes and does not command; the owner approves.
- **[agreed]** The schema is built before the experiments that need it (`docs/plans/2026-11-14-build-the-shelf-schema.md`).
- **[proposed]** The file holds identity only: for each shelf a slug of our own (lowercase, unique, never changed), a name, a level (domain, field,
  subfield, topic or custom), its parent, its OpenAlex identifier, for the shelves taken from the Library of Congress its subclass code, and one scope
  sentence; and it names the OpenAlex snapshot it was built from and the source of every part, with a retrieval date and a hash. The flag, the
  priority, the counts and the state of a shelf are the library's data, not the file's. A shelf with no entry there is dormant and takes its parent's priority.
- **[proposed]** Every OpenAlex topic is in the file from the start. A drill-down therefore activates a shelf already in the file and adds nothing to it.
  Only a topic OpenAlex does not have (a custom shelf), a new OpenAlex snapshot, or a finer shelf under a parent is a **revision** of the file, recorded
  and approved by the owner, **except the shelves the system makes for the books of an agent topic** (below, "Emptying and removing a shelf"): they are kept in a file of their own and need no approval. A shelf is never deleted, and only the books of a parent shelf are placed again after a revision.
- **[proposed]** The Library of Congress part is a short, reviewed list of subclasses for fields OpenAlex does not cover (crafts and trades,
  recreation, the military, the arts and the humanities), as shelves of level custom. Only names and codes of subclasses are kept.
- **[agreed]** The tooling bundles no classification schedule. The file holds names and codes only, so the rights of any schedule are not the
  tooling's concern.
- **[agreed]** A standard classification is also optional book metadata (`book.md`), recorded when a source provides it, and placement may use it as a hint.
- **[proposed]** The weave reads the distance between the shelves of two themes from the schema: the level at which their shelves first share an
  ancestor (the same subfield, the same field, the same domain, or none). This is a cheap, model-independent measure of how far apart two fields
  are, and a custom shelf has no known distance.
- **[proposed]** A library report shows which subfields have scouts or active shelves and which have none, so that the library grows in breadth, as
  the brainstorm report's tiers intend. The levels of the schema are its sections.
- **[idea]** A shelf proposal could suggest a scope by listing the shelves that most of its seed candidates fall on, as information for the
  owner and not as a rule.

### Priority between shelves

- **[agreed]** The owner can give priority to the shelves they are more interested in, and no shelf is starved by it.
- **[agreed]** A shelf has a priority weight, a small whole number with a default that is the same for every shelf. It is part of
  the shelf's rules file, so a change goes through the same approval as any other change of rules.
- **[agreed]** The weight divides the library's limited capacity in proportion: the daily fetch budget, the crawler's visits, and
  the order in which model work from different shelves is taken from the queue. Within one shelf the order stays as it is
  (newest and most relevant first).
- **[agreed]** Priority is a share and not a strict order. Every shelf with work waiting gets at least a guaranteed minimum share,
  a setting, so that a shelf of low weight still advances. The owner may set the minimum to a higher value, and cannot set a
  shelf's share to nothing without pausing the shelf explicitly.
- **[agreed]** Waiting work also ages: the longer an item has waited, the more its priority rises, so no item waits for ever
  because other shelves keep arriving.
- **[agreed]** Priority affects only how fast a shelf grows and is processed. It does not affect what a search returns or how
  results are ranked, so a low-priority shelf is searched on equal terms.
- **[proposed]** A topic shelf with no weight of its own takes its subfield's. The weight may also be raised by bonuses for how often searches
  reach the shelf and for an agent's proposal, each capped, and a scout has a fixed small allotment that no weight takes away. A bonus changes
  only how fast a shelf grows, never what a search returns.
- **[proposed]** A share of the fetch budget (a setting; the first guess is 20 percent) is exploration: it goes to scouting fields that no weight,
  interest or demand has asked for, so that growth does not follow only what is already asked.
- **[proposed]** The library report shows, for each shelf, its weight, the share of capacity it actually received, and the age of
  its oldest waiting item, so the owner can see whether a shelf is being starved.
- **[idea]** How the shares are scheduled is defined in `pipeline.md` ("Scheduling and priority"). The weights here are only the
  input.

### Demand from searches

- **[agreed]** Searches that find little are a signal for growing the library where it is needed. The owner likes this because it
  helps flesh out the library in a deterministic way. Searches must not be the only driver, but they help prioritise and direct the
  crawler.
- **[proposed]** A *gap* is a search whose best results are weak by fixed score rules (no result above a score floor), not by a model's opinion, so the same searches give the same gaps. The
  rules are settings, and the searches come from the usage log (`reading.md`). The feedback "not useful" is kept and shown with the
  topic, but it is not a trigger for a gap.
- **[proposed]** Gaps are grouped by the similarity of their queries, using the pinned embedding model and a fixed method. Each group
  becomes a *wanted topic*: a short description taken from a representative query, its evidence (how many separate searches, from
  how many projects, over what dates), and the nearest shelf or none.
- **[agreed]** A wanted topic counts distinct projects and tokens, not raw searches, so one agent repeating a search does not
  make demand.
- **[agreed]** A wanted topic needs repetition before it affects the crawler: at least a set number of separate gap searches, or
  searches from more than one project, over more than one day. One odd query steers nothing.
- **[agreed]** The owner does not review wanted-topic text before it is used. Once a wanted topic meets the repetition rule, a model
  derives the queries for external sources from it, after a filter has removed anything that looks like a project name, a path, a
  codename or another identifier. The text of every external query is logged and shown in the library report with its wanted
  topic, so the owner can see what was sent and dismiss a topic.
- **[proposed]** The filter lowers the chance of a private detail reaching a search engine and cannot remove it, because a query
  written from a private project may carry it in ordinary words. The derived query describes the subject in general terms and not
  the project's wording, and the owner can turn external queries off for a shelf or for the library, which stops this step and
  nothing else.
- **[agreed]** A wanted topic that falls inside an active shelf's scope becomes an extra seed query for that shelf's crawler. It is
  searched across the sources the shelf already allows, under the shelf's approved rules, so it needs no new approval. A candidate
  it finds goes through the normal relevance filter and filing.
- **[proposed]** A wanted topic that falls on a dormant shelf or on a scout becomes a proposal to activate it (a scout to become active, or a dormant
  topic to become a scout or an active shelf); one that fits no shelf of the schema becomes a proposal for a schema revision (a custom or a finer
  shelf). It is never applied on its own, except that the books of an agent topic that fit no shelf get a shelf the system makes (below). Approval is the usual governed action (`shelf-approve`), or the owner's acceptance of a revision.
- **[agreed]** A research agent may propose a topic of interest, a shelf to fill or a scout to become active, and does not command the engine.
- **[proposed]** A topic proposed by an agent enters as a wanted topic of its own kind, under the same repetition rule, the same cap and the
  same logged and dismissible queries as a topic derived from gaps, so that an agent's own knowledge, which is common, cannot steer growth alone.
- **[proposed]** What starts a drill-down from a scout to its topics is evidence: on day one the number of links from the scout's themes to themes of
  other fields and how often the fixed questions of the walk trial reach it, and later agent use, searches that find little, and the owner's request.
  A drill-down proposes the two or three topics nearest to the lead that was followed, not all of a subfield's children.
- **[agreed]** Demand is one input among several and has a cap. A setting limits the share of the crawler's capacity that demand
  may take, so the rest still goes to the shelf's own scope and to following the citations of books already held. The owner's shelf
  weights stay primary (`shelf.md`, "Priority between shelves"): demand adjusts emphasis inside a shelf and proposes new shelves, and
  does not override the weights.
- **[proposed]** Within a shelf, relevance to an open wanted topic is one more factor in the order of work, after the existing
  "newest and most relevant first", and it is bounded by the same cap.
- **[agreed]** The owner can see the wanted topics with their evidence in the library report, and can dismiss one (it is then
  suppressed), pin one, or add one by hand. A topic added by hand is a deterministic want list and counts as demand with no
  repetition needed. These owner actions are governed actions with the default `block`, and an agent cannot perform them at `block`
  or `ask` without the owner.
- **[proposed]** The loop closes. After books are added, the stored gap queries are run again, which is cheap because it uses
  embeddings and no model. A wanted topic whose queries now find results above the floor is marked answered, and the next search
  from an affected project is told that the library has since added something on its earlier unmet need. The check is computed over
  the visible subset of each project's or guest's own token, so it never reveals a hit on a shelf the reader cannot see.
- **[proposed]** Demand is untrusted data. A query is written by an agent that may have read untrusted content, so a query can
  never name a URL to fetch. Only the shelf's allowed sources are searched. Demand needs repetition, is capped, and is visible to
  the owner, which limits how far an injected query can steer the crawler.
- **[proposed]** A wanted topic that matches a private shelf stays private: it is invisible to a guest, as the shelf is.

### Suggesting schema revisions

The schema is fixed, so shelves are not split or merged. The library may still suggest a change of the schema.

- **[agreed]** The library may suggest a revision of the schema, such as a finer shelf under a parent.
- **[proposed]** A suggestion is information and never acts on its own. It appears in the library report with its evidence, and
  if the owner accepts it, it becomes a revision of the schema file (made and approved through the project's plan and decision process, and taken
  into use by `schema-adopt`) and an ordinary reshelving proposal for the books of the parent shelf, listed and approved as a list, with any
  change of visibility shown.
- **[proposed]** The signals are measurable and use the card embeddings the library already holds, with no model call. A shelf
  whose cards fall into distinct, far-apart groups may need a finer shelf. Books that keep producing near-tie placements, or that fit no shelf
  well, may need a custom shelf. A scout that stays small is not a signal: scouts are small by design.
- **[proposed]** A suggestion shows the groups it found, with sample books from each, so the owner can judge whether a cluster is
  meaningful. A cluster is not always a topic, and the owner decides.
- **[proposed]** A suggestion that was declined is remembered, so it is not repeated unless the evidence has changed.

### Renaming a shelf

- **[proposed]** A shelf has a stable id, like a book's, and a name. Books, the seen list, the event log and the catalog refer to the
  shelf by its id, so renaming changes no bytes and breaks no reference.
- **[proposed]** The previous names are kept as aliases, so a command, a skill or a note that uses an old name still finds the
  shelf, and the result says the name has changed. An old or retired shelf name asked for by a token that cannot see the shelf gets
  the same answer as a name that never existed ("no such shelf"). Aliases created while a shelf was private are dropped when it is
  made shared.
- **[proposed]** The name is part of the schema, so a rename is a revision of the schema file, approved by the owner. A slug is never
  changed. This keeps one rule: an agent cannot change a shelf's rules or the schema.
- **[proposed]** On a shared shelf, a guest sees the new name at once. A private shelf stays invisible whatever its name.
- **[proposed]** Adding a finer shelf under a parent is a revision of the schema and not a rename: a proposal places the parent's books
  again, shows any change of visibility, and is approved as a list. Shelves are not merged, and a shelf is never deleted.

### Emptying and removing a shelf

- **[agreed]** Emptying a shelf moves its books to other shelves and deletes nothing. The move is listed before it runs, with a reason
  for each book and any change of visibility, and approved as a list.
- **[agreed]** A book that fits no other shelf goes to a holding shelf, one per library, and not into deletion. It is searchable
  by the owner, and it is a candidate for any shelf created later. The holding shelf is private, because hiding a book from a guest
  can be undone and exposing one cannot, and the proposal shows the change of visibility (**not built**: the shelf is not yet private).
- **[agreed]** The holding shelf is named `holding`. Only books moved from other shelves go onto it, **with two exceptions**: the crawler puts there a book of an agent topic that passed the judge by its topic and not by a shelf (the decision
  `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`), and a crawl book of any topic or none whose best match is a shelf the system made, so that it waits for its card and then
  reaches that shelf (the owner's direction of 2026-12-07, in the plan `2026-12-07-hold-a-book-the-judge-keeps-by-a-made-shelf-so-it-reaches-that-shelf`). Such a book never founds a shelf.
  Relevance scoring never files onto it.
- **[agreed]** **The system makes a shelf for the books on `holding`, with no approval, when the first of three things happens:** a group of 3 books of one topic that are close to one another and near no shelf; the topic ends (loaded, unserved or expired) with books waiting; or a book has waited 30 days (a book that has waited takes with it the books of its own cluster that are close to it, and a lone book gets a shelf of its own). **No duplicate:** a book whose topic already has a shelf of the file goes to that shelf, however far (the nearest, if there are two), even when it is near another shelf; a book the judge kept by a shelf of the file goes to that shelf with no new score, is never grouped, and waits if that shelf is gone; any other book that is itself near a home shelf of the schema or a shelf of the file goes to that shelf; and the groups of one topic that are due in one pass make one shelf. A group's mean never sends books to a shelf: the decision `2026-12-07-a-held-book-goes-to-a-shelf-by-its-own-closeness-and-a-topic-keeps-one-shelf`, which supersedes point 4 of the decision of 2026-12-06, after the first live pass sent three books that no shelf kept to a shelf that only their mean was near (the plan `2026-12-07-assign-a-held-book-to-an-existing-shelf-only-when-the-book-itself-is-near-it`). Its cost: books that together match a dormant shelf of the schema, though none alone does, get a shelf of their own instead of activating it.
- **[builder]** **Built** (`shelfmake`, `shelfapply`, `shelfname`, `crawlshelves`): the shelves the system made are rows of one file, `library-shelves.sqlite` in the index root (a shelf and its vector in one row, written whole and renamed into place; the engine makes the slug; a link, a file others can write, a file not the owner's or a damaged one is refused), and not of the schema, so no stored proposal turns stale. The judge and the near-shelf check read this file as well as the home shelves of the schema (never a subfield, field or domain shelf), so a book near a made shelf is kept by that shelf and not by its topic; such a book waits on `holding` (with `crawl_judged` `via` made-shelf) and the shelf step moves it there, basis `near-shelf`. The name and one scope sentence come from the optional chat task `shelf-name` (the owner sets its entry; with none, or when its reply is refused, the topic's own text names the shelf), the vector is the embedding of `name. scope`, and the books then move with one `reshelved` line each (basis `topic-shelf` or `near-shelf`). A book moves only when it has its card (the move step ended it). The step runs in the crawl after the move, makes at most 20 shelves a run, and honours the stop file. A shelf is never deleted. The numbers 3 and 30 and the two closeness keys are starting values (`population.md`); the group closeness 0.6 and the 20 a run are the builder's, and the owner has not acknowledged them. **Not built:** shelf states and approval of a shelf, visibility and counts per shelf, a tie margin, an undo of a shelf's making, retiring a shelf that stayed at one book, placement and `place-propose` reading the made shelves, and a guarantee of the 30 days when the file of shelves cannot be used.
- **[proposed]** Weeding every book on a shelf is a different action, not a form of emptying. It is the governed weeding action
  (`book-weed`), run on the whole shelf, and it is listed and approved as a list.
- **[proposed]** An emptied shelf is paused, because its scope would otherwise let the crawler refill it at the next steady-mode run.
  The owner resumes it, or changes its scope, when they want it to grow again.
- **[proposed]** A shelf that has no active books ("empty" means no active books) may be retired: it returns to dormant and stays in the
  schema. Weeded books keep their records with the shelf's id. The shelf's rules file, id and aliases are kept as a record, marked retired, so
  references to it still resolve to a clear "this shelf was retired" for a token that can see it, and not to nothing.
- **[proposed]** Emptying is a reshelving list (`reshelve-approve`) and retiring is its own action (`shelf-retire`). A book that is
  private stays private whichever way it leaves a shelf.

### Placement when more than one shelf fits

- **[agreed]** A candidate that fits two shelves about equally well goes on the shelf with the higher score. If the shelves differ
  in visibility, a tie goes to the private one, because hiding a book from a guest by mistake can be undone and exposing one cannot.
- **[proposed]** What counts as "about equally well" is a small margin between the scores, set as a rule. A book placed by a tie is
  marked so that reshelving proposals can show it first.
- **[proposed]** A paper that carries OpenAlex topics takes its home shelf from the topic OpenAlex names as its primary topic, and the other topics
  OpenAlex records for it (at most two more) are its secondary labels, in OpenAlex's order, so no tie has to be resolved. Any other book, a paper with no
  primary topic, or one whose primary topic is not in the pinned snapshot, is matched in two steps: the nearest shelf descriptions by embedding, then a
  model's choice among them with a one-line reason, with the model and the prompt version recorded and the choice sampled and audited. A book has one
  home shelf, which is what counts, and up to two secondary labels; counts roll up to the subfield, the field and the domain. The matcher is first
  measured on papers that carry an OpenAlex topic, with the label hidden.
- **[proposed]** Placement names a home shelf for counting and does not by itself file anything. Whether a candidate is filed is decided by the rules
  of the shelf whose crawl found it (its allowed sources and file types, size, license rule and relevance), or by the owner's direct say-so for a
  source the owner gives. A book whose home shelf has no rules file is filed under the finding shelf's rules, counts on its home shelf, and does not
  activate that shelf; a candidate the finding shelf's rules refuse is not filed, whatever its primary topic.
- **[proposed]** Built in the engine (the plan `2026-11-15-propose-a-shelf-for-each-book`; `engine/README.md`, "Placing a book on a shelf"): the matcher of the two steps above
  for a book that carries no OpenAlex topic. `python3 -m kb shelf-vectors` makes the vectors of the shelves of the schema; `python3 -m kb place-propose` writes, for each book that
  is still on `default`, one proposal into the book's own event log (the five nearest shelves, the chat model's choice or `none` with a one-line reason, and what made it); and
  `python3 -m kb place-review` shows the proposals to the owner one book at a time, in the owner's terminal, and records each answer as one more line of that log. **A proposal and an answer
  are records. They change no book's shelf and no file of the book but its event log, to which each adds one line.** The matcher is fixed to what was measured (the embedding model `qwen3-embedding:4b` with no prefix, the chat model `gemma4:12b`,
  the prompt `place-1`, five candidates), and another model is a new measurement.
- **[proposed]** Built in the engine (the plan `2026-11-16-move-confirmed-books-onto-their-shelves`; `engine/README.md`, "Moving the books"): the move. `python3 -m kb place-apply` prints, read only, the list of
  the books that the owner's answers would move (active, on `default`, with a current proposal and an answer that names a shelf the proposal offered; and, to finish a move whose line was not written, a book that is
  already on its answered shelf with no `reshelved` line, shown as `record only`), each with the shelf it leaves and the one it joins, and a digest
  of that exact text; `python3 -m kb place-apply --digest HEX` makes exactly those moves, only in the owner's terminal and only if the list, made again under the catalog lock, still has that digest, and appends one
  `reshelved` line to each moved book's event log (the event `docs/specs/book.md` already lists). A move changes the book's `shelf` field and no other field of the root file (the store writes the file again in its own form, which for the first 20 books moved, on 2026-11-16, differed from the old one in the shelf and nothing else, byte for byte; the later
  moves were not checked so), and changes no card, version or id.
  **It is the `block` level of the governed action `reshelve-approve` only** (the owner at a terminal, with a preview and a digest); the levels `ask`, `delegated` and `none` and the host's ceiling need the workbench to
  declare the action and are not built, so the statement above that every governed action offers all four levels is not yet met for this one. The first moves were the 20 books the owner had answered
  (the plan's Result). Read from the books' event logs on 2026-12-04, read only: 1,923 books have been moved, 20 on 2026-11-16 by the
  owner's answers one at a time, 419 on 2026-11-20 by the owner's taking of the model's picks (the plan
  `2026-11-20-accept-the-models-picks-for-all-proposed-books-in-one-step`) and 1,484 by the crawl on the model's pick, under the crawl
  plan's standing approval (`population.md`). Not built: moving books the owner has not answered (other than those the crawl fetched itself), an undo, placement at capture of a book the crawl did not fetch (a book the crawl fetched is proposed and moved by the crawl, `population.md`), placement by an OpenAlex primary topic, the sampling and audit of choices, counts per shelf, the privacy and visibility of the holding shelf
  and the tie margin.
- **[proposed]** What an owner's answer is, and what it is not: the confirmation command refuses unless its input is a terminal, which stops a pipe, a file and an argument, but it is an interlock of the
  command line and **not proof that a person typed** (a program that holds a pseudo-terminal passes it, and anything that can write the library as the owner can append the same line). **A
  recorded answer is therefore a record and not an approval.** The step that moves books onto shelves does not take such a line as the owner's approval: the owner's approval is their own run of
  `place-apply --digest`, in a terminal, with the digest of the list they read (a preview that shows what it will do, as the governed actions above require). How a later action that takes the levels
  `ask`, `delegated` or `none` shows and binds what it will do is for the plan that builds it. That a record is not an approval is implied by the permission levels above; it is recorded here so that the step is planned with it.
  The digest proves that the list is unchanged, not that the owner read it, and the terminal check is an interlock and not proof that a person typed.
- **[proposed]** Built in the engine (the plan `2026-11-20-accept-the-models-picks-for-all-proposed-books-in-one-step`; `engine/README.md`, "Confirming a proposal"): the owner may take the model's pick for every
  unanswered book at once. `python3 -m kb place-review --accept-picks` prints, read only (no lock, no write), the books it would answer (each unanswered, current, with a shelf or a `none` as the model's pick), with a count for
  each shelf, the counts of the books it would leave out by reason, and a digest of that text; `place-review --accept-picks --digest HEX` records, for exactly those books, the line that `ok` records
  (`equals_pick` true, the typed answer `accept-picks`), only if the input and the output are both a terminal, the store is open for writing and the list, made again under the catalog lock, still has that digest;
  it stops at the first error and names the books answered before it.
  **It is the owner's answer and not their approval:** a recorded answer is still a record (above), `place-apply` still prints its own list with its own digest, and no book moves until the owner runs that.
  It has no undo of its own: a book answered by it is asked again with `place-review --again --book ID`.

### Placement on a subfield shelf, for a work broader than any topic

This section is a design the owner asked for on 2026-12-29 and approved the same day, once a reviewer agent and Codex had reviewed it and converged;
the review of the plan that builds it then made two sentences stricter (the refusals of `place-propose --prompt place-2`, and where the trial's
report may be written and how it is cleaned).
The owner asked to skip the questions, so every statement in it is the assistant's call and keeps the mark **[proposed]**.

- **[proposed]** **Why.** The placement above offers only home shelves, which are topic and custom shelves (`shelfmatch`: `Schema.home`). A
  general work (a textbook, an encyclopedia overview, a course, a reference list) is wider than any one topic, so the model rightly answers `none`
  and the book stays on `default`, found by no shelf. A subfield shelf of the schema is the honest home for such a work: *Discrete Mathematics and
  Combinatorics* for a discrete-mathematics textbook, *Electrical and Electronic Engineering* for a guide to signal integrity on circuit boards.
- **[proposed]** **Goals.** A book that the matcher would leave with `none` because it is broad, not because it is off the schema, can be placed on
  a subfield shelf: the model proposes it with a reason, the owner answers, and `place-apply` moves it, as it moves a book to a topic. Once counts per
  shelf are built (they are not, above), such a book counts at its subfield and rolls up to the field and the domain.
- **[proposed]** **Non-goals.** A field or a domain as a home (in the evidence below only 4 of 186 books came nearer a field than their nearest
  topic, and a shelf as wide as a field says little); the books far from every shelf, which stay on `default`; the shelves the system made, which
  placement does not yet read (Built, above); topic slugs too long for the store; a change to how a paper with an OpenAlex primary topic is placed;
  any change to the crawl.
- **[proposed]** **Anti-goals.** It fails, even if it works, if it pulls books off topic shelves they fit (a subfield is the answer only when no
  offered topic fits); if it places by closeness alone (in the evidence below the nearest topic of *FlashAttention* was the one on mind wandering and
  attention, and the nearest subfield of a survey of machine learning for malware was *Numerical Analysis*); or if a subfield shelf becomes the
  place for whatever is hard to place.
- **[proposed]** **The home shelves stay what they are.** A subfield is a second kind of target, for placement and the owner's moves only. `Schema.home`,
  the home ranking, the crawl's judge and near-shelf check and the shelves the system made keep reading topic and custom shelves alone (Built, above:
  "never a subfield, field or domain shelf"). A book moves to a subfield only if the shelf's level is `subfield` and it is in the list of subfields
  that its own proposal recorded; a field or a domain is never a target, whatever an answer names.
- **[proposed]** **How the model is asked: the prompt `place-2`.** The prompt keeps the five nearest home shelves, numbered 1 to 5, and adds three
  subfields, lettered A to C. They are chosen so: the subfields that the five offered shelves belong to (a custom shelf has none), at most two, those
  shared by more of the five first and a tie to the one whose nearest offered shelf is nearer; then the nearest subfields of the matcher's own subfield
  ranking that are not yet listed, until there are three, so that at least one comes from the ranking. Both lists are shown in alphabetical order, as
  the topics are now, so the order tells the model nothing about nearness. The answer is a number, a letter or `none`, with a one-line reason; for a
  letter the reason says why the work is broader than the five shelves. The prompt says to choose a subfield only for a work that covers much of it,
  never in place of a shelf that fits. The numbers two and three are starting values.
- **[proposed]** **What is recorded.** A `place-2` proposal is a `placement_proposed` event as now, with `prompt` `place-2`, plus `subfields` (the
  three slugs with their closeness) and `subfield_order` (the order shown); its answer has the kind `shelf`, `subfield`, `none`, `malformed` or `error`,
  and for a subfield the chosen slug. The owner's answer in `place-review` is a number, a letter, `ok`, `none`, `skip` or `quit`, recorded in
  `placement_confirmed` with the result kind `subfield` for a letter. A `place-1` proposal has no letters and its answers are read as now.
- **[proposed]** **Both prompts are current, so nothing goes stale.** `place-propose`, `place-review`, `place-apply` and the crawl's move all take a proposal
  made with `place-1` or `place-2` as current. Each keeps the other checks it makes now (`placement.is_current` the card, text, schema, vectors and
  prompt; `placereview.state_of` the card, text and schema, so a rebuild of `shelf-vectors` still stales no owner's answer); only the prompt check
  changes, from one version to these two. So the change re-proposes no book by itself and leaves every answer, `none` and `skip` included, tied to its
  proposal. A book gets a `place-2` proposal only when the owner names it: `place-propose --prompt place-2 --again --book ID ...`, which refuses a run that
  names no book, and a book the crawl fetched unless the crawl has ended it for good (`crawl_unplaced` or `reshelved`; a held or rejected book can be
  released or judged again and come back to the crawl), so that the crawl never meets a subfield answer.
- **[proposed]** **The crawl does not change.** The crawl's move (`population.md`, "Filing and placement") keeps asking with `place-1` and keeps moving
  to home shelves only, so no crawl book gets a subfield pick and none is ended with "not a home shelf". A later change that lets the crawl follow
  subfield picks is a plan of its own.
- **[proposed]** **The owner's steps.** `place-review` shows the subfields under the five shelves, each with its path (domain > field > subfield, not
  "a custom shelf"), and `place-apply` lists and moves a book answered with a letter as it does one answered with a number, with the same digest and
  terminal. `place-review --accept-picks` leaves out a book whose pick is a subfield, counted under a reason of its own, so every subfield placement
  is the owner's own answer.
- **[proposed]** **Measured before it is used: `place-trial`.** A command asks the chat model with `place-2` for the books of a set, sending their card texts
  to the model server as `place-propose` does, and writes one new report file at a path the owner gives, outside the index root and the library's own
  folder, with every shown text cleaned as `place-review` cleans it; it writes nothing in the library, no event and no shelf, and with `--check` it only says what it would ask. The report holds, per book, the title, the five shelves and three
  subfields offered, the pick and the reason, and the book's current answer. Two sets: (a) every active book on `default` whose newest answer is `none`, the owner's typed ones and those
  taken by `--accept-picks` counted apart; and (b) 100 books drawn with a fixed seed from the active books on a topic or custom shelf whose `reshelved` move followed
  a `place-1` proposal and went to the shelf the model picked (by the owner's answer equal to the pick, by `--accept-picks` or by the crawl), the
  report saying for each which of these moved it.
  The owner reads the report, which is not blind (the reader sees the pick). In (a) each subfield pick is right, wrong, or should have stayed `none`;
  in (b) each pick that differs from the book's shelf is read. Starting bar, for the owner to keep or change: in (a) at least four in five subfield picks
  are right and at most one in five of the books under 0.45 to every shelf gets a subfield; in (b) at most 5 of 100 change from a topic to a subfield.
  The rule for choosing the subfields was drawn from the books of set (a), so (a) is not an independent test, and (b) is. Only when the owner accepts
  the result does the owner name books for `place-2`; until then nothing is proposed with it.
- **[proposed]** **Constraints.** Every subfield of the schema has a vector (`shelf-vectors`) and a slug the store accepts (252 subfields, none over
  64 characters, read on 2026-12-29). A change to the engine voids the crawl's approval; because `place-2` is chosen by the owner's flag and the crawl
  keeps `place-1`, the build is one plan and one new crawl approval, and accepting the measurement needs no further engine change.
- **[proposed]** **Left to the builder.** The prompt's wording within the rules above, the report's file format and the name of the reason
  `--accept-picks` gives.
- **[proposed]** **Open question for the owner.** Scouts are placed at the subfield level (above, and the decision
  `2026-11-14-the-shelf-schema-is-our-own-list-from-openalex-and-lcc`, point 5), and a scout holds its few anchor books, overviews and surveys. A broad
  work on a subfield shelf is close to such an anchor. Whether it becomes one, and whether that needs a decision record, is for when scouts are built.
- **[proposed]** **Evidence** (read only, at commit `0c467b6`, with `qwen3-embedding:4b` on the owner's model server for the card texts, the
  shelf vectors already built, and no chat model): 187 active books on `default` had a newest answer of `none`, skipped, or a shelf whose name the
  store refuses; 186 had a card text to measure, of which 168 `none`, 14 skipped and 4 refused names. For the 168 `none` books, the subfield most of
  the five offered shelves share was read against each title by the assistant, and not counted: where 4 or 5 of the shelves share it (32 books) it was
  nearly always right; at 3 of 5 (38) mostly; at 2 or fewer (98) often wrong, and there the nearest subfield by vector fixed some books and broke
  others; for instance the nearest subfield of a survey of machine learning for malware was *Numerical Analysis*, and the nearest topic of
  *FlashAttention* was the one on mind wandering and attention. 22 of the 168 were under 0.45 from every shelf. Of all 186, 4 came nearer
  their nearest field than their nearest topic, and 20 nearer their nearest subfield. Conclusion, a hypothesis that `place-trial` tests: a subfield is a good home for most of
  these books, and neither list alone picks it well, so the model is given both.
- **[builder]** **Built** (`placement`, `placereview`, `placeapply`, `placetrial`; the plan `2026-12-29-place-a-broad-work-on-a-subfield-shelf`):
  `place-propose --prompt place-2`, the letters in `place-review`, the move to an offered subfield in `place-apply` and `place-trial`, as this section
  says; `engine/README.md`, "A broad work on a subfield shelf", says how they are run. Choices the builder made: a book the crawl filed but has not yet
  recorded as found (`auto_filed`) is a crawl book for the refusal too; the trial's set `none` takes a book's newest answer to any of its proposals,
  current or not; the trial's report gives each offered shelf's and subfield's closeness and counts the books under 0.45 to every shelf, so that the
  starting bar can be read from it; and the trial stops after five failed calls in a row, as `place-propose` does. Nothing is proposed with `place-2`
  until the owner has read the trial's reports.
- **[agreed]** **The trial's result, and the owner's acceptance** (2026-12-29). The owner read both reports, whose runs and hashes the plan
  `2026-12-29-place-a-broad-work-on-a-subfield-shelf` records, and accepted `place-2` as it is, for the books the owner names. What the reading found:
  - Set (a): of the 22 books under 0.45 to every shelf, 19 got a subfield, against a bar of one in five; the owner called 17 of those 19 right.
    Of the other 99 subfield picks, 20 were read, drawn at random with the trial's seed 20261229 in two draws of 10 (the second leaving out the
    first); the owner called 14 right. In all, 31 of the 39 subfield picks read were right (79 percent), one short of four in five. The errors went
    one way: of the 8 wrong picks, 5 should have stayed `none`, 2 belonged on a shelf that was offered, and 1 on another place.
  - Set (b): 5 of 100 books changed from a topic to a subfield, at the bar's limit; the owner called 4 of them better than the book's shelf and 1
    either, none worse. Of the 7 that changed to another topic, 3 were better, 2 either and 2 worse.
  - The owner accepted the result with the bar of (a) not met, because every subfield pick is the owner's own answer in `place-review`
    (`--accept-picks` leaves it out), so a wrong pick costs one answer and moves nothing. If wrong subfield picks prove common in use, the change
    the reading points to is a prompt that answers `none` unless a subfield clearly fits, measured again with `place-trial`.

### Changing a shelf's scope

- **[agreed]** Widening a scope runs seeding again for the new part of the scope only, and never removes a book already held. It
  also offers a reshelving proposal for books on other shelves that now fit better.
- **[agreed]** Narrowing a scope removes nothing. It flags the books that no longer fit, so the owner can weed them if they choose.
- **[proposed]** Weeding is a supported, owner-governed action (it has its own permission level), and it is unlikely to be common for
  this owner. It stays supported because other owners of this tooling may use it often, and nothing in the design should assume
  that books are kept forever. The flag on a book that no longer fits is information and is not a removal.
- **[proposed]** A change of the fetch scope is a rules change, so it needs a new approval like any other. It changes what is fetched; the scope sentence
  of the shelf in the schema changes only by a revision of the schema.

### Licenses and permission

- **[agreed]** Licenses never restrict by default. The tooling does not know the law where the owner lives and does not want to
  restrict, so it always assumes permission to use content unless a source says something specific to the contrary. An unknown
  license is accepted. Any terms a source states are recorded in the manifest for the owner's information. A shelf has a license
  rule only if the owner writes one, and the tooling then applies the owner's wording without judging it.
- **[proposed]** What counts as "specific to the contrary" is limited to a technical refusal by the source: a login, a paywall, a
  CAPTCHA or an HTTP refusal. The tooling skips such a source and never bypasses an access control. It does not read a license and
  decide for itself that use is forbidden.

### Candidates and filing

- **[proposed]** Candidates are proposed with a reason and a proposed shelf, and a revision of the schema (a custom shelf) is proposed when none fits. Candidates
  are proposed in the same three tiers as the brainstorm report, so the library grows in breadth. Candidates that meet the shelf's approved
  rules are filed automatically; a source the owner gives directly is filed on the owner's say-so, and is still subject to the shelf's allowed sources and to the
  crawler's address rules below; and a candidate that fits no shelf's rules waits for the owner.
- **[agreed]** A slow crawler brings in books continuously, under each shelf's approved rules. The owner reviews samples and
  summaries, not individual books.

### States, seeding and steady growth

- **[agreed]** A shelf has a fast mode to seed it, followed by a slow mode that keeps looking for more books.
- **[proposed]** A shelf is dormant (in the schema, with no operational rules file and no state; the archived record of a retired shelf's rules is not operational and does not count), a scout (a shelf with a small seed limit), or active; an active shelf
  is new, seeding, steady or paused, and a retired shelf returns to dormant. Seeding runs a bounded burst: an AI turns the scope into
  queries across several sources, and the burst stops when its target is met,
  its candidates run out, or its time limit passes. It can be run again, for example after the scope is widened. Fast means
  breadth, with many sites fetched in parallel and one request at a time to any one site; the per-site speed is a setting, and
  raising it makes a block more likely. Steady mode uses a low daily budget and the human-like pace, and looks for work cited by
  books already held, newly published work in the shelf's areas, and new versions of held books. Seeding creates a large backlog
  of model work, which the priority queue absorbs.
- **[agreed]** The seed limit is set when a shelf is activated, with a default of about 250 books for an active shelf.
- **[proposed]** The seed limit of a scout is a few books (a guess: about 3), chosen as anchors that are rich in mechanisms, such as an overview or
  a survey, and not an arbitrary book of the field. Wikipedia's lists of vital articles and outlines serve as a map for choosing them.
- **[proposed]** When steady mode checks for new versions of held books, it also re-reads each source's retraction or withdrawal flag
  and its quality signals, and updates the caveat and the hints (`book.md`). A newly flagged book is listed in the library report.
- **[agreed]** A shelf is searchable as soon as it has anything in it, including while it is still being seeded. How the pipeline
  streams and how a result states its completeness is specified in `pipeline.md`.

### The crawler

- **[agreed]** The unattended intake of books is specified in `population.md`, which the owner approved on 2026-11-16 and which **changes five things here** for that intake: the owner's rules are approved, for now, as one crawl plan and not as a rules file for each shelf; the plan carries a standing approval for moves by the model's pick of books the crawl fetched itself; a candidate that fits no listed shelf is filed under the plan's global limits; **no site is whitelisted, so the statement below that untrusted text cannot add a new source domain no longer holds for that intake**; and topic weights are whole numbers and are not a shelf's priority. Shelf rules, scouts and seeding stay designed here and are built later.
- **[proposed]** The owner schedules the crawler with cron or launchd in small batches, and no daemon ships. It is a fixed fetcher
  with rules and not an agent, so untrusted text cannot add a new source domain, and what it can influence (work cited by held books, alternate copies) is
  bounded by the shelf's allowed sources and relevance rules. It needs a security review, rate limits and
  human-like pacing. Rights remain the owner's.
- **[agreed]** Good content matters more than being polite to sites. The crawler behaves like a human using a known browser: it
  sends a current, common browser's user-agent and ordinary request headers, and fetches slowly with irregular gaps and no parallel
  hammering of one site. Honouring `robots.txt` is a per-shelf setting, off by default at the owner's wish; the owner decides
  whether that is acceptable where they live.
- **[agreed]** The crawler errs toward getting information and does not assume restrictions on the owner's behalf. Being ethical and
  lawful in what is collected and how it is used is the owner's responsibility, and the crawler passes no judgment on copyright,
  license or terms (the owner's settings above decide those). This rule is only about access.
- **[agreed]** The crawler never defeats a site's access controls: it does not get past a login, a paywall or a CAPTCHA, and it
  does not rotate proxies or addresses to avoid a block or rate limit. On a refusal (a login wall, a CAPTCHA, an HTTP 403 or 429)
  it backs off, records the refusal, and looks for another openly available copy of the same work (a preprint, an institutional
  repository, an archive, or the author's own page). The work's identity (a DOI, an arXiv id, or title and authors) is what is
  matched, and the manifest records which source the copy came from. If no other copy is found, that is recorded in the seen list
  and the crawler moves on. (Built for the unattended crawl in part, `population.md`, "Another copy after a refusal": works of
  OpenAlex only, matched by their id, one copy, and no search by title.)
- **[proposed]** The crawler accepts only the schemes `http` and `https` and only public destinations: it resolves the host of every hop, including
  every redirect, and refuses any address that is private, loopback, link-local, unspecified, multicast or otherwise reserved, in any
  encoding of it, whatever text supplied the URL (a citation, a DOI, an alternate copy, a direct submission). It checks the resolved address
  again at the moment of connecting, so that a name that resolves differently a second time is refused.

### Reshelving

- **[agreed]** When the schema gains a shelf (a custom or a finer one), the tooling looks at the books of its parent and of the holding shelf to see
  whether any belong on the new one, and proposes those moves. Activating a shelf that is already in the schema moves no book.
- **[proposed]** This pass runs before the new shelf is seeded, using the same relevance scoring as filing, on each book's card
  and not on its text, so it is cheap. A book is proposed for the new shelf only when it fits clearly better than its current
  shelf, by more than the tie margin. A book that fits both about equally stays where it is. Seeding then skips anything already
  held, so nothing is fetched twice.
- **[proposed]** After a shelf is added or its scope changes, the tooling proposes moves with a reason for each. The owner approves
  the list and the books move. A move never changes a book's id. Because the shelf is metadata, a move changes no bytes.
- **[proposed]** A proposal shows any change of visibility (shared to private or the reverse) before approval.

### The seen list

- **[agreed]** The seen list lives in the index root, once per library, keyed by the work's identity. Each entry records the shelf
  it was considered for, its score and its reason. A retired shelf's entries stay, so the crawler does not fetch those works again.

### Safeguards

- **[proposed]** Safeguards for automatic filing: a log of what was
  filed or rejected and why, a circuit breaker that pauses a shelf when too many items fail conversion, trip scan findings, score
  low on relevance or hit a runaway bound in a stage (themes or threads), and the existing on/off switches.
- **[proposed]** One safety floor: filing pauses everywhere when free space on the library's drive falls below a threshold the owner
  sets, so that an unattended crawl cannot fill the disk. It is not a limit on shelf size.

### Shared and private

- **[agreed]** A shelf can be marked shared or private. There are no roles or fine-grained access control. The owner said "public
  or private" and left the word to the assistant; "shared" is used because on a home network it means readable with a guest token
  and does not suggest exposure to the internet. "Public" stays available for a wider audience later. Private does not mean
  sensitive: a private shelf may hold public sources that the owner simply does not want shared with others. So a guest sees
  nothing of a private shelf, including its name, its scope statement and its book counts.
- **[agreed]** A shelf is shared by default; the owner can make it private.
- **[proposed]** A change of visibility takes effect at once. Every query is evaluated against the visible subset as it is at that moment, and no
  card, theme, excerpt, result, count or notice is kept for a token beyond the request that made it, so a guest's next query after a shelf is made private
  returns nothing from it.
- **[proposed]** Three kinds of token: a machine token and a project token (owner scope) see everything unless a project is narrowed
  on the host, and a guest token sees only shared shelves. A guest gets cards, themes, short excerpts and citation lines; full text
  and originals need an owner-scope token, and a guest never gets them. Auto-filed books are marked as such.
- **[proposed]** The non-leak rules apply to every token through its visible subset alone, not only to guests, so a project narrowed
  on the host is held to the same rule. A query runs against the token's visible subset alone, so counts, hints, "where to
  continue" advice, threads, errors, the answered notice, the library report and aliases never reveal a shelf the token cannot see;
  a thread with an invisible theme at either end is invisible to that token.

## Acceptance criteria

All of these are provisional until the spec is approved.

- Activating a shelf of the schema with rules, then approving the rules, lets candidates that meet them be filed without
  per-book approval, and a changed rule is not applied until it is approved again.
- The schema file passes its checker (unique slugs, existing parents, levels in order, no cycle), holds every OpenAlex topic of the snapshot it names,
  keeps no state, priority or count, and is rebuilt byte for byte from its recorded inputs. A drill-down activates a shelf and changes the file in no way.
- With the approval action at `ask`, a shelf can be approved from a remote channel without a terminal, and the confirmation is
  refused if the rules file differs from the digest that was previewed.
- At `block`, approval is refused without a terminal; at `none`, it runs without one and is logged.
- An agent can propose activating a shelf or taking up a topic, and a proposal has no effect until approved. At `block` and `ask` an agent cannot apply a rule on
  its own; at `none` the owner has chosen to let an agent approve.
- Seeding stops at the seed limit, when candidates run out, or at its time limit, and the shelf's status shows sample accepts and
  rejects near the threshold.
- A shelf can be searched while it is being seeded, and the result says how far seeding has got.
- The circuit breaker pauses a shelf on repeated conversion failures, scan findings or low relevance, and the pause is logged.
- Filing pauses everywhere when free space falls below the owner's floor, and resumes when it recovers.
- A source behind a login, paywall or CAPTCHA is skipped and recorded, and another openly available copy of the same work is tried;
  no access control is bypassed.
- A guest's query returns nothing from a private shelf: its name, scope, counts, and threads touching it are absent.
- The same holds for every token through its visible subset: a project narrowed on the host sees no count, hint, thread, error,
  answered notice, library report line or alias that reveals a shelf it cannot see, and a guest never receives full text or originals.
- The crawler refuses a private, loopback, link-local, unspecified, multicast or reserved destination, in any encoding, including after a redirect and
  when a name resolves to a different address the second time, and it follows no scheme but `http` and `https`, whatever text supplied the URL.
- After a rules file is edited and before it is approved again, the shelf keeps running under the last approved rules and the crawler never reads
  the edited file; after a shelf is made private, a guest's next query returns nothing from it.
- A new schema version is taken into use only by `schema-adopt`, which is refused if the file differs from the previewed digest, and which shows the
  reshelving list it causes. A book whose home shelf has no rules is filed only under the finding shelf's rules and does not activate that shelf.
- Repeating one search from one project and token does not make a wanted topic, "not useful" feedback alone does not make a gap, and
  the answered check never reveals a hit on a shelf the reader cannot see.
- A name of a retired or renamed shelf, asked for by a token that cannot see it, gets the same answer as a name that never existed.
- Reshelving moves a book without changing its id or moving bytes, and the proposal shows any change of visibility.
- With one shelf at a high weight and another at the lowest, the high one receives the larger share of capacity and the low one
  still advances at no less than its minimum share. The oldest waiting item of the low shelf is eventually served, and a search
  ranks books from both on equal terms.
- A single gap search changes nothing in the crawler. The same gap repeated across separate searches and days becomes a wanted topic
  and adds a seed query, and the share of crawler capacity taken by demand never exceeds its cap.
- A wanted topic outside every shelf's scope produces a proposal and no fetch until the owner approves it. A query that contains a
  URL causes no fetch of that URL.
- A dismissed wanted topic is suppressed, a topic added by hand is acted on without repetition, and a topic whose stored queries now
  find results is marked answered.
- A shelf whose cards fall into two clearly separate groups is reported as a candidate for a finer shelf, with sample books from each group.
  Nothing moves until the owner approves a revision of the schema and a reshelving list.
- A paper with an OpenAlex primary topic that is in the snapshot is placed on that topic's shelf, with its other topics (at most two) as secondary
  labels; any other book is placed by the two-step matcher with a logged reason; the counts of home shelves roll up to the subfield, field and domain.
- A scout holds only its few anchor books, takes no share of the fetch budget beyond its fixed allotment whatever its weight, and becomes active only
  by an approved proposal.

## Open questions

These need a trial on a real shelf or real scale, so they are left open on purpose.

- The embedding model and the starting threshold for the first filter. The first batch's sample accepts and rejects tune the threshold.
- The size of the margin that counts as a tie. It is a setting, tuned on real shelves.
- The default fetch speed, daily budgets and the free-space floor. Start conservative, with the floor at 10 percent of the drive
  unless the owner sets another number.
- How accurate the matcher is, on papers with a hidden OpenAlex topic and on other books, and how the audit samples. Only a run can tell.
- How many anchor books a scout needs, how they are chosen, and whether a pilot of scouts at the topic level in a few subfields is worth its cost.
  The time per book on the model server is not measured.
- The share of the fetch budget that exploration takes (a guess of 20 percent), the bonuses for hits and for an agent's proposal, and their caps.
- The Library of Congress terms of use are unchecked, and which subclasses become custom shelves is for the owner to review.
- Whether the first slice of the fetch engine may fetch only what the engine can capture now (public pages and arXiv papers) and skip the
  references that sit behind a paywall.
- The thresholds for demand: the score floors that make a search a gap, how many separate searches and days make a wanted topic,
  and the default cap on the crawler's capacity that demand may take. These need real searches to tune.
- How a wanted topic is turned into queries for a shelf's sources, and how its representative description is chosen.

## Governing decisions and references

- Decisions: `docs/decisions/2026-11-14-the-shelf-schema-is-our-own-list-from-openalex-and-lcc.md` (accepted 2026-11-14): the shelf schema.
  The plan that builds it is `docs/plans/2026-11-14-build-the-shelf-schema.md`.
- References: none.
- The design this belongs to is `knowledge-base.md`. The related specs are `book.md`, `theme.md`, `card.md`, `library.md` and
  `testing.md`. The pipeline is in `pipeline.md`; the models are in `models.md`, the reading module in `reading.md` and the weave in `weave.md`.
