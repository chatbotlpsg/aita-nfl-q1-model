"""Deterministic grading and a synthetic joint-score simulation smoke test."""
from collections import Counter
from math import isfinite
from random import Random

TEAMS = tuple("ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LAC LAR LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS".split())


def grade_spread(points_for: int, points_against: int, spread: float) -> str:
    if any(type(p) is not int or p < 0 for p in (points_for, points_against)):
        raise ValueError("Scores must be nonnegative integers")
    if not isfinite(spread) or spread * 2 != round(spread * 2):
        raise ValueError("Spread must be a finite integer or half-point")
    margin = points_for - points_against + spread
    return "WIN" if margin > 0 else "LOSS" if margin < 0 else "PUSH"


def demo_simulate(n: int = 500_000, seed: int = 42) -> dict:
    """Synthetic pairs, equally weighted; no team identity or historical input."""
    if n <= 0 or n > 5_000_000:
        raise ValueError("n must be between 1 and 5,000,000")
    pairs = [(0, 0), (0, 3), (3, 0), (7, 0), (0, 7), (7, 3), (3, 7), (7, 7), (10, 0), (0, 10)]
    rng = Random(seed)
    counts = Counter(rng.choice(pairs) for _ in range(n))
    outcomes = Counter()
    for (h, a), count in counts.items():
        outcomes[grade_spread(h, a, -2.5)] += count
    return {
        "mode": "SYNTHETIC_DEMO", "model_version": "0.1.0",
        "event_id": "SYNTHETIC_ONLY", "model_authority": "python",
        "market_blind": True, "eligible_for_wager": False,
        "simulations": n, "seed": seed,
        "spread": -2.5, "side": "synthetic_home",
        "score_counts": [{"home": h, "away": a, "count": c} for (h, a), c in sorted(counts.items())],
        "probabilities": {k.lower(): outcomes[k] / n for k in ("WIN", "LOSS", "PUSH")},
        "warning": "Synthetic software test only; not an NFL prediction or a fitted model."
    }
