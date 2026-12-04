"""M2 opponent-adjusted joint-score model: drive outcomes simulated on the 15-minute Q1 clock.

Drive outcome classes (offense view): TD, FG, OPP_TD (defense scores a TD), SAFETY, NONE.
P(TD), P(FG) come from a time-weighted ridge multinomial logit with offense attack, defense
allowance and home-offense effects; OPP_TD and SAFETY are weighted league rates. Durations are
resampled from the training-window empirical pool for each class. A drive whose duration crosses
the end of Q1 scores 0 Q1 points (its points belong to Q2) and ends the simulation. Clock competition
between the teams produces the negative home/away dependence seen in the data; nothing is fitted to it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..core import TEAMS

CLASSES = ("TD", "FG", "OPP_TD", "SAFETY", "NONE")
Q1_SECONDS = 900
MAX_DRIVES = 16
TEAM_INDEX = {t: i for i, t in enumerate(TEAMS)}
RESULT_CLASS = {"Touchdown": "TD", "Field goal": "FG", "Opp touchdown": "OPP_TD", "Safety": "SAFETY"}


def prepare_drives(drives: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    d = drives.merge(master[["game_id", "kickoff_utc", "season"]], on="game_id", how="inner")
    d = d[d.posteam.isin(TEAM_INDEX)].copy()
    d["defteam"] = np.where(d.posteam == d.home_team, d.away_team, d.home_team)
    d["home_offense"] = d.posteam == d.home_team
    d["cls"] = d.fixed_drive_result.map(RESULT_CLASS).fillna("NONE")
    mins_secs = d.drive_time_of_possession.astype(str).str.split(":", expand=True)
    d["duration"] = pd.to_numeric(mins_secs[0], errors="coerce") * 60 + pd.to_numeric(mins_secs[1], errors="coerce")
    d["td_value"] = (d.q1_points_offense + d.points_after_q1_offense).where(d.cls == "TD")
    return d[d.duration.notna()].reset_index(drop=True)


@dataclass
class M2Params:
    beta: np.ndarray                      # (2, p): TD, FG vs NONE
    q_opp_td: float
    q_safety: float
    p_home_receives: float
    td_values: dict
    durations: dict = field(repr=False)   # class -> np.ndarray of seconds
    cutoff: pd.Timestamp | None = None
    n_drives: int = 0

    def drive_probs(self, offense: str, defense: str, home_offense: bool) -> np.ndarray:
        x = np.zeros(self.beta.shape[1]); x[0] = 1.0; x[1] = float(home_offense)
        x[2 + TEAM_INDEX[offense]] = 1.0
        x[2 + len(TEAMS) + TEAM_INDEX[defense]] = 1.0
        eta = self.beta @ x
        soft = np.exp(eta) / (1.0 + np.exp(eta).sum())
        rest = 1.0 - self.q_opp_td - self.q_safety
        p_td, p_fg = rest * soft
        return np.array([p_td, p_fg, self.q_opp_td, self.q_safety, 1.0 - p_td - p_fg - self.q_opp_td - self.q_safety])


def _design(d: pd.DataFrame) -> np.ndarray:
    n, k = len(d), len(TEAMS)
    X = np.zeros((n, 2 + 2 * k))
    X[:, 0] = 1.0
    X[:, 1] = d.home_offense.values.astype(float)
    X[np.arange(n), 2 + d.posteam.map(TEAM_INDEX).values] = 1.0
    X[np.arange(n), 2 + k + d.defteam.map(TEAM_INDEX).values] = 1.0
    return X


def fit(drives: pd.DataFrame, cutoff: pd.Timestamp, half_life: float = 365.0, ridge: float = 4.0,
        duration_years: float = 4.0, iters: int = 25) -> M2Params:
    d = drives[drives.kickoff_utc < cutoff]
    if len(d) < 500:
        raise ValueError("M2 needs at least 500 prior drives")
    age = (cutoff - d.kickoff_utc).dt.total_seconds().values / 86400
    w = np.power(0.5, age / half_life)
    is_otd, is_saf = (d.cls == "OPP_TD").values, (d.cls == "SAFETY").values
    q_otd, q_saf = float((w * is_otd).sum() / w.sum()), float((w * is_saf).sum() / w.sum())
    m = ~(is_otd | is_saf)
    X, wm = _design(d[m]), w[m]
    Y = np.stack([(d.cls[m] == "TD").values, (d.cls[m] == "FG").values], axis=1).astype(float)
    p = X.shape[1]
    pen = np.full(p, ridge); pen[:2] = 1e-6
    beta = np.zeros((2, p))
    base = (wm[:, None] * Y).sum(0) / wm.sum()
    beta[:, 0] = np.log(base / (1 - base.sum()))
    def objective(b):
        eta = X @ b.T
        lse = np.logaddexp(0.0, np.logaddexp(eta[:, 0], eta[:, 1]))
        return float((wm * ((Y * eta).sum(1) - lse)).sum() - 0.5 * (pen * (b ** 2)).sum())

    obj = objective(beta)
    for _ in range(iters):
        eta = X @ beta.T
        lse = np.logaddexp(0.0, np.logaddexp(eta[:, 0], eta[:, 1]))
        P = np.exp(eta - lse[:, None])
        g = np.concatenate([X.T @ (wm * (Y[:, c] - P[:, c])) - pen * beta[c] for c in range(2)])
        H = np.zeros((2 * p, 2 * p))
        for c in range(2):
            for e in range(2):
                wt = wm * P[:, c] * ((1.0 if c == e else 0.0) - P[:, e])
                H[c * p:(c + 1) * p, e * p:(e + 1) * p] = -(X.T * wt) @ X
            H[c * p:(c + 1) * p, c * p:(c + 1) * p] -= np.diag(pen)
        step = np.linalg.solve(H, -g).reshape(2, p)
        t = 1.0
        while t > 1e-6:
            cand = beta + t * step   # Newton ascent: beta - H^-1 g, with step = -H^-1 g
            new = objective(cand)
            if np.isfinite(new) and new >= obj - 1e-9:
                break
            t /= 2
        beta, obj = cand, new
        if np.abs(t * step).max() < 1e-8:
            break
    recent = d[age <= duration_years * 365.25]
    durations = {c: recent.loc[recent.cls == c, "duration"].values.astype(float) for c in CLASSES}
    for c in CLASSES:
        if len(durations[c]) == 0:
            durations[c] = d.loc[d.cls == c, "duration"].values.astype(float)
    tdv = d.loc[d.cls == "TD", "td_value"].clip(6, 8)
    tdw = w[(d.cls == "TD").values]
    td_values = {int(v): float(tdw[tdv.values == v].sum() / tdw.sum()) for v in (6, 7, 8)}
    opening = d[d.is_opening_drive]
    p_home = float(opening.home_offense.mean()) if len(opening) else 0.5
    return M2Params(beta, q_otd, q_saf, p_home, td_values, durations, cutoff, int(len(d)))


def drive_loglik(params: M2Params, drives: pd.DataFrame) -> float:
    """Mean out-of-sample log-likelihood of drive classes (for hyperparameter tuning)."""
    if drives.empty:
        return 0.0
    eta = _design(drives) @ params.beta.T
    soft = np.exp(eta - np.logaddexp(0.0, np.logaddexp(eta[:, 0], eta[:, 1]))[:, None])
    rest = 1.0 - params.q_opp_td - params.q_safety
    probs = np.column_stack([rest * soft[:, 0], rest * soft[:, 1], np.full(len(drives), params.q_opp_td),
                             np.full(len(drives), params.q_safety)])
    probs = np.column_stack([probs, 1.0 - probs.sum(1)])
    idx = drives.cls.map({c: i for i, c in enumerate(CLASSES)}).values
    return float(np.log(np.clip(probs[np.arange(len(drives)), idx], 1e-12, None)).mean())


def simulate(params: M2Params, home: str, away: str, n: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    probs = {True: np.cumsum(params.drive_probs(home, away, True)),
             False: np.cumsum(params.drive_probs(away, home, False))}
    vals = np.array(list(params.td_values)); vprob = np.array(list(params.td_values.values()))
    clock = np.zeros(n)
    home_off = rng.random(n) < params.p_home_receives
    pts_home = np.zeros(n, dtype=np.int64); pts_away = np.zeros(n, dtype=np.int64)
    active = np.ones(n, dtype=bool)
    for _ in range(MAX_DRIVES):
        if not active.any():
            break
        u = rng.random(n)
        cls = np.where(home_off, np.searchsorted(probs[True], u, side="right"),
                       np.searchsorted(probs[False], u, side="right"))
        cls = np.minimum(cls, len(CLASSES) - 1)
        dur = np.empty(n)
        for ci, c in enumerate(CLASSES):
            sel = cls == ci
            if sel.any():
                pool = params.durations[c]
                dur[sel] = pool[rng.integers(0, len(pool), sel.sum())]
        end = clock + dur
        done = active & (end <= Q1_SECONDS)
        tdv = rng.choice(vals, size=n, p=vprob)
        off_pts = np.where(cls == 0, tdv, np.where(cls == 1, 3, 0)) * done
        def_pts = np.where(cls == 2, tdv, np.where(cls == 3, 2, 0)) * done
        pts_home += np.where(home_off, off_pts, def_pts)
        pts_away += np.where(home_off, def_pts, off_pts)
        home_off = np.where(cls == 2, home_off, ~home_off)  # after a defensive TD the same offense receives
        clock = end
        active = done & (end < Q1_SECONDS)
    return pts_home, pts_away
