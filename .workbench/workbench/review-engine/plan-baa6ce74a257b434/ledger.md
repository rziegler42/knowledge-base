# Review of docs/plans/2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 6
- Closed: no

## Rounds

- Round 1, 2026-12-30T22:08:12Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.1-terra
- Round 2, 2026-12-30T22:22:58Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6.1-terra
- Round 3, 2026-12-30T22:27:17Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2026-12-30T22:09:05Z: crawljudge charges a bot check to the site of the final address; Increment E now charges it only when that is the row own site, with a test
- R1-F2: applied on 2026-12-30T22:09:05Z: the constraints now say each increment is reviewed by the reviewer agent before its worktree commit, with the record kept in the plan
- R1-F3: applied on 2026-12-30T22:09:06Z: before each copy main HEAD must be the expected commit and the paths clean, or nothing is copied
- R3-F1: applied on 2026-12-30T22:28:03Z: the attempt record is now kept by list name across an address change, only the count in a row restarts, with a test of a failure at the old address then a refresh at the new one
- R3-F2: applied on 2026-12-30T22:28:04Z: discovery policies now give the three arXiv hosts with their own gap of 0 under the one key, with a test of the shared turn under a splitting suffix list
- R3-F3: applied on 2026-12-30T22:28:04Z: goal 2 now says a failure is asked again after one hour whatever refresh hours is, and a success after refresh hours, with a test
