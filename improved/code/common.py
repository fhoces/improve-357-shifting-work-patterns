"""Shared helpers for the Table 2 code of "Shifting Work Patterns with Generative AI".

Written from NBER Working Paper 33795 (revised November 2025) by Dillon, Jaffe,
Immorlica and Stanton. The experiment's telemetry is held by Microsoft and used by
the authors under data use agreements with the firms; it is not public.

TEXT below means the paper's text as saved in the census (one line per printed line).
"""
import datetime as dt

import numpy as np
import pandas as pd

MADE_UP_MARK = "MADE UP"
MADE_UP_LINE = "MADE UP, FOR EXECUTION ONLY"

# Weeks run Saturday to Friday and are labelled by their Friday: the two holiday
# weeks the paper drops end on Fridays (TEXT lines 1204 to 1207).
WEEK_END_WEEKDAY = 4  # Friday
HOLIDAY_WEEK_ENDS = (dt.date(2023, 12, 29), dt.date(2024, 1, 5))  # TEXT 1204-1207
# The data sample begins on May 1, 2023 (TEXT line 1191); that Monday falls in the
# week ending Friday May 5, 2023.
FIRST_WEEK_END = dt.date(2023, 5, 5)


def read_table(path, **kw):
    """Read a CSV. A first line that starts with 'MADE UP' is skipped and reported,
    so made-up test files can never be mistaken for real data."""
    with open(path, encoding="utf-8") as fh:
        first = fh.readline()
    skip = 1 if first.startswith(MADE_UP_MARK) else 0
    if skip:
        print(f"note: {path} is a made-up file, for execution only")
    df = pd.read_csv(path, skiprows=skip, **kw)
    df.attrs["made_up"] = bool(skip)
    return df


def write_table(df, path, made_up=False):
    """Write a CSV; output built from a made-up input keeps the 'MADE UP' first line."""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        if made_up:
            fh.write(MADE_UP_LINE + "\n")
        df.to_csv(fh, index=False)


def require_columns(df, cols, name):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise SystemExit(f"{name}: missing columns {missing}")


def week_end_of(ts):
    """Friday that ends the Saturday-to-Friday week holding each timestamp or date.
    Accepts a Series of datetimes; returns a Series of datetime64 (midnight)."""
    d = pd.to_datetime(ts).dt.normalize()
    shift = (WEEK_END_WEEKDAY - d.dt.weekday) % 7
    return d + pd.to_timedelta(shift, unit="D")


def event_month(event_week, month_map):
    """Event month of an event week (week 0 holds the firm's start date).

    month_map 'ceil' (default): week 0 is month 0, weeks 1-4 month 1, ..., weeks
      9-12 month 3, weeks 13-16 month 4, ..., weeks 21-24 month 6; weeks -1 to -4
      month -1. This reading makes "months 0-3 (weeks 0-12)" (TEXT line 300),
      "months 4 through 6" (TEXT line 309) and "a maximum of 24 weeks" (TEXT line
      1202) agree.
    month_map 'floor': plain 4-week blocks from week 0 (weeks 0-3 month 0, ...),
      the literal reading of footnote 8 (TEXT line 332); months 0-3 are then weeks
      0-15 and month 6 starts at week 24.
    """
    w = np.asarray(event_week, dtype=np.int64)
    if month_map == "floor":
        return np.floor_divide(w, 4)
    if month_map == "ceil":
        return np.where(w >= 0, -np.floor_divide(-w, 4), np.floor_divide(w, 4))
    raise SystemExit(f"unknown --month-map {month_map}")
