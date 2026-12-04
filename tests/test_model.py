"""Phase 3 tests: joint-PMF market consistency, sign convention, push handling, fair odds, M0/M1/M2,
seed reproducibility, no leakage, deterministic handoff ZIP and slate refusals. Synthetic fixtures only."""
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from nfl_q1.core import TEAMS
from nfl_q1.features import pregame
from nfl_q1.model import boards, distributions as D, m0_empirical, m1_bayes, m2_drives
from nfl_q1.model.simulate import game_rng, simulate_pmf

N = D.MAX_POINTS + 1
TDV = {6: 0.05, 7: 0.94, 8: 0.01}


def point_mass(h, a):
    P = np.zeros((N, N)); P[h, a] = 1.0
    return P


def mixed():
    P = np.zeros((N, N))
    for (h, a), p in {(0, 0): .1, (7, 0): .2, (0, 3): .15, (3, 3): .1, (7, 7): .1, (10, 7): .15, (14, 3): .2}.items():
        P[h, a] = p
    return P


class DistributionTests(unittest.TestCase):
    def test_outcomes_sum_to_one(self):
        o = D.outcome3(mixed())
        self.assertAlmostEqual(sum(o.values()), 1.0)
        self.assertAlmostEqual(o["tie"], 0.3)

    def test_spread_sign_convention_and_push(self):
        P = point_mass(7, 3)  # home wins by 4
        self.assertEqual(D.spread_probs(P, -3.5)["win"], 1.0)   # home -3.5 covers
        self.assertEqual(D.spread_probs(P, -4.5)["loss"], 1.0)  # home -4.5 fails
        self.assertEqual(D.spread_probs(P, -4)["push"], 1.0)    # integer line pushes
        self.assertEqual(D.spread_probs(P, +3.5)["win"], 1.0)

    def test_every_grid_line_partitions(self):
        P = mixed()
        for line in D.SPREAD_GRID:
            self.assertAlmostEqual(sum(D.spread_probs(P, line).values()), 1.0)
        for line in D.TOTAL_GRID:
            self.assertAlmostEqual(sum(D.total_probs(P, line).values()), 1.0)
        self.assertEqual(D.total_probs(point_mass(7, 3), 10)["push"], 1.0)

    def test_markets_from_same_pmf_are_consistent(self):
        P = mixed(); o = D.outcome3(P)
        self.assertAlmostEqual(D.spread_probs(P, -0.5)["win"], o["home"])
        self.assertAlmostEqual(D.spread_probs(P, 0)["push"], o["tie"])
        self.assertAlmostEqual(D.margin_pmf(P).sum(), 1.0)
        self.assertAlmostEqual(D.total_pmf(P).sum(), 1.0)

    def test_push_aware_fair_odds(self):
        self.assertAlmostEqual(D.fair_decimal(0.5), 2.0)
        self.assertAlmostEqual(D.fair_decimal(0.4, 0.2), 2.0)  # 2-way ML with tie refund: break-even 0.4/(0.8)
        self.assertEqual(D.fair_american(2.0), 100)
        self.assertEqual(D.fair_american(1.5), -200)
        self.assertIsNone(D.fair_decimal(0.0))


def synthetic_master(n_weeks=40, seed=1):
    rng = np.random.default_rng(seed)
    rows, start = [], pd.Timestamp("2018-09-09T17:00:00Z")
    for w in range(n_weeks):
        teams = rng.permutation(TEAMS)
        for i in range(0, 32, 2):
            rows.append({"game_id": f"S_{w}_{i}", "season": 2018 + w // 17, "week": w % 17 + 1,
                         "kickoff_utc": start + pd.Timedelta(days=7 * w, hours=i // 4),
                         "home_team": teams[i], "away_team": teams[i + 1],
                         "q1_home_points": int(rng.choice([0, 3, 7, 10])), "q1_away_points": int(rng.choice([0, 0, 3, 7]))})
    return pd.DataFrame(rows)


def comp_from_master(m):
    rows = []
    for g in m.itertuples():
        for home, team, pts in ((True, g.home_team, g.q1_home_points), (False, g.away_team, g.q1_away_points)):
            td, fg = divmod(pts, 7)
            rows.append({"game_id": g.game_id, "season": g.season, "week": g.week, "kickoff_utc": g.kickoff_utc,
                         "team": team, "is_home": home, "q1_points": pts, "touchdowns": td, "field_goals": fg // 3,
                         "two_point_misc": 0})
    return pd.DataFrame(rows)


def synthetic_drives(m, seed=2):
    rng = np.random.default_rng(seed)
    rows = []
    for g in m.itertuples():
        for k in range(4):
            home_off = k % 2 == 0
            cls = rng.choice(["TD", "FG", "NONE", "OPP_TD", "SAFETY"], p=[.2, .15, .63, .01, .01])
            rows.append({"game_id": g.game_id, "kickoff_utc": g.kickoff_utc, "home_team": g.home_team,
                         "away_team": g.away_team, "posteam": g.home_team if home_off else g.away_team,
                         "defteam": g.away_team if home_off else g.home_team, "home_offense": home_off,
                         "cls": cls, "duration": float(rng.integers(60, 360)),
                         "td_value": 7.0 if cls == "TD" else np.nan, "is_opening_drive": k == 0})
    return pd.DataFrame(rows)


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master = synthetic_master()
        cls.comp = pregame.with_opponents(comp_from_master(cls.master))
        cls.drives = synthetic_drives(cls.master)
        cls.cutoff = cls.master.kickoff_utc.iloc[-1] + pd.Timedelta(days=3)

    def target(self, home="KC", away="BUF"):
        return pd.DataFrame([{"game_id": "T1", "season": 2020, "week": 1, "kickoff_utc": self.cutoff,
                              "home_team": home, "away_team": away, "cutoff_utc": self.cutoff}])

    def test_m0_is_valid_pmf(self):
        P = m0_empirical.fit(self.master, self.cutoff)
        self.assertAlmostEqual(P.sum(), 1.0)
        self.assertTrue((P >= 0).all())

    def test_m1_exact_matches_monte_carlo(self):
        feat = pregame.build_pregame_table(self.comp, self.target()).iloc[0]
        exact = m1_bayes.joint(feat, TDV)
        mc = simulate_pmf(lambda n, r: m1_bayes.sample(feat, TDV, n, r), 200_000, game_rng(7, "T1"))
        for k in ("home", "away", "tie"):
            self.assertAlmostEqual(D.outcome3(exact)[k], D.outcome3(mc)[k], delta=0.006)

    def test_m2_probabilities_and_simulation(self):
        params = m2_drives.fit(self.drives, self.cutoff, ridge=16)
        p = params.drive_probs("KC", "BUF", True)
        self.assertAlmostEqual(p.sum(), 1.0)
        self.assertTrue((p > 0).all())
        h, a = m2_drives.simulate(params, "KC", "BUF", 20_000, game_rng(1, "T1"))
        scores = np.concatenate([h, a])
        self.assertFalse((scores == 1).any())  # 1 point is unreachable from TD/FG/safety events
        self.assertTrue((scores >= 0).all())
        self.assertGreater(D.outcome3(D.from_samples(h, a))["tie"], 0.05)

    def test_seed_reproducibility(self):
        params = m2_drives.fit(self.drives, self.cutoff, ridge=16)
        s = lambda n, r: m2_drives.simulate(params, "KC", "BUF", n, r)
        a = simulate_pmf(s, 30_000, game_rng(11, "G"))
        self.assertTrue(np.array_equal(a, simulate_pmf(s, 30_000, game_rng(11, "G"))))
        self.assertFalse(np.array_equal(a, simulate_pmf(s, 30_000, game_rng(11, "H"))))

    def test_future_results_do_not_change_predictions(self):
        """Perturbing every game at/after the cutoff must leave features, M0, M1 and M2 unchanged."""
        cut = self.master.kickoff_utc.iloc[len(self.master) // 2]
        future = self.master.kickoff_utc >= cut
        m2 = self.master.copy(); m2.loc[future, ["q1_home_points", "q1_away_points"]] = 21
        d2 = self.drives.copy(); d2.loc[d2.kickoff_utc >= cut, "cls"] = "TD"
        c1, c2 = self.comp, pregame.with_opponents(comp_from_master(m2))
        t = self.target().assign(kickoff_utc=cut, cutoff_utc=cut)
        f1, f2 = pregame.build_pregame_table(c1, t), pregame.build_pregame_table(c2, t)
        pd.testing.assert_frame_equal(f1, f2)
        self.assertTrue(np.array_equal(m0_empirical.fit(self.master, cut), m0_empirical.fit(m2, cut)))
        self.assertTrue(np.array_equal(m2_drives.fit(self.drives, cut).beta, m2_drives.fit(d2, cut).beta))


class FreezeTimeTests(unittest.TestCase):
    def test_freeze_at_or_after_kickoff_refused(self):
        from unittest import mock
        slate = pd.DataFrame({"kickoff_utc": [pd.Timestamp("2026-12-13T18:00:00Z")]})
        with mock.patch.object(boards, "load_slate", return_value=slate), self.assertRaises(ValueError):
            boards.build_boards({"master": None}, None, 2026, 14, frozen_at="2026-12-13T18:00:00Z")


class HandoffTests(unittest.TestCase):
    def files(self, stamp="x"):
        df = pd.DataFrame({"game_id": ["G"], "p": [0.5]})
        b = {n: df for n in boards.REQUIRED[:4]}
        b["MODEL_MANIFEST.json"] = {"mode": boards.MODE, "stamp": stamp}
        b["DATA_QUALITY_REPORT.json"] = {"mode": boards.MODE}
        return boards.serialize(b)

    def test_zip_is_byte_reproducible_and_exact(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = boards.write_zip(self.files(), Path(d) / "a.zip", "2026-12-03T12:00:00Z")
            p2 = boards.write_zip(self.files(), Path(d) / "b.zip", "2026-12-03T12:00:00Z")
            self.assertEqual(p1.read_bytes(), p2.read_bytes())
            self.assertEqual(zipfile.ZipFile(p1).namelist(), boards.REQUIRED)
            with self.assertRaises(FileExistsError):  # frozen handoffs are never overwritten
                boards.write_zip(self.files(), p1, "2026-12-03T12:00:00Z")

    def test_zip_rejects_wrong_file_set(self):
        f = self.files(); f["EXTRA.csv"] = b""
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            boards.write_zip(f, Path(d) / "c.zip", "2026-12-03T12:00:00Z")

    def test_sha256sums_cover_all_payloads(self):
        f = self.files()
        names = [line.split("  ")[1] for line in f["SHA256SUMS.txt"].decode().splitlines()]
        self.assertEqual(names, boards.REQUIRED[:6])


class SlateRefusalTests(unittest.TestCase):
    def raw(self, d, home_score):
        Path(d, "espn").mkdir(parents=True)
        pd.DataFrame([{"game_id": "2026_14_BUF_KC", "season": 2026, "week": 14, "game_type": "REG",
                       "gameday": "2026-12-13", "gametime": "13:00", "home_team": "KC", "away_team": "BUF",
                       "home_score": home_score, "espn": "1"}]).to_csv(Path(d, "games.csv"), index=False)
        return Path(d)

    def test_refuses_completed_games_and_missing_slate(self):
        with tempfile.TemporaryDirectory() as d:
            raw = self.raw(d, 21)
            with self.assertRaises(ValueError):
                boards.load_slate(2026, 14, raw)
            with self.assertRaises(ValueError):
                boards.load_slate(2026, 15, raw)

    def test_future_slate_loads(self):
        with tempfile.TemporaryDirectory() as d:
            s = boards.load_slate(2026, 14, self.raw(d, None))
            self.assertEqual(s.kickoff_utc.iloc[0], pd.Timestamp("2026-12-13T18:00:00Z"))


if __name__ == "__main__":
    unittest.main()
