"""Pre-handoff quality gate for frozen seven-file Q1 handoff ZIPs (read-only, never modifies a package).

Checks structure, hashes, game coverage across all four boards, line-grid completeness, probability mass,
settlement consistency and cross-board agreement. Market prices are intentionally absent from every Python
package (Muse / Trading Agent own quotes); the report states that explicitly so "no line, unpriced" on a
Trading Agent board is never mistaken for a Python data gap.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from . import boards

TOL = 1e-5          # rows are rounded to 6-9 decimals; mass must still sum to 1
BLANK = ("", "nan", "NaN", "None", "null")


def _rows(files: dict, name: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(files[name].decode("utf-8"))))


def _f(x: str) -> float:
    return float(x)


def _grid_ok(points: list[float]) -> bool:
    pts = sorted(set(points))
    return len(pts) >= 2 and all(abs((b - a) - 0.5) < 1e-9 for a, b in zip(pts, pts[1:]))


def _center(rows: list[dict], side: str) -> float | None:
    """Model's own fair line: grid point where p_win and p_loss are closest (informational, not a market line)."""
    s = [r for r in rows if r["side"] == side]
    if not s:
        return None
    return float(min(s, key=lambda r: (abs(_f(r["p_win"]) - _f(r["p_loss"])), abs(_f(r["point"]))))["point"])


def qc_zip(path: Path, now: datetime | None = None) -> dict:
    path = Path(path)
    now = now or datetime.now(timezone.utc)
    errors: list[str] = []
    warnings: list[str] = []
    raw = path.read_bytes()
    report = {"zip": str(path.resolve()), "zip_sha256": hashlib.sha256(raw).hexdigest(),
              "checked_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}

    # 1. structure + hashes
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        return {**report, "status": "FAIL", "errors": ["not a ZIP"], "warnings": []}
    names = z.namelist()
    if sorted(names) != sorted(boards.REQUIRED) or len(set(names)) != len(names):
        missing = sorted(set(boards.REQUIRED) - set(names))
        extra = sorted(set(names) - set(boards.REQUIRED))
        return {**report, "status": "FAIL", "errors": [f"file set wrong: missing={missing} extra={extra}"], "warnings": []}
    if z.testzip() is not None:
        errors.append("CRC failure")
    files = {n: z.read(n) for n in names}
    listed = {}
    for line in files["SHA256SUMS.txt"].decode().splitlines():
        if line.strip():
            h, n = line.split("  ", 1)
            listed[n] = h
    for n in boards.REQUIRED:
        if n == "SHA256SUMS.txt":
            continue
        if n not in listed:
            errors.append(f"SHA256SUMS missing {n}")
        elif hashlib.sha256(files[n]).hexdigest() != listed[n]:
            errors.append(f"checksum mismatch {n}")

    man = json.loads(files["MODEL_MANIFEST.json"])
    dq = json.loads(files["DATA_QUALITY_REPORT.json"])
    report.update({k: man.get(k) for k in ("run_id", "model_id", "season", "week", "slate_class", "slate_key")})
    if dq.get("blocking_flags"):
        errors.append(f"DQ blocking_flags: {dq['blocking_flags']}")
    for g in dq.get("games", []):
        if abs(float(g.get("pmf_sum", 1.0)) - 1.0) > 1e-6:
            errors.append(f"{g['game_id']}: pmf_sum {g['pmf_sum']}")

    # 2. board loading + required-field blanks
    full, win, ats, tot = (_rows(files, n) for n in ("FULL_SLATE_BOARD.csv", "WINNER_BOARD.csv",
                                                       "ATS_BOARD.csv", "TOTAL_BOARD.csv"))
    def blanks(rows, board, cols, allow=lambda r, c: False):
        for r in rows:
            for c in cols:
                if c not in r:
                    errors.append(f"{board}: column {c} missing")
                    return
                if r[c] in BLANK and not allow(r, c):
                    errors.append(f"{board}: {r.get('game_id')} blank {c}")

    blanks(full, "FULL_SLATE", ["game_id", "kickoff_utc", "home_team", "away_team", "expected_q1_home_points",
                                "expected_q1_away_points", "expected_q1_total", "p_home_lead", "p_away_lead",
                                "p_tie", "modal_score", "simulation_count"])
    blanks(win, "WINNER", ["p_home_win", "p_away_win", "p_tie", "fair_decimal_home", "fair_decimal_away",
                           "fair_american_home", "fair_american_away", "fair_decimal_tie", "fair_american_tie"],
           allow=lambda r, c: c.endswith("_tie") and c.startswith("fair") and r["market"] == "Q1_ML_2WAY_TIE_PUSH")
    zero_win = lambda r, c: c.startswith("fair") and _f(r["p_win"]) == 0.0
    blanks(ats, "ATS", ["side", "team", "point", "p_win", "p_push", "p_loss", "fair_decimal", "fair_american"], zero_win)
    blanks(tot, "TOTAL", ["side", "point", "p_win", "p_push", "p_loss", "fair_decimal", "fair_american"], zero_win)
    if errors:
        return {**report, "status": "FAIL", "errors": errors, "warnings": warnings}

    # 3. game coverage across boards
    ids = [r["game_id"] for r in full]
    sets = {"FULL_SLATE": set(ids), "WINNER": {r["game_id"] for r in win},
            "ATS": {r["game_id"] for r in ats}, "TOTAL": {r["game_id"] for r in tot}}
    if len(ids) != len(set(ids)):
        errors.append("FULL_SLATE duplicate game_id")
    for b, s in sets.items():
        if s != set(ids):
            errors.append(f"{b} games differ from FULL_SLATE: missing={sorted(set(ids) - s)} extra={sorted(s - set(ids))}")
    exp = (dq.get("coverage") or {}).get("expected_games")
    if exp is not None and int(exp) != len(ids):
        errors.append(f"expected_games {exp} != FULL_SLATE {len(ids)}")
    if man.get("game_ids") and sorted(man["game_ids"]) != sorted(ids):
        errors.append("manifest game_ids differ from FULL_SLATE")

    # 4. per-game checks
    by = lambda rows: _group(rows)
    W, A, T = by(win), by(ats), by(tot)
    ref_ats = ref_tot = None
    games = []
    for r in full:
        gid = r["game_id"]
        ph, pa, pt = _f(r["p_home_lead"]), _f(r["p_away_lead"]), _f(r["p_tie"])
        if abs(ph + pa + pt - 1) > TOL:
            errors.append(f"{gid}: 3-way mass {ph + pa + pt:.9f}")
        if abs(_f(r["expected_q1_home_points"]) + _f(r["expected_q1_away_points"]) - _f(r["expected_q1_total"])) > 2e-3:
            errors.append(f"{gid}: expected total != home + away")
        mk = {w["market"]: w for w in W[gid]}
        if set(mk) != {"Q1_ML_3WAY", "Q1_ML_2WAY_TIE_PUSH"}:
            errors.append(f"{gid}: winner markets {sorted(mk)}")
        for w in mk.values():
            if max(abs(_f(w["p_home_win"]) - ph), abs(_f(w["p_away_win"]) - pa), abs(_f(w["p_tie"]) - pt)) > TOL:
                errors.append(f"{gid}: WINNER {w['market']} disagrees with FULL_SLATE")
        for board, rows, sides in (("ATS", A[gid], ("HOME", "AWAY")), ("TOTAL", T[gid], ("OVER", "UNDER"))):
            pts = {s: sorted(_f(x["point"]) for x in rows if x["side"] == s) for s in sides}
            for s in sides:
                if not _grid_ok(pts[s]) or len(pts[s]) != len(set(pts[s])):
                    errors.append(f"{gid}: {board} {s} line grid not contiguous 0.5 steps / duplicated")
            if len(pts[sides[0]]) != len(pts[sides[1]]):
                errors.append(f"{gid}: {board} side counts differ")
            for x in rows:
                p, q, l = _f(x["p_win"]), _f(x["p_push"]), _f(x["p_loss"])
                if abs(p + q + l - 1) > TOL or min(p, q, l) < 0:
                    errors.append(f"{gid}: {board} {x['side']} {x['point']} mass {p + q + l:.9f}")
                if _f(x["point"]) % 1 != 0 and q != 0:
                    errors.append(f"{gid}: {board} {x['side']} {x['point']} half-point line has push mass")
            sig = tuple(sorted((x["side"], _f(x["point"])) for x in rows))
            if board == "ATS":
                ref_ats = ref_ats or sig
                if sig != ref_ats:
                    errors.append(f"{gid}: ATS grid differs from other games")
                if sorted(-p for p in pts["HOME"]) != pts["AWAY"]:
                    errors.append(f"{gid}: ATS home/away lines not mirrored")
                home = {_f(x["point"]): x for x in rows if x["side"] == "HOME"}
                for x in rows:
                    if x["side"] == "AWAY" and (h := home.get(-_f(x["point"]))):
                        if abs(_f(h["p_win"]) - _f(x["p_loss"])) > TOL or abs(_f(h["p_push"]) - _f(x["p_push"])) > TOL:
                            errors.append(f"{gid}: ATS {x['point']} home/away settlement not complementary")
                teams = {x["side"]: x["team"] for x in rows}
                if teams.get("HOME") != r["home_team"] or teams.get("AWAY") != r["away_team"]:
                    errors.append(f"{gid}: ATS team labels {teams} != FULL_SLATE")
                # 0.0 home line: win = home leads, push = tie
                z0 = home.get(0.0)
                if z0 and (abs(_f(z0["p_win"]) - ph) > TOL or abs(_f(z0["p_push"]) - pt) > TOL):
                    errors.append(f"{gid}: ATS pick'em disagrees with WINNER")
            else:
                ref_tot = ref_tot or sig
                if sig != ref_tot:
                    errors.append(f"{gid}: TOTAL grid differs from other games")
            hs = sorted((x for x in rows if x["side"] == sides[0]), key=lambda x: _f(x["point"]))
            if any(_f(b["p_win"]) + 1e-9 < _f(a["p_win"]) for a, b in zip(hs, hs[1:])) and board == "ATS":
                errors.append(f"{gid}: ATS HOME p_win not monotone in line")
            if any(_f(b["p_win"]) > _f(a["p_win"]) + 1e-9 for a, b in zip(hs, hs[1:])) and board == "TOTAL":
                errors.append(f"{gid}: TOTAL OVER p_win not monotone in line")
        ko = datetime.strptime(r["kickoff_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        games.append({"game_id": gid, "matchup": f"{r['away_team']} @ {r['home_team']}", "kickoff_utc": r["kickoff_utc"],
                      "state": "OPEN" if now < ko else "STARTED",
                      "ats_lines": len(A[gid]) // 2, "total_lines": len(T[gid]) // 2,
                      "model_fair_home_spread": _center(A[gid], "HOME"),
                      "model_fair_total": _center(T[gid], "OVER")})
        if now >= ko:
            warnings.append(f"{gid}: kickoff passed; package is no longer prospective for this game")

    report.update({
        "status": "FAIL" if errors else "PASS",
        "games": len(ids),
        "boards": {"FULL_SLATE": len(full), "WINNER": len(win), "ATS": len(ats), "TOTAL": len(tot)},
        "ats_grid": [min(p for _, p in ref_ats), max(p for _, p in ref_ats)] if ref_ats else None,
        "total_grid": [min(p for _, p in ref_tot), max(p for _, p in ref_tot)] if ref_tot else None,
        "market_prices": "NONE_BY_DESIGN: Python packages carry model probabilities only. Q1 quotes come from "
                         "Muse / manual entry to the Trading Agent; 'PRICE REQUIRED' there is a missing-quote state, "
                         "not a package data gap.",
        "provenance": (man.get("pregame_provenance") or {}).get("games"),
        "per_game": games,
        "errors": errors, "warnings": warnings})
    return report


def _group(rows: list[dict]) -> dict[str, list[dict]]:
    d: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        d[r["game_id"]].append(r)
    return d
