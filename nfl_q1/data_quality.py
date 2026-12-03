"""Coverage accounting and the historical data-quality report."""
from __future__ import annotations

import pandas as pd

INCLUDED = ("RECONCILED", "RECONCILED_EVENT_SUM_DIFF")
EXPECTED_REG_GAMES = {s: (256 if s <= 2020 else 272) for s in range(2016, 2030)}


def coverage_by_season(coverage: pd.DataFrame) -> list[dict]:
    rows = []
    for season, c in coverage.groupby("season"):
        counts = c["status"].value_counts().to_dict()
        rows.append({"season": int(season), "league_format_games": EXPECTED_REG_GAMES.get(int(season)),
                     "scheduled_reg_games": int(len(c)),
                     "included": int(c["status"].isin(INCLUDED).sum()),
                     "status_counts": {k: int(v) for k, v in sorted(counts.items())}})
    return rows


def tie_frequency(master: pd.DataFrame) -> list[dict]:
    rows = []
    for season, m in master.groupby("season"):
        rows.append({"season": int(season), "games": int(len(m)), "q1_ties": int(m.q1_tie.sum()),
                     "q1_tie_rate": round(float(m.q1_tie.mean()), 4),
                     "scoreless_ties": int(m.q1_scoreless.sum()),
                     "home_lead_rate": round(float((m.q1_winner == "HOME").mean()), 4),
                     "away_lead_rate": round(float((m.q1_winner == "AWAY").mean()), 4)})
    return rows


def build_report(*, coverage: pd.DataFrame, master: pd.DataFrame, dedupe: dict, drive_stats: dict,
                 leakage_rows: int, kickoff_flags: list, final_score_flags: list, unknown_teams: list,
                 generated_at_utc: str, seasons: list[int], espn_unmatched: list | None = None) -> dict:
    statuses = coverage["status"].value_counts().to_dict()
    discrepancies = coverage[~coverage["status"].isin(INCLUDED)]
    played_not_included = discrepancies[~discrepancies["status"].isin(["NOT_YET_PLAYED"])]
    valid_played = coverage[~coverage["status"].isin(["NOT_YET_PLAYED", "CANCELED_OR_UNPLAYED"])]
    reconciled = int(coverage["status"].isin(INCLUDED).sum())
    blocking = []
    if dedupe["conflicting_duplicate_games"]:
        blocking.append("CONFLICTING_DUPLICATE_PLAYS")
    if leakage_rows:
        blocking.append("FEATURE_LEAKAGE")
    if unknown_teams:
        blocking.append("UNKNOWN_TEAM_ABBREVIATION")
    if (coverage["status"] == "DISCREPANCY_PBP_VS_BOX").any():
        blocking.append("Q1_SCORE_DISCREPANCIES_PRESENT")
    return {
        "schema_version": "0.2.0", "generated_at_utc": generated_at_utc, "seasons_requested": seasons,
        "scope": "Regular season only; preseason/postseason excluded by design.",
        "validation_status": "PASS" if not blocking else "REVIEW",
        "blocking_flags": blocking,
        "reconciliation": {
            "method": "Q1 end-state from nflverse pbp must equal ESPN Q1 linescore; pbp event sum is a second internal check.",
            "scheduled_reg_games": int(len(coverage)), "valid_played_games": int(len(valid_played)),
            "reconciled_games": reconciled,
            "reconciled_rate_of_valid_played": round(reconciled / len(valid_played), 6) if len(valid_played) else None,
            "status_counts": {k: int(v) for k, v in sorted(statuses.items())},
            "event_sum_differences": int((coverage["status"] == "RECONCILED_EVENT_SUM_DIFF").sum()),
        },
        "every_unincluded_game": played_not_included[["game_id", "season", "week", "status", "detail"]].to_dict("records"),
        "not_yet_played_games": int((coverage["status"] == "NOT_YET_PLAYED").sum()),
        "coverage_by_season": coverage_by_season(coverage),
        "q1_tie_frequency_by_season": tie_frequency(master),
        "duplicates": dedupe,
        "drives": drive_stats,
        "kickoff_cross_check": {"source": "ESPN UTC kickoff vs nfldata Eastern gameday/gametime converted to UTC",
                                "kickoff_utc_rule": "earliest of the two (conservative prediction cutoff)",
                                "included_games_differing_over_15_min": len(kickoff_flags), "games": kickoff_flags},
        "box_score_events_not_in_schedule": {
            "note": "ESPN regular-season events with no nfldata schedule row (e.g. canceled or relisted games). "
                    "Not included; listed for explicit accounting.",
            "events": espn_unmatched or []},
        "final_score_cross_check_mismatches": final_score_flags,
        "unknown_team_abbreviations": unknown_teams,
        "leakage": {"pregame_feature_rows_with_inputs_at_or_after_cutoff": leakage_rows,
                    "rule": "features use shift(1) of team history ordered by kickoff_utc; 2026 is HOLDOUT."},
        "known_limitations": [
            "ESPN scoreboard is an unofficial endpoint; it is independent of nflverse pbp but not an official NFL record.",
            "result_available_utc is not recorded by either source and is left null rather than estimated.",
            "ATS records are not produced: no genuine historical Q1 spreads are in this dataset.",
            "nfldata games.csv full-game market lines are excluded (market-blind; never a Q1 proxy).",
            "2026 is a partial season and is held out from training/tuning.",
        ],
    }
