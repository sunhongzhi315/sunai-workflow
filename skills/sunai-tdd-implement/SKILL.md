---
name: sunai-tdd-implement
description: Execute real red, green, refactor scenario tests for an approved SunAI change and record applicable verification evidence.
---

# Scenario TDD

## Run the scenarios

1. Read the agreed spec, frozen design and tasks. Check that each affected
   behavior or rule has a scenario ID, test entry point and expected assertion.
2. Write a focused test and run the project command via
   `sunai tdd <change> <scenario> red --expect <pattern> -- <command>`.
   The pattern identifies the intended test failure.
3. Make the smallest agreed change. Run green with the same command. Refactor
   and rerun the same command through the refactor step. Characterization
   evidence from an already-passing test is separate from red.
4. Implement edge cases through the actual project boundaries. For a
   concurrency case, make the interleaving deterministic and verify final state.
5. Run the required checks through `sunai check`. Read `testing.md` from the
   installed rules for focused, full and risk-based scope. Rerun affected
   refactor steps and gates after the candidate changes.
