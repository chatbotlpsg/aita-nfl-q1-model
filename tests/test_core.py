import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from nfl_q1.core import TEAMS, grade_spread, demo_simulate
from nfl_q1.handoff import export_demo


class CoreTests(unittest.TestCase):
    def test_teams(self):
        self.assertEqual(len(set(TEAMS)), 32)

    def test_grading(self):
        self.assertEqual(grade_spread(7, 3, -2.5), "WIN")
        self.assertEqual(grade_spread(3, 0, -3), "PUSH")
        self.assertEqual(grade_spread(0, 3, 2.5), "LOSS")
        self.assertEqual(grade_spread(0, 0, 0), "PUSH")

    def test_invalid_grading(self):
        for s in (float("nan"), 2.25):
            with self.assertRaises(ValueError):
                grade_spread(7, 0, s)

    def test_demo(self):
        d = demo_simulate(1000, 1)
        self.assertEqual(d, demo_simulate(1000, 1))
        self.assertAlmostEqual(sum(d["probabilities"].values()), 1)
        self.assertEqual(sum(x["count"] for x in d["score_counts"]), 1000)
        self.assertFalse(d["eligible_for_wager"])

    def test_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.zip"
            export_demo(demo_simulate(100, 2), path)
            with ZipFile(path) as z:
                m = json.loads(z.read("manifest.json"))
                self.assertEqual(m["files"]["forecast.json"], hashlib.sha256(z.read("forecast.json")).hexdigest())
                self.assertFalse(m["eligible_for_wager"])
            with self.assertRaises(FileExistsError):
                export_demo(demo_simulate(100, 2), path)
            with self.assertRaises(ValueError):
                export_demo({"mode": "LIVE", "eligible_for_wager": True}, Path(tmp) / "live.zip")
