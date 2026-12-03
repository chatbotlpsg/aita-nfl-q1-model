"""Build the historical NFL Q1 data foundation (V0.2.0). Free sources only; no Odds API use."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import __version__
from .data_quality import INCLUDED, build_report
from .data_sources import espn, nflverse
from .data_sources.cache import sha256_file, utc_now
from .data_sources.normalize import UnknownTeamError, eastern_to_utc, franchise
from .features import q1_drives, q1_scores, team_profiles

HOLDOUT_SEASON = 2026
OUTPUTS = ["nfl_q1_game_master.parquet", "nfl_q1_team_games.parquet", "nfl_q1_drive_history.parquet",
           "nfl_q1_32_team_scoring_profiles.csv", "nfl_q1_league_distributions.csv",
           "nfl_q1_data_quality_report.json", "nfl_q1_source_manifest.json"]


def _utc(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, utc=True, errors="coerce")


def _int(x):
    return None if pd.isna(x) else int(x)


def classify_game(g, now_utc: datetime) -> tuple[str, str]:
    """Inclusion status for one scheduled REG game (merged schedule + pbp + box score row)."""
    if pd.isna(g.get("home_score")):
        s = "NOT_YET_PLAYED" if g["schedule_kickoff_utc"] > now_utc else "CANCELED_OR_UNPLAYED"
        return s, "no final score in schedule"
    if pd.isna(g.get("pbp_plays")):
        return "NO_PBP", "no play-by-play rows"
    if g["pbp_max_qtr"] < 4:
        return "INCOMPLETE_PBP", f"max qtr {g['pbp_max_qtr']}"
    if g.get("espn_match") is None:
        return "UNVERIFIED_NO_BOX_SCORE", "no ESPN event matched"
    if not g.get("espn_completed"):
        return "BOX_SCORE_NOT_FINAL", str(g.get("espn_status"))
    s = q1_scores.reconcile(g)
    return s, (f"pbp_end={_int(g['q1_home_end_state'])}-{_int(g['q1_away_end_state'])} "
               f"pbp_events={_int(g['q1_home_event_sum'])}-{_int(g['q1_away_event_sum'])} "
               f"espn={_int(g['espn_home_q1'])}-{_int(g['espn_away_q1'])}")


def build(seasons: list[int], data_root: Path = Path("data"), refresh_current: bool = True,
          now_utc: datetime | None = None, log=print) -> dict:
    now_utc = now_utc or datetime.now(timezone.utc)
    generated = utc_now()
    cache = data_root / "raw" / "nflverse"
    out_dir = data_root / "processed" / "history"
    out_dir.mkdir(parents=True, exist_ok=True)
    current = max(seasons)
    sources = []

    games, src = nflverse.load_games(cache, refresh=refresh_current)
    sources.append(src)
    if games["game_id"].duplicated().any():
        raise ValueError(f"Duplicate game_id in schedule: {games.loc[games.game_id.duplicated(), 'game_id'].tolist()}")
    sched = games[games["season"].isin(seasons)]
    non_reg = sched[sched["game_type"] != "REG"]
    sched = sched[sched["game_type"] == "REG"].copy()
    log(f"schedule: {len(sched)} REG games in {seasons[0]}-{seasons[-1]} ({len(non_reg)} non-REG excluded)")

    unknown = []
    for side in ("home", "away"):
        def norm(a, side=side):
            try:
                return franchise(a)
            except UnknownTeamError:
                unknown.append(a)
                return None
        sched[f"{side}_team_raw"] = sched[f"{side}_team"]
        sched[f"{side}_team"] = sched[f"{side}_team_raw"].map(norm)
    sched["schedule_kickoff_utc"] = _utc([eastern_to_utc(d, t) for d, t in zip(sched.gameday, sched.gametime)])

    recon_parts, drive_parts, dedupe_all, drive_stats = [], [], {"exact_duplicates_dropped": 0, "conflicting_duplicate_games": []}, []
    espn_rows = []
    for season in seasons:
        refresh = refresh_current and season == current
        pbp, src = nflverse.load_pbp(season, cache, refresh=refresh)
        sources.append(src)
        pbp = pbp[pbp["season_type"] == "REG"]
        pbp, dd = q1_scores.dedupe_plays(pbp)
        dedupe_all["exact_duplicates_dropped"] += dd["exact_duplicates_dropped"]
        dedupe_all["conflicting_duplicate_games"] += dd["conflicting_duplicate_games"]
        r = q1_scores.reconstruct(pbp)
        r["pbp_sha256"] = src["sha256"]
        recon_parts.append(r)
        dh, ds = q1_drives.drive_history(pbp)
        drive_parts.append(dh)
        drive_stats.append({"season": season, **ds})
        rows, srcs = espn.load_season(season, cache, refresh=refresh)
        sha_by_week = {s["dataset"]: s["sha256"] for s in srcs}
        for row in rows:
            row["espn_season"] = season
            row["espn_sha256"] = sha_by_week[f"espn_scoreboard_{season}_w{row['espn_week']:02d}"]
        espn_rows.extend(rows)
        sources.extend(srcs)
        log(f"{season}: pbp {src['rows']} plays, {len(r)} REG games; ESPN {len(rows)} events")

    recon = pd.concat(recon_parts, ignore_index=True)
    ev = pd.DataFrame(espn_rows)
    ev["espn_home_team"] = ev["espn_home_abbr"].map(lambda a: franchise(a) if isinstance(a, str) else None)
    ev["espn_away_team"] = ev["espn_away_abbr"].map(lambda a: franchise(a) if isinstance(a, str) else None)
    ev = ev.drop_duplicates("espn_event_id")

    df = sched.merge(recon, on="game_id", how="left")
    by_id = ev.set_index("espn_event_id")
    by_teams = ev.set_index(["espn_season", "espn_week", "espn_home_team", "espn_away_team"])
    espn_cols = ["espn_event_id", "espn_kickoff_utc", "espn_completed", "espn_status", "espn_home_q1", "espn_away_q1",
                 "espn_home_final", "espn_away_final", "espn_home_team", "espn_away_team", "espn_sha256"]
    matched = []
    for _, g in df.iterrows():
        hit, how = None, None
        if pd.notna(g["espn"]) and g["espn"] in by_id.index:
            hit, how = by_id.loc[g["espn"]], "espn_id"
        else:
            k = (g["season"], g["week"], g["home_team"], g["away_team"])
            if k in by_teams.index:
                hit, how = by_teams.loc[k], "season_week_teams"
        if hit is not None and isinstance(hit, pd.DataFrame):
            hit = hit.iloc[0]
        rec = {c: (hit.name if c == "espn_event_id" and how == "espn_id" else hit.get(c)) if hit is not None else None
               for c in espn_cols}
        if hit is not None and how == "season_week_teams":
            rec["espn_event_id"] = hit.get("espn_event_id")
        rec["espn_match"] = how
        matched.append(rec)
    df = pd.concat([df.reset_index(drop=True), pd.DataFrame(matched)], axis=1)
    for c in ("espn_home_q1", "espn_away_q1", "espn_home_final", "espn_away_final"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["espn_kickoff_utc"] = _utc(df["espn_kickoff_utc"])

    classified = [classify_game(g, now_utc) for _, g in df.iterrows()]
    df["status"] = [c[0] for c in classified]
    df["detail"] = [c[1] for c in classified]

    # Cross-checks
    df["kickoff_delta_minutes"] = (df["espn_kickoff_utc"] - df["schedule_kickoff_utc"]).dt.total_seconds() / 60
    kf = df[df["status"].isin(INCLUDED) & (df["kickoff_delta_minutes"].abs() > 15)]
    kickoff_flags = [{"game_id": r.game_id, "espn_utc": str(r.espn_kickoff_utc), "nfldata_utc": str(r.schedule_kickoff_utc),
                      "delta_minutes": r.kickoff_delta_minutes} for r in kf.itertuples()]
    matched_ids = set(df["espn_event_id"].dropna().astype(str))
    unmatched = ev[~ev["espn_event_id"].astype(str).isin(matched_ids)]
    espn_unmatched = [{"espn_event_id": r.espn_event_id, "season": r.espn_season, "week": r.espn_week,
                       "game": f"{r.espn_away_team}@{r.espn_home_team}", "espn_status": r.espn_status,
                       "completed": bool(r.espn_completed)} for r in unmatched.itertuples()]
    finals = df[df["status"].isin(INCLUDED)]
    final_flags = finals[(finals.pbp_final_home != finals.home_score) | (finals.pbp_final_away != finals.away_score)
                         | (finals.espn_home_final != finals.home_score) | (finals.espn_away_final != finals.away_score)]
    final_score_flags = [{"game_id": r.game_id, "schedule": f"{_int(r.home_score)}-{_int(r.away_score)}",
                          "pbp": f"{_int(r.pbp_final_home)}-{_int(r.pbp_final_away)}",
                          "espn": f"{_int(r.espn_home_final)}-{_int(r.espn_away_final)}"} for r in final_flags.itertuples()]

    inc = df[df["status"].isin(INCLUDED)].copy()
    # Conservative (earliest credible) kickoff for no-leakage cutoffs: nfldata has 12h errors on some
    # London games; ESPN sometimes records the delayed actual start. Both raw values are kept.
    inc["kickoff_utc"] = inc[["espn_kickoff_utc", "schedule_kickoff_utc"]].min(axis=1)
    inc["kickoff_source"] = "min(espn,nfldata)"
    inc.loc[inc["espn_kickoff_utc"].isna(), "kickoff_source"] = "nfldata_eastern_converted"
    inc.loc[inc["kickoff_delta_minutes"].abs() <= 1, "kickoff_source"] = "espn=nfldata"
    inc["q1_home_points"] = inc["q1_home_end_state"].astype(int)
    inc["q1_away_points"] = inc["q1_away_end_state"].astype(int)
    inc["q1_total"] = inc.q1_home_points + inc.q1_away_points
    inc["q1_margin"] = inc.q1_home_points - inc.q1_away_points
    inc["q1_winner"] = [q1_scores.q1_outcome(h, a) for h, a in zip(inc.q1_home_points, inc.q1_away_points)]
    inc["q1_tie"] = inc["q1_winner"] == "TIE"
    inc["q1_scoreless"] = inc["q1_total"] == 0
    inc["split"] = inc["season"].map(lambda s: "HOLDOUT_2026" if s >= HOLDOUT_SEASON else "TRAIN_2016_2025")
    inc["result_available_utc"] = pd.NaT
    master = inc[["game_id", "season", "week", "game_type", "split", "kickoff_utc", "kickoff_source",
                  "schedule_kickoff_utc", "kickoff_delta_minutes", "home_team", "away_team", "home_team_raw",
                  "away_team_raw", "q1_home_points", "q1_away_points", "q1_total", "q1_margin", "q1_winner",
                  "q1_tie", "q1_scoreless", "home_score", "away_score", "overtime", "status",
                  "q1_home_event_sum", "q1_away_event_sum", "espn_home_q1", "espn_away_q1", "espn_event_id",
                  "espn_match", "score_decrease_events", "q1_defensive_or_st_td", "has_end_q1_row",
                  "result_available_utc", "pbp_sha256", "espn_sha256"]].rename(
        columns={"home_score": "final_home_points", "away_score": "final_away_points",
                 "status": "reconciliation_status"}).sort_values(["season", "week", "kickoff_utc", "game_id"])
    if master["game_id"].duplicated().any():
        raise ValueError("Duplicate game_id in game master")

    tg = team_profiles.team_games(master)
    feats = team_profiles.pregame_features(tg)
    leakage_rows = team_profiles.leakage_violations(feats)
    profiles = team_profiles.scoring_profiles(tg)
    dists = team_profiles.league_distributions(master)
    drives = pd.concat(drive_parts, ignore_index=True)
    drives = drives[drives["game_id"].isin(master["game_id"])]
    for side in ("home", "away"):
        drives[f"{side}_team"] = drives[f"{side}_team_raw"].map(franchise)
    drives["posteam"] = drives["posteam"].map(lambda a: franchise(a) if isinstance(a, str) else None)

    master.to_parquet(out_dir / OUTPUTS[0], index=False)
    tg.to_parquet(out_dir / OUTPUTS[1], index=False)
    drives.to_parquet(out_dir / OUTPUTS[2], index=False)
    profiles.to_csv(out_dir / OUTPUTS[3], index=False)
    dists.to_csv(out_dir / OUTPUTS[4], index=False)
    feats.to_parquet(out_dir / "nfl_q1_pregame_features_v0.parquet", index=False)
    coverage = df[["game_id", "season", "week", "status", "detail"]]
    coverage.to_csv(out_dir / "nfl_q1_coverage_ledger.csv", index=False)

    report = build_report(coverage=coverage, master=master, dedupe=dedupe_all, drive_stats=drive_stats,
                          leakage_rows=leakage_rows, kickoff_flags=kickoff_flags, final_score_flags=final_score_flags,
                          espn_unmatched=espn_unmatched,
                          unknown_teams=sorted(set(unknown)), generated_at_utc=generated, seasons=seasons)
    (out_dir / OUTPUTS[5]).write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")

    produced = OUTPUTS[:6] + ["nfl_q1_pregame_features_v0.parquet", "nfl_q1_coverage_ledger.csv"]
    manifest = {"schema_version": "0.2.0", "package_version": __version__, "generated_at_utc": generated,
                "seasons": seasons, "holdout_season": HOLDOUT_SEASON, "odds_api_credits_used": 0,
                "sources": [{k: v for k, v in s.items() if k != "cached"} | {"cache_hit": s.get("cached")} for s in sources],
                "outputs": {name: {"sha256": sha256_file(out_dir / name), "bytes": (out_dir / name).stat().st_size}
                            for name in produced},
                "note": "Raw and processed data stay under data/ (gitignored); provider terms apply."}
    (out_dir / OUTPUTS[6]).write_text(json.dumps(manifest, indent=2, default=str) + "\n", encoding="utf-8")
    log(f"wrote {len(produced) + 1} files to {out_dir}")
    return report
