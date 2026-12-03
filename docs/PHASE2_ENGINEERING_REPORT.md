# AITA NFL Q1 Model — Phase 2 Engineering Report (V0.2.0)

Date: 2026-12-03 · Engineer: Claude Code (Python engine) · For review by: ChatGPT (architecture)
Status: **Historical data foundation complete — validation PASS. No forecasting, no wagering, 0 Odds API credits.**

## Summary

| Item | Result |
|---|---|
| Seasons built | 2016–2025 regular seasons (training) + 2026 completed games (holdout) |
| Played regular-season games | **2,818** (2,639 in 2016–2025 + 179 in 2026) |
| Q1 reconciliation vs independent box score | **2,818 / 2,818 (100%)**, 0 discrepancies |
| Internal check (end-state = sum of scoring plays) | 2,818 / 2,818 after one safety-attribution fix |
| League Q1 tie rate, 2016–2025 | **21.37%** (564 / 2,639); 9.44% scoreless 0–0, 11.94% non-zero ties |
| Tests | **34 / 34 pass** (16 existing preserved + 18 new) |
| Odds API credits used in Phase 2 | **0** (paid calls are frozen in code) |

## 1. Files created or modified

Already committed by the owner before Phase 2 started: `f0436d7` added the five Phase 1 files (`nfl_q1/odds_api.py`, `tests/test_odds_api.py`, `nfl_q1/__main__.py`, `README.md`, `.env.example`). I reviewed that commit: it contains only those files, no data, no `.env`, and the API key appears in no commit.

**Created**
- `nfl_q1/data_sources/__init__.py`, `cache.py` — cached downloads, recording URL, retrieval UTC, HTTP status, SHA-256 and bytes.
- `nfl_q1/data_sources/nflverse.py` — schedule and play-by-play loaders. The full-game market lines in `games.csv` are deliberately not loaded.
- `nfl_q1/data_sources/espn.py` — ESPN scoreboard parser: Q1 linescore, UTC kickoff, final status.
- `nfl_q1/data_sources/normalize.py` — franchise normalization and US Eastern to UTC conversion.
- `nfl_q1/features/__init__.py`, `q1_scores.py` — Q1 reconstruction (two methods), deduplication, reconciliation.
- `nfl_q1/features/q1_drives.py` — drives with any Q1 play, with points split by quarter.
- `nfl_q1/features/team_profiles.py` — team-game rows, 32-team profiles, league distributions, leakage-safe pregame features.
- `nfl_q1/data_quality.py` — coverage accounting and the data-quality report.
- `nfl_q1/history.py` — pipeline orchestration and the seven required outputs.
- `tests/test_history.py` — 18 Phase 2 tests.
- `.python-version` (`3.12.9`) and this report.

**Modified**
- `.gitignore` — removed the duplicate `virt/` rule.
- `pyproject.toml` — version 0.2.0, 3.12.9 noted, pandas and pyarrow added.
- `nfl_q1/__init__.py` — version 0.2.0.
- `nfl_q1/__main__.py` — `history build` command; paid-call freeze enforced.
- `nfl_q1/odds_api.py` — `PAID_CALLS_FROZEN = True`.
- `.github/workflows/tests.yml` — Python 3.12.9, `pip install -e .`.
- `README.md` — Phase 2 usage, agent boundaries, reproducibility note.

**Departures from the proposed module paths:** three modules were added: `data_sources/cache.py`, `data_sources/espn.py` and `history.py`. Pregame features live in `features/team_profiles.py` rather than a separate features file. All six proposed modules exist.

**Not modified:** the v0.1 synthetic demo (`core.py`, `handoff.py`), which still reports `model_version 0.1.0`, and no other repository.

## 2. Commands executed

```bash
python -m pip install "pandas==2.2.3" "pyarrow==18.1.0"         # into virt
python -m nfl_q1 history build --seasons 2025 --data-root data/sample_2025   # schema/sample check
python -m nfl_q1 history build --seasons 2016-2026               # full download + build (2m03s)
python -m nfl_q1 history build --seasons 2016-2026 --no-refresh  # rebuilds from cache after fixes
python -m unittest discover -s tests -v
python -m nfl_q1 odds scan --execute --max-credits 48            # freeze check: REFUSED, nothing sent
```

The credit investigation read only local files: the response `*.meta.json` files, the shell history and the IDE terminal panel.

## 3. Historical seasons available

- nflverse play-by-play exists for every requested season, 2016–2026; 2026 is updated nightly. The schedule (`games.csv`) covers 1999–2026.
- ESPN scoreboards returned all regular-season weeks for 2016–2026: 17 weeks through 2020, 18 from 2021.
- 205 source files are cached (258.7 MB), each fingerprinted in `nfl_q1_source_manifest.json`.

## 4. Games expected vs collected

| Season | League format | Scheduled REG | Collected & reconciled | Not yet played |
|---|---|---|---|---|
| 2016–2020 | 256 each | 256 each | 256 each | 0 |
| 2021 | 272 | 272 | 272 | 0 |
| 2022 | 272 | 271 | 271 | 0 |
| 2023–2025 | 272 each | 272 each | 272 each | 0 |
| 2026 | 272 | 272 | 179 (weeks 1–13) | 93 |
| **Total** | 2,912 | 2,911 | **2,818** | 93 |

**Explicit accounting**
- **2022 BUF@CIN, week 17:** cancelled (the Damar Hamlin game). It's absent from the nflverse schedule. ESPN lists it as `STATUS_CANCELED`, and it's recorded in the report under `box_score_events_not_in_schedule`.
- **2017 TB@MIA, week 1:** ESPN lists it as `STATUS_POSTPONED` (Hurricane Irma). The game was played in week 11 and is matched there.
- **Excluded by design:** 122 non-regular-season games (preseason isn't in the source; postseason excluded).
- No game is missing play-by-play, has incomplete play-by-play, lacks a box score, or has an unknown team code.

## 5. Q1 score reconciliation

**Rule.** A game's Q1 score is published only when two things agree:
- Method A: the running score on the last `qtr == 1` play, in `order_sequence` order. Untimed tries after a quarter-ending score keep `qtr == 1` in nflverse, so they are included.
- The independent ESPN Q1 linescore.

Method B, the sum of Q1 scoring plays, is a second internal check: TD, PAT, two-point, FG, safety, defensive conversion returns.

**Results.** Final: 2,818 games `RECONCILED`; 0 `DISCREPANCY_PBP_VS_BOX`; 0 unverified.

**Issue found and fixed:** two games (`2018_14_JAX_TEN`, `2021_17_ATL_BUF`) had Method B ≠ Method A. Both were safeties after muffed punts, where the receiving team was downed in its own end zone, so the kicking team (`posteam`) scored, not `defteam`. Safeties are now credited to the side whose running score rose by 2 on that play. Method A and ESPN were correct throughout (7–2 and 14–2).

**Other checks**
- Final scores agree across play-by-play, schedule and ESPN for all 2,818 games.
- No exact-duplicate or conflicting-duplicate plays.
- No running-score decreases (score corrections) in this data. Detection exists and is tested.
- 151 Q1 defensive or special-teams TDs were attributed correctly; see the game master's `q1_defensive_or_st_td` column.
- Every game has an explicit "END QUARTER 1" row.
- Quarter boundary: 8,151 points scored in Q2 on drives that began in Q1 were excluded from Q1. Drive-level Q1 points sum exactly to each game's Q1 total.

**Kickoff times:** 10 included games differ by more than 15 minutes between ESPN and the schedule.
- Five London 9:30 a.m. ET games have 12-hour errors in the nflverse schedule time.
- The rest are real delays recorded by ESPN (for example the 2024 DAL@PIT weather delay).

`kickoff_utc` = earlier of the two (a conservative prediction cutoff). Both raw values are kept.

## 6. League-wide Q1 tie frequency

| Season | Games | Ties | Tie rate | 0–0 ties | Home lead | Away lead |
|---|---|---|---|---|---|---|
| 2016 | 256 | 47 | 18.4% | 23 | 50.4% | 31.3% |
| 2017 | 256 | 69 | 27.0% | 32 | 42.6% | 30.5% |
| 2018 | 256 | 60 | 23.4% | 27 | 47.3% | 29.3% |
| 2019 | 256 | 53 | 20.7% | 27 | 43.4% | 35.9% |
| 2020 | 256 | 45 | 17.6% | 15 | 42.2% | 40.2% |
| 2021 | 272 | 53 | 19.5% | 24 | 41.5% | 39.0% |
| 2022 | 271 | 62 | 22.9% | 36 | 42.4% | 34.7% |
| 2023 | 272 | 55 | 20.2% | 23 | 41.9% | 37.9% |
| 2024 | 272 | 60 | 22.1% | 22 | 40.1% | 37.9% |
| 2025 | 272 | 60 | 22.1% | 20 | 41.5% | 36.4% |
| **2016–25** | **2,639** | **564** | **21.4%** | **249** | **43.3%** | **35.4%** |
| 2026 (holdout, partial) | 179 | 40 | 22.3% | 19 | 45.8% | 31.8% |

**League Q1 means, 2016–25:** home 4.77, away 4.12, total 8.89 points.
- **Most common totals:** 7 (21.0%), 10 (15.9%), 3 (14.3%), 14 (13.1%), 0 (9.4%).
- **Most common scores:** 7–0 (11.8%), 0–0 (9.4%), 0–7 (9.2%), 7–7 (7.7%).

The season-to-season tie rate ranges from 17.6% to 27.0%, so a single season is a noisy estimate. This is a descriptive base rate, not a calibrated tie probability, and it is not compared with sportsbook draw prices here.

## 7. All 32 teams — Q1 scoring profile, 2016–2025 (descriptive, not features)

| Team | G | Q1 PF | Q1 PA | Margin | W% | L% | T% | Scoreless% |
|---|---|---|---|---|---|---|---|---|
| BAL | 165 | 5.18 | 3.16 | +2.01 | 54.5 | 27.3 | 18.2 | 26.1 |
| KC | 165 | 5.62 | 3.99 | +1.62 | 50.9 | 33.9 | 15.2 | 26.1 |
| BUF | 164 | 4.78 | 3.91 | +0.87 | 43.9 | 36.0 | 20.1 | 34.8 |
| NE | 165 | 4.90 | 4.08 | +0.82 | 44.2 | 37.0 | 18.8 | 36.4 |
| IND | 165 | 5.13 | 4.36 | +0.76 | 43.0 | 36.4 | 20.6 | 32.1 |
| GB | 165 | 4.86 | 4.12 | +0.75 | 41.8 | 33.9 | 24.2 | 36.4 |
| SF | 165 | 5.07 | 4.36 | +0.72 | 48.5 | 37.0 | 14.5 | 27.9 |
| MIN | 165 | 4.77 | 4.07 | +0.70 | 42.4 | 35.1 | 22.4 | 31.5 |
| DAL | 165 | 5.22 | 4.58 | +0.64 | 44.9 | 38.2 | 17.0 | 26.1 |
| SEA | 165 | 4.84 | 4.26 | +0.58 | 41.2 | 33.3 | 25.4 | 33.9 |
| LAR | 165 | 4.81 | 4.30 | +0.52 | 44.2 | 36.4 | 19.4 | 30.3 |
| ATL | 165 | 4.83 | 4.35 | +0.48 | 35.8 | 34.5 | 29.7 | 29.7 |
| CIN | 164 | 4.77 | 4.40 | +0.37 | 40.2 | 36.6 | 23.2 | 32.9 |
| PHI | 165 | 4.69 | 4.41 | +0.28 | 41.2 | 37.0 | 21.8 | 35.1 |
| DET | 165 | 4.85 | 4.65 | +0.21 | 40.0 | 38.2 | 21.8 | 32.7 |
| TEN | 165 | 4.44 | 4.55 | −0.11 | 41.8 | 38.8 | 19.4 | 35.8 |
| ARI | 165 | 4.47 | 4.67 | −0.20 | 37.0 | 40.6 | 22.4 | 32.7 |
| TB | 165 | 4.80 | 5.02 | −0.22 | 39.4 | 41.8 | 18.8 | 31.5 |
| CAR | 165 | 4.19 | 4.44 | −0.25 | 34.5 | 33.3 | 32.1 | 34.5 |
| CHI | 165 | 3.70 | 4.01 | −0.31 | 37.6 | 41.8 | 20.6 | 43.0 |
| DEN | 165 | 3.82 | 4.13 | −0.31 | 37.6 | 42.4 | 20.0 | 40.0 |
| LAC | 165 | 4.27 | 4.59 | −0.33 | 40.6 | 39.4 | 20.0 | 35.8 |
| HOU | 165 | 4.04 | 4.47 | −0.43 | 37.0 | 42.4 | 20.6 | 41.8 |
| MIA | 165 | 4.30 | 4.76 | −0.46 | 36.4 | 39.4 | 24.2 | 37.0 |
| LV | 165 | 4.04 | 4.54 | −0.50 | 37.6 | 41.2 | 21.2 | 35.1 |
| NO | 165 | 4.39 | 4.96 | −0.56 | 34.5 | 41.2 | 24.2 | 35.8 |
| PIT | 165 | 3.79 | 4.46 | −0.67 | 34.5 | 43.6 | 21.8 | 41.2 |
| CLE | 165 | 3.84 | 4.73 | −0.89 | 29.1 | 45.5 | 25.4 | 43.0 |
| JAX | 165 | 3.70 | 4.73 | −1.04 | 33.9 | 48.5 | 17.6 | 41.2 |
| WAS | 165 | 3.57 | 4.98 | −1.41 | 33.9 | 50.3 | 15.8 | 44.9 |
| NYG | 165 | 3.21 | 4.73 | −1.52 | 29.1 | 47.9 | 23.0 | 50.3 |
| NYJ | 165 | 3.41 | 5.53 | −2.12 | 26.7 | 49.1 | 24.2 | 45.5 |

**Notes on the table**
- PF/PA = points for and against.
- Scoreless% = share of games where the team scored 0 in Q1.
- BUF and CIN have 164 games because of the cancelled 2022 game.
- Relocated franchises are merged: OAK→LV, SD→LAC, LA/STL→LAR.
- Per-season rows for 2016–2026 are in `nfl_q1_32_team_scoring_profiles.csv`.
- These are straight-up Q1 results. **No ATS records** are produced because no genuine historical Q1 spreads exist in this dataset.

## 8. Tests

**34 / 34 pass on Python 3.12.9:** 5 core, 11 Odds API, 18 Phase 2.

| Required coverage | Tests |
|---|---|
| Quarter boundary | `test_quarter_boundary_and_untimed_try`, `test_q2_points_not_credited_to_q1_drive` |
| Scoreless Q1 | `test_scoreless_first_quarter` |
| Tie handling | `test_tie_and_outcomes` |
| Scoring attribution | `test_defensive_td_and_safety_attribution`, `test_score_correction_detected` |
| Duplicate prevention | `test_exact_and_conflicting_duplicates`, `test_team_games_rejects_duplicate_rows` |
| Team normalization | `test_franchise_aliases`, `test_eastern_kickoff_dst`, `test_espn_parse` |
| Invalid / incomplete games | `test_invalid_and_incomplete_games` |
| Independent reconciliation | `test_reconcile_statuses` |
| Coverage | `test_coverage_accounting`, `test_measured_coverage` (runs only where the built dataset exists, so it's skipped in CI) |
| Leakage prevention | `test_features_use_only_prior_games`, `test_target_result_does_not_change_its_features`, `test_violation_detected_and_duplicate_kickoff_rejected` |

**Pregame features (v0).** Each team's prior-8-game rolling Q1 points for/against, win rate and tie rate use `shift(1)` on that team's history ordered by kickoff. 0 of 5,636 rows use any input at or after the target kickoff. 2026 is labelled `HOLDOUT_2026`.

## 9. Missing data and known limitations

1. **Box-score independence.** ESPN's scoreboard is an unofficial, unauthenticated endpoint. It's independent of nflverse play-by-play, but it isn't an official NFL record.
2. **No result-availability time.** `result_available_utc` isn't published by either source, so it's left null rather than estimated.
3. **Kickoff source.** nfldata schedule times contain known errors (London games). ESPN kickoff may reflect a delayed actual start. The earlier of the two is used.
4. **Not loaded:** preseason (not in the source), postseason, and the full-game market lines in `games.csv` (market-blind; never a Q1 proxy).
5. **No Q1 spread history,** so no ATS backtest is possible yet.
6. **Profiles aren't features.** Descriptive profiles pool 10 seasons of roster and coaching change. Only `pregame_features()` output is suitable for modelling, and v0 is a minimal baseline.
7. **2026 data moves.** The 2026 play-by-play and schedule are refreshed nightly upstream. A rebuild with refresh can change the 2026 holdout; the manifest records each file's SHA-256.
8. **Licensing.** nflverse and ESPN terms apply. All raw and processed data stays under `data/` (gitignored). The SportsDatabase licensing review hasn't been done.

## 10. API credits consumed

**Phase 2: 0 Odds API credits.** `PAID_CALLS_FROZEN = True` makes every `--execute` refuse before the key is read. No Odds API endpoint, free or paid, was called in Phase 2.

**Credit investigation, from the quota headers saved in each response's `*.meta.json`**
- The repo's three scans used 96 credits in one unbroken sequence: quota "used" went 30 → 66 → 78 → 126.
- **The 30-credit difference was already spent before this repo's first paid call.** 28 credits were used before the first free key check (2026-12-03 02:4x UTC). 2 more were used between that check and the first scan's dry run.
- No paid request from this repo occurred in either window: the free endpoints cost 0, and the dry run and guard tests sent nothing.
- Neither the 28 nor the 2 appears in this repo's logs. Another tool or agent sharing the key is the likely source; that is **unconfirmed**.

**The 14:30:51 UTC snapshot**
- It was produced by this repo's `odds scan` code, with the new default four markets, 66 seconds after the agent's 3-way scan.
- It is **not** in the agent's command log. No shell history or terminal record shows who ran it.
- It's marked `UNCONFIRMED` in `data/odds_scans/NFL_Q1_ODDS_2026-12-06_20261203T143051Z.provenance.json`. The file itself is unmodified.
- All three snapshots are classified as research pregame snapshots, **not closing lines**.

## 11. Git status and proposed commit

The working tree is on `main` and up to date with `origin/main` at `f0436d7`. Uncommitted:

```
 M .github/workflows/tests.yml   M .gitignore   M README.md   M nfl_q1/__init__.py
 M nfl_q1/__main__.py   M nfl_q1/odds_api.py   M pyproject.toml
?? .python-version   ?? docs/PHASE2_ENGINEERING_REPORT.md   ?? nfl_q1/data_quality.py
?? nfl_q1/data_sources/   ?? nfl_q1/features/   ?? nfl_q1/history.py   ?? tests/test_history.py
```

Verified as excluded from Git: `.env`, `virt/`, `data/` (raw, processed, odds scans, provenance notes), `handoffs/`, `reports/`.

Proposed commit message:

```
V0.2.0: historical NFL Q1 data engine (nflverse + ESPN reconciliation)

- Cached, SHA-256-fingerprinted nflverse schedule/pbp and ESPN scoreboard sources
- Q1 reconstruction (end-state + scoring-event sum) reconciled to ESPN: 2,818/2,818 games
- Game master, team games, drive history, 32-team profiles, league distributions,
  data-quality report, source manifest; 2026 held out
- Leakage-safe v0 pregame features; 18 new tests (34 total pass)
- Phase 2 freeze on paid Odds API calls; Python 3.12.9 pinned; duplicate ignore rule removed
```

## 12. Recommendations for Phase 3

1. **Joint score model first.** Fit a home/away Q1 joint score distribution, for example bivariate count or ordinal models over the observed score lattice (0, 3, 6, 7, 10, 14…). Derive all four markets from it. Baselines: the league score-pair distribution and a home/away team-strength model.
2. **Calibrate the tie probability explicitly.** It's 21.4% on average with 17.6–27.0% seasonal swings. Score with log-loss and reliability curves on rolling-origin splits 2016–2025, then evaluate once on the 2026 holdout.
3. **Richer pregame features,** all as of the prediction cutoff:
   - opening-possession tendency (coin toss defer rates);
   - prior-game Q1 EPA/play and drive success;
   - QB changes;
   - rest and travel;
   - roof and weather.
   Each must have a leakage test like the existing ones.
4. **Line-grid boards.** Price fixed spread and total grids, including integer lines with pushes, plus separate 2-way (tie = push) and 3-way (tie = draw) winner probabilities. The output goes into the seven-file handoff builder, with pinned archive settings for byte-identical ZIPs.
5. **Historical Q1 market data, if wanted for validation,** needs a separately authorized and budgeted source decision. Historical endpoints likely require a paid Odds API plan. The SportsDatabase licence review should come first.
6. **Owner decisions still open:**
   - each book's 2-way Q1 tie rule;
   - who holds the API key and how its usage is logged (the 30-credit gap);
   - whether to adopt ESPN as the standing independent box score source.
