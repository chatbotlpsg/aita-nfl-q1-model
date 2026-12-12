import argparse
import json
import sys
from pathlib import Path
from . import __version__
from .core import TEAMS, demo_simulate
from .handoff import export_demo


def _add_odds_commands(sub):
    odds = sub.add_parser("odds", help="The Odds API research layer (read-only, credit-guarded)")
    odds.add_argument("--env-file", type=Path, default=Path(".env"))
    osub = odds.add_subparsers(dest="odds_command", required=True)

    osub.add_parser("check", help="Verify the API key and quota (0 credits)")
    ev = osub.add_parser("events", help="List upcoming NFL events (0 credits)")
    ev.add_argument("--save", action="store_true", help="Save raw response under data/raw/odds_api")

    def paid(p, historical_date=False, event=True):
        if event:
            p.add_argument("--event-id", required=True)
            p.add_argument("--markets", default="spreads_q1")
            p.add_argument("--regions", default="us")
            p.add_argument("--bookmakers", default="")
        if historical_date:
            p.add_argument("--date", required=True, help="Snapshot time, ISO 8601 UTC e.g. 2025-09-07T16:00:00Z")
        p.add_argument("--max-credits", type=int, default=0, help="Hard ceiling for this request")
        p.add_argument("--execute", action="store_true", help="Actually send the paid request (default: dry run)")

    sc = osub.add_parser("scan", help="Current Q1 odds for every game on a Chicago-local date (paid)")
    sc.add_argument("--date", help="Local date YYYY-MM-DD in America/Chicago (default: next Sunday)")
    sc.add_argument("--markets", default="h2h_q1,h2h_3_way_q1,spreads_q1,totals_q1")
    sc.add_argument("--regions", default="us")
    sc.add_argument("--bookmakers", default="")
    sc.add_argument("--max-credits", type=int, default=0, help="Hard ceiling for the WHOLE scan")
    sc.add_argument("--execute", action="store_true", help="Actually spend credits (default: dry run)")
    paid(osub.add_parser("event-odds", help="Current pregame odds for one event (paid)"))
    paid(osub.add_parser("historical-events", help="Historical NFL event list at a time (1 credit)"),
         historical_date=True, event=False)
    paid(osub.add_parser("historical-event-odds", help="Historical odds for one event (10 x markets x regions)"),
         historical_date=True)


def _run_odds(args) -> int:
    from .odds_api import (OddsApiClient, OddsApiError, CreditGuardError, NFL, estimate_cost,
                           load_api_key, save_snapshot)
    from .odds_api import PAID_CALLS_FROZEN
    cmd = args.odds_command
    if getattr(args, "execute", False) and PAID_CALLS_FROZEN:
        print("REFUSED (no request sent): paid Odds API calls are frozen for Phase 2 "
              "(nfl_q1/odds_api.py PAID_CALLS_FROZEN). Owner authorization required to lift.", file=sys.stderr)
        return 3
    try:
        if cmd in ("event-odds", "historical-events", "historical-event-odds"):
            kind = cmd.replace("-", "_")
            cost = estimate_cost(kind, getattr(args, "markets", ""), getattr(args, "regions", ""))
            if not args.execute:
                print(json.dumps({"dry_run": True, "request": kind, "estimated_max_credits": cost,
                                  "to_send": f"add --execute --max-credits {cost}"}, indent=2))
                return 0
        key, source = load_api_key(args.env_file)
        client = OddsApiClient(key)
        print(f"API key loaded from {source} ({len(key)} chars, value hidden)", file=sys.stderr)

        if cmd == "check":
            r = client.sports()
            nfl = next((s for s in r.data if s.get("key") == NFL), None)
            print(json.dumps({
                "key_valid": True, "credits_spent": r.quota.last,
                "requests_remaining": r.quota.remaining, "requests_used": r.quota.used,
                "sports_listed": len(r.data), "nfl_listed": nfl is not None,
                "nfl_active": bool(nfl and nfl.get("active")),
            }, indent=2))
            return 0
        if cmd == "events":
            r = client.events()
            rows = [{"event_id": e["id"], "commence_time_utc": e["commence_time"],
                     "away_team": e["away_team"], "home_team": e["home_team"]} for e in r.data]
            out = {"credits_spent": r.quota.last, "requests_remaining": r.quota.remaining,
                   "count": len(rows), "events": rows}
            if args.save:
                out["saved"] = str(save_snapshot(r))
            print(json.dumps(out, indent=2))
            return 0

        if cmd == "scan":
            return _run_scan(args, client)

        common = dict(max_credits=args.max_credits, allow_paid=True)
        if cmd == "event-odds":
            r = client.event_odds(args.event_id, args.markets, args.regions, bookmakers=args.bookmakers, **common)
        elif cmd == "historical-events":
            r = client.historical_events(args.date, **common)
        else:
            r = client.historical_event_odds(args.event_id, args.date, args.markets, args.regions,
                                             bookmakers=args.bookmakers, **common)
        saved = save_snapshot(r)
        print(json.dumps({"estimated_max_credits": r.estimated_cost, "credits_spent": r.quota.last,
                          "requests_remaining": r.quota.remaining, "saved": str(saved),
                          "raw_sha256": r.sha256}, indent=2))
        return 0
    except CreditGuardError as e:
        print(f"REFUSED (no request sent): {e}", file=sys.stderr)
        return 3
    except (OddsApiError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


def _run_slates(args, data) -> int:
    from .model import boards, pipeline, slates
    log = lambda m: print(m, file=sys.stderr)
    windows = slates.SlateWindows.from_json(args.windows) if getattr(args, "windows", None) else slates.SlateWindows()
    index = Path("handoffs") / "SLATE_INDEX.csv"
    if args.model_command == "slates":
        t = slates.slate_table(boards.load_schedule(args.season, args.week)) if windows == slates.SlateWindows() else None
        if t is None:
            a = slates.assign(boards.load_schedule(args.season, args.week), windows)
            t = a.groupby(["slate_key", "slate_class", "slate_date"], sort=False).agg(games=("game_id", "size"),
                    first_kickoff_utc=("kickoff_utc", "min"), game_ids=("game_id", list)).reset_index()
        for r in t.itertuples():
            print(f"{r.slate_key:<18} {r.slate_class:<14} {r.slate_date}  games={r.games:<2} first_kickoff_utc={slates.utc_str(r.first_kickoff_utc)}  "
                  f"first_kickoff_chicago={slates.to_local(r.first_kickoff_utc).strftime('%a %Y-%m-%d %I:%M %p %Z')}  {' '.join(r.game_ids)}")
        return 0
    if args.model_command == "split-handoff":
        m = json.loads(__import__("zipfile").ZipFile(args.source).read("MODEL_MANIFEST.json"))
        sched = None if args.no_reconcile else boards.load_schedule(m["season"], m["week"])
        res = slates.split_handoff(args.source, schedule=sched, parent_anchor_utc=args.parent_anchor_utc,
                                   parent_anchor_ref=args.parent_anchor_ref, windows=windows, index=index,
                                   only=tuple(args.slate) if args.slate else None)
        print(json.dumps([{"slate": r.slate_key, "zip": str(r.path.resolve()), "sha256": r.zip_sha256, "run_id": r.run_id,
                           "games": len(r.game_ids), "matchups": r.matchups, "provenance": r.provenance} for r in res], indent=2))
        return _qc_gate([r.path for r in res])
    vs_path = pipeline.OUT / "validation_summary.json"
    if not vs_path.exists():
        print("REFUSED: run `python -m nfl_q1 model validate` first", file=sys.stderr)
        return 3
    classes = ("FULL_WEEK",) if args.full_week else (None if args.all_slates else tuple(args.slate))
    res = slates.generate_slate_handoffs(data, pipeline.load_config(), args.season, args.week, classes, args.sims,
                                         json.loads(vs_path.read_text()), index=index, windows=windows, log=log)
    print(json.dumps(res, indent=2, default=str))
    written = [Path(r["path"]) for r in res if r["status"] == "WRITTEN" and r.get("path")]
    if not written:
        return 4
    return _qc_gate(written)


def _qc_gate(paths) -> int:
    """Mandatory pre-handoff QC: every package must PASS before it goes to the Trading Agent."""
    from .model.qc import qc_zip
    bad = 0
    for p in paths:
        r = qc_zip(p)
        print(f"QC {r['status']}: {Path(p).name} games={r.get('games')} boards={r.get('boards')}", file=sys.stderr)
        for e in r["errors"]:
            print(f"  ERROR {e}", file=sys.stderr)
        bad += r["status"] != "PASS"
    if bad:
        print(f"QC FAILED for {bad} package(s): DO NOT hand off", file=sys.stderr)
        return 6
    return 0


def _run_model(args) -> int:
    from datetime import datetime, timezone
    from .model import pipeline
    log = lambda m: print(m, file=sys.stderr)
    if args.model_command == "slates":
        return _run_slates(args, None)
    if args.model_command == "qc":
        from .model.qc import qc_zip
        paths = list(args.zip or []) + (sorted(args.dir.rglob("*.zip")) if args.dir else [])
        if not paths:
            print("REFUSED: give --zip or --dir", file=sys.stderr)
            return 2
        reports = [qc_zip(p) for p in paths]
        print(json.dumps(reports if len(reports) > 1 else reports[0], indent=2))
        for r in reports:
            print(f"QC {r['status']}: {Path(r['zip']).name} games={r.get('games')} errors={len(r['errors'])}", file=sys.stderr)
        return 0 if all(r["status"] == "PASS" for r in reports) else 6
    data = pipeline.load_inputs()
    if args.model_command == "tune":
        cfg = pipeline.tune(data, log=log)
        print(json.dumps(cfg.__dict__, indent=2))
    elif args.model_command == "validate":
        s = pipeline.run_validation(data, pipeline.load_config(), log=log)
        print(json.dumps({"by_split": s["by_split"], "tie_scale": s["tie_scale"]}, indent=2))
    elif args.model_command == "convergence":
        print(json.dumps(pipeline.run_convergence(data, pipeline.load_config()), indent=2))
    elif args.model_command in ("slates", "split-handoff", "handoff"):
        try:
            return _run_slates(args, data)
        except FileExistsError as e:
            print(f"REFUSED: frozen package already exists and is never overwritten: {e.filename or e}", file=sys.stderr)
            return 5
    elif args.model_command == "boards":
        from .model import boards
        frozen = args.frozen_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        vs_path = pipeline.OUT / "validation_summary.json"
        if not vs_path.exists():
            print("REFUSED: run `python -m nfl_q1 model validate` first", file=sys.stderr)
            return 3
        b = boards.build_boards(data, pipeline.load_config(), args.season, args.week, args.sims, frozen,
                                json.loads(vs_path.read_text()), log=log)
        files = boards.serialize(b)
        run_id = b["MODEL_MANIFEST.json"]["run_id"]
        out = args.out or Path("handoffs") / f"NFL_Q1_RESEARCH_{args.season}_W{args.week:02d}_{run_id}.zip"
        boards.write_zip(files, out, frozen)
        print(json.dumps({"zip": str(out), "run_id": run_id, "mode": boards.MODE, "games": len(b["FULL_SLATE_BOARD.csv"]),
                          "sha256": __import__("hashlib").sha256(out.read_bytes()).hexdigest()}, indent=2))
    return 0


def _next_sunday_chicago() -> str:
    from datetime import datetime, timedelta, timezone
    from .odds_api import to_chicago
    today = to_chicago(datetime.now(timezone.utc))[0].date()
    return (today + timedelta(days=(6 - today.weekday()) % 7)).isoformat()


def _run_scan(args, client) -> int:
    import csv
    from collections import defaultdict
    from datetime import datetime, timezone
    from .odds_api import (CreditGuardError, OddsApiError, SCAN_FIELDS, estimate_cost,
                           events_on_chicago_date, flatten_event_odds, save_snapshot, to_chicago, parse_utc)
    date = args.date or _next_sunday_chicago()
    ev = client.events()  # free
    games = sorted(events_on_chicago_date(ev.data, date), key=lambda e: (e["commence_time"], e["home_team"]))
    per_game = estimate_cost("event_odds", args.markets, args.regions)
    total = per_game * len(games)
    listing = [f'{to_chicago(parse_utc(g["commence_time"]))[0]:%a %H:%M} CT  {g["away_team"]} @ {g["home_team"]}'
               for g in games]
    plan = {"date_chicago": date, "games": len(games), "markets": args.markets, "regions": args.regions,
            "credits_per_game_max": per_game, "estimated_max_credits": total,
            "requests_remaining": ev.quota.remaining, "slate": listing}
    if not args.execute:
        plan["dry_run"] = True
        plan["to_send"] = f"add --execute --max-credits {total}"
        print(json.dumps(plan, indent=2))
        return 0
    if not games:
        print(json.dumps(plan, indent=2))
        return 0
    if total > args.max_credits:
        print(f"REFUSED (no paid request sent): scan costs up to {total} credits, above --max-credits {args.max_credits}",
              file=sys.stderr)
        return 3

    budget, spent, rows, failures = args.max_credits, 0, [], []
    for g in games:
        label = f'{g["away_team"]} @ {g["home_team"]}'
        try:
            r = client.event_odds(g["id"], args.markets, args.regions, bookmakers=args.bookmakers,
                                  max_credits=budget - spent, allow_paid=True)
        except CreditGuardError as e:
            failures.append({"game": label, "error": f"REFUSED: {e}"})
            break
        except OddsApiError as e:
            failures.append({"game": label, "error": str(e)})
            continue
        spent += r.quota.last if r.quota.last is not None else r.estimated_cost
        save_snapshot(r)
        rows.extend(flatten_event_odds(r.data, r.retrieved_at_utc, r.sha256))

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path("data") / "odds_scans"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"NFL_Q1_ODDS_{date}_{stamp}.csv"
    with open(out, "x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SCAN_FIELDS)
        w.writeheader()
        w.writerows(rows)

    coverage = defaultdict(lambda: defaultdict(set))
    for row in rows:
        coverage[f'{row["away_team"]} @ {row["home_team"]}'][row["market"]].add(row["bookmaker"])
    markets = args.markets.split(",")
    summary = {
        "date_chicago": date, "games_scanned": len(games) - len(failures), "games_on_slate": len(games),
        "credits_spent": spent, "requests_remaining": client.last_quota.remaining if client.last_quota else None,
        "rows": len(rows), "csv": str(out),
        "books_per_market": {g: {m: len(coverage[g][m]) for m in markets} for g in
                             [f'{x["away_team"]} @ {x["home_team"]}' for x in games]},
        "failures": failures,
    }
    print(json.dumps(summary, indent=2))
    return 0 if not failures else 4


from .model.slates import OPERATIONAL  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="AITA NFL Q1 research foundation")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("teams", help="Print the 32 canonical NFL team codes")
    demo = sub.add_parser("demo", help="Run a synthetic, non-actionable smoke test")
    demo.add_argument("--sims", type=int, default=500_000)
    demo.add_argument("--seed", type=int, default=42)
    demo.add_argument("--handoff", type=Path)
    _add_odds_commands(sub)
    hist = sub.add_parser("history", help="Historical NFL Q1 data engine (free sources, no Odds API)")
    hsub = hist.add_subparsers(dest="history_command", required=True)
    hb = hsub.add_parser("build", help="Download/cache nflverse + ESPN, reconcile Q1 scores, write datasets")
    hb.add_argument("--seasons", default="2016-2026", help="e.g. 2025 or 2016-2026")
    hb.add_argument("--data-root", type=Path, default=Path("data"))
    hb.add_argument("--no-refresh", action="store_true", help="Use cached files even for the latest season")
    mdl = sub.add_parser("model", help="Phase 3 independent probability engine (research only)")
    msub = mdl.add_subparsers(dest="model_command", required=True)
    msub.add_parser("tune", help="Tune M1/M2 hyperparameters on 2018-2021 only")
    msub.add_parser("validate", help="Walk-forward 2018-2025 with frozen config (2026 holdout sealed)")
    msub.add_parser("convergence", help="Monte Carlo convergence and reproducibility check")
    mb = msub.add_parser("boards", help="Research four-board handoff ZIP (7 files) for a future slate")
    mb.add_argument("--season", type=int, required=True)
    mb.add_argument("--week", type=int, required=True)
    mb.add_argument("--sims", type=int, default=500_000)
    mb.add_argument("--frozen-at", help="UTC freeze time YYYY-MM-DDTHH:MM:SSZ (makes the ZIP byte-reproducible)")
    mb.add_argument("--out", type=Path, help="ZIP path (default handoffs/NFL_Q1_RESEARCH_<season>_W<week>_<run_id>.zip)")
    ms = msub.add_parser("slates", help="List kickoff slates (America/Chicago) for a season-week from the schedule")
    ms.add_argument("--season", type=int, required=True)
    ms.add_argument("--week", type=int, required=True)
    ms.add_argument("--windows", type=Path, help="JSON overriding SlateWindows defaults")
    sp = msub.add_parser("split-handoff", help="Split a frozen weekly handoff into per-slate ZIPs (no re-simulation)")
    sp.add_argument("--source", type=Path, required=True)
    sp.add_argument("--slate", action="append", choices=list(OPERATIONAL), help="Only these slates (repeatable)")
    sp.add_argument("--parent-anchor-utc", help="Independent third-party timestamp of the parent ZIP hash (only if one exists)")
    sp.add_argument("--parent-anchor-ref", help="Where that timestamp can be verified (commit URL, message link)")
    sp.add_argument("--no-reconcile", action="store_true", help="Skip schedule reconciliation (not recommended)")
    sp.add_argument("--windows", type=Path)
    mq = msub.add_parser("qc", help="Quality-check frozen handoff ZIP(s) for data gaps before handing off (read-only)")
    mq.add_argument("--zip", type=Path, action="append", help="ZIP to check (repeatable)")
    mq.add_argument("--dir", type=Path, help="Check every ZIP under this folder")
    mh = msub.add_parser("handoff", help="DEFAULT WORKFLOW: freeze an independent handoff for one kickoff slate")
    mh.add_argument("--season", type=int, required=True)
    mh.add_argument("--week", type=int, required=True)
    g = mh.add_mutually_exclusive_group(required=True)
    g.add_argument("--slate", action="append", choices=list(OPERATIONAL))
    g.add_argument("--all-slates", action="store_true", help="Every slate whose first kickoff has not passed")
    g.add_argument("--full-week", action="store_true", help="Research-only FULL_WEEK archive")
    mh.add_argument("--sims", type=int, default=500_000)
    mh.add_argument("--windows", type=Path)
    args = parser.parse_args()
    if args.command == "teams":
        print(json.dumps({"count": len(TEAMS), "teams": TEAMS}, indent=2))
    elif args.command == "demo":
        result = demo_simulate(args.sims, args.seed)
        if args.handoff:
            export_demo(result, args.handoff)
        print(json.dumps(result, indent=2))
    elif args.command == "odds":
        sys.exit(_run_odds(args))
    elif args.command == "model":
        sys.exit(_run_model(args))
    elif args.command == "history":
        from .history import build
        a, _, b = args.seasons.partition("-")
        seasons = list(range(int(a), int(b or a) + 1))
        report = build(seasons, args.data_root, refresh_current=not args.no_refresh,
                       log=lambda m: print(m, file=sys.stderr))
        r = report["reconciliation"]
        print(json.dumps({"validation_status": report["validation_status"], "blocking_flags": report["blocking_flags"],
                          **{k: r[k] for k in ("scheduled_reg_games", "valid_played_games", "reconciled_games",
                                               "reconciled_rate_of_valid_played", "status_counts")}}, indent=2))


if __name__ == "__main__":
    main()
