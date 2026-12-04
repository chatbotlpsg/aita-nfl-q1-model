"""Joint Q1 score PMF utilities: market probabilities, line grids, fair odds and scoring rules.

P is a (MAX+1, MAX+1) array, P[h, a] = probability of Q1 score home h, away a. Every market
(3-way, 2-way, spread, total) is computed from the same P, so the boards are mutually consistent.
"""
from __future__ import annotations

import numpy as np

MAX_POINTS = 60
SPREAD_GRID = [x / 2 for x in range(-15, 16)]      # home line -7.5 .. +7.5
TOTAL_GRID = [x / 2 for x in range(5, 36)]         # 2.5 .. 17.5
MARGINS = np.arange(-MAX_POINTS, MAX_POINTS + 1)
_H, _A = np.meshgrid(np.arange(MAX_POINTS + 1), np.arange(MAX_POINTS + 1), indexing="ij")
_MARGIN = _H - _A
_TOTAL = _H + _A


def normalize(P: np.ndarray, tol: float = 1e-9) -> np.ndarray:
    if P.shape != (MAX_POINTS + 1, MAX_POINTS + 1) or not np.all(np.isfinite(P)) or (P < -tol).any():
        raise ValueError("Invalid joint PMF")
    s = P.sum()
    if s <= 0:
        raise ValueError("Empty joint PMF")
    return np.clip(P, 0, None) / s


def from_samples(home: np.ndarray, away: np.ndarray) -> np.ndarray:
    h = np.clip(home, 0, MAX_POINTS)
    a = np.clip(away, 0, MAX_POINTS)
    P = np.zeros((MAX_POINTS + 1, MAX_POINTS + 1))
    np.add.at(P, (h, a), 1.0)
    return P / len(home)


def outcome3(P) -> dict:
    return {"home": float(P[_MARGIN > 0].sum()), "away": float(P[_MARGIN < 0].sum()), "tie": float(P[_MARGIN == 0].sum())}


def margin_pmf(P) -> np.ndarray:
    return np.bincount((_MARGIN + MAX_POINTS).ravel(), weights=P.ravel(), minlength=2 * MAX_POINTS + 1)


def total_pmf(P) -> np.ndarray:
    return np.bincount(_TOTAL.ravel(), weights=P.ravel(), minlength=2 * MAX_POINTS + 1)


def expected_points(P) -> tuple[float, float]:
    return float((P.sum(axis=1) * np.arange(MAX_POINTS + 1)).sum()), float((P.sum(axis=0) * np.arange(MAX_POINTS + 1)).sum())


def spread_probs(P, home_line: float) -> dict:
    """Home side at home_line (e.g. -0.5): win if margin + line > 0, push if == 0."""
    adj = _MARGIN + home_line
    return {"win": float(P[adj > 0].sum()), "push": float(P[adj == 0].sum()), "loss": float(P[adj < 0].sum())}


def total_probs(P, line: float) -> dict:
    return {"over": float(P[_TOTAL > line].sum()), "push": float(P[_TOTAL == line].sum()), "under": float(P[_TOTAL < line].sum())}


def fair_decimal(p_win: float, p_push: float = 0.0) -> float | None:
    """Push-aware fair decimal price: stake refunded on push => (1 - p_push) / p_win."""
    if p_win <= 0:
        return None
    return (1.0 - p_push) / p_win


def fair_american(decimal: float | None) -> int | None:
    if decimal is None or decimal <= 1:
        return None
    return int(round((decimal - 1) * 100)) if decimal >= 2 else int(round(-100 / (decimal - 1)))


# ------------------------------------------------------------- scoring rules

EPS = 1e-12


def brier3(p: dict, outcome: str) -> float:
    return sum((p[k] - (1.0 if k == outcome else 0.0)) ** 2 for k in ("home", "away", "tie"))


def logloss3(p: dict, outcome: str) -> float:
    return -float(np.log(max(p[outcome], EPS)))


def rps(pmf: np.ndarray, observed_index: int) -> float:
    """Ranked probability score over an ordered support (normalized by K-1)."""
    cdf = np.cumsum(pmf)
    obs = (np.arange(len(pmf)) >= observed_index).astype(float)
    return float(((cdf - obs) ** 2).sum() / (len(pmf) - 1))


def log_score(pmf: np.ndarray, observed_index: int) -> float:
    return -float(np.log(max(pmf[observed_index], EPS)))
