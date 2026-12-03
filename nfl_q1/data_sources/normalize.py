"""Team/franchise normalization and US Eastern kickoff conversion."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..core import TEAMS

# Source abbreviation -> canonical franchise code (current city). Relocations map to the franchise.
ALIASES = {
    "LA": "LAR", "STL": "LAR",      # Rams (nflverse uses LA)
    "OAK": "LV",                    # Raiders moved 2020
    "SD": "LAC",                    # Chargers moved 2017
    "WSH": "WAS",                   # ESPN code for Washington
    "JAC": "JAX",
}


class UnknownTeamError(ValueError):
    pass


def franchise(abbr: str) -> str:
    if not isinstance(abbr, str) or not abbr.strip():
        raise UnknownTeamError(f"Missing team abbreviation: {abbr!r}")
    code = ALIASES.get(abbr.strip().upper(), abbr.strip().upper())
    if code not in TEAMS:
        raise UnknownTeamError(f"Unknown team abbreviation: {abbr!r}")
    return code


def _nth_sunday(year: int, month: int, n: int) -> int:
    first = datetime(year, month, 1).weekday()
    return 1 + (6 - first) % 7 + 7 * (n - 1)


def eastern_to_utc(gameday: str, gametime: str) -> str:
    """'2025-09-07', '13:00' (US Eastern wall clock) -> '2025-09-07T17:00:00Z'."""
    local = datetime.strptime(f"{gameday} {gametime}", "%Y-%m-%d %H:%M")
    y = local.year
    dst_start = datetime(y, 3, _nth_sunday(y, 3, 2), 2)
    dst_end = datetime(y, 11, _nth_sunday(y, 11, 1), 2)
    offset = 4 if dst_start <= local < dst_end else 5
    return (local + timedelta(hours=offset)).replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
