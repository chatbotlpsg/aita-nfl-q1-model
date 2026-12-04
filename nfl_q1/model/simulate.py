"""Reproducible Monte Carlo engine.

Each game gets its own generator: SeedSequence([base_seed, crc32(game_id)]) on PCG64, so results
do not depend on slate order or on which other games are simulated. Large runs are chunked.
"""
from __future__ import annotations

import zlib
from typing import Callable

import numpy as np

from .distributions import MAX_POINTS, from_samples, outcome3

DEFAULT_SIMS = 500_000
Sampler = Callable[[int, np.random.Generator], tuple[np.ndarray, np.ndarray]]


def game_rng(base_seed: int, game_id: str) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([base_seed, zlib.crc32(game_id.encode())])))


def simulate_pmf(sampler: Sampler, n: int, rng: np.random.Generator, chunk: int = 250_000) -> np.ndarray:
    if n <= 0:
        raise ValueError("n must be positive")
    P = np.zeros((MAX_POINTS + 1, MAX_POINTS + 1))
    done = 0
    while done < n:
        k = min(chunk, n - done)
        h, a = sampler(k, rng)
        P += from_samples(h, a) * k
        done += k
    return P / n


def standard_error(p: float, n: int) -> float:
    return float(np.sqrt(max(p * (1 - p), 0.0) / n))


def convergence(sampler: Sampler, reference: np.ndarray, base_seed: int, game_id: str,
                sizes=(1_000, 10_000, 100_000, 500_000)) -> list[dict]:
    """Max absolute error of 3-way probabilities vs a reference PMF, against the binomial SE."""
    ref = outcome3(reference)
    rows = []
    for n in sizes:
        o = outcome3(simulate_pmf(sampler, n, game_rng(base_seed, game_id)))
        err = max(abs(o[k] - ref[k]) for k in ref)
        rows.append({"sims": n, "max_abs_error_3way": err, "se_tie": standard_error(ref["tie"], n),
                     "within_4se": bool(err <= 4 * max(standard_error(ref[k], n) for k in ref))})
    return rows
