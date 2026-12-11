"""Least squares and two-stage least squares with several sets of fixed effects,
written by hand (no fixed-effects package is installed).

Fixed effects are swept out by alternating projections (the method of alternating
projections; the Frisch-Waugh-Lovell theorem makes the coefficient on the remaining
regressor equal to the one from a regression with all the dummies). Standard errors
are clustered (TEXT line 296: by individual).
"""
import numpy as np


def codes(values):
    """Integer codes 0..L-1 for any array of labels."""
    _, inv = np.unique(np.asarray(values).astype(str), return_inverse=True)
    return inv


def demean(cols, groups, tol=1e-12, maxit=100_000):
    """Sweep the fixed effects in `groups` (list of code arrays) out of each column.
    Stops when one full pass changes no value by more than tol times the column's
    scale. Raises if it does not converge."""
    counts = [np.bincount(g).astype(float) for g in groups]
    out = []
    for c in cols:
        x = np.asarray(c, dtype=float).copy()
        scale = max(1.0, float(np.max(np.abs(x))) if x.size else 1.0)
        for it in range(maxit):
            change = 0.0
            for g, n in zip(groups, counts):
                m = np.bincount(g, weights=x, minlength=len(n)) / n
                x -= m[g]
                change = max(change, float(np.max(np.abs(m))))
            if change <= tol * scale:
                break
        else:
            raise RuntimeError("fixed effects did not converge")
        out.append(x)
    return out


def dof_factor(kind, n_obs, n_clusters, k):
    if kind == "none":
        return 1.0
    g = n_clusters / (n_clusters - 1.0)
    if kind == "cluster":
        return g
    if kind == "nested":
        return g * (n_obs - 1.0) / (n_obs - k)
    raise ValueError(kind)


def _cluster_meat(score, cl):
    s = np.bincount(cl, weights=score)
    return float(np.sum(s * s))


def ols_one(yt, xt, cl):
    """Coefficient and raw clustered variance (no small-sample factor) of the
    regression of demeaned y on one demeaned regressor."""
    sxx = float(xt @ xt)
    b = float(xt @ yt) / sxx
    u = yt - b * xt
    return b, _cluster_meat(xt * u, cl) / sxx ** 2


def iv_one(yt, dt, zt, cl):
    """Just-identified 2SLS of demeaned y on demeaned d, instrument demeaned z:
    coefficient and raw clustered variance."""
    szd = float(zt @ dt)
    b = float(zt @ yt) / szd
    u = yt - b * dt
    return b, _cluster_meat(zt * u, cl) / szd ** 2


def absorbed_k(fe_nonnested, n_firms):
    """Approximate count of the regressors absorbed by fixed effects that are not
    nested in the worker clusters, for the 'nested' small-sample factor (the way
    Stata's reghdfe counts, without its exact redundancy search): one regressor,
    calendar months minus one (their sum equals the worker dummies' sum), firm by
    event month cells minus one per firm (their sum within a firm equals that
    firm's worker dummies)."""
    n_cal, n_cells = fe_nonnested
    return 1 + (n_cal - 1) + (n_cells - n_firms)
