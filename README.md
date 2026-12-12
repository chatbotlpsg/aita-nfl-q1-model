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

## Development sequence (roadmap, revised Dec 3, 2026)

1. ~~GitHub private repository and local test gate.~~ Done (Phase 1).
2. ~~nflverse historical Q1 score acquisition and independent ESPN verification.~~ Done (Phase 2, V0.2.0).
3. ~~Point-in-time features; M0/M1/M2 joint-score models; 500,000-sim Monte Carlo; walk-forward validation 2018-2025; tie, margin and total calibration; fair odds on fixed Q1 line grids; research four-board handoff.~~ Done (Phase 3, V0.3.0, `RESEARCH_ONLY`).
4. **Deferred:** all third-party historical Q1 odds acquisition (SportsDatabase, EndzoneAPI, SportsDataIO, Odds API historical). No purchases, adapters or provider research until re-authorized. Consequence: no historical profitability, EV or CLV evaluation is possible; model quality is measured on scores only.
5. Prospective evidence instead of purchased history: frozen pregame handoffs each week, with Q1 closing lines collected independently by the Muse Closing Line Agent and compared/graded by the NFL Q1 Model Trading Agent (paper only).
6. Model approval review (owner + ChatGPT) on accumulated prospective calibration before the `RESEARCH_ONLY` label is lifted. The 2026 holdout remains sealed until that review.
7. Paper research and independent grading/CLV review before any production consideration. No trading automation.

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

## Slate handoffs (V0.4.0): default operational workflow

One frozen seven-file handoff **per kickoff slate**, not per week. Slates come from actual schedule kickoff times converted to America/Chicago (DST handled by tz database). Classes: `TNF`, `SUN_EARLY` (11:00-13:59 CT), `SUN_LATE` (14:00-17:59, so 3:05 and 3:25 share a slate), `SNF` (18:00+), `MNF` (17:00+, multiple Monday games share one slate), `SAT_EARLY` / `SAT_LATE` / `SAT_NIGHT`, `INTERNATIONAL` (local kickoff before 11:00), `SPECIAL` (Thanksgiving, Black Friday, Christmas Eve/Day, New Year's Day, configured extra dates, and any kickoff outside a standard window such as a postponed game moved to Tuesday). Games with no kickoff time (postponed/TBD) are skipped and reported. Every game belongs to exactly one slate. `FULL_WEEK` is a research-only archive. Windows are configurable with `--windows windows.json` (fields of `SlateWindows` in `nfl_q1/model/slates.py`).

```bash
python -m nfl_q1 model slates --season 2026 --week 13                                   # list slates
python -m nfl_q1 model handoff --season 2026 --week 13 --slate TNF --sims 500000         # one slate
python -m nfl_q1 model handoff --season 2026 --week 13 --slate SUN_EARLY --sims 500000
python -m nfl_q1 model handoff --season 2026 --week 13 --slate SUN_LATE --sims 500000
python -m nfl_q1 model handoff --season 2026 --week 13 --all-slates --sims 500000        # every slate not yet kicked off
python -m nfl_q1 model handoff --season 2026 --week 13 --full-week --sims 500000         # research archive
python -m nfl_q1 model split-handoff --source handoffs/NFL_Q1_RESEARCH_2026_W13_31c105f35cb537b1.zip   # split a frozen weekly ZIP
python -m nfl_q1 model qc --zip handoffs/2026/W13/<package>.zip   # MANDATORY pre-handoff data-gap check (exit 6 = do not hand off)
python -m nfl_q1 model qc --dir handoffs/2026/W13               # check every package in a week
```

- **Pre-handoff QC gate (`model qc`).** Read-only. Checks the exact seven-file set, CRC and SHA256SUMS; every game present on all four boards; the expected game count; complete contiguous 0.5-step ATS (-7.5..+7.5) and TOTAL (2.5..17.5) grids for both sides, identical across games; no blank probabilities or fair prices (except the tie price on the 2-way tie-push market); win+push+loss = 1; no push mass on half-point lines; HOME/AWAY complementarity; the ATS pick'em matches the winner board; monotone cover probabilities; DQ blocking flags and PMF sums; and kickoff state (OPEN/STARTED). `handoff` and `split-handoff` run it on every package they write and exit 6 on any failure. Market prices are absent from every package by design, and the report says so.

- **Independent freeze per slate.** Prediction cutoff = the slate's first kickoff. Training uses only games that kicked off before the cutoff *and* finished (kickoff + 4.5 h) before the actual freeze time, so games still in progress and the target games are excluded. A slate whose first kickoff has passed is refused (`REFUSED_POST_KICKOFF`). M2 and 500,000 simulations are unchanged. No sportsbook price is read.
- **Timestamps are separate and never backdated:** `build_started_at_utc`, `prediction_cutoff_utc`, `data_cutoff_utc`, `forecast_freeze_utc` (wall clock when simulation finished) and `package_created_at_utc`.
- **Split packages** filter the parent's CSV rows byte-for-byte (no re-simulation), keep the parent freeze time, training cutoff, model version and run ID, add `parent.zip_sha256` / `parent.run_id`, record their own creation time, and recompute SHA256SUMS and the ZIP hash. The parent ZIP is never modified.
- **Provenance per game:** `PREGAME_VERIFIED` only when an independent third-party timestamp of the parent hash precedes kickoff (`--parent-anchor-utc/--parent-anchor-ref`); `PREGAME_UNVERIFIED` when frozen before kickoff by its own clock only; `RETROSPECTIVE` when there is no evidence it existed before kickoff.
- **Layout:** `handoffs/YYYY/WXX/NFL_Q1_<season>_W<week>_<MMDD>_<SLATE>_V<model version>_<run_id>.zip`; packages are never overwritten. Local append-only index `handoffs/SLATE_INDEX.csv` (outside the ZIPs): path, game count and ids, kickoff, cutoff, freeze and creation times, model version, run IDs, parent hash, provenance, ZIP SHA-256.
- Engineering report: `docs/SLATE_HANDOFF_ENGINEERING_REPORT.md`.

## Independent probability engine (V0.3.0, research only)

```bash
python -m nfl_q1 model tune          # M1/M2 hyperparameters on 2018-2021 only (~5 min)
python -m nfl_q1 model validate      # walk-forward 2018-2025, frozen config, 2026 sealed (~5 min)
python -m nfl_q1 model convergence   # Monte Carlo convergence + same-seed reproducibility
python -m nfl_q1 model boards --season 2026 --week 14 --frozen-at 2026-12-03T12:00:00Z   # weekly research boards (superseded by slate handoffs)
```

Models: M0 league empirical joint score (benchmark), M1 gamma-Poisson team scoring (independent teams, exact PMF), M2 opponent-adjusted drive simulation on the 900-second Q1 clock (selected). Every board comes from one 61x61 joint Q1 score PMF per game (M2, 500,000 simulations, per-game seed `SeedSequence([seed, crc32(game_id)])`). The handoff ZIP contains exactly `FULL_SLATE_BOARD.csv`, `WINNER_BOARD.csv` (3-way and tie-push 2-way rows), `ATS_BOARD.csv` (home -7.5..+7.5), `TOTAL_BOARD.csv` (2.5..17.5), `MODEL_MANIFEST.json`, `DATA_QUALITY_REPORT.json`, `SHA256SUMS.txt`; it is byte-reproducible for the same inputs, config, seed, sims and `--frozen-at`, and is never overwritten. No sportsbook price is read. Every row is `RESEARCH_ONLY_NOT_APPROVED`. Results: `docs/PHASE3_ENGINEERING_REPORT.md`.

## Reproducibility

A reproducible forecast means the same frozen inputs (source SHA-256s), model version, configuration and random seed produce identical probabilities and identical bytes for each payload file. A byte-identical ZIP additionally requires fixed archive timestamps, file order and compression settings; the v0.1 demo ZIP embeds the write time, so its archive hash differs between runs while its payload hashes do not. The V0.3.0 seven-file handoff pins those archive settings.
