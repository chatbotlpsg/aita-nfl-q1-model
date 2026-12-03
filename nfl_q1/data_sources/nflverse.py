"""nflverse schedule and play-by-play acquisition (free, public GitHub releases).

Schemas inspected 2026-12-03: play_by_play_<season>.parquet (372 columns; total_home_score /
total_away_score are the running score AFTER each play; order_sequence is monotone within a game,
play_id is not) and nfldata games.csv (one row per scheduled game, includes ESPN event id).
games.csv also carries full-game market lines; they are deliberately NOT loaded (market-blind).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .cache import fetch_cached

PBP_URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet"
GAMES_URL = "https://github.com/nflverse/nfldata/raw/master/data/games.csv"

GAME_COLUMNS = ["game_id", "season", "game_type", "week", "gameday", "gametime", "away_team", "home_team",
                "away_score", "home_score", "location", "overtime", "espn", "old_game_id"]

PBP_COLUMNS = ["game_id", "play_id", "order_sequence", "season", "season_type", "week", "home_team",
               "away_team", "qtr", "time", "quarter_end", "desc", "play_type", "posteam", "defteam",
               "touchdown", "td_team", "extra_point_result", "two_point_conv_result",
               "defensive_two_point_conv", "defensive_extra_point_conv", "field_goal_result", "safety",
               "sp", "total_home_score", "total_away_score", "home_score", "away_score",
               "fixed_drive", "fixed_drive_result", "drive_quarter_start", "drive_quarter_end",
               "drive_play_count", "drive_time_of_possession", "drive_start_transition",
               "drive_end_transition", "drive_start_yard_line", "drive_ended_with_score",
               "drive_game_clock_start", "drive_game_clock_end"]


def load_games(cache_dir: Path, refresh: bool = False) -> tuple[pd.DataFrame, dict]:
    src = fetch_cached(GAMES_URL, cache_dir / "games.csv", refresh=refresh)
    df = pd.read_csv(cache_dir / "games.csv", usecols=GAME_COLUMNS, dtype={"espn": "string", "old_game_id": "string"})
    return df, {**src, "dataset": "nfldata_games", "rows": len(df)}


def load_pbp(season: int, cache_dir: Path, refresh: bool = False) -> tuple[pd.DataFrame, dict]:
    dest = cache_dir / "pbp" / f"play_by_play_{season}.parquet"
    src = fetch_cached(PBP_URL.format(season=season), dest, refresh=refresh)
    import pyarrow.parquet as pq
    available = set(pq.read_schema(dest).names)
    missing = [c for c in PBP_COLUMNS if c not in available]
    df = pd.read_parquet(dest, columns=[c for c in PBP_COLUMNS if c in available])
    for c in missing:
        df[c] = pd.NA
    return df, {**src, "dataset": f"nflverse_pbp_{season}", "rows": len(df), "missing_columns": missing}
