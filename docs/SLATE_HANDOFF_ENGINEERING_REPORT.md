# Slate Handoff Architecture Engineering Report (V0.4.0)

**Date:** 2026-12-03 CST (2026-12-04 UTC). **Engineer:** Claude Code (Python engineering agent).
**Scope:** Immediate Slate Handoff Architecture Upgrade (Phase 4 item).
**Status:** all five Week 13 slate ZIPs delivered; reusable infrastructure implemented and tested; everything uncommitted.
**Mode:** `RESEARCH_ONLY`. **Odds API credits consumed: 0.** M2 methodology unchanged.

## 1–5. Week 13 slate packages (split from the original frozen forecast)

All files are under `C:\Python\aita-nfl-q1-model\handoffs\2026\W13\`.

| # | Slate | Chicago kickoff | Games | Matchups | File | ZIP SHA-256 |
|---|---|---|---|---|---|---|
| 1 | TNF | Thu Dec 3, 7:15 PM CST | 1 | KC @ LAR | `NFL_Q1_2026_W13_1203_TNF_V030_89a353d4ffe4dfce.zip` | `bcdc4a18c7ccc584726971cd30533c5d3d075a663ed3b1e83ce3283d25fb43ec` |
| 2 | SUN_EARLY | Sun Dec 6, 12:00 PM CST | 7 | CIN @ CLE, DET @ ATL, GB @ NO, JAX @ CHI, LAC @ TB, SF @ NYG, WAS @ TEN | `NFL_Q1_2026_W13_1206_SUN_EARLY_V030_1e8e99716940442a.zip` | `a805bfce7db75d98d530da88a5d8b45fa86b43b23444b0844bb690339f16feb2` |
| 3 | SUN_LATE | Sun Dec 6, 3:05 / 3:25 PM CST | 4 | MIA @ DEN, PHI @ ARI, BUF @ NE, CAR @ MIN | `NFL_Q1_2026_W13_1206_SUN_LATE_V030_7d5bd7a4644e52a9.zip` | `4c754b57fe0df9fd25041ceb50df04a14c1ba9d084a0bada044d7b9638b5736e` |
| 4 | SNF | Sun Dec 6, 7:20 PM CST | 1 | HOU @ PIT | `NFL_Q1_2026_W13_1206_SNF_V030_395298b35b6879e4.zip` | `06a98089b7d706aabaa6757847254fa87cbe2fef2d6eecd77f7305f97986f2d6` |
| 5 | MNF | Mon Dec 7, 7:15 PM CST | 1 | DAL @ SEA | `NFL_Q1_2026_W13_1207_MNF_V030_52df5dfa8469af07.zip` | `0e7354120fe8dac2ec533ef960aea22e1dc9e19a6cbd18735cc76be26f85d121` |

- **Total:** 14 unique games, no duplicates, no omissions.
- **Assignment:** the classifier, working from schedule kickoff times, produced exactly the five slates and matchups requested. No matchup list was hardcoded.
- **Schedule reconciliation:** passed for every game: game_id, home/away franchise and kickoff_utc match the cached schedule, and no schedule game is missing from the forecast.
- **TNF timing:** the TNF package was created at **2026-12-04T01:00:48Z**, 14 minutes before kickoff (01:15Z). The other four were created at 01:00:58Z.
- **Local slate index:** `C:\Python\aita-nfl-q1-model\handoffs\SLATE_INDEX.csv` (5 rows).

## 6. Parent forecast provenance

| Field | Value |
|---|---|
| Parent | `handoffs/NFL_Q1_RESEARCH_2026_W13_31c105f35cb537b1.zip`, unchanged (SHA-256 re-verified after the split: `5dc41e118df2ea6f24ac10c4995745d7c72812df6f8b13a267a7ca117161650f`) |
| Parent run ID | `31c105f35cb537b1` |
| Model | `M2_drive_clock_v0.3.0`, 500,000 sims, seed 20261203 |
| Parent forecast freeze label (`generated_at_utc`) | 2026-12-03T17:00:00Z, preserved in every child |
| Parent file actually written (local filesystem time) | 2026-12-03T16:54:15Z |
| Training data cutoff | 2026-12-01T01:15:00Z, preserved |
| Parent prediction cutoff | 2026-12-04T01:15:00Z (the week's first kickoff), preserved as `prediction_cutoff_utc` |
| Independent third-party timestamp of the parent hash | **none known to this repository** |

**Per-game classification in every child: `PREGAME_UNVERIFIED`.**
- Each forecast was frozen before its kickoff by its own metadata, and every child was created before its slate's kickoff.
- But no independent timestamp exists, so none of these packages is yet prospective performance evidence.
- To upgrade them, post the parent hash (or a child hash) somewhere independently timestamped. For KC @ LAR, that had to happen before 01:15Z.
- Then re-split with `--parent-anchor-utc <time> --parent-anchor-ref <link>`. This writes new, distinct packages marked `PREGAME_VERIFIED` and leaves the existing ones untouched.

## 7. CLI commands (verified working)

```bash
python -m nfl_q1 model slates --season 2026 --week 13
python -m nfl_q1 model split-handoff --source handoffs/NFL_Q1_RESEARCH_2026_W13_31c105f35cb537b1.zip
python -m nfl_q1 model split-handoff --source <zip> --slate TNF                  # one slate only
python -m nfl_q1 model split-handoff --source <zip> --parent-anchor-utc 2026-12-03T18:00:00Z --parent-anchor-ref <url>
python -m nfl_q1 model handoff --season 2026 --week 13 --slate TNF --sims 500000
python -m nfl_q1 model handoff --season 2026 --week 13 --slate SUN_EARLY --sims 500000
python -m nfl_q1 model handoff --season 2026 --week 13 --slate SUN_LATE --sims 500000
python -m nfl_q1 model handoff --season 2026 --week 13 --all-slates --sims 500000
python -m nfl_q1 model handoff --season 2026 --week 13 --full-week --sims 500000   # research-only archive
```

`--slate` can be repeated. `--windows file.json` overrides the kickoff windows. Exit codes: 3 = validation outputs missing, 4 = nothing written (every slate refused), 5 = refused overwrite.

**Verification runs:**
- `model handoff` was run for SUN_LATE and MNF at 20,000 sims into a scratch directory, not `handoffs/`. This keeps a single official forecast per game. The two packages were written with prediction cutoffs 2026-12-06T21:05Z and 2026-12-08T01:15Z, training through 2026-12-01T01:15Z (2,818 games).
- Re-running `split-handoff --slate TNF` was refused with exit 5. Nothing was overwritten and no index row was added.

**Not run:** I did not generate real prospective 500,000-sim slate packages into `handoffs/`. Your Week 13 deliverable is the split of the original forecast; a second, regenerated forecast for the same games would create ambiguity for the Trading Agent and Muse. From Week 14 on, `model handoff --slate …` is the default workflow.

## 8. Tests

`python -m unittest discover -s tests -v` gives **69/69 OK**: the 50 existing tests, unchanged, plus 19 new in `tests/test_slates.py`.

| Required test | Covered by |
|---|---|
| Slate classification | `test_week13_2026_windows`, `test_sunday_early_late_snf_boundaries` |
| America/Chicago conversion | `test_chicago_conversion_and_dst` (CDT 17:00Z and CST 18:00Z both read as noon) |
| DST transitions | same test (fall-back day Nov 1, 2026; spring-forward day Mar 14, 2027) |
| Sunday early/late separation | 1:59 PM is early, 2:00 PM is late; 3:05 and 3:25 share SUN_LATE; 6:00 PM is SNF |
| Multiple Monday games | 6:15 and 7:15 PM share one MNF slate; 5:15 PM doubleheader opener is MNF |
| Saturday and holiday schedules | SAT_EARLY / SAT_LATE / SAT_NIGHT; Thanksgiving (computed), Black Friday, Christmas Thursday (not TNF), Christmas Friday, international, Friday Brazil-style, configurable special date |
| Postponed games | TBD kickoff raises and is skipped by generation; a game moved to Tuesday or Wednesday is SPECIAL |
| No duplicate / no missing assignment | `test_every_game_exactly_one_slate`; duplicate game_id rejected |
| Cross-board game-ID consistency | every child board's game_id set equals the slate set (also asserted inside `split_handoff`) |
| Child-to-parent probability equality | child CSV rows are byte-identical to parent rows; header preserved; 9-dp values survive |
| Parent package preservation | parent SHA-256 unchanged after split; overwrite raises |
| Manifest counts | expected ids/count, coverage {expected, priced, parent}, max MC SE recomputed, index counts |
| SHA-256 integrity | child SHA256SUMS verified; ZIP hash equals reported hash; corrupt parent rejected |
| Deterministic ZIP | two splits with fixed created_at give byte-identical ZIPs |
| Independent slate cutoff | each slate is built with only its own games; `available_mask` excludes the target slate and in-progress earlier games |
| Post-kickoff prospective rejection | started slate gives `REFUSED_POST_KICKOFF` without building; later slates still allowed; `build_boards` refuses a freeze at or after kickoff |
| Week 13 has exactly 14 unique games | verified on the real packages by an independent script (below) and by the split assertions |

**Independent verification of the real packages.** A separate script, run in isolated mode against the real Week 13 files, checked:
- every child's CRC, exact file order and SHA256SUMS;
- the parent SHA-256 and run ID link, and the preserved freeze, data cutoff and model version;
- `pd.testing.assert_frame_equal` on string-typed boards, child against filtered parent, for all four boards;
- 14 unique games across the five ZIPs;
- row totals equal to the parent: 14 FULL, 28 WINNER, 868 ATS, 868 TOTAL.

## 9. Probabilities unchanged

**Confirmed: no probability changed and no Monte Carlo was rerun.**
- Child CSVs are built by selecting whole rows of the parent's original bytes by `game_id` (`slates.filter_csv`). Nothing is parsed and re-serialized.
- Every probability, fair price, warning and eligibility value is byte-identical to the parent.
- Only the manifest, DQ report and SHA256SUMS are rewritten, to carry slate counts, the parent link, timestamps and provenance.

## 10. API credits consumed

**0.** No Odds API call and no external market data. `PAID_CALLS_FROZEN = True` is unchanged. 374 credits remain.

## 11. Proposed GitHub Desktop commit

Phase 3 (V0.3.0) is also still uncommitted and shares files with this change (`__main__.py`, `README.md`, `pyproject.toml`). So one commit is proposed:

```
V0.4.0: slate-based handoffs on top of Phase 3 probability engine (research only)

Phase 3 (V0.3.0): point-in-time features, M0/M1/M2 joint-score models, seeded
500k Monte Carlo, walk-forward validation 2018-2025 (2026 sealed), calibration,
fair odds on Q1 line grids, deterministic seven-file RESEARCH_ONLY handoff.

V0.4.0: per-kickoff-slate handoffs (America/Chicago classification, configurable
windows, holiday/international/postponed handling), split-handoff without
re-simulation (byte-identical rows, parent hash + run ID, provenance per game),
independent slate freeze with completion-buffered training data, post-kickoff
refusal, never-overwrite packaging, local SLATE_INDEX.csv; CLI model slates /
split-handoff / handoff; 35 new tests (69 total). Zero Odds API credits.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

Files: `nfl_q1/model/slates.py` (new), `nfl_q1/model/boards.py`, `nfl_q1/__main__.py`, `tests/test_slates.py` (new), `README.md`, `CLAUDE.md`, `pyproject.toml`, `nfl_q1/__init__.py` (0.4.0), `docs/SLATE_HANDOFF_ENGINEERING_REPORT.md` (new), plus the Phase 3 files listed in `docs/PHASE3_ENGINEERING_REPORT.md`. Handoff ZIPs and `SLATE_INDEX.csv` stay gitignored under `handoffs/`.

## 12. Remaining limitations

1. **No independent pregame timestamp.** Every package is `PREGAME_UNVERIFIED` until a third party timestamps a hash. The repository cannot create that evidence by itself. Committing hashes to GitHub before kickoff is the simplest anchor: the owner does it manually, because there are no automatic commits.
2. **Kickoff windows are heuristics.** They are configurable, but the defaults assume standard NFL windows. A flexed or unusual kickoff, such as a 4:30 PM Sunday game, lands in the nearest window by local time. Anything outside a weekday window becomes SPECIAL, never silently TNF or MNF. Playoff weekends (Saturday/Sunday wild card) map to the SAT_* and SUN_* windows.
3. **Schedule freshness.** Classification and reconciliation use the cached nfldata `games.csv` plus ESPN kickoffs. A flex or postponement announced after the last refresh is not seen until `history build` refreshes the cache. Generation then uses the updated kickoff, and a TBD game is skipped and reported.
4. **The completion buffer is fixed** at 4.5 hours after kickoff. A game counts as available only if it is also in the verified history, which already requires the ESPN Q1 match. Overtime or delayed games that run past 4.5 h are still only used once the history has been rebuilt.
5. **Weekly versus slate cutoffs.** Walk-forward validation used weekly cutoffs. Slate forecasts may also use earlier games from the same week (for example, TNF results for Sunday slates). This is still strictly point-in-time, but it is not identical to the validated protocol. The effect on M2 is expected to be negligible: one game, against a half-life of 365 days.
6. **Split children inherit the parent's prediction cutoff** (the week's first kickoff). That is honest, but it means Sunday and Monday children don't include TNF information. A fresh `model handoff --slate` would.
7. **The handoff schema is still a proposal** awaiting three-system sign-off. New manifest keys (`slate_*`, `parent`, `timestamps`, `pregame_provenance`, `package_type`, `resimulated`) need to be added to the Trading Agent's contract.
8. **The local index is append-only CSV** with no locking. Concurrent runs are not supported.
9. **The model-version suffix `V030`** reflects M2 v0.3.0 (unchanged). The package version is 0.4.0. Both are recorded in the manifest.
