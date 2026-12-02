# Claude Code development contract

AITA NFL 1Q independent research lane. Work in this repo only; do not modify existing NFL agents. Python owns probabilities; Claude Project consumes frozen handoffs. Do not create live orders, deploy schedules, spend API credits, expose credentials or commit licensed raw data without explicit permission.

First run `python -m unittest discover -s tests -v` and the demo documented in README. The demo is synthetic and never eligible for a real recommendation. Do not represent it as an NFL forecast.

Next milestone: build the historical quarter scoring dataset from nflverse. Verify final Q1 scores with independent box scores, handle plays crossing quarter boundaries, normalize franchise/team identifiers and preserve source provenance. Then separately test actual quarter spread availability with a bounded pilot (10 games, one market/region, expected 100 historical credits plus discovery; get authorization before consuming). Research SportsDatabase's export and licensing terms before bulk collection.

Keep data availability timestamps and kickoff UTC; never use future information in historical tests. Never substitute full-game spread for Q1 spread or fabricate missing prices. Missing close is missing, not CLV. Separate pregame snapshots from live. One game is one independent event; two team rows are correlated. Grade integer spreads with pushes. Unit tests for sign convention, quarter boundary, no leakage, coverage, and reproducibility required.

Record changes and validation in Git. Do not enable trading automation. Initial scope is research through frozen forecast handoffs and subsequent paper grading; AITA Odds Room integration is later. Use the data contract as a proposal, not evidence that external feeds are verified.
