"""Step 2: the worker-week panel for Table 2's row "Outlook total session time".

Builds each firm's start date (the day 25 percent of the experiment's licenses were
activated, TEXT line 1199), event weeks and 4-week event months (TEXT line 332),
the post indicator, the use indicator D (used Copilot in event months 4 to 6, TEXT
line 309 and footnote 5), the email sample (workers with any pre-period Outlook use
and sessions in the experiment period, TEXT lines 1227 to 1229), drops the holiday
weeks (TEXT lines 1204 to 1207), event months 0 to 3 (TEXT line 300), weeks after
the 24th post week (TEXT line 1202) and worker-weeks lost to the telemetry outage
(TEXT lines 1271 to 1274), and winsorizes at the 99th percentile (TEXT line 1254).

Inputs (CSV, first line may be the MADE UP mark):
  weekly.csv       output of step 1: worker_id, week_end, session_hours, n_sessions
  workers.csv      worker_id, firm_id, assigned (0/1, the random assignment Z);
                   optional used_m4_6 (0/1) when no use table is given
  activations.csv  worker_id, activation_date: Copilot license activations of
                   participating workers (any group)
  use.csv          optional: worker_id, week_end, used (0/1), weekly Copilot use
  firms.csv        optional: firm_id, and start_date (overrides the 25 percent rule)
                   and/or last_week_end (a firm that left the study early)
  outage.csv       optional: worker_id, week_end, worker-weeks with no read-action
                   data because of the 2024 telemetry outage

Output (panel.csv): worker_id, firm_id, week_end, event_week, event_month,
  cal_month, Z, D, post, zpost, dpost, y (weekly session hours, winsorized).

Usage:
  python3 02_panel.py --weekly weekly.csv --workers workers.csv
         --activations activations.csv [--use use.csv] [--firms firms.csv]
         [--outage outage.csv] --out panel.csv [switches, see --help]
"""
import argparse
import math

import numpy as np
import pandas as pd

from common import (FIRST_WEEK_END, HOLIDAY_WEEK_ENDS, event_month, read_table,
                    require_columns, week_end_of, write_table)


def start_dates(workers, act, share, denominator):
    """Start date per firm: the day on which `share` of the experiment's licenses
    were activated. Licenses of the experiment = those of assigned workers; the
    denominator is the number of assigned workers ('assigned') or of assigned
    workers with an observed activation ('activated')."""
    a = act.merge(workers[["worker_id", "firm_id", "assigned"]], on="worker_id", how="inner")
    a = a[a["assigned"] == 1]
    a = a.sort_values(["firm_id", "activation_date"], kind="mergesort")
    a = a.drop_duplicates("worker_id", keep="first")
    out = {}
    for firm, g in workers.groupby("firm_id"):
        n = int((g["assigned"] == 1).sum()) if denominator == "assigned" else \
            int(a.loc[a["firm_id"] == firm, "worker_id"].nunique())
        k = max(1, math.ceil(share * n - 1e-12))
        dates = a.loc[a["firm_id"] == firm, "activation_date"].to_numpy()
        if len(dates) < k:
            raise SystemExit(f"firm {firm}: {len(dates)} activations, fewer than the {k} needed")
        out[firm] = pd.Timestamp(dates[k - 1]).normalize()
    return pd.Series(out, name="start_date")


def winsorize(y, groups, pctl, sides):
    """Cap y at the pctl-th percentile within each group (one group = pooled)."""
    y = y.astype(float).copy()
    hi_q, lo_q = pctl / 100.0, 1 - pctl / 100.0
    for _, idx in y.groupby(groups).groups.items():
        v = y.loc[idx]
        hi = v.quantile(hi_q)
        if sides == "both":
            lo = v.quantile(lo_q)
            y.loc[idx] = v.clip(lower=lo, upper=hi)
        else:
            y.loc[idx] = v.clip(upper=hi)
    return y


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--weekly", required=True)
    ap.add_argument("--workers", required=True)
    ap.add_argument("--activations", required=True)
    ap.add_argument("--use")
    ap.add_argument("--firms")
    ap.add_argument("--outage")
    ap.add_argument("--out", required=True)
    ap.add_argument("--first-week-end", default=FIRST_WEEK_END.isoformat(),
                    help="Friday ending the first week of data (data begin May 1, 2023, TEXT 1191)")
    ap.add_argument("--start-share", type=float, default=0.25, help="TEXT line 1199")
    ap.add_argument("--start-denominator", choices=["assigned", "activated"], default="assigned")
    ap.add_argument("--month-map", choices=["ceil", "floor"], default="ceil",
                    help="event weeks to event months, see common.event_month")
    ap.add_argument("--drop-months", default="0-3", help="event months left out (TEXT line 300); 'none' keeps all")
    ap.add_argument("--drop-weeks", default="none",
                    help="event weeks left out, applied after --drop-months (e.g. 0-12 with --month-map floor "
                         "--drop-months none: weeks 0-12 out by number, TEXT line 300)")
    ap.add_argument("--use-months", default="4-6", help="event months that define D (TEXT line 309)")
    ap.add_argument("--max-post-week", type=int, default=24, help="TEXT line 1202")
    ap.add_argument("--zero-weeks", choices=["keep", "drop"], default="keep",
                    help="worker-weeks with no session: zero hours, or left out")
    ap.add_argument("--winsor", choices=["pooled", "by_week", "by_firm", "none"], default="pooled")
    ap.add_argument("--winsor-sides", choices=["upper", "both"], default="upper")
    ap.add_argument("--winsor-pctl", type=float, default=99.0)
    a = ap.parse_args()

    weekly = read_table(a.weekly, dtype={"worker_id": str})
    workers = read_table(a.workers, dtype={"worker_id": str, "firm_id": str})
    act = read_table(a.activations, dtype={"worker_id": str})
    made_up = weekly.attrs["made_up"] or workers.attrs["made_up"] or act.attrs["made_up"]
    require_columns(weekly, ["worker_id", "week_end", "session_hours"], a.weekly)
    require_columns(workers, ["worker_id", "firm_id", "assigned"], a.workers)
    require_columns(act, ["worker_id", "activation_date"], a.activations)
    weekly["week_end"] = pd.to_datetime(weekly["week_end"])
    act["activation_date"] = pd.to_datetime(act["activation_date"])
    workers["assigned"] = workers["assigned"].astype(int)
    if workers["worker_id"].duplicated().any():
        raise SystemExit("workers.csv: a worker appears twice")

    # Firm start dates and last weeks.
    firms = pd.DataFrame({"firm_id": sorted(workers["firm_id"].unique())}).set_index("firm_id")
    firms["start_date"] = start_dates(workers, act, a.start_share, a.start_denominator)
    firms["last_week_end"] = pd.NaT
    if a.firms:
        f = read_table(a.firms, dtype={"firm_id": str})
        made_up = made_up or f.attrs["made_up"]
        f = f.set_index("firm_id")
        if "start_date" in f:
            given = pd.to_datetime(f["start_date"]).dropna()
            firms.loc[given.index, "start_date"] = given
        if "last_week_end" in f:
            firms.loc[f.index, "last_week_end"] = pd.to_datetime(f["last_week_end"])
    firms["start_week_end"] = week_end_of(firms["start_date"])
    cap = firms["start_week_end"] + pd.to_timedelta(7 * a.max_post_week, unit="D")
    firms["end_week_end"] = cap.where(firms["last_week_end"].isna(),
                                      np.minimum(cap, firms["last_week_end"]))

    # Spine: every week from the first week of data to the firm's last week.
    first = pd.Timestamp(a.first_week_end)
    rows = []
    for wid, fid in zip(workers["worker_id"], workers["firm_id"]):
        weeks = pd.date_range(first, firms.at[fid, "end_week_end"], freq="7D")
        rows.append(pd.DataFrame({"worker_id": wid, "firm_id": fid, "week_end": weeks}))
    p = pd.concat(rows, ignore_index=True)
    p = p.merge(weekly[["worker_id", "week_end", "session_hours"]], on=["worker_id", "week_end"], how="left")
    p["has_session"] = p["session_hours"].notna() & (p["session_hours"] > 0)
    p["y"] = p["session_hours"].fillna(0.0)
    sw = p["firm_id"].map(firms["start_week_end"])
    p["event_week"] = ((p["week_end"] - sw).dt.days // 7).astype(int)
    p["event_month"] = event_month(p["event_week"], a.month_map)
    p["cal_month"] = p["week_end"].dt.strftime("%Y-%m")

    # Use indicator D: Copilot use in the use months (any week counts).
    lo_u, hi_u = (int(x) for x in a.use_months.split("-"))
    if a.use:
        use = read_table(a.use, dtype={"worker_id": str})
        made_up = made_up or use.attrs["made_up"]
        require_columns(use, ["worker_id", "week_end", "used"], a.use)
        use["week_end"] = pd.to_datetime(use["week_end"])
        use = use.merge(workers[["worker_id", "firm_id"]], on="worker_id", how="inner")
        ew = ((use["week_end"] - use["firm_id"].map(firms["start_week_end"])).dt.days // 7).astype(int)
        use = use[(ew <= a.max_post_week)]
        em = event_month(ew[use.index], a.month_map)
        win = (em >= lo_u) & (em <= hi_u)
        users = set(use.loc[win & (use["used"].astype(int) == 1), "worker_id"])
        workers["D"] = workers["worker_id"].isin(users).astype(int)
    else:
        require_columns(workers, ["used_m4_6"], a.workers + " (no --use table)")
        workers["D"] = workers["used_m4_6"].astype(int)
    p = p.merge(workers[["worker_id", "assigned", "D"]].rename(columns={"assigned": "Z"}), on="worker_id")

    # Email sample (TEXT 1227-1229): any pre-period Outlook use and sessions in the
    # experiment period (event weeks 0 to the cap), before any week is dropped.
    pre_use = p[(p["event_week"] < 0) & p["has_session"]].groupby("worker_id").size()
    exp_use = p[(p["event_week"] >= 0) & p["has_session"]].groupby("worker_id").size()
    keep = set(pre_use.index) & set(exp_use.index)
    p = p[p["worker_id"].isin(keep)]

    # Weeks left out.
    hol = pd.to_datetime(list(HOLIDAY_WEEK_ENDS))
    p = p[~p["week_end"].isin(hol)]
    if a.drop_months != "none":
        lo_d, hi_d = (int(x) for x in a.drop_months.split("-"))
        p = p[~((p["event_month"] >= lo_d) & (p["event_month"] <= hi_d))]
    if a.drop_weeks != "none":
        lo_w, hi_w = (int(x) for x in a.drop_weeks.split("-"))
        p = p[~((p["event_week"] >= lo_w) & (p["event_week"] <= hi_w))]
    p = p[p["event_week"] <= a.max_post_week]
    if a.outage:
        o = read_table(a.outage, dtype={"worker_id": str})
        made_up = made_up or o.attrs["made_up"]
        o["week_end"] = pd.to_datetime(o["week_end"])
        o["_out"] = 1
        p = p.merge(o[["worker_id", "week_end", "_out"]].drop_duplicates(), on=["worker_id", "week_end"], how="left")
        p = p[p["_out"].isna()].drop(columns="_out")
    if a.zero_weeks == "drop":
        p = p[p["has_session"]]

    # Winsorizing at the 99th percentile on the estimation sample (TEXT 1254).
    if a.winsor != "none":
        groups = {"pooled": pd.Series(0, index=p.index), "by_week": p["week_end"],
                  "by_firm": p["firm_id"]}[a.winsor]
        p["y"] = winsorize(p["y"], groups, a.winsor_pctl, a.winsor_sides)

    p["post"] = (p["event_week"] >= 0).astype(int)
    p["zpost"] = p["Z"] * p["post"]
    p["dpost"] = p["D"] * p["post"]
    p["week_end"] = p["week_end"].dt.strftime("%Y-%m-%d")
    cols = ["worker_id", "firm_id", "week_end", "event_week", "event_month", "cal_month",
            "Z", "D", "post", "zpost", "dpost", "y"]
    p = p.sort_values(["worker_id", "week_end"], kind="mergesort")[cols]
    write_table(p, a.out, made_up=made_up)
    st = firms[["start_date", "end_week_end"]].copy()
    st["start_date"] = st["start_date"].dt.strftime("%Y-%m-%d")
    st["end_week_end"] = st["end_week_end"].dt.strftime("%Y-%m-%d")
    write_table(st.reset_index(), a.out.replace(".csv", "") + "_firms.csv", made_up=made_up)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
