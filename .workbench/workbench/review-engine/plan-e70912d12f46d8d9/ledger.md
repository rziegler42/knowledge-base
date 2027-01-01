# Review of docs/plans/2027-01-01-try-books-whose-themes-failed-before-after-the-others-in-the-idle-window.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 5
- Closed: no

## Rounds

- Round 1, 2027-01-01T16:17:35Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 2, 2027-01-01T16:26:18Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.1-terra
- Round 3, 2027-01-01T16:27:11Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2027-01-01T16:17:45Z: Criterion 4, the scope and the test now bound the assessment by the batch being full in the new order, and accept one more call for a book put earlier that fails
- R2-F1: applied on 2027-01-01T16:26:34Z: The scope, step 3 and a test now count an item left waiting with an attempt charged, as the window already logs it as failed
- R2-F2: applied on 2027-01-01T16:26:34Z: The scope now says the walk reads at most one more book for each noted book it passes, and its note
- R3-F1: applied on 2027-01-01T16:27:35Z: A failed call now counts once the existing probe says the model entries answer, which catches a refusal whose retry failed as a call, with a test
- R3-F2: applied on 2027-01-01T16:27:36Z: The note read itself turns an error into no note before the eligibility handler, with a test that such a book is planned by age
