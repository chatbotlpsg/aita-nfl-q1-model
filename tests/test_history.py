"""Phase 2 tests: Q1 reconstruction, boundaries, ties, duplicates, normalization, coverage,
reconciliation and leakage. Synthetic fixtures only (no network)."""
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from nfl_q1.data_quality import coverage_by_season
from nfl_q1.data_sources.espn import parse_scoreboard
from nfl_q1.data_sources.normalize import UnknownTeamError, eastern_to_utc, franchise
from nfl_q1.features import q1_drives, q1_scores, team_profiles
from nfl_q1.history import classify_game

H, A = "LA", "OAK"  # raw nflverse-era codes to exercise normalization


def play(seq, qtr, home, away, desc="play", posteam=H, defteam=A, drive=1, **kw):
    base = {"game_id": "G1", "play_id": float(seq), "order_sequence": float(seq), "season": 2019,
            "season_type": "REG", "week": 1, "home_team": H, "away_team": A, "qtr": float(qtr),
            "time": "", "quarter_end": 0.0, "desc": desc, "play_type": "run", "posteam": posteam,
            "defteam": defteam, "touchdown": 0.0, "td_team": None, "extra_point_result": None,
            "two_point_conv_result": None, "defensive_two_point_conv": 0.0, "defensive_extra_point_conv": 0.0,
            "field_goal_result": None, "safety": 0.0, "sp": 0.0, "total_home_score": float(home),
            "total_away_score": float(away), "fixed_drive": float(drive), "fixed_drive_result": None,
            "drive_quarter_start": None, "drive_quarter_end": None, "drive_play_count": None,
            "drive_time_of_possession": None, "drive_start_transition": None, "drive_end_transition": None,
            "drive_start_yard_line": None, "drive_ended_with_score": None, "drive_game_clock_start": None,
            "drive_game_clock_end": None, "home_score": None, "away_score": None}
    base.update(kw)
    return base


def boundary_game():
    """Home TD on the final timed Q1 snap, untimed PAT still in Q1, then away drive that
    starts in Q1 and scores a field goal in Q2."""
    rows = [
        play(1, 1, 0, 0, drive=1),
        play(2, 1, 6, 0, "TOUCHDOWN", touchdown=1.0, td_team=H, sp=1.0, drive=1),
        play(3, 1, 7, 0, "extra point is GOOD", extra_point_result="good", sp=1.0, drive=1),
        play(4, 1, 7, 0, "kickoff", posteam=A, defteam=H, drive=2),
        play(5, 1, 7, 0, "END QUARTER 1", posteam=None, defteam=None, quarter_end=1.0, drive=2),
        play(6, 2, 7, 3, "field goal is GOOD", posteam=A, defteam=H, field_goal_result="made", sp=1.0, drive=2),
        play(7, 4, 7, 3, "END GAME", posteam=None, defteam=None, drive=2),
    ]
    return pd.DataFrame(rows)


class ReconstructionTests(unittest.TestCase):
    def test_quarter_boundary_and_untimed_try(self):
        r = q1_scores.reconstruct(boundary_game()).iloc[0]
        self.assertEqual((r.q1_home_end_state, r.q1_away_end_state), (7, 0))
        self.assertEqual((r.q1_home_event_sum, r.q1_away_event_sum), (7, 0))
        self.assertTrue(r.has_end_q1_row)

    def test_q2_points_not_credited_to_q1_drive(self):
        d, stats = q1_drives.drive_history(boundary_game())
        away = d[d.fixed_drive == 2].iloc[0]
        self.assertTrue(away.crossed_into_q2)
        self.assertEqual(away.q1_points_offense, 0)
        self.assertEqual(away.points_after_q1_offense, 3)
        self.assertEqual(stats["q2_points_on_q1_started_drives_excluded_from_q1"], 3)

    def test_scoreless_first_quarter(self):
        df = pd.DataFrame([play(1, 1, 0, 0), play(2, 1, 0, 0, "END QUARTER 1", quarter_end=1.0),
                           play(3, 2, 7, 0, touchdown=1.0, td_team=H), play(4, 4, 7, 0)])
        r = q1_scores.reconstruct(df).iloc[0]
        self.assertEqual((r.q1_home_end_state, r.q1_away_end_state, r.q1_scoring_events), (0, 0, 0))
        self.assertEqual(q1_scores.q1_outcome(0, 0), "TIE")

    def test_tie_and_outcomes(self):
        self.assertEqual(q1_scores.q1_outcome(7, 7), "TIE")
        self.assertEqual(q1_scores.q1_outcome(3, 0), "HOME")
        self.assertEqual(q1_scores.q1_outcome(0, 2), "AWAY")

    def test_defensive_td_and_safety_attribution(self):
        df = pd.DataFrame([
            play(1, 1, 0, 6, "INTERCEPTED ... TOUCHDOWN", touchdown=1.0, td_team=A, posteam=H, defteam=A),
            play(2, 1, 0, 7, "extra point is GOOD", extra_point_result="good", posteam=A, defteam=H),
            # muffed punt: receiving home team downed in own end zone -> punting team (posteam=A) scores
            play(3, 1, 0, 9, "punt ... MUFFS ... SAFETY", safety=1.0, posteam=A, defteam=H, play_type="punt"),
            play(4, 1, 2, 9, "sacked in End Zone, SAFETY", safety=1.0, posteam=A, defteam=H),
            play(5, 4, 2, 9)])
        r = q1_scores.reconstruct(df).iloc[0]
        self.assertEqual((r.q1_home_event_sum, r.q1_away_event_sum), (2, 9))
        self.assertEqual((r.q1_home_end_state, r.q1_away_end_state), (2, 9))
        self.assertEqual(r.q1_defensive_or_st_td, 1)

    def test_score_correction_detected(self):
        df = pd.DataFrame([play(1, 1, 6, 0), play(2, 1, 0, 0, "score corrected"), play(3, 4, 0, 0)])
        self.assertEqual(q1_scores.reconstruct(df).iloc[0].score_decrease_events, 1)


class DuplicateTests(unittest.TestCase):
    def test_exact_and_conflicting_duplicates(self):
        df = boundary_game()
        dup = pd.concat([df, df.iloc[[1]]], ignore_index=True)
        clean, info = q1_scores.dedupe_plays(dup)
        self.assertEqual((len(clean), info["exact_duplicates_dropped"]), (len(df), 1))
        conflict = df.iloc[[1]].assign(desc="different")
        _, info = q1_scores.dedupe_plays(pd.concat([df, conflict], ignore_index=True))
        self.assertEqual(info["conflicting_duplicate_games"], ["G1"])

    def test_team_games_rejects_duplicate_rows(self):
        m = _master([("G1", "2019-09-08T17:00:00Z", "LAR", "LV", 7, 0)])
        with self.assertRaises(ValueError):
            team_profiles.team_games(pd.concat([m, m]))


class NormalizationTests(unittest.TestCase):
    def test_franchise_aliases(self):
        for raw, code in (("LA", "LAR"), ("STL", "LAR"), ("OAK", "LV"), ("SD", "LAC"), ("WSH", "WAS"),
                          ("JAC", "JAX"), ("kc", "KC")):
            self.assertEqual(franchise(raw), code)
        for bad in ("XYZ", "", None):
            with self.assertRaises(UnknownTeamError):
                franchise(bad)

    def test_eastern_kickoff_dst(self):
        self.assertEqual(eastern_to_utc("2025-09-07", "13:00"), "2025-09-07T17:00:00Z")  # EDT
        self.assertEqual(eastern_to_utc("2025-12-07", "13:00"), "2025-12-07T18:00:00Z")  # EST

    def test_espn_parse(self):
        payload = {"events": [{"id": "1", "date": "2025-09-05T00:20Z", "competitions": [{
            "status": {"type": {"name": "STATUS_FINAL", "completed": True}},
            "competitors": [{"homeAway": "home", "team": {"abbreviation": "PHI"}, "score": "24",
                             "linescores": [{"value": 7.0}, {"value": 14.0}]},
                            {"homeAway": "away", "team": {"abbreviation": "DAL"}, "score": "20", "linescores": []}]}]}]}
        r = parse_scoreboard(payload)[0]
        self.assertEqual((r["espn_home_q1"], r["espn_away_q1"], r["espn_completed"]), (7.0, None, True))


class ReconciliationAndCoverageTests(unittest.TestCase):
    base = {"q1_home_end_state": 7, "q1_away_end_state": 3, "q1_home_event_sum": 7, "q1_away_event_sum": 3,
            "q1_unattributed_event_sum": 0, "espn_home_q1": 7, "espn_away_q1": 3}

    def test_reconcile_statuses(self):
        self.assertEqual(q1_scores.reconcile(self.base), "RECONCILED")
        self.assertEqual(q1_scores.reconcile({**self.base, "espn_home_q1": 0}), "DISCREPANCY_PBP_VS_BOX")
        self.assertEqual(q1_scores.reconcile({**self.base, "q1_home_event_sum": 9}), "RECONCILED_EVENT_SUM_DIFF")
        self.assertEqual(q1_scores.reconcile({**self.base, "espn_away_q1": None}), "UNVERIFIED_NO_BOX_SCORE")
        self.assertEqual(q1_scores.reconcile({**self.base, "q1_home_end_state": None}), "MISSING_PBP_Q1")

    def test_invalid_and_incomplete_games(self):
        now = datetime(2026, 12, 3, tzinfo=timezone.utc)
        g = pd.Series({**self.base, "home_score": 20, "pbp_plays": 150, "pbp_max_qtr": 4, "espn_match": "espn_id",
                       "espn_completed": True, "schedule_kickoff_utc": pd.Timestamp("2026-11-01T18:00Z")})
        self.assertEqual(classify_game(g, now)[0], "RECONCILED")
        canceled = g.copy(); canceled["home_score"] = float("nan")
        self.assertEqual(classify_game(canceled, now)[0], "CANCELED_OR_UNPLAYED")
        fut = g.copy(); fut["home_score"] = float("nan"); fut["schedule_kickoff_utc"] = pd.Timestamp("2026-12-07T18:00Z")
        self.assertEqual(classify_game(fut, now)[0], "NOT_YET_PLAYED")
        inc = g.copy(); inc["pbp_max_qtr"] = 2
        self.assertEqual(classify_game(inc, now)[0], "INCOMPLETE_PBP")
        nopbp = g.copy(); nopbp["pbp_plays"] = float("nan")
        self.assertEqual(classify_game(nopbp, now)[0], "NO_PBP")
        notfinal = g.copy(); notfinal["espn_completed"] = False
        self.assertEqual(classify_game(notfinal, now)[0], "BOX_SCORE_NOT_FINAL")

    def test_coverage_accounting(self):
        ledger = pd.DataFrame({"season": [2022] * 3, "status": ["RECONCILED", "RECONCILED", "NOT_YET_PLAYED"]})
        c = coverage_by_season(ledger)[0]
        self.assertEqual((c["scheduled_reg_games"], c["included"], c["league_format_games"]), (3, 2, 272))
        self.assertEqual(sum(c["status_counts"].values()), c["scheduled_reg_games"])


def _master(rows):
    df = pd.DataFrame(rows, columns=["game_id", "kickoff_utc", "home_team", "away_team", "q1_home_points", "q1_away_points"])
    df["kickoff_utc"] = pd.to_datetime(df["kickoff_utc"], utc=True)
    df["season"], df["week"], df["split"] = 2025, 1, "TRAIN_2016_2025"
    return df


class LeakageTests(unittest.TestCase):
    rows = [("G1", "2025-09-07T17:00:00Z", "KC", "BUF", 7, 0), ("G2", "2025-09-14T17:00:00Z", "BUF", "KC", 3, 3),
            ("G3", "2025-09-21T17:00:00Z", "KC", "MIA", 0, 10), ("G4", "2025-09-28T17:00:00Z", "MIA", "KC", 0, 14)]

    def features(self, rows):
        f = team_profiles.pregame_features(team_profiles.team_games(_master(rows)), window=8)
        return f[f.team == "KC"].set_index("game_id")

    def test_features_use_only_prior_games(self):
        f = self.features(self.rows)
        self.assertTrue(pd.isna(f.loc["G1", "prior8_q1_points_for_mean"]))
        self.assertEqual(f.loc["G2", "prior8_q1_points_for_mean"], 7)
        self.assertAlmostEqual(f.loc["G4", "prior8_q1_points_for_mean"], (7 + 3 + 0) / 3)
        self.assertEqual(team_profiles.leakage_violations(f.reset_index()), 0)

    def test_target_result_does_not_change_its_features(self):
        changed = [r if r[0] != "G3" else ("G3", r[1], "KC", "MIA", 35, 0) for r in self.rows]
        a, b = self.features(self.rows), self.features(changed)
        pd.testing.assert_series_equal(a.loc["G3"], b.loc["G3"])   # own features unchanged
        self.assertNotEqual(a.loc["G4", "prior8_q1_points_for_mean"], b.loc["G4", "prior8_q1_points_for_mean"])

    def test_violation_detected_and_duplicate_kickoff_rejected(self):
        f = self.features(self.rows).reset_index()
        f.loc[1, "prior_window_last_kickoff_utc"] = f.loc[1, "feature_cutoff_utc"]
        self.assertEqual(team_profiles.leakage_violations(f), 1)
        same = [self.rows[0], ("G2", self.rows[0][1], "KC", "NYJ", 0, 0)]
        with self.assertRaises(ValueError):
            self.features(same)


PROCESSED = Path("data/processed/history/nfl_q1_data_quality_report.json")


@unittest.skipUnless(PROCESSED.exists(), "historical build not present (run: python -m nfl_q1 history build)")
class HistoricalCoverageTests(unittest.TestCase):
    """Measured coverage of the locally built dataset (skipped in CI where data is not committed)."""

    def test_measured_coverage(self):
        r = json.loads(PROCESSED.read_text())
        rec = r["reconciliation"]
        self.assertEqual(rec["reconciled_games"], rec["valid_played_games"])
        self.assertEqual(rec["status_counts"].get("DISCREPANCY_PBP_VS_BOX", 0), 0)
        by = {c["season"]: c for c in r["coverage_by_season"]}
        for s in range(2016, 2026):
            expected = by[s]["league_format_games"] - (1 if s == 2022 else 0)  # 2022 BUF@CIN canceled
            self.assertEqual(by[s]["included"], expected, s)
        events = {e["espn_status"] for e in r["box_score_events_not_in_schedule"]["events"]}
        self.assertTrue(events <= {"STATUS_CANCELED", "STATUS_POSTPONED"})


if __name__ == "__main__":
    unittest.main()
