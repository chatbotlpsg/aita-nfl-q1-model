"""Pre-handoff QC gate: a complete package passes; every class of data gap fails."""
import csv
import hashlib
import io
import tempfile
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from nfl_q1.model import boards
from nfl_q1.model.qc import qc_zip

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
GAMES = [("2026_13_CIN_CLE", "CLE", "CIN"), ("2026_13_DET_ATL", "ATL", "DET")]
COMMON = {"period": "Q1", "eligibility": boards.ELIGIBILITY}


def _pmf(seed):
    rng = np.random.default_rng(seed)
    p = rng.random((15, 15)) ** 3
    return p / p.sum()            # p[home, away]


def _fair(pw, pq):
    if pw == 0:
        return "", ""
    d = (1 - pq) / pw
    a = round((d - 1) * 100) if d >= 2 else round(-100 / (d - 1))
    return f"{d:.4f}", str(a)


def _write(rows: dict, path: Path) -> Path:
    files = {}
    for name, rs in rows.items():
        if name.endswith(".csv"):
            b = io.StringIO()
            w = csv.DictWriter(b, fieldnames=list(rs[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rs)
            files[name] = b.getvalue().encode()
        else:
            files[name] = rs if isinstance(rs, bytes) else rs.encode()
    if "SHA256SUMS.txt" not in rows:
        files["SHA256SUMS.txt"] = "".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in sorted(files.items())).encode()
    with zipfile.ZipFile(path, "w") as z:
        for k in sorted(files):
            z.writestr(k, files[k])
    return path


def package_rows():
    full, win, ats, tot = [], [], [], []
    for k, (gid, home, away) in enumerate(GAMES):
        p = _pmf(k)
        h, a = np.indices(p.shape)
        margin, total = h - a, h + a
        ph, pa, pt = p[margin > 0].sum(), p[margin < 0].sum(), p[margin == 0].sum()
        full.append({"game_id": gid, "kickoff_utc": "2026-12-06T18:00:00Z", "home_team": home, "away_team": away,
                     "expected_q1_home_points": f"{(p * h).sum():.4f}", "expected_q1_away_points": f"{(p * a).sum():.4f}",
                     "expected_q1_total": f"{(p * total).sum():.4f}", "p_home_lead": f"{ph:.9f}",
                     "p_away_lead": f"{pa:.9f}", "p_tie": f"{pt:.9f}", "modal_score": "0-7",
                     "simulation_count": "500000", **COMMON})
        for mkt in ("Q1_ML_3WAY", "Q1_ML_2WAY_TIE_PUSH"):
            two = mkt != "Q1_ML_3WAY"
            dh, ah = _fair(ph, pt if two else 0)
            da, aa = _fair(pa, pt if two else 0)
            dt, at = ("", "") if two else _fair(pt, 0)
            win.append({"game_id": gid, "market": mkt, "p_home_win": f"{ph:.9f}", "p_away_win": f"{pa:.9f}",
                        "p_tie": f"{pt:.9f}", "fair_decimal_home": dh, "fair_decimal_away": da, "fair_decimal_tie": dt,
                        "fair_american_home": ah, "fair_american_away": aa, "fair_american_tie": at, **COMMON})
        for x in np.arange(-7.5, 7.51, 0.5):
            for side, team, line, sgn in (("HOME", home, x, 1), ("AWAY", away, -x, -1)):
                s = sgn * margin + line
                pw, pq = p[s > 0].sum(), p[s == 0].sum()
                d, am = _fair(pw, pq)
                ats.append({"game_id": gid, "side": side, "team": team, "point": f"{line:.1f}", "p_win": f"{pw:.9f}",
                            "p_push": f"{pq:.9f}", "p_loss": f"{1 - pw - pq:.9f}", "fair_decimal": d,
                            "fair_american": am, "warnings": "", **COMMON})
        for x in np.arange(2.5, 17.51, 0.5):
            for side, sgn in (("OVER", 1), ("UNDER", -1)):
                s = sgn * (total - x)
                pw, pq = p[s > 0].sum(), p[s == 0].sum()
                d, am = _fair(pw, pq)
                tot.append({"game_id": gid, "side": side, "point": f"{x:.1f}", "p_win": f"{pw:.9f}", "p_push": f"{pq:.9f}",
                            "p_loss": f"{1 - pw - pq:.9f}", "fair_decimal": d, "fair_american": am, "warnings": "", **COMMON})
    ids = [g[0] for g in GAMES]
    return {"FULL_SLATE_BOARD.csv": full, "WINNER_BOARD.csv": win, "ATS_BOARD.csv": ats, "TOTAL_BOARD.csv": tot,
            "MODEL_MANIFEST.json": '{"run_id": "t", "game_ids": %s}' % str(ids).replace("'", '"'),
            "DATA_QUALITY_REPORT.json": '{"blocking_flags": [], "coverage": {"expected_games": 2}, '
                                        '"games": [{"game_id": "%s", "pmf_sum": 1.0}]}' % ids[0]}


class QCTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, rows, name="p.zip"):
        return qc_zip(_write(rows, self.d / name), now=NOW)

    def assertFails(self, rows, needle):
        r = self.check(rows)
        self.assertEqual(r["status"], "FAIL", r)
        self.assertTrue(any(needle in e for e in r["errors"]), r["errors"])

    def test_complete_package_passes_and_states_prices_absent_by_design(self):
        r = self.check(package_rows())
        self.assertEqual(r["status"], "PASS", r["errors"])
        self.assertEqual(r["games"], 2)
        self.assertEqual(r["boards"], {"FULL_SLATE": 2, "WINNER": 4, "ATS": 124, "TOTAL": 124})
        self.assertEqual(r["ats_grid"], [-7.5, 7.5])
        self.assertTrue(r["market_prices"].startswith("NONE_BY_DESIGN"))
        self.assertTrue(all(g["state"] == "OPEN" and g["ats_lines"] == 31 for g in r["per_game"]))

    def test_game_missing_from_one_board_fails(self):
        rows = package_rows()
        rows["ATS_BOARD.csv"] = [x for x in rows["ATS_BOARD.csv"] if x["game_id"] != "2026_13_DET_ATL"]
        self.assertFails(rows, "ATS games differ")

    def test_missing_line_in_grid_fails(self):
        rows = package_rows()
        rows["ATS_BOARD.csv"] = [x for x in rows["ATS_BOARD.csv"] if not (x["side"] == "HOME" and x["point"] == "-3.0")]
        self.assertFails(rows, "line grid")

    def test_blank_probability_or_price_fails(self):
        rows = package_rows()
        rows["TOTAL_BOARD.csv"][5]["fair_american"] = ""
        self.assertFails(rows, "blank fair_american")
        rows = package_rows()
        rows["WINNER_BOARD.csv"][0]["p_tie"] = "nan"
        self.assertFails(rows, "blank p_tie")

    def test_two_way_blank_tie_price_is_allowed(self):
        rows = package_rows()
        self.assertEqual(rows["WINNER_BOARD.csv"][1]["fair_decimal_tie"], "")
        self.assertEqual(self.check(rows)["status"], "PASS")

    def test_mass_and_cross_board_disagreement_fail(self):
        rows = package_rows()
        rows["ATS_BOARD.csv"][10]["p_loss"] = "0.5"
        self.assertFails(rows, "mass")
        rows = package_rows()
        rows["WINNER_BOARD.csv"][0]["p_home_win"] = "0.9"
        self.assertFails(rows, "disagrees with FULL_SLATE")

    def test_missing_file_and_tampered_hash_fail(self):
        rows = package_rows()
        del rows["TOTAL_BOARD.csv"]
        self.assertFails(rows, "file set wrong")
        rows = package_rows()
        good = _write(rows, self.d / "g.zip")
        with zipfile.ZipFile(good) as z:
            files = {n: z.read(n) for n in z.namelist()}
        files["ATS_BOARD.csv"] = files["ATS_BOARD.csv"].replace(b"0.0", b"0.1", 1)
        with zipfile.ZipFile(self.d / "t.zip", "w") as z:
            for n, v in files.items():
                z.writestr(n, v)
        r = qc_zip(self.d / "t.zip", now=NOW)
        self.assertEqual(r["status"], "FAIL")
        self.assertIn("checksum mismatch ATS_BOARD.csv", r["errors"])

    def test_expected_game_count_mismatch_fails(self):
        rows = package_rows()
        rows["DATA_QUALITY_REPORT.json"] = rows["DATA_QUALITY_REPORT.json"].replace('"expected_games": 2', '"expected_games": 3')
        self.assertFails(rows, "expected_games 3")

    def test_started_game_is_flagged(self):
        r = qc_zip(_write(package_rows(), self.d / "s.zip"), now=datetime(2026, 12, 6, 19, tzinfo=timezone.utc))
        self.assertEqual(r["status"], "PASS")
        self.assertTrue(all(g["state"] == "STARTED" for g in r["per_game"]))
        self.assertTrue(r["warnings"])


if __name__ == "__main__":
    unittest.main()
