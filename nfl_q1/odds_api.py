"""Read-only client for The Odds API v4 with a hard credit guard.

Scope (research only):
- Verify the API key and quota using endpoints that cost 0 credits.
- Fetch pregame / historical first-quarter quotes for bounded, explicitly
  budgeted pilots, saving the raw response with provenance.

Out of scope (owned by other agents): closing-line collection and
verification (Muse), EV, CLV, paper selection and grading (Trading Agent).
Nothing here places orders. The API key is never printed, logged or saved.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://api.the-odds-api.com"
NFL = "americanfootball_nfl"
KEY_NAMES = ("ODDS_API_KEY", "ODDS_API")  # matched case-insensitively
Q1_MARKETS = ("h2h_q1", "h2h_3_way_q1", "spreads_q1", "totals_q1")
DEFAULT_SNAPSHOT_DIR = Path("data") / "raw" / "odds_api"
# Phase 2 (2026-12-03): no paid calls authorized. The CLI refuses --execute while True.
# Research/backtesting use only; production forecasts must never read current prices.
PAID_CALLS_FROZEN = True

# (status, headers, body). Injectable so tests never touch the network.
Transport = Callable[[str, float], tuple[int, dict, bytes]]


class OddsApiError(RuntimeError):
    """Error whose message never contains the API key."""


class CreditGuardError(OddsApiError):
    """A paid request was refused before anything was sent."""


# ---------------------------------------------------------------- key loading

def parse_dotenv(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        name, sep, value = line.partition("=")
        name = name.strip()
        if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        values[name] = value
    return values


def load_api_key(env_file: Path | None = Path(".env"), environ: dict | None = None) -> tuple[str, str]:
    """Return (key, source). Process environment wins over the .env file."""
    environ = os.environ if environ is None else environ
    candidates: list[tuple[str, str, str]] = []
    upper_env = {k.upper(): (k, v) for k, v in environ.items()}
    for name in KEY_NAMES:
        if name in upper_env:
            k, v = upper_env[name]
            candidates.append((v, f"environment variable {k}", k))
    if env_file is not None and env_file.is_file():
        file_vals = {k.upper(): (k, v) for k, v in parse_dotenv(env_file.read_text(encoding="utf-8-sig")).items()}
        for name in KEY_NAMES:
            if name in file_vals:
                k, v = file_vals[name]
                candidates.append((v, f"{env_file.name} ({k})", k))
    for value, source, _ in candidates:
        value = value.strip()
        if value:
            if re.search(r"\s", value):
                raise OddsApiError(f"API key from {source} contains whitespace")
            return value, source
    raise OddsApiError(
        "No Odds API key found. Set ODDS_API_KEY (or odds_api) in .env or the environment.")


# ------------------------------------------------------------------- costs

def _count(csv: str) -> int:
    items = [x.strip() for x in csv.split(",") if x.strip()]
    if not items or len(set(items)) != len(items):
        raise ValueError(f"Invalid or duplicate list: {csv!r}")
    return len(items)


def estimate_cost(kind: str, markets: str = "", regions: str = "") -> int:
    """Upper-bound credit cost per The Odds API v4 documented usage rules."""
    if kind in ("sports", "events"):
        return 0
    if kind == "event_odds":
        return _count(markets) * _count(regions)
    if kind == "historical_events":
        return 1
    if kind == "historical_event_odds":
        return 10 * _count(markets) * _count(regions)
    raise ValueError(f"Unknown request kind {kind!r}")


# ------------------------------------------------------------------ client

@dataclass
class Quota:
    remaining: int | None = None
    used: int | None = None
    last: int | None = None

    @classmethod
    def from_headers(cls, headers: dict) -> "Quota":
        h = {k.lower(): v for k, v in headers.items()}

        def num(name):
            try:
                return int(float(h[name]))
            except (KeyError, TypeError, ValueError):
                return None
        return cls(num("x-requests-remaining"), num("x-requests-used"), num("x-requests-last"))


@dataclass
class Result:
    kind: str
    path: str
    params: dict  # never contains the key
    retrieved_at_utc: str
    status: int
    quota: Quota
    estimated_cost: int
    body: bytes
    data: object = field(repr=False, default=None)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.body).hexdigest()


def _urllib_transport(url: str, timeout: float) -> tuple[int, dict, bytes]:
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "aita-nfl-q1-research/0.1"})
    try:
        with urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except HTTPError as e:
        return e.code, dict(e.headers.items()) if e.headers else {}, e.read() or b""


class OddsApiClient:
    def __init__(self, api_key: str, transport: Transport | None = None,
                 base_url: str = BASE_URL, timeout: float = 30.0):
        if not api_key:
            raise OddsApiError("Empty API key")
        self._key = api_key
        self._transport = transport or _urllib_transport
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.last_quota: Quota | None = None

    def _scrub(self, text: str) -> str:
        return text.replace(self._key, "[REDACTED]")

    def _get(self, kind: str, path: str, params: dict, *, max_credits: int = 0,
             allow_paid: bool = False, markets: str = "", regions: str = "") -> Result:
        cost = estimate_cost(kind, markets, regions)
        if cost > 0:
            if not allow_paid:
                raise CreditGuardError(f"{kind} costs up to {cost} credits; refused without --execute")
            if cost > max_credits:
                raise CreditGuardError(f"{kind} costs up to {cost} credits, above --max-credits {max_credits}")
            if self.last_quota and self.last_quota.remaining is not None and cost > self.last_quota.remaining:
                raise CreditGuardError(f"{kind} costs up to {cost} credits; only {self.last_quota.remaining} remain")
        clean = {k: v for k, v in params.items() if v not in (None, "")}
        url = f"{self.base_url}{path}?{urlencode({**clean, 'apiKey': self._key})}"
        retrieved = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        try:
            status, headers, body = self._transport(url, self.timeout)
        except (URLError, OSError) as e:
            raise OddsApiError(self._scrub(f"Network error calling {path}: {e}")) from None
        quota = Quota.from_headers(headers)
        if quota.remaining is not None:
            self.last_quota = quota
        if status != 200:
            msg = self._scrub(body.decode("utf-8", "replace"))[:500]
            raise OddsApiError(f"HTTP {status} from {path}: {msg}")
        try:
            data = json.loads(body)
        except ValueError:
            raise OddsApiError(f"Non-JSON response from {path}") from None
        return Result(kind, path, clean, retrieved, status, quota, cost, body, data)

    # Free (0 credits)
    def sports(self, include_all: bool = False) -> Result:
        return self._get("sports", "/v4/sports", {"all": "true" if include_all else None})

    def events(self, sport: str = NFL) -> Result:
        return self._get("events", f"/v4/sports/{quote(sport)}/events", {"dateFormat": "iso"})

    # Paid (guarded)
    def event_odds(self, event_id: str, markets: str, regions: str, *, max_credits: int,
                   allow_paid: bool, sport: str = NFL, bookmakers: str = "") -> Result:
        return self._get("event_odds", f"/v4/sports/{quote(sport)}/events/{quote(event_id)}/odds",
                         {"regions": regions, "markets": markets, "bookmakers": bookmakers,
                          "oddsFormat": "american", "dateFormat": "iso"},
                         max_credits=max_credits, allow_paid=allow_paid, markets=markets, regions=regions)

    def historical_events(self, date: str, *, max_credits: int, allow_paid: bool, sport: str = NFL) -> Result:
        return self._get("historical_events", f"/v4/historical/sports/{quote(sport)}/events",
                         {"date": date, "dateFormat": "iso"}, max_credits=max_credits, allow_paid=allow_paid)

    def historical_event_odds(self, event_id: str, date: str, markets: str, regions: str, *,
                              max_credits: int, allow_paid: bool, sport: str = NFL,
                              bookmakers: str = "") -> Result:
        return self._get("historical_event_odds",
                         f"/v4/historical/sports/{quote(sport)}/events/{quote(event_id)}/odds",
                         {"date": date, "regions": regions, "markets": markets, "bookmakers": bookmakers,
                          "oddsFormat": "american", "dateFormat": "iso"},
                         max_credits=max_credits, allow_paid=allow_paid, markets=markets, regions=regions)


# ------------------------------------------------------------ slate helpers

def parse_utc(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"Timestamp without time zone: {ts!r}")
    return dt.astimezone(timezone.utc)


def _nth_sunday(year: int, month: int, n: int) -> int:
    first = datetime(year, month, 1).weekday()  # Mon=0 .. Sun=6
    return 1 + (6 - first) % 7 + 7 * (n - 1)


def to_chicago(dt_utc: datetime) -> tuple[datetime, str]:
    """US Central time (DST: 2nd Sun Mar 2:00 local to 1st Sun Nov 2:00 local)."""
    y = dt_utc.year
    dst_start = datetime(y, 3, _nth_sunday(y, 3, 2), 8, tzinfo=timezone.utc)   # 2:00 CST
    dst_end = datetime(y, 11, _nth_sunday(y, 11, 1), 7, tzinfo=timezone.utc)   # 2:00 CDT
    dst = dst_start <= dt_utc < dst_end
    offset = timedelta(hours=-5 if dst else -6)
    return (dt_utc + offset).replace(tzinfo=timezone(offset)), "CDT" if dst else "CST"


def events_on_chicago_date(events: list, local_date: str) -> list:
    return [e for e in events if to_chicago(parse_utc(e["commence_time"]))[0].date().isoformat() == local_date]


SCAN_FIELDS = ["event_id", "kickoff_utc", "kickoff_chicago", "home_team", "away_team", "period",
               "bookmaker", "market", "side", "point", "american_odds", "market_last_update_utc",
               "snapshot_utc", "capture_type", "raw_sha256"]


def flatten_event_odds(data: dict, snapshot_utc: str, raw_sha256: str) -> list[dict]:
    """One row per outcome exactly as quoted. No devig, no fair price, no EV."""
    kick = parse_utc(data["commence_time"])
    local, abbr = to_chicago(kick)
    rows = []
    for book in data.get("bookmakers", []):
        for market in book.get("markets", []):
            for o in market.get("outcomes", []):
                rows.append({
                    "event_id": data["id"], "kickoff_utc": data["commence_time"],
                    "kickoff_chicago": local.strftime("%Y-%m-%d %H:%M ") + abbr,
                    "home_team": data["home_team"], "away_team": data["away_team"], "period": "Q1",
                    "bookmaker": book.get("key"), "market": market.get("key"), "side": o.get("name"),
                    "point": o.get("point", ""), "american_odds": o.get("price"),
                    "market_last_update_utc": market.get("last_update", book.get("last_update", "")),
                    "snapshot_utc": snapshot_utc,
                    "capture_type": "pregame_snapshot" if parse_utc(snapshot_utc) < kick else "POST_KICK",
                    "raw_sha256": raw_sha256,
                })
    return rows


# --------------------------------------------------------------- provenance

def save_snapshot(result: Result, root: Path = DEFAULT_SNAPSHOT_DIR) -> Path:
    """Write raw response bytes plus a provenance envelope. Refuses overwrite."""
    stamp = result.retrieved_at_utc.replace(":", "").replace("-", "").replace(".", "_")
    out_dir = root / result.kind
    out_dir.mkdir(parents=True, exist_ok=True)
    base = out_dir / f"{stamp}_{result.sha256[:12]}"
    meta = {
        "source": "the-odds-api.com v4", "kind": result.kind, "path": result.path,
        "params": result.params, "retrieved_at_utc": result.retrieved_at_utc,
        "http_status": result.status, "estimated_cost": result.estimated_cost,
        "quota": vars(result.quota), "raw_sha256": result.sha256,
        "raw_file": base.with_suffix(".raw.json").name,
        "capture_type": "historical_snapshot" if result.kind.startswith("historical") else "pregame_snapshot_or_reference",
        "note": "Raw provider data; not a verified close, not CLV, not a recommendation. Do not commit.",
    }
    with open(base.with_suffix(".raw.json"), "xb") as f:
        f.write(result.body)
    with open(base.with_suffix(".meta.json"), "x", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    return base.with_suffix(".meta.json")
