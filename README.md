# AITA NFL 1Q Model

Version 0.2.0 — historical Q1 data engine, research only. Separate from the existing NFL models.

Tested interpreter: **Python 3.12.9** (`.python-version`). Dependencies: pandas, pyarrow.

## Windows / Git Bash

```bash
py -3.12 -m venv virt
source virt/Scripts/activate
python -m pip install -e .
python -m unittest discover -s tests -v
python -m nfl_q1 teams
python -m nfl_q1 demo --sims 500000 --handoff handoffs/demo.zip
```

The demo runs without any external data or API key. `odds-nfl-q1` is also installed as a console script. The synthetic output is **not a forecast**. The ZIP refuses overwrite; choose a different file name for repeat runs. No live orders or network requests are implemented. No real historical prices or scores are bundled. `.env`, datasets, reports and handoffs are ignored by Git. Check provider licenses before storing data.

## Development sequence

1. GitHub private repository and local test gate.
2. Confirm SportsDatabase export and NFL Q1 market coverage; implement nflverse historical score acquisition and verification.
3. Acquire timestamped `spreads_q1` sample with explicit credit budget; reconcile scores, lines, prices, and event IDs.
4. Build 32-team trend tables and chronological, leakage-free feature sets; audit missingness, pushes and duplicates.
5. Fit scoring and possession models, compare with simple baselines, and test walk-forward against actual historical prices. Default target: 500,000 simulations per matchup.
6. Freeze market-blind Python output with manifest, version, feature cutoff, hashes and warnings. Add separate pricing and audit packages; Claude Project is a consumer, not the source of probabilities.
7. Paper research and independent grading/CLV review before any production consideration.

See `CLAUDE.md` and `docs/DATA_CONTRACT.md`. Historical coverage and model performance are unverified.

## Odds API research layer (`nfl_q1/odds_api.py`)

Read-only and credit-guarded. The key comes from `.env` (`ODDS_API_KEY` or `odds_api`) and is never printed or saved.

```bash
python -m nfl_q1 odds check     # key + quota, 0 credits
python -m nfl_q1 odds events    # upcoming NFL event IDs, 0 credits
python -m nfl_q1 odds scan                                            # dry run: next Sunday's slate + cost
python -m nfl_q1 odds scan --date 2026-12-06 --execute --max-credits 48   # Q1 2-way + 3-way ML, spreads, totals (4 credits/game)
python -m nfl_q1 odds historical-event-odds --event-id ID --date 2025-09-07T16:00:00Z   # dry run: shows cost
python -m nfl_q1 odds historical-event-odds --event-id ID --date 2025-09-07T16:00:00Z --execute --max-credits 10
```

Paid commands are dry runs unless `--execute` is given, and they are refused before sending if the cost is above `--max-credits` or above the remaining quota. Raw responses go to `data/raw/odds_api/` (gitignored) with timestamps, parameters, quota and SHA-256. This layer does not collect closing lines (Muse) or compute EV/CLV (Trading Agent).

**Phase 2 freeze:** `PAID_CALLS_FROZEN = True` in `nfl_q1/odds_api.py`; every `--execute` is refused until the owner authorizes paid calls again. Existing snapshots in `data/odds_scans/` are research pregame snapshots (see each `*.provenance.json`), never closing lines.

## Agent boundaries

This repository is the independent statistical probability engine. It does not do production wager selection, live execution, production EV ranking or closing-line collection. Production forecasts are generated and frozen without access to current sportsbook prices. Market comparison, EV%, paper selection, grading and audits belong to the NFL Q1 Model Trading Agent; verified pregame closes for all four Q1 markets (2-way ML, 3-way ML, ATS, totals) belong to the Muse Closing Line Agent.

## Historical Q1 data engine (V0.2.0)

```bash
python -m nfl_q1 history build --seasons 2025 --data-root data/sample_2025   # small schema check
python -m nfl_q1 history build --seasons 2016-2026                           # full build (~260 MB cached)
python -m nfl_q1 history build --seasons 2016-2026 --no-refresh              # rebuild from cache only
```

Sources (free): nflverse play-by-play and nfldata schedule (GitHub), ESPN public scoreboard as the independent quarter box score. Every download is cached under `data/raw/nflverse/` with URL, retrieval time and SHA-256. Outputs go to `data/processed/history/` (gitignored): game master, team games, drive history, 32-team profiles, league distributions, data-quality report, source manifest, plus a coverage ledger and v0 pregame features.

A game's Q1 score is published only when the play-by-play end-of-Q1 score equals the ESPN Q1 linescore; the sum of Q1 scoring plays is a second internal check. Points scored in Q2 on drives that began in Q1 are never credited to Q1. `kickoff_utc` is the earlier of the ESPN and schedule kickoff (conservative prediction cutoff). 2026 is a held-out evaluation season. No ATS records are produced: genuine historical Q1 spreads are not in this dataset.

Module layout departs slightly from the Phase 2 proposal: `data_sources/cache.py` (download provenance), `data_sources/espn.py` (independent box score) and `history.py` (pipeline orchestration) were added; leakage-safe pregame features live in `features/team_profiles.py`.

## Reproducibility

A reproducible forecast means the same frozen inputs (source SHA-256s), model version, configuration and random seed produce identical probabilities and identical bytes for each payload file. A byte-identical ZIP additionally requires fixed archive timestamps, file order and compression settings; the v0.1 demo ZIP embeds the write time, so its archive hash differs between runs while its payload hashes do not. The future seven-file handoff must pin those archive settings.
