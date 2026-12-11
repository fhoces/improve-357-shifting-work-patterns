"""Step 3: Table 2, row "Outlook total session time" (TEXT lines 795 to 815).

Equation (1), intent to treat by OLS, and Equation (2), the local average treatment
effect by two-stage least squares with Z*post instrumenting D*post (TEXT lines 280
to 311), each with worker, calendar (year-by-month) and firm by event month fixed
effects, standard errors clustered by worker (TEXT line 296). Columns as in Table 2:
pre-period mean (SD across workers), OLS (SE), IV (SE), workers, worker-weeks; the
first stage is added for diagnosis.

Pre-period mean and SD: each worker's mean of weekly hours over the pre-period
weeks of the panel, then the mean and the standard deviation (n - 1) across workers
(TEXT Table 2 note: "pre-period mean and cross-worker standard deviations").

Usage:
  python3 03_table2.py --panel panel.csv --outdir results/ [--dof nested|cluster|none] [--quiet]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from common import read_table, require_columns, write_table
from fe import absorbed_k, codes, demean, dof_factor, iv_one, ols_one

ROW = "Outlook total session time"


def estimate(p, dof="nested"):
    cl = codes(p["worker_id"])
    groups = [cl, codes(p["cal_month"]),
              codes(p["firm_id"].astype(str) + "|" + p["event_month"].astype(str))]
    yt, zt, dt = demean([p["y"], p["zpost"], p["dpost"]], groups)
    n, g = len(p), int(cl.max()) + 1
    k = absorbed_k((int(groups[1].max()) + 1, int(groups[2].max()) + 1), p["firm_id"].nunique())
    f = dof_factor(dof, n, g, k)
    b_itt, v_itt = ols_one(yt, zt, cl)
    b_fs, v_fs = ols_one(dt, zt, cl)
    b_iv, v_iv = iv_one(yt, dt, zt, cl)
    pre = p[p["event_week"] < 0].groupby("worker_id")["y"].mean()
    return {
        "metric": ROW,
        "pre_mean": float(pre.mean()), "pre_sd": float(pre.std(ddof=1)),
        "ols": b_itt, "ols_se": float(np.sqrt(f * v_itt)),
        "iv": b_iv, "iv_se": float(np.sqrt(f * v_iv)),
        "workers": g, "worker_weeks": n,
        "first_stage": b_fs, "first_stage_se": float(np.sqrt(f * v_fs)),
        "dof": dof,
    }


def to_markdown(r, made_up):
    lines = []
    if made_up:
        lines.append("MADE UP, FOR EXECUTION ONLY. These numbers come from made-up files and mean nothing.\n")
    lines += [
        "| Metric | Pre-period mean (SD) | OLS (SE) | IV (SE) | Workers | n |",
        "|---|---|---|---|---|---|",
        f"| {r['metric']} | {r['pre_mean']:.2f} ({r['pre_sd']:.2f}) | {r['ols']:.2f} ({r['ols_se']:.2f}) "
        f"| {r['iv']:.2f} ({r['iv_se']:.2f}) | {r['workers']} | {r['worker_weeks']} |",
        "",
        f"First stage (D*post on Z*post): {r['first_stage']:.3f} ({r['first_stage_se']:.3f}). "
        f"Standard errors clustered by worker, small-sample factor '{r['dof']}'.",
    ]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--panel", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--dof", choices=["nested", "cluster", "none"], default="nested")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    p = read_table(a.panel, dtype={"worker_id": str, "firm_id": str})
    require_columns(p, ["worker_id", "firm_id", "cal_month", "event_week", "event_month",
                        "zpost", "dpost", "y"], a.panel)
    r = estimate(p, a.dof)
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    made_up = p.attrs["made_up"]
    write_table(pd.DataFrame([r]), out / "table2.csv", made_up=made_up)
    md = to_markdown(r, made_up)
    (out / "table2.md").write_text(md, encoding="utf-8")
    if not a.quiet:
        print(md)


if __name__ == "__main__":
    main()
