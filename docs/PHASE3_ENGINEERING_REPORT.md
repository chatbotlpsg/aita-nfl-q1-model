# Phase 3 Engineering Report: Independent Q1 Probability Engine (V0.3.0)

**Status:** complete, awaiting ChatGPT review. **Mode:** `RESEARCH_ONLY` on every output; nothing is eligible for wagering.
**Date:** 2026-12-03. **Engineer:** Claude Code (Python engineering agent). **Authorization:** Revised Phase 3 Authorization, Dec 3, 2026.

## 1. Summary

The engine is built and validated on scores only:
- point-in-time features;
- three joint-score models (M0, M1, M2);
- a reproducible 500,000-sim Monte Carlo;
- chronological walk-forward validation 2018–2025;
- tie, margin and total calibration;
- fair odds on fixed Q1 line grids;
- a deterministic seven-file research handoff.

**M2, the opponent-adjusted drive simulation on the 900-second Q1 clock, is the selected model.**
- It beats the empirical league benchmark M0 on out-of-sample 3-way log loss (z = −2.78), Brier (z = −2.81) and exact-score log score (z = −2.55).
- It wins 7 of 8 seasons.
- Its tie rate is calibrated in the large without any post-hoc adjustment (TEST: 21.79% predicted vs 21.80% observed).

Two weaknesses remain:
- **Totals:** over-probabilities run about 2–2.7 pp high on the 2022–25 TEST seasons. M0 has the same bias, which points to scoring-environment drift.
- **Tie discrimination:** game-level tie probabilities span only 0.21–0.23, so the model cannot tell high-tie games from low-tie games.

Restriction compliance:
- **Odds API credits used in Phase 3: 0.** `PAID_CALLS_FROZEN = True` is unchanged; 374 credits remain, as at Phase 2 close.
- No historical odds acquisition and no provider research took place.
- No sportsbook price is read anywhere in the model.
- The 2026 holdout was never scored.
- No commits or pushes were made.

## 2. Restriction compliance

| Restriction | Status |
|---|---|
| Zero paid historical odds acquisition | Met. No provider was contacted, researched or scripted. The SportsDatabase / EndzoneAPI / SportsDataIO investigation is cancelled. |
| Zero Odds API credits for Phase 3 | Met. No Odds API call of any kind; `PAID_CALLS_FROZEN = True` (`nfl_q1/odds_api.py:33`). |
| Market-blind model | Met. Inputs are nflverse play-by-play/drives and ESPN linescores only. nfldata full-game spread/total columns are never read. Manifest: `market_blind: true`, `sportsbook_inputs: "NONE"`. |
| No future leakage | Met and tested (§8). Features, M0 and M2 are fit only on games with kickoff strictly before the cutoff (the first kickoff of the target week). The boards refuse a freeze time at or after the first kickoff. |
| 2026 holdout preserved | Met. Walk-forward stops at 2025; no 2026 game is scored. 2026 games **are used as training history** for prospective 2026 boards (see §10, item 3). |
| RESEARCH_ONLY labeling | Met. Manifest `mode: RESEARCH_ONLY`, `eligible_for_wager: false`; every board row has `eligibility = RESEARCH_ONLY_NOT_APPROVED` and `confidence = RESEARCH_LOW`. |
| No live wagering / automation | Met. No order, scheduling or execution code exists. |
| No automatic commits/pushes | Met. The working tree is left uncommitted for the owner (GitHub Desktop). |
| No changes to unrelated NFL pipelines | Met. Only this repository was touched. |
| No duplication of the Muse Closing Line Agent or the Trading Agent | Met. There is no close collection, EV%, market comparison, ticket selection or grading. Fair odds are a deterministic transform of model probabilities. |
| Preserve the 34 existing tests | Met. All 34 pass unchanged, plus 16 new: **50/50 OK**. |

## 3. Architecture

```
nflverse pbp ─► q1_components (TD / FG / try / misc-2 per team-game, reconciles 5,636/5,636 to verified Q1 points)
             └► drive history (Phase 2) ─► m2_drives.prepare_drives
pregame.py   ─► point-in-time team strengths (gamma-Poisson, time-decayed, venue-relative)    [pit-1]
M0  m0_empirical  league joint score-pair PMF, time-decayed, smoothed toward product of marginals
M1  m1_bayes      Poisson TD/FG/misc per team from M1 strengths; exact 61x61 PMF; teams independent
M2  m2_drives     ridge multinomial logit P(TD), P(FG) per drive (offense, defense, home-offense effects)
                  + league OPP_TD / SAFETY + empirical duration pools; simulated on 900 s clock
simulate.py  ─► 500,000 draws per game, per-game seed SeedSequence([seed, crc32(game_id)]) / PCG64
distributions.py ─► ONE joint PMF ─► 3-way, 2-way(tie push), spreads, totals, margin, total, fair odds
validate.py / pipeline.py ─► tuning (2018-21), walk-forward (2018-25), calibration, convergence
boards.py    ─► FULL_SLATE / WINNER / ATS / TOTAL + MANIFEST + DQ + SHA256SUMS ─► deterministic ZIP
```

**Why M2 captures tie structure without fitting it.** Home and away Q1 scores are negatively correlated in the data (−0.157). Ties (21.4%) and 0–0 games (9.4%) are rarer than independence implies (24.6% and 12.6%). In M2 both teams compete for the same 900 seconds: a long scoring drive by one side leaves less clock for the other. That dependence comes from the clock, not from a fitted parameter. M1 assumes independence and overprices ties by about 5 pp.

**M2 details:**
- Drive classes: TD, FG, OPP_TD, SAFETY, NONE.
- TD vs NONE and FG vs NONE use a ridge multinomial logit with intercept, home-offense, 32 offense and 32 defense dummies. It is fitted by Newton's method with step-halving and a log-sum-exp-stable objective.
- Drive durations are resampled per class from the last 4 seasons.
- A drive that crosses 900 s scores 0 Q1 points and ends the quarter.
- After a defensive TD the same offense receives; otherwise possession flips.
- The opening receiver is home with p ≈ 0.51, estimated from the data.
- TD values are 6/7/8 with time-weighted league frequencies (about 4.5% / 95% / 0.5%).

## 4. Data split and tuning

| Split | Seasons | Use |
|---|---|---|
| Warm-up | 2016–2017 | History only |
| VALIDATION | 2018–2021 (1,040 games) | All hyperparameter selection and the tie-scale fit |
| TEST | 2022–2025 (1,087 games) | Frozen config, scored once |
| HOLDOUT | 2026 | Sealed, not scored |

Weekly cutoff: the earliest kickoff of the season-week. Games earlier in the same week (TNF) are not used for that week's other games. This is conservative.

Selected configuration (`data/processed/model/model_config.json`):

| Model | Hyperparameter grid | Selected | VALIDATION criterion |
|---|---|---|---|
| M0 | fixed a priori | half-life 730 d, alpha 25 | n/a |
| M1 | half-life {180, 365, 730, 1460} × kappa {2, 4, 8, 16, 32} | 365 d, kappa 16 | team-game log-lik −1.56606 |
| M2 | half-life {180, 365, 730, 1460} × ridge {4, 8, 16, 32, 64, 128} | 365 d, ridge 16 (interior optimum) | out-of-sample drive log-lik −1.00022 |

## 5. Walk-forward results (out of sample)

Lower is better for Brier, log loss, log scores and MAE. Walk-forward used 100,000 sims per game (`eval_sims`); production boards use 500,000.

**TEST 2022–2025 (1,087 games)**

| Model | Brier (3-way) | Log loss (3-way) | Exact-score log score | Margin log score | Total log score | Total RPS | Team-pts MAE | Mean p(tie) | Obs tie | Mean p(home) | Obs home |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 0.64675 | 1.06681 | 3.3127 | 2.5523 | 2.2910 | 0.02581 | 3.586 | 0.2116 | 0.2180 | 0.4227 | 0.4149 |
| M1 | 0.64730 | 1.06913 | 3.3351 | 2.5894 | 2.3665 | 0.02647 | 3.557 | 0.2714 | 0.2180 | 0.3806 | 0.4149 |
| **M2** | **0.64142** | **1.05990** | **3.2228** | **2.5417** | **2.2763** | 0.02585 | 3.570 | **0.2179** | 0.2180 | **0.4152** | 0.4149 |

**VALIDATION 2018–2021 (1,040 games)**

| Model | Brier | Log loss | Exact log score | Total log score | Mean p(tie) | Obs tie |
|---|---|---|---|---|---|---|
| M0 | 0.63967 | 1.05552 | 3.4832 | 2.3324 | 0.2202 | 0.2029 |
| M1 | 0.63976 | 1.05806 | 3.4261 | 2.4165 | 0.2635 | 0.2029 |
| **M2** | **0.63469** | **1.04908** | **3.3277** | **2.3146** | 0.2151 | 0.2029 |

**Paired per-game differences, TEST.** Negative favors the first model; z = mean / SE over 1,087 games.

| Comparison | Log loss | Brier | Exact log score | Total log score | Total RPS |
|---|---|---|---|---|---|
| M2 − M0 | −0.00691 (z −2.78) | z −2.81 | z −2.55 | z −2.12 | z +0.46 (tie) |
| M2 − M1 | z −2.27 | — | — | z −8.31 | — |
| M1 − M0 | z +0.5 (no gain) | — | — | z +5.7 (worse) | — |

**Season stability (3-way log loss):**

| Season | M0 | M1 | M2 |
|---|---|---|---|
| 2018 | **1.0564** | 1.0571 | 1.0586 |
| 2019 | 1.0630 | 1.0622 | **1.0559** |
| 2020 | 1.0484 | 1.0548 | **1.0377** |
| 2021 | 1.0544 | 1.0581 | **1.0444** |
| 2022 | 1.0723 | 1.0759 | **1.0686** |
| 2023 | 1.0578 | 1.0570 | **1.0452** |
| 2024 | 1.0696 | 1.0694 | **1.0627** |
| 2025 | 1.0676 | 1.0743 | **1.0631** |

M2 is best in 7 of 8 seasons; 2018 is the exception, by 0.002.

**Interpretation.** The edge of any model over the league base rate is small in absolute terms. A 3-way log loss of 1.060 vs 1.067 is typical for a low-information target like Q1. M1, a classic team-strength Poisson model, does not beat the base rate: its independence assumption costs more than its team information gains. M2's improvement comes mostly from distribution shape (ties, 0–0, the score-pair structure) and only partly from team differentiation.

## 6. Calibration

### 6.1 Tie probability

| TEST | Mean predicted | Observed |
|---|---|---|
| M0 | 0.2116 | 0.2180 |
| M1 | 0.2714 | 0.2180 |
| **M2** | **0.2179** | **0.2180** |

- **Post-hoc tie scaling was tested and rejected for M2.** A tie multiplier fitted on VALIDATION (k = 0.928) worsened TEST log loss from 1.05990 to 1.06038, so M2 ships uncalibrated (`tie_calibration_applied: false`).
- For M1, k = 0.712 improves TEST from 1.0691 to 1.0618, but scaled M1 is still worse than M2.
- **Limitation:** M2's game-level tie probabilities span about 0.207–0.231. Calibration in the large is excellent, but discrimination is weak. Reliability bins are in `validation_summary.json → tie_calibration`.

### 6.2 Margin and total distributions (TEST, M2)

| Event | Predicted | Observed |
|---|---|---|
| margin = 0 | 0.2179 | 0.2180 |
| total = 0 | 0.0937 | 0.0929 |
| total = 7 | 0.2012 | 0.2199 (under-predicted) |
| M1 total = 0 (for contrast) | 0.202 | 0.093 |

### 6.3 Line-level calibration (TEST, M2)

| Line | Predicted | Observed | Note |
|---|---|---|---|
| Over 6.5 | 0.6906 | 0.6826 | |
| Over 7.5 | 0.4894 | 0.4627 | +2.7 pp |
| Over 9.5 | 0.4695 | 0.4453 | +2.4 pp |
| Over 10.5 | 0.3013 | 0.2815 | +2.0 pp |
| Over 13.5 | 0.2498 | 0.2337 | +1.6 pp |
| Home −3.5 | 0.3058 | 0.2999 | |
| Home −1.5 | 0.4039 | 0.4029 | |
| Home −0.5 | 0.4152 | 0.4149 | |
| Home +0.5 | 0.6331 | 0.6329 | |
| Home +3.5 | 0.7414 | 0.7424 | |

- **Spreads are well calibrated. Totals are biased high.** M0, which has no team information, shows the same over bias (+1.3 pp at 7.5). So part of the bias is league Q1 scoring in 2022–25 falling below the time-weighted history, plus M2 under-predicting exactly 7 points.
- This is disclosed in every DQ report. It is the main candidate for Phase 4 work: a recency or environment term, chosen on VALIDATION only.

## 7. Monte Carlo convergence and reproducibility

Run on BUF @ KC with parameters as of 2025-09-01 (`data/processed/model/convergence.json`).

| Check | Result |
|---|---|
| M2, 500k vs 4M-draw reference | max 3-way abs error 0.00067; SE(tie) 0.00058; within 4 SE ✓ |
| M1, 500k Monte Carlo vs exact convolution PMF | max 3-way abs error 0.00089; within 4 SE ✓ |
| Same seed, same game | identical PMF ✓ |
| Production week 13 board | max MC SE on p(tie) 0.00059 per game |
| Production board runtime | about 13 s for 14–15 games at 500k each |

## 8. Tests (50/50 pass)

`python -m unittest discover -s tests -v`: 34 existing tests plus 16 new in `tests/test_model.py`. All use synthetic fixtures with no network or data dependency, so they run in CI.

| Area | Tests |
|---|---|
| Sign convention | home −3.5 covers on a 4-point win, home −4.5 fails, home −4 **pushes**, home +3.5 covers |
| Push handling | every spread/total grid line partitions into win + push + loss = 1; integer total pushes |
| Cross-market consistency | home −0.5 cover = p(home win); home 0 push = p(tie); margin and total PMFs sum to 1 |
| Fair odds | push-aware decimal = (1 − p_push) / p_win; American conversion; p = 0 gives no price |
| M0 / M1 / M2 | valid PMF; M1 exact PMF = M1 Monte Carlo; M2 drive probabilities sum to 1; 1-point scores unreachable |
| Reproducibility | same seed gives an identical PMF; a different game_id gives a different stream |
| **No leakage** | setting every result at/after the cutoff to 21 points and every later drive to TD leaves features, M0 and M2 coefficients bit-identical |
| Deterministic ZIP | same inputs and frozen_at give byte-identical ZIPs; exactly 7 files in fixed order; existing files are never overwritten; wrong file sets rejected; SHA256SUMS covers the 6 payloads and not itself |
| Slate refusals | refuses completed games, missing slates and a freeze time at or after the first kickoff |

## 9. Research handoff (four boards, seven files)

```bash
python -m nfl_q1 model boards --season 2026 --week 13 --frozen-at 2026-12-03T17:00:00Z
```

| File | Content |
|---|---|
| FULL_SLATE_BOARD.csv | one row per game: identity, kickoff_utc, expected Q1 points (home/away/total), p(home lead), p(away lead), p(tie), modal score, confidence, warnings, eligibility, model_id, simulation_count |
| WINNER_BOARD.csv | two rows per game. `Q1_ML_3WAY`: tie is its own outcome and team bets lose on a tie. `Q1_ML_2WAY_TIE_PUSH`: tie refunds the stake, with push-aware fair prices. Both carry decimal and American fair odds and MC standard errors. |
| ATS_BOARD.csv | home line −7.5 … +7.5 in 0.5 steps, HOME and AWAY rows with signed point for the named team, p_win / p_push / p_loss, fair decimal and American (31 lines × 2 sides per game) |
| TOTAL_BOARD.csv | 2.5 … 17.5 in 0.5 steps, OVER/UNDER, same fields (31 lines × 2 per game) |
| MODEL_MANIFEST.json | schema 0.3.0, run_id, season/week, slate dates, model_id `M2_drive_clock_v0.3.0`, package/feature versions, **code_sha256**, generated_at_utc, data_cutoff_utc, training games/drives, market_blind, mode, eligible_for_wager = false, sims, seed and scheme, expected game ids/count, validation status and reference metrics, config, settlement rules, input SHA-256s, line grids, units and precision (9 decimals; mass tolerance 1e-6), file list |
| DATA_QUALITY_REPORT.json | coverage, blocking flags, training-data gap, global warnings (research-only, tie discrimination, totals bias, no market history), convergence state, calibration state, and per-game kickoff sources, prior games, last game, rest days, PMF sum, MC SE and warnings |
| SHA256SUMS.txt | SHA-256 of the six payloads (no self-hash) |

- All four boards come from the same 61×61 joint PMF per game.
- Determinism: fixed ZIP timestamps (= `--frozen-at`), fixed file order, fixed compression and attributes. `run_id` = hash of model id, config, input hashes, code hash, slate, sims and freeze time.

**Produced research packages** (gitignored under `handoffs/`):

| Package | Games | ZIP SHA-256 | Notes |
|---|---|---|---|
| `NFL_Q1_RESEARCH_2026_W13_31c105f35cb537b1.zip` | 14 | `5dc41e118df2ea6f24ac10c4995745d7c72812df6f8b13a267a7ca117161650f` | First kickoff KC @ LAR 2026-12-04 01:15 UTC; training through 2026-12-01 01:15 UTC (3.0-day gap); reproduced byte-identically |
| `NFL_Q1_RESEARCH_2026_W14_7dce421fc544b89b.zip` | 15 | `bc7221120bb602537aa9f8e4c78bd2a33c7fd8c3f98452c9f202289020011c13` | Two weeks out; week 13 results are not in training (10-day gap) |

An independent intake check of the W13 package passed every check:
- CRC;
- no path traversal;
- manifest file list matches the archive;
- every hash verified;
- data cutoff ≤ generation < every kickoff;
- unique games equal the expected games;
- all probabilities finite;
- every mass sums to 1 within 1.1e-16;
- home −0.5 cover equals p(home win) to 1e-9;
- mode, eligibility and market-blind flags correct.

**Week 13 research board (M2, 500,000 sims; NOT a forecast approved for any use):**

| Game | Kickoff (UTC) | E[home] | E[away] | p(home) | p(away) | p(tie) | Modal | Warnings |
|---|---|---|---|---|---|---|---|---|
| KC @ LAR | 2026-12-04T01:15:00Z | 4.82 | 4.18 | 0.437 | 0.356 | 0.207 | 7-0 | - |
| CIN @ CLE | 2026-12-06T18:00:00Z | 4.18 | 4.84 | 0.347 | 0.429 | 0.224 | 0-7 | - |
| DET @ ATL | 2026-12-06T18:00:00Z | 4.52 | 4.86 | 0.369 | 0.413 | 0.218 | 0-7 | - |
| GB @ NO | 2026-12-06T18:00:00Z | 3.70 | 4.90 | 0.314 | 0.466 | 0.219 | 0-7 | - |
| JAX @ CHI | 2026-12-06T18:00:00Z | 4.75 | 4.35 | 0.412 | 0.367 | 0.221 | 7-0 | - |
| LAC @ TB | 2026-12-06T18:00:00Z | 4.33 | 4.07 | 0.405 | 0.374 | 0.221 | 7-0 | HOME_SHORT_REST |
| SF @ NYG | 2026-12-06T18:00:00Z | 4.33 | 5.00 | 0.354 | 0.432 | 0.214 | 0-7 | - |
| WAS @ TEN | 2026-12-06T18:00:00Z | 4.53 | 4.16 | 0.414 | 0.370 | 0.216 | 7-0 | - |
| MIA @ DEN | 2026-12-06T21:05:00Z | 4.63 | 3.83 | 0.441 | 0.340 | 0.218 | 7-0 | - |
| PHI @ ARI | 2026-12-06T21:05:00Z | 4.38 | 4.73 | 0.371 | 0.415 | 0.214 | 0-7 | - |
| BUF @ NE | 2026-12-06T21:25:00Z | 5.08 | 4.74 | 0.409 | 0.375 | 0.216 | 7-0 | - |
| CAR @ MIN | 2026-12-06T21:25:00Z | 4.56 | 3.76 | 0.439 | 0.336 | 0.225 | 7-0 | AWAY_SHORT_REST |
| HOU @ PIT | 2026-12-07T01:20:00Z | 4.13 | 4.09 | 0.390 | 0.391 | 0.219 | 0-3 | - |
| DAL @ SEA | 2026-12-08T01:15:00Z | 5.07 | 4.32 | 0.442 | 0.352 | 0.207 | 7-0 | - |

## 10. Architectural conflicts, gaps and decisions needed

1. **The handoff schema is still a proposal.** Column names follow `NFL Q1 Model Trading Agent LLM/NFL_Q1_HANDOFF_CONTRACT.md` ("proposed… approval pending"). Every minimum field there is present. Extra fields include market, team, settlement_rule_id, American odds, MC SE, modal score and code_sha256. Three-system sign-off (Python, Trading Agent, Muse) is still required before any non-research use.
2. **"Exactly seven files" vs. the contract's optional score PMF / line grid.** The contract says a frozen score PMF enables independent checks, but the owner mandated exactly seven files. The full joint PMF is therefore not shipped. ATS and TOTAL grids are complete half-point grids, and the Trading Agent can check internal consistency from them. *Decision needed:* allow an eighth declared file `SCORE_PMF.csv`, or keep seven.
3. **Meaning of "preserve the 2026 holdout."** I implemented it as "never score or tune on 2026." Prospective 2026 boards do train on completed 2026 games before the slate, because a live forecast must use current information. If ChatGPT intends a stricter reading (freeze training at end of 2025 for all 2026 boards), it is a one-line change, but it would degrade prospective boards. *Confirmation requested.*
4. **2-way Q1 moneyline settlement varies by book.** `Q1_ML_2WAY_TIE_PUSH` assumes a tie refunds the stake. Some books instead offer 2-way Q1 lines that grade a tie as a loss, or use a different scope. That would be the 3-way team price without the draw: same win probability, no push. Muse must record the settlement rule per quote, and the Trading Agent must match on `settlement_rule_id`. The engine already supplies both pricings.
5. **Integer lines.** The grids are half-point only, per the predefined grid. Integer-line push masses are exact in the PMF and are tested (`spread_probs(P, -4)`), but they are not on the boards. If books post integer Q1 lines (Q1 total 7 or 10 is plausible), the grid should add integers. *Decision needed.*
6. **Totals bias, about +2.5 pp on overs (TEST).** Disclosed, not corrected. Fixing it on TEST would leak. A proposed Phase 4 item is a league-environment recency term selected on VALIDATION, re-scored once on TEST.
7. **Weak tie discrimination.** M2's tie probabilities are nearly constant across games. Candidate drivers (pace, early-script tendencies, drive-length profiles per team) are not yet modeled.
8. **Features not in M2.** Rest days, prior games and kickoff source are computed point-in-time, but they only produce warnings. M2 has no QB, injury, weather or roster information. This is acceptable for research; it matters for approval.
9. **Data freshness.** History runs through 2026-12-01 (week 12 MNF). The cached nfldata `games.csv` has no week 13 results yet. It is used only for the future schedule, never for training. Weekly operation needs `history build` re-run after each week, which is a free nflverse/ESPN refresh.
10. **No market evidence exists.** Because historical odds acquisition is deferred, there is no historical profitability, EV or CLV evaluation. None is claimed. Market evaluation can only come prospectively: Muse closes compared by the Trading Agent.
11. **Confidence field.** Every row is `RESEARCH_LOW`. A graded confidence scheme needs an approved definition.
12. **New dependency declaration.** `numpy>=1.26` is now declared in `pyproject.toml`. It was already imported transitively through pandas.

## 11. Files changed

| File | Change |
|---|---|
| `nfl_q1/features/q1_components.py` | **new.** TD / FG / try / misc-2 components per team-game from pbp; reconciles to verified Q1 points |
| `nfl_q1/features/pregame.py` | **new.** Point-in-time strengths (pit-1); raises on leakage |
| `nfl_q1/model/__init__.py` | **new.** `MODEL_FAMILY_VERSION = "0.3.0"` |
| `nfl_q1/model/distributions.py` | **new.** Joint PMF utilities, markets, push-aware fair odds, scoring rules |
| `nfl_q1/model/m0_empirical.py` | **new.** M0 benchmark |
| `nfl_q1/model/m1_bayes.py` | **new.** M1 gamma-Poisson team scoring, exact PMF and sampler |
| `nfl_q1/model/m2_drives.py` | **new.** M2 drive-clock model (fit, simulate, drive log-lik) |
| `nfl_q1/model/simulate.py` | **new.** Seeded Monte Carlo, SE, convergence |
| `nfl_q1/model/validate.py` | **new.** Splits, tuning, walk-forward, tie scale, calibration, summaries |
| `nfl_q1/model/pipeline.py` | **new.** Orchestration: inputs (with SHA-256), tune, validate, convergence |
| `nfl_q1/model/boards.py` | **new.** Four boards, manifest, DQ, SHA256SUMS, deterministic ZIP, slate and freeze guards |
| `nfl_q1/__main__.py` | `model {tune, validate, convergence, boards}` CLI |
| `tests/test_model.py` | **new.** 16 Phase 3 tests |
| `README.md` | Roadmap revised (historical odds deferred; prospective evidence path); V0.3.0 section |
| `pyproject.toml`, `nfl_q1/__init__.py` | Version 0.3.0; numpy declared |
| `docs/PHASE3_ENGINEERING_REPORT.md` | **new.** This report |

Generated, gitignored artifacts:
- `data/processed/model/`: components parquet, tuning_results.json, model_config.json, walk_forward_predictions.parquet, validation_summary.json, paired_differences.json, convergence.json.
- `handoffs/`: the two research ZIPs.

Input data SHA-256 (from `data/processed/history/`):

| File | SHA-256 |
|---|---|
| game master | `ff78db7e4e4fdb49224075ccccb0ccd50698dc051ce03f573bb593ca185d67a2` |
| drive history | `df56dfa0637aec9f849ea969ec0f7d1f10510b218c3573298e3fd724780df0ac` |
| source manifest | `00ea92d830d227883c2fb74d5eedfb40d80321353193eb4e22fed65cf07f0c02` |

## 12. Reproduce

```bash
python -m unittest discover -s tests -v                    # 50 tests, no data needed
python -m nfl_q1 history build --seasons 2016-2026 --no-refresh
python -m nfl_q1 model tune                                # ~5 min, VALIDATION only
python -m nfl_q1 model validate                            # ~5 min, walk-forward 2018-2025
python -m nfl_q1 model convergence
python -m nfl_q1 model boards --season 2026 --week 13 --frozen-at 2026-12-03T17:00:00Z
```

## 13. Proposed commit message (owner commits via GitHub Desktop)

```
Phase 3 (V0.3.0): independent Q1 probability engine, research only

- Point-in-time features (pit-1) and Q1 scoring components from nflverse
- M0 empirical joint benchmark, M1 gamma-Poisson, M2 drive-clock simulation
- Seeded 500k Monte Carlo; walk-forward 2018-2025 (2026 holdout sealed)
- Tie / margin / total calibration; fair odds on Q1 line grids
- Deterministic seven-file RESEARCH_ONLY handoff (four boards from one joint PMF)
- 16 new tests (50 total); roadmap: historical odds acquisition deferred
- Market-blind; zero Odds API credits used

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

## 14. Requested review decisions (ChatGPT / owner)

1. Approve M2 as the research-stage model of record.
2. Confirm the 2026 holdout interpretation (§10.3).
3. Decide between seven files and seven plus `SCORE_PMF.csv` (§10.2).
4. Decide whether to add integer lines to the ATS and TOTAL grids (§10.5).
5. Sign off on, or amend, the handoff column schema with the Trading Agent and Muse (§10.1, §10.4).
6. Authorize Phase 4 scope. Candidates: a totals environment term, tie discriminators, the weekly refresh workflow.

No Phase 4 work, API credit use or model change will begin until authorized.
