"""Drive history for drives with any first-quarter play.

Points are split by quarter: a drive that starts in Q1 and scores in Q2 contributes 0 Q1 points
(its score appears in points_after_q1).
"""
from __future__ import annotations

import pandas as pd

from .q1_scores import scoring_events


def drive_history(pbp: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    p = pbp[pbp["fixed_drive"].notna()].sort_values(["game_id", "order_sequence"])
    g = p.groupby(["game_id", "fixed_drive"], sort=False)
    d = pd.DataFrame({
        "posteam": g["posteam"].agg(lambda s: s.dropna().mode().iloc[0] if s.notna().any() else None),
        "first_qtr": g["qtr"].min(), "last_qtr": g["qtr"].max(),
        "first_order_sequence": g["order_sequence"].min(),
        "drive_quarter_start": g["drive_quarter_start"].first(), "drive_quarter_end": g["drive_quarter_end"].first(),
        "fixed_drive_result": g["fixed_drive_result"].first(), "drive_play_count": g["drive_play_count"].first(),
        "drive_time_of_possession": g["drive_time_of_possession"].first(),
        "drive_start_transition": g["drive_start_transition"].first(),
        "drive_end_transition": g["drive_end_transition"].first(),
        "drive_start_yard_line": g["drive_start_yard_line"].first(),
        "drive_game_clock_start": g["drive_game_clock_start"].first(),
        "drive_game_clock_end": g["drive_game_clock_end"].first(),
        "home_team_raw": g["home_team"].first(), "away_team_raw": g["away_team"].first(),
    }).reset_index()
    d = d[d["first_qtr"] == 1].copy()
    d["drive_number_in_game"] = d.groupby("game_id")["first_order_sequence"].rank(method="first").astype(int)
    d["is_opening_drive"] = d["drive_number_in_game"] == 1

    ev = scoring_events(pbp)
    ev = ev[ev["fixed_drive"].notna()]
    ev["for_posteam"] = ev["team"] == ev["posteam"]
    ev["in_q1"] = ev["qtr"] == 1
    ev = ev.assign(
        q1_points_offense=ev["points"].where(ev.in_q1 & ev.for_posteam, 0),
        q1_points_defense=ev["points"].where(ev.in_q1 & ~ev.for_posteam, 0),
        points_after_q1_offense=ev["points"].where(~ev.in_q1 & ev.for_posteam, 0),
        points_after_q1_defense=ev["points"].where(~ev.in_q1 & ~ev.for_posteam, 0))
    agg = ev.groupby(["game_id", "fixed_drive"])[["q1_points_offense", "q1_points_defense",
                                                  "points_after_q1_offense", "points_after_q1_defense"]].sum().reset_index()
    d = d.merge(agg, on=["game_id", "fixed_drive"], how="left")
    pts_cols = ["q1_points_offense", "q1_points_defense", "points_after_q1_offense", "points_after_q1_defense"]
    d[pts_cols] = d[pts_cols].fillna(0).astype(int)
    d["crossed_into_q2"] = d["last_qtr"] > 1
    stats = {"drives_with_q1_plays": int(len(d)),
             "drives_crossing_into_q2": int(d["crossed_into_q2"].sum()),
             "q2_points_on_q1_started_drives_excluded_from_q1": int(d["points_after_q1_offense"].sum()
                                                                     + d["points_after_q1_defense"].sum())}
    return d.drop(columns=["first_order_sequence"]), stats
