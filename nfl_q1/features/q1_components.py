"""Per team-game Q1 scoring components rebuilt from cached play-by-play.

points = 6 * touchdowns + try_points + 3 * field_goals + 2 * two_point_misc
(two_point_misc = safeties + defensive conversion returns). Must equal reconciled Q1 points.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..data_sources.normalize import franchise
from .q1_scores import scoring_events


def components_from_pbp(pbp: pd.DataFrame) -> pd.DataFrame:
    ev = scoring_events(pbp[pbp["season_type"] == "REG"])
    ev = ev[(ev["qtr"] == 1) & (ev["side"] != "UNATTRIBUTED")]
    kind_map = {"touchdown": "touchdowns", "field_goal": "field_goals", "extra_point": "try_points",
                "two_point": "try_points", "safety": "two_point_misc", "defensive_two_point": "two_point_misc",
                "defensive_extra_point": "two_point_misc"}
    ev = ev.assign(bucket=ev["kind"].map(kind_map))
    counts = ev[ev.bucket != "try_points"].pivot_table(index=["game_id", "side"], columns="bucket", values="points",
                                                       aggfunc="count", fill_value=0)
    tries = ev[ev.bucket == "try_points"].groupby(["game_id", "side"])["points"].sum().rename("try_points")
    out = counts.join(tries, how="outer").fillna(0).astype(int).reset_index()
    for c in ("touchdowns", "field_goals", "two_point_misc", "try_points"):
        if c not in out:
            out[c] = 0
    return out


def build_components(master: pd.DataFrame, pbp_dir: Path) -> pd.DataFrame:
    parts = []
    for season in sorted(master["season"].unique()):
        pbp = pd.read_parquet(pbp_dir / f"play_by_play_{season}.parquet")
        parts.append(components_from_pbp(pbp))
    comp = pd.concat(parts, ignore_index=True)
    rows = []
    for side, team_col, pts_col in (("HOME", "home_team", "q1_home_points"), ("AWAY", "away_team", "q1_away_points")):
        base = master[["game_id", "season", "week", "kickoff_utc", "split", team_col, pts_col]].rename(
            columns={team_col: "team", pts_col: "q1_points"})
        base["is_home"] = side == "HOME"
        c = comp[comp.side == side].drop(columns="side")
        rows.append(base.merge(c, on="game_id", how="left"))
    out = pd.concat(rows, ignore_index=True)
    cols = ["touchdowns", "field_goals", "two_point_misc", "try_points"]
    out[cols] = out[cols].fillna(0).astype(int)
    out["component_points"] = 6 * out.touchdowns + out.try_points + 3 * out.field_goals + 2 * out.two_point_misc
    out["team"] = out["team"].map(franchise)
    return out.sort_values(["kickoff_utc", "game_id", "is_home"]).reset_index(drop=True)
