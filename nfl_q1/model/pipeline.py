"""Phase 3 orchestration: inputs, tuning, walk-forward validation, convergence, research boards."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from ..data_sources.cache import sha256_file
from ..features.q1_components import build_components
from ..features.pregame import with_opponents
from . import m1_bayes, m2_drives, validate
from .simulate import convergence

HISTORY = Path("data/processed/history")
OUT = Path("data/processed/model")
CONFIG_PATH = OUT / "model_config.json"


def load_inputs(data_root: Path = Path("data")) -> dict:
    hist = data_root / "processed" / "history"
    master = pd.read_parquet(hist / "nfl_q1_game_master.parquet")
    comp_path = data_root / "processed" / "model" / "nfl_q1_scoring_components.parquet"
    if comp_path.exists():
        comp = pd.read_parquet(comp_path)
    else:
        comp = build_components(master, data_root / "raw" / "nflverse" / "pbp")
        if not (comp.component_points == comp.q1_points).all():
            raise AssertionError("Scoring components do not reconcile to Q1 points")
        comp_path.parent.mkdir(parents=True, exist_ok=True)
        comp.to_parquet(comp_path, index=False)
    drives = m2_drives.prepare_drives(pd.read_parquet(hist / "nfl_q1_drive_history.parquet"), master)
    inputs = {name: {"sha256": sha256_file(hist / name)} for name in
              ("nfl_q1_game_master.parquet", "nfl_q1_drive_history.parquet", "nfl_q1_source_manifest.json")}
    return {"master": master, "comp": with_opponents(comp), "drives": drives, "input_hashes": inputs}


def tune(data: dict, log=print) -> validate.ModelConfig:
    m1 = validate.tune_m1(data["comp"], data["master"], log=log)
    m2 = validate.tune_m2(data["drives"], data["master"], log=log)
    b1 = max(m1, key=lambda r: r["mean_loglik_per_team_game"])
    b2 = max(m2, key=lambda r: r["mean_drive_loglik"])
    cfg = validate.ModelConfig(m1_half_life=b1["half_life"], m1_kappa=b1["kappa"],
                               m2_half_life=b2["half_life"], m2_ridge=b2["ridge"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tuning_results.json").write_text(json.dumps({"m1": m1, "m2": m2, "selected": asdict(cfg)}, indent=2))
    CONFIG_PATH.write_text(json.dumps(asdict(cfg), indent=2))
    return cfg


def load_config() -> validate.ModelConfig:
    return validate.ModelConfig(**json.loads(CONFIG_PATH.read_text()))


def run_validation(data: dict, cfg: validate.ModelConfig, log=print) -> dict:
    preds, sums = validate.walk_forward(data["master"], data["comp"], data["drives"], cfg, log=log)
    summary = validate.summarize(preds, sums, cfg)
    cfg.tie_scale = {m: v["tie_scale_fitted_on_validation"] for m, v in summary["tie_scale"].items()}
    CONFIG_PATH.write_text(json.dumps(asdict(cfg), indent=2))
    preds.to_parquet(OUT / "walk_forward_predictions.parquet", index=False)
    summary["input_hashes"] = data["input_hashes"]
    (OUT / "validation_summary.json").write_text(json.dumps(summary, indent=2, default=str))
    return summary


def run_convergence(data: dict, cfg: validate.ModelConfig, cutoff: str = "2025-09-01") -> dict:
    """MC vs exact (M1) and MC vs 4M-draw reference (M2) for one representative matchup."""
    from ..features import pregame
    ts = pd.Timestamp(cutoff, tz="UTC")
    p2 = m2_drives.fit(data["drives"], ts, cfg.m2_half_life, cfg.m2_ridge, cfg.m2_duration_years)
    target = pd.DataFrame([{"game_id": "CONVERGENCE_KC_BUF", "season": 2025, "week": 1, "kickoff_utc": ts,
                            "home_team": "KC", "away_team": "BUF", "cutoff_utc": ts}])
    feat = pregame.build_pregame_table(data["comp"], target, cfg.m1_half_life, cfg.m1_kappa).iloc[0]
    exact1 = m1_bayes.joint(feat, p2.td_values)
    s1 = lambda n, rng: m1_bayes.sample(feat, p2.td_values, n, rng)
    s2 = lambda n, rng: m2_drives.simulate(p2, "KC", "BUF", n, rng)
    from .simulate import game_rng, simulate_pmf
    ref2 = simulate_pmf(s2, 4_000_000, game_rng(cfg.base_seed + 1, "REFERENCE"))
    res = {"matchup": "BUF @ KC, params as of " + cutoff,
           "M1_mc_vs_exact": convergence(s1, exact1, cfg.base_seed, "CONV_M1"),
           "M2_mc_vs_4M_reference": convergence(s2, ref2, cfg.base_seed, "CONV_M2"),
           "reproducibility_same_seed_identical": bool(np.array_equal(
               simulate_pmf(s2, 100_000, game_rng(cfg.base_seed, "X")), simulate_pmf(s2, 100_000, game_rng(cfg.base_seed, "X"))))}
    (OUT / "convergence.json").write_text(json.dumps(res, indent=2))
    return res
