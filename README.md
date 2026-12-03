# AITA NFL 1Q Model

Version 0.1.0 — repository bootstrap, research only. Separate from the existing NFL models.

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
