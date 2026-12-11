"""Execution test of the Table 2 code on made-up files.

Every file written here is MADE UP, FOR EXECUTION ONLY. The files are not a stand-in
for the experiment's telemetry, which Microsoft holds under data use agreements with
the firms. No number computed from them is written anywhere: inputs and outputs go
to a temporary folder deleted at the end, the scripts' printed output is discarded,
and RESULT.txt holds only "passed" or "failed" per check.

No check can fail by chance on a correct program:
- the made-up files come from fixed seeds, so every run sees the same files;
- the main recovery check uses noise-free files in which weekly hours are exactly
  worker + calendar month + firm by event month effects plus the planted effect, so
  a correct program returns the planted effect to rounding error (1e-8);
- the check on noisy files asks for the estimate within 5 standard errors of the
  planted effect: under a correct program the chance of a miss is below 1e-6
  (two-sided normal tail beyond 5), and the seed was fixed before the first run.

Usage: python3 run_test.py   (from any folder; about one minute)
"""
import datetime as dt
import importlib.util
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CODE = HERE.parent / "code"
MARK = "MADE UP, FOR EXECUTION ONLY"
SEED_CLEAN, SEED_NOISY = 3571, 3572   # fixed before the first run

# Design of the made-up files (inputs, not results).
N_FIRMS, N_PER_FIRM = 6, 50
STARTS = ["2023-09-20", "2023-10-11", "2023-11-08", "2023-12-06", "2024-01-17", "2024-02-14"]
EARLY_EXIT_WEEKS = {5: 20}            # firm index 5 leaves after 20 post weeks
DELTA_MIN = -60                       # planted effect on users: -60 minutes a week
FIRST_WEEK = dt.date(2023, 5, 5)
HOLIDAYS = {dt.date(2023, 12, 29), dt.date(2024, 1, 5)}
GAP = 15


def friday_of(d):
    return d + dt.timedelta(days=(4 - d.weekday()) % 7)


def month_of_event_week(w):
    # Independent of common.event_month: week 0 -> 0, 1..4 -> 1, ..., 21..24 -> 6;
    # -1..-4 -> -1.
    if w >= 0:
        return (w + 3) // 4
    return -((-w + 3) // 4)


def session_events(wid, day, minutes, style):
    """Events of one session of exactly `minutes` minutes starting 09:00 on `day`."""
    t0 = dt.datetime.combine(day, dt.time(9, 0))
    ev = [(wid, t0, "open")]
    if style == "exit":
        k = 10
        while k < minutes:
            ev.append((wid, t0 + dt.timedelta(minutes=k), "read"))
            k += 10
        ev.append((wid, t0 + dt.timedelta(minutes=minutes), "exit"))
    elif style == "reopen":          # exit at minute 5, back in the pane at 10
        ev.append((wid, t0 + dt.timedelta(minutes=5), "exit"))
        k = 10
        while k < minutes:
            ev.append((wid, t0 + dt.timedelta(minutes=k), "read" if k > 10 else "open"))
            k += 10
        ev.append((wid, t0 + dt.timedelta(minutes=minutes), "exit"))
    else:                            # no exit: last read at minutes - GAP
        last = minutes - GAP
        k = 10
        while k < last:
            ev.append((wid, t0 + dt.timedelta(minutes=k), "read"))
            k += 10
        if last > 0:
            ev.append((wid, t0 + dt.timedelta(minutes=last), "read"))
    return ev


def make_data(seed, noisy, folder):
    rng = np.random.default_rng(seed)
    workers, acts, uses, outage, firms = [], [], [], [], []
    truth = []           # worker, week_end, y (hours), kept flag, pre flag
    events = []
    cal_months = pd.period_range("2023-05", "2024-09", freq="M")
    c_m = {str(m): int(rng.integers(-30, 31)) for m in cal_months}
    for f in range(N_FIRMS):
        fid = f"F{f + 1}"
        start = dt.date.fromisoformat(STARTS[f])
        sw = friday_of(start)
        n_post = EARLY_EXIT_WEEKS.get(f, 24)
        end_week = sw + dt.timedelta(weeks=n_post)
        if f in EARLY_EXIT_WEEKS:
            firms.append({"firm_id": fid, "last_week_end": end_week.isoformat()})
        g_ft = {tau: int(rng.integers(-20, 21)) for tau in range(-30, 8)}
        ids = [f"{fid}W{j:03d}" for j in range(N_PER_FIRM)]
        z = np.zeros(N_PER_FIRM, dtype=int)
        z[rng.permutation(N_PER_FIRM)[: N_PER_FIRM // 2]] = 1
        # Activations: one early leak 30 days before, five the day before, the
        # seventh (25 percent of 25 licenses, rounded up) on the start date.
        treated = [ids[j] for j in range(N_PER_FIRM) if z[j] == 1]
        order = rng.permutation(len(treated))
        for r, j in enumerate(order):
            if r == 0:
                d = start - dt.timedelta(days=30)
            elif r <= 5:
                d = start - dt.timedelta(days=1)
            elif r == 6:
                d = start
            else:
                d = start + dt.timedelta(days=int(rng.integers(0, 11)))
            acts.append({"worker_id": treated[j], "activation_date": d.isoformat()})
        controls = [ids[j] for j in range(N_PER_FIRM) if z[j] == 0]
        for c in controls[:2]:   # two controls get a license anyway
            acts.append({"worker_id": c, "activation_date": (start + dt.timedelta(days=3)).isoformat()})
        weeks = []
        w = FIRST_WEEK
        while w <= end_week:
            weeks.append(w)
            w += dt.timedelta(weeks=1)
        for j, wid in enumerate(ids):
            d_i = int(rng.random() < (0.8 if z[j] == 1 else 0.06))
            workers.append({"worker_id": wid, "firm_id": fid, "assigned": int(z[j]), "planted_D": d_i})
            a_i = int(rng.integers(200, 361))
            # Weekly Copilot use: users use in at least one week of months 4-6.
            use_weeks = [k for k in range(13, n_post + 1)]
            pick = int(rng.choice(use_weeks))
            for k in range(0, n_post + 1):
                if 13 <= k:
                    used = int(d_i == 1 and (k == pick or rng.random() < 0.3))
                else:
                    used = int(rng.random() < (0.5 if z[j] == 1 else 0.05))
                uses.append({"worker_id": wid, "week_end": (sw + dt.timedelta(weeks=k)).isoformat(),
                             "used": used})
            for w in weeks:
                ew = (w - sw).days // 7
                tau = month_of_event_week(ew)
                mins = a_i + c_m[f"{w.year}-{w.month:02d}"] + g_ft[tau] + DELTA_MIN * d_i * int(ew >= 0)
                if noisy:
                    mins = max(0, mins + int(round(rng.normal(0, 25))))
                    if rng.random() < 0.02:
                        mins = 0          # a week away
                lost = dt.date(2024, 1, 8) <= w <= dt.date(2024, 6, 28) and rng.random() < 0.01
                if lost:
                    outage.append({"worker_id": wid, "week_end": w.isoformat()})
                kept = (w not in HOLIDAYS) and not (0 <= tau <= 3) and not lost
                truth.append({"worker_id": wid, "week_end": w, "y": mins / 60.0, "kept": kept,
                              "pre": ew < 0, "ew": ew, "lost": lost})
                if lost or mins == 0:
                    continue
                base, rem = divmod(mins, 5)
                for dd in range(5):
                    day = w - dt.timedelta(days=4 - dd)
                    style = ["exit", "noexit", "reopen", "noexit", "exit"][dd]
                    events.extend(session_events(wid, day, base + (1 if dd < rem else 0), style))
    # Two workers the email sample must leave out (TEXT 1227-1229).
    sw0 = friday_of(dt.date.fromisoformat(STARTS[0]))
    for wid, when in [("XNOPRE", sw0 + dt.timedelta(weeks=15)), ("XNOPOST", sw0 - dt.timedelta(weeks=5))]:
        workers.append({"worker_id": wid, "firm_id": "F1", "assigned": 0, "planted_D": 0})
        events.extend(session_events(wid, when - dt.timedelta(days=2), 30, "exit"))

    ev = pd.DataFrame(events, columns=["worker_id", "timestamp", "action"])
    ev["timestamp"] = ev["timestamp"].map(lambda t: t.strftime("%Y-%m-%dT%H:%M:%S"))
    wk = pd.DataFrame(workers)
    files = {
        "events.csv": ev,
        "workers.csv": wk[["worker_id", "firm_id", "assigned"]],
        "activations.csv": pd.DataFrame(acts),
        "use.csv": pd.DataFrame(uses),
        "firms.csv": pd.DataFrame(firms),
        "outage.csv": pd.DataFrame(outage),
    }
    for name, df in files.items():
        with open(folder / name, "w", encoding="utf-8", newline="") as fh:
            fh.write(MARK + "\n")
            df.to_csv(fh, index=False)
    return wk, pd.DataFrame(truth)


def run(args):
    r = subprocess.run([sys.executable] + args, cwd=CODE, capture_output=True, text=True)
    return r.returncode == 0


def load(name):
    spec = importlib.util.spec_from_file_location(name, CODE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(CODE))
    spec.loader.exec_module(mod)
    return mod


def read(path):
    return pd.read_csv(path, skiprows=1, dtype={"worker_id": str, "firm_id": str})


def pipeline(d, tag, s1=(), s2=(), s3=()):
    """Run the three scripts; return True if all finish."""
    ok = run([str(CODE / "01_sessions.py"), "--events", str(d / "events.csv"),
              "--out", str(d / f"weekly_{tag}.csv"), *s1])
    ok = ok and run([str(CODE / "02_panel.py"), "--weekly", str(d / f"weekly_{tag}.csv"),
                     "--workers", str(d / "workers.csv"), "--activations", str(d / "activations.csv"),
                     "--use", str(d / "use.csv"), "--firms", str(d / "firms.csv"),
                     "--outage", str(d / "outage.csv"), "--out", str(d / f"panel_{tag}.csv"), *s2])
    ok = ok and run([str(CODE / "03_table2.py"), "--panel", str(d / f"panel_{tag}.csv"),
                     "--outdir", str(d / f"res_{tag}"), "--quiet", *s3])
    return ok


def hand_examples(s1):
    """Session rule on hand-computed examples, both session builders."""
    T = pd.Timestamp

    def ev(rows):
        return pd.DataFrame([("h", T(t), a) for t, a in rows], columns=["worker_id", "ts", "action"])

    def hours(rows, **kw):
        return float(s1.weekly_hours(s1.build_sessions(ev(rows), **kw))["session_hours"].sum())

    A = [("2024-03-04 09:00", "open"), ("2024-03-04 09:10", "read"), ("2024-03-04 09:12", "exit"),
         ("2024-03-04 09:40", "open"), ("2024-03-04 09:50", "exit")]
    B = [("2024-03-05 10:00", "open"), ("2024-03-05 10:05", "exit"), ("2024-03-05 10:12", "open"),
         ("2024-03-05 10:20", "read"), ("2024-03-05 10:22", "exit")]
    C = [("2024-03-06 11:00", "open"), ("2024-03-06 11:12", "read"), ("2024-03-06 11:20", "exit")]
    D = [("2024-03-07 13:00", "open")]
    E = [("2024-03-01 23:55", "open"), ("2024-03-02 00:05", "read")]
    # (events, options, minutes with --start-on any, minutes with --start-on open).
    # C at a 10-minute gap: the 11:12 'read' starts a second session only when any
    # reading action may start one.
    want = [(A, {}, 22, 22), (A, {"exit_rule": "ignore"}, 40, 40), (B, {}, 22, 22), (C, {}, 20, 20),
            (C, {"gap_min": 10}, 18, 10), (D, {}, 15, 15)]
    ok = True
    for rows, kw, m_any, m_open in want:
        for start_on, minutes in (("any", m_any), ("open", m_open)):
            got = hours(rows, start_on=start_on, **kw)
            ok = ok and abs(got - minutes / 60) < 1e-12
    for start_on in ("any", "open"):
        w = s1.weekly_hours(s1.build_sessions(ev(E), start_on=start_on))
        ok = ok and len(w) == 1 and w["week_end"].iloc[0] == "2024-03-01" \
            and abs(w["session_hours"].iloc[0] - 25 / 60) < 1e-12
    return ok


def dummies_check(panel_path, fe):
    """Hand-written FE estimates against regressions with all the dummies."""
    import statsmodels.api as sm
    p = read(panel_path)
    cl = fe.codes(p["worker_id"])
    cell = p["firm_id"] + "|" + p["event_month"].astype(str)
    W = pd.get_dummies(p["worker_id"], dtype=float)
    M = pd.get_dummies(p["cal_month"], dtype=float).iloc[:, 1:]
    C = pd.get_dummies(cell, dtype=float)
    first_cells = cell.groupby(p["firm_id"]).min().tolist()   # one cell per firm out
    C = C.drop(columns=first_cells)
    Dm = pd.concat([W, M, C], axis=1).to_numpy()
    # Keep a set of dummies of full rank (calendar months and firm by event month
    # cells can still be collinear), found by QR with column pivoting.
    from scipy.linalg import qr
    _, R, piv = qr(Dm, mode="economic", pivoting=True)
    diag = np.abs(np.diag(R))
    Dm = Dm[:, np.sort(piv[: int((diag > 1e-10 * diag[0]).sum())])]
    y = p["y"].to_numpy(float)
    z = p["zpost"].to_numpy(float)
    d = p["dpost"].to_numpy(float)
    groups = [cl, fe.codes(p["cal_month"]), fe.codes(cell)]
    yt, zt, dt_ = fe.demean([y, z, d], groups)
    b_itt, v_itt = fe.ols_one(yt, zt, cl)
    b_iv, v_iv = fe.iv_one(yt, dt_, zt, cl)
    # OLS with dummies, statsmodels, clustered by worker, no small-sample factor.
    X = np.column_stack([z, Dm])
    res = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": cl, "use_correction": False})
    ok_coef = abs(res.params[0] - b_itt) < 1e-8
    ok_se = abs(res.bse[0] - math.sqrt(v_itt)) < 1e-8
    # 2SLS with dummies, dense algebra.
    Xf = np.column_stack([d, Dm])
    Wf = np.column_stack([z, Dm])
    Xhat = Wf @ np.linalg.lstsq(Wf, Xf, rcond=None)[0]
    beta = np.linalg.lstsq(Xhat, y, rcond=None)[0]
    u = y - Xf @ beta
    bread = np.linalg.pinv(Xhat.T @ Xhat)
    S = np.zeros((Xhat.shape[1],) * 2)
    for g in np.unique(cl):
        s = Xhat[cl == g].T @ u[cl == g]
        S += np.outer(s, s)
    V = bread @ S @ bread
    ok_iv = abs(beta[0] - b_iv) < 1e-8 and abs(math.sqrt(V[0, 0]) - math.sqrt(v_iv)) < 1e-8
    return ok_coef, ok_se, ok_iv


def main():
    s1 = load("01_sessions")
    fe = load("fe")
    checks = []

    def add(label, ok):
        checks.append(f"{label}: {'passed' if ok else 'failed'}")

    add("1. session rule gives the hand-computed hours (five-event example, exit then reopen inside the gap, "
        "the 10-minute switch, a session with no exit, a session across midnight Friday), both session builders",
        hand_examples(s1))

    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        # Noise-free files.
        wk, truth = make_data(SEED_CLEAN, noisy=False, folder=d)
        ok = pipeline(d, "clean", s2=["--winsor", "none"])
        add("2. the three scripts finish on noise-free made-up files (--winsor none)", ok)
        ok2 = run([str(CODE / "01_sessions.py"), "--events", str(d / "events.csv"),
                   "--out", str(d / "weekly_open.csv"), "--start-on", "open"])
        same = ok2 and read(d / "weekly_open.csv").equals(read(d / "weekly_clean.csv"))
        add("2b. the two session builders (--start-on any, open) give the same weekly file", same)
        if ok:
            wkly = read(d / "weekly_clean.csv")
            t = truth.copy()
            t["week_end"] = t["week_end"].map(lambda x: x.isoformat())
            wkly = wkly[~wkly["worker_id"].isin(["XNOPRE", "XNOPOST"])]
            m = t[(t["y"] > 0) & ~t["lost"]].merge(wkly, on=["worker_id", "week_end"], how="outer", indicator=True)
            add("3. weekly session hours equal the planted hours in every worker-week",
                (m["_merge"] == "both").all() and np.allclose(m["session_hours"], m["y"], rtol=0, atol=1e-9))
            pf = read(d / "panel_clean_firms.csv").set_index("firm_id")
            add("4. firm start dates follow the 25 percent rule (an early license 30 days before does not move them)",
                all(pf.at[f"F{f + 1}", "start_date"] == STARTS[f] for f in range(N_FIRMS)))
            pan = read(d / "panel_clean.csv")
            dd = pan.groupby("worker_id")["D"].first()
            pw = wk.set_index("worker_id")["planted_D"]
            add("5. the use indicator D equals the planted use in months 4 to 6 (use in months 1 to 3 alone does not count)",
                bool((dd == pw.reindex(dd.index)).all()) and len(dd) == N_FIRMS * N_PER_FIRM)
            add("6. the two workers without pre-period or experiment-period sessions are left out of the sample",
                not pan["worker_id"].isin(["XNOPRE", "XNOPOST"]).any())
            exp = truth[truth["kept"] & ~truth["worker_id"].isin(["XNOPRE", "XNOPOST"])]
            same_rows = (len(exp) == len(pan) and
                         set(zip(exp["worker_id"], exp["week_end"].map(lambda x: x.isoformat())))
                         == set(zip(pan["worker_id"], pan["week_end"])))
            add("7. the panel holds exactly the expected worker-weeks (holiday weeks, months 0 to 3, weeks after the "
                "firm's last week and outage weeks out)", same_rows)
            res = read(d / "res_clean" / "table2.csv").iloc[0]
            delta_h = DELTA_MIN / 60
            add("8. noise-free files: the IV returns the planted effect (to 1e-8)", abs(res["iv"] - delta_h) < 1e-8)
            add("8b. noise-free files: the intent to treat equals the planted effect times the first stage (to 1e-8)",
                abs(res["ols"] - delta_h * res["first_stage"]) < 1e-8)
            pre = exp[exp["pre"]].groupby("worker_id")["y"].mean()
            add("8c. pre-period mean and SD across workers equal those of the planted hours (to 1e-9)",
                abs(res["pre_mean"] - pre.mean()) < 1e-9 and abs(res["pre_sd"] - pre.std(ddof=1)) < 1e-9)
            add("8d. workers and worker-weeks columns equal the panel's counts",
                int(res["workers"]) == pan["worker_id"].nunique() and int(res["worker_weeks"]) == len(pan))

        # Noisy files, default switches.
        d2 = d / "noisy"
        d2.mkdir()
        make_data(SEED_NOISY, noisy=True, folder=d2)
        ok = pipeline(d2, "def")
        add("9. the three scripts finish on noisy made-up files with the default switches", ok)
        if ok:
            res = read(d2 / "res_def" / "table2.csv").iloc[0]
            delta_h = DELTA_MIN / 60
            add("10. noisy files: the IV lies within 5 standard errors of the planted effect "
                "(chance of a miss under a correct program below 1e-6)", abs(res["iv"] - delta_h) <= 5 * res["iv_se"])
            add("10b. noisy files: the intent to treat lies within 5 standard errors of the planted effect times the "
                "first stage (same bound)", abs(res["ols"] - delta_h * res["first_stage"]) <= 5 * res["ols_se"])
            c, s, iv = dummies_check(d2 / "panel_def.csv", fe)
            add("11. dummies check: intent to treat equals OLS with all the dummies (statsmodels, to 1e-8)", c)
            add("11b. dummies check: clustered SE of the intent to treat equals statsmodels' (no small-sample "
                "factor, to 1e-8)", s)
            add("11c. dummies check: IV coefficient and clustered SE equal 2SLS with all the dummies (dense "
                "algebra, to 1e-8)", iv)
            md = (d2 / "res_def" / "table2.md").read_text().splitlines()[0]
            marks = all(open(d2 / f, encoding="utf-8").readline().startswith("MADE UP")
                        for f in ["weekly_def.csv", "panel_def.csv", "panel_def_firms.csv", "res_def/table2.csv"])
            add("12. every output built from made-up files carries the MADE UP mark", marks and md.startswith("MADE UP"))
            # Small-sample factors relate as stated.
            okd = pipeline(d2, "none", s3=["--dof", "none"]) and pipeline(d2, "cl", s3=["--dof", "cluster"])
            if okd:
                r0 = read(d2 / "res_none" / "table2.csv").iloc[0]
                r1 = read(d2 / "res_cl" / "table2.csv").iloc[0]
                g = r0["workers"]
                okd = abs(r1["ols_se"] / r0["ols_se"] - math.sqrt(g / (g - 1))) < 1e-12 and \
                    res["ols_se"] > r1["ols_se"] and r0["ols"] == r1["ols"] == res["ols"]
            add("13. --dof none, cluster and nested change only the standard errors, in the stated order", okd)

        # Every switch runs.
        sw = [
            ("gap10", ["--gap", "10"], [], []), ("gap20", ["--gap", "20"], [], []),
            ("noexit", ["--exit-rule", "ignore"], [], []),
            ("floor", [], ["--month-map", "floor"], []),
            ("byweek", [], ["--winsor", "by_week"], []), ("byfirm", [], ["--winsor", "by_firm", "--winsor-sides", "both"], []),
            ("zero", [], ["--zero-weeks", "drop"], []), ("act", [], ["--start-denominator", "activated"], []),
            ("all", [], ["--drop-months", "none"], []),
            ("weeks", [], ["--month-map", "floor", "--drop-months", "none", "--drop-weeks", "0-12"], []),
        ]
        add("14. the scripts finish under every other switch (gap 10 and 20, exit ignored, floor month map, "
            "winsorizing by week and by firm two-sided, zero weeks dropped, activated denominator, no months dropped, floor month map with weeks 0 to 12 dropped by number)",
            all(pipeline(d2, tag, a1, a2, a3) for tag, a1, a2, a3 in sw))

    head = ["Execution test on MADE UP files (FOR EXECUTION ONLY). No number from them is recorded.",
            "Fixed seeds; exact checks on noise-free files; 5-SE bounds on noisy files (false-failure chance below 1e-6).",
            ""]
    (HERE / "RESULT.txt").write_text("\n".join(head + checks) + "\n", encoding="utf-8")
    print("\n".join(checks))


if __name__ == "__main__":
    main()
