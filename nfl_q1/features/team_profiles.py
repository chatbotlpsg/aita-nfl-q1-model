"""Team-game rows, descriptive 32-team profiles, league distributions and leakage-safe features.

Descriptive profiles summarize completed history and are NOT pregame features. Pregame features
come only from pregame_features(), which uses games strictly before each target kickoff.
Two team rows from one game are correlated observations of one independent event.
"""
from __future__ import annotations

import pandas as pd

TRAIN_SCOPE = "ALL_2016_2025"


def team_games(master: pd.DataFrame) -> pd.DataFrame:
    base = ["game_id", "season", "week", "kickoff_utc", "split"]
    home = master[base].assign(team=master["home_team"], opponent=master["away_team"], is_home=True,
                               q1_points_for=master["q1_home_points"], q1_points_against=master["q1_away_points"])
    away = master[base].assign(team=master["away_team"], opponent=master["home_team"], is_home=False,
                               q1_points_for=master["q1_away_points"], q1_points_against=master["q1_home_points"])
    tg = pd.concat([home, away], ignore_index=True)
    tg["q1_margin"] = tg["q1_points_for"] - tg["q1_points_against"]
    tg["q1_result"] = tg["q1_margin"].map(lambda m: "W" if m > 0 else "L" if m < 0 else "T")
    tg["q1_scoreless_for"] = tg["q1_points_for"] == 0
    if tg.duplicated(["game_id", "team"]).any():
        raise ValueError("Duplicate team-game rows")
    return tg.sort_values(["team", "kickoff_utc", "game_id"]).reset_index(drop=True)


def _profile(df: pd.DataFrame) -> dict:
    n = len(df)
    return {"games": n,
            "q1_points_for_mean": df.q1_points_for.mean(), "q1_points_against_mean": df.q1_points_against.mean(),
            "q1_margin_mean": df.q1_margin.mean(),
            "q1_total_mean": (df.q1_points_for + df.q1_points_against).mean(),
            "q1_win_rate": (df.q1_result == "W").mean(), "q1_loss_rate": (df.q1_result == "L").mean(),
            "q1_tie_rate": (df.q1_result == "T").mean(), "q1_scoreless_for_rate": df.q1_scoreless_for.mean(),
            "q1_both_scoreless_rate": ((df.q1_points_for == 0) & (df.q1_points_against == 0)).mean(),
            "home_games": int(df.is_home.sum()),
            "home_q1_points_for_mean": df.loc[df.is_home, "q1_points_for"].mean(),
            "away_q1_points_for_mean": df.loc[~df.is_home, "q1_points_for"].mean()}


def scoring_profiles(tg: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for team, t in tg.groupby("team"):
        train = t[t.split == "TRAIN_2016_2025"]
        if len(train):
            rows.append({"team": team, "scope": TRAIN_SCOPE, **_profile(train)})
        for season, s in t.groupby("season"):
            rows.append({"team": team, "scope": str(season), **_profile(s)})
    out = pd.DataFrame(rows)
    num = out.select_dtypes("float").columns
    out[num] = out[num].round(4)
    return out


def league_distributions(master: pd.DataFrame) -> pd.DataFrame:
    m = master.assign(q1_total=master.q1_home_points + master.q1_away_points,
                      q1_margin=master.q1_home_points - master.q1_away_points,
                      score_pair=master.q1_home_points.astype(int).astype(str) + "-" + master.q1_away_points.astype(int).astype(str))
    scopes = [(TRAIN_SCOPE, m[m.split == "TRAIN_2016_2025"])] + [(str(s), x) for s, x in m.groupby("season")]
    rows = []
    for scope, df in scopes:
        n = len(df)
        if not n:
            continue
        summary = {"games": n, "home_points_mean": df.q1_home_points.mean(), "away_points_mean": df.q1_away_points.mean(),
                   "total_mean": df.q1_total.mean(), "home_lead_rate": (df.q1_margin > 0).mean(),
                   "away_lead_rate": (df.q1_margin < 0).mean(), "tie_rate": (df.q1_margin == 0).mean(),
                   "scoreless_tie_rate": (df.q1_total == 0).mean(), "nonzero_tie_rate": ((df.q1_margin == 0) & (df.q1_total > 0)).mean()}
        for k, v in summary.items():
            rows.append({"scope": scope, "distribution": "summary", "value": k, "games": n, "share": round(float(v), 6)})
        for dist in ("q1_total", "q1_margin", "score_pair"):
            vc = df[dist].value_counts()
            for value, count in vc.items():
                rows.append({"scope": scope, "distribution": dist, "value": str(value), "games": int(count),
                             "share": round(count / n, 6)})
    return pd.DataFrame(rows)


def pregame_features(tg: pd.DataFrame, window: int = 8) -> pd.DataFrame:
    """Rolling stats from each team's PRIOR games only (shift(1)); cutoff = target kickoff."""
    t = tg.sort_values(["team", "kickoff_utc", "game_id"]).copy()
    if (t.groupby("team")["kickoff_utc"].diff().dt.total_seconds() <= 0).any():
        raise ValueError("Non-increasing kickoff within a team; cannot order prior games")
    t["q1_win"] = (t.q1_result == "W").astype(float)
    t["q1_tie"] = (t.q1_result == "T").astype(float)
    g = t.groupby("team", group_keys=False)
    feats = {}
    for col in ("q1_points_for", "q1_points_against", "q1_win", "q1_tie"):
        feats[f"prior{window}_{col}_mean"] = g[col].apply(lambda s: s.shift(1).rolling(window, min_periods=1).mean())
    out = t[["game_id", "team", "kickoff_utc", "split"]].assign(**feats)
    out["prior_games_count"] = g.cumcount()
    out["prior_window_last_kickoff_utc"] = g["kickoff_utc"].shift(1)
    out["feature_cutoff_utc"] = out["kickoff_utc"]
    return out.reset_index(drop=True)


def leakage_violations(features: pd.DataFrame) -> int:
    """Rows whose newest input game is not strictly before the target kickoff."""
    last = features["prior_window_last_kickoff_utc"]
    return int((last.notna() & (last >= features["feature_cutoff_utc"])).sum())
