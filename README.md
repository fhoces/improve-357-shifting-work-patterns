# Improvement of "Shifting Work Patterns with Generative AI" (Dillon, Jaffe, Immorlica and Stanton)

NBER Working Paper 33795, revision of November 2025; forthcoming in AER: Insights.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds the code of one improvement made by the census of quantitative analyses of AI and the US economy.
It was carried out on 10 December 2026. It holds code and no data.

## What is original and what is improved

| Folder | What it holds | Who wrote it |
|---|---|---|
| `original/` | A README: the authors published no code; the data are private | (nothing of the authors' to copy) |
| `improved/` | Python code for the chain from Outlook reading events to the "Outlook total session time" row of Table 2 (sessions, the worker-week panel, the intent to treat and the instrumented effect with fixed effects and clustered errors); the input layout; a test on made-up files; the list of choices | the census project |

## How to get the data

The telemetry is held by Microsoft and the participating firms under data use agreements with the authors. Nothing was
obtained in this improvement. The input layout the code expects is in `improved/out/layout.md`.

## Running

Python 3 with numpy, pandas and statsmodels. The commands are in `improved/README.md`; `python3 test/run_test.py` runs
the test on made-up files. The census project ran the test again from this repository's copy: all 21 checks passed.
