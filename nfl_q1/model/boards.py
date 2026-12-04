"""Research-stage four-board handoff (exactly seven files) from one joint Q1 score PMF per game.

Market-blind: no sportsbook price is read. Mode is RESEARCH_ONLY and every row is ineligible for
wagering until the owner approves the model. The ZIP is byte-reproducible for identical inputs,
configuration, seed, simulation count and --frozen-at (fixed archive timestamps, order, attributes).
"""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .. import __version__
from ..data_sources.espn import parse_scoreboard
from ..data_sources.normalize import eastern_to_utc, franchise
from ..features import pregame
from . import MODEL_FAMILY_VERSION, distributions as D, m2_drives
from .simulate import DEFAULT_SIMS, game_rng, simulate_pmf, standard_error

REQUIRED = ["FULL_SLATE_BOARD.csv", "WINNER_BOARD.csv", "ATS_BOARD.csv", "TOTAL_BOARD.csv",
            "MODEL_MANIFEST.json", "DATA_QUALITY_REPORT.json", "SHA256SUMS.txt"]
MODE = "RESEARCH_ONLY"
ELIGIBILITY = "RESEARCH_ONLY_NOT_APPROVED"
MODEL_ID = f"M2_drive_clock_v{MODEL_FAMILY_VERSION}"
SETTLEMENT = {"Q1_ML_3WAY": "Q1_3WAY_TIE_IS_SEPARATE_OUTCOME_TEAM_BETS_LOSE",
              "Q1_ML_2WAY_TIE_PUSH": "Q1_2WAY_TIE_REFUNDS_STAKE",
              "Q1_SPREAD": "Q1_SIGNED_SPREAD_INTEGER_PUSH", "Q1_TOTAL": "Q1_TOTAL_INTEGER_PUSH"}


def load_slate(season: int, week: int, raw: Path = Path("data/raw/nflverse")) -> pd.DataFrame:
    s = load_schedule(season, week, raw)
    if s.home_score.notna().any():
        raise ValueError("Slate contains completed games; research boards are pregame only")
    return s


def load_schedule(season: int, week: int, raw: Path = Path("data/raw/nflverse")) -> pd.DataFrame:
    """All scheduled games of a season-week (completed or not), with kickoff_utc = min(ESPN, schedule)."""
    g = pd.read_csv(raw / "games.csv", dtype={"espn": "string"})
    s = g[(g.season == season) & (g.week == week) & (g.game_type.isin(["REG", "WC", "DIV", "CON", "SB"]))].copy()
    if s.empty:
        raise ValueError(f"No scheduled games for {season} week {week}")
    s["home_team"], s["away_team"] = s.home_team.map(franchise), s.away_team.map(franchise)
    s["schedule_kickoff_utc"] = pd.to_datetime([eastern_to_utc(d, t) for d, t in zip(s.gameday, s.gametime)], utc=True)
    espn_file = raw / "espn" / str(season) / f"scoreboard_{season}_w{week:02d}.json"
    espn = {r["espn_event_id"]: r for r in parse_scoreboard(json.loads(espn_file.read_text()))} if espn_file.exists() else {}
    s["espn_kickoff_utc"] = pd.to_datetime([espn.get(e, {}).get("espn_kickoff_utc") for e in s.espn], utc=True)
    s["kickoff_utc"] = s[["schedule_kickoff_utc", "espn_kickoff_utc"]].min(axis=1)
    return s.sort_values(["kickoff_utc", "game_id"]).reset_index(drop=True)


def code_sha256() -> str:
    """Hash of the model and feature source files (newline-normalized) for provenance."""
    root = Path(__file__).resolve().parents[1]
    h = hashlib.sha256()
    for f in sorted([*root.joinpath("model").glob("*.py"), *root.joinpath("features").glob("*.py")]):
        h.update(f.relative_to(root).as_posix().encode() + b"\0" + f.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def _r(x, nd=9):
    return None if x is None else round(float(x), nd)


COMPLETION_BUFFER = pd.Timedelta(hours=4, minutes=30)   # a game counts as completed/available 4.5 h after kickoff


def available_mask(kickoff: pd.Series, prediction_cutoff: pd.Timestamp, freeze: pd.Timestamp) -> pd.Series:
    """Games usable for a forecast: kicked off before the prediction cutoff AND finished (kickoff + buffer)
    no later than the freeze time. Excludes target games and earlier games still in progress."""
    return (kickoff < prediction_cutoff) & (kickoff + COMPLETION_BUFFER <= freeze)


def build_boards(data: dict, cfg, season: int, week: int, sims: int = DEFAULT_SIMS, frozen_at: str | None = None,
                 validation_summary: dict | None = None, log=print, slate: pd.DataFrame | None = None) -> dict:
    """Weekly boards by default; pass `slate` (a subset of load_schedule rows) for one kickoff slate.
    The prediction cutoff is the slate's first kickoff."""
    slate = load_slate(season, week) if slate is None else slate.sort_values(["kickoff_utc", "game_id"]).reset_index(drop=True)
    master = data["master"]
    first_kick = slate.kickoff_utc.min()
    gen_ts = pd.Timestamp(frozen_at) if frozen_at else pd.Timestamp.now(tz="UTC")
    if gen_ts >= first_kick:
        raise ValueError(f"Freeze time {gen_ts} is not before first kickoff {first_kick}; pregame handoff refused")
    train = master[available_mask(master.kickoff_utc, first_kick, gen_ts)]
    data_cutoff = train.kickoff_utc.max()
    if not data_cutoff < first_kick or slate.game_id.isin(train.game_id).any():
        raise AssertionError("Leakage: training data not strictly before slate kickoff")
    drives = data["drives"][available_mask(data["drives"].kickoff_utc, first_kick, gen_ts)]
    params = m2_drives.fit(drives, first_kick, cfg.m2_half_life, cfg.m2_ridge, cfg.m2_duration_years)
    comp = data["comp"][available_mask(data["comp"].kickoff_utc, first_kick, gen_ts)]
    targets = slate[["game_id", "season", "week", "kickoff_utc", "home_team", "away_team"]].assign(cutoff_utc=first_kick)
    feats = pregame.build_pregame_table(comp, targets, cfg.m1_half_life, cfg.m1_kappa).set_index("game_id")

    full, winner, ats, total, dq_games = [], [], [], [], []
    for g in slate.itertuples():
        sampler = lambda n, rng, g=g: m2_drives.simulate(params, g.home_team, g.away_team, n, rng)
        P = simulate_pmf(sampler, sims, game_rng(cfg.base_seed, g.game_id))
        if abs(P.sum() - 1) > 1e-9:
            raise AssertionError("PMF does not sum to 1")
        o, (eh, ea) = D.outcome3(P), D.expected_points(P)
        f = feats.loc[g.game_id]
        warnings = []
        for side in ("home", "away"):
            if f[f"{side}_prior_games"] < 8:
                warnings.append(f"{side.upper()}_FEW_PRIOR_GAMES")
            if pd.notna(f[f"{side}_rest_days"]) and f[f"{side}_rest_days"] < 6:
                warnings.append(f"{side.upper()}_SHORT_REST")
        if pd.isna(g.espn_kickoff_utc):
            warnings.append("KICKOFF_SCHEDULE_ONLY")
        w = ";".join(warnings)
        h_mode, a_mode = np.unravel_index(P.argmax(), P.shape)
        base = {"game_id": g.game_id, "period": "Q1"}
        full.append({"game_id": g.game_id, "season": season, "week": week, "game_type": getattr(g, "game_type", "REG"),
                     "kickoff_utc": g.kickoff_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), "home_team": g.home_team, "away_team": g.away_team,
                     "expected_q1_home_points": _r(eh, 4), "expected_q1_away_points": _r(ea, 4), "expected_q1_total": _r(eh + ea, 4),
                     "p_home_lead": _r(o["home"]), "p_away_lead": _r(o["away"]), "p_tie": _r(o["tie"]),
                     "modal_score": f"{h_mode}-{a_mode}", "p_modal_score": _r(P[h_mode, a_mode]),
                     "confidence": "RESEARCH_LOW", "warnings": w, "eligibility": ELIGIBILITY,
                     "model_id": MODEL_ID, "simulation_count": sims})
        se = {k: _r(standard_error(o[k], sims), 7) for k in o}
        winner.append({**base, "market": "Q1_ML_3WAY", "settlement_rule_id": SETTLEMENT["Q1_ML_3WAY"],
                       "p_home_win": _r(o["home"]), "p_away_win": _r(o["away"]), "p_tie": _r(o["tie"]),
                       "fair_decimal_home": _r(D.fair_decimal(o["home"]), 4), "fair_decimal_away": _r(D.fair_decimal(o["away"]), 4),
                       "fair_decimal_tie": _r(D.fair_decimal(o["tie"]), 4),
                       "fair_american_home": D.fair_american(D.fair_decimal(o["home"])),
                       "fair_american_away": D.fair_american(D.fair_decimal(o["away"])),
                       "fair_american_tie": D.fair_american(D.fair_decimal(o["tie"])),
                       "mc_se_home": se["home"], "mc_se_away": se["away"], "mc_se_tie": se["tie"],
                       "eligibility": ELIGIBILITY})
        fd_h, fd_a = D.fair_decimal(o["home"], o["tie"]), D.fair_decimal(o["away"], o["tie"])
        winner.append({**base, "market": "Q1_ML_2WAY_TIE_PUSH", "settlement_rule_id": SETTLEMENT["Q1_ML_2WAY_TIE_PUSH"],
                       "p_home_win": _r(o["home"]), "p_away_win": _r(o["away"]), "p_tie": _r(o["tie"]),
                       "fair_decimal_home": _r(fd_h, 4), "fair_decimal_away": _r(fd_a, 4), "fair_decimal_tie": None,
                       "fair_american_home": D.fair_american(fd_h), "fair_american_away": D.fair_american(fd_a),
                       "fair_american_tie": None, "mc_se_home": se["home"], "mc_se_away": se["away"], "mc_se_tie": se["tie"],
                       "eligibility": ELIGIBILITY})
        for line in D.SPREAD_GRID:
            sp = D.spread_probs(P, line)
            for side, team, point, pw, pl in (("HOME", g.home_team, line, sp["win"], sp["loss"]),
                                               ("AWAY", g.away_team, -line, sp["loss"], sp["win"])):
                fd = D.fair_decimal(pw, sp["push"])
                ats.append({**base, "market": "Q1_SPREAD", "settlement_rule_id": SETTLEMENT["Q1_SPREAD"], "side": side,
                            "team": team, "point": point, "p_win": _r(pw), "p_push": _r(sp["push"]), "p_loss": _r(pl),
                            "fair_decimal": _r(fd, 4), "fair_american": D.fair_american(fd),
                            "confidence": "RESEARCH_LOW", "warnings": w, "eligibility": ELIGIBILITY})
        for line in D.TOTAL_GRID:
            tp = D.total_probs(P, line)
            for side, pw, pl in (("OVER", tp["over"], tp["under"]), ("UNDER", tp["under"], tp["over"])):
                fd = D.fair_decimal(pw, tp["push"])
                total.append({**base, "market": "Q1_TOTAL", "settlement_rule_id": SETTLEMENT["Q1_TOTAL"], "side": side,
                              "point": line, "p_win": _r(pw), "p_push": _r(tp["push"]), "p_loss": _r(pl),
                              "fair_decimal": _r(fd, 4), "fair_american": D.fair_american(fd),
                              "confidence": "RESEARCH_LOW", "warnings": w, "eligibility": ELIGIBILITY})
        dq_games.append({"game_id": g.game_id, "home_team": g.home_team, "away_team": g.away_team,
                         "kickoff_utc": g.kickoff_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                         "kickoff_sources": {"schedule": str(g.schedule_kickoff_utc), "espn": str(g.espn_kickoff_utc)},
                         "home_prior_games": int(f.home_prior_games), "away_prior_games": int(f.away_prior_games),
                         "home_last_game_utc": str(f.home_last_game_utc), "away_last_game_utc": str(f.away_last_game_utc),
                         "home_rest_days": _r(f.home_rest_days, 2), "away_rest_days": _r(f.away_rest_days, 2),
                         "pmf_sum": _r(P.sum(), 12), "mc_se_tie": se["tie"], "warnings": warnings})
        log(f"{g.game_id}: home {o['home']:.3f} away {o['away']:.3f} tie {o['tie']:.3f}")

    gen = frozen_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if pd.Timestamp(gen) >= first_kick:
        raise ValueError(f"Forecast freeze {gen} reached first kickoff {first_kick} during the build; refused")
    run_basis = json.dumps({"model": MODEL_ID, "cfg": asdict(cfg), "inputs": data["input_hashes"], "code": code_sha256(), "season": season,
                            "week": week, "games": list(slate.game_id), "sims": sims, "frozen_at": gen}, sort_keys=True)
    run_id = hashlib.sha256(run_basis.encode()).hexdigest()[:16]
    vs = validation_summary or {}
    manifest = {
        "schema_version": "0.3.0", "run_id": run_id, "season": season, "week": week,
        "slate_dates_utc": sorted({k[:10] for k in (r["kickoff_utc"] for r in full)}),
        "model_id": MODEL_ID, "model_version": MODEL_FAMILY_VERSION, "package_version": __version__,
        "feature_version": pregame.FEATURE_VERSION, "code_sha256": code_sha256(), "generated_at_utc": gen,
        "data_cutoff_utc": data_cutoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "training_games": int(len(train)), "training_drives": params.n_drives,
        "market_blind": True, "sportsbook_inputs": "NONE", "mode": MODE, "eligible_for_wager": False,
        "simulation_count": sims, "seed": cfg.base_seed, "seed_scheme": "SeedSequence([seed, crc32(game_id)]) / PCG64",
        "expected_game_ids": list(slate.game_id), "expected_game_count": int(len(slate)), "priced_game_count": len(full),
        "validation_status": "RESEARCH_VALIDATED_WALK_FORWARD_2018_2025_HOLDOUT_2026_SEALED",
        "model_eligibility": ELIGIBILITY, "config": asdict(cfg), "tie_calibration_applied": False,
        "tie_calibration_note": "Validation-fitted tie scale degraded TEST log loss for M2; not applied.",
        "validation_reference": {s: vs.get("by_split", {}).get(s, {}).get("M2") for s in ("VALIDATION", "TEST")},
        "line_grids": {"spread_home": D.SPREAD_GRID, "total": D.TOTAL_GRID},
        "settlement_rules": SETTLEMENT, "inputs": data["input_hashes"],
        "probability_units": "0-1", "probability_decimals": 9, "mass_sum_tolerance": 1e-6, "odds_units": "decimal (push-aware) and american, fair = no margin",
        "files": REQUIRED,
    }
    gap_days = (first_kick - data_cutoff).total_seconds() / 86400
    stale = [f"STALE_TRAINING_DATA: last completed game {gap_days:.1f} days before slate kickoff; "
             "results in between are not in the cached history."] if gap_days > 10 else []
    dq = {"schema_version": "0.3.0", "run_id": run_id, "mode": MODE,
          "coverage": {"expected_games": int(len(slate)), "priced_games": len(full)},
          "training_data_gap_days": round(gap_days, 2),
          "blocking_flags": [] if len(full) == len(slate) else ["INCOMPLETE_SLATE"],
          "global_warnings": stale + [
              "RESEARCH_ONLY: model not approved for paper or live use.",
              "Tie probability is calibrated on average (TEST 21.8% predicted vs 21.8% observed) but has weak game-level discrimination.",
              "TEST totals: M2 over-probabilities at 7.5/9.5 ran ~2.5pp above observed frequencies.",
              "No historical Q1 market prices exist in this project; no profitability or CLV claim is possible.",
          ],
          "convergence_state": {"simulation_count": sims, "max_mc_se_tie": max(g["mc_se_tie"] for g in dq_games),
                                "reference_check": "data/processed/model/convergence.json: M2 500k within 4 SE of 4M reference"},
          "calibration_state": {"walk_forward": "2018-2025 (VALIDATION 2018-21, TEST 2022-25); 2026 holdout sealed",
                                "tie_calibration_applied": False,
                                "test_m2": vs.get("by_split", {}).get("TEST", {}).get("M2")},
          "games": dq_games}
    winner_df = pd.DataFrame(winner)
    for c in ("fair_american_home", "fair_american_away", "fair_american_tie"):
        winner_df[c] = winner_df[c].astype("Int64")
    return {"FULL_SLATE_BOARD.csv": pd.DataFrame(full), "WINNER_BOARD.csv": winner_df,
            "ATS_BOARD.csv": pd.DataFrame(ats), "TOTAL_BOARD.csv": pd.DataFrame(total),
            "MODEL_MANIFEST.json": manifest, "DATA_QUALITY_REPORT.json": dq}


def serialize(boards: dict) -> dict[str, bytes]:
    out = {}
    for name in REQUIRED[:6]:
        obj = boards[name]
        if name.endswith(".csv"):
            out[name] = obj.to_csv(index=False, lineterminator="\n").encode("utf-8")
        else:
            out[name] = (json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n").encode("utf-8")
    out["SHA256SUMS.txt"] = "".join(f"{hashlib.sha256(out[n]).hexdigest()}  {n}\n" for n in REQUIRED[:6]).encode()
    return out


def write_zip(files: dict[str, bytes], path: Path, frozen_at: str) -> Path:
    if sorted(files) != sorted(REQUIRED):
        raise ValueError("Handoff must contain exactly the seven required files")
    ts = datetime.strptime(frozen_at, "%Y-%m-%dT%H:%M:%SZ")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name in REQUIRED:
            info = zipfile.ZipInfo(name, date_time=(ts.year, ts.month, ts.day, ts.hour, ts.minute, ts.second))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o644 << 16
            z.writestr(info, files[name], compresslevel=9)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as f:
        f.write(buf.getvalue())
    return path
