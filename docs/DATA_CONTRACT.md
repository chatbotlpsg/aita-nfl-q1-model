# Proposed data contract — v0.1

## Tables to implement next (not yet populated)

- `games`: game_id, season, week, game_type, kickoff_utc, home_team, away_team, q1_home_points, q1_away_points, result_available_utc, source, source_revision.
- `odds_snapshots`: provider_event_id, game_id, bookmaker, market (`spreads_q1` initially), side, point, american_odds, snapshot_utc, bookmaker_update_utc, capture_type, source. Preserve both sides and raw provenance; only pregame observations eligible for pregame research.
- `features`: game_id, as_of_utc, feature_version, past-only scoring, EPA, opening possession and team/context statistics. Missing data explicitly flagged.
- `forecast`: event identity, model version, feature cutoff, generation time, seed, sample size, score/margin distribution, P(win/loss/push) by line, uncertainty, warnings, eligibility. No current odds in market-blind forecast.
- `audit`: forecast hash, exact line/price/time, close line/price/time/quality, official result, settlement, hypothetical P&L, calibration metrics and model version.

## Sources to verify

- nflverse: https://nflreadpy.nflverse.com/
- SportsDatabase: https://sportsdatabase.com/NFL/query.html
- The Odds API: https://the-odds-api.com/sports-odds-data/betting-markets.html
- Historical prices: https://the-odds-api.com/historical-odds-data/

The existing demo ZIP contains only `forecast.json` and `manifest.json` with SHA-256 of the forecast. It is synthetic, not a signed production package. The future real handoff will add a manifest of all artifacts, immutable run ID, model and data versions, kickoff and as-of times, and validation status. Claude Project must reject demo, failed, or incomplete packages for real-world recommendations.
