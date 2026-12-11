# Code for Table 2 (Outlook total session time) of "Shifting Work Patterns with Generative AI"

Dillon, Jaffe, Immorlica and Stanton, "Shifting Work Patterns with Generative AI", NBER Working Paper 33795, May
2025, revised November 2025; forthcoming in the American Economic Review: Insights (DOI 10.1257/aeri.20250275).

The authors published no code and no data with the working paper. This folder holds Python code written from the
working paper that builds weekly Outlook session time from read-action telemetry and estimates the row "Outlook
total session time" of Table 2: the intent to treat by OLS (Equation 1, -1.37 hours a week in the paper) and the
local average treatment effect by two-stage least squares (Equation 2, -2.03 hours a week), with the pre-period
mean and SD and the worker and worker-week counts. It is ready to run on the experiment's telemetry if Microsoft
and the firms share it.

**The data are not public.** The telemetry of the 66 firms is collected by Microsoft; the authors used it with the
permission of Microsoft marketing and the firms and under data use agreements (TEXT lines 203, 484, 1170, 1395).
The paper gives no route for others to obtain it, and no public stand-in exists. Access would have to be granted by
Microsoft and the participating firms. The code has been run only on tiny made-up files, to show that it runs end
to end and returns effects planted in those files. No number from those files is reported anywhere.

**Version written from, and what was not seen.** The code follows the NBER revision of November 2025 (the version
the census scored). The accepted AER: Insights article and its data availability statement were not seen: the
article PDF sits behind the AEA's member sign-in. If the article's replication package (the AEA asks for one on
openICPSR, also for confidential data) is published with the authors' code, this code adds no level.

TEXT below is the working paper's text as saved in the census (database/text/357/1.txt, one line per printed line).

## What each script does

| script | input | output | what it does |
|---|---|---|---|
| `code/01_sessions.py` | events.csv | weekly.csv | Outlook sessions from reading actions with the 15 minute rule, the end at the earlier of the exit and 15 minutes after the last reading action (TEXT 321-325, 1261-1266); weekly total session hours per worker |
| `code/02_panel.py` | weekly.csv, workers.csv, activations.csv, use.csv, firms.csv, outage.csv | panel.csv, panel_firms.csv | firm start dates (25 percent rule), event weeks and 4-week event months, the use indicator D, the email sample, the dropped weeks (holidays, months 0 to 3, after week 24, outage), winsorizing at the 99th percentile |
| `code/03_table2.py` | panel.csv | table2.csv, table2.md | Equation (1) by OLS and Equation (2) by 2SLS with worker, calendar month and firm by event month fixed effects, SEs clustered by worker; Table 2's columns plus the first stage |
| `code/fe.py` | | | the fixed effects swept out by alternating projections, the one-regressor OLS and just-identified 2SLS, clustered variances, small-sample factors |
| `code/common.py` | | | week rule, holiday weeks, event month maps, CSV reading and writing with the MADE UP mark |
| `test/run_test.py` | | test/RESULT.txt | writes made-up files to a temporary folder, runs the three scripts, writes passed or failed per check |

The input columns, their types and the paper line each rests on are in `out/layout.md`.

## How to run

Python 3 with pandas, numpy, statsmodels and scipy (tested with pandas 2.2.3, numpy 1.26.4, statsmodels 0.14.6, scipy
1.13.1; statsmodels and scipy are used only by the test). From the `code/` folder:

```
python3 01_sessions.py --events events.csv --out weekly.csv
python3 02_panel.py --weekly weekly.csv --workers workers.csv --activations activations.csv \
    --use use.csv --firms firms.csv --outage outage.csv --out panel.csv
python3 03_table2.py --panel panel.csv --outdir results/
```

`--use`, `--firms` and `--outage` are optional (see `out/layout.md`). The session step on all of the telemetry
(hundreds of millions of signals, TEXT 1217) should be run per firm or per month of events and the weekly files
joined: the default session builder is vectorized, but it holds one file in memory.

Test on made-up files: `python3 test/run_test.py` (about 40 seconds). It prints and writes `test/RESULT.txt`.

## Switches

| switch | values | default | paper |
|---|---|---|---|
| `01 --gap` | minutes | 15 | TEXT 323-325; 10 and 20 are the paper's robustness cutoffs (TEXT 338) |
| `01 --exit-rule` | `use`: the end is the earlier of the exit and the last reading action plus the gap; `ignore`: the last reading action plus the gap | `use` | TEXT 1264-1266 |
| `01 --start-on` | `any`: any reading action outside a session starts one; `open`: only an email opened in the reading pane | `any` | TEXT 322, 1262-1263; the reading signals are not listed (TEXT 1261) |
| `02 --month-map` | `ceil`: week 0 is month 0, weeks 1-4 month 1, ..., weeks 21-24 month 6; `floor`: plain 4-week blocks from week 0 | `ceil` | TEXT 300 (months 0-3 are weeks 0-12), 309, 332, 1202 |
| `02 --drop-months` | a range, or `none` | `0-3` | TEXT 299-301 |
| `02 --drop-weeks` | a range of event weeks, or `none`; applied after `--drop-months` | `none` | TEXT 300 (weeks 0-12); with `--month-map floor --drop-months none --drop-weeks 0-12`, month 3 keeps weeks 13-15, as the event-study notes suggest (TEXT 2665) |
| `02 --use-months` | a range | `4-6` | TEXT 309 |
| `02 --max-post-week` | weeks | 24 | TEXT 1202 |
| `02 --start-share`, `--start-denominator` | share; `assigned` or `activated` | 0.25, `assigned` | TEXT 1199 |
| `02 --first-week-end` | a Friday | 2023-05-05 | TEXT 1191 |
| `02 --zero-weeks` | `keep` (zero hours) or `drop` | `keep` | not stated |
| `02 --winsor`, `--winsor-sides`, `--winsor-pctl` | `pooled`, `by_week`, `by_firm`, `none`; `upper` or `both`; percentile | `pooled`, `upper`, 99 | TEXT 1254 (only "to the 99th percentile") |
| `03 --dof` | `nested`, `cluster`, `none` | `nested` | not stated; see `out/choices.tsv` |
| `03 --quiet` | flag | off | do not print the table |

Every choice the paper does not settle is in `out/choices.tsv` (choice, options, chosen, why, paper line). The one
that matters most is the event month map: the paper's "months 0-3 (weeks 0-12)" and its 4-week blocks disagree
unless week 0 is a month of its own (the default); the other two readings are switches.

## Test result

`test/RESULT.txt`: 21 checks, all passed. On noise-free made-up files (weekly hours exactly worker plus calendar
month plus firm by event month effects plus a planted effect): the weekly session hours equal the planted hours in
every worker-week; start dates follow the 25 percent rule despite an early license; D equals the planted use in
months 4 to 6; workers without pre-period or experiment-period sessions are out; the panel holds exactly the
expected worker-weeks; the IV returns the planted effect and the intent to treat the planted effect times the first
stage, both to 1e-8; the pre-period mean, SD and counts are right. On noisy made-up files with the default
switches: both estimates lie within 5 standard errors of their planted values (chance of a miss under a correct
program below 1e-6); the hand-written fixed-effects estimates and clustered SEs equal regressions with all the
dummies (statsmodels for OLS, dense 2SLS algebra for the IV) to 1e-8; every output carries the MADE UP mark; the
small-sample factors change only the SEs. The session rule gives the hand-computed hours on five small examples
under both session builders, and every switch runs. Seeds are fixed (3571 noise-free, 3572 noisy), chosen before
the first run. A check by hand (not in RESULT.txt) confirmed that the exact check fails when the code uses the
other event month map, so it can catch a wrong map.

## What cannot be checked

No number of the paper can be reproduced: the telemetry is private. If it ever arrives, the match rule of the
census plan is -2.03 within 4 percent in levels (a level of 9.62 hours a week against 11.65) with the same sign,
and the counts 6,441 workers and 250,145 worker-weeks would test the sample and week rules.

Still unknown from the paper: the list of reading signals; how the winsorizing is grouped; the exact event month
map; the software and its small-sample factor. Each is a switch or a recorded choice.

## Where the authors' materials were looked for (2026-12-10)

By script: GitHub, Zenodo, OSF, Harvard Dataverse, DataCite (openICPSR prefix), Crossref, arXiv, the Microsoft
Research pages, Immorlica's research page, the AEA article page: no code or data. In the project lead's Chrome:
openICPSR's AEA collection by title, two author names and keywords: no study. Not seen: the accepted article PDF
(AEA member sign-in) and so its data availability statement; Stanton's HBS page (refused the script). The NBER
paper page answered with a redirect to its maintenance page on 2026-12-10 (one try by script, as planned).
