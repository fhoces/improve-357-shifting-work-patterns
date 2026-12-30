# Improvement report: Shifting Work Patterns with Generative AI

| | |
|---|---|
| Study | Shifting Work Patterns with Generative AI |
| Authors | Eleanor W. Dillon, Sonia Jaffe, Nicole Immorlica and Christopher T. Stanton, 2025 |
| Version used | NBER Working Paper 33795, revision of November 2025 (the accepted AER: Insights article was not seen) |
| Census score before | 2 of 6: method described in detail, no code or data published |
| Census score after | 3 of 6: code written by the census project, not run on the authors' data; mark "our code" |
| Date | 10 December 2026 |
| Done by | Claude Opus 5.5 (search, plan, code and checks), under the census project's improvement protocol |
| Cost | 6.83 dollars at list prices: 2.06 for the search and plan, 4.77 for the code and checks |

## 1. Summary
The paper is a field experiment that gave Microsoft 365 Copilot to workers at several firms. Its main output (Table 2)
is that Copilot cut time spent in Outlook by 2.03 hours a week among users (the intent to treat is 1.37 hours). The
authors published no code and the data are private. This repository adds Python code for the chain from the raw reading
events to that row of Table 2. The study moves from 2 to 3 of 6: code now exists, though it cannot be run without the
data.

## 2. What the authors published
The paper only. The accepted article in AER: Insights and its data availability statement could not be read (the PDF
needs AEA membership); the AEA collection of openICPSR has no study for it. See `original/README.md`.

## 3. What was improved
Three scripts: reading events into weekly Outlook session hours, the worker-week panel with the sample and week rules,
and the Table 2 row: the intent to treat and the instrumented effect of use, with worker, calendar-month and
firm-by-event-month fixed effects and errors clustered by worker.

## 4. How it was checked
Nothing can be compared with the paper: the data are private. A test on made-up files passed all 21 checks: on files
with no noise the estimates return the planted effects exactly; on noisy files each estimate falls within five
standard errors of its planted value (a false failure has a chance below one in a million); the hand-written fixed
effects give the same estimates and clustered errors as regressions with all the dummies; the session rule matches
hand-computed hours on five examples. The census project ran the test again from this repository's copy, with the same
result. No number from the made-up files is kept.

## 5. What it does not do
It does not reproduce Table 2. It covers the Outlook time row only. If the authors' data were shared, the match rule
would be -2.03 within 4 percent, and the counts 6,441 workers and 250,145 worker-weeks would test the sample rules.

## 6. Choices the paper does not state
All 22 in `improved/out/choices.tsv`, each with a switch. The main ones: how weeks map to event months; which reading
actions may start a session; winsorizing at the 99th percentile, pooled, upper tail; weeks with no session counted as
zero hours; the start date as the day a quarter of the assigned licences were active.

## 7. How to get the data
The telemetry is private. The repository holds no data.

## 8. How to run it
Python 3; the commands are in `improved/README.md`.

## 9. Files
`original/README.md`: what the authors published. `improved/code/`: the scripts. `improved/out/`: the input layout and
the choices. `improved/test/`: the test on made-up files.

## Note of 29 December 2026: the 10 percent match rule

On 29 December 2026 the project lead changed the census project's match rule: a re-run number matches when it is within 10 percent of the printed number and in the same direction. The condition that it also round to the printed digits was dropped, and a printed bound is compared as the printed number. The rules for a match stated in this file are those in force when it was written (within 4 percent, and in some cases rounding to the printed digits). Under the new rule the level of this study, 3 of 6, does not change.
