"""Kickoff-slate classification (America/Chicago) and slate-level handoff packaging.

Slates come from actual kickoff times, never from hardcoded matchup lists. Classification order:
SPECIAL dates (Thanksgiving, Black Friday, Christmas Eve/Day, New Year's Day, configurable extra
dates) -> INTERNATIONAL (local kickoff before `international_before`) -> weekday windows. Any kickoff
that fits no standard window (Tuesday/Wednesday/Friday games, a postponed game moved to a new day)
is SPECIAL. Every game maps to exactly one (slate_date, slate_class) key; FULL_WEEK is a separate,
explicit research archive and never an operational slate.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from . import boards

TZ = "America/Chicago"
OPERATIONAL = ("TNF", "SUN_EARLY", "SUN_LATE", "SNF", "MNF", "SAT_EARLY", "SAT_LATE", "SAT_NIGHT",
               "INTERNATIONAL", "SPECIAL")
ALL_CLASSES = OPERATIONAL + ("FULL_WEEK",)


@dataclass(frozen=True)
class SlateWindows:
    """Local (America/Chicago) kickoff windows in decimal hours, [start, end)."""
    international_before: float = 11.0      # 8:30 AM CT London / 9:30 AM Germany etc.
    sun_early: tuple = (11.0, 14.0)         # noon CT window
    sun_late: tuple = (14.0, 18.0)          # 3:05 / 3:25 CT
    snf_from: float = 18.0
    sat_early: tuple = (11.0, 14.0)
    sat_late: tuple = (14.0, 18.0)
    sat_night_from: float = 18.0
    primetime_from: float = 17.0            # TNF / MNF (incl. 5:15 PM CT MNF doubleheader); earlier -> SPECIAL
    extra_special_dates: tuple = ()          # ISO dates, e.g. league-announced special windows

    @classmethod
    def from_json(cls, path: Path) -> "SlateWindows":
        d = json.loads(Path(path).read_text())
        for k in ("sun_early", "sun_late", "sat_early", "sat_late", "extra_special_dates"):
            if k in d:
                d[k] = tuple(d[k])
        return cls(**d)


def thanksgiving(year: int) -> date:
    first = date(year, 11, 1)
    return date(year, 11, 1 + (3 - first.weekday()) % 7 + 21)  # 4th Thursday


def special_dates(year: int, windows: SlateWindows) -> set[date]:
    tg = thanksgiving(year)
    out = {tg, date.fromordinal(tg.toordinal() + 1), date(year, 12, 24), date(year, 12, 25), date(year, 1, 1)}
    return out | {date.fromisoformat(d) for d in windows.extra_special_dates}


def to_local(kickoff_utc) -> pd.Timestamp:
    ts = pd.Timestamp(kickoff_utc)
    ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts
    return ts.tz_convert(TZ)


def classify(kickoff_utc, windows: SlateWindows = SlateWindows()) -> tuple[str, str]:
    """Return (slate_class, local slate date YYYY-MM-DD) for one kickoff."""
    if pd.isna(kickoff_utc):
        raise ValueError("Game has no kickoff time (postponed/TBD); it cannot be assigned to a slate")
    lt = to_local(kickoff_utc)
    d, hour, dow = lt.date(), lt.hour + lt.minute / 60, lt.dayofweek  # Mon=0
    key = d.isoformat()
    if d in special_dates(d.year, windows):
        return "SPECIAL", key
    if hour < windows.international_before:
        return "INTERNATIONAL", key
    inside = lambda w: w[0] <= hour < w[1]
    if dow == 6:
        if inside(windows.sun_early):
            return "SUN_EARLY", key
        if inside(windows.sun_late):
            return "SUN_LATE", key
        if hour >= windows.snf_from:
            return "SNF", key
    elif dow == 5:
        if inside(windows.sat_early):
            return "SAT_EARLY", key
        if inside(windows.sat_late):
            return "SAT_LATE", key
        if hour >= windows.sat_night_from:
            return "SAT_NIGHT", key
    elif dow == 3 and hour >= windows.primetime_from:
        return "TNF", key
    elif dow == 0 and hour >= windows.primetime_from:
        return "MNF", key
    return "SPECIAL", key


def assign(games: pd.DataFrame, windows: SlateWindows = SlateWindows()) -> pd.DataFrame:
    """Add slate_class, slate_date, slate_key; each game gets exactly one operational slate."""
    g = games.copy()
    g["kickoff_utc"] = pd.to_datetime(g.kickoff_utc, utc=True)
    if g.game_id.duplicated().any():
        raise ValueError(f"Duplicate game_id: {sorted(g.game_id[g.game_id.duplicated()])}")
    cls = [classify(k, windows) for k in g.kickoff_utc]
    g["slate_class"] = [c for c, _ in cls]
    g["slate_date"] = [d for _, d in cls]
    g["slate_key"] = g.slate_date.str.replace("-", "").str[4:] + "_" + g.slate_class
    return g.sort_values(["kickoff_utc", "game_id"]).reset_index(drop=True)


def slate_table(games: pd.DataFrame) -> pd.DataFrame:
    a = assign(games)
    return (a.groupby(["slate_key", "slate_class", "slate_date"], sort=False)
             .agg(games=("game_id", "size"), first_kickoff_utc=("kickoff_utc", "min"), last_kickoff_utc=("kickoff_utc", "max"),
                  game_ids=("game_id", list)).reset_index())


# ----------------------------------------------------------------------------------------------
# Packaging helpers shared by split-handoff and per-slate generation

def utc_str(ts) -> str:
    return pd.Timestamp(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def filter_csv(data: bytes, ids: set[str]) -> bytes:
    """Keep the header and rows whose first field (game_id) is in ids. Row bytes are untouched,
    so every probability in a child package is byte-identical to the parent."""
    lines = data.decode("utf-8").split("\n")
    header, rows = lines[0], [l for l in lines[1:] if l]
    if header.split(",", 1)[0] != "game_id":
        raise ValueError("First CSV column must be game_id")
    kept = [l for l in rows if l.split(",", 1)[0] in ids]
    return ("\n".join([header, *kept]) + "\n").encode("utf-8")


def package_name(season: int, week: int, slate_date: str, slate_class: str, model_version: str, run_id: str) -> str:
    return f"NFL_Q1_{season}_W{week:02d}_{slate_date[5:7]}{slate_date[8:10]}_{slate_class}_V{model_version.replace('.', '')}_{run_id}.zip"


def write_zip(payload: dict[str, bytes], path: Path, entry_time: str) -> tuple[Path, str]:
    """Seven files, SHA256SUMS recomputed, deterministic archive, never overwrites."""
    files = dict(payload)
    files["SHA256SUMS.txt"] = "".join(f"{hashlib.sha256(files[n]).hexdigest()}  {n}\n" for n in boards.REQUIRED[:6]).encode()
    boards.write_zip(files, path, entry_time)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


INDEX_FIELDS = ["path", "season", "week", "slate_class", "slate_date", "game_count", "game_ids", "first_kickoff_utc",
                "prediction_cutoff_utc", "forecast_freeze_utc", "package_created_at_utc", "model_version", "run_id",
                "parent_run_id", "parent_zip_sha256", "provenance", "zip_sha256"]


def append_index(row: dict, index: Path) -> None:
    """Local slate index (outside every ZIP). Append-only CSV."""
    index.parent.mkdir(parents=True, exist_ok=True)
    new = not index.exists()
    with open(index, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=INDEX_FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in INDEX_FIELDS})


def provenance_status(kickoff_utc, package_created: pd.Timestamp, parent_anchor_utc: pd.Timestamp | None,
                      parent_freeze: pd.Timestamp | None = None) -> str:
    """Pregame status of one game in a child package.
    PREGAME_VERIFIED: an independent (third-party) timestamp of the parent forecast precedes kickoff.
    PREGAME_UNVERIFIED: forecast frozen before kickoff by its own metadata, no independent anchor.
    RETROSPECTIVE: no evidence the forecast existed before kickoff."""
    k = pd.Timestamp(kickoff_utc)
    if parent_anchor_utc is not None and parent_anchor_utc < k:
        return "PREGAME_VERIFIED"
    if package_created < k or (parent_freeze is not None and parent_freeze < k and package_created < k):
        return "PREGAME_UNVERIFIED"
    return "RETROSPECTIVE"


# ----------------------------------------------------------------------------------------------
# Split an existing frozen weekly handoff into operational slate packages (no re-simulation)

@dataclass
class SplitResult:
    slate_key: str
    slate_class: str
    slate_date: str
    path: Path
    zip_sha256: str
    run_id: str
    game_ids: list
    matchups: list
    provenance: dict = field(default_factory=dict)


def read_parent(source: Path) -> tuple[bytes, dict[str, bytes]]:
    raw = Path(source).read_bytes()
    z = zipfile.ZipFile(io.BytesIO(raw))
    names = z.namelist()
    if sorted(names) != sorted(boards.REQUIRED) or len(set(names)) != 7:
        raise ValueError("Parent is not an exact seven-file handoff")
    if z.testzip() is not None:
        raise ValueError("Parent CRC failure")
    files = {n: z.read(n) for n in names}
    for line in files["SHA256SUMS.txt"].decode().splitlines():
        h, n = line.split("  ", 1)
        if hashlib.sha256(files[n]).hexdigest() != h:
            raise ValueError(f"Parent checksum mismatch: {n}")
    return raw, files


def reconcile(parent_games: pd.DataFrame, schedule: pd.DataFrame) -> list[str]:
    """Parent games must match the schedule (id, home, away, kickoff); returns list of problems."""
    s = schedule.set_index("game_id")
    problems = []
    for g in parent_games.itertuples():
        if g.game_id not in s.index:
            problems.append(f"{g.game_id}: not in schedule")
            continue
        r = s.loc[g.game_id]
        if (r.home_team, r.away_team) != (g.home_team, g.away_team):
            problems.append(f"{g.game_id}: teams {g.away_team}@{g.home_team} vs schedule {r.away_team}@{r.home_team}")
        if pd.Timestamp(r.kickoff_utc) != pd.Timestamp(g.kickoff_utc):
            problems.append(f"{g.game_id}: kickoff {g.kickoff_utc} vs schedule {r.kickoff_utc}")
    missing = sorted(set(s.index) - set(parent_games.game_id))
    problems += [f"{gid}: in schedule but not in parent forecast" for gid in missing]
    return problems


def split_handoff(source: Path, out_root: Path = Path("handoffs"), schedule: pd.DataFrame | None = None,
                  created_at: pd.Timestamp | None = None, parent_anchor_utc: str | None = None,
                  parent_anchor_ref: str | None = None, windows: SlateWindows = SlateWindows(),
                  index: Path | None = None, only: tuple[str, ...] | None = None) -> list[SplitResult]:
    source = Path(source)
    raw, files = read_parent(source)
    parent_sha = hashlib.sha256(raw).hexdigest()
    pm = json.loads(files["MODEL_MANIFEST.json"]); pdq = json.loads(files["DATA_QUALITY_REPORT.json"])
    full = pd.read_csv(io.BytesIO(files["FULL_SLATE_BOARD.csv"]), dtype={"game_id": str})
    full["kickoff_utc"] = pd.to_datetime(full.kickoff_utc, utc=True)
    if schedule is not None:
        problems = reconcile(full, schedule)
        if problems:
            raise ValueError("Schedule reconciliation failed: " + "; ".join(problems))
    created = pd.Timestamp(created_at) if created_at is not None else pd.Timestamp.now(tz="UTC").floor("s")
    anchor = pd.Timestamp(parent_anchor_utc) if parent_anchor_utc else None
    freeze = pd.Timestamp(pm["generated_at_utc"])
    a = assign(full, windows)
    results = []
    for key, grp in a.groupby("slate_key", sort=False):
        cls, sdate = grp.slate_class.iloc[0], grp.slate_date.iloc[0]
        if only and cls not in only:
            continue
        ids = list(grp.game_id); idset = set(ids)
        first = grp.kickoff_utc.min()
        prov = {g: provenance_status(k, created, anchor, freeze) for g, k in zip(grp.game_id, grp.kickoff_utc)}
        basis = f"{pm['run_id']}|{parent_sha}|{key}|{','.join(ids)}"
        if anchor is not None:  # an anchored re-split is a distinct package, never an overwrite
            basis += f"|anchor={utc_str(anchor)}|{parent_anchor_ref or ''}"
        run_id = hashlib.sha256(basis.encode()).hexdigest()[:16]
        payload = {n: filter_csv(files[n], idset) for n in boards.REQUIRED[:4]}
        m = dict(pm)
        m.update({
            "run_id": run_id, "slate_class": cls, "slate_date_chicago": sdate, "slate_key": key,
            "slate_timezone": TZ, "slate_first_kickoff_utc": utc_str(first),
            "slate_dates_utc": sorted({utc_str(k)[:10] for k in grp.kickoff_utc}),
            "expected_game_ids": ids, "expected_game_count": len(ids), "priced_game_count": len(ids),
            "package_type": "SLATE_SPLIT_FROM_FROZEN_PARENT", "resimulated": False,
            "parent": {"zip_name": source.name, "zip_sha256": parent_sha, "run_id": pm["run_id"],
                       "manifest_sha256": hashlib.sha256(files["MODEL_MANIFEST.json"]).hexdigest(),
                       "expected_game_count": pm["expected_game_count"]},
            "timestamps": {
                "forecast_freeze_utc": pm["generated_at_utc"],
                "forecast_freeze_basis": "parent --frozen-at label (parent manifest generated_at_utc)",
                "prediction_cutoff_utc": utc_str(full.kickoff_utc.min()),
                "data_cutoff_utc": pm["data_cutoff_utc"],
                "package_created_at_utc": utc_str(created),
            },
            "pregame_provenance": {
                "parent_independent_anchor_utc": utc_str(anchor) if anchor is not None else None,
                "parent_independent_anchor_ref": parent_anchor_ref,
                "games": prov,
            },
        })
        dq = dict(pdq)
        games = [g for g in pdq["games"] if g["game_id"] in idset]
        dq.update({"run_id": run_id, "parent_run_id": pm["run_id"], "slate_class": cls, "slate_date_chicago": sdate,
                   "coverage": {"expected_games": len(ids), "priced_games": len(games), "parent_games": pm["expected_game_count"]},
                   "blocking_flags": [] if len(games) == len(ids) else ["INCOMPLETE_SLATE"],
                   "convergence_state": {**pdq.get("convergence_state", {}),
                                         "max_mc_se_tie": max(g["mc_se_tie"] for g in games)},
                   "pregame_provenance": prov, "games": games})
        if any(v != "PREGAME_VERIFIED" for v in prov.values()):
            dq["global_warnings"] = list(pdq["global_warnings"]) + [
                "PROVENANCE: parent forecast has no independent pregame timestamp; games marked PREGAME_UNVERIFIED "
                "or RETROSPECTIVE are not prospective performance evidence."]
        payload["MODEL_MANIFEST.json"] = (json.dumps(m, indent=2, sort_keys=True, default=str) + "\n").encode()
        payload["DATA_QUALITY_REPORT.json"] = (json.dumps(dq, indent=2, sort_keys=True, default=str) + "\n").encode()
        for n in boards.REQUIRED[:4]:
            got = set(pd.read_csv(io.BytesIO(payload[n]), dtype={"game_id": str}).game_id)
            if got != idset:
                raise AssertionError(f"{n}: game ids {got} != slate {idset}")
        name = package_name(pm["season"], pm["week"], sdate, cls, pm["model_version"], run_id)
        path = Path(out_root) / str(pm["season"]) / f"W{pm['week']:02d}" / name
        path, zsha = write_zip(payload, path, pm["generated_at_utc"])
        matchups = [f"{r.away_team} @ {r.home_team}" for r in grp.itertuples()]
        res = SplitResult(key, cls, sdate, path, zsha, run_id, ids, matchups, prov)
        results.append(res)
        if index is not None:
            append_index({"path": str(path.resolve()), "season": pm["season"], "week": pm["week"], "slate_class": cls,
                          "slate_date": sdate, "game_count": len(ids), "game_ids": ";".join(ids),
                          "first_kickoff_utc": utc_str(first), "prediction_cutoff_utc": m["timestamps"]["prediction_cutoff_utc"],
                          "forecast_freeze_utc": pm["generated_at_utc"], "package_created_at_utc": utc_str(created),
                          "model_version": pm["model_version"], "run_id": run_id, "parent_run_id": pm["run_id"],
                          "parent_zip_sha256": parent_sha, "provenance": ";".join(sorted(set(prov.values()))),
                          "zip_sha256": zsha}, index)
    return results


# ----------------------------------------------------------------------------------------------
# Prospective generation: one independently frozen handoff per kickoff slate (default workflow)

def select_slates(schedule: pd.DataFrame, classes: tuple[str, ...] | None, windows: SlateWindows = SlateWindows()):
    a = assign(schedule.dropna(subset=["kickoff_utc"]), windows)
    for key, grp in a.groupby("slate_key", sort=False):
        if classes is None or grp.slate_class.iloc[0] in classes:
            yield key, grp


def generate_slate_handoffs(data: dict, cfg, season: int, week: int, classes: tuple[str, ...] | None, sims: int,
                            validation_summary: dict, out_root: Path = Path("handoffs"), index: Path | None = None,
                            schedule: pd.DataFrame | None = None, windows: SlateWindows = SlateWindows(),
                            clock=lambda: pd.Timestamp.now(tz="UTC").floor("s"), log=print) -> list[dict]:
    """Each slate is fitted and frozen independently with prediction cutoff = its first kickoff and
    training data = games completed before the actual freeze time. A slate whose first kickoff has
    passed is refused (no post-kickoff prospective generation). FULL_WEEK packages all games at once."""
    schedule = boards.load_schedule(season, week) if schedule is None else schedule
    unscheduled = schedule[schedule.kickoff_utc.isna()]
    if not unscheduled.empty:
        log(f"Skipping games with no kickoff time (postponed/TBD): {list(unscheduled.game_id)}")
    if classes == ("FULL_WEEK",):
        sched = schedule.dropna(subset=["kickoff_utc"])
        groups = [("FULL_WEEK", sched.assign(slate_class="FULL_WEEK",
                                             slate_date=to_local(sched.kickoff_utc.min()).date().isoformat()))]
    else:
        groups = list(select_slates(schedule, classes, windows))
    out = []
    for key, grp in groups:
        cls, sdate = grp.slate_class.iloc[0], grp.slate_date.iloc[0]
        first = grp.kickoff_utc.min()
        started = clock()
        if started >= first:
            log(f"REFUSED {key}: first kickoff {utc_str(first)} has passed; post-kickoff prospective generation is not allowed")
            out.append({"slate_key": key, "status": "REFUSED_POST_KICKOFF"})
            continue
        if grp.home_score.notna().any() if "home_score" in grp else False:
            raise ValueError(f"{key}: slate contains completed games")
        b = boards.build_boards(data, cfg, season, week, sims, None, validation_summary, log=log, slate=grp)
        m, dq = b["MODEL_MANIFEST.json"], b["DATA_QUALITY_REPORT.json"]
        created = clock()
        if created >= first:
            raise ValueError(f"{key}: package creation {utc_str(created)} reached kickoff; refused")
        m.update({"slate_class": cls, "slate_date_chicago": sdate, "slate_key": key, "slate_timezone": TZ,
                  "slate_first_kickoff_utc": utc_str(first), "package_type": "SLATE_FORECAST" if cls != "FULL_WEEK" else "FULL_WEEK_RESEARCH_ARCHIVE",
                  "resimulated": True,
                  "timestamps": {"build_started_at_utc": utc_str(started), "prediction_cutoff_utc": utc_str(first),
                                 "data_cutoff_utc": m["data_cutoff_utc"], "forecast_freeze_utc": m["generated_at_utc"],
                                 "forecast_freeze_basis": "wall clock when simulation finished",
                                 "package_created_at_utc": utc_str(created),
                                 "completion_buffer_hours": boards.COMPLETION_BUFFER.total_seconds() / 3600},
                  "pregame_provenance": {"games": {g: "PREGAME_UNVERIFIED" for g in grp.game_id},
                                         "note": "Frozen before kickoff by its own clock; becomes PREGAME_VERIFIED only with an independent timestamp of the ZIP hash."}})
        dq.update({"slate_class": cls, "slate_date_chicago": sdate})
        files = boards.serialize(b)
        name = package_name(season, week, sdate, cls, m["model_version"], m["run_id"])
        path = Path(out_root) / str(season) / f"W{week:02d}" / name
        boards.write_zip(files, path, m["generated_at_utc"])
        zsha = hashlib.sha256(path.read_bytes()).hexdigest()
        row = {"path": str(path.resolve()), "season": season, "week": week, "slate_class": cls, "slate_date": sdate,
               "game_count": len(grp), "game_ids": ";".join(grp.game_id), "first_kickoff_utc": utc_str(first),
               "prediction_cutoff_utc": utc_str(first), "forecast_freeze_utc": m["generated_at_utc"],
               "package_created_at_utc": utc_str(created), "model_version": m["model_version"], "run_id": m["run_id"],
               "parent_run_id": "", "parent_zip_sha256": "", "provenance": "PREGAME_UNVERIFIED", "zip_sha256": zsha}
        if index is not None:
            append_index(row, index)
        log(f"WROTE {path} sha256={zsha}")
        out.append({**row, "slate_key": key, "status": "WRITTEN"})
    return out
