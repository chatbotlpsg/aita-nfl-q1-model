"""First-quarter score reconstruction from play-by-play, with two internal methods.

Method A (end state): running score (total_home_score / total_away_score, recorded AFTER each
play) on the last row with qtr == 1 in order_sequence order. Untimed downs and tries that follow
a quarter-ending score keep qtr == 1 in nflverse, so they are included; anything labelled qtr 2
is not, even if its drive started in Q1.

Method B (event sum): sum of scoring events on qtr == 1 rows (TD 6 to td_team, PAT 1, two-point
2 to posteam, field goal 3 to posteam, safety 2 and defensive conversion returns 2 to defteam).

Neither method is the arbiter: published scores require Method A to agree with an independent
box score (see reconcile()).
"""
from __future__ import annotations

import pandas as pd

KEY = ["game_id", "play_id"]


def dedupe_plays(pbp: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Drop exact duplicate plays; report conflicting duplicates (same key, different content)."""
    exact = pbp.duplicated(keep="first")
    clean = pbp[~exact]
    conflict_mask = clean.duplicated(KEY, keep=False)
    conflicts = sorted(clean.loc[conflict_mask, "game_id"].unique().tolist())
    return clean, {"exact_duplicates_dropped": int(exact.sum()), "conflicting_duplicate_games": conflicts}


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").fillna(0)


def scoring_events(pbp: pd.DataFrame) -> pd.DataFrame:
    rules = [
        (_num(pbp["touchdown"]) == 1, "td_team", 6, "touchdown"),
        (pbp["extra_point_result"] == "good", "posteam", 1, "extra_point"),
        (pbp["two_point_conv_result"] == "success", "posteam", 2, "two_point"),
        (_num(pbp["defensive_two_point_conv"]) == 1, "defteam", 2, "defensive_two_point"),
        (_num(pbp["defensive_extra_point_conv"]) == 1, "defteam", 2, "defensive_extra_point"),
        (pbp["field_goal_result"] == "made", "posteam", 3, "field_goal"),
        (_num(pbp["safety"]) == 1, "safety_team", 2, "safety"),
    ]
    # Safety beneficiary is not always defteam (e.g. receiving team downed in its own end zone after a
    # muffed punt: the kicking team, i.e. posteam, scores). Credit the side whose running score rose by 2
    # on that play; fall back to defteam if neither did.
    pbp = pbp.sort_values(["game_id", "order_sequence"]).copy()
    gg = pbp.groupby("game_id", sort=False)
    dh = pbp["total_home_score"] - gg["total_home_score"].shift(1).fillna(0)
    da = pbp["total_away_score"] - gg["total_away_score"].shift(1).fillna(0)
    pbp["safety_team"] = pbp["defteam"]
    pbp.loc[dh == 2, "safety_team"] = pbp["home_team"]
    pbp.loc[da == 2, "safety_team"] = pbp["away_team"]
    rules = [(m.reindex(pbp.index) if hasattr(m, "reindex") else m, c, p, k) for m, c, p, k in rules]
    parts = []
    for mask, team_col, pts, kind in rules:
        sub = pbp.loc[mask, ["game_id", "order_sequence", "qtr", "home_team", "away_team", "fixed_drive", "posteam"]]
        sub = sub.assign(team=pbp.loc[mask, team_col])
        parts.append(sub.assign(points=pts, kind=kind)[["game_id", "order_sequence", "qtr", "home_team", "away_team",
                                                         "fixed_drive", "posteam", "team", "points", "kind"]])
    ev = pd.concat(parts, ignore_index=True)
    ev["side"] = "UNATTRIBUTED"
    ev.loc[ev["team"] == ev["home_team"], "side"] = "HOME"
    ev.loc[ev["team"] == ev["away_team"], "side"] = "AWAY"
    return ev.sort_values(["game_id", "order_sequence"]).reset_index(drop=True)


def reconstruct(pbp: pd.DataFrame) -> pd.DataFrame:
    """One row per game_id with both Q1 methods and integrity diagnostics."""
    p = pbp.sort_values(["game_id", "order_sequence"])
    g = p.groupby("game_id", sort=False)
    out = pd.DataFrame({
        "pbp_home_team": g["home_team"].first(), "pbp_away_team": g["away_team"].first(),
        "pbp_plays": g.size(), "pbp_max_qtr": g["qtr"].max(),
        "pbp_final_home": g["total_home_score"].last(), "pbp_final_away": g["total_away_score"].last(),
    })
    q1 = p[p["qtr"] == 1]
    last_q1 = q1.groupby("game_id", sort=False).tail(1).set_index("game_id")
    out["pbp_q1_plays"] = q1.groupby("game_id").size()
    out["q1_home_end_state"] = last_q1["total_home_score"]
    out["q1_away_end_state"] = last_q1["total_away_score"]
    end_rows = q1[q1["desc"].astype("string").str.startswith("END QUARTER 1", na=False)]
    out["has_end_q1_row"] = out.index.isin(end_rows["game_id"])

    # Score corrections: any decrease in the running score within a game.
    dec = (g["total_home_score"].diff() < 0) | (g["total_away_score"].diff() < 0)
    out["score_decrease_events"] = dec.groupby(p["game_id"]).sum()

    ev = scoring_events(p)
    ev_q1 = ev[ev["qtr"] == 1]
    sums = ev_q1.pivot_table(index="game_id", columns="side", values="points", aggfunc="sum", fill_value=0)
    for side in ("HOME", "AWAY", "UNATTRIBUTED"):
        out[f"q1_{side.lower()}_event_sum"] = sums[side] if side in sums else 0
    out[["q1_home_event_sum", "q1_away_event_sum", "q1_unattributed_event_sum"]] = (
        out[["q1_home_event_sum", "q1_away_event_sum", "q1_unattributed_event_sum"]].fillna(0))
    out["q1_scoring_events"] = ev_q1.groupby("game_id").size()
    out["q1_scoring_events"] = out["q1_scoring_events"].fillna(0).astype(int)
    out["q1_defensive_or_st_td"] = (ev_q1[(ev_q1["kind"] == "touchdown") & (ev_q1["team"] != ev_q1["posteam"])]
                                    .groupby("game_id").size())
    out["q1_defensive_or_st_td"] = out["q1_defensive_or_st_td"].fillna(0).astype(int)
    return out.reset_index()


def reconcile(row) -> str:
    """Status for one game. Only RECONCILED* games get published Q1 points."""
    def val(x):
        return None if pd.isna(x) else int(x)
    a = (val(row.get("q1_home_end_state")), val(row.get("q1_away_end_state")))
    b = (val(row.get("q1_home_event_sum")), val(row.get("q1_away_event_sum")))
    e = (val(row.get("espn_home_q1")), val(row.get("espn_away_q1")))
    if None in a:
        return "MISSING_PBP_Q1"
    if None in e:
        return "UNVERIFIED_NO_BOX_SCORE"
    if a != e:
        return "DISCREPANCY_PBP_VS_BOX"
    if b != a or (val(row.get("q1_unattributed_event_sum", 0)) or 0):
        return "RECONCILED_EVENT_SUM_DIFF"
    return "RECONCILED"


def q1_outcome(home: int, away: int) -> str:
    return "HOME" if home > away else "AWAY" if away > home else "TIE"
