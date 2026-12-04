"""M1 Bayesian team scoring model (offense only, independent teams, exact PMF).

Each team's Q1 touchdowns and field goals are Poisson with rate = venue league rate x the team's
gamma-Poisson posterior offensive strength (features.pregame). Each TD is worth 6/7/8 with the
league try distribution; safeties and defensive conversion returns are a league 2-point rate.
Home and away scores are independent given the rates (M1 does not model clock competition).
"""
from __future__ import annotations

from math import exp, factorial

import numpy as np

from .distributions import MAX_POINTS, normalize


def poisson_pmf(lam: float, kmax: int) -> np.ndarray:
    p = np.array([exp(-lam) * lam ** k / factorial(k) for k in range(kmax + 1)])
    return p / p.sum()


def team_points_pmf(lam_td: float, lam_fg: float, lam_misc: float, td_values: dict) -> np.ndarray:
    size = MAX_POINTS + 1
    one_td = np.zeros(size)
    for v, p in td_values.items():
        one_td[v] += p
    td_pts = np.zeros(size)
    conv = np.zeros(size); conv[0] = 1.0
    for n, pn in enumerate(poisson_pmf(lam_td, 7)):
        td_pts += pn * conv
        conv = np.convolve(conv, one_td)[:size]
    fg_pts = np.zeros(size)
    for n, pn in enumerate(poisson_pmf(lam_fg, 6)):
        fg_pts[3 * n] += pn
    misc = np.zeros(size)
    for n, pn in enumerate(poisson_pmf(lam_misc, 3)):
        misc[2 * n] += pn
    out = np.convolve(np.convolve(td_pts, fg_pts)[:size], misc)[:size]
    return out / out.sum()


def rates(feat) -> dict:
    return {"home_td": feat["league_td_home"] * feat["home_off_td_strength"],
            "home_fg": feat["league_fg_home"] * feat["home_off_fg_strength"],
            "away_td": feat["league_td_away"] * feat["away_off_td_strength"],
            "away_fg": feat["league_fg_away"] * feat["away_off_fg_strength"],
            "misc": feat["league_misc2"]}


def joint(feat, td_values: dict) -> np.ndarray:
    r = rates(feat)
    ph = team_points_pmf(r["home_td"], r["home_fg"], r["misc"], td_values)
    pa = team_points_pmf(r["away_td"], r["away_fg"], r["misc"], td_values)
    return normalize(np.outer(ph, pa))


def sample(feat, td_values: dict, n: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Monte Carlo draw from the same generative process (used to verify convergence vs exact PMF)."""
    r = rates(feat)
    vals, probs = np.array(list(td_values)), np.array(list(td_values.values()))
    out = []
    for side in ("home", "away"):
        ntd = rng.poisson(r[f"{side}_td"], n)
        td = np.zeros(n, dtype=np.int64)
        for k in range(1, int(ntd.max(initial=0)) + 1):
            td += np.where(ntd >= k, rng.choice(vals, size=n, p=probs), 0)
        out.append(td + 3 * rng.poisson(r[f"{side}_fg"], n) + 2 * rng.poisson(r["misc"], n))
    return out[0], out[1]
