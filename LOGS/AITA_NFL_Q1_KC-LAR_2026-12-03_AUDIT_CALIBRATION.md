# AITA NFL Q1 — Audit & Calibration: KC @ LAR, 2026-12-03 (TNF)

**Status: PARTIAL_AUDIT** | audit_revision: r1 | prior_revision: none | generated_at_utc: 2026-12-04T04:26:20Z
**PAPER / RESEARCH ONLY. Actual stake 0u. Capital authorization BLOCKED. Dataset A unchanged.**

Project-convention alias: `AITA_NFL_Q1_1203_TNF_89a353d4ffe4dfce_AUDIT_CALIBRATION.md`

> **Why PARTIAL.** (1) The Q1 line score (KC 0 – LAR 0) and final (KC 17 – LAR 10) come only from the user-supplied quote/result CSV. An official NFL or corroborated line score could not be retrieved at audit time, so every settlement below is **RESULT_PROVISIONAL**. (2) No Muse close delivery was received, so every CLV field is **NO_CLV / NA**. (3) No prospective paper decisions exist: entry quotes reached the desk after kickoff. A revision r2 is required once the official Q1 score and the Muse closes are delivered.

---

## 1. Identity and provenance

| Field | Value |
|---|---|
| League / market family | NFL, first quarter only (Q1 ML 3-way, Q1 ML 2-way tie-push, Q1 spread, Q1 total) |
| Slate | 2026 Week 13, `1203_TNF`, Thu 2026-12-03 America/Chicago |
| Event | KC @ LAR, kickoff 2026-12-04T01:15:00Z (7:15 PM CST), SoFi Stadium |
| Handoff game_id / quote game_id | `2026_13_KC_LA` / `2026_13_KC_LAR`. Joined explicitly on season, week, kickoff UTC, teams and period=Q1 (not a silent alias join) |
| Quote event_id | `06e52a676b516186989e3b181a37c8a7` (the-odds-api) |
| Run ID (primary, predeclared) | `89a353d4ffe4dfce`, slate split of frozen parent `31c105f35cb537b1` (14 games); `resimulated=false` |
| Model | `M2_drive_clock_v0.3.0`, model_version 0.3.0, feature_version `pit-1`, schema 0.3.0 |
| Code SHA-256 | `fa41be49bc2447e16a3992453d1ed59ca5e603d20adb6f7a92a67b6b1c30403b` |
| Handoff ZIP SHA-256 | `bcdc4a18c7ccc584726971cd30533c5d3d075a663ed3b1e83ce3283d25fb43ec` |
| Manifest SHA-256 (per SHA256SUMS) | `27753f15f332df552a749811a0820d0cf3632e9ab3e3f2a81666b8d2afa59bcd`. All 6 payload hashes re-verified from raw bytes: PASS |
| Quote/result CSV SHA-256 | `8e503b0c243d454b6d3c50661b4a69dab48e42344e519a4ea5e6cd6446f51f71` (`2026-12-03_NFL_Q1.csv`, 51 rows, 7 books) |
| Simulations / seed | 500,000 / 20261203 (PCG64, `SeedSequence([seed, crc32(game_id)])`); max MC SE on tie = 0.00057 |
| Timestamps | data cutoff 2026-12-01T01:15Z ≤ forecast freeze 2026-12-03T17:00Z < package built 2026-12-04T01:00:48Z < kickoff 01:15Z |
| Pregame provenance | **PREGAME_UNVERIFIED**: the parent freeze is a label with no independent pregame anchor |
| Gate | `mode=RESEARCH_ONLY`, `model_eligibility=RESEARCH_ONLY_NOT_APPROVED`, `eligible_for_wager=false`, `market_blind=true`, `sportsbook_inputs=NONE` |
| Validation reference | Walk-forward 2018–2025 (VALIDATION 2018–21, n=1,040; TEST 2022–25, n=1,087); 2026 holdout sealed. TEST log loss (3-way) 1.0599, Brier3 0.6414 |
| Tie calibration | Not applied: a validation-fitted tie scale degraded TEST log loss |
| Quote capture | captured_at 2026-12-04T01:08:11Z (409 s before kickoff); book updates 01:05:44–01:07:53Z |
| Quote delivery to desk | ≈2026-12-04T04:23Z (10:23 PM CT), **after** the game, with results already embedded |
| Closing data | **None delivered by Muse**: NO_CLV for every row |

**Ownership boundary preserved.** Python probabilities are reproduced verbatim from the frozen CSVs (9-decimal precision in the source, shown at 4–6 here). Nothing was rerun, blended, shrunk or recalibrated. EV, edge and market-fair figures are trading-agent derivations from the frozen masses and the supplied quotes.

---

## 2. Original forecast (frozen, unmodified)

### 2.1 Winner / score summary (FULL_SLATE_BOARD, WINNER_BOARD)

| Field | Value |
|---|---|
| Model Q1 outcome (plurality) | LAR leads after Q1 |
| p(LAR lead) / p(KC lead) / p(Q1 tie) | 0.436600 / 0.356082 / 0.207318 (sum 1.000000) |
| 3-way fair odds | LAR +129 / KC +181 / Tie +382 |
| 2-way tie-push fair odds | LAR −123 / KC +123 (LAR conditional on no tie = 55.1%) |
| Expected Q1 points | LAR 4.8215, KC 4.1775, total 8.9990 |
| Modal exact score | `7-0` at 9.81% (orientation not declared in schema) |
| Confidence class | RESEARCH_LOW |
| Full-slate probability rank | 1 of 1 (single-game slate) |
| ATS/TOTAL grids | 31 home-spread lines (−7.5…+7.5) and 31 totals (2.5…17.5), both sides: 62 + 62 rows |

### 2.2 Trading-agent interpretation (distinct from model output)

Pregame boards were rendered at ~01:09Z with **no prices** (PRICE REQUIRED; no EV; no ticket). A priced board was rendered retrospectively at ~04:23Z after the quote file arrived. Under the rule that a price discovered after the game cannot become an ex-ante ticket, **no paper decision was recorded**. Decisions in §4 are therefore audit classifications (WATCH-BLOCKED / PASS / REJECT), not prospective tickets.

**Correction vs chat board (r1):** the chat bottom line said "13 distinct priced positions". The correct count at confirmed-rule books is **15** (14 after removing one duplicate economic position). The positive-EV count (4 after deduplication) is unchanged.

---

## 3. Results

| Game ID | Matchup | Q1 away (KC) | Q1 home (LAR) | Final KC–LAR | Status | Source | Retrieved UTC |
|---|---|---|---|---|---|---|---|
| 2026_13_KC_LA | KC @ LAR | 0 | 0 | 17–10 | **PROVISIONAL** | User-supplied CSV `2026-12-03_NFL_Q1.csv` (`q1_away_points`, `q1_home_points`) | 2026-12-04T04:23Z |

Corroboration available: books in the same file settled DraftKings, FanDuel and BetMGM 2-way Q1 ML as VOID and the 3-way Draw as WIN. That is consistent with a tied Q1, but it is the same delivery, not independent evidence. Official-source lookup: a search for the game's result at audit time returned only historical (2022) Chiefs–Rams results, and the Fox Sports box-score page for this game still showed it as upcoming. Required for r2: official NFL game-book or line-score URL/ID plus retrieval time.

---

## 4. Mandatory quantitative calibration tables

Conventions: probabilities on a 0–1 scale; American odds; EV% = 100·(p_win·b − p_loss), with pushes at zero; edge_pp = 100·(p_win/(p_win+p_loss) − 1/d); p_market_fair = proportional devig of the same book's complete, contemporaneous, same-rule market (2-way or 3-way as applicable). forecast_phase = SINGLE (one frozen run; no early/late split). forecast_timestamp = 2026-12-03T17:00:00Z (freeze label, PREGAME_UNVERIFIED). p_calibrated, p_low and p_high = NA (not supplied in the handoff). model_version = 0.3.0 for all rows. Scoring uses the conditional non-push binary probability; PUSH/VOID rows are excluded from Brier and log loss. No clipping was needed.

### 4A. Priced forecast rows: identity and frozen model values (one row per quote snapshot)

| forecast_id | market_type | selection | market_line | sportsbook | p_model (win) | p_push | p_loss | fair_odds | ev_rank (agent, distinct confirmed) |
|---|---|---|---|---|---|---|---|---|---|
| Q01 | Q1 ML 2-way (tie push) | KC | — | BetMGM | 0.3561 | 0.2073 | 0.4366 | +123 | 9 |
| Q02 | Q1 ML 2-way (tie push) | LAR | — | BetMGM | 0.4366 | 0.2073 | 0.3561 | -123 | NA |
| Q03 | Q1 spread | KC | +3.5 | BetMGM | 0.6842 | 0.0000 | 0.3158 | -217 | 8 |
| Q04 | Q1 spread | LAR | -3.5 | BetMGM | 0.3158 | 0.0000 | 0.6842 | +217 | 7 |
| Q05 | Q1 total | Over | 8.5 | BetMGM | 0.5035 | 0.0000 | 0.4965 | -101 | 6 |
| Q06 | Q1 total | Under | 8.5 | BetMGM | 0.4965 | 0.0000 | 0.5035 | +101 | 14 |
| Q07 | Q1 ML 2-way (tie push) | KC | — | BetOnline.ag | 0.3561 | 0.2073 | 0.4366 | +123 | NA |
| Q08 | Q1 ML 2-way (tie push) | LAR | — | BetOnline.ag | 0.4366 | 0.2073 | 0.3561 | -123 | NA |
| Q09 | Q1 spread | KC | +0.5 | BetOnline.ag | 0.5634 | 0.0000 | 0.4366 | -129 | NA |
| Q10 | Q1 spread | LAR | -0.5 | BetOnline.ag | 0.4366 | 0.0000 | 0.5634 | +129 | NA |
| Q11 | Q1 total | Over | 7.5 | BetOnline.ag | 0.5048 | 0.0000 | 0.4952 | -102 | NA |
| Q12 | Q1 total | Under | 7.5 | BetOnline.ag | 0.4952 | 0.0000 | 0.5048 | +102 | NA |
| Q13 | Q1 ML 3-way | Draw | — | BetRivers | 0.2073 | 0.0000 | 0.7927 | +382 | NA |
| Q14 | Q1 ML 3-way | KC | — | BetRivers | 0.3561 | 0.0000 | 0.6439 | +181 | NA |
| Q15 | Q1 ML 3-way | LAR | — | BetRivers | 0.4366 | 0.0000 | 0.5634 | +129 | NA |
| Q16 | Q1 ML 2-way (tie push) | KC | — | BetRivers | 0.3561 | 0.2073 | 0.4366 | +123 | NA |
| Q17 | Q1 ML 2-way (tie push) | LAR | — | BetRivers | 0.4366 | 0.2073 | 0.3561 | -123 | NA |
| Q18 | Q1 spread | KC | -1.5 | BetRivers | 0.3453 | 0.0000 | 0.6547 | +190 | NA |
| Q19 | Q1 spread | LAR | +1.5 | BetRivers | 0.6547 | 0.0000 | 0.3453 | -190 | NA |
| Q20 | Q1 total | Over | 7.5 | BetRivers | 0.5048 | 0.0000 | 0.4952 | -102 | NA |
| Q21 | Q1 total | Under | 7.5 | BetRivers | 0.4952 | 0.0000 | 0.5048 | +102 | NA |
| Q22 | Q1 ML 2-way (tie push) | KC | — | BetUS | 0.3561 | 0.2073 | 0.4366 | +123 | NA |
| Q23 | Q1 ML 2-way (tie push) | LAR | — | BetUS | 0.4366 | 0.2073 | 0.3561 | -123 | NA |
| Q24 | Q1 spread | KC | +0.5 | BetUS | 0.5634 | 0.0000 | 0.4366 | -129 | NA |
| Q25 | Q1 spread | LAR | -0.5 | BetUS | 0.4366 | 0.0000 | 0.5634 | +129 | NA |
| Q26 | Q1 total | Over | 7.5 | BetUS | 0.5048 | 0.0000 | 0.4952 | -102 | NA |
| Q27 | Q1 total | Under | 7.5 | BetUS | 0.4952 | 0.0000 | 0.5048 | +102 | NA |
| Q28 | Q1 ML 2-way (tie push) | KC | — | Bovada | 0.3561 | 0.2073 | 0.4366 | +123 | NA |
| Q29 | Q1 ML 2-way (tie push) | LAR | — | Bovada | 0.4366 | 0.2073 | 0.3561 | -123 | NA |
| Q30 | Q1 spread | KC | +0.5 | Bovada | 0.5634 | 0.0000 | 0.4366 | -129 | NA |
| Q31 | Q1 spread | LAR | -0.5 | Bovada | 0.4366 | 0.0000 | 0.5634 | +129 | NA |
| Q32 | Q1 total | Over | 7.5 | Bovada | 0.5048 | 0.0000 | 0.4952 | -102 | NA |
| Q33 | Q1 total | Under | 7.5 | Bovada | 0.4952 | 0.0000 | 0.5048 | +102 | NA |
| Q34 | Q1 ML 3-way | Draw | — | DraftKings | 0.2073 | 0.0000 | 0.7927 | +382 | 12 |
| Q35 | Q1 ML 3-way | KC | — | DraftKings | 0.3561 | 0.0000 | 0.6439 | +181 | 13 |
| Q36 | Q1 ML 3-way | LAR | — | DraftKings | 0.4366 | 0.0000 | 0.5634 | +129 | 1 |
| Q37 | Q1 ML 2-way (tie push) | KC | — | DraftKings | 0.3561 | 0.2073 | 0.4366 | +123 | NA |
| Q38 | Q1 ML 2-way (tie push) | LAR | — | DraftKings | 0.4366 | 0.2073 | 0.3561 | -123 | NA |
| Q39 | Q1 spread | KC | +0.5 | DraftKings | 0.5634 | 0.0000 | 0.4366 | -129 | 10 |
| Q40 | Q1 spread | LAR | -0.5 | DraftKings | 0.4366 | 0.0000 | 0.5634 | +129 | 3 |
| Q41 | Q1 total | Over | 7.5 | DraftKings | 0.5048 | 0.0000 | 0.4952 | -102 | 4 |
| Q42 | Q1 total | Under | 7.5 | DraftKings | 0.4952 | 0.0000 | 0.5048 | +102 | NA |
| Q43 | Q1 ML 3-way | Draw | — | FanDuel | 0.2073 | 0.0000 | 0.7927 | +382 | NA |
| Q44 | Q1 ML 3-way | KC | — | FanDuel | 0.3561 | 0.0000 | 0.6439 | +181 | NA |
| Q45 | Q1 ML 3-way | LAR | — | FanDuel | 0.4366 | 0.0000 | 0.5634 | +129 | NA |
| Q46 | Q1 ML 2-way (tie push) | KC | — | FanDuel | 0.3561 | 0.2073 | 0.4366 | +123 | NA |
| Q47 | Q1 ML 2-way (tie push) | LAR | — | FanDuel | 0.4366 | 0.2073 | 0.3561 | -123 | 2 |
| Q48 | Q1 spread | KC | -1.5 | FanDuel | 0.3453 | 0.0000 | 0.6547 | +190 | 15 |
| Q49 | Q1 spread | LAR | +1.5 | FanDuel | 0.6547 | 0.0000 | 0.3453 | -190 | 5 |
| Q50 | Q1 total | Over | 7.5 | FanDuel | 0.5048 | 0.0000 | 0.4952 | -102 | NA |
| Q51 | Q1 total | Under | 7.5 | FanDuel | 0.4952 | 0.0000 | 0.5048 | +102 | 11 |

### 4B. Priced forecast rows: market, EV, decision

| forecast_id | detection_odds | detection_utc (book update) | entry_odds | closing_odds | closing_source | p_market_fair % | break_even % | edge_pp (conditional) | original_ev_pct | clv_pp | clv_price | decision | stake |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Q01 | -105 | 2026-12-04T01:07:11Z | NA | NA | NA (Muse not delivered) | 48.9 | 51.2 | -6.3 | -9.7 | NA | NA | PASS (no edge) | 0u |
| Q02 | -115 | 2026-12-04T01:07:11Z | NA | NA | NA (Muse not delivered) | 51.1 | 53.5 | **+1.6** | **+2.4** | NA | NA | WATCH-BLOCKED (research-only, post-kick delivery) | 0u |
| Q03 | -295 | 2026-12-04T01:07:11Z | NA | NA | NA (Muse not delivered) | 69.8 | 74.7 | -6.3 | -8.4 | NA | NA | PASS (no edge) | 0u |
| Q04 | +210 | 2026-12-04T01:07:11Z | NA | NA | NA (Muse not delivered) | 30.2 | 32.3 | -0.7 | -2.1 | NA | NA | PASS (no edge) | 0u |
| Q05 | -105 | 2026-12-04T01:07:11Z | NA | NA | NA (Muse not delivered) | 47.5 | 51.2 | -0.9 | -1.7 | NA | NA | PASS (no edge) | 0u |
| Q06 | -130 | 2026-12-04T01:07:11Z | NA | NA | NA (Muse not delivered) | 52.5 | 56.5 | -6.9 | -12.2 | NA | NA | PASS (no edge) | 0u |
| Q07 | +100 | 2026-12-04T01:05:44Z | NA | NA | NA (Muse not delivered) | 47.8 | 50.0 | -5.1 | -8.1 | NA | NA | REJECT (rule unverified) | 0u |
| Q08 | -120 | 2026-12-04T01:05:44Z | NA | NA | NA (Muse not delivered) | 52.2 | 54.5 | **+0.5** | **+0.8** | NA | NA | REJECT (rule unverified) | 0u |
| Q09 | -150 | 2026-12-04T01:05:44Z | NA | NA | NA (Muse not delivered) | 58.0 | 60.0 | -3.7 | -6.1 | NA | NA | REJECT (rule unverified) | 0u |
| Q10 | +130 | 2026-12-04T01:05:44Z | NA | NA | NA (Muse not delivered) | 42.0 | 43.5 | **+0.2** | **+0.4** | NA | NA | REJECT (rule unverified) | 0u |
| Q11 | +115 | 2026-12-04T01:05:44Z | NA | NA | NA (Muse not delivered) | 44.7 | 46.5 | **+4.0** | **+8.5** | NA | NA | REJECT (rule unverified) | 0u |
| Q12 | -135 | 2026-12-04T01:05:44Z | NA | NA | NA (Muse not delivered) | 55.3 | 57.4 | -7.9 | -13.8 | NA | NA | REJECT (rule unverified) | 0u |
| Q13 | +310 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 22.6 | 24.4 | -3.7 | -15.0 | NA | NA | REJECT (rule unverified) | 0u |
| Q14 | +135 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 39.4 | 42.6 | -6.9 | -16.3 | NA | NA | REJECT (rule unverified) | 0u |
| Q15 | +143 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 38.1 | 41.2 | **+2.5** | **+6.1** | NA | NA | REJECT (rule unverified) | 0u |
| Q16 | -115 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 50.7 | 53.5 | -8.6 | -12.7 | NA | NA | REJECT (rule unverified) | 0u |
| Q17 | -108 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 49.3 | 51.9 | **+3.2** | **+4.8** | NA | NA | REJECT (rule unverified) | 0u |
| Q18 | +148 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 38.5 | 40.3 | -5.8 | -14.4 | NA | NA | REJECT (rule unverified) | 0u |
| Q19 | -182 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 61.5 | 64.5 | **+0.9** | **+1.4** | NA | NA | REJECT (rule unverified) | 0u |
| Q20 | +100 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 47.4 | 50.0 | **+0.5** | **+1.0** | NA | NA | REJECT (rule unverified) | 0u |
| Q21 | -125 | 2026-12-04T01:07:14Z | NA | NA | NA (Muse not delivered) | 52.6 | 55.6 | -6.0 | -10.9 | NA | NA | REJECT (rule unverified) | 0u |
| Q22 | -110 | 2026-12-04T01:07:21Z | NA | NA | NA (Muse not delivered) | 49.0 | 52.4 | -7.5 | -11.3 | NA | NA | REJECT (rule unverified) | 0u |
| Q23 | -120 | 2026-12-04T01:07:21Z | NA | NA | NA (Muse not delivered) | 51.0 | 54.5 | **+0.5** | **+0.8** | NA | NA | REJECT (rule unverified) | 0u |
| Q24 | -150 | 2026-12-04T01:07:21Z | NA | NA | NA (Muse not delivered) | 56.9 | 60.0 | -3.7 | -6.1 | NA | NA | REJECT (rule unverified) | 0u |
| Q25 | +120 | 2026-12-04T01:07:21Z | NA | NA | NA (Muse not delivered) | 43.1 | 45.5 | -1.8 | -3.9 | NA | NA | REJECT (rule unverified) | 0u |
| Q26 | +105 | 2026-12-04T01:07:21Z | NA | NA | NA (Muse not delivered) | 45.9 | 48.8 | **+1.7** | **+3.5** | NA | NA | REJECT (rule unverified) | 0u |
| Q27 | -135 | 2026-12-04T01:07:21Z | NA | NA | NA (Muse not delivered) | 54.1 | 57.4 | -7.9 | -13.8 | NA | NA | REJECT (rule unverified) | 0u |
| Q28 | -105 | 2026-12-04T01:07:47Z | NA | NA | NA (Muse not delivered) | 48.0 | 51.2 | -6.3 | -9.7 | NA | NA | REJECT (rule unverified) | 0u |
| Q29 | -125 | 2026-12-04T01:07:47Z | NA | NA | NA (Muse not delivered) | 52.0 | 55.6 | -0.5 | -0.7 | NA | NA | REJECT (rule unverified) | 0u |
| Q30 | -175 | 2026-12-04T01:07:47Z | NA | NA | NA (Muse not delivered) | 59.9 | 63.6 | -7.3 | -11.5 | NA | NA | REJECT (rule unverified) | 0u |
| Q31 | +135 | 2026-12-04T01:07:47Z | NA | NA | NA (Muse not delivered) | 40.1 | 42.6 | **+1.1** | **+2.6** | NA | NA | REJECT (rule unverified) | 0u |
| Q32 | +105 | 2026-12-04T01:07:47Z | NA | NA | NA (Muse not delivered) | 45.9 | 48.8 | **+1.7** | **+3.5** | NA | NA | REJECT (rule unverified) | 0u |
| Q33 | -135 | 2026-12-04T01:07:47Z | NA | NA | NA (Muse not delivered) | 54.1 | 57.4 | -7.9 | -13.8 | NA | NA | REJECT (rule unverified) | 0u |
| Q34 | +330 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 22.2 | 23.3 | -2.5 | -10.9 | NA | NA | PASS (no edge) | 0u |
| Q35 | +150 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 38.1 | 40.0 | -4.4 | -11.0 | NA | NA | PASS (no edge) | 0u |
| Q36 | +140 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 39.7 | 41.7 | **+2.0** | **+4.8** | NA | NA | WATCH-BLOCKED (research-only, post-kick delivery) | 0u |
| Q37 | -106 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 49.1 | 51.5 | -6.5 | -10.1 | NA | NA | PASS (no edge) | 0u |
| Q38 | -114 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 50.9 | 53.3 | **+1.8** | **+2.7** | NA | NA | WATCH-BLOCKED (research-only, post-kick delivery) | 0u |
| Q39 | -167 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 59.7 | 62.5 | -6.2 | -9.9 | NA | NA | PASS (no edge) | 0u |
| Q40 | +137 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 40.3 | 42.2 | **+1.5** | **+3.5** | NA | NA | REJECT (duplicate of 3-way LAR) | 0u |
| Q41 | +104 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 46.8 | 49.0 | **+1.5** | **+3.0** | NA | NA | WATCH-BLOCKED (research-only, post-kick delivery) | 0u |
| Q42 | -126 | 2026-12-04T01:06:00Z | NA | NA | NA (Muse not delivered) | 53.2 | 55.8 | -6.2 | -11.2 | NA | NA | PASS (no edge) | 0u |
| Q43 | +290 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 23.2 | 25.6 | -4.9 | -19.1 | NA | NA | PASS (no edge) | 0u |
| Q44 | +135 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 38.4 | 42.6 | -6.9 | -16.3 | NA | NA | PASS (no edge) | 0u |
| Q45 | +135 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 38.4 | 42.6 | **+1.1** | **+2.6** | NA | NA | WATCH-BLOCKED (research-only, post-kick delivery) | 0u |
| Q46 | -110 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 50.0 | 52.4 | -7.5 | -11.3 | NA | NA | PASS (no edge) | 0u |
| Q47 | -110 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 50.0 | 52.4 | **+2.7** | **+4.1** | NA | NA | WATCH-BLOCKED (research-only, post-kick delivery) | 0u |
| Q48 | +152 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 37.8 | 39.7 | -5.2 | -13.0 | NA | NA | PASS (no edge) | 0u |
| Q49 | -188 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 62.2 | 65.3 | **+0.2** | **+0.3** | NA | NA | WATCH-BLOCKED (research-only, post-kick delivery) | 0u |
| Q50 | +102 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 47.2 | 49.5 | **+1.0** | **+2.0** | NA | NA | WATCH-BLOCKED (research-only, post-kick delivery) | 0u |
| Q51 | -124 | 2026-12-04T01:07:53Z | NA | NA | NA (Muse not delivered) | 52.8 | 55.4 | -5.8 | -10.5 | NA | NA | PASS (no edge) | 0u |

### 4C. Priced forecast rows: settlement and scoring

| forecast_id | final_score (Q1 KC–LAR) | settlement | file_outcome_result | outcome_binary | realized_pnl | realized_roi_pct | hypothetical_flat_1u_pnl | brier_score (cond.) | log_loss (cond.) | data_quality_flag | failure_mode_id |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Q01 | 0–0 | VOID (tie refund) | VOID | NA | NA | NA | +0.000 | NA | NA | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-10, FM-01 |
| Q02 | 0–0 | VOID (tie refund) | VOID | NA | NA | NA | +0.000 | NA | NA | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-10, FM-01 |
| Q03 | 0–0 | WIN | WIN | 1 | NA | NA | +0.339 | 0.0997 | 0.3795 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q04 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.0997 | 0.3795 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q05 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.2535 | 0.7002 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-04, FM-01 |
| Q06 | 0–0 | WIN | WIN | 1 | NA | NA | +0.769 | 0.2535 | 0.7002 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q07 | 0–0 | VOID (tie refund) | TIE_RULE_UNVERIFIED | NA | NA | NA | +0.000 | NA | NA | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q08 | 0–0 | VOID (tie refund) | TIE_RULE_UNVERIFIED | NA | NA | NA | +0.000 | NA | NA | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q09 | 0–0 | WIN | WIN | 1 | NA | NA | +0.667 | 0.1906 | 0.5738 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q10 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1906 | 0.5738 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q11 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.2548 | 0.7028 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-04, FM-01 |
| Q12 | 0–0 | WIN | WIN | 1 | NA | NA | +0.741 | 0.2548 | 0.7028 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q13 | 0–0 | WIN | WIN | 1 | NA | NA | +3.100 | 0.6283 | 1.5735 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q14 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1268 | 0.4402 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q15 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1906 | 0.5738 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q16 | 0–0 | VOID (tie refund) | TIE_RULE_UNVERIFIED | NA | NA | NA | +0.000 | NA | NA | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q17 | 0–0 | VOID (tie refund) | TIE_RULE_UNVERIFIED | NA | NA | NA | +0.000 | NA | NA | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q18 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1192 | 0.4236 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q19 | 0–0 | WIN | WIN | 1 | NA | NA | +0.549 | 0.1192 | 0.4236 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q20 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.2548 | 0.7028 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-04, FM-01 |
| Q21 | 0–0 | WIN | WIN | 1 | NA | NA | +0.800 | 0.2548 | 0.7028 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q22 | 0–0 | VOID (tie refund) | TIE_RULE_UNVERIFIED | NA | NA | NA | +0.000 | NA | NA | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q23 | 0–0 | VOID (tie refund) | TIE_RULE_UNVERIFIED | NA | NA | NA | +0.000 | NA | NA | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q24 | 0–0 | WIN | WIN | 1 | NA | NA | +0.667 | 0.1906 | 0.5738 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q25 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1906 | 0.5738 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q26 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.2548 | 0.7028 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-04, FM-01 |
| Q27 | 0–0 | WIN | WIN | 1 | NA | NA | +0.741 | 0.2548 | 0.7028 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q28 | 0–0 | VOID (tie refund) | TIE_RULE_UNVERIFIED | NA | NA | NA | +0.000 | NA | NA | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q29 | 0–0 | VOID (tie refund) | TIE_RULE_UNVERIFIED | NA | NA | NA | +0.000 | NA | NA | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-10, FM-01 |
| Q30 | 0–0 | WIN | WIN | 1 | NA | NA | +0.571 | 0.1906 | 0.5738 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q31 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1906 | 0.5738 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q32 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.2548 | 0.7028 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-04, FM-01 |
| Q33 | 0–0 | WIN | WIN | 1 | NA | NA | +0.741 | 0.2548 | 0.7028 | RULE_UNVERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-07, FM-01 |
| Q34 | 0–0 | WIN | WIN | 1 | NA | NA | +3.300 | 0.6283 | 1.5735 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-10, FM-01 |
| Q35 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1268 | 0.4402 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q36 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1906 | 0.5738 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q37 | 0–0 | VOID (tie refund) | VOID | NA | NA | NA | +0.000 | NA | NA | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-10, FM-01 |
| Q38 | 0–0 | VOID (tie refund) | VOID | NA | NA | NA | +0.000 | NA | NA | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-10, FM-01 |
| Q39 | 0–0 | WIN | WIN | 1 | NA | NA | +0.599 | 0.1906 | 0.5738 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q40 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1906 | 0.5738 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q41 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.2548 | 0.7028 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-04, FM-01 |
| Q42 | 0–0 | WIN | WIN | 1 | NA | NA | +0.794 | 0.2548 | 0.7028 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q43 | 0–0 | WIN | WIN | 1 | NA | NA | +2.900 | 0.6283 | 1.5735 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-10, FM-01 |
| Q44 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1268 | 0.4402 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q45 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1906 | 0.5738 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q46 | 0–0 | VOID (tie refund) | VOID | NA | NA | NA | +0.000 | NA | NA | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-10, FM-01 |
| Q47 | 0–0 | VOID (tie refund) | VOID | NA | NA | NA | +0.000 | NA | NA | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-10, FM-01 |
| Q48 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.1192 | 0.4236 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q49 | 0–0 | WIN | WIN | 1 | NA | NA | +0.532 | 0.1192 | 0.4236 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |
| Q50 | 0–0 | LOSS | LOSS | 0 | NA | NA | -1.000 | 0.2548 | 0.7028 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-04, FM-01 |
| Q51 | 0–0 | WIN | WIN | 1 | NA | NA | +0.806 | 0.2548 | 0.7028 | RULE_VERIFIED; RESULT_PROVISIONAL; NO_CLV | FM-01 |

### 4D. Distinct economic positions: best confirmed-rule price, ranked by original EV%

| ev_rank | forecast_id | market_type | selection | line | book | price | p_win | p_push | edge_pp | original_ev_pct | settlement | hypothetical_flat_1u_pnl | cohort |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Q36 | Q1 ML 3-way | LAR | — | DraftKings | +140 | 43.7 | 0.0 | +2.0 | +4.8 | LOSS | -1.000 | EV+ (blocked) |
| 2 | Q47 | Q1 ML 2-way (tie push) | LAR | — | FanDuel | -110 | 43.7 | 20.7 | +2.7 | +4.1 | VOID | +0.000 | EV+ (blocked) |
| 3 | Q40 | Q1 spread | LAR | -0.5 | DraftKings | +137 | 43.7 | 0.0 | +1.5 | +3.5 | LOSS | -1.000 | DUPLICATE (excluded from cohorts) |
| 4 | Q41 | Q1 total | Over | 7.5 | DraftKings | +104 | 50.5 | 0.0 | +1.5 | +3.0 | LOSS | -1.000 | EV+ (blocked) |
| 5 | Q49 | Q1 spread | LAR | +1.5 | FanDuel | -188 | 65.5 | 0.0 | +0.2 | +0.3 | WIN | +0.532 | EV+ (blocked) |
| 6 | Q05 | Q1 total | Over | 8.5 | BetMGM | -105 | 50.3 | 0.0 | -0.9 | -1.7 | LOSS | -1.000 | EV− control |
| 7 | Q04 | Q1 spread | LAR | -3.5 | BetMGM | +210 | 31.6 | 0.0 | -0.7 | -2.1 | LOSS | -1.000 | EV− control |
| 8 | Q03 | Q1 spread | KC | +3.5 | BetMGM | -295 | 68.4 | 0.0 | -6.3 | -8.4 | WIN | +0.339 | EV− control |
| 9 | Q01 | Q1 ML 2-way (tie push) | KC | — | BetMGM | -105 | 35.6 | 20.7 | -6.3 | -9.7 | VOID | +0.000 | EV− control |
| 10 | Q39 | Q1 spread | KC | +0.5 | DraftKings | -167 | 56.3 | 0.0 | -6.2 | -9.9 | WIN | +0.599 | EV− control |
| 11 | Q51 | Q1 total | Under | 7.5 | FanDuel | -124 | 49.5 | 0.0 | -5.8 | -10.5 | WIN | +0.806 | EV− control |
| 12 | Q34 | Q1 ML 3-way | Draw | — | DraftKings | +330 | 20.7 | 0.0 | -2.5 | -10.9 | WIN | +3.300 | EV− control |
| 13 | Q35 | Q1 ML 3-way | KC | — | DraftKings | +150 | 35.6 | 0.0 | -4.4 | -11.0 | LOSS | -1.000 | EV− control |
| 14 | Q06 | Q1 total | Under | 8.5 | BetMGM | -130 | 49.7 | 0.0 | -6.9 | -12.2 | WIN | +0.769 | EV− control |
| 15 | Q48 | Q1 spread | KC | -1.5 | FanDuel | +152 | 34.5 | 0.0 | -5.2 | -13.0 | LOSS | -1.000 | EV− control |

#### Cohort summary (hypothetical flat 1u, NOT realized; pushes/voids count in the risked denominator as 0 P&L)

| Cohort | N positions | W | L | P/Void | Hit rate W/(W+L) | Mean original EV% | Hyp. P&L (u) | Hyp. ROI |
|---|---|---|---|---|---|---|---|---|
| EV+ distinct (blocked, deduplicated) | 4 | 1 | 2 | 1 | 33.3% (1/3) | 3.0 | -1.468 | -36.7% |
| EV− / PASS controls | 10 | 5 | 4 | 1 | 55.6% (5/9) | -8.9 | +1.813 | +18.1% |
| All distinct confirmed-rule positions | 14 | 6 | 6 | 2 | 50.0% (6/12) | -5.5 | +0.345 | +2.5% |

### 4E. Full frozen model board grading (market-blind grid; every original forecast row, no prices)

Binary scoring uses the conditional non-push probability p_win/(p_win+p_loss); rows settling PUSH are excluded from scoring (NA). Complementary rows are mirror images of the same event and are NOT independent observations.

| grid_id | board | selection | line | p_win | p_push | p_loss | fair_american | settlement | outcome_binary | brier (cond.) | log_loss (cond.) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| G001 | WINNER 3-way | LAR | — | 0.436600 | 0.000000 | 0.563400 | +129 | LOSS | 0 | 0.1906 | 0.5738 |
| G002 | WINNER 3-way | KC | — | 0.356082 | 0.000000 | 0.643918 | +181 | LOSS | 0 | 0.1268 | 0.4402 |
| G003 | WINNER 3-way | Draw | — | 0.207318 | 0.000000 | 0.792682 | +382 | WIN | 1 | 0.6283 | 1.5735 |
| G004 | WINNER 2-way tie-push | LAR | — | 0.436600 | 0.207318 | 0.356082 | -123 | PUSH | NA | NA | NA |
| G005 | WINNER 2-way tie-push | KC | — | 0.356082 | 0.207318 | 0.436600 | +123 | PUSH | NA | NA | NA |
| G006 | ATS | LAR | -7.5 | 0.089566 | 0.000000 | 0.910434 | +1016 | LOSS | 0 | 0.0080 | 0.0938 |
| G007 | ATS | KC | +7.5 | 0.910434 | 0.000000 | 0.089566 | -1016 | WIN | 1 | 0.0080 | 0.0938 |
| G008 | ATS | LAR | -7.0 | 0.089566 | 0.127628 | 0.782806 | +874 | LOSS | 0 | 0.0105 | 0.1083 |
| G009 | ATS | KC | +7.0 | 0.782806 | 0.127628 | 0.089566 | -874 | WIN | 1 | 0.0105 | 0.1083 |
| G010 | ATS | LAR | -6.5 | 0.217194 | 0.000000 | 0.782806 | +360 | LOSS | 0 | 0.0472 | 0.2449 |
| G011 | ATS | KC | +6.5 | 0.782806 | 0.000000 | 0.217194 | -360 | WIN | 1 | 0.0472 | 0.2449 |
| G012 | ATS | LAR | -6.0 | 0.217194 | 0.020780 | 0.762026 | +351 | LOSS | 0 | 0.0492 | 0.2508 |
| G013 | ATS | KC | +6.0 | 0.762026 | 0.020780 | 0.217194 | -351 | WIN | 1 | 0.0492 | 0.2508 |
| G014 | ATS | LAR | -5.5 | 0.237974 | 0.000000 | 0.762026 | +320 | LOSS | 0 | 0.0566 | 0.2718 |
| G015 | ATS | KC | +5.5 | 0.762026 | 0.000000 | 0.237974 | -320 | WIN | 1 | 0.0566 | 0.2718 |
| G016 | ATS | LAR | -5.0 | 0.237974 | 0.001316 | 0.760710 | +320 | LOSS | 0 | 0.0568 | 0.2722 |
| G017 | ATS | KC | +5.0 | 0.760710 | 0.001316 | 0.237974 | -320 | WIN | 1 | 0.0568 | 0.2722 |
| G018 | ATS | LAR | -4.5 | 0.239290 | 0.000000 | 0.760710 | +318 | LOSS | 0 | 0.0573 | 0.2735 |
| G019 | ATS | KC | +4.5 | 0.760710 | 0.000000 | 0.239290 | -318 | WIN | 1 | 0.0573 | 0.2735 |
| G020 | ATS | LAR | -4.0 | 0.239290 | 0.076486 | 0.684224 | +286 | LOSS | 0 | 0.0671 | 0.2999 |
| G021 | ATS | KC | +4.0 | 0.684224 | 0.076486 | 0.239290 | -286 | WIN | 1 | 0.0671 | 0.2999 |
| G022 | ATS | LAR | -3.5 | 0.315776 | 0.000000 | 0.684224 | +217 | LOSS | 0 | 0.0997 | 0.3795 |
| G023 | ATS | KC | +3.5 | 0.684224 | 0.000000 | 0.315776 | -217 | WIN | 1 | 0.0997 | 0.3795 |
| G024 | ATS | LAR | -3.0 | 0.315776 | 0.106152 | 0.578072 | +183 | LOSS | 0 | 0.1248 | 0.4358 |
| G025 | ATS | KC | +3.0 | 0.578072 | 0.106152 | 0.315776 | -183 | WIN | 1 | 0.1248 | 0.4358 |
| G026 | ATS | LAR | -2.5 | 0.421928 | 0.000000 | 0.578072 | +137 | LOSS | 0 | 0.1780 | 0.5481 |
| G027 | ATS | KC | +2.5 | 0.578072 | 0.000000 | 0.421928 | -137 | WIN | 1 | 0.1780 | 0.5481 |
| G028 | ATS | LAR | -2.0 | 0.421928 | 0.002038 | 0.576034 | +137 | LOSS | 0 | 0.1788 | 0.5495 |
| G029 | ATS | KC | +2.0 | 0.576034 | 0.002038 | 0.421928 | -137 | WIN | 1 | 0.1788 | 0.5495 |
| G030 | ATS | LAR | -1.5 | 0.423966 | 0.000000 | 0.576034 | +136 | LOSS | 0 | 0.1797 | 0.5516 |
| G031 | ATS | KC | +1.5 | 0.576034 | 0.000000 | 0.423966 | -136 | WIN | 1 | 0.1797 | 0.5516 |
| G032 | ATS | LAR | -1.0 | 0.423966 | 0.012634 | 0.563400 | +133 | LOSS | 0 | 0.1844 | 0.5611 |
| G033 | ATS | KC | +1.0 | 0.563400 | 0.012634 | 0.423966 | -133 | WIN | 1 | 0.1844 | 0.5611 |
| G034 | ATS | LAR | -0.5 | 0.436600 | 0.000000 | 0.563400 | +129 | LOSS | 0 | 0.1906 | 0.5738 |
| G035 | ATS | KC | +0.5 | 0.563400 | 0.000000 | 0.436600 | -129 | WIN | 1 | 0.1906 | 0.5738 |
| G036 | ATS | LAR | +0.0 | 0.436600 | 0.207318 | 0.356082 | -123 | PUSH | NA | NA | NA |
| G037 | ATS | KC | +0.0 | 0.356082 | 0.207318 | 0.436600 | +123 | PUSH | NA | NA | NA |
| G038 | ATS | LAR | +0.5 | 0.643918 | 0.000000 | 0.356082 | -181 | WIN | 1 | 0.1268 | 0.4402 |
| G039 | ATS | KC | -0.5 | 0.356082 | 0.000000 | 0.643918 | +181 | LOSS | 0 | 0.1268 | 0.4402 |
| G040 | ATS | LAR | +1.0 | 0.643918 | 0.010792 | 0.345290 | -186 | WIN | 1 | 0.1218 | 0.4293 |
| G041 | ATS | KC | -1.0 | 0.345290 | 0.010792 | 0.643918 | +186 | LOSS | 0 | 0.1218 | 0.4293 |
| G042 | ATS | LAR | +1.5 | 0.654710 | 0.000000 | 0.345290 | -190 | WIN | 1 | 0.1192 | 0.4236 |
| G043 | ATS | KC | -1.5 | 0.345290 | 0.000000 | 0.654710 | +190 | LOSS | 0 | 0.1192 | 0.4236 |
| G044 | ATS | LAR | +2.0 | 0.654710 | 0.002084 | 0.343206 | -191 | WIN | 1 | 0.1183 | 0.4215 |
| G045 | ATS | KC | -2.0 | 0.343206 | 0.002084 | 0.654710 | +191 | LOSS | 0 | 0.1183 | 0.4215 |
| G046 | ATS | LAR | +2.5 | 0.656794 | 0.000000 | 0.343206 | -191 | WIN | 1 | 0.1178 | 0.4204 |
| G047 | ATS | KC | -2.5 | 0.343206 | 0.000000 | 0.656794 | +191 | LOSS | 0 | 0.1178 | 0.4204 |
| G048 | ATS | LAR | +3.0 | 0.656794 | 0.105218 | 0.237988 | -276 | WIN | 1 | 0.0707 | 0.3092 |
| G049 | ATS | KC | -3.0 | 0.237988 | 0.105218 | 0.656794 | +276 | LOSS | 0 | 0.0707 | 0.3092 |
| G050 | ATS | LAR | +3.5 | 0.762012 | 0.000000 | 0.237988 | -320 | WIN | 1 | 0.0566 | 0.2718 |
| G051 | ATS | KC | -3.5 | 0.237988 | 0.000000 | 0.762012 | +320 | LOSS | 0 | 0.0566 | 0.2718 |
| G052 | ATS | LAR | +4.0 | 0.762012 | 0.059064 | 0.178924 | -426 | WIN | 1 | 0.0362 | 0.2109 |
| G053 | ATS | KC | -4.0 | 0.178924 | 0.059064 | 0.762012 | +426 | LOSS | 0 | 0.0362 | 0.2109 |
| G054 | ATS | LAR | +4.5 | 0.821076 | 0.000000 | 0.178924 | -459 | WIN | 1 | 0.0320 | 0.1971 |
| G055 | ATS | KC | -4.5 | 0.178924 | 0.000000 | 0.821076 | +459 | LOSS | 0 | 0.0320 | 0.1971 |
| G056 | ATS | LAR | +5.0 | 0.821076 | 0.001272 | 0.177652 | -462 | WIN | 1 | 0.0316 | 0.1959 |
| G057 | ATS | KC | -5.0 | 0.177652 | 0.001272 | 0.821076 | +462 | LOSS | 0 | 0.0316 | 0.1959 |
| G058 | ATS | LAR | +5.5 | 0.822348 | 0.000000 | 0.177652 | -463 | WIN | 1 | 0.0316 | 0.1956 |
| G059 | ATS | KC | -5.5 | 0.177652 | 0.000000 | 0.822348 | +463 | LOSS | 0 | 0.0316 | 0.1956 |
| G060 | ATS | LAR | +6.0 | 0.822348 | 0.018866 | 0.158786 | -518 | WIN | 1 | 0.0262 | 0.1765 |
| G061 | ATS | KC | -6.0 | 0.158786 | 0.018866 | 0.822348 | +518 | LOSS | 0 | 0.0262 | 0.1765 |
| G062 | ATS | LAR | +6.5 | 0.841214 | 0.000000 | 0.158786 | -530 | WIN | 1 | 0.0252 | 0.1729 |
| G063 | ATS | KC | -6.5 | 0.158786 | 0.000000 | 0.841214 | +530 | LOSS | 0 | 0.0252 | 0.1729 |
| G064 | ATS | LAR | +7.0 | 0.841214 | 0.097470 | 0.061316 | -1372 | WIN | 1 | 0.0046 | 0.0704 |
| G065 | ATS | KC | -7.0 | 0.061316 | 0.097470 | 0.841214 | +1372 | LOSS | 0 | 0.0046 | 0.0704 |
| G066 | ATS | LAR | +7.5 | 0.938684 | 0.000000 | 0.061316 | -1531 | WIN | 1 | 0.0038 | 0.0633 |
| G067 | ATS | KC | -7.5 | 0.061316 | 0.000000 | 0.938684 | +1531 | LOSS | 0 | 0.0038 | 0.0633 |
| G068 | TOTAL | Over | 2.5 | 0.923360 | 0.000000 | 0.076640 | -1205 | LOSS | 0 | 0.8526 | 2.5686 |
| G069 | TOTAL | Under | 2.5 | 0.076640 | 0.000000 | 0.923360 | +1205 | WIN | 1 | 0.8526 | 2.5686 |
| G070 | TOTAL | Over | 3.0 | 0.766638 | 0.156722 | 0.076640 | -1000 | LOSS | 0 | 0.8265 | 2.3982 |
| G071 | TOTAL | Under | 3.0 | 0.076640 | 0.156722 | 0.766638 | +1000 | WIN | 1 | 0.8265 | 2.3982 |
| G072 | TOTAL | Over | 3.5 | 0.766638 | 0.000000 | 0.233362 | -329 | LOSS | 0 | 0.5877 | 1.4552 |
| G073 | TOTAL | Under | 3.5 | 0.233362 | 0.000000 | 0.766638 | +329 | WIN | 1 | 0.5877 | 1.4552 |
| G074 | TOTAL | Over | 4.0 | 0.766638 | 0.000000 | 0.233362 | -329 | LOSS | 0 | 0.5877 | 1.4552 |
| G075 | TOTAL | Under | 4.0 | 0.233362 | 0.000000 | 0.766638 | +329 | WIN | 1 | 0.5877 | 1.4552 |
| G076 | TOTAL | Over | 4.5 | 0.766638 | 0.000000 | 0.233362 | -329 | LOSS | 0 | 0.5877 | 1.4552 |
| G077 | TOTAL | Under | 4.5 | 0.233362 | 0.000000 | 0.766638 | +329 | WIN | 1 | 0.5877 | 1.4552 |
| G078 | TOTAL | Over | 5.0 | 0.765528 | 0.001110 | 0.233362 | -328 | LOSS | 0 | 0.5873 | 1.4541 |
| G079 | TOTAL | Under | 5.0 | 0.233362 | 0.001110 | 0.765528 | +328 | WIN | 1 | 0.5873 | 1.4541 |
| G080 | TOTAL | Over | 5.5 | 0.765528 | 0.000000 | 0.234472 | -326 | LOSS | 0 | 0.5860 | 1.4504 |
| G081 | TOTAL | Under | 5.5 | 0.234472 | 0.000000 | 0.765528 | +326 | WIN | 1 | 0.5860 | 1.4504 |
| G082 | TOTAL | Over | 6.0 | 0.677480 | 0.088048 | 0.234472 | -289 | LOSS | 0 | 0.5519 | 1.3583 |
| G083 | TOTAL | Under | 6.0 | 0.234472 | 0.088048 | 0.677480 | +289 | WIN | 1 | 0.5519 | 1.3583 |
| G084 | TOTAL | Over | 6.5 | 0.677480 | 0.000000 | 0.322520 | -210 | LOSS | 0 | 0.4590 | 1.1316 |
| G085 | TOTAL | Under | 6.5 | 0.322520 | 0.000000 | 0.677480 | +210 | WIN | 1 | 0.4590 | 1.1316 |
| G086 | TOTAL | Over | 7.0 | 0.504784 | 0.172696 | 0.322520 | -157 | LOSS | 0 | 0.3723 | 0.9420 |
| G087 | TOTAL | Under | 7.0 | 0.322520 | 0.172696 | 0.504784 | +157 | WIN | 1 | 0.3723 | 0.9420 |
| G088 | TOTAL | Over | 7.5 | 0.504784 | 0.000000 | 0.495216 | -102 | LOSS | 0 | 0.2548 | 0.7028 |
| G089 | TOTAL | Under | 7.5 | 0.495216 | 0.000000 | 0.504784 | +102 | WIN | 1 | 0.2548 | 0.7028 |
| G090 | TOTAL | Over | 8.0 | 0.503498 | 0.001286 | 0.495216 | -102 | LOSS | 0 | 0.2542 | 0.7015 |
| G091 | TOTAL | Under | 8.0 | 0.495216 | 0.001286 | 0.503498 | +102 | WIN | 1 | 0.2542 | 0.7015 |
| G092 | TOTAL | Over | 8.5 | 0.503498 | 0.000000 | 0.496502 | -101 | LOSS | 0 | 0.2535 | 0.7002 |
| G093 | TOTAL | Under | 8.5 | 0.496502 | 0.000000 | 0.503498 | +101 | WIN | 1 | 0.2535 | 0.7002 |
| G094 | TOTAL | Over | 9.0 | 0.481386 | 0.022112 | 0.496502 | +103 | LOSS | 0 | 0.2423 | 0.6778 |
| G095 | TOTAL | Under | 9.0 | 0.496502 | 0.022112 | 0.481386 | -103 | WIN | 1 | 0.2423 | 0.6778 |
| G096 | TOTAL | Over | 9.5 | 0.481386 | 0.000000 | 0.518614 | +108 | LOSS | 0 | 0.2317 | 0.6566 |
| G097 | TOTAL | Under | 9.5 | 0.518614 | 0.000000 | 0.481386 | -108 | WIN | 1 | 0.2317 | 0.6566 |
| G098 | TOTAL | Over | 10.0 | 0.294750 | 0.186636 | 0.518614 | +176 | LOSS | 0 | 0.1313 | 0.4500 |
| G099 | TOTAL | Under | 10.0 | 0.518614 | 0.186636 | 0.294750 | -176 | WIN | 1 | 0.1313 | 0.4500 |
| G100 | TOTAL | Over | 10.5 | 0.294750 | 0.000000 | 0.705250 | +239 | LOSS | 0 | 0.0869 | 0.3492 |
| G101 | TOTAL | Under | 10.5 | 0.705250 | 0.000000 | 0.294750 | -239 | WIN | 1 | 0.0869 | 0.3492 |
| G102 | TOTAL | Over | 11.0 | 0.293802 | 0.000948 | 0.705250 | +240 | LOSS | 0 | 0.0865 | 0.3483 |
| G103 | TOTAL | Under | 11.0 | 0.705250 | 0.000948 | 0.293802 | -240 | WIN | 1 | 0.0865 | 0.3483 |
| G104 | TOTAL | Over | 11.5 | 0.293802 | 0.000000 | 0.706198 | +240 | LOSS | 0 | 0.0863 | 0.3479 |
| G105 | TOTAL | Under | 11.5 | 0.706198 | 0.000000 | 0.293802 | -240 | WIN | 1 | 0.0863 | 0.3479 |
| G106 | TOTAL | Over | 12.0 | 0.289546 | 0.004256 | 0.706198 | +244 | LOSS | 0 | 0.0846 | 0.3436 |
| G107 | TOTAL | Under | 12.0 | 0.706198 | 0.004256 | 0.289546 | -244 | WIN | 1 | 0.0846 | 0.3436 |
| G108 | TOTAL | Over | 12.5 | 0.289546 | 0.000000 | 0.710454 | +245 | LOSS | 0 | 0.0838 | 0.3419 |
| G109 | TOTAL | Under | 12.5 | 0.710454 | 0.000000 | 0.289546 | -245 | WIN | 1 | 0.0838 | 0.3419 |
| G110 | TOTAL | Over | 13.0 | 0.234030 | 0.055516 | 0.710454 | +304 | LOSS | 0 | 0.0614 | 0.2847 |
| G111 | TOTAL | Under | 13.0 | 0.710454 | 0.055516 | 0.234030 | -304 | WIN | 1 | 0.0614 | 0.2847 |
| G112 | TOTAL | Over | 13.5 | 0.234030 | 0.000000 | 0.765970 | +327 | LOSS | 0 | 0.0548 | 0.2666 |
| G113 | TOTAL | Under | 13.5 | 0.765970 | 0.000000 | 0.234030 | -327 | WIN | 1 | 0.0548 | 0.2666 |
| G114 | TOTAL | Over | 14.0 | 0.126570 | 0.107460 | 0.765970 | +605 | LOSS | 0 | 0.0201 | 0.1529 |
| G115 | TOTAL | Under | 14.0 | 0.765970 | 0.107460 | 0.126570 | -605 | WIN | 1 | 0.0201 | 0.1529 |
| G116 | TOTAL | Over | 14.5 | 0.126570 | 0.000000 | 0.873430 | +690 | LOSS | 0 | 0.0160 | 0.1353 |
| G117 | TOTAL | Under | 14.5 | 0.873430 | 0.000000 | 0.126570 | -690 | WIN | 1 | 0.0160 | 0.1353 |
| G118 | TOTAL | Over | 15.0 | 0.124906 | 0.001664 | 0.873430 | +699 | LOSS | 0 | 0.0157 | 0.1337 |
| G119 | TOTAL | Under | 15.0 | 0.873430 | 0.001664 | 0.124906 | -699 | WIN | 1 | 0.0157 | 0.1337 |
| G120 | TOTAL | Over | 15.5 | 0.124906 | 0.000000 | 0.875094 | +701 | LOSS | 0 | 0.0156 | 0.1334 |
| G121 | TOTAL | Under | 15.5 | 0.875094 | 0.000000 | 0.124906 | -701 | WIN | 1 | 0.0156 | 0.1334 |
| G122 | TOTAL | Over | 16.0 | 0.114760 | 0.010146 | 0.875094 | +763 | LOSS | 0 | 0.0134 | 0.1232 |
| G123 | TOTAL | Under | 16.0 | 0.875094 | 0.010146 | 0.114760 | -763 | WIN | 1 | 0.0134 | 0.1232 |
| G124 | TOTAL | Over | 16.5 | 0.114760 | 0.000000 | 0.885240 | +771 | LOSS | 0 | 0.0132 | 0.1219 |
| G125 | TOTAL | Under | 16.5 | 0.885240 | 0.000000 | 0.114760 | -771 | WIN | 1 | 0.0132 | 0.1219 |
| G126 | TOTAL | Over | 17.0 | 0.055824 | 0.058936 | 0.885240 | +1586 | LOSS | 0 | 0.0035 | 0.0612 |
| G127 | TOTAL | Under | 17.0 | 0.885240 | 0.058936 | 0.055824 | -1586 | WIN | 1 | 0.0035 | 0.0612 |
| G128 | TOTAL | Over | 17.5 | 0.055824 | 0.000000 | 0.944176 | +1691 | LOSS | 0 | 0.0031 | 0.0574 |
| G129 | TOTAL | Under | 17.5 | 0.944176 | 0.000000 | 0.055824 | -1691 | WIN | 1 | 0.0031 | 0.0574 |

| Board (grid) | Rows | W | L | P | Mean cond. Brier | Mean cond. log loss | Note |
|---|---|---|---|---|---|---|---|
| ATS | 62 | 30 | 30 | 2 | 0.0804 | 0.3138 | 1 game; rows are nested thresholds of one distribution, W+L mirror-symmetric by construction |
| TOTAL | 62 | 31 | 31 | 0 | 0.2584 | 0.7341 | 1 game; rows are nested thresholds of one distribution, W+L mirror-symmetric by construction |

---

## 5. Closing-line value and price discovery

| Item | Status |
|---|---|
| Muse close delivery (ML / ATS / total) | **NOT DELIVERED**: NO_CLV on all 51 quote rows and all 14 distinct positions |
| Close coverage | 0 / 14 distinct positions (0.0%) |
| Late-pregame proxy | The supplied snapshot (book updates 01:05:44–01:07:53Z, T−7 to T−9 min) is the **only** price observation. It serves as both detection price and latest proxy, so a proxy CLV would be identically zero and carries no information. Not computed. |
| Entry vs close comparability | NA: no entry (no execution) and no close |
| Line vs juice movement | NA: no opening or earlier snapshot supplied; movement cannot be separated into line and price components |
| Substitution check | No live or postgame prices used; the file's `closing_status=OK` comes from the-odds-api, not Muse, and is not treated as a certified close |

**Did market movement support the forecast?** Not measurable. Static cross-book comparison at T−7 min shows the market priced LAR and the Over **less** favourably than the model at every confirmed book (§6.3), and it priced the tie slightly **higher** (22.2–23.2% vs 20.7%). The tie and the Under settled, so the market's direction was better on this single game. That is one observation, not price-discovery evidence.

---

## 6. Probability calibration (descriptive; n = 1 game)

### 6.1 Scoring methodology
- **3-way winner:** multiclass Brier Σ(p_i − y_i)² and log loss −ln(p_actual) on the unconditional vector (LAR, KC, Tie).
- **2-way tie-push ML:** the tie occurred, so these settle PUSH/VOID and are excluded from scoring (no binary win probability treated as a loss).
- **ATS/total:** binary scoring on the conditional non-push probability at the exact line; whole-number lines that push are excluded.
- No epsilon clipping was required (smallest scored probability is 0.0766).

### 6.2 Model vs market, 3-way winner (unconditional, same settlement)

| Forecaster | p(LAR) | p(KC) | p(Tie) | Actual | Brier3 | Log loss |
|---|---|---|---|---|---|---|
| **Model M2 v0.3.0** | 0.4366 | 0.3561 | 0.2073 | Tie | **0.9458** | **1.5735** |
| DraftKings devig (330/150/140) | 0.3971 | 0.3812 | 0.2216 | Tie | 0.9089 | 1.5067 |
| FanDuel devig (290/135/135) | 0.3842 | 0.3842 | 0.2315 | Tie | 0.8858 | 1.4631 |
| Model TEST average (n=1,087) | — | — | — | — | 0.6414 | 1.0599 |

### 6.3 Model vs market, binary at the consensus lines (conditional non-push)

| Line | Settled side | Model p | Market devig p (book) | Model log loss | Market log loss |
|---|---|---|---|---|---|
| Spread ±0.5 | KC +0.5 WIN | 0.5634 | 0.5972 (DraftKings) | 0.5738 | 0.5156 |
| Total 7.5 | Under WIN | 0.4952 | 0.5321 (DraftKings) / 0.5279 (FanDuel) | 0.7028 | 0.6309 / 0.6388 |

The market beat the model on every comparable scoring rule for this game. With n=1, that is consistent with ordinary variance and with the documented weakness of the model (market-blind, weak tie discrimination, over-bias at 7.5).

### 6.4 Calibration buckets (3-way outcomes from this slate)

| Bucket | N forecasts | Mean p | Observed freq | Note |
|---|---|---|---|---|
| 20–30% | 1 (Tie) | 0.207 | 1.00 | single observation |
| 30–40% | 1 (KC) | 0.356 | 0.00 | single observation |
| 40–50% | 1 (LAR) | 0.437 | 0.00 | single observation |

The three outcomes of one game are dependent (they sum to 1). Buckets are listed for archive extraction only and carry no calibration signal.

### 6.5 Score accuracy

| Metric | This game | TEST reference |
|---|---|---|
| Team Q1 points absolute error | LAR 4.82, KC 4.18 → MAE 4.50 | MAE 3.57, RMSE 4.21 |
| Q1 total error | projected 9.0 vs actual 0 → −9.0 | NA |
| p(Q1 total ≤ 2) (grid Under 2.5) | 0.0766 (0–0 or safety-only quarter) | NA |
| p(Q1 margin = 0) | 0.2073 | mean predicted tie 0.2179 vs observed 0.2180 |

### 6.6 Segment checks required by protocol

| Segment | Result | Sample |
|---|---|---|
| Favorite vs underdog | Model favorite LAR (3-way 43.7%) did not lead; market 3-way near pick'em, so the favorite label is weak | 1 |
| Home vs away | Model favored home; neither team led | 1 |
| High vs low confidence | All rows RESEARCH_LOW; no high-confidence tier exists | 1 |
| Early vs late forecast | Single frozen run; NA | 0 |
| Over/underconfidence | Not assessable on n=1; the TEST tie calibration at the mean was accurate (21.8% vs 21.8%) | — |

**No probability adjustment is recommended from this slate.**

---

## 7. Model ranking and EV audit

**Independence warning.** All 14 distinct positions settle on one Q1 score. The four EV+ positions are all LAR-side or Over leans, which lose together on a low-scoring tie. The effective number of independent observations is about 1 game (at most 2 outcome dimensions: margin and total).

| Question | Finding | Evidence strength |
|---|---|---|
| Did high-ranked edge outperform low-ranked? | No, hypothetically: EV+ cohort −1.468u (−36.7%, n=4) vs EV− controls +1.813u (+18.1%, n=10) | Single correlated outcome; not informative |
| Was higher EV associated with stronger CLV? | Not measurable: NO_CLV | None |
| Was higher EV associated with ROI? | Realized ROI NA (no execution). Hypothetical results inverted vs EV rank | Not informative |
| Did the model separate strong from marginal edges? | EV range +0.3% to +4.8% (all marginal); no row exceeded +5% EV or +2.7pp edge; no outliers | Descriptive |
| Did trading-agent selections beat rejected ones? | No selections exist (all blocked); NA | — |
| Were valuable markets missed? | No confirmed-rule positive EV was left unlisted. BetOnline.ag Over 7.5 +115 (+8.5% EV) was correctly rejected (settlement rule unverified) | Process check PASS |
| Did filters block valid opportunities? | Blocks were correct under the gates: research-only model, post-kick delivery, unverified rules, known over-bias | Process check PASS |

By market type (distinct positions, hypothetical flat 1u):

| Market | N | EV+ | Hyp. P&L (u) | Note |
|---|---|---|---|---|
| Q1 ML 3-way | 3 | 1 (LAR) | +1.300 | Draw +330 won (EV −10.9%) |
| Q1 ML 2-way tie-push | 2 | 1 (LAR) | 0.000 | both VOID |
| Q1 spread | 6 (incl. 1 duplicate) | 2 (LAR −0.5 dup, LAR +1.5) | −1.530 incl. dup / −0.530 excl. | KC +0.5 and KC +3.5 won |
| Q1 total | 4 | 1 (Over 7.5) | −0.425 | both Unders won |

EV buckets: [0,+2%): 1 position (LAR +1.5, WIN +0.532); [+2,+5%): 3 positions excluding the duplicate (3-way LAR LOSS, 2-way LAR VOID, Over 7.5 LOSS); ≥+5%: 0. Confidence tier: all RESEARCH_LOW.

---

## 8. Failure-mode diagnostics

| FM ID | Category | Affected | Evidence | Potential root cause | Severity | Recurring / isolated | Recommended investigation | Proposed validation test | Production-change eligibility |
|---|---|---|---|---|---|---|---|---|---|
| FM-01 | Ordinary outcome variance | All rows | Q1 0–0: model p(tie) 20.7%, p(total ≤ 2) 7.7%; market priced the tie at a similar 22–23% | Low-probability but common-class outcome | Low | Isolated (n=1) | None specific | Track across the 2026 holdout | Not eligible: variance |
| FM-02 | Outdated/missing info (provenance) | Run 89a353d4ffe4dfce | `PREGAME_UNVERIFIED`; parent freeze is a label; split package built 14 min pre-kick | No independent signed pregame timestamp | Medium | Recurring (manifest-level design) | Emit an independent freeze anchor (external timestamp or hash notarization) at freeze time | Anchor time < kickoff verified by the desk on every package | Eligible (software/process, non-statistical) |
| FM-03 | Market-mapping | game_id | Handoff `2026_13_KC_LA` vs `home_team=LAR` vs quote `2026_13_KC_LAR` | Mixed team-code dictionaries (LA vs LAR) | Medium | Likely recurring for LA teams | Canonicalize team codes in game_id generation | Join test: 100% of quote events map by game_id alone across a full season schedule | Eligible (software bug class: verified inconsistency) |
| FM-04 | Calibration (hypothesis) | Q1 total, Over at 7.5 | DQ report: TEST over-probabilities at 7.5/9.5 ran ~2.5pp above observed; the model's Over 7.5 edge (+1.5pp) was smaller than this bias; the Over lost | Possible totals-distribution over-dispersion or a mean shift | Medium | Recurring (documented in TEST) | Reliability curve of the total CDF at every whole and half line | Walk-forward reliability on 2022–25 plus sealed 2026 holdout; acceptance = no significant line-level bias | Not eligible until walk-forward validated |
| FM-05 | Execution/pricing process | Whole slate | Pregame run had no quotes; quotes (captured T−409 s) delivered after the game | Quote delivery not wired to pregame rendering | High (prevents any prospective evidence) | Recurring until orchestration is fixed | Odds Room: deliver the entry snapshot before kickoff with a delivery timestamp | Delivery UTC < kickoff on every slate | Process change (Phase gate applies) |
| FM-06 | Data ingestion (close) | All positions | No Muse close delivery | Muse lane not triggered for this slate | Medium | Unknown | Request Muse Q1 close for event `06e52a676b516186989e3b181a37c8a7` | CLV coverage ≥ declared target per slate | Process |
| FM-07 | Market-mapping (rules) | BetOnline.ag, BetRivers, BetUS, Bovada rows | `settlement_rule_status=UNVERIFIED` (26 of 51 rows) | Missing house-rule references | Low | Recurring | Collect Q1 tie/void rule references per book | Rule reference present for every quoted book | Process |
| FM-08 | Outdated/missing info (results) | Settlement | Q1 score only from the supplied CSV; official source not retrieved | No official line-score feed in this lane | Medium | Recurring | Add an official NFL game-book/line-score reference column | Result source URL plus retrieval time on 100% of rows | Process |
| FM-09 | Probability-model failure (hypothesis) | LAR side, Over | The model was more bullish than every confirmed book on LAR (3-way 43.7% vs 38.4–39.7%) and the Over (50.5% vs 46.8–47.2%) | `market_blind=true`; no market prior; possible team-strength drift | Low–Medium | Unresolved (n=1) | Compare model vs devig market log loss across the full 2026 holdout | Model log loss ≤ market on the holdout or documented gap | Not eligible: hypothesis only |
| FM-10 | Calibration (known weakness) | Tie / 2-way ML | DQ: tie probability calibrated on average but weak game-level discrimination; tie occurred at model 20.7% vs market 22–23% | Tie-scale not applied (degraded TEST) | Low | Recurring (documented) | Investigate game-level tie features (total environment, early-drive pace) | Tie-class AUC and log loss vs constant-rate baseline, walk-forward | Not eligible until validated |

**Verified software issues:** FM-03 (identifier inconsistency inside one package) is a verified data inconsistency. **Statistical hypotheses (unvalidated):** FM-04, FM-09, FM-10. **Process gaps:** FM-02, FM-05, FM-06, FM-07, FM-08.

---

## 9. Python pipeline improvement recommendations (for the Claude Coding Agent)

Preserve `M2_drive_clock_v0.3.0` exactly. Any approved change ships as a new version (proposed 0.3.1 for software fixes; 0.4.0 for statistical changes) with shadow deployment before any eligibility change.

| # | Board / component | Change to investigate | Evidence | Test | Acceptance metric | Validation type |
|---|---|---|---|---|---|---|
| R1 | FULL_SLATE / all boards: `game_id` generator | Use one canonical team-code map (LAR, not LA) for game_id and team fields | FM-03 | Unit test: game_id team tokens == home/away fields for all 32 teams | 0 mismatches over the 2018–2026 schedule | Unit + regression (no model impact) |
| R2 | MODEL_MANIFEST: provenance | Add `independent_freeze_anchor_utc` + anchor reference, set at freeze, not at split | FM-02 | Package builder refuses `PREGAME_VERIFIED` without an anchor | Anchor present and < kickoff on 100% of packages | Software |
| R3 | New optional artifact: Q1 joint score PMF | Export the frozen joint (home, away) Q1 score PMF | Exact 0–0 probability unavailable; the modal-score orientation is undeclared | PMF sums to 1 ± 1e-6; marginals reproduce the WINNER/ATS/TOTAL boards exactly | Exact reproduction to 9 decimals | Software |
| R4 | TOTAL_BOARD: total distribution | Investigate the documented over-bias at 7.5/9.5 (dispersion vs mean) | FM-04 (TEST ~2.5pp) | Line-by-line reliability on walk-forward folds | Mean absolute over-probability bias < 1pp at 6.5–10.5 without degrading RPS-total | Historical backtest + walk-forward + shadow |
| R5 | WINNER_BOARD: tie probability | Game-level tie discrimination features | FM-10 | Tie-class log loss vs constant 21.8% baseline | Beats baseline on TEST and does not degrade 3-way log loss | Walk-forward + shadow |
| R6 | Diagnostics only (not a model input) | Add a model-vs-devig-market benchmark report on historical Q1 prices when available | FM-09; no historical Q1 prices exist in the project | Requires an authorized price archive (Phase 2) | Holdout log-loss gap reported per market | Deferred (Phase 2) |

---

## 10. Final slate scorecard

| Category | Process grade | Results grade | Basis |
|---|---|---|---|
| Winner prediction board | B (integrity PASS; masses valid; ties preserved) | D (plurality pick wrong; worse than market on log loss) | n=1 |
| Spread prediction board | B | C (model side KC +0.5 WIN; market more accurate) | n=1 |
| Totals prediction board | C (known over-bias unaddressed) | D (Over side lost; total error −9.0) | n=1 |
| Additional market boards | NA | NA | none in handoff |
| Probability calibration | INSUFFICIENT | INSUFFICIENT | n=1 |
| Model ranking | INSUFFICIENT | INSUFFICIENT | single correlated outcome |
| EV estimation | B (math reproducible; push-aware; dedup applied) | INSUFFICIENT | no CLV, n=1 |
| CLV and price discovery | F (no close delivered) | INSUFFICIENT | 0% coverage |
| Trading-selection quality | A (all gates correctly applied; no ticket from post-kick data) | NA (no selections) | — |
| Execution quality | NA (no execution by design) | NA | — |
| Data completeness | D (no official result, no close, 4/7 books rule-unverified, post-kick quote delivery) | — | — |
| Overall forecasting process | C | — | integrity strong, provenance and data lanes weak |
| Overall realized results | — | NA: 0u actual; no realized P&L | — |

---

## 11. Central casino-quant question

**Did high-ranked model edge consistently beat the close, price correctly, and outperform lower-ranked model edge across the given slate?**

**Insufficient evidence.** Specifically:
- **Beat the close:** cannot be evaluated; there is 0% close coverage.
- **Price correctly:** on this single game the devigged market (DraftKings, FanDuel) scored better than the model on the 3-way winner (log loss 1.46–1.51 vs 1.57) and at the consensus spread and total lines. One game cannot distinguish model error from variance.
- **High vs low ranked:** the four blocked EV+ positions (mean EV +3.0%) went −1.468u hypothetically while the ten EV− controls went +1.813u. All of it was driven by one correlated outcome (a 0–0 tied quarter), so this neither supports nor contradicts the model's edge.

This is a **single-slate descriptive observation**. Nothing here is statistically established, and no model or probability change is recommended from it.

---

## 12. Gaps and revision triggers (r2)

1. Official Q1 line score (NFL game book or corroborated play-by-play), with source URL/ID and retrieval UTC.
2. Muse Q1 close delivery for ML (2-way and 3-way), spread ±0.5 and total 7.5, with capture timestamps before kickoff.
3. House-rule references for BetOnline.ag, BetRivers, BetUS and Bovada.
4. Optional: the parent run `31c105f35cb537b1` slate audit, for cross-game calibration context.

Odds Room status: expected = handoff ZIP, pregame entry snapshot, Muse close, official result. Delivered = handoff ZIP, a post-kick entry snapshot with embedded unofficial result. Missing = Muse close, official result. No automatic retry or scheduling is claimed. **Capital BLOCKED. Actual stake 0u. Dataset A unchanged.**
