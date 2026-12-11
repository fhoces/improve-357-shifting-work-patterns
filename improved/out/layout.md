# Input layout for the Table 2 code (row 357)

The code expects CSV files with the columns below. The telemetry is Microsoft's and was shared with the authors
under data use agreements with the firms (TEXT lines 203, 484, 1170, 1395); its real layout is not described in
the paper, so each file here is the smallest layout the paper's steps need. TEXT is NBER Working Paper 33795,
revised November 2025, as saved in the census (database/text/357/1.txt).

A file whose first line starts with "MADE UP" is read as a made-up test file, and every output built from it
carries the same mark.

## events.csv (step 1)

| column | type | meaning | paper |
|---|---|---|---|
| worker_id | text | anonymized worker identifier | TEXT 1166-1168 (anonymized identifiers) |
| timestamp | ISO date-time, local | time of the action | TEXT 321-322 (timestamps of user actions) |
| action | text | `open` (an email opened in the reading pane), `read` (any other reading action), `exit` (the user leaves the reading pane); other values ignored | TEXT 321-325, 1261-1265; the list of reading signals is not given (TEXT 1261) |

## workers.csv (step 2)

| column | type | meaning | paper |
|---|---|---|---|
| worker_id | text | as above | |
| firm_id | text | one of the 66 firms | TEXT 189, 1188 |
| assigned | 0/1 | the random license assignment Z | TEXT 185, 285 |
| used_m4_6 | 0/1, optional | Copilot use in event months 4 to 6 (D), only when use.csv is not given | TEXT 309, footnote 5 (242-245) |

## activations.csv (step 2)

| column | type | meaning | paper |
|---|---|---|---|
| worker_id | text | a participating worker whose Copilot license was activated (any group) | TEXT 1192-1193 |
| activation_date | date | date of activation | TEXT 1192-1199 (start date at 25 percent of the experiment's licenses) |

## use.csv (step 2, optional)

| column | type | meaning | paper |
|---|---|---|---|
| worker_id | text | | |
| week_end | date (a Friday) | week | |
| used | 0/1 | an active Copilot action in any Copilot-enabled application that week | footnote 5, TEXT 242-245 |

## firms.csv (step 2, optional)

| column | type | meaning | paper |
|---|---|---|---|
| firm_id | text | | |
| start_date | date, optional | a start date that replaces the 25 percent rule (for example a firm's own date) | TEXT 1194-1196 |
| last_week_end | date, optional | last week of data for a firm that left before 24 post weeks | TEXT 1202-1204 (five firms withdrew) |

## outage.csv (step 2, optional)

| column | type | meaning | paper |
|---|---|---|---|
| worker_id | text | | |
| week_end | date (a Friday) | a worker-week with no read-action data because of the 2024 telemetry outage | TEXT 1271-1274 |

## Weeks

Weeks run Saturday to Friday and are labelled by their Friday: the two holiday weeks the paper drops end on
Fridays, December 29, 2023 and January 5, 2024 (TEXT 1204-1207). Data begin May 1, 2023 (TEXT 1191), in the week
ending May 5, 2023.

## Checks of the layout against Table 2

Table 2's row "Outlook total session time" (TEXT 807-815) reports a pre-period mean with a cross-worker SD, the
OLS (intent to treat) and IV (LATE) coefficients with SEs, the number of workers (6,441) and of worker-weeks
(250,145). Step 3 writes the same columns, plus the first stage for diagnosis. The 6,441 is the email sample of
TEXT 1227-1229 (workers with sessions in the experiment period and any pre-period Outlook use), which step 2
builds. Average weeks per worker in the paper: 250,145 / 6,441 = 38.8 (arithmetic on the paper's numbers).
