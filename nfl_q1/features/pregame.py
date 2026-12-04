"""Point-in-time pregame features (feature_version pit-1).

For each target game and cutoff, team statistics use only team-games with kickoff strictly before
the cutoff, exponentially time-decayed (half-life in days). In walk-forward validation the cutoff is
the first kickoff of the target game's season-week (games earlier in the same week are not used).
Rates are Bayesian (gamma-Poisson) multiplicative strengths relative to venue-specific league rates:
    strength = (kappa + sum w*y) / (kappa + sum w*mu_venue)      prior mean 1
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FEATURE_VERSION = "pit-1"
STATS = {"td": "touchdowns", "fg": "field_goals"}


def week_cutoffs(games: pd.DataFrame) -> pd.Series:
    """Cutoff per game = earliest kickoff in its season-week."""
    return games.groupby(["season", "week"])["kickoff_utc"].transform("min")


def _decay(ages_days: np.ndarray, half_life: float) -> np.ndarray:
    return np.power(0.5, ages_days / half_life)


def league_rates(comp: pd.DataFrame, cutoff: pd.Timestamp, half_life: float) -> dict:
    prior = comp[comp.kickoff_utc < cutoff]
    if prior.empty:
        raise ValueError(f"No history before {cutoff}")
    w = _decay((cutoff - prior.kickoff_utc).dt.total_seconds().values / 86400, half_life)
    out = {}
    for venue, mask in (("home", prior.is_home.values), ("away", ~prior.is_home.values)):
        for key, col in STATS.items():
            out[f"{key}_{venue}"] = float((w[mask] * prior[col].values[mask]).sum() / w[mask].sum())
    out["misc2"] = float((w * prior.two_point_misc.values).sum() / w.sum())
    out["n_team_games"] = int(len(prior))
    return out


def team_features(comp: pd.DataFrame, team: str, cutoff: pd.Timestamp, league: dict, half_life: float,
                  kappa: float, opponent_col: bool = False) -> dict:
    """Offensive strengths for `team` (or, with opponent_col, the strength it ALLOWS)."""
    col = "opponent" if opponent_col else "team"
    prior = comp[(comp[col] == team) & (comp.kickoff_utc < cutoff)]
    feats = {"prior_games": int(len(prior)),
             "last_game_utc": prior.kickoff_utc.max() if len(prior) else pd.NaT}
    if len(prior):
        w = _decay((cutoff - prior.kickoff_utc).dt.total_seconds().values / 86400, half_life)
        venue_home = prior.is_home.values if not opponent_col else ~prior.is_home.values
    for key, stat in STATS.items():
        if len(prior):
            mu = np.where(venue_home, league[f"{key}_home"], league[f"{key}_away"])
            obs = prior[stat].values
            feats[f"{key}_strength"] = float((kappa + (w * obs).sum()) / (kappa + (w * mu).sum()))
            feats[f"{key}_weight"] = float(w.sum())
        else:
            feats[f"{key}_strength"], feats[f"{key}_weight"] = 1.0, 0.0
    return feats


def with_opponents(comp: pd.DataFrame) -> pd.DataFrame:
    opp = comp[["game_id", "is_home", "team"]].assign(is_home=lambda d: ~d.is_home).rename(columns={"team": "opponent"})
    return comp.merge(opp, on=["game_id", "is_home"], how="left")


def build_pregame_table(comp: pd.DataFrame, targets: pd.DataFrame, half_life: float = 365.0,
                        kappa: float = 8.0) -> pd.DataFrame:
    """targets: game_id, season, week, kickoff_utc, home_team, away_team, cutoff_utc."""
    comp = with_opponents(comp) if "opponent" not in comp else comp
    rows, league_cache = [], {}
    for t in targets.itertuples():
        if t.cutoff_utc not in league_cache:
            league_cache[t.cutoff_utc] = league_rates(comp, t.cutoff_utc, half_life)
        lg = league_cache[t.cutoff_utc]
        row = {"game_id": t.game_id, "season": t.season, "week": t.week, "kickoff_utc": t.kickoff_utc,
               "home_team": t.home_team, "away_team": t.away_team, "feature_cutoff_utc": t.cutoff_utc,
               "feature_version": FEATURE_VERSION, "half_life_days": half_life, "kappa": kappa,
               **{f"league_{k}": v for k, v in lg.items()}}
        for side, team in (("home", t.home_team), ("away", t.away_team)):
            off = team_features(comp, team, t.cutoff_utc, lg, half_life, kappa)
            dfn = team_features(comp, team, t.cutoff_utc, lg, half_life, kappa, opponent_col=True)
            row[f"{side}_prior_games"] = off["prior_games"]
            row[f"{side}_last_game_utc"] = off["last_game_utc"]
            row[f"{side}_rest_days"] = ((t.kickoff_utc - off["last_game_utc"]).total_seconds() / 86400
                                        if pd.notna(off["last_game_utc"]) else np.nan)
            for key in STATS:
                row[f"{side}_off_{key}_strength"] = off[f"{key}_strength"]
                row[f"{side}_def_{key}_allowed_strength"] = dfn[f"{key}_strength"]
                row[f"{side}_{key}_weight"] = off[f"{key}_weight"]
        rows.append(row)
    out = pd.DataFrame(rows)
    latest = out[["home_last_game_utc", "away_last_game_utc"]].max(axis=1)
    if (latest.notna() & (latest >= out["feature_cutoff_utc"])).any():
        raise AssertionError("Leakage: a feature input is at or after its cutoff")
    return out
