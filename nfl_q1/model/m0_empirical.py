"""M0 benchmark: league empirical joint Q1 score distribution (home/away oriented).

P = (time-decayed counts of observed score pairs + alpha * product of marginals) / normalizer,
using only games with kickoff before the cutoff. No team information.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .distributions import MAX_POINTS, normalize


def fit(master: pd.DataFrame, cutoff: pd.Timestamp, half_life: float = 730.0, alpha: float = 25.0) -> np.ndarray:
    prior = master[master.kickoff_utc < cutoff]
    if prior.empty:
        raise ValueError("M0 needs history before cutoff")
    w = np.power(0.5, (cutoff - prior.kickoff_utc).dt.total_seconds().values / 86400 / half_life)
    h = np.clip(prior.q1_home_points.values, 0, MAX_POINTS)
    a = np.clip(prior.q1_away_points.values, 0, MAX_POINTS)
    C = np.zeros((MAX_POINTS + 1, MAX_POINTS + 1))
    np.add.at(C, (h, a), w)
    C /= w.sum()
    product = np.outer(C.sum(axis=1), C.sum(axis=0))
    n_eff = w.sum()
    return normalize((n_eff * C + alpha * product) / (n_eff + alpha))
