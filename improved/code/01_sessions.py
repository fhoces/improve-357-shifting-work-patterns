"""Step 1: Outlook sessions from read-action telemetry, then weekly session hours.

Rule (TEXT lines 321 to 325 and 1261 to 1265): a session begins with a reading
action outside a prior session, continues as long as the user records another
reading action at least every G minutes (G = 15; 10 and 20 as robustness, TEXT
footnote 10), and ends at the earlier of the user's exit from the reading pane or
G minutes after the last reading action. A session is counted in the week
(Saturday to Friday) in which it starts.

Input (events.csv): worker_id, timestamp (local time, ISO), action, where action is
  'open'  the user opens an email in the reading pane (a reading action),
  'read'  any other reading action the telemetry records (the paper does not list
          the signals, TEXT line 1261),
  'exit'  the user leaves the reading pane.
Other action values are ignored.

Output (weekly.csv): worker_id, week_end, session_hours, n_sessions. Only weeks with
at least one session appear; step 2 fills the zeros.

Usage:
  python3 01_sessions.py --events events.csv --out weekly.csv
         [--gap 15] [--exit-rule use|ignore] [--start-on any|open]
"""
import argparse

import numpy as np
import pandas as pd

from common import read_table, require_columns, week_end_of, write_table

READ_ACTIONS = ("open", "read")


def sessions_any(ev, gap_min, exit_rule):
    """Sessions when any reading action may start one (default). Vectorized.
    ev: worker_id, ts (datetime64), action. Returns worker_id, start, end."""
    gap = pd.Timedelta(minutes=gap_min)
    reads = ev[ev["action"].isin(READ_ACTIONS)].sort_values(["worker_id", "ts"], kind="mergesort")
    if reads.empty:
        return pd.DataFrame(columns=["worker_id", "start", "end"])
    w = reads["worker_id"].to_numpy()
    t = reads["ts"].to_numpy()
    new = np.ones(len(reads), dtype=bool)
    new[1:] = (w[1:] != w[:-1]) | ((t[1:] - t[:-1]) > gap.to_timedelta64())
    sid = np.cumsum(new)
    s = (pd.DataFrame({"sid": sid, "worker_id": w, "ts": t})
         .groupby("sid", sort=True)
         .agg(worker_id=("worker_id", "first"), start=("ts", "min"), last=("ts", "max"))
         .reset_index(drop=True))
    s["end"] = s["last"] + gap
    if exit_rule == "use":
        ex = ev[ev["action"] == "exit"][["worker_id", "ts"]].rename(columns={"ts": "exit_ts"})
        if not ex.empty:
            left = s.reset_index().sort_values("last", kind="mergesort")
            right = ex.sort_values("exit_ts", kind="mergesort")
            m = pd.merge_asof(left, right, left_on="last", right_on="exit_ts",
                              by="worker_id", direction="forward", allow_exact_matches=True)
            m = m.set_index("index").sort_index()
            hit = m["exit_ts"].notna() & (m["exit_ts"] < m["end"])
            s.loc[hit[hit].index, "end"] = m.loc[hit, "exit_ts"]
    return s[["worker_id", "start", "end"]]


def sessions_open(ev, gap_min, exit_rule):
    """Sessions when only an 'open' may start one: a reading action of another
    kind outside a session is ignored. Loop over the sorted events."""
    gap = pd.Timedelta(minutes=gap_min)
    ev = ev.sort_values(["worker_id", "ts"], kind="mergesort")
    rows = []
    for wid, g in ev.groupby("worker_id", sort=True):
        start = last = None
        exit_after = None
        for ts, act in zip(g["ts"], g["action"]):
            if start is not None and act in READ_ACTIONS and ts - last > gap:
                rows.append((wid, start, min(last + gap, exit_after) if exit_after is not None else last + gap))
                start = last = exit_after = None
            if act == "exit":
                if start is not None and exit_rule == "use" and exit_after is None and ts - last <= gap:
                    exit_after = ts
                continue
            if act not in READ_ACTIONS:
                continue
            if start is None:
                if act != "open":
                    continue
                start = last = ts
            else:
                last = ts
            exit_after = None
        if start is not None:
            rows.append((wid, start, min(last + gap, exit_after) if exit_after is not None else last + gap))
    return pd.DataFrame(rows, columns=["worker_id", "start", "end"])


def build_sessions(ev, gap_min=15, exit_rule="use", start_on="any"):
    if start_on == "any":
        return sessions_any(ev, gap_min, exit_rule)
    if start_on == "open":
        return sessions_open(ev, gap_min, exit_rule)
    raise SystemExit(f"unknown --start-on {start_on}")


def weekly_hours(sessions):
    s = sessions.copy()
    s["week_end"] = week_end_of(s["start"])
    s["hours"] = (s["end"] - s["start"]).dt.total_seconds() / 3600.0
    out = (s.groupby(["worker_id", "week_end"], sort=True)
           .agg(session_hours=("hours", "sum"), n_sessions=("hours", "size"))
           .reset_index())
    out["week_end"] = out["week_end"].dt.strftime("%Y-%m-%d")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--events", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--gap", type=float, default=15, help="minutes; TEXT footnote 10 uses 10, 15, 20")
    ap.add_argument("--exit-rule", choices=["use", "ignore"], default="use")
    ap.add_argument("--start-on", choices=["any", "open"], default="any")
    a = ap.parse_args()
    ev = read_table(a.events, dtype={"worker_id": str})
    require_columns(ev, ["worker_id", "timestamp", "action"], a.events)
    ev["ts"] = pd.to_datetime(ev["timestamp"])
    ev["action"] = ev["action"].astype(str).str.strip().str.lower()
    s = build_sessions(ev, a.gap, a.exit_rule, a.start_on)
    write_table(weekly_hours(s), a.out, made_up=ev.attrs["made_up"])
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
