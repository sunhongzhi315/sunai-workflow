# Workflow and evidence

Start development requests with `sunai-workflow`. An explicit read-only request
stays read-only. For implementation, confirm the repository, worktree, change,
base, relevant rules and acceptance material before editing.

- Recover existing decisions and progress. Ask once about unresolved decisions
  that change behavior, compatibility, ownership or acceptance.
- Use code and tests for implementation facts, and the agreed spec for intended
  behavior. Record the exact ref, path and entry point for consequential claims.
- Choose the search according to the fact you need. Use structural tools for
  code relationships, the original file for exact values, and an existing
  source index for candidate paths. Verify suggestions in the current worktree.
- Treat a missing result as a gap in the search. A claim that something is
  absent needs a defined scope and a check of plausible entry points and consumers.
- Keep the spec and design in Git. Store command logs and generated review
  evidence in the worktree's SunAI runtime. Use the CLI state as the run record.
- Report local audit, external acceptance and remote delivery separately.
