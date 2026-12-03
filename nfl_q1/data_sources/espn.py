"""ESPN public scoreboard: independent quarter-by-quarter linescores and UTC kickoff.

Unofficial, unauthenticated endpoint; used only as a research cross-check of nflverse Q1 scores.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .cache import fetch_cached

SCOREBOARD_URL = ("https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
                  "?dates={season}&seasontype=2&week={week}")


def regular_season_weeks(season: int) -> int:
    return 17 if season <= 2020 else 18


def parse_scoreboard(payload: dict) -> list[dict]:
    rows = []
    for e in payload.get("events", []):
        comp = (e.get("competitions") or [{}])[0]
        status = comp.get("status", e.get("status", {})).get("type", {})
        row = {"espn_event_id": str(e.get("id")), "espn_kickoff_utc": e.get("date"),
               "espn_status": status.get("name"), "espn_completed": bool(status.get("completed"))}
        for t in comp.get("competitors", []):
            side = t.get("homeAway")
            if side not in ("home", "away"):
                continue
            lines = t.get("linescores") or []
            row[f"espn_{side}_abbr"] = t.get("team", {}).get("abbreviation")
            row[f"espn_{side}_q1"] = lines[0].get("value") if lines else None
            row[f"espn_{side}_quarters"] = len(lines)
            row[f"espn_{side}_final"] = t.get("score")
        rows.append(row)
    return rows


def load_season(season: int, cache_dir: Path, refresh: bool = False, pause: float = 0.25) -> tuple[list[dict], list[dict]]:
    rows, sources = [], []
    for week in range(1, regular_season_weeks(season) + 1):
        dest = cache_dir / "espn" / str(season) / f"scoreboard_{season}_w{week:02d}.json"
        src = fetch_cached(SCOREBOARD_URL.format(season=season, week=week), dest, refresh=refresh, timeout=60)
        if not src["cached"]:
            time.sleep(pause)
        week_rows = parse_scoreboard(json.loads(dest.read_text(encoding="utf-8")))
        for r in week_rows:
            r["espn_week"] = week
        rows.extend(week_rows)
        sources.append({**src, "dataset": f"espn_scoreboard_{season}_w{week:02d}", "rows": len(week_rows)})
    return rows, sources
