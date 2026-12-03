# Install and test
1. Create Claude Project: AITA NFL Q1 Trading Agent. Paste COMMAND_CENTER_PROJECT_INSTRUCTIONS into Project instructions; router already compatible (add only if necessary).
2. Extract the MD package and upload individual protocols to Project Knowledge; use master user prompt per slate and postgame prompt for audit. No reliance on nested ZIP indexing.
3. Install agent-support plugin via Claude Customize > Plugins custom upload if enabled. In chat, commands/skills available depending on surface; native subagents run in Cowork/Code, not chat. Use Project instructions plus role protocols sequentially in chat; never claim they ran as subagents. See https://support.claude.com/en/articles/13837440-use-plugins-in-claude . Do not install into Python coding repo as an instruction to develop model.
4. Run /qc-nfl-q1-handoff on the synthetic demo only, expect DEMO_QA_ONLY / capital BLOCKED. Then test real seven-file handoff only after future approved build. No live slate available today.
5. Review PHASE_1_ALIGNMENT_CHECKLIST with Python/Muse/Odds Room. Hold Phase 2 until explicit approval. No schedulers or execution included.
