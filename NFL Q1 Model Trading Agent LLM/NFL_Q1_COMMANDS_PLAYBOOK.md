# Commands

- `/print-nfl-q1-boards` — Render the full Q1 slate. Validate handoff and print steps 0–9 in BOARD_PRINTING_PROTOCOL. No synthetic tickets.
- `/qc-nfl-q1-handoff` — Validate frozen handoff integrity. Apply HANDOFF_CONTRACT, distinguish current demo from seven-file target, report missing fields and hashes; stop on critical failure.
- `/review-nfl-q1-risk` — Audit entry quotes and EV risk. Apply MARKET_SETTLEMENT_PROTOCOL and EV_RISK_PROTOCOL, quarantine outliers and unverified prices, actual stake 0u.
- `/record-nfl-q1-paper` — Log explicitly requested prospective paper decisions. Require valid real handoff, exact pregame quote, approved paper policy, timestamp before kickoff; preserve separate paper ID and snapshot; no live orders.
- `/import-nfl-q1-closes` — Validate independent Muse closing evidence. Apply MUSE_CLOSE_CONTRACT, report exact-line matches, stale/missing/proxy counts; no independent close collection.
- `/grade-nfl-q1-slate` — Grade Q1 boards and paper tickets. Apply GRADING_CALIBRATION_PROTOCOL to verified Q1 scores and book rules; separate prediction, ticket, push, pending and void; no close fetching.
- `/audit-nfl-q1-slate` — Audit CLV and calibration. Join accepted Muse close and Q1 result with original pregame evidence; calculate comparable CLV and board metrics, preserve missingness and model lineage.
- `/build-nfl-q1-recap` — Export versioned Dataset B recap. Use DATASET_B_RECAP_TEMPLATE, reconcile counts and coverage; save revisioned markdown and structured ledger if file creation supported; otherwise print complete artifact text.

In Claude chat choose plugin skill/command from slash menu if available; otherwise paste command as workflow label. Cowork/Code may use namespaced commands. No plugin dependency for Project instructions.
