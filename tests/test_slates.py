"""V0.4.0 slate tests: America/Chicago classification (DST, holidays, international, Saturday,
multiple Monday games, postponements), exact assignment, split-handoff integrity and provenance,
deterministic packaging, and independent per-slate cutoff enforcement. Synthetic fixtures only."""
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest import mock

import pandas as pd

from nfl_q1.model import boards, slates

C = slates.classify
UTC = lambda s: pd.Timestamp(s, tz="UTC")


class ClassificationTests(unittest.TestCase):
    def test_week13_2026_windows(self):
        self.assertEqual(C(UTC("2026-12-04 01:15")), ("TNF", "2026-12-03"))   # Thu 7:15 PM CST
        self.assertEqual(C(UTC("2026-12-06 18:00"))[0], "SUN_EARLY")           # 12:00 PM CST
        self.assertEqual(C(UTC("2026-12-06 21:05"))[0], "SUN_LATE")            # 3:05 PM
        self.assertEqual(C(UTC("2026-12-06 21:25"))[0], "SUN_LATE")            # 3:25 PM (same slate as 3:05)
        self.assertEqual(C(UTC("2026-12-07 01:20")), ("SNF", "2026-12-06"))    # Sun night: local date, not UTC date
        self.assertEqual(C(UTC("2026-12-08 01:15")), ("MNF", "2026-12-07"))

    def test_chicago_conversion_and_dst(self):
        # Noon local is 17:00Z under CDT and 18:00Z under CST; 2026 DST ends Sun Nov 1.
        self.assertEqual(slates.to_local(UTC("2026-10-25 17:00")).strftime("%H:%M %Z"), "12:00 CDT")
        self.assertEqual(slates.to_local(UTC("2026-11-08 18:00")).strftime("%H:%M %Z"), "12:00 CST")
        self.assertEqual(C(UTC("2026-10-25 17:00"))[0], "SUN_EARLY")
        self.assertEqual(C(UTC("2026-11-08 18:00"))[0], "SUN_EARLY")
        self.assertEqual(C(UTC("2026-11-01 18:00"))[0], "SUN_EARLY")   # transition day, 12:00 CST
        self.assertEqual(C(UTC("2026-10-25 20:25"))[0], "SUN_LATE")    # 3:25 CDT
        self.assertEqual(C(UTC("2027-03-14 17:00"))[0], "SUN_EARLY")   # spring forward day, 12:00 CDT
        self.assertEqual(C(UTC("2026-11-02 01:20")), ("SNF", "2026-11-01"))

    def test_sunday_early_late_snf_boundaries(self):
        self.assertEqual(C(UTC("2026-12-06 19:59"))[0], "SUN_EARLY")   # 1:59 PM
        self.assertEqual(C(UTC("2026-12-06 20:00"))[0], "SUN_LATE")    # 2:00 PM
        self.assertEqual(C(UTC("2026-12-06 23:59"))[0], "SUN_LATE")
        self.assertEqual(C(UTC("2026-12-07 00:00"))[0], "SNF")         # 6:00 PM

    def test_multiple_monday_games_share_mnf(self):
        g = pd.DataFrame({"game_id": ["M1", "M2"], "kickoff_utc": [UTC("2026-12-08 00:15"), UTC("2026-12-08 01:15")]})
        t = slates.slate_table(g)                                       # 6:15 PM and 7:15 PM CST
        self.assertEqual(list(t.slate_key), ["1207_MNF"]); self.assertEqual(int(t.games[0]), 2)
        self.assertEqual(C(UTC("2026-10-26 22:15"))[0], "MNF")         # 5:15 PM CDT doubleheader opener
        self.assertEqual(C(UTC("2026-10-26 21:15"))[0], "SPECIAL")     # 4:15 PM Monday: not a standard MNF window

    def test_saturday_windows(self):
        self.assertEqual(C(UTC("2026-12-19 18:00"))[0], "SAT_EARLY")   # 12:00 PM CST
        self.assertEqual(C(UTC("2026-12-19 21:30"))[0], "SAT_LATE")    # 3:30 PM
        self.assertEqual(C(UTC("2026-12-20 01:15"))[0], "SAT_NIGHT")   # 7:15 PM

    def test_holidays_and_international(self):
        self.assertEqual(slates.thanksgiving(2026), date(2026, 11, 26))
        self.assertEqual(slates.thanksgiving(2025), date(2025, 11, 27))
        self.assertEqual(C(UTC("2026-11-26 17:30"))[0], "SPECIAL")     # Thanksgiving 11:30 AM
        self.assertEqual(C(UTC("2026-11-27 01:20"))[0], "SPECIAL")     # Thanksgiving night (local Thu)
        self.assertEqual(C(UTC("2026-11-27 18:00"))[0], "SPECIAL")     # Black Friday
        self.assertEqual(C(UTC("2025-12-26 01:15"))[0], "SPECIAL")     # Christmas Thursday is not TNF
        self.assertEqual(C(UTC("2026-12-25 19:00"))[0], "SPECIAL")     # Christmas Friday
        self.assertEqual(C(UTC("2026-10-11 13:30"))[0], "INTERNATIONAL")  # London 8:30 AM CDT
        self.assertEqual(C(UTC("2026-11-08 14:30"))[0], "INTERNATIONAL")  # Europe 8:30 AM CST
        self.assertEqual(C(UTC("2026-09-12 00:15"))[0], "SPECIAL")     # Friday night (e.g. Brazil)
        w = slates.SlateWindows(extra_special_dates=("2026-12-06",))
        self.assertEqual(C(UTC("2026-12-06 18:00"), w)[0], "SPECIAL")  # configurable special date

    def test_postponed_games(self):
        with self.assertRaises(ValueError):
            C(pd.NaT)                                                   # TBD: cannot be slated
        self.assertEqual(C(UTC("2026-12-09 00:00"))[0], "SPECIAL")     # moved to Tuesday 6 PM
        self.assertEqual(C(UTC("2026-12-10 00:00"))[0], "SPECIAL")     # Wednesday

    def test_every_game_exactly_one_slate(self):
        kicks = ["2026-12-04 01:15", "2026-12-06 18:00", "2026-12-06 18:00", "2026-12-06 21:25", "2026-12-07 01:20",
                 "2026-12-08 00:15", "2026-12-08 01:15", "2026-12-06 14:30"]
        g = pd.DataFrame({"game_id": [f"G{i}" for i in range(len(kicks))], "kickoff_utc": [UTC(k) for k in kicks]})
        a = slates.assign(g)
        self.assertEqual(sorted(a.game_id), sorted(g.game_id))          # none missing
        self.assertFalse(a.game_id.duplicated().any())                  # none duplicated
        self.assertTrue(a.slate_class.isin(slates.OPERATIONAL).all())   # FULL_WEEK never operational
        with self.assertRaises(ValueError):
            slates.assign(pd.concat([g, g.head(1)]))


# ------------------------------------------------------------------ synthetic frozen parent

GAMES = [("2026_13_KC_LA", "LAR", "KC", "2026-12-04T01:15:00Z"), ("2026_13_CIN_CLE", "CLE", "CIN", "2026-12-06T18:00:00Z"),
         ("2026_13_MIA_DEN", "DEN", "MIA", "2026-12-06T21:05:00Z"), ("2026_13_DAL_SEA", "SEA", "DAL", "2026-12-08T01:15:00Z")]


def parent_payload():
    ids = [g[0] for g in GAMES]
    full = pd.DataFrame({"game_id": ids, "season": 2026, "week": 13, "kickoff_utc": [g[3] for g in GAMES],
                         "home_team": [g[1] for g in GAMES], "away_team": [g[2] for g in GAMES],
                         "p_home_lead": [0.437123456, 0.347000001, 0.441, 0.442], "p_away_lead": [0.355876544, 0.428999999, 0.341, 0.351],
                         "p_tie": [0.207, 0.224, 0.218, 0.207]})
    winner = pd.DataFrame({"game_id": [i for i in ids for _ in (0, 1)], "market": ["Q1_ML_3WAY", "Q1_ML_2WAY_TIE_PUSH"] * 4,
                           "p_home_win": [0.123456789] * 8})
    ats = pd.DataFrame({"game_id": [i for i in ids for _ in range(4)], "side": ["HOME", "AWAY"] * 8, "point": [-0.5, 0.5] * 8,
                        "p_win": [0.400000001, 0.599999999] * 8})
    total = ats.rename(columns={"side": "s"}).assign(s=["OVER", "UNDER"] * 8)
    man = {"season": 2026, "week": 13, "run_id": "parentrun0000001", "generated_at_utc": "2026-12-03T17:00:00Z",
           "data_cutoff_utc": "2026-12-01T01:15:00Z", "model_version": "0.3.0", "mode": "RESEARCH_ONLY",
           "expected_game_ids": ids, "expected_game_count": 4}
    dq = {"global_warnings": ["RESEARCH_ONLY"], "convergence_state": {"simulation_count": 500000},
          "games": [{"game_id": i, "mc_se_tie": 0.0005 + k / 1e5} for k, i in enumerate(ids)]}
    return boards.serialize({"FULL_SLATE_BOARD.csv": full, "WINNER_BOARD.csv": winner, "ATS_BOARD.csv": ats,
                             "TOTAL_BOARD.csv": total, "MODEL_MANIFEST.json": man, "DATA_QUALITY_REPORT.json": dq})


def schedule():
    return pd.DataFrame({"game_id": [g[0] for g in GAMES], "home_team": [g[1] for g in GAMES],
                         "away_team": [g[2] for g in GAMES], "kickoff_utc": [UTC(g[3][:-1]) for g in GAMES]})


class SplitHandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = Path(self.tmp.name)
        self.parent = boards.write_zip(parent_payload(), self.d / "PARENT.zip", "2026-12-03T17:00:00Z")
        self.parent_sha = hashlib.sha256(self.parent.read_bytes()).hexdigest()
        self.created = UTC("2026-12-04 01:00:47")

    def tearDown(self):
        self.tmp.cleanup()

    def split(self, out="out", **kw):
        return slates.split_handoff(self.parent, self.d / out, schedule=schedule(), created_at=self.created,
                                    index=self.d / out / "SLATE_INDEX.csv", **kw)

    def test_children_cover_parent_exactly_and_rows_are_identical(self):
        res = self.split()
        self.assertEqual([r.slate_class for r in res], ["TNF", "SUN_EARLY", "SUN_LATE", "MNF"])
        all_ids = [g for r in res for g in r.game_ids]
        self.assertEqual(sorted(all_ids), sorted(g[0] for g in GAMES)); self.assertEqual(len(all_ids), len(set(all_ids)))
        pz = zipfile.ZipFile(self.parent)
        for r in res:
            z = zipfile.ZipFile(r.path)
            self.assertEqual(z.namelist(), boards.REQUIRED)
            for n in boards.REQUIRED[:4]:
                parent_rows = [l for l in pz.read(n).decode().splitlines()[1:] if l.split(",", 1)[0] in r.game_ids]
                child_lines = z.read(n).decode().splitlines()
                self.assertEqual(child_lines[0], pz.read(n).decode().splitlines()[0])   # header preserved
                self.assertEqual(child_lines[1:], parent_rows)                          # byte-identical probabilities
                self.assertEqual(set(pd.read_csv(io.BytesIO(z.read(n)), dtype=str).game_id), set(r.game_ids))
            self.assertIn("0.437123456", pz.read("FULL_SLATE_BOARD.csv").decode())       # 9-dp precision survives

    def test_manifest_counts_parent_link_and_sha256(self):
        r = self.split()[1]
        z = zipfile.ZipFile(r.path)
        m, dq = json.loads(z.read("MODEL_MANIFEST.json")), json.loads(z.read("DATA_QUALITY_REPORT.json"))
        self.assertEqual(m["expected_game_count"], 1); self.assertEqual(m["expected_game_ids"], ["2026_13_CIN_CLE"])
        self.assertEqual(dq["coverage"], {"expected_games": 1, "priced_games": 1, "parent_games": 4})
        self.assertEqual(m["parent"]["zip_sha256"], self.parent_sha); self.assertEqual(m["parent"]["run_id"], "parentrun0000001")
        self.assertEqual(m["generated_at_utc"], "2026-12-03T17:00:00Z")                  # original freeze preserved
        self.assertEqual(m["timestamps"]["package_created_at_utc"], "2026-12-04T01:00:47Z")
        self.assertFalse(m["resimulated"]); self.assertEqual(m["mode"], "RESEARCH_ONLY")
        self.assertAlmostEqual(dq["convergence_state"]["max_mc_se_tie"], 0.00051)
        for line in z.read("SHA256SUMS.txt").decode().splitlines():
            h, n = line.split("  "); self.assertEqual(hashlib.sha256(z.read(n)).hexdigest(), h)
        self.assertEqual(hashlib.sha256(r.path.read_bytes()).hexdigest(), r.zip_sha256)
        self.assertTrue(r.path.name.startswith("NFL_Q1_2026_W13_1206_SUN_EARLY_V030_"))
        self.assertEqual(r.path.parent, self.d / "out" / "2026" / "W13")
        idx = pd.read_csv(self.d / "out" / "SLATE_INDEX.csv")
        self.assertEqual(list(idx.game_count), [1, 1, 1, 1]); self.assertEqual(set(idx.parent_zip_sha256), {self.parent_sha})

    def test_parent_preserved_and_no_overwrite(self):
        self.split()
        self.assertEqual(hashlib.sha256(self.parent.read_bytes()).hexdigest(), self.parent_sha)
        with self.assertRaises(FileExistsError):
            self.split()

    def test_deterministic_with_fixed_metadata(self):
        a, b = self.split("a"), self.split("b")
        self.assertEqual([r.zip_sha256 for r in a], [r.zip_sha256 for r in b])
        self.assertEqual([r.path.read_bytes() for r in a], [r.path.read_bytes() for r in b])

    def test_provenance_statuses(self):
        prov = {r.slate_class: set(r.provenance.values()) for r in self.split("u")}
        self.assertEqual(prov["TNF"], {"PREGAME_UNVERIFIED"})          # created 01:00:47 < 01:15 kickoff, no anchor
        self.created = UTC("2026-12-04 02:00")
        late = {r.slate_class: set(r.provenance.values()) for r in self.split("late")}
        self.assertEqual(late["TNF"], {"RETROSPECTIVE"})               # created after kickoff, no anchor
        self.assertEqual(late["MNF"], {"PREGAME_UNVERIFIED"})
        anchored = {r.slate_class: set(r.provenance.values())
                    for r in self.split("anc", parent_anchor_utc="2026-12-03T18:00:00Z", parent_anchor_ref="commit abc")}
        self.assertEqual(anchored["TNF"], {"PREGAME_VERIFIED"})

    def test_schedule_reconciliation_blocks_mismatch(self):
        bad = schedule(); bad.loc[0, "home_team"] = "KC"
        with self.assertRaises(ValueError):
            slates.split_handoff(self.parent, self.d / "x", schedule=bad, created_at=self.created)
        extra = pd.concat([schedule(), pd.DataFrame([{"game_id": "2026_13_X_Y", "home_team": "NYJ", "away_team": "NE",
                                                      "kickoff_utc": UTC("2026-12-06 18:00")}])])
        with self.assertRaises(ValueError):                               # schedule game missing from forecast
            slates.split_handoff(self.parent, self.d / "y", schedule=extra, created_at=self.created)

    def test_corrupt_parent_rejected(self):
        p = parent_payload(); p["ATS_BOARD.csv"] = p["ATS_BOARD.csv"].replace(b"0.400000001", b"0.500000001", 1)
        bad = self.d / "bad.zip"
        with zipfile.ZipFile(bad, "w") as z:
            for n in boards.REQUIRED:
                z.writestr(n, p[n])
        with self.assertRaises(ValueError):
            slates.split_handoff(bad, self.d / "z", created_at=self.created)


class SlateCutoffTests(unittest.TestCase):
    def sched(self):
        s = schedule().assign(home_score=float("nan"), game_type="REG")
        return pd.concat([s, pd.DataFrame([{"game_id": "PPD", "home_team": "NYJ", "away_team": "NE", "kickoff_utc": pd.NaT,
                                            "home_score": float("nan"), "game_type": "REG"}])], ignore_index=True)

    def run_gen(self, now, classes=None):
        calls = []

        def fake_build(data, cfg, season, week, sims, frozen_at, vs, log=print, slate=None):
            calls.append(list(slate.game_id))
            raise RuntimeError("stop after cutoff check")
        with mock.patch.object(boards, "build_boards", side_effect=fake_build):
            out = []
            for cls in (classes or [None]):
                try:
                    out += slates.generate_slate_handoffs({}, None, 2026, 13, cls, 1000, {}, schedule=self.sched(),
                                                          clock=lambda: UTC(now), log=lambda m: None)
                except RuntimeError:
                    pass
        return calls, out

    def test_each_slate_built_independently_with_only_its_games(self):
        calls, _ = self.run_gen("2026-12-03 12:00", classes=[("TNF",), ("SUN_EARLY",), ("SUN_LATE",), ("MNF",)])
        self.assertEqual(calls, [["2026_13_KC_LA"], ["2026_13_CIN_CLE"], ["2026_13_MIA_DEN"], ["2026_13_DAL_SEA"]])

    def test_post_kickoff_generation_refused_and_postponed_skipped(self):
        calls, out = self.run_gen("2026-12-04 02:00", classes=[("TNF",)])
        self.assertEqual(calls, []); self.assertEqual(out, [{"slate_key": "1203_TNF", "status": "REFUSED_POST_KICKOFF"}])
        calls, _ = self.run_gen("2026-12-04 02:00", classes=[("SUN_EARLY",)])
        self.assertEqual(calls, [["2026_13_CIN_CLE"]])                  # later slates still allowed; PPD never slated

    def test_available_mask_excludes_target_and_in_progress_games(self):
        k = pd.Series([UTC("2026-12-06 18:00"), UTC("2026-12-06 21:05"), UTC("2026-12-04 01:15")])
        cutoff, freeze = UTC("2026-12-06 21:05"), UTC("2026-12-06 20:50")
        # noon game still in progress at 2:50 PM freeze -> excluded; target slate excluded; TNF complete -> included
        self.assertEqual(list(boards.available_mask(k, cutoff, freeze)), [False, False, True])
        self.assertEqual(list(boards.available_mask(k, cutoff, UTC("2026-12-06 22:31"))), [True, False, True])

    def test_build_boards_refuses_freeze_at_or_after_slate_kickoff(self):
        slate = schedule().iloc[[1]]
        with self.assertRaises(ValueError):
            boards.build_boards({"master": None}, None, 2026, 13, frozen_at="2026-12-06T18:00:00Z", slate=slate)


if __name__ == "__main__":
    unittest.main()
