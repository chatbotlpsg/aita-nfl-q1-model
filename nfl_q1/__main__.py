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
