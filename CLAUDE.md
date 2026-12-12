# Claude Code development contract

AITA NFL 1Q independent research lane. Work in this repo only; do not modify existing NFL agents. Python owns probabilities; Claude Project consumes frozen handoffs. Do not create live orders, deploy schedules, spend API credits, expose credentials or commit licensed raw data without explicit permission.

First run `python -m unittest discover -s tests -v` and the demo documented in README. The demo is synthetic and never eligible for a real recommendation. Do not represent it as an NFL forecast.

Next milestone: build the historical quarter scoring dataset from nflverse. Verify final Q1 scores with independent box scores, handle plays crossing quarter boundaries, normalize franchise/team identifiers and preserve source provenance. Then separately test actual quarter spread availability with a bounded pilot (10 games, one market/region, expected 100 historical credits plus discovery; get authorization before consuming). Research SportsDatabase's export and licensing terms before bulk collection.

Keep data availability timestamps and kickoff UTC; never use future information in historical tests. Never substitute full-game spread for Q1 spread or fabricate missing prices. Missing close is missing, not CLV. Separate pregame snapshots from live. One game is one independent event; two team rows are correlated. Grade integer spreads with pushes. Unit tests for sign convention, quarter boundary, no leakage, coverage, and reproducibility required.

Record changes and validation in Git. Do not enable trading automation. Initial scope is research through frozen forecast handoffs and subsequent paper grading; AITA Odds Room integration is later. Use the data contract as a proposal, not evidence that external feeds are verified.

You are the dedicated Python engineering agent for the AITA NFL Q1 Model.

Read the updated CLAUDE.md development contract in its entirety before making any modifications.

The separate NFL Q1 Model Trading Agent Claude Project has already been created.

Your responsibility is exclusively developing, maintaining, testing and validating the independent Python probability pipeline.

The operational output of this pipeline will be a frozen handoff ZIP containing:

- FULL_SLATE_BOARD.csv
- WINNER_BOARD.csv
- ATS_BOARD.csv
- TOTAL_BOARD.csv
- MODEL_MANIFEST.json
- DATA_QUALITY_REPORT.json
- SHA256SUMS.txt

The separate Claude Project trading agent is responsible for market comparison, EV%, paper-trade selection, grading and audit.

The separate Muse Shared Closing Line Agent is responsible for independently collecting and verifying first-quarter closing lines across all three markets and delivering them to the trading project.

Do not duplicate either agent's responsibilities inside this Python repository.

Execute Phase 1 workspace verification according to CLAUDE.md.

Verify Python 3.12.9, the virt environment, all unit tests, GitHub configuration, credential protection, synthetic Monte Carlo demonstration and handoff ZIP integrity.

Report your complete findings, including any architectural conflicts or missing requirements.

Do not advance to Phase 2, consume API credits or modify the model until authorized.

ChatGPT remains responsible for foundational research, model architecture and engineering specifications during initial development.

## Mandatory operational handoff workflow (V0.4.0)

Individual kickoff-slate handoffs are the default deliverable; a full-week ZIP is research-only. Use exactly these commands:

- `python -m nfl_q1 model slates --season <S> --week <W>`: list slates from the actual schedule (America/Chicago).
- `python -m nfl_q1 model handoff --season <S> --week <W> --slate <TNF|SUN_EARLY|SUN_LATE|SNF|MNF|SAT_EARLY|SAT_LATE|SAT_NIGHT|INTERNATIONAL|SPECIAL> --sims 500000`: freeze one slate before its first kickoff.
- `python -m nfl_q1 model handoff --season <S> --week <W> --all-slates --sims 500000`: every slate not yet kicked off (started slates are refused).
- `python -m nfl_q1 model split-handoff --source <weekly zip>`: split an existing frozen weekly handoff without re-simulation.
- `python -m nfl_q1 model handoff --season <S> --week <W> --full-week --sims 500000`: research-only weekly archive.
- `python -m nfl_q1 model qc --zip <package>` (or `--dir handoffs/<YYYY>/W<WW>`): MANDATORY read-only pre-handoff gate. `handoff` and `split-handoff` run it automatically and exit 6 on any data gap. Never hand a package to the Trading Agent unless QC is PASS. Market prices are absent by design (Muse / manual quotes); `PRICE REQUIRED` on a Trading Agent board is a missing-quote state, not a package gap.

Rules: one game belongs to exactly one slate; never hardcode matchups; prediction cutoff = slate first kickoff; train only on games completed before the actual freeze; never generate a prospective package after kickoff; never backdate or manufacture timestamps (build start, prediction cutoff, forecast freeze and package creation are recorded separately); never overwrite a frozen package; children of a split carry the parent ZIP SHA-256 and run ID and byte-identical probability rows. A package is `PREGAME_VERIFIED` only with an independent third-party timestamp of its hash before kickoff; otherwise `PREGAME_UNVERIFIED` or `RETROSPECTIVE`. Python does not do market comparison, EV, paper decisions, grading (Trading Agent) or close collection (Muse).
