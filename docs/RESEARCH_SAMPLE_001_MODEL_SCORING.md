# Research Sample #001: Python model scoring, KC @ LAR (2026 W13 TNF)

- **Scope:** Python-side model validation only. Settlement rows, edges, EV, CLV, market comparison and the retrospective benchmark belong to the NFL Q1 Trading Agent's audit (`AITA_NFL_Q1_1203_TNF_89a353d4ffe4dfce_AUDIT_CALIBRATION.md`).
- **Status:** `RESEARCH_ONLY`. Capital blocked. No probability changed, no recalibration, no API credits.

## 1. Forecast scored

| Field | Value |
|---|---|
| Package | `handoffs/2026/W13/NFL_Q1_2026_W13_1203_TNF_V030_89a353d4ffe4dfce.zip` |
| ZIP SHA-256 | `bcdc4a18c7ccc584726971cd30533c5d3d075a663ed3b1e83ce3283d25fb43ec` |
| Run ID | `89a353d4ffe4dfce`; parent `31c105f35cb537b1` (ZIP SHA-256 `5dc41e11…f51650f`) |
| Model | `M2_drive_clock_v0.3.0`; 500,000 sims; seed 20261203 |
| Forecast freeze label | 2026-12-03T17:00:00Z |
| Package created | 2026-12-04T01:00:48Z |
| Kickoff | 2026-12-04T01:15:00Z |
| Provenance | `PREGAME_UNVERIFIED` (see §4) |

## 2. Result: independently verified by Python

| Source | Q1 KC–LAR | Final KC–LAR | Status | Retrieved |
|---|---|---|---|---|
| ESPN scoreboard API (`…/nfl/scoreboard?dates=2026&seasontype=2&week=13`), event 401873096 | **0–0** | **17–10** | STATUS_FINAL | 2026-12-04T05:35:38Z |

- Payload SHA-256: `62106dd1745e394e7c5a09ef6cc6af932a4fe42c3b48078ff72135a86c86b5d9`.
- This agrees with the Muse results CSV and with the team-site sources ChatGPT supplied (chiefs.com, therams.com).
- It is the same ESPN source the Phase 2 history engine uses as its independent box score. The play-by-play reconciliation will follow at the next `history build`.

## 3. Model scoring (full-precision frozen probabilities)

| Metric | This game | TEST reference (2022–25, n=1,087) |
|---|---|---|
| p(LAR lead) / p(KC lead) / p(tie) | 0.436600 / 0.356082 / 0.207318 | — |
| Actual 3-way outcome | TIE | — |
| 3-way Brier, Σ(p−y)² | **0.945759** | 0.641422 |
| 3-way log loss, −ln p(tie) | **1.573501** | 1.059899 |
| Expected Q1 points LAR / KC | 4.8215 / 4.1775 | — |
| Team Q1 points absolute error (MAE) | LAR 4.82, KC 4.18, **mean 4.50** | MAE 3.570, RMSE 4.214 |
| Q1 total: expected vs actual | 8.999 vs 0 (error −9.0) | — |
| P(Q1 total ≤ 2), from TOTAL board under 2.5 | 0.076640 | TEST mean P(total=0) 0.0937 vs observed 0.0929 |
| P(margin = 0) | 0.207318 | mean predicted tie 0.2179 vs observed 0.2180 |

**Exact P(0–0) is not available.** The joint score PMF is not in the seven-file handoff. P(total ≤ 2) is an upper bound on it, since it also includes 2–0 and 0–2.

**Cross-check of the Trading Agent's r1 audit:**
- Brier3 0.9458, log loss 1.5735, MAE 4.50 and P(total ≤ 2) 0.0766 all reproduce exactly from the frozen package.
- Every frozen model value quoted in its §2, §4A and §4E matches the ZIP. That includes the integer-line pushes it derived by differencing adjacent half-point rows, which is exact for integer scores.

**Interpretation.**
- A single game carries no calibration signal.
- A tied quarter was the model's third-most-likely 3-way outcome. 0–0 sits in the lowest ~8% of the modeled total distribution.
- The model leaned toward LAR and the over relative to the devigged market. Both leans are consistent with the documented TEST over-bias. Whether they reflect anything beyond variance can only be measured over many prospective games.
- **No probability adjustment is warranted or authorized.**

## 4. Provenance finding (action for the owner)

The owner's commit `070a138` contains `docs/SLATE_HANDOFF_ENGINEERING_REPORT.md`, which lists the parent ZIP hash and all five child ZIP hashes. The commit's local time is 2026-12-03T19:07:25-06:00 (01:07:25Z), 7.5 minutes before TNF kickoff, and `main` is in sync with `origin/main`.

- **A local commit time is self-attested.** The independent timestamp is GitHub's own record of when the push arrived. It can be seen in the repository's *Activity* view on github.com, or through the authenticated events API (the GitHub CLI is not installed here and the repository is private).
- **If the push arrived before 01:15:00Z**, the TNF game qualifies as `PREGAME_VERIFIED`.
- **The Sunday and Monday packages** were pushed in that same commit, before their kickoffs. They qualify once the push time is confirmed.
- **To record the anchor**, run a new split. It writes distinct packages; the existing ones are never overwritten.
  ```
  python -m nfl_q1 model split-handoff --source handoffs/NFL_Q1_RESEARCH_2026_W13_31c105f35cb537b1.zip --parent-anchor-utc <GitHub push time UTC> --parent-anchor-ref <commit URL>
  ```
- Until then, every Week 13 game stays `PREGAME_UNVERIFIED`.

## 5. Response to the Trading Agent's Python recommendations (r1 §9)

| # | Recommendation | Python position |
|---|---|---|
| R1 | Canonical team codes in game_id (LA vs LAR) | **Confirmed inconsistency.** `game_id` is the nflverse source identifier and is kept for provenance. Proposed fix: add a canonical `game_key` (`<season>_<week>_<AWAY>_<HOME>`, franchise codes) to every board, and a unit test over the 2016–2026 schedule. This is a schema change with no probability impact, and it needs authorization. |
| R2 | Independent freeze anchor in the manifest | **Implemented in V0.4.0** (`--parent-anchor-utc` / `--parent-anchor-ref`; `PREGAME_VERIFIED` only with an anchor before kickoff). Python cannot create a third-party timestamp itself. The owner's GitHub push of the hash (§4) is the anchor. |
| R3 | Export the joint Q1 score PMF | Pending the owner's seven-file decision. It would give exact P(0–0) and resolve modal-score orientation (home–away). |
| R4 | Totals over-bias investigation | Statistical change. **Not authorized.** Listed as Phase 4 candidate. |
| R5 | Game-level tie discrimination | Statistical change. **Not authorized.** Listed as Phase 4 candidate. |
| R6 | Model vs devig-market benchmark | Deferred: requires an authorized historical Q1 price archive. |

## 6. Sunday readiness (W13 SUN_EARLY / SUN_LATE / SNF and MNF)

- **Schedule re-checked** against a fresh ESPN pull at 2026-12-04T05:35:38Z. All 13 remaining games match the packages on teams and kickoff UTC, with no flex or postponement.
- **Use the existing split packages** (SUN_EARLY `1e8e99716940442a`, SUN_LATE `7d5bd7a4644e52a9`, SNF `395298b35b6879e4`, MNF `52df5dfa8469af07`). Do not regenerate: a second forecast for the same games would break the one-forecast-per-game audit trail.
- From Week 14 on, `python -m nfl_q1 model handoff --season 2026 --week 14 --slate <SLATE> --sims 500000` is the default, frozen before each slate's first kickoff.
