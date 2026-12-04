"""Chronological walk-forward validation of M0 / M1 / M2.

Splits: 2016-2017 warm-up (history only) | 2018-2021 VALIDATION (all tuning) |
2022-2025 TEST (frozen config, scored once) | 2026 HOLDOUT (sealed; not scored in Phase 3).
For each season-week the models are refit using only games with kickoff before that week's
first kickoff. Metrics: multiclass Brier, log loss, margin/total RPS and log score, exact-score log
score, expected-points error, tie and line calibration.
"""
from __future__ import annotations

import itertools
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..features import pregame
from . import distributions as D
from . import m0_empirical, m1_bayes, m2_drives
from .simulate import game_rng, simulate_pmf

SPLITS = {"VALIDATION": range(2018, 2022), "TEST": range(2022, 2026)}
TOTAL_LINES = (6.5, 7.5, 9.5, 10.5, 13.5)
SPREAD_LINES = (-3.5, -1.5, -0.5, 0.5, 3.5)


@dataclass
class ModelConfig:
    m0_half_life: float = 730.0
    m0_alpha: float = 25.0
    m1_half_life: float = 365.0
    m1_kappa: float = 8.0
    m2_half_life: float = 365.0
    m2_ridge: float = 4.0
    m2_duration_years: float = 4.0
    eval_sims: int = 100_000
    base_seed: int = 20261203
    tie_scale: dict | None = None   # per-model tie calibration factor fitted on VALIDATION


def split_of(season: int) -> str:
    for name, rng in SPLITS.items():
        if season in rng:
            return name
    return "HOLDOUT" if season >= 2026 else "WARMUP"


def targets_for(master: pd.DataFrame, seasons) -> pd.DataFrame:
    t = master[master.season.isin(list(seasons))].copy()
    t["cutoff_utc"] = pregame.week_cutoffs(master).loc[t.index]
    return t[["game_id", "season", "week", "kickoff_utc", "home_team", "away_team", "cutoff_utc",
              "q1_home_points", "q1_away_points"]]


# --------------------------------------------------------------- tuning

def tune_m1(comp, master, grid_half=(180, 365, 730, 1460), grid_kappa=(2, 4, 8, 16, 32), log=print) -> list[dict]:
    """Out-of-sample Poisson log-likelihood of team TD and FG counts over VALIDATION weeks."""
    t = targets_for(master, SPLITS["VALIDATION"])
    cnt = comp.set_index(["game_id", "is_home"])
    rows = []
    for hl, kp in itertools.product(grid_half, grid_kappa):
        f = pregame.build_pregame_table(comp, t, half_life=hl, kappa=kp)
        ll = 0.0
        for r in f.itertuples():
            for side, is_home in (("home", True), ("away", False)):
                obs = cnt.loc[(r.game_id, is_home)]
                for key, col in (("td", "touchdowns"), ("fg", "field_goals")):
                    lam = getattr(r, f"league_{key}_{side}") * getattr(r, f"{side}_off_{key}_strength")
                    k = obs[col]
                    ll += k * np.log(lam) - lam - np.log(np.arange(1, k + 1)).sum()
        rows.append({"half_life": hl, "kappa": kp, "mean_loglik_per_team_game": ll / (2 * len(f))})
        log(f"M1 tune hl={hl} kappa={kp}: {rows[-1]['mean_loglik_per_team_game']:.5f}")
    return rows


def tune_m2(drives, master, grid_half=(180, 365, 730, 1460), grid_ridge=(4, 8, 16, 32, 64, 128), log=print) -> list[dict]:
    """Out-of-sample drive-class log-likelihood over VALIDATION weeks (refit each week)."""
    t = targets_for(master, SPLITS["VALIDATION"])
    weeks = t.groupby(["season", "week"])["cutoff_utc"].first()
    rows = []
    for hl, rg in itertools.product(grid_half, grid_ridge):
        tot, n = 0.0, 0
        for (season, week), cutoff in weeks.items():
            params = m2_drives.fit(drives, cutoff, half_life=hl, ridge=rg)
            ids = t[(t.season == season) & (t.week == week)].game_id
            wd = drives[drives.game_id.isin(ids)]
            tot += m2_drives.drive_loglik(params, wd) * len(wd)
            n += len(wd)
        rows.append({"half_life": hl, "ridge": rg, "mean_drive_loglik": tot / n})
        log(f"M2 tune hl={hl} ridge={rg}: {rows[-1]['mean_drive_loglik']:.5f}")
    return rows


# ------------------------------------------------------------- walk-forward

def _metrics(P: np.ndarray, h: int, a: int) -> dict:
    o = D.outcome3(P)
    outcome = "home" if h > a else "away" if a > h else "tie"
    mp, tp = D.margin_pmf(P), D.total_pmf(P)
    eh, ea = D.expected_points(P)
    row = {"p_home": o["home"], "p_away": o["away"], "p_tie": o["tie"], "outcome": outcome,
           "brier3": D.brier3(o, outcome), "logloss3": D.logloss3(o, outcome),
           "rps_margin": D.rps(mp, h - a + D.MAX_POINTS), "logscore_margin": D.log_score(mp, h - a + D.MAX_POINTS),
           "rps_total": D.rps(tp, h + a), "logscore_total": D.log_score(tp, h + a),
           "logscore_exact": -float(np.log(max(P[min(h, D.MAX_POINTS), min(a, D.MAX_POINTS)], D.EPS))),
           "exp_home": eh, "exp_away": ea}
    for line in TOTAL_LINES:
        row[f"p_over_{line}"] = D.total_probs(P, line)["over"]
    for line in SPREAD_LINES:
        row[f"p_home_cover_{line:+}"] = D.spread_probs(P, line)["win"]
    return row


def walk_forward(master, comp, drives, cfg: ModelConfig, seasons=range(2018, 2026), log=print):
    t = targets_for(master, seasons)
    out, sums = [], {}
    for (season, week), wk in t.groupby(["season", "week"], sort=True):
        cutoff = wk.cutoff_utc.iloc[0]
        p2 = m2_drives.fit(drives, cutoff, cfg.m2_half_life, cfg.m2_ridge, cfg.m2_duration_years)
        P0 = m0_empirical.fit(master, cutoff, cfg.m0_half_life, cfg.m0_alpha)
        feats = pregame.build_pregame_table(comp, wk, cfg.m1_half_life, cfg.m1_kappa).set_index("game_id")
        for g in wk.itertuples():
            h, a = int(g.q1_home_points), int(g.q1_away_points)
            P1 = m1_bayes.joint(feats.loc[g.game_id], p2.td_values)
            sampler = lambda n, rng, g=g: m2_drives.simulate(p2, g.home_team, g.away_team, n, rng)
            P2 = simulate_pmf(sampler, cfg.eval_sims, game_rng(cfg.base_seed, g.game_id))
            for name, P in (("M0", P0), ("M1", P1), ("M2", P2)):
                row = {"game_id": g.game_id, "season": season, "week": week, "split": split_of(season), "model": name,
                       "q1_home": h, "q1_away": a, "cutoff_utc": cutoff, **_metrics(P, h, a)}
                out.append(row)
                key = (name, row["split"])
                acc = sums.setdefault(key, {"margin": np.zeros(2 * D.MAX_POINTS + 1), "total": np.zeros(2 * D.MAX_POINTS + 1),
                                            "obs_margin": np.zeros(2 * D.MAX_POINTS + 1), "obs_total": np.zeros(2 * D.MAX_POINTS + 1), "n": 0})
                acc["margin"] += D.margin_pmf(P); acc["total"] += D.total_pmf(P)
                acc["obs_margin"][h - a + D.MAX_POINTS] += 1; acc["obs_total"][h + a] += 1; acc["n"] += 1
        log(f"walk-forward {season} wk{week:02d}: {len(wk)} games")
    return pd.DataFrame(out), sums


# ------------------------------------------------------------ calibration

def apply_tie_scale(p_home, p_away, p_tie, k):
    d = 1 - p_tie + k * p_tie
    return p_home / d, p_away / d, k * p_tie / d


def fit_tie_scale(preds: pd.DataFrame) -> float:
    grid = np.exp(np.linspace(-0.6, 0.6, 241))
    best, best_ll = 1.0, -np.inf
    for k in grid:
        ph, pa, pt = apply_tie_scale(preds.p_home.values, preds.p_away.values, preds.p_tie.values, k)
        p = np.select([preds.outcome == "home", preds.outcome == "away"], [ph, pa], pt)
        ll = np.log(np.clip(p, D.EPS, None)).sum()
        if ll > best_ll:
            best, best_ll = float(k), ll
    return best


def reliability(pred: np.ndarray, obs: np.ndarray, bins: int = 5) -> list[dict]:
    q = np.unique(np.quantile(pred, np.linspace(0, 1, bins + 1)))
    idx = np.clip(np.searchsorted(q, pred, side="right") - 1, 0, len(q) - 2)
    return [{"bin": int(b), "n": int((idx == b).sum()), "mean_predicted": float(pred[idx == b].mean()),
             "observed_rate": float(obs[idx == b].mean())} for b in range(len(q) - 1) if (idx == b).any()]


def summarize(preds: pd.DataFrame, sums: dict, cfg: ModelConfig) -> dict:
    metrics = ["brier3", "logloss3", "rps_margin", "logscore_margin", "rps_total", "logscore_total", "logscore_exact"]
    preds = preds.copy()
    preds["abs_err_points"] = (preds.exp_home - preds.q1_home).abs() / 2 + (preds.exp_away - preds.q1_away).abs() / 2
    preds["sq_err_points"] = ((preds.exp_home - preds.q1_home) ** 2 + (preds.exp_away - preds.q1_away) ** 2) / 2
    summary = {"by_split": {}, "by_season": {}, "tie_calibration": {}, "line_calibration": {}, "distribution_check": {}}
    for (model, split), g in preds.groupby(["model", "split"]):
        s = {m: round(float(g[m].mean()), 6) for m in metrics}
        s.update({"games": int(len(g)), "team_points_mae": round(float(g.abs_err_points.mean()), 4),
                  "team_points_rmse": round(float(np.sqrt(g.sq_err_points.mean())), 4),
                  "mean_p_tie": round(float(g.p_tie.mean()), 4), "observed_tie": round(float((g.outcome == "tie").mean()), 4),
                  "mean_p_home": round(float(g.p_home.mean()), 4), "observed_home": round(float((g.outcome == "home").mean()), 4)})
        summary["by_split"].setdefault(split, {})[model] = s
        summary["tie_calibration"].setdefault(split, {})[model] = reliability(g.p_tie.values, (g.outcome == "tie").values)
        lc = {}
        for line in TOTAL_LINES:
            lc[f"over_{line}"] = {"mean_predicted": round(float(g[f"p_over_{line}"].mean()), 4),
                                  "observed": round(float(((g.q1_home + g.q1_away) > line).mean()), 4)}
        for line in SPREAD_LINES:
            lc[f"home_cover_{line:+}"] = {"mean_predicted": round(float(g[f"p_home_cover_{line:+}"].mean()), 4),
                                          "observed": round(float(((g.q1_home - g.q1_away + line) > 0).mean()), 4)}
        summary["line_calibration"].setdefault(split, {})[model] = lc
        acc = sums[(model, split)]
        dc = {}
        for kind, vals in (("margin", (-7, -3, 0, 3, 7)), ("total", (0, 3, 7, 10, 14))):
            for v in vals:
                i = v + D.MAX_POINTS if kind == "margin" else v
                dc[f"{kind}={v}"] = {"mean_predicted": round(float(acc[kind][i] / acc["n"]), 4),
                                     "observed": round(float(acc[f"obs_{kind}"][i] / acc["n"]), 4)}
        summary["distribution_check"].setdefault(split, {})[model] = dc
    for (model, season), g in preds.groupby(["model", "season"]):
        summary["by_season"].setdefault(str(season), {})[model] = {
            "games": int(len(g)), "logloss3": round(float(g.logloss3.mean()), 5), "brier3": round(float(g.brier3.mean()), 5),
            "rps_margin": round(float(g.rps_margin.mean()), 6), "rps_total": round(float(g.rps_total.mean()), 6),
            "mean_p_tie": round(float(g.p_tie.mean()), 4), "observed_tie": round(float((g.outcome == "tie").mean()), 4)}
    # Tie calibration factor: fitted on VALIDATION only, then applied to TEST.
    tc = {}
    for model, g in preds[preds.split == "VALIDATION"].groupby("model"):
        k = fit_tie_scale(g)
        test = preds[(preds.split == "TEST") & (preds.model == model)]
        ph, pa, pt = apply_tie_scale(test.p_home.values, test.p_away.values, test.p_tie.values, k)
        p = np.select([test.outcome == "home", test.outcome == "away"], [ph, pa], pt)
        tc[model] = {"tie_scale_fitted_on_validation": round(k, 4),
                     "test_logloss3_raw": round(float(test.logloss3.mean()), 6),
                     "test_logloss3_tie_scaled": round(float(-np.log(np.clip(p, D.EPS, None)).mean()), 6),
                     "test_mean_p_tie_scaled": round(float(pt.mean()), 4)}
    summary["tie_scale"] = tc
    summary["config"] = asdict(cfg)
    return summary
